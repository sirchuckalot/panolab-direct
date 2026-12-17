// SPDX-License-Identifier: GPL-3.0-or-later
module g2_usb_board(
    input sys, sys_rst, reference, source_ok, restart, busy, failed, permit,
    input reset_hold, caught, output pad_clear,
    input clkout, dir, nxt, link_reset, link_oe, link_stp,
    input [7:0] tx, inout [7:0] data, output [7:0] rx,
    input command_fire, command_write, input [6:0] observe_addr,
    output [31:0] observe_data,
    output ulpi, ref_pad, phy_reset, hub_n, stp, healthy, ready, fault
);
    wire reset = sys_rst || !source_ok || restart;
    reg [15:0] stable = 0;
    always @(posedge reference or posedge reset)
        if (reset) stable <= 0;
        else stable <= {stable[14:0],1'b1};
    wire fx, locked;
    (* KEEP="TRUE" *) wire ref24;
    wire [2:1] status;
    DCM_CLKGEN #(.CLKFX_MULTIPLY(24), .CLKFX_DIVIDE(125),
        .CLKIN_PERIOD(8.0), .SPREAD_SPECTRUM("NONE")) generator(
        .CLKIN(reference), .RST(!stable[15]), .FREEZEDCM(1'b0),
        .PROGCLK(1'b0), .PROGEN(1'b0), .PROGDATA(1'b0),
        .CLKFX(fx), .LOCKED(locked), .STATUS(status));
    BUFG forward_buffer(.I(fx), .O(ref24));
    // UG382 Fig 1-40, 2-3, 2-11. Keep the heartbeat upstream of CLK0.
    wire divclk, clk0, feedback, dll_locked;
    wire [7:0] dll_status;
    (* KEEP="TRUE" *) wire raw_return;
    BUFIO2 #(.DIVIDE_BYPASS("TRUE"), .DIVIDE(1)) return_input(
        .I(clkout), .DIVCLK(divclk));
    BUFG heartbeat_buffer(.I(divclk), .O(raw_return));
    (* ASYNC_REG="TRUE" *) reg [3:0] dll_reset = 4'hf;
    // Residual CLKOUT edges during forward reacquisition belong to the old boot.
    wire hold_dll = !healthy;
    always @(posedge raw_return or posedge hold_dll)
        if (hold_dll) dll_reset <= 4'hf;
        else dll_reset <= {dll_reset[2:0],1'b0};
    DCM_SP #(.CLK_FEEDBACK("1X"), .CLKIN_PERIOD(16.667),
        .DESKEW_ADJUST("SYSTEM_SYNCHRONOUS"),
        .CLKOUT_PHASE_SHIFT("NONE"), .PHASE_SHIFT(0)) deskew(
        .CLKIN(divclk), .CLKFB(feedback), .CLK0(clk0), .RST(dll_reset[3]),
        .DSSEN(1'b0), .PSCLK(1'b0), .PSEN(1'b0), .PSINCDEC(1'b0),
        .LOCKED(dll_locked), .STATUS(dll_status));
    BUFG return_buffer(.I(clk0), .O(ulpi));
    BUFIO2FB #(.DIVIDE_BYPASS("TRUE")) return_feedback(.I(ulpi), .O(feedback));

    // LOCKED alone may stay high on clock loss. Stretch even brief losses
    // through the sys synchronizer so release cannot race the sticky fault.
    wire dll_bad = reset || dll_reset[3] || !dll_locked || dll_status[1];
    (* ASYNC_REG="TRUE" *) reg [2:0] dll_pipe = 0;
    always @(posedge sys or posedge dll_bad)
        if (dll_bad) dll_pipe <= 0;
        else dll_pipe <= {dll_pipe[1:0],1'b1};
    reg dll_seen = 0, dll_fault = 0;
    always @(posedge sys)
        if (sys_rst || restart) begin
            dll_seen <= 0;
            dll_fault <= 0;
        end else if (dll_pipe[2]) dll_seen <= 1;
        else if (dll_seen) dll_fault <= 1;

    wire unlocked = reset || !stable[15] || !locked || |status;
    (* ASYNC_REG="TRUE" *) reg [2:0] lock_pipe = 0;
    always @(posedge sys or posedge unlocked)
        if (unlocked) lock_pipe <= 0;
        else lock_pipe <= {lock_pipe[1:0],1'b1};
    reg [20:0] deadline = 0;
    reg seen = 0, timeout = 0, last = 0;
    always @(posedge sys)
        if (sys_rst || restart) begin
            deadline <= 0; last <= 0; seen <= 0; timeout <= 0;
        end else if (lock_pipe[2]) seen <= 1;
        else if (seen || last) timeout <= 1;
        else begin
            last <= deadline == 21'd1249998;
            deadline <= deadline + 1'b1;
        end
    assign healthy = lock_pipe[2] && !timeout;
    // lock_pipe clears asynchronously on every unlock source.
    wire stop = !healthy;
    (* ASYNC_REG="TRUE" *) reg [1:0] start = 0;
    always @(posedge ref24 or posedge stop)
        if (stop) start <= 0;
        else start <= {start[0],1'b1};
    ODDR2 #(.DDR_ALIGNMENT("NONE"), .INIT(1'b0), .SRTYPE("ASYNC")) forward(
        .C0(ref24), .C1(~ref24), .CE(1'b1), .D0(start[1]), .D1(1'b0),
        .R(!start[1]), .S(1'b0), .Q(ref_pad));

    wire protect, idle_oe, hub_reset, guard_fault;
    wire [27:0] counts;
    wire [7:0] windows;
    wire [5:0] trip;
    g2_usb_startup #(.PAD_VETO(1)) guard(.sys(sys), .ref24(ref24), .clkout(raw_return),
        .pad_clk(ulpi), .deskew_ok(dll_pipe[2] && !dll_fault),
        .healthy(!stop && !failed), .restart(restart), .busy(busy),
        .hub_permit(permit), .dir(dir), .nxt(nxt), .phy_reset(phy_reset),
        .hub_reset(hub_reset), .protect_stp(protect), .idle_oe(idle_oe),
        .ready(ready), .fault(guard_fault), .counts(counts), .windows(windows), .trip(trip));
    assign fault = timeout || dll_fault || guard_fault;
    // Same predicate as diagnostic.safe_reset, with timeout counted once.
    // Feed only the two returned-clock reset synchronizer presets.
    assign pad_clear = reset_hold || caught || !lock_pipe[2] || timeout || dll_fault || guard_fault;
    assign hub_n = !hub_reset;
    // Protective high takes priority over the online raw DIR veto.
    // Keep the reset qualifier off the final pad LUT.
    reg stop_q = 0;
    always @(posedge ulpi or posedge link_reset)
        if (link_reset) stop_q <= 0;
        else stop_q <= link_stp;
    wire stop_drive = protect || (!dir && stop_q);
    OBUF stop_pad(.I(stop_drive), .O(stp));

    // Direct veto plus a retained async preset per T. DIR falling cannot re-enable between edges.
    // During reset drain DATA has already clocked zero behind protection.
    wire disable_async = phy_reset || dir;
    wire tristate_next = !(idle_oe && (link_reset || link_oe));
    wire [7:0] pad_oe;
    genvar i;
    generate for (i = 0; i < 8; i = i+1) begin : pads
        (* EQUIVALENT_REGISTER_REMOVAL="NO" *) reg high_z = 1;
        always @(posedge ulpi or posedge disable_async)
            if (disable_async) high_z <= 1;
            else high_z <= tristate_next;
        assign pad_oe[i] = !(dir || high_z);
        IOBUF pad(.I(tx[i]), .T(dir || high_z), .IO(data[i]), .O(rx[i]));
    end endgenerate
    // Sys evidence survives guard shutdown. Simultaneous causes share a mask.
    wire [9:0] cause = {failed, dll_seen && !dll_pipe[2],
        seen && !lock_pipe[2], last && !lock_pipe[2] && !seen, trip};
    reg [9:0] first_fault = 0;
    reg [7:0] events = 0;
    always @(posedge sys)
        if (sys_rst || restart) begin
            first_fault <= 0;
            events <= 0;
        end else begin
            if (!first_fault) first_fault <= cause;
            events <= events | {hub_n,permit,caught,failed,dll_fault,dll_pipe[2],healthy,!reset_hold};
        end

    // Four independent one-shot banks. Sample before RAM so the input
    // paths see only a capture flop. Publish only immutable complete banks.
    (* ASYNC_REG="TRUE" *) reg [1:0] clear_pipe = 3, permit_pipe = 0, hub_pipe = 0;
    always @(posedge ulpi or posedge reset)
        if (reset) clear_pipe <= 3;
        else clear_pipe <= {clear_pipe[0],1'b0};
    always @(posedge ulpi) begin
        permit_pipe <= {permit_pipe[0],permit};
        hub_pipe <= {hub_pipe[0],hub_n};
    end
    wire [3:0] trigger = {hub_pipe[1], command_fire && command_write,
                          command_fire && !command_write, !phy_reset};
    reg [15:0] sample, previous;
    reg [3:0] fire;
    always @(posedge ulpi) begin
        sample <= {hub_pipe[1],permit_pipe[1],link_reset,phy_reset,
                   pad_oe[0],stop_drive,nxt,dir,rx};
        previous <= sample;
        fire <= trigger;
    end
    wire [3:0] complete;
    (* ASYNC_REG="TRUE" *) reg [3:0] meta = 0, published = 0;
    always @(posedge sys)
        if (reset) begin meta <= 0; published <= 0; end
        else begin meta <= complete; published <= meta; end
    wire [63:0] samples;
    wire [6:0] index = observe_addr - 7'd8;
    generate for (i=0; i<4; i=i+1) begin : trace
        reg [15:0] mem [0:15];
        reg [4:0] pos = 0;
        always @(posedge ulpi or posedge clear_pipe[1])
            if (clear_pipe[1]) pos <= 0;
            else if (!pos[4] && (pos != 0 || fire[i])) pos <= pos + 1'b1;
        always @(posedge ulpi)
            if (!clear_pipe[1] && !pos[4] && (pos != 0 || fire[i]))
                mem[pos[3:0]] <= previous;
        assign complete[i] = pos[4];
        assign samples[i*16+:16] = published[i] ? mem[index[3:0]] : 16'b0;
    end endgenerate
    assign observe_data = observe_addr == 5 ? {4'b0,counts} :
                          observe_addr == 6 ? {6'b0,events,windows,first_fault} :
                          observe_addr == 7 ? {28'b0,published} :
                          {16'b0,samples[index[5:4]*16+:16]};
endmodule
