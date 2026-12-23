// SPDX-License-Identifier: GPL-3.0-or-later
// USB-domain composition. The adapter accepts complete PID bytes and
// provides interpacket spacing via tx_ready. RX last accompanies CRC high
// or a handshake PID. No RX backpressure. Flush adapter on abort/reset.
module direct_host #(parameter DEADLINE=32768, MULTI=0)(
    input wire [11:0] request_path,
    input wire request_periodic,
    input wire [2:0] request_window,
    input wire [12:0] phase,
    input wire [13:0] microframe,
    output wire [2:0] scan,
    input wire [6:0] cancel_mask,
    input wire fetch_byte,
    output wire retry_wait, packet_start,
    input wire usb_clk, exec_reset, halt_request, fetch_valid,
    input wire [17:0] instruction,
    output wire [10:0] pc,
    output wire quiescent, fault, yielded,
    input wire request_valid, resume_ready, cancel_valid, result_ready,
    output wire request_ready, result_valid,
    input wire [15:0] request_tag, cancel_tag,
    input wire [1:0] request_kind,
    input wire [2:0] request_pipe, request_bank,
    input wire [63:0] request_setup,
    input wire [9:0] request_length, request_mps,
    input wire [6:0] request_address,
    input wire [3:0] request_endpoint,
    output wire [15:0] tag,
    output wire [2:0] pipe_id, bank, result_code,
    output wire [9:0] actual,
    // Sequential OUT staging. Read committed bytes synchronously at REPORT.
    input wire stage_valid,
    output wire stage_ready,
    input wire [2:0] stage_bank,
    input wire [8:0] stage_offset, read_offset,
    input wire [7:0] stage_byte,
    output wire [7:0] read_byte,
    output reg read_valid,
    output reg tx_valid, tx_last,
    output reg [7:0] tx_byte,
    input wire tx_ready, rx_valid, rx_last, rx_error,
    input wire [7:0] rx_byte,
    output wire adapter_abort,
    output reg [3:0] detail
);
    wire [10:0] serial;
    wire [63:0] setup_bytes;
    wire [1:0] service_op;
    wire [9:0] service_length;
    wire service_valid, service_ready, response_valid, response_ready;
    reg [15:0] response_tag;
    reg [10:0] response_serial;
    reg [2:0] response_code;
    reg [9:0] response_count;
    reg [9:0] staged[0:6];
    wire idle;
    wire prepared = MULTI || request_kind != 2 || request_length == 0 ||
                    (request_bank < 7 && staged[request_bank] == request_length);

    reg [6:0] reserved, ping, waiting_async;
    reg [2:0] grant;
    wire granting=waiting_async[grant] && grant==bank;
    reg [13:0] start_at[0:6], poll_at[0:6];
    reg [11:0] path;
    reg [2:0] window_id;
    reg periodic, control_pipe, async_busy, used_slot, pinging;
    wire split_tx=MULTI && path!=0;
    wire completing=reserved[bank];
    wire [13:0] elapsed=microframe-start_at[bank];
    wire due=elapsed>=2 && microframe!=poll_at[bank];
    // Serialize downstream starts. Leave the first 2000 clocks for
    // scheduled interrupt work before granting asynchronous traffic.
    wire start_slot=!used_slot && (periodic ? microframe[2:0]==window_id :
                    !async_busy && granting && phase>=2000);
    wire eligible=!MULTI || (phase<6200 && (!split_tx ||
                  (completing ? due : start_slot)));
    // A claimed split must drain even if cancellation wins before CS.
    wire [6:0] drain_mask=cancel_mask & ~reserved;

    // Reserved kind produces a bounded rejection before any token.
    microsequencer #(.MULTI(MULTI)) seq(.request_kind(prepared ? request_kind : 2'd3),
                       .quiescent(idle), .cancel_mask(drain_mask),
                       .resume_ready(resume_ready && eligible),
        .scan(scan), .usb_clk(usb_clk), .exec_reset(exec_reset), .halt_request(halt_request),
        .fetch_valid(fetch_valid), .instruction(instruction), .pc(pc), .fault(fault),
        .request_valid(request_valid), .yielded(yielded), .request_ready(request_ready),
        .request_tag(request_tag), .cancel_tag(cancel_tag), .cancel_valid(cancel_valid),
        .request_pipe(request_pipe), .request_bank(request_bank), .request_setup(request_setup),
        .request_length(request_length), .request_mps(request_mps), .tag(tag),
        .pipe_id(pipe_id), .bank(bank), .setup_bytes(setup_bytes), .actual(actual),
        .service_valid(service_valid), .service_ready(service_ready), .service_op(service_op),
        .service_length(service_length), .serial(serial), .response_valid(response_valid),
        .response_ready(response_ready), .response_tag(response_tag),
        .response_serial(response_serial), .response_code(response_code),
        .response_count(response_count), .result_valid(result_valid),
        .result_ready(result_ready), .result_code(result_code));
    function [10:0] base(input [2:0] b);
        base = b < 2 ? {1'b0,b[0],9'b0} : 11'd1024 + ((b-2)*64);
    endfunction
    function [4:0] crc5(input [10:0] bits);
        integer i;
        begin
            crc5=31;
            for(i=0;i<11;i=i+1)
                crc5=(crc5>>1) ^ ((crc5[0]^bits[i]) ? 5'h14 : 0);
            crc5=~crc5;
        end
    endfunction
    function [4:0] split_crc(input [18:0] bits);
        integer i;
        begin
            split_crc=31;
            for(i=0;i<19;i=i+1)
                split_crc=(split_crc>>1) ^ ((split_crc[0]^bits[i]) ? 5'h14 : 0);
            split_crc=~split_crc;
        end
    endfunction
    function [15:0] update(input [15:0] c, input [7:0] d);
        integer i;
        begin
            update=c;
            for(i=0;i<8;i=i+1)
                update=(update>>1) ^ ((update[0]^d[i]) ? 16'ha001 : 0);
        end
    endfunction
    localparam IDLE=0,TOKEN=1,LO=2,HI=3,PID=4,BODY=5,CRCLO=6,
               CRCHI=7,RECV=8,DATA=9,ACK=10,DONE=11,SPLIT=12,HUB=13,PORT=14,ET=15,
               SOF=16,FRAMELO=17,FRAMEHI=18;
    wire [1:0] endpoint_type=control_pipe ? 0 : periodic ? 3 : 2;
    wire [18:0] header={endpoint_type,1'b0,path[1],4'b0,path[4:2],completing,path[11:5]};
    wire [10:0] frame_no=microframe[13:3];
    localparam OK=0,NAK=1,PROTO=2,CONTINUE=4,STALL=5,TIMEOUT=6,DUP=7,BADCRC=8,OVERFLOW=9;
    reg [4:0] state;
    assign quiescent = idle && state==IDLE;
    reg [3:0] dispositions[0:6];
    reg [6:0] serviced;
    always @(posedge usb_clk) begin
        if(exec_reset) serviced<=0;
        else if(MULTI && response_valid) begin
            serviced[bank]<=1;
            dispositions[bank]<=detail;
        end else if(result_valid && result_ready) serviced[bank]<=0;
    end
    reg [15:0] age, crc;
    reg [10:0] route;
    reg [6:0] toggle;
    reg [9:0] count, mps;
    reg [7:0] older, newer;
    reg duplicate, no_data;
    wire receive_in = service_op==1 || (service_op==2 && no_data);
    wire data1 = service_op==2 || (service_op!=0 && toggle[pipe_id]);
    wire expired = state!=IDLE && state!=DONE && (age>=DEADLINE-1 || (MULTI && age>=1199));
    assign adapter_abort = exec_reset || expired ||
                           (state==DONE && (detail==PROTO || detail==OVERFLOW));
    assign service_ready = state==IDLE && eligible;
    assign response_valid = state==DONE;
    wire claim = request_valid && request_ready;
    assign packet_start = service_valid && service_ready && !completing;
    assign retry_wait = response_valid && (detail==NAK || detail==DUP);
    assign stage_ready = !exec_reset && !halt_request &&
                         (MULTI ? state!=DATA : idle && !claim) &&
                         stage_bank<7 && (stage_bank<2 || stage_offset<64) &&
                         (MULTI || stage_offset==0 || staged[stage_bank]==stage_offset);
    integer j;
    always @(posedge usb_clk) begin
        if(exec_reset) begin
            for(j=0;j<7;j=j+1) staged[j]<=0;
        end else if(!MULTI && claim && request_bank<7) staged[request_bank]<=0;
        else if(stage_valid && stage_ready) staged[stage_bank]<=stage_offset+10'd1;
    end

    // Advance past empty slots, then hold the next asynchronous claimant
    // until SSPLIT issue or cancellation. Repeated NAK cannot monopolize TT.
    always @(posedge usb_clk or posedge exec_reset) begin
        if(exec_reset) begin
            waiting_async<=0;
            grant<=0;
        end else begin
            if(!waiting_async[grant] || (granting && (packet_start || result_valid)))
                grant<=grant==6 ? 0 : grant+1'b1;
            if(service_valid && split_tx && !periodic && !completing)
                waiting_async[bank]<=!service_ready;
            if(result_valid) waiting_async[bank]<=0;
        end
    end

    // Two CRC lookbehind bytes. Speculative writes never touch the
    // committed prefix. A duplicate may be longer than the remaining space.
    reg [7:0] fetched;
    assign read_byte = read_valid && !exec_reset ? fetched : 0;
    reg [7:0] mem[0:1343];
    wire push = state==DATA && rx_valid && count>=2 && !duplicate &&
                count-2 < service_length && !adapter_abort;
    wire [10:0] cursor = base(bank)+actual;
    wire advance = state==BODY && tx_ready && count+1<service_length;
    // A retained read borrows the synchronous read port outside OUT prefetch.
    wire reading = MULTI ? fetch_byte && state!=PID && state!=BODY :
                           result_valid && read_offset<actual && !result_ready;
    wire [10:0] source = reading ? base(MULTI ? stage_bank : bank)+read_offset :
                          cursor+count+advance;
    always @(posedge usb_clk) begin
        if(push || (stage_ready && stage_valid))
            mem[push ? cursor+count-11'd2 : base(stage_bank)+stage_offset]
                <=push ? older : stage_byte;
        read_valid<=!exec_reset && reading;
        fetched<=mem[source];
    end
    always @* begin
        tx_valid=!adapter_abort;
        tx_last=0;
        case(state)
            SOF: tx_byte=8'ha5;
            FRAMELO: tx_byte=frame_no[7:0];
            FRAMEHI: begin tx_byte={crc5(frame_no),frame_no[10:8]}; tx_last=1; end
            SPLIT: tx_byte=8'h78;
            HUB: tx_byte=header[7:0];
            PORT: tx_byte=header[15:8];
            ET: begin tx_byte={split_crc(header),header[18:16]}; tx_last=1; end
            TOKEN: tx_byte=pinging ? 8'hb4 : service_op==0 ? 8'h2d : receive_in ? 8'h69 : 8'he1;
            LO: tx_byte=route[7:0];
            HI: begin tx_byte={crc5(route),route[10:8]}; tx_last=1; end
            PID: tx_byte=data1 ? 8'h4b : 8'hc3;
            BODY: tx_byte=service_op==0 ? setup_bytes[count[2:0]*8 +: 8] : fetched;
            CRCLO: tx_byte=~crc[7:0];
            CRCHI: begin tx_byte=~crc[15:8]; tx_last=1; end
            ACK: begin tx_byte=8'hd2; tx_last=1; end
            default: begin tx_valid=0; tx_byte=0; end
        endcase
    end
    task finish(input [3:0] reason, input [9:0] bytes);
        begin
            if(split_tx && completing && reason!=CONTINUE) begin
                reserved[bank]<=0;
                if(!periodic) async_busy<=0;
            end
            state<=DONE;
            detail<=reason;
            response_code<=reason>7 ? PROTO : reason[2:0];
            response_count<=bytes;
            if(reason==OK && service_op!=2)
                toggle[pipe_id]<=service_op==0 || !toggle[pipe_id];
        end
    endtask
    // No byte or toggle commit until the translator returns a final result.
    task reserve_tt;
        begin
            reserved[bank]<=1;
            if(!periodic) async_busy<=1;
            start_at[bank]<=microframe;
            poll_at[bank]<=microframe;
            finish(CONTINUE,0);
        end
    endtask
    wire [15:0] rx_crc=update(crc,rx_byte);
    always @(posedge usb_clk or posedge exec_reset) begin
        if(exec_reset) begin
            state<=IDLE;
            toggle<=0;
            reserved<=0;
            ping<=0;
            used_slot<=0;
            async_busy<=0;
            pinging<=0;
            age<=0;
            detail<=0;
        end else begin
            if(MULTI && phase==7499) used_slot<=0;
            if(claim) begin
                path<=request_path;
                periodic<=request_periodic;
                control_pipe<=request_kind==0;
                window_id<=request_window;
                route<={request_endpoint,request_address};
                mps<=request_mps;
                no_data<=request_length==0;
                detail<=MULTI && serviced[request_bank] ? dispositions[request_bank] : 0;
            end
            age<=age+1'b1;
            if(expired && state>=SOF) state<=IDLE;
            else if(expired) finish(TIMEOUT,0);
            else if(state==IDLE) begin
                if(MULTI && phase==7499 && !halt_request) begin
                    state<=SOF;
                    age<=0;
                end else if(service_valid && eligible) begin
                    response_tag<=tag;
                    response_serial<=serial;
                    pinging<=MULTI && !split_tx && service_op==3 && ping[pipe_id];
                    state<=split_tx ? SPLIT : TOKEN;
                    if(split_tx) begin
                        if(!completing) used_slot<=1;
                        else poll_at[bank]<=microframe;
                        if(completing && elapsed>(periodic ? 4 : 8)) finish(TIMEOUT,0);
                    end
                    age<=0;
                    count<=0;
                    crc<=16'hffff;
                end
            end else if(state==DONE) begin
                if(response_ready) state<=IDLE;
            end else if(state>=SOF) begin
                if(tx_ready) state<=state==FRAMEHI ? IDLE : state+1'b1;
            end else if(rx_error || (rx_valid && state!=RECV && state!=DATA))
                finish(PROTO,0);
            else if(tx_valid && tx_ready) case(state)
                SPLIT: state<=HUB;
                HUB: state<=PORT;
                PORT: state<=ET;
                ET: state<=TOKEN;
                TOKEN: state<=LO;
                LO: state<=HI;
                HI: begin
                    if(split_tx && periodic && !completing) reserve_tt();
                    else state<=receive_in || completing || pinging ? RECV : PID;
                end
                PID: state<=service_length==0 ? CRCLO : BODY;
                BODY: begin
                    crc<=update(crc,tx_byte);
                    count<=count+1'b1;
                    if(count+1==service_length) state<=CRCLO;
                end
                CRCLO: state<=CRCHI;
                CRCHI: state<=RECV;
                ACK: finish(duplicate ? DUP : OK,duplicate ? 0 : count-2);
            endcase
            else if(rx_valid && state==RECV) begin
                if(rx_last) case(rx_byte)
                    8'hd2: begin
                        if(pinging) begin ping[pipe_id]<=0; finish(CONTINUE,0); end
                        else if(split_tx && !completing) reserve_tt();
                        else finish(receive_in ? PROTO : OK,receive_in ? 0 : service_length);
                    end
                    8'h96: begin
                        if(completing) finish(elapsed<(periodic ? 4 : 8) ? CONTINUE : TIMEOUT,0);
                        else if(MULTI && !split_tx && service_op==3 && !pinging) begin
                            ping[pipe_id]<=1;
                            finish(OK,service_length);
                        end else finish(PROTO,0);
                    end
                    8'h5a: begin
                        if(MULTI && !split_tx && service_op==3 && mps==512) ping[pipe_id]<=1;
                        finish(NAK,0);
                    end
                    8'h1e: finish(STALL,0);
                    default: finish(PROTO,0);
                endcase
                else if(receive_in && (!split_tx || completing) && (rx_byte==8'hc3 || rx_byte==8'h4b)) begin
                    duplicate<=(rx_byte==8'h4b)!=data1;
                    state<=DATA;
                end else finish(PROTO,0);
            end else if(rx_valid && state==DATA) begin
                older<=newer;
                newer<=rx_byte;
                crc<=rx_crc;
                count<=count+1'b1;
                if(count>mps+1 || (!duplicate && count>service_length+1))
                    finish(OVERFLOW,0);
                else if(rx_last) begin
                    if(count<1) finish(PROTO,0);
                    else if(rx_crc!=16'hb001) finish(BADCRC,0);
                    else if(completing) finish(duplicate ? DUP : OK,duplicate ? 0 : count-1);
                    else state<=ACK;
                end
            end
        end
    end
endmodule
