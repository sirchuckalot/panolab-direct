// This file is part of MiSTeward.
// SPDX-License-Identifier: GPL-3.0-or-later
// The generated service core with a model drive. Prints its console. Pulls the drive out and puts it back once.
`timescale 1ns/1ps
module tb;
    reg clk = 0, rst = 1, plugged = 0;
    always #8 clk = ~clk;
    wire         ready, req, in, done, rx_valid, rx_ready, tx_valid;
    wire [127:0] cdb;
    wire [4:0]   cdb_len;
    wire [31:0]  len, residue;
    wire [1:0]   status;
    wire [7:0]   rx_data, tx_data;

    misteward dut (
        .clk(clk), .rst(rst),
        .msc_ready(ready), .msc_req(req), .msc_cdb(cdb), .msc_cdb_len(cdb_len), .msc_in(in), .msc_len(len),
        .msc_done(done), .msc_status(status), .msc_residue(residue), .msc_rx_data(rx_data), .msc_rx_valid(rx_valid),
        .msc_rx_ready(rx_ready),
        .console_tx_data(tx_data), .console_tx_valid(tx_valid), .console_tx_ready(1'b1),
        .console_rx_data(8'd0), .console_rx_valid(1'b0), .console_rx_ready());
    drive_model drive (
        .clk(clk), .plugged(plugged),
        .msc_ready(ready), .msc_req(req), .msc_cdb(cdb), .msc_cdb_len(cdb_len), .msc_in(in), .msc_len(len),
        .msc_done(done), .msc_status(status), .msc_residue(residue), .msc_rx_data(rx_data), .msc_rx_valid(rx_valid),
        .msc_rx_ready(rx_ready));

    integer lists = 0;
    reg [71:0] last = 0;
    always @(posedge clk) if (tx_valid && !rst) begin
        $write("%c", tx_data); $fflush;
        last = {last[63:0], tx_data};
        if (last == "LIST DONE") lists = lists + 1;
    end
    initial begin
        #200 rst = 0;
        #200000 plugged = 1;
        wait (lists == 1); #100000 plugged = 0;
        #200000 plugged = 1;
        wait (lists == 2); #20000 $display("\nSIMULATION TIME %0d ms", $time/1000000); $finish;
    end
    initial begin #2000000000 $display("\nTIMEOUT"); $finish; end
endmodule
