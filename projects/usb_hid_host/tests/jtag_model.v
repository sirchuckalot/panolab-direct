// SPDX-License-Identifier: GPL-3.0-or-later
// The Spartan-6 JTAG port, for simulation: the standard 16-state TAP, IDCODE, BYPASS and USER1.
// BSCAN outputs and TDO change on the falling edge of TCK (UG380).
`timescale 1ns/1ps
module BSCAN_SPARTAN6 #(parameter JTAG_CHAIN = 1) (
    input TDO, output reg CAPTURE = 0, output RESET, output SEL, output reg SHIFT = 0,
    output TCK, output TDI, output TMS, output reg UPDATE = 0
);
    // Pins, driven from outside by the testbench
    reg tck = 0, tms = 1, tdi = 0, tdo = 1;

    localparam [3:0] TLR = 0, RTI = 1, SDR = 2, CDR = 3, SHD = 4, E1D = 5, PDR = 6, E2D = 7, UDR = 8,
                     SIR = 9, CIR = 10, SHI = 11, E1I = 12, PIR = 13, E2I = 14, UIR = 15;
    localparam [5:0] USER1 = 6'h02, IDCODE = 6'h09;
    reg [3:0]  st = TLR;
    reg [5:0]  ir = IDCODE, irs = 0;
    reg [31:0] dr = 0;

    assign TCK = tck, TMS = tms, TDI = tdi, SEL = (ir == USER1), RESET = (st == TLR);

    always @(posedge tck)
        case (st)
            TLR: st <= tms ? TLR : RTI;
            RTI, UDR, UIR: st <= tms ? SDR : RTI;
            SDR: st <= tms ? SIR : CDR;
            CDR: begin dr <= (ir == IDCODE) ? 32'h4401D093 : 32'd0; st <= tms ? E1D : SHD; end
            SHD: begin
                dr <= (ir == IDCODE) ? {tdi, dr[31:1]} : {31'd0, tdi};
                st <= tms ? E1D : SHD;
            end
            E1D: st <= tms ? UDR : PDR;
            PDR: st <= tms ? E2D : PDR;
            E2D: st <= tms ? UDR : SHD;
            SIR: st <= tms ? TLR : CIR;
            CIR: begin irs <= 6'h35; st <= tms ? E1I : SHI; end
            SHI: begin irs <= {tdi, irs[5:1]}; st <= tms ? E1I : SHI; end
            E1I: st <= tms ? UIR : PIR;
            PIR: st <= tms ? E2I : PIR;
            E2I: st <= tms ? UIR : SHI;
        endcase
    always @(negedge tck) begin
        if (st == TLR) ir <= IDCODE;
        if (st == UIR) ir <= irs;
        CAPTURE <= (st == CDR);
        SHIFT   <= (st == SHD);
        UPDATE  <= (st == UDR);
        tdo     <= (st == SHI) ? irs[0] : (st == SHD) ? (SEL ? TDO : dr[0]) : 1'b1;
    end
endmodule

// The flip-flop LiteX uses to synchronize resets
module FDPE #(parameter INIT = 1'b1) (input C, CE, D, PRE, output reg Q = INIT);
    always @(posedge C or posedge PRE) if (PRE) Q <= 1'b1; else if (CE) Q <= D;
endmodule
