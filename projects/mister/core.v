// SPDX-License-Identifier: GPL-3.0-or-later
// A MiSTer core and the little of MiSTer's frame that it needs. The core makes its own clocks from clk. On a board they come
// out: din, dout, strobe, select and the sound belong to clk_sys, the picture to clk_video
module core (
    input  wire        clk, reset,
    output wire        clk_sys, clk_video,
    output wire        core_wait,
    output wire [15:0] din,
    input  wire [15:0] dout,
    input  wire        strobe,
    input  wire [2:0]  select,
    output wire        ce, de, vs,
    output wire [7:0]  r, g, b,
    output wire [15:0] audio_l, audio_r
);
    wire [48:0] HPS_BUS;
    assign HPS_BUS[31:16] = dout;
    assign HPS_BUS[35:33] = {select[0], select[1], strobe};
    assign HPS_BUS[48:38] = 0;
    assign clk_sys = HPS_BUS[36];
    assign {core_wait, din} = {HPS_BUS[37], HPS_BUS[15:0]};
    emu emu (.CLK_50M(clk), .RESET(reset), .HPS_BUS(HPS_BUS), .CLK_VIDEO(clk_video), .CE_PIXEL(ce), .VGA_DE(de), .VGA_VS(vs), .VGA_R(r), .VGA_G(g),
             .VGA_B(b), .AUDIO_L(audio_l), .AUDIO_R(audio_r), .OSD_STATUS(1'b0), .DDRAM_BUSY(1'b0));
endmodule
