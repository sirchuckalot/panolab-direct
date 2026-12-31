// SPDX-License-Identifier: GPL-3.0-or-later
// MiSTeward and the real usb_hid_host with its real firmware, and a USB drive that talks in packets.
`timescale 1ns/1ps
module joint_tb;
    reg clk = 0, usb = 0, rst = 1, plugged = 0;
    always #8 clk = ~clk;                       // 62.5 MHz, as on the Pano G2
    always #8.333 usb = ~usb;                   // 60 MHz from the USB3300
    wire         ready, req, in, done, rx_valid, rx_ready, tx_valid, dir, nxt, stp, oe;
    wire [127:0] cdb;
    wire [4:0]   cdb_len;
    wire [31:0]  len, residue;
    wire [1:0]   status;
    wire [7:0]   rx_data, tx_data, to_phy, from_phy;

    misteward steward (.clk(clk), .rst(rst),
        .msc_ready(ready), .msc_req(req), .msc_cdb(cdb), .msc_cdb_len(cdb_len), .msc_in(in), .msc_len(len), .msc_done(done),
        .msc_status(status), .msc_residue(residue), .msc_rx_data(rx_data), .msc_rx_valid(rx_valid), .msc_rx_ready(rx_ready),
        .console_tx_data(tx_data), .console_tx_valid(tx_valid), .console_tx_ready(1'b1),
        .console_rx_data(8'd0), .console_rx_valid(1'b0), .console_rx_ready());
    usb_hid_host #(.PHY_ULPI(1), .ENABLE_MSC(1), .ENABLE_HS(1), .BRAM_KB(8), .COMPRESSED(1), .INIT_HEX("fw.hex")) core (
        .usbclk(usb), .usbrst_n(!rst), .usb_dp_i(1'b0), .usb_dm_i(1'b0), .pad_rumble(16'd0),
        .ulpi_dir(dir), .ulpi_nxt(nxt), .ulpi_stp(stp), .ulpi_data_i(from_phy), .ulpi_data_o(to_phy), .ulpi_data_oe(oe),
        .app_clk(clk), .msc_ready(ready), .msc_req(req), .msc_cdb(cdb), .msc_cdb_len(cdb_len), .msc_lun(4'd0), .msc_in(in),
        .msc_len(len), .msc_done(done), .msc_status(status), .msc_residue(residue), .msc_rx_data(rx_data),
        .msc_rx_valid(rx_valid), .msc_rx_ready(rx_ready), .msc_tx_data(8'd0), .msc_tx_valid(1'b0), .msc_tx_ready());
    usb_drive drive (.clk(usb), .plugged(plugged), .dir(dir), .nxt(nxt), .stp(stp), .data_i(to_phy), .data_i_oe(oe), .data_o(from_phy));

    integer lists = 0, plugs = 1;
    reg [71:0] last = 0;
    always @(posedge clk) if (tx_valid && !rst) begin
        $write("%c", tx_data); $fflush;
        last = {last[63:0], tx_data};
        if (last == "LIST DONE") lists = lists + 1;
    end
    initial begin
        if (!$value$plusargs("plugs=%d", plugs)) plugs = 1;
        #200 rst = 0;           // Before the PHY model gives the bus free
        repeat (plugs) begin
            #1000000 plugged = 1;
            wait (lists > 0); #1000000 lists = 0; plugged = 0; #100000000;
        end
        $display("\nUSB: %0d reads, %0d bytes, %0d NAKs, %0d packets repeated, %0d ms", drive.reads, drive.bytes, drive.naks, drive.repeats, $time/1000000);
        $finish;
    end
    initial begin #(64'd20000000000) $display("\nTIMEOUT"); $finish; end
endmodule
