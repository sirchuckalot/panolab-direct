// SPDX-License-Identifier: GPL-3.0-or-later
// A High-Speed USB drive behind usb3300_hs_model, contents from a file: enumeration, Bulk-Only Transport, SCSI.
// Not ready at first, says NAK and NYET now and then, loses some handshakes. Any command that writes ends the simulation.
`timescale 1ns/1ps
module usb_drive (
    input  wire       clk, plugged,
    output wire       dir, nxt,
    input  wire       stp,
    input  wire [7:0] data_i,
    input  wire       data_i_oe,
    output wire [7:0] data_o
);
    usb3300_hs_model phy (.clk(clk), .dir(dir), .nxt(nxt), .stp(stp), .data_i(data_i), .data_i_oe(data_i_oe),
                          .data_o(data_o), .present(plugged));

    reg [1023:0] name;
    reg [31:0]   sectors;
    integer      file, r, i, n, seed = 9, naks = 0, repeats = 0, reads = 0, bytes = 0;
    reg          seen = 0, attention = 1;
    reg [6:0]    addr = 0, new_addr = 0;
    reg [7:0]    token = 0, one;
    reg [3:0]    ep = 0;
    reg [7:0]    desc [0:63], setup [0:7], reply [0:63], cbw [0:30];
    integer      c_len = 0, c_pos = 0, c_n = 0;     // Control answer
    reg          c_tog = 1, c_stall = 0;
    reg          in_tog = 0, out_tog = 0, waiting = 0, w_ep0 = 0;
    integer      st = 0;                            // 0 = command, 1 = data to the host, 2 = status
    integer      left = 0, pos = 0, sent = 0, reply_n = 0, residue = 0;
    reg          from_file = 0, bad = 0;
    reg [15:0]   crc;
    reg [31:0]   lba, len;

    initial begin
        if (!$value$plusargs("image=%s", name) || !$value$plusargs("sectors=%d", sectors)) $fatal(1, "no image");
        file = $fopen(name, "rb"); if (file == 0) $fatal(1, "cannot open the image");
        {desc[0], desc[1], desc[2], desc[3], desc[4], desc[5], desc[6], desc[7], desc[8]} = 72'h12_01_00_02_00_00_00_40_81;
        {desc[9], desc[10], desc[11], desc[12], desc[13], desc[14], desc[15], desc[16], desc[17]} = 72'h07_67_55_00_01_00_00_00_01;
        {desc[18], desc[19], desc[20], desc[21], desc[22], desc[23], desc[24], desc[25], desc[26]} = 72'h09_02_20_00_01_01_00_80_32;
        {desc[27], desc[28], desc[29], desc[30], desc[31], desc[32], desc[33], desc[34], desc[35]} = 72'h09_04_00_00_02_08_06_50_00;
        {desc[36], desc[37], desc[38], desc[39], desc[40], desc[41], desc[42]} = 56'h07_05_81_02_00_02_00;
        {desc[43], desc[44], desc[45], desc[46], desc[47], desc[48], desc[49]} = 56'h07_05_02_02_00_02_00;
    end

    task hand(input [7:0] pid); begin phy.tx[0] = pid; phy.tx_n = 1; phy.go = ~phy.go; end endtask
    task data(input tog, input integer count); begin      // The payload is in phy.tx[1...]
        phy.tx[0] = tog ? 8'h4B : 8'hC3; crc = 16'hFFFF;
        for (i = 1; i <= count; i = i + 1) crc = phy.crc(crc, phy.tx[i]);
        phy.tx[count + 1] = ~crc[7:0]; phy.tx[count + 2] = ~crc[15:8]; phy.tx_n = count + 3; phy.go = ~phy.go;
    end endtask

    task control; begin
        c_tog = 1; c_pos = 0; c_len = 0; c_stall = 0; c_n = 0;
        case ({setup[0], setup[1]})
            16'h8006: if (setup[3] == 1) begin c_len = 18; for (i = 0; i < 18; i = i + 1) reply[i] = desc[i]; end
                      else if (setup[3] == 2) begin c_len = 32; for (i = 0; i < 32; i = i + 1) reply[i] = desc[18 + i]; end
                      else c_stall = 1;
            16'h0005: new_addr = setup[2][6:0];
            16'h0009: begin in_tog = 0; out_tog = 0; st = 0; end
            16'h0201: if (setup[4][7]) in_tog = 0; else out_tog = 0;
            16'h21FF: st = 0;
            default:  c_stall = 1;
        endcase
        if (c_len > {setup[7], setup[6]}) c_len = {setup[7], setup[6]};
    end endtask

    task command; begin
        if ({cbw[0], cbw[1], cbw[2], cbw[3]} != "USBC") $fatal(1, "bad CBW");
        len = {cbw[11], cbw[10], cbw[9], cbw[8]}; bad = 0; from_file = 0; pos = 0; reply_n = 0; residue = 0;
        for (i = 0; i < 64; i = i + 1) reply[i] = 0;
        case (cbw[15])
            8'h00: bad = attention;
            8'h03: begin reply_n = 18; reply[0] = 8'h70; reply[2] = 6; reply[7] = 10; reply[12] = 8'h28; attention = 0; end
            8'h12: begin reply_n = 36; reply[1] = 8'h80; reply[4] = 31;
                         for (i = 0; i < 28; i = i + 1) reply[8 + i] = "REAL    USB PACKETS     1.00" >> 8*(27 - i); end
            8'h25: begin reply_n = 8; {reply[0], reply[1], reply[2], reply[3]} = sectors - 1; reply[6] = 2; end
            8'h28: begin lba = {cbw[17], cbw[18], cbw[19], cbw[20]};
                         if (len != {cbw[22], cbw[23]}*512 || lba + {cbw[22], cbw[23]} > sectors) $fatal(1, "bad READ");
                         r = $fseek(file, lba*512, 0); from_file = 1; reads = reads + 1; end
            default: $fatal(1, "Command %h. Only reading is allowed.", cbw[15]);
        endcase
        left = from_file ? len : (reply_n < len) ? reply_n : len;
        residue = len - left;
        st = (len != 0) ? 1 : 2; sent = 0; waiting = 0;
    end endtask

    task to_host; begin                                  // IN on the bulk endpoint
        if (st == 0 || (($random(seed) & 7) == 0 && !waiting)) begin hand(8'h5A); naks = naks + 1; end
        else begin
            if (!waiting) begin                          // Else the same packet again, from phy.tx as it was
                if (st == 1) begin
                    n = left > 512 ? 512 : left;
                    for (i = 0; i < n; i = i + 1)
                        if (from_file) begin r = $fread(one, file); hold[i] = one; end else hold[i] = reply[pos + i];
                end else begin
                    n = 13; {hold[0], hold[1], hold[2], hold[3]} = "USBS";
                    for (i = 0; i < 4; i = i + 1) begin hold[4 + i] = cbw[4 + i]; hold[8 + i] = residue >> 8*i; end
                    hold[12] = {7'd0, bad};
                end
                sent = n;
            end else repeats = repeats + 1;
            for (i = 0; i < sent; i = i + 1) phy.tx[i + 1] = hold[i];
            waiting = 1; w_ep0 = 0; data(in_tog, sent);
        end
    end endtask
    reg [7:0] hold [0:511];

    always @(posedge clk) begin
        if (!plugged) begin addr = 0; new_addr = 0; attention = 1; st = 0; waiting = 0; token = 0; seen = phy.got; end
        else if (phy.got != seen) begin
            seen = phy.got;
            case (phy.rx[0])
                8'h2D, 8'hE1, 8'h69, 8'hB4: begin
                    token = 0;
                    if (phy.rx[1][6:0] == addr) begin
                        token = phy.rx[0]; ep = {phy.rx[2][2:0], phy.rx[1][7]};
                        if (token == 8'hB4) hand(($random(seed) & 7) == 0 ? 8'h5A : 8'hD2);
                        else if (token == 8'h69 && ep == 0) begin
                            if (c_stall) hand(8'h1E);
                            else begin
                                if (!(waiting && w_ep0)) c_n = (c_len - c_pos > 64) ? 64 : c_len - c_pos;
                                for (i = 0; i < c_n; i = i + 1) phy.tx[i + 1] = reply[c_pos + i];
                                waiting = 1; w_ep0 = 1; data(c_tog, c_n);
                            end
                        end else if (token == 8'h69) to_host;
                    end
                end
                8'hC3, 8'h4B: begin
                    if (token == 8'h2D) begin for (i = 0; i < 8; i = i + 1) setup[i] = phy.rx[1 + i]; waiting = 0; control; hand(8'hD2); end
                    else if (token == 8'hE1 && ep == 0) hand(8'hD2);
                    else if (token == 8'hE1) begin
                        if ((phy.rx[0] == 8'h4B) != out_tog) hand(8'hD2);           // A repeat: our answer was lost
                        else begin
                            out_tog = ~out_tog;
                            if (st != 0 || phy.rx_n != 34) $fatal(1, "%0d bytes in state %0d", phy.rx_n, st);
                            for (i = 0; i < 31; i = i + 1) cbw[i] = phy.rx[1 + i];
                            command;
                            if (($random(seed) & 7) != 0) hand(($random(seed) & 1) ? 8'hD2 : 8'h96); else repeats = repeats + 1;
                        end
                    end
                    token = 0;
                end
                8'hD2: if (waiting) begin
                    waiting = 0;
                    if (w_ep0) begin c_tog = ~c_tog; c_pos = c_pos + c_n; if (new_addr != 0) addr = new_addr; end
                    else begin
                        in_tog = ~in_tog;
                        if (st == 1) begin left = left - sent; pos = pos + sent; bytes = bytes + sent; if (left == 0) st = 2; end
                        else st = 0;
                    end
                end
                default: ;
            endcase
        end
    end
endmodule
