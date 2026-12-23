// SPDX-License-Identifier: GPL-3.0-or-later
// Classic word-addressed Wishbone. Loader retains words 0..17ff.
// Application accesses require the independent app window and never stall.
// See MICROCODE.md for the register and bundled-data CDC contracts.
module application_host #(parameter DEADLINE=32768)(
    input wire sys_clk, sys_rst, usb_clk, abort_upload, loader_access,
    input wire cyc, stb, we,
    input wire [3:0] sel,
    input wire [2:0] cti,
    input wire [1:0] bte,
    input wire [12:0] adr,
    input wire [31:0] dat_w,
    output wire [31:0] dat_r,
    output wire ack, err,
    output wire tx_valid, tx_last, adapter_abort,
    output wire [7:0] tx_byte,
    input wire tx_ready, rx_valid, rx_last, rx_error,
    input wire [7:0] rx_byte,
    input wire port_up, port_attached, port_busy, port_failed, port_detached, clock_fault,
    output reg root_request,
    output wire running
);
    wire app = adr[12:11]==3;
    wire loader_ack, loader_err;
    wire [31:0] loader_data;
    wire [10:0] pc;
    wire [17:0] instruction;
    wire exec_reset, halt_request, fetch_valid, quiescent, fault, yielded;
    wire store_reset;
    assign running=!store_reset && !halt_request;
    assign exec_reset=store_reset || !port_up;
    microcode_store store(.exec_reset(store_reset),.cyc(cyc && !app && loader_access), .ack(loader_ack),
        .err(loader_err), .dat_r(loader_data),
        .sys_clk(sys_clk), .sys_rst(sys_rst), .usb_clk(usb_clk), .quiescent(quiescent),
        .abort_upload(abort_upload), .pc(pc), .instruction(instruction),
        .fetch_valid(fetch_valid), .halt_request(halt_request), .stb(stb), .we(we), .sel(sel),
        .cti(cti), .bte(bte), .adr(adr), .dat_w(dat_w));
    wire stop = loader_ack && we && adr==0 && dat_w[17:0]==4;
    wire launch = loader_ack && we && adr==0 && dat_w[17:0]==3;


    // Window selector is also the physical buffer reservation. Slot 1 is
    // the legacy default. The byte handshake pins selection until idle.
    reg [2:0] slot;
    reg enabled, ep0_busy;
    reg [6:0] owners, cancels, releases, publications, bound;
    reg [15:0] epochs[0:6], routes[0:6];
    reg [9:0] lengths[0:6], sizes[0:6], cursors[0:6];
    reg [2:0] fields[0:6];
    reg [7:0] periods[0:6];
    // Hub address, downstream port and speed travel with the owned descriptor.
    reg [11:0] paths[0:6];
    reg [2:0] windows[0:6];
    reg [4:0] occupied;
    wire [11:0] path=paths[slot];
    wire [1:0] speed=path[1:0];
    wire [2:0] available=!occupied[0] ? 0 : !occupied[1] ? 1 :
                         !occupied[2] ? 2 : !occupied[3] ? 3 : 4;
    reg [35:0] binding[0:6];
    reg [63:0] setup, active_setup;
    reg [3:0] setup_fields;
    reg [2:0] setup_owner;
    wire [15:0] generation=epochs[slot], route=routes[slot];
    wire [9:0] length=lengths[slot], mps=sizes[slot], staged=cursors[slot];
    wire owned=owners[slot], cancelling=cancels[slot], releasing=releases[slot];
    wire published=publications[slot];
    wire [1:0] kind=route[15:14];
    wire [2:0] pipe_num=route[13:11];
    wire [3:0] endpoint=route[10:7];
    wire [35:0] config_word={path!=0 && periods[slot]!=0,path,kind,route[10:0],mps};
    reg conflict;
    integer k;
    always @* begin
        conflict=0; occupied=0;
        for(k=0;k<7;k=k+1) begin
            if(owners[k] && paths[k]!=0 && periods[k]!=0)
                occupied[windows[k]]=1;
            if(bound[k] && path!=0 && binding[k][34:23]!=0 &&
               binding[k][34:28]!=path[11:5]) conflict=1;
            if(owners[k] && routes[k][13:11]==pipe_num) conflict=1;
            if(bound[k] && k!=pipe_num && binding[k][22:10]==config_word[22:10])
                conflict=1;
        end
    end
    wire compatible=!conflict && (!bound[pipe_num] || binding[pipe_num]==config_word);

    reg byte_req, writing, byte_valid;
    reg [8:0] offset;
    reg [7:0] payload, returned, snapshot;
    (* ASYNC_REG="TRUE" *) reg [6:0] submit_meta, pending, cancel_meta, cancel_mask;
    (* ASYNC_REG="TRUE" *) reg [6:0] report_meta, report_sync;
    (* ASYNC_REG="TRUE" *) reg [1:0] byte_sync, online_sync, reply_sync, fault_sync;
    reg byte_ack;
    reg [6:0] report;
    reg [17:0] terminal[0:6];
    wire request_ready, result_valid, stage_ready, read_valid, retry_wait, packet_start;
    wire [7:0] read_byte;
    wire [15:0] tag;
    wire [2:0] pipe_id, bank, result_code, scan;
    wire [9:0] actual;
    wire [3:0] detail;
    wire online=!exec_reset && !halt_request;
    wire stage_valid=byte_sync[1] && writing && !byte_ack;
    wire fetch_byte=byte_sync[1] && !writing && !byte_ack;

    // Direct periodic IN: first window opens on synchronized admission.
    // A retry waits for the next interval. Count whole nominal microframes.
    reg [12:0] phase;
    reg [7:0] left[0:6];
    reg [12:0] origin[0:6];
    reg [6:0] issued;
    reg [6:0] started, sleeping, late;
    wire tick=phase==7499;
    reg [13:0] microframe;
    wire [11:0] request_path=paths[scan];
    wire request_periodic=periods[scan]!=0;
    wire [2:0] request_window=windows[scan];
    wire request_valid=pending[scan] && !report[scan] &&
                       (!sleeping[scan] || cancel_mask[scan]);
    wire [15:0] descriptor=routes[scan];
    direct_host #(.DEADLINE(DEADLINE),.MULTI(1)) host(
        .request_tag(epochs[scan]), .cancel_tag(16'd0), .cancel_valid(1'b0),
        .resume_ready(1'b1), .result_ready(1'b1), .request_kind(descriptor[15:14]),
        .request_pipe(descriptor[13:11]), .request_bank(scan), .request_setup(active_setup),
        .request_length(lengths[scan]), .request_mps(sizes[scan]),
        .request_address(descriptor[6:0]), .request_endpoint(descriptor[10:7]),
        .stage_bank(slot), .stage_offset(offset), .stage_byte(payload), .read_offset(offset),
        .request_path(request_path), .request_periodic(request_periodic),
        .request_window(request_window), .phase(phase), .microframe(microframe), .scan(scan),
        .cancel_mask(cancel_mask), .fetch_byte(fetch_byte), .retry_wait(retry_wait),
        .packet_start(packet_start), .usb_clk(usb_clk), .exec_reset(exec_reset),
        .halt_request(halt_request), .fetch_valid(fetch_valid), .instruction(instruction),
        .pc(pc), .quiescent(quiescent), .fault(fault), .yielded(yielded),
        .request_valid(request_valid), .request_ready(request_ready),
        .result_valid(result_valid), .tag(tag), .pipe_id(pipe_id), .bank(bank),
        .result_code(result_code), .actual(actual), .stage_valid(stage_valid),
        .stage_ready(stage_ready), .read_byte(read_byte), .read_valid(read_valid),
        .tx_valid(tx_valid), .tx_last(tx_last), .tx_byte(tx_byte), .tx_ready(tx_ready),
        .rx_valid(rx_valid), .rx_last(rx_last), .rx_error(rx_error), .rx_byte(rx_byte),
        .adapter_abort(adapter_abort), .detail(detail));
    integer j;
    always @(posedge usb_clk or posedge exec_reset) begin
        if(exec_reset) begin
            submit_meta<=0; pending<=0;
            cancel_meta<=0; cancel_mask<=0;
            byte_sync<=0; byte_ack<=0; report<=0;
            microframe<=0; phase<=0; started<=0; issued<=0; sleeping<=0; late<=0;
        end else begin
            submit_meta<=owners; pending<=submit_meta;
            cancel_meta<=cancels; cancel_mask<=cancel_meta;
            byte_sync<={byte_sync[0],byte_req};
            if(tick) microframe<=microframe+1'b1;
            phase<=tick ? 0 : phase+1'b1;
            for(j=0;j<7;j=j+1) begin
                if(!pending[j]) begin
                    report[j]<=0;
                    started[j]<=0;
                    issued[j]<=0;
                    late[j]<=0;
                    sleeping[j]<=0;
                end else if(!report[j] && periods[j]!=0) begin
                    if(!started[j]) begin
                        started[j]<=1;
                        origin[j]<=phase;
                        left[j]<=periods[j];
                    end else if(phase==origin[j]) begin
                        if(left[j]==1) begin
                            left[j]<=periods[j];
                            if(!issued[j]) late[j]<=1;
                            issued[j]<=0;
                            sleeping[j]<=0;
                        end else left[j]<=left[j]-1'b1;
                    end
                end
            end
            if(packet_start && periods[bank]!=0) begin
                issued[bank]<=1;
                // Split retries reopen at the SOF of their assigned slot.
                origin[bank]<=paths[bank]!=0 ? 13'd7499 : phase;
                left[bank]<=periods[bank];
            end
            if(retry_wait && periods[bank]!=0)
                sleeping[bank]<=issued[bank] && !(phase==origin[bank] && left[bank]==1);
            if(result_valid) begin
                terminal[bank]<={late[bank],detail,result_code,actual};
                report[bank]<=1;
            end
            if(!byte_sync[1]) byte_ack<=0;
            else if(!byte_ack) begin
                if(writing) byte_ack<=stage_ready;
                else if(read_valid) begin
                    snapshot<=read_byte;
                    byte_ack<=1;
                end
            end
        end
    end

    // Root control remains accessible with every bank occupied or the
    // returned clock stopped. Hold request through observed busy.
    (* ASYNC_REG="TRUE" *) reg [4:0] root_meta, root_sync;
    wire [10:0] index=adr[10:0];
    wire [15:0] value=dat_w[15:0];
    wire root_reset=index==16 && value==1 && enabled && !root_request &&
                    root_sync[0] && !root_sync[1] && !root_sync[2] && !clock_fault;
    reg was_up;
    wire invalidate=was_up && (!root_sync[4] || clock_fault || root_request);
    always @(posedge sys_clk) begin
        if(sys_rst) begin
            root_meta<=0; root_sync<=0; root_request<=0; was_up<=0;
        end else begin
            root_meta<={port_up,port_detached,port_failed,port_busy,port_attached};
            root_sync<=root_meta;
            was_up<=root_sync[4] && !clock_fault && !root_request;
            if(stop || clock_fault || root_sync[1] || root_sync[2] || !root_sync[0])
                root_request<=0;
            else if(accepted && we && root_reset) root_request<=1;
        end
    end

    // Bundled snapshot, held until acknowledged in sys. Never stall USB.
    reg [63:0] trace_usb, trace_sys;
    reg [31:0] last_result;
    reg trace_req, trace_ack;
    (* ASYNC_REG="TRUE" *) reg [1:0] trace_return, trace_forward;
    reg [6:0] packets;
    always @(posedge usb_clk or posedge exec_reset)
        if(exec_reset) begin trace_req<=0; trace_return<=0; packets<=0; last_result<=0; end
        else begin
            trace_return<={trace_return[0],trace_ack};
            if(tx_valid && tx_ready && tx_last) packets<=packets+1'b1;
            if(result_valid)
                last_result<={1'b1,tag[10:0],bank,detail,result_code,actual};
            if(trace_req==trace_return[1]) begin
                trace_usb<={last_result,packets,microframe,pc};
                trace_req<=!trace_req;
            end
        end
    always @(posedge sys_clk)
        if(sys_rst || !root_sync[4] || !enabled) begin
            trace_forward<=0; trace_ack<=0; trace_sys<=0;
        end else begin
            trace_forward<={trace_forward[0],trace_req};
            if(trace_forward[1]!=trace_ack) begin
                trace_sys<=trace_usb; trace_ack<=trace_forward[1];
            end
        end
    wire ready=enabled && !root_sync[1] && !clock_fault && !root_request && root_sync[4] && online_sync[1] && !(&generation);
    wire busy=byte_req || reply_sync[1];
    wire complete=owned && report_sync[slot];
    wire idle=ready && !owned && !releasing && !busy && !fault_sync[1];
    wire valid_mps=value==8 || value==16 || value==32 || value==64 || value==512;
    wire valid_path=path==0 || ((speed==1 || speed==2) &&
        path[11:5]!=0 && path[4:2]>=1 && path[4:2]<=4 && mps<=64 &&
        (speed!=2 || (mps==8 && (kind==0 || periods[slot]!=0))) &&
        (periods[slot]==0 || (!(&occupied) && periods[slot][2:0]==0)));
    wire admissible=valid_path && (&fields[slot]) && compatible && (slot<2 || length<=64) &&
        (periods[slot]==0 || (kind==1 && mps<=64)) && kind!=3 &&
        (kind==0 ? endpoint==0 && mps<=64 && !ep0_busy && setup_owner==slot && (&setup_fields) :
                   endpoint!=0 && length<=mps) &&
        (kind==2 ? staged==length : staged==0);
    wire configure=idle && staged==0 && (
        (index==1 && value[13:11]!=7 && value[15:14]!=3) ||
        (index==2 && valid_mps) || (index==3 && value<=512) ||
        (index>=4 && index<=7 && kind==0) || (index==14 && value<256) || (index==15 && value<4096));
    wire submit=index==8 && value==1 && idle && admissible;
    wire cancel=index==8 && value==2 && owned && !complete && !cancelling;
    wire retire=index==8 && value==3 && published && !busy;
    wire discard=index==8 && value==4 && idle;
    wire stage=index[10:9]==1 && idle && kind==2 && (&fields[slot]) && (slot<2 || length<=64) &&
               staged<length && index[8:0]==staged && value<256;
    wire fetch=index==9 && published && !busy && value<terminal[slot][9:0];
    wire select_slot=index==13 && value<7 && !busy && enabled;
    wire valid_write=dat_w[31:16]==generation &&
        (root_reset || select_slot || configure || submit || cancel || retire || discard || stage || fetch);
    wire valid_read=index==16 || index==17 || index==18 || index==0 || index==13 || index==12 || (index==10 && published) ||
                    (index==11 && published && byte_valid && !busy);
    wire access=app && cyc && stb && !sys_rst;
    wire accepted=access && sel==15 && cti==0 && bte==0 &&
                  (we ? valid_write : valid_read);
    assign ack=app ? accepted : loader_ack;
    assign err=app ? access && !accepted : loader_err || (cyc && stb && !loader_access && !sys_rst);
    // Each terminal record stays stable through synchronized retirement.
    // Publication follows the two synchronizer stages by one system cycle.
    assign dat_r=!app ? (loader_access ? loader_data : 0) : !accepted || we ? 0 :
        index==16 ? {generation,9'b0,root_request,clock_fault,root_sync} :
        index==17 ? trace_sys[31:0] : index==18 ? trace_sys[63:32] : index==0 ?
        {generation,7'b0,byte_valid,fault_sync[1],cancelling,releasing,busy,
         published,owned,idle,ready} :
        index==12 ? {generation,6'b0,staged} :
        index==13 ? {15'b0,publications,owners,slot} :
        index==10 ? {14'b0,terminal[slot]} : {generation,8'b0,returned};


    integer i;
    initial for(i=0;i<7;i=i+1) epochs[i]=0;
    always @(posedge sys_clk) begin
        if(sys_rst || stop || !enabled || invalidate || clock_fault) begin
            enabled<=sys_rst || stop ? 0 : enabled || launch;
            slot<=1;
            online_sync<=0; report_meta<=0; report_sync<=0;
            reply_sync<=0; fault_sync<=0;
            owners<=0; releases<=0; cancels<=0; publications<=0;
            byte_req<=0; byte_valid<=0; bound<=0;
            ep0_busy<=0; setup_fields<=0; setup_owner<=0;
            for(i=0;i<7;i=i+1) begin
                paths[i]<=0; fields[i]<=0; cursors[i]<=0; periods[i]<=0;
                if((launch || invalidate) && !sys_rst && !(&epochs[i])) epochs[i]<=epochs[i]+1'b1;
            end
        end else begin
            online_sync<={online_sync[0],online};
            report_meta<=report; report_sync<=report_meta;
            reply_sync<={reply_sync[0],byte_ack};
            fault_sync<={fault_sync[0],fault};
            publications<=publications | (owners & report_sync);
            releases<=releases & report_sync;
            if(byte_req && reply_sync[1]) begin
                byte_req<=0;
                if(writing) cursors[slot]<=staged+1'b1;
                else begin
                    returned<=snapshot;
                    byte_valid<=1;
                end
            end
            if(accepted && we) begin
                if(select_slot) begin
                    slot<=value[2:0];
                    byte_valid<=0;
                end
                if(configure) begin
                    if(index<=3) fields[slot][index-1]<=1;
                    case(index)
                        1: routes[slot]<=value;
                        2: sizes[slot]<=value[9:0];
                        3: lengths[slot]<=value[9:0];
                        15: paths[slot]<=value;
                        14: periods[slot]<=value[7:0];
                        default: begin
                            setup[index[1:0]*16 +: 16]<=value;
                            setup_owner<=slot;
                            setup_fields<=(setup_owner==slot ? setup_fields : 4'b0) |
                                          (4'b1<<index[1:0]);
                        end
                    endcase
                end
                if(stage || fetch) begin
                    byte_req<=1;
                    writing<=stage;
                    byte_valid<=0;
                    offset<=stage ? index[8:0] : value[8:0];
                    payload<=value[7:0];
                end
                if(submit) begin
                    windows[slot]<=available;
                    owners[slot]<=1;
                    bound[pipe_num]<=1;
                    binding[pipe_num]<=config_word;
                    if(kind==0) begin
                        ep0_busy<=1;
                        active_setup<=setup;
                    end
                end
                if(cancel) cancels[slot]<=1;
                if(retire || discard) begin
                    owners[slot]<=0;
                    releases[slot]<=retire;
                    cancels[slot]<=0;
                    publications[slot]<=0;
                    fields[slot]<=0;
                    byte_valid<=0;
                    cursors[slot]<=0;
                    paths[slot]<=0; periods[slot]<=0;
                    epochs[slot]<=generation+1'b1;
                    if(setup_owner==slot) setup_fields<=0;
                    if(retire && kind==0) ep0_busy<=0;
                end
            end
        end
    end
endmodule
