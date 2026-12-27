// SPDX-License-Identifier: GPL-3.0-or-later
// Reads and writes the scratch register over JTAG, bit by bit, and over the PMC's window. Then reads the
// USB core's first line of text and LiteScope's recording of its first ULPI command, with the simulated
// USB3300 connected and no USB device.
`timescale 1ns/1ps
module harness_tb;
    reg         clk = 0, rst_n = 0;
    reg  [29:0] adr = 0;
    reg  [31:0] dat_w = 0;
    reg         cyc = 0, we = 0;
    wire [31:0] dat_r;
    wire        ack, err;
    integer     fails = 0;
    always #8 clk = ~clk;   // 62.5 MHz

    reg         clk60 = 0, usb_rst_n = 0;
    always #8.333 clk60 = ~clk60;
    wire        dir, nxt, stp, oe;
    wire [7:0]  di, do_;
    usb3300_model phy (.clk(clk60), .reset(1'b0), .dir(dir), .nxt(nxt), .stp(stp), .data_i(do_), .data_i_oe(oe),
                       .data_o(di), .dp_i(1'b0), .dm_i(1'b0), .dp_o(), .dm_o(), .oe(), .cpen());

    harness dut (.clk125(clk), .rst_n(rst_n), .window_adr(adr), .window_dat_w(dat_w), .window_dat_r(dat_r),
                 .window_sel(4'hf), .window_cyc(cyc), .window_stb(cyc), .window_ack(ack), .window_we(we),
                 .window_err(err), .ulpi_dir(dir), .ulpi_nxt(nxt), .ulpi_stp(stp), .ulpi_di(di), .ulpi_do(do_),
                 .ulpi_oe(oe), .ulpi_clk(clk60), .ulpi_rst_n(usb_rst_n));

    // ---- JTAG, at 10 MHz ----
    `define TAP dut.BSCAN_SPARTAN6
    reg last;
    task tick(input tms, input tdi); begin
        `TAP.tms = tms; `TAP.tdi = tdi;
        #50 last = `TAP.tdo; `TAP.tck = 1;
        #50 `TAP.tck = 0;
    end endtask
    integer i;
    reg [31:0] got = 0;
    integer    n_got = 0;
    // One LiteX JTAG word: ready, 8 data bits, valid, padding
    task word(input valid, input [7:0] b);
        reg [10:0] out, in;
        begin
            out = {1'b0, valid, b, 1'b1};
            tick(1, 0); tick(0, 0); tick(0, 0);
            for (i = 0; i < 11; i = i + 1) begin tick(i == 10, out[i]); in[i] = last; end
            tick(1, 0); tick(0, 0);
            if (in[9] === 1'b1) begin got = {got[23:0], in[8:1]}; n_got = n_got + 1; end
            if (valid && in[0] !== 1'b1) begin $display("FAIL: JTAG input not ready"); fails = fails + 1; end
        end
    endtask
    task jtag_head(input [7:0] cmd, input [31:0] a); begin
        word(1, cmd); word(1, 8'd1);
        word(1, {2'd0, a[31:26]}); word(1, a[25:18]); word(1, a[17:10]); word(1, a[9:2]);
    end endtask
    task jtag_write(input [31:0] a, input [31:0] d); begin
        jtag_head(8'h01, a);
        word(1, d[31:24]); word(1, d[23:16]); word(1, d[15:8]); word(1, d[7:0]);
        word(0, 0); word(0, 0);
    end endtask
    integer k;
    task jtag_read(input [31:0] a, input [31:0] want); begin
        n_got = 0; got = 32'hx;
        jtag_head(8'h02, a);
        for (k = 0; k < 20 && n_got < 4; k = k + 1) word(0, 0);
        check("JTAG", a, got, want);
    end endtask

    // ---- The PMC's window: word numbers from the start of the window ----
    integer w8;
    task bus(input w, input [31:0] a, input [31:0] d); begin
        @(posedge clk); #1 adr = (a - 32'h10000) >> 2; dat_w = d; we = w; cyc = 1;
        w8 = 0;
        @(posedge clk);
        while (ack !== 1'b1 && err !== 1'b1 && w8 < 1000) begin @(posedge clk); w8 = w8 + 1; end
        if (w8 == 1000) begin $display("FAIL: the PMC window got no answer (ack=%b err=%b)", ack, err); fails = fails + 1; end
        got = dat_r; #1 cyc = 0; we = 0;
    end endtask
    task check(input [31:0] path, input [31:0] a, input [31:0] g, input [31:0] want); begin
        if (g !== want) begin $display("FAIL [%s %h]: %h, expected %h", path, a, g, want); fails = fails + 1; end
        else $display("PASS [%s %h]: %h", path, a, g);
        $fflush;
    end endtask

    always #1_000_000 begin $display("  %0d us simulated", $time/1000); $fflush; end
    initial begin #30_000_000 $display("HARNESS TEST FAILED: too long"); $fatal(1); end
    localparam [8*31-1:0] HELLO = "=== usb_hid_host v2 (SERV) ===\n";
    integer c, w_n;
    reg [8*31-1:0] line = 0;
    initial begin
        $display("simulation started"); $fflush;
        #100 rst_n = 1; #1000;
        // LiteScope: 64 samples, 4 of them before the core drives 8A (write OTG Control).
        // Bits: dir 0, nxt 1, stp 2, oe 3, di 11:4, do 19:12.
        bus(1, 32'h12010, 32'hFF008); bus(1, 32'h12014, 32'h8A008); bus(1, 32'h1200C, 1);
        bus(1, 32'h12030, 4); bus(1, 32'h1202C, 64); bus(1, 32'h12024, 1); bus(1, 32'h12004, 1);
        #600_000 usb_rst_n = 1;                                         // it clears its memory first
        repeat (5) tick(1, 0);
        tick(0, 0);
        tick(1, 0); tick(1, 0); tick(0, 0); tick(0, 0);                 // Shift-IR
        for (i = 0; i < 6; i = i + 1) tick(i == 5, 6'h02 >> i & 1);     // USER1
        tick(1, 0); tick(0, 0);
        word(0, 0);                                                     // first word tells it we listen
        jtag_read(32'h10000, 32'h12345678);                             // LiteX's start value
        bus(0, 32'h10000, 0);                    check(" PMC", 32'h10000, got, 32'h12345678);
        jtag_write(32'h10000, 32'hA5C30F96);
        bus(0, 32'h10000, 0);                    check(" PMC", 32'h10000, got, 32'hA5C30F96);
        bus(1, 32'h10000, 32'h0BADF00D);
        jtag_read(32'h10000, 32'h0BADF00D);
        jtag_read(32'h10800, "u");                                      // name string: u, s, b
        jtag_read(32'h10804, "s");
        bus(0, 32'h10808, 0);                    check(" PMC", 32'h10808, got, "b");
        jtag_read(32'h00000, 32'hFFFFFFFF);                             // PMC's page: not reachable over JTAG
        jtag_read(32'h10004, 32'd1);                                    // and counted as one bus error
        bus(0, 32'h10000, 0);                    check(" PMC", 32'h10000, got, 32'h0BADF00D);
        // Debug text: wait for a character, take it. The first is an empty line.
        for (c = 0; c < 34; c = c + 1) begin
            got = 1;
            while (got[0]) begin bus(0, 32'h11008, 0); #2000; end
            bus(0, 32'h11000, 0);
            if (got[7:0] != "\r") line = {line[8*30-1:0], got[7:0]};
        end
        if (line == HELLO) $display("PASS [USB text]: %s", line[8*31-1:8]);
        else begin $display("FAIL [USB text]: %s", line); fails = fails + 1; end
        bus(0, 32'h11800, 0);                    check(" USB", 32'h11800, got, 32'h1000);   // running, nothing attached
        // The recording: 8A at sample 4, then its data 66, then STP
        bus(0, 32'h12028, 0);                    check("SCOP", 32'h12028, got, 32'd1);      // done
        n_got = 0;
        for (c = 0; c < 64; c = c + 1) begin
            bus(0, 32'h12038, 0);
            if (c == 4 && got[3] && got[19:12] == 8'h8A)          n_got = 1;
            else if (n_got == 1 && got[3] && got[19:12] == 8'h66) n_got = 2;
            else if (n_got == 2 && got[2])                        n_got = 3;
        end
        if (n_got == 3) $display("PASS [LiteScope]: 8a 66 stop");
        else begin $display("FAIL [LiteScope]: got to step %0d of 3", n_got); fails = fails + 1; end
        // Restart the core: it says hello again. LiteScope's group 1 follows the conversation from there.
        bus(1, 32'h11804, 1); #2000;
        bus(1, 32'h12004, 0); #2000; bus(1, 32'h12000, 1); bus(1, 32'h12020, 1);
        bus(1, 32'h12010, 0); bus(1, 32'h12014, 0); bus(1, 32'h1200C, 1);
        bus(1, 32'h12030, 0); bus(1, 32'h1202C, 32000);
        bus(1, 32'h12024, 0); bus(1, 32'h12024, 1); bus(1, 32'h12004, 1);
        #700_000 bus(1, 32'h11804, 0);
        line = 0;
        for (c = 0; c < 34; c = c + 1) begin
            got = 1;
            while (got[0]) begin bus(0, 32'h11008, 0); #2000; end
            bus(0, 32'h11000, 0);
            if (got[7:0] != "\r") line = {line[8*30-1:0], got[7:0]};
        end
        if (line == HELLO) $display("PASS [restart]: %s", line[8*31-1:8]);
        else begin $display("FAIL [restart]: %s", line); fails = fails + 1; end
        // End the recording early, as the tool does. In it: the core sends 8A, then 66.
        bus(1, 32'h1202C, 4); #5000;
        bus(0, 32'h12028, 0);                    check("SCOP", 32'h12028, got, 32'd1);
        bus(0, 32'h12034, 0); w_n = got; n_got = 0;
        for (c = 0; c < w_n; c = c + 1) begin
            bus(0, 32'h12038, 0);
            if (!got[26] && !got[8] && n_got == 0 && got[7:0] == 8'h8A) n_got = 1;
            else if (!got[26] && !got[8] && n_got == 1 && got[7:0] == 8'h66) n_got = 2;
        end
        if (n_got == 2 && w_n > 8) $display("PASS [trace]: 8a 66 in %0d words", w_n);
        else begin $display("FAIL [trace]: step %0d of 2 in %0d words", n_got, w_n); fails = fails + 1; end
        if (fails) begin $display("HARNESS TEST FAILED: %0d", fails); $fatal(1); end
        $display("HARNESS TEST PASSED");
        $finish;
    end
endmodule
