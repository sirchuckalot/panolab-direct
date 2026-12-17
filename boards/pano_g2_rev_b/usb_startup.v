// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ps/1ps
// Logical controls only. No pads, clock synthesis, command or register engine.
// healthy includes rail, reset, Ethernet clock source and both lock interlocks.
// sys inputs: restart, busy, hub_permit (fresh, qualified, same boot).
module g2_usb_startup #(parameter PAD_VETO=0)(
    input sys, ref24, clkout, healthy, restart, busy, hub_permit, dir, nxt,
    input pad_clk, deskew_ok,
    output phy_reset, hub_reset, protect_stp, idle_oe, ready,
    output reg fault = 0,
    output reg [27:0] counts = 0,
    output reg [7:0] windows = 0,
    output [5:0] trip
);
    // One transition per two rising edges. Deliberately free-running across boots.
    reg [1:0] ref_div = 0, ret_div = 0;
    always @(posedge ref24) ref_div <= ref_div + 1'b1;
    always @(posedge clkout) ret_div <= ret_div + 1'b1;
    (* ASYNC_REG = "TRUE" *) reg [1:0] ref_sync = 0, ret_sync = 0;
    reg ref_last = 0, ret_last = 0;
    always @(posedge sys) begin
        ref_sync <= {ref_sync[0],ref_div[1]};
        ret_sync <= {ret_sync[0],ret_div[1]};
        ref_last <= ref_sync[1];
        ret_last <= ret_sync[1];
    end
    wire ref_edge = ref_last ^ ref_sync[1];
    wire ret_edge = ret_last ^ ret_sync[1];
    wire clear = !healthy || restart;
    (* ASYNC_REG = "TRUE" *) reg [1:0] arm;
    always @(posedge sys or posedge clear)
        if (clear) arm <= 0;
        else arm <= {arm[0],1'b1};

    reg [13:0] ticks;
    reg [13:0] refs, returns;
    reg [4:0] good;
    reg [5:0] ref_age, ret_age;
    reg [21:0] startup;
    reg [16:0] pending;
    reg release_ok, hub, permit_armed;
    (* ASYNC_REG = "TRUE" *) reg [1:0] started;
    // Decode one cycle early. The last two samples contribute 0, 1 or 2
    // transitions, including the edge on tick 12499 itself.
    reg [2:0] ref_range, ret_range;
    reg prev_ref, prev_ret, window_end, startup_end, pending_end;
    always @(posedge sys) begin
        ref_range <= {refs >= 14'd1195 && refs <= 14'd1201,
                      refs >= 14'd1196 && refs <= 14'd1202,
                      refs >= 14'd1197 && refs <= 14'd1203};
        ret_range <= {returns >= 14'd2993 && returns <= 14'd3003,
                      returns >= 14'd2994 && returns <= 14'd3004,
                      returns >= 14'd2995 && returns <= 14'd3005};
        prev_ref <= ref_edge;
        prev_ret <= ret_edge;
        window_end <= arm[1] && ticks == 14'd12498;
        startup_end <= arm[1] && !started[1] && startup == 22'd2499998;
        pending_end <= arm[1] && busy && pending == 17'd124998;
    end
    wire window_ok = ref_range[{1'b0,prev_ref} + ref_edge] &&
                     ret_range[{1'b0,prev_ret} + ret_edge];
    wire missing = (ref_age == 6'd31 && !ref_edge) || (ret_age == 6'd31 && !ret_edge);
    wire expired = (!started[1] && startup_end) || (busy && pending_end);
    // Mirror the inclusive final tick, independent of the acceptance logic.
    always @(posedge sys)
        if (restart) begin
            counts <= 0;
            windows <= 0;
        end else if (arm[1] && !fault && window_end) begin
            counts <= {returns + ret_edge, refs + ref_edge};
            if (!(&windows)) windows <= windows + 1'b1;
        end
    assign trip = !arm[1] || fault ? 0 : {
        release_ok && window_end && !ret_range[{1'b0,prev_ret} + ret_edge],
        release_ok && window_end && !ref_range[{1'b0,prev_ref} + ref_edge],
        release_ok && ret_age == 31 && !ret_edge,
        release_ok && ref_age == 31 && !ref_edge,
        busy && pending_end, !started[1] && startup_end};

    always @(posedge sys) begin
        if (!arm[1]) begin
            ticks <= 0; refs <= 0; returns <= 0; good <= 0;
            ref_age <= 0; ret_age <= 0; startup <= 0; pending <= 0;
            fault <= 0; release_ok <= 0; started <= 0; hub <= 0; permit_armed <= 0;
        end else if (!fault) begin
            started <= {started[0],ready};
            if (!started[1]) startup <= startup + 1'b1;
            pending <= busy ? pending + 1'b1 : 0;
            ref_age <= ref_edge ? 0 : ref_age == 31 ? 31 : ref_age + 1'b1;
            ret_age <= ret_edge ? 0 : ret_age == 31 ? 31 : ret_age + 1'b1;
            if (expired || (release_ok && missing)) fault <= 1;
            if (missing) good <= 0;
            if (window_end) begin
                ticks <= 0; refs <= 0; returns <= 0;
                if (!window_ok || missing) begin
                    good <= 0;
                    if (release_ok) fault <= 1;
                end else if (good == 15) release_ok <= 1;
                else good <= good + 1'b1;
            end else begin
                ticks <= ticks + 1'b1;
                refs <= refs + ref_edge;
                returns <= returns + ret_edge;
            end
            // A level retained across reset cannot release the hub.
            if (started[1] && !hub_permit) permit_armed <= 1;
            hub <= started[1] && permit_armed && hub_permit;
        end
    end

    // Asynchronous kill even with CLKOUT stopped. Release on returned edges only.
    // The arm flops catch even a sub-cycle clear. Keep asynchronous
    // assertion local to each release chain, including stopped clocks.
    wire link_clock = PAD_VETO ? pad_clk : clkout;
    wire kill = !arm[1] || fault || !release_ok || (PAD_VETO && !deskew_ok);
    (* ASYNC_REG = "TRUE" *) reg [1:0] release_pipe;
    reg [1:0] guard;
    reg owner, online;
    always @(posedge link_clock or posedge kill)
        if (kill) release_pipe <= 0;
        else release_pipe <= {release_pipe[0],1'b1};
    assign phy_reset = !release_pipe[1];
    always @(posedge link_clock or posedge phy_reset)
        if (phy_reset) begin
            guard <= 0;
            owner <= 0;
            online <= 0;
        end else begin
            guard <= {guard[0],1'b1};
            owner <= guard[1] && !dir;
            // First sampled idle after two protected edges starts link ownership.
            // Later PHY ownership revokes drive without restarting protection.
            if (guard[1] && !dir && !nxt) online <= 1;
        end
    assign protect_stp = !ready;
    // The BSP's T flop samples the upcoming ownership on this edge.
    // Once online, NXT cannot restart protection.
    assign idle_oe = PAD_VETO ? (guard[1] && !dir && (online || !nxt)) :
                               (!protect_stp && owner && !dir);
    assign ready = online;
    assign hub_reset = phy_reset || !hub || !hub_permit;
endmodule
