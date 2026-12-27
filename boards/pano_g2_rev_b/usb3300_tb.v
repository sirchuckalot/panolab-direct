// SPDX-License-Identifier: GPL-3.0-or-later
// Start-up order of usb3300.v, then a lost 60 MHz lock: the USB section has to come back by itself.
// The clock blocks are simple stand-ins. As in the real chip, a DCM that lost its lock needs a reset.
`timescale 1ns/1ps
module PLL_BASE #(parameter BANDWIDTH="", CLK_FEEDBACK="", COMPENSATION="", CLKIN_PERIOD=8.0, REF_JITTER=0.0,
    DIVCLK_DIVIDE=1, CLKFBOUT_MULT=1, CLKFBOUT_PHASE=0.0, CLKOUT0_DIVIDE=1, CLKOUT0_DUTY_CYCLE=0.5, CLKOUT0_PHASE=0.0)
    (input CLKIN, CLKFBIN, RST, output CLKFBOUT, CLKOUT1, CLKOUT2, CLKOUT3, CLKOUT4, CLKOUT5, output reg CLKOUT0, LOCKED);
    initial begin CLKOUT0 = 0; LOCKED = 0; #1000 LOCKED = 1; end
    always #20.833 CLKOUT0 = ~CLKOUT0;
endmodule
module DCM_CLKGEN #(parameter CLKFX_MULTIPLY=1, CLKFX_DIVIDE=1, CLKIN_PERIOD=8.0, SPREAD_SPECTRUM="")
    (input CLKIN, RST, FREEZEDCM, PROGCLK, PROGEN, PROGDATA, output reg CLKFX, LOCKED);
    initial begin CLKFX = 0; LOCKED = 0; #1000 LOCKED = 1; end
    always #20.833 CLKFX = ~CLKFX;
endmodule
module DCM_SP #(parameter CLK_FEEDBACK="", CLKIN_PERIOD=16.0, DESKEW_ADJUST="", CLKOUT_PHASE_SHIFT="", PHASE_SHIFT=0)
    (input CLKIN, CLKFB, RST, DSSEN, PSCLK, PSEN, PSINCDEC, output CLK0, output reg LOCKED);
    reg lost = 0; integer n = 0;
    initial LOCKED = 0;
    assign CLK0 = CLKIN;
    always @(posedge CLKIN or posedge RST)
        if (RST) begin n = 0; LOCKED <= 0; lost = 0; end
        else if (lost) LOCKED <= 0;
        else if (n < 1000) n = n + 1;
        else LOCKED <= 1;
endmodule
module BUFG (input I, output O); assign O = I; endmodule
module BUFIO2 #(parameter DIVIDE_BYPASS="", DIVIDE=1) (input I, output DIVCLK); assign DIVCLK = I; endmodule
module BUFIO2FB #(parameter DIVIDE_BYPASS="") (input I, output O); assign O = I; endmodule
module IOBUF (input I, T, inout IO, output O); assign IO = T ? 1'bz : I; assign O = IO; endmodule
module ODDR2 #(parameter DDR_ALIGNMENT="", INIT=0, SRTYPE="") (input C0, C1, CE, D0, D1, R, S, output Q);
    assign Q = C0 & ~R; endmodule

module usb3300_tb;
    reg clkout = 0; always #8.333 clkout = ~clkout;
    wire phy_reset, hub_n, rst_n; wire [7:0] data;
    g2_usb3300 dut (.ref125(1'b0),
`ifdef OLD
        .rst(1'b0),
`endif
        .ref24_pad(), .phy_reset(phy_reset), .hub_reset_n(hub_n), .stp(), .clkout(clkout), .dir(1'b0), .nxt(1'b0),
        .data(data), .clk60(), .rst_n(rst_n), .core_dir(), .core_nxt(), .core_di(), .core_stp(1'b0), .core_oe(1'b0),
        .core_do(8'd0));
    initial begin
        #8_000_000;
        if (phy_reset || !rst_n || !hub_n) begin $display("CLOCK TEST FAILED: did not start"); $finish; end
        dut.align60.lost = 1;
        #1_000;
        if (rst_n || hub_n || !phy_reset) begin $display("CLOCK TEST FAILED: kept running without its clock"); $finish; end
        #12_000_000;
        if (phy_reset || !rst_n || !hub_n) $display("CLOCK TEST FAILED: stayed down after a lost lock");
        else $display("CLOCK TEST PASSED: came back by itself after a lost lock");
        $finish;
    end
endmodule
