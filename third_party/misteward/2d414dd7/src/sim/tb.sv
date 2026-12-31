// This file is part of MiSTeward.
// SPDX-License-Identifier: GPL-3.0-or-later
// The generated service core between a model drive and MiSTer's hps_io. Prints its console. The drive is plugged in
// three times, the third time without a core. Keyboard, mouse
// and gamepads come from hid_model.sv.
`timescale 1ns/1ps
module tb #(parameter WIDE = 0);
    reg clk = 0, core_clk = 0, core = 1, rst = 1, plugged = 0;
    always #8 clk = ~clk;
    always #(WIDE ? 5.9 : 20.3) core_clk = ~core_clk & core;    // About 85 and 25 MHz, unrelated to 62.5
    wire         ready, req, in, done, rx_valid, rx_ready, tx_valid;
    wire [127:0] cdb;
    wire [4:0]   cdb_len;
    wire [31:0]  len, residue;
    wire [1:0]   status;
    wire [7:0]   rx_data, tx_data;
    wire         hps_wide, hps_wait, hps_strobe;
    wire [2:0]   hps_select;
    wire [15:0]  hps_din, hps_dout;

    wire         usbclk;
    wire [2:0]   dev_type;
    wire [1:0]   dev_idx;
    wire         kbd_report, mouse_report, pad_report;
    wire [7:0]   kbd_modifiers, kbd_key1, kbd_key2, kbd_key3, kbd_key4, kbd_key5, kbd_key6, mouse_btn, mouse_wheel;
    wire [11:0]  mouse_dx, mouse_dy, pad_btns;
    wire [3:0]   pad_dpad;
    wire [7:0]   pad_lx, pad_ly, pad_rx, pad_ry, pad_lt, pad_rt;
    hid_model hid (.*);

    misteward dut (
        .clk(clk), .rst(rst),
        .usbclk, .dev_type, .dev_idx, .kbd_report, .kbd_modifiers, .kbd_key1, .kbd_key2, .kbd_key3, .kbd_key4, .kbd_key5,
        .kbd_key6, .mouse_report, .mouse_btn, .mouse_dx, .mouse_dy, .mouse_wheel, .pad_report, .pad_dpad, .pad_btns,
        .pad_lx, .pad_ly, .pad_rx, .pad_ry, .pad_lt, .pad_rt,
        .msc_ready(ready), .msc_req(req), .msc_cdb(cdb), .msc_cdb_len(cdb_len), .msc_in(in), .msc_len(len),
        .msc_done(done), .msc_status(status), .msc_residue(residue), .msc_rx_data(rx_data), .msc_rx_valid(rx_valid),
        .msc_rx_ready(rx_ready),
        .hps_clk(core_clk), .hps_wide(hps_wide), .hps_wait(hps_wait), .hps_din(hps_din), .hps_dout(hps_dout),
        .hps_strobe(hps_strobe), .hps_select(hps_select),
        .console_tx_data(tx_data), .console_tx_valid(tx_valid), .console_tx_ready(1'b1),
        .console_rx_data(8'd0), .console_rx_valid(1'b0), .console_rx_ready());
    drive_model drive (
        .clk(clk), .plugged(plugged),
        .msc_ready(ready), .msc_req(req), .msc_cdb(cdb), .msc_cdb_len(cdb_len), .msc_in(in), .msc_len(len),
        .msc_done(done), .msc_status(status), .msc_residue(residue), .msc_rx_data(rx_data), .msc_rx_valid(rx_valid),
        .msc_rx_ready(rx_ready));
    core_model #(.WIDE(WIDE)) core_model (
        .clk_sys(core_clk), .hps_wide(hps_wide), .hps_wait(hps_wait), .hps_din(hps_din), .hps_dout(hps_dout),
        .hps_strobe(hps_strobe), .hps_select(hps_select));

    integer ends = 0;
    reg [79:0] last = 0;
    always @(posedge clk) if (tx_valid && !rst) begin
        $write("%c", tx_data); $fflush;
        last = {last[71:0], tx_data};
        if (last == "CORE READY" || last == "iSTer core") ends = ends + 1;
    end
    initial begin
        #200 rst = 0;
        #200000 plugged = 1;
        wait (core_model.download); hid.while_loading;
        wait (ends == 1); #1000000 hid.play; plugged = 0;
        #200000 hid.tap(8'h29); #200000 plugged = 1;            // Escape, with no drive there
        wait (core_model.download); hid.while_loading;
        wait (ends == 2); #1000000 hid.play; plugged = 0; core = 0;
        #200000 plugged = 1;
        wait (ends == 3); #20000 $display("\nSIMULATION TIME %0d ms", $time/1000000); $finish;
    end
    initial begin #(64'd10000000000) $display("\nTIMEOUT"); $finish; end
endmodule
