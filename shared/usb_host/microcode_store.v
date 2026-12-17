// SPDX-License-Identifier: GPL-3.0-or-later
module microcode_store(
    input wire sys_clk, sys_rst, usb_clk, quiescent, abort_upload,
    input wire [10:0] pc,
    output wire [17:0] instruction,
    output wire fetch_valid, exec_reset, halt_request,
    input wire cyc, stb, we,
    input wire [3:0] sel,
    input wire [2:0] cti,
    input wire [1:0] bte,
    input wire [12:0] adr,
    input wire [31:0] dat_w,
    output wire [31:0] dat_r,
    output wire ack, err
);
    localparam WAIT_HALT=0, HELD=1, LOAD=2, CHECK=3, VERIFIED=4,
               VALID=5, STARTING=6, RUNNING=7;
    localparam BEGIN_LOAD=1, VALIDATE=2, RELEASE=3, STOP=4, ABORT=5;
    reg [2:0] state;
    reg [10:0] cursor;
    // Metadata survives warm reset. Never wrap into an old session.
    reg [13:0] generation = 0;
    reg run;
    (* ASYNC_REG="TRUE" *) reg [1:0] reset_pipe;
    always @(posedge usb_clk or posedge sys_rst)
        if (sys_rst) reset_pipe <= 3;
        else reset_pipe <= {reset_pipe[0],1'b0};

    (* ASYNC_REG="TRUE" *) reg [1:0] run_pipe, held_pipe;
    reg held, stopped, fetched;
    assign halt_request = !run_pipe[1];
    assign exec_reset = reset_pipe[1] || stopped;
    assign fetch_valid = fetched && !exec_reset;
    // Return held only after reset has taken effect and fetch is disabled.
    always @(posedge usb_clk or posedge reset_pipe[1]) begin
        if (reset_pipe[1]) begin
            run_pipe <= 0;
            stopped <= 1;
            held <= 0;
            fetched <= 0;
        end else begin
            run_pipe <= {run_pipe[0],run};
            fetched <= !stopped;
            if (!halt_request) begin
                stopped <= 0;
                held <= 0;
            end else if (quiescent) begin
                stopped <= 1;
                held <= stopped;
            end
        end
    end
    always @(posedge sys_clk)
        if (sys_rst) held_pipe <= 0;
        else held_pipe <= {held_pipe[0],held};

    reg [17:0] ram [0:2047];
    reg [17:0] fetched_word, read_word;
    always @(posedge usb_clk)
        if (!exec_reset) fetched_word <= ram[pc];
    assign instruction = fetch_valid ? fetched_word : 0;

    wire request = cyc && stb && !sys_rst;
    wire classic = sel == 15 && cti == 0 && bte == 0;
    wire tagged_word = dat_w[31:18] == generation;
    wire status_read = !we && adr == 0;
    wire command = we && adr == 0 && tagged_word;
    wire begin_load = command && dat_w[17:0] == BEGIN_LOAD &&
                      state == HELD && generation != 14'h3fff;
    wire validate = command && dat_w[17:0] == VALIDATE && state == VERIFIED;
    wire launch = command && dat_w[17:0] == RELEASE && state == VALID;
    wire stop = command && dat_w[17:0] == STOP && state == RUNNING;
    wire cancel = command && dat_w[17:0] == ABORT &&
                  state >= LOAD && state <= VALID;
    wire data_access = we && tagged_word && held_pipe[1] && adr[10:0] == cursor;
    wire load_word = data_access && adr[12:11] == 1 && state == LOAD;
    wire compare_word = data_access && adr[12:11] == 2 && state == CHECK;
    // Only expose a complete, halted image at the current verification index.
    wire readback = !we && held_pipe[1] && state == CHECK &&
                    adr[12:11] == 2 && adr[10:0] == cursor;
    reg pending, pending_write, read_done;
    reg [17:0] expected;
    // Cursor and generation cannot advance while waiting. Decode both again
    // on completion, including the write tag. DAT_W is irrelevant on reads.
    wire stable_request = pending_write ?
        (compare_word && dat_w[17:0] == expected) : readback;
    wire issue = request && classic && !pending && !abort_upload &&
                 (readback || (compare_word && read_done));
    wire allowed = pending ?
        (!abort_upload && stable_request && (!pending_write || read_word == expected)) :
        (status_read || stop || (!abort_upload &&
         (begin_load || validate || launch || cancel || load_word)));
    assign ack = request && classic && allowed;
    assign err = request && !issue && !ack;
    assign dat_r = ack && readback ? {14'b0,read_word} :
                                    {generation,4'b0,cursor,state};

    always @(posedge sys_clk) begin
        if (ack && load_word) ram[cursor] <= dat_w[17:0];
        if (issue) begin
            read_word <= ram[cursor];
            pending_write <= we;
            expected <= dat_w[17:0];
        end
    end

    always @(posedge sys_clk) begin
        pending <= issue;
        if (sys_rst || state != CHECK || abort_upload || (ack && we))
            read_done <= 0;
        else if (ack && readback)
            read_done <= 1;
        if (sys_rst) begin
            run <= 0;
            state <= WAIT_HALT;
            cursor <= 0;
            pending <= 0;
        end else if (state == WAIT_HALT && held_pipe[1])
            state <= HELD;
        else if (state == STARTING && !held_pipe[1])
            state <= RUNNING;
        else if ((abort_upload && state >= LOAD && state <= VALID) ||
                 (ack && cancel) || (pending && !ack)) begin
            state <= HELD;
            cursor <= 0;
        end else if (ack && we) begin
            if (begin_load) begin
                generation <= generation + 1'b1;
                state <= LOAD;
                cursor <= 0;
            end else if (load_word || compare_word) begin
                cursor <= cursor + 1'b1;
                if (&cursor) state <= load_word ? CHECK : VERIFIED;
            end else if (validate) state <= VALID;
            else if (launch) begin
                run <= 1;
                state <= STARTING;
            end else if (stop) begin
                run <= 0;
                state <= WAIT_HALT;
            end
        end
    end
endmodule
