// SPDX-License-Identifier: GPL-3.0-or-later
// The Pano G2's USB3300 and hub chip: clocks, reset order and pads. No USB logic.
//
//   125 MHz board clock -> 24 MHz to both chips -> USB3300 makes 60 MHz -> aligned clk60 for the core
//
// Order after power-up or a lost clock: 24 MHz on, 60 MHz aligned, USB3300 out of reset, core, hub.
// Clocks and pins as proven on the board with the register test (platform branch, R1.4).
module g2_usb3300 (
    input  wire       ref125,
    // Chips
    output wire       ref24_pad, phy_reset, hub_reset_n, stp,
    input  wire       clkout, dir, nxt,
    inout  wire [7:0] data,
    // Core, all in clk60
    output wire       clk60, rst_n, watch24,    // watch24: the 24 MHz is locked, for a recorder
    output wire       core_dir, core_nxt,
    output wire [7:0] core_di,
    input  wire       core_stp,
    input  wire [7:0] core_do
);
    // ---- 24 MHz for the USB3300 and the hub ----
    // From a PLL: the USB3300's datasheet asks for a clean reference (6.3). Same PLL and numbers as Skip Hansen's
    // panog2_usb on this board: 125 / 5 * 24 = 600 MHz, / 25 = 24.
    wire pll24, feedback24, feedback24_buf, lock24, ref24;
    PLL_BASE #(.BANDWIDTH("OPTIMIZED"), .CLK_FEEDBACK("CLKFBOUT"), .COMPENSATION("SYSTEM_SYNCHRONOUS"),
               .CLKIN_PERIOD(8.0), .REF_JITTER(0.010), .DIVCLK_DIVIDE(5), .CLKFBOUT_MULT(24), .CLKFBOUT_PHASE(0.0),
               .CLKOUT0_DIVIDE(25), .CLKOUT0_DUTY_CYCLE(0.5), .CLKOUT0_PHASE(0.0)) gen24 (
        .CLKIN(ref125), .CLKFBIN(feedback24_buf), .CLKFBOUT(feedback24), .RST(1'b0),
        .CLKOUT0(pll24), .CLKOUT1(), .CLKOUT2(), .CLKOUT3(), .CLKOUT4(), .CLKOUT5(), .LOCKED(lock24));
    BUFG bufb24 (.I(feedback24), .O(feedback24_buf));
    BUFG buf24 (.I(pll24), .O(ref24));
    assign watch24 = lock24;
    wire stop = !lock24;
    ODDR2 #(.DDR_ALIGNMENT("NONE"), .INIT(1'b0), .SRTYPE("ASYNC")) out24 (
        .C0(ref24), .C1(~ref24), .CE(1'b1), .D0(1'b1), .D1(1'b0), .R(stop), .S(1'b0), .Q(ref24_pad));

    // After the 24 MHz starts: align clk60 at 2.7 ms, release the USB3300 at 5.5 ms.
    // A DCM that lost its lock has to be reset (DS162, DLL jitter note), so then all of this starts over.
    wire lock60;
    reg [17:0] t = 0;
    reg        align_rst = 1;
    (* ASYNC_REG = "TRUE" *) reg [2:0] locked = 0;
    always @(posedge ref24 or posedge stop)
        if (stop) begin
            t         <= 0;
            align_rst <= 1;
            locked    <= 0;
        end else begin
            locked    <= {locked[1:0], lock60};
            align_rst <= !(t[16] || t[17]);
            if (t[17] && !locked[2]) t <= 0;
            else if (!(&t[17:16]))   t <= t + 1'b1;
        end

    // ---- 60 MHz back from the USB3300, aligned to its pin so data is sampled at the right moment ----
    // And 9/256 of a clock earlier, 0.586 ns. In 28 builds the pins had 1.175 ns to spare on the way in and 0.050 on the way out.
    // This shares it evenly, 0.589 and 0.636, without touching the core or its place.
    wire divclk, clk0, feedback;
    BUFIO2 #(.DIVIDE_BYPASS("TRUE"), .DIVIDE(1)) in60 (.I(clkout), .DIVCLK(divclk));
    DCM_SP #(.CLK_FEEDBACK("1X"), .CLKIN_PERIOD(16.667), .DESKEW_ADJUST("SYSTEM_SYNCHRONOUS"),
             .CLKOUT_PHASE_SHIFT("FIXED"), .PHASE_SHIFT(-9)) align60 (
        .CLKIN(divclk), .CLKFB(feedback), .CLK0(clk0), .RST(align_rst),
        .DSSEN(1'b0), .PSCLK(1'b0), .PSEN(1'b0), .PSINCDEC(1'b0), .LOCKED(lock60));
    BUFG buf60 (.I(clk0), .O(clk60));
    BUFIO2FB #(.DIVIDE_BYPASS("TRUE")) back60 (.I(clk60), .O(feedback));

    // ---- Reset order, counted in clk60 ----
    wire hold = !t[17] || !lock60;
    (* ASYNC_REG = "TRUE" *) reg [1:0] go = 0;
    reg [16:0] n = 0;
    always @(posedge clk60 or posedge hold)
        if (hold) begin
            go <= 0;
            n  <= 0;
        end else begin
            go <= {go[0], 1'b1};
            if (go[1] && !n[16]) n <= n + 1'b1;
        end
    reg core_on = 0, hub_on = 0;
    always @(posedge clk60 or posedge hold)
        if (hold) {core_on, hub_on} <= 0;
        else begin
            if (n[4])  core_on <= 1;    // 16 clocks after the USB3300
            if (n[16]) hub_on  <= 1;    // 1 ms after the core
        end
    assign phy_reset   = !go[1];
    assign rst_n       = core_on;
    assign hub_reset_n = hub_on;

    // ---- Pads. DIR says who owns the bus (USB3300 datasheet, 6.1.2), and we have to let go within the same clock ----
    // So the DIR pin goes straight to the data pins. With a LUT in between, its place decided: 9.0 to 9.1 ns next to the pins,
    // 10.5 and more when ISE put it elsewhere, and 9.158 is the limit. Both ends are pins now, and nothing in between can move.
    // The core's own ulpi_data_oe waits one clock longer after DIR falls. In that clock nobody looks at the data.
    assign core_dir = dir, core_nxt = nxt, stp = core_stp;
    genvar i;
    generate for (i = 0; i < 8; i = i + 1) begin : pads
        IOBUF pad (.I(core_do[i]), .T(dir), .IO(data[i]), .O(core_di[i]));
    end endgenerate
endmodule
