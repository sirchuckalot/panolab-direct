// SPDX-License-Identifier: GPL-3.0-or-later
// USB3300, returned 60 MHz clock. The BSP registers STP and owns DATA.T.
// US scales only the long reset/chirp intervals in functional simulation.
module g2_ulpi_host #(parameter US=60)(
    input wire clk, rst, dir, nxt, request, run,
    input wire [7:0] data,
    output reg [7:0] drive,
    output wire stop,
    output wire attached, busy, failed,
    output reg high_speed,
    output reg detached,
    input wire tx_valid, tx_last, adapter_abort,
    input wire [7:0] tx_byte,
    output wire tx_ready,
    output reg rx_valid, rx_last, rx_error,
    output reg [7:0] rx_byte
);
    localparam INIT=0, WAIT_J=1, RESET=2, LISTEN=3, START=5,
               TRAIN=6, END_KJ=7, NORMAL=8, RECOVER=9, UP=10, FAIL=11,
               WRITE=12, FINISH=13, DRAIN=14;
    reg [3:0] state, next_state;
    reg [7:0] mode;
    reg [21:0] elapsed;
    reg [17:0] duration;
    reg [10:0] watchdog;
    reg [1:0] line;
    reg prev_dir, qualified, j_phase, transmitting, buffered;
    reg [7:0] tail;
    reg [3:0] gap;
    reg connected;
    wire cmd=dir && prev_dir && !nxt;
    wire disconnect=cmd && data[5:4]==2'b10;
    wire [1:0] lines=cmd ? data[1:0] : line;
    wire link=!dir && !prev_dir;
    assign attached=connected;
    // Registered because this also fences the engine reset tree.
    reg recovered;
    assign busy=state!=WAIT_J && state!=FAIL && (state!=UP || !recovered);
    assign failed=state==FAIL;
    wire packet=high_speed && run && !request && !adapter_abort && gap==0;
    assign tx_ready=packet && link && nxt && tx_valid;
    wire terminate=transmitting && (!packet || !tx_valid);
    wire end_train=state==TRAIN && duration==50*US-1 && j_phase &&
                   elapsed>=50000*US;
    assign stop=!dir && ((state==WRITE && nxt) || end_train ||
                         (tx_ready && tx_last) || terminate);
    always @* begin
        drive=0;
        if(!prev_dir) case(state)
            INIT, RESET, NORMAL: drive=8'h84;
            WRITE: drive=mode;
            START: drive=8'h40;
            TRAIN: drive=j_phase ? 8'hff : 8'h00;
            UP: if(packet && tx_valid)
                drive=transmitting ? tx_byte : {4'h4,tx_byte[3:0]};
            default: drive=0;
        endcase
    end

    // Delay one byte until its successor or RxActive deassertion. A DIR
    // transition is turnaround, never a byte. RxEvent 11 is RxError.
    always @(posedge clk or posedge rst) begin
        if(rst) begin
            prev_dir<=1; line<=0; rx_valid<=0; rx_last<=0; rx_error<=0;
            buffered<=0; transmitting<=0; gap<=0; tail<=0; rx_byte<=0;
        end else begin
            prev_dir<=dir;
            if(cmd) line<=data[1:0];
            rx_valid<=0; rx_last<=0; rx_error<=0;
            if(gap!=0) gap<=gap-1'b1;
            if(!high_speed || !run || request || adapter_abort) begin
                buffered<=0; transmitting<=0; gap<=0;
            end else begin
                if(tx_ready) begin
                    transmitting<=!tx_last;
                    if(tx_last) gap<=6;
                end
                if(dir && transmitting) begin
                    transmitting<=0; rx_error<=1;
                end
                if(cmd && data[5:4]==3) begin
                    rx_error<=1; buffered<=0;
                end else if(dir && prev_dir && nxt) begin
                    rx_valid<=buffered; rx_byte<=tail;
                    buffered<=1; tail<=data;
                end else if(buffered && (!dir || (cmd && !data[4]))) begin
                    rx_valid<=1; rx_last<=1; rx_byte<=tail; buffered<=0;
                    gap<=3;
                end
            end
        end
    end

    // Function Control only. SuspendM stays set. Leave OTG pulldowns
    // and all VBUS controls at their board startup defaults.
    always @(posedge clk or posedge rst) begin
        if(rst) begin
            high_speed<=0; recovered<=0; state<=INIT; elapsed<=0; duration<=0; connected<=0;
            detached<=0; qualified<=0; watchdog<=0; j_phase<=0;
        end else begin
            elapsed<=elapsed+1'b1;
            watchdog<=0;
            case(state)
                INIT,RESET,NORMAL: if(link && nxt) begin
                    mode<=state==INIT ? 8'h41 : state==NORMAL ? 8'h40 : 8'h50;
                    next_state<=state==INIT ? WAIT_J : state==RESET ? LISTEN :
                                RECOVER;
                    state<=WRITE;
                end
                WRITE: if(dir) state<=FAIL;
                       else if(nxt) state<=FINISH;
                FINISH: begin
                    state<=next_state;
                    if(next_state==LISTEN || next_state==RECOVER) elapsed<=0;
                end
                WAIT_J: begin
                    connected<=lines==1;
                    if(request && connected && lines==1) begin
                        state<=RESET; duration<=0; qualified<=0; detached<=0;
                    end
                end
                LISTEN: begin
                    if(lines==2) begin
                        if(duration>=US*2-1) qualified<=1;
                        else duration<=duration+1'b1;
                    end else if(qualified && lines==0) state<=START;
                    else duration<=0;
                    if(elapsed>=7000*US) state<=FAIL;
                end
                START: if(link && nxt) begin state<=TRAIN; duration<=0; j_phase<=0; end
                TRAIN: begin
                    if(dir) state<=FAIL;
                    else if(duration==50*US-1) begin
                        duration<=0; j_phase<=!j_phase;
                        if(end_train) state<=END_KJ;
                    end else duration<=duration+1'b1;
                end
                END_KJ: state<=NORMAL;
                // Release the SOF engine inside the post-chirp window.
                // Keep application admission closed for reset recovery.
                RECOVER: if(elapsed>=150*US && !request) begin
                    state<=UP; high_speed<=1; elapsed<=0; recovered<=0;
                end
                UP: begin
                    if(elapsed>=10000*US) recovered<=1;
                    if(request || !run) begin
                        high_speed<=0; state<=run ? DRAIN : INIT;
                    end
                end
                DRAIN: if(!transmitting && gap==0 && link) begin
                    state<=RESET; qualified<=0; duration<=0;
                end
                default: state<=FAIL;
            endcase
            if(state==INIT || state==RESET || state==NORMAL ||
               state==WRITE || state==START || state==DRAIN) begin
                watchdog<=watchdog+1'b1;
                if(&watchdog) state<=FAIL;
            end
            if(disconnect && (state==UP || state==RECOVER || state==DRAIN)) begin
                high_speed<=0; connected<=0; detached<=1; state<=INIT;
            end
        end
    end
endmodule
