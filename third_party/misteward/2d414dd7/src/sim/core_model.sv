// This file is part of MiSTeward.
// SPDX-License-Identifier: GPL-3.0-or-later
// The part of a MiSTer core that loads a file: MiSTer's own hps_io, unchanged, and behind it a check of every byte
// of the file. It prints what arrives from keyboard, mouse and gamepads.
module core_model #(parameter WIDE = 0) (
    input  wire        clk_sys,
    output wire        hps_wide, hps_wait,
    output wire [15:0] hps_din,
    input  wire [15:0] hps_dout,
    input  wire        hps_strobe,
    input  wire [2:0]  hps_select
);
    wire [45:0] HPS_BUS;                 // Some versions have three more at the top, for the frame buffer
    wire [35:0] EXT_BUS;
    assign HPS_BUS[31:16] = hps_dout;
    assign HPS_BUS[35:33] = {hps_select[0], hps_select[1], hps_strobe};
    assign HPS_BUS[45:38] = 0;
    assign {hps_wait, hps_wide, hps_din} = {HPS_BUS[37], HPS_BUS[32], HPS_BUS[15:0]};
    assign EXT_BUS[32] = 0;
    assign EXT_BUS[15:0] = 0;

    wire [10:0] key;
    wire [24:0] mouse;
    wire [15:0] mouse_ext;
    wire [31:0] joy0, joy1;
    wire        download, wr;
    wire [15:0] index;
    wire [26:0] addr;
    wire [WIDE ? 15 : 7:0] dout;
    wire [31:0] ext;
    wire [127:0] status;
    reg         hold = 0;
    hps_io #(.CONF_STR({"TESTCORE;;", "F1,ROM,Load a file;", "O1,Aspect ratio,4:3,16:9;", "R0,Reset;",
        "J1,Fire 1,Fire 2,-,Start 1P,Coin;", "jn,A,B,Start,Select|P;", "V,v261231"}), .WIDE(WIDE)) hps_io (
        .clk_sys(clk_sys), .HPS_BUS(HPS_BUS), .EXT_BUS(EXT_BUS),
        .ps2_key(key), .ps2_mouse(mouse), .ps2_mouse_ext(mouse_ext), .joystick_0(joy0), .joystick_1(joy1),
        .ioctl_download(download), .ioctl_index(index), .ioctl_wr(wr), .ioctl_addr(addr), .ioctl_dout(dout),
        .ioctl_file_ext(ext), .ioctl_wait(hold), .status(status));

    // Files may only come while the core is in reset
    reg         reset_seen = 0;
    always @(posedge clk_sys) begin
        reset_seen <= status[0];
        if (status[0] != reset_seen) begin
            if (status[0]) $display("[core: reset]"); else $display("[core: runs]");
        end
        if (status[127:1] != 0) $fatal(1, "settings %h", status);
        if (download && !status[0]) $fatal(1, "a file while the core is running");
    end

    // What a core sees of keyboard, mouse and gamepads
    reg         key_seen = 0, mouse_seen = 0;
    reg [31:0]  joy0_seen = 0, joy1_seen = 0;
    always @(posedge clk_sys) begin
        key_seen <= key[10]; mouse_seen <= mouse[24]; joy0_seen <= joy0; joy1_seen <= joy1;
        if (key[10] != key_seen) begin
            if (key[9]) $display("[core: key %h down]", key[8:0]); else $display("[core: key %h up]", key[8:0]);
        end
        if (mouse[24] != mouse_seen)
            $display("[core: mouse buttons %b, x %0d, y %0d, wheel %0d, too far %b]", {mouse_ext[12:8], mouse[2:0]},
                     $signed({mouse[4], mouse[15:8]}), $signed({mouse[5], mouse[23:16]}), $signed(mouse_ext[7:0]),
                     mouse[7:6]);
        if (joy0 != joy0_seen) $display("[core: player 1 %b]", joy0[11:0]);
        if (joy1 != joy1_seen) $display("[core: player 2 %b]", joy1[11:0]);
        if (download && (key[10] != key_seen || mouse[24] != mouse_seen || joy0 != joy0_seen || joy1 != joy1_seen))
            $fatal(1, "input while the file is loading");
    end

    reg [1023:0] name;
    integer      file, size, r, got = 0, hold_n = 0;
    reg [7:0]    rom [0:131071], want;
    reg [63:0]   switches;
    integer      full;
    reg [15:0]   noise = 16'hBEEF;
    reg          was_loading = 0;
    initial begin
        if (!$value$plusargs("rom=%s", name)) $fatal(1, "no rom");
        file = $fopen(name, "rb"); size = $fread(rom, file);
        if (!$value$plusargs("switches=%h", switches)) $fatal(1, "no switches");
    end
    always @(posedge clk_sys) begin
        noise <= {noise[14:0], noise[15] ^ noise[13] ^ noise[12] ^ noise[10]};
        was_loading <= download;
        if (hps_strobe && hps_wait) $fatal(1, "a word although the core said wait");
        if (hold_n > 0) hold_n = hold_n - 1; else hold <= 0;
        if (download && !was_loading) got = 0;
        if (wr) begin
            if (!download || addr != got) $fatal(1, "address %0d, wanted %0d", addr, got);
            want = index == 254 ? switches[(7 - got)*8 +: 8] : rom[got];
            if (dout[7:0] != want) $fatal(1, "byte %0d is %h, wanted %h", got, dout[7:0], want);
            if (WIDE != 0) begin
                want = index == 254 ? switches[(6 - got)*8 +: 8] : rom[got + 1];
                if (got + 1 < size && 8'(dout >> 8) != want) $fatal(1, "byte %0d is wrong", got + 1);
            end
            got = got + (WIDE ? 2 : 1);
            if (noise[3:0] == 0) begin hold <= 1; hold_n = noise[11:4]; end
        end
        if (!download && was_loading) begin
            if (!(index == 0 && ext == ".ROM") && !(index == 254 && ext == ".DIP")) $fatal(1, "index %0d, type %h", index, ext);
            full = index == 254 ? 8 : size;
            if (got != full + (WIDE ? full % 2 : 0)) $fatal(1, "%0d bytes, wanted %0d", got, full);
            $display("[core: %0d bytes, all right]", full);
        end
    end
endmodule
