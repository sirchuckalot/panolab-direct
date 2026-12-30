// usb3300_hs_model.v : ULPI PHY with a High-Speed device behind it, packet level (simulation only)
// The testbench gets whole packets and sends whole packets. Checks chirps, SOF spacing, gaps, CRC16 and the ULPI bus.
`timescale 1ns/1ps
`default_nettype none
module usb3300_hs_model (
    input  wire       clk,
    output reg        dir = 1,
    output reg        nxt = 0,
    input  wire       stp,
    input  wire [7:0] data_i,           // from link
    input  wire       data_i_oe,
    output reg  [7:0] data_o = 0,
    input  wire       present
);
    reg [7:0] fc = 8'h41;
    reg [7:0] rx [0:1023];              // Packet from the host, with PID and CRC. got toggles
    integer   rx_n = 0;
    reg       got = 0;
    reg [7:0] tx [0:1023];              // Packet to the host. go toggles, busy until it is out
    integer   tx_n = 0;
    reg       go = 0, gone = 0;
    wire      busy = go != gone;
    integer   n_sof = 0, n_chirp = 0, n_ack_gap = 0, n_txgap = 1000, seed = 5;

    task err(input [8*56-1:0] m); begin $display("FAIL [HS_MODEL] %0t: %0s", $time, m); $fatal(1); end endtask

    wire chirp_mode = (fc[4:0] == 5'b10000);
    wire hs_mode    = (fc[4:0] == 5'b00000);
    reg        dev_hs = 0;              // The device runs at High-Speed
    integer    rst_t = 0, k_t = 0, since_chirp = 0, since_stp = 1000, since_rx = 1000, since_sof = -1, wait_n = 0, i = 0, n = 0, bad;
    reg  [7:0] cb = 0, ra = 0, lastc = 8'hFF;
    reg  [1:0] ls;                      // {D-, D+} as in the RX CMD
    reg        gone_ev = 0, dir_d = 1, act = 0;
    reg [15:0] c;
    reg [4:0]  c5;
    reg [10:0] fr, last_fr = 0;
    integer    same = 0;            // SOFs with this frame number
    integer    st = 0;                  // 0 idle 1 cmd taken 2 TX bytes 4 reg data 5 reg stp 6 RX turnaround 7 RX bytes 8 end
    integer    por = 40, b;
    wire       own = !dir && !dir_d;
    wire [7:0] cmd = {2'b00, gone_ev, act, 2'b11, ls};

    always @* begin
        if (!present)        ls = 2'b00;
        else if (chirp_mode) ls = (k_t > 0) ? 2'b10 : 2'b00;
        else if (hs_mode)    ls = 2'b00;
        else                 ls = 2'b01;
    end

    function [15:0] crc(input [15:0] ci, input [7:0] d); integer j; begin
        crc = ci ^ {8'd0, d}; for (j = 0; j < 8; j = j + 1) crc = {1'b0, crc[15:1]} ^ (crc[0] ? 16'hA001 : 16'h0); end endfunction

    always @(posedge clk) begin
        dir_d <= dir;
        since_stp = since_stp + 1; since_rx = since_rx + 1; since_chirp = since_chirp + 1;
        if (since_sof >= 0) since_sof = since_sof + 1;
        if (data_i_oe && dir) err("link drives while DIR high");
        if (own && !data_i_oe) err("link not driving in its slot");

        // The device's side of a reset: chirp K, then High-Speed after three pairs of K and J from the host
        if (chirp_mode && present) begin
            rst_t = rst_t + 1;
            if (rst_t == 1) begin dev_hs = 0; n_chirp = 0; since_sof = -1; end
            if (rst_t == 1200) k_t = 3600;                  // 60 us, to save time
            else if (k_t > 0) begin k_t = k_t - 1; if (k_t == 0) since_chirp = 0; end
            if (rst_t > 4800 && n_chirp == 0 && since_chirp > 6000) err("no chirp from the host in 100 us");
        end else begin rst_t = 0; k_t = 0; end
        if (!present) begin dev_hs = 0; since_sof = -1; end
        if (hs_mode && dev_hs && since_chirp > 30000 && n_sof == 0) err("no SOF within 500 us after the chirps");
        if (chirp_mode) n_sof = 0;
        if (!hs_mode) gone_ev = 0;

        if (por > 0) begin por = por - 1; dir <= 1; nxt <= 0; lastc = 8'hFF; st = 0; end
        else case (st)
            0: begin
                nxt <= 0;
                if (dir) begin                              // One status byte, then give the bus back
                    if (dir_d) begin data_o <= cmd; if (lastc == cmd) begin dir <= 0; end lastc = cmd; end
                end else if (busy && dir_d == 0) begin
                    wait_n = wait_n + 1;
                    if (wait_n > n) begin                   // RxActive: DIR and NXT rise together
                        if (own && data_i[7:6] != 0) err("host and device send at once");
                        dir <= 1; nxt <= 1; act = 1; i = 0; st = 6; wait_n = 0; end
                end else if (cmd != lastc) dir <= 1;
                else if (own && data_i[7:6] == 2'b01) begin
                    nxt <= 1; cb = data_i; st = 1;
                    if (hs_mode && data_i[5:0] != 0) begin
                        if (since_stp < 14) err("gap between our packets too short");
                        if (since_stp < n_txgap) n_txgap = since_stp;
                        if (data_i[3:0] == 4'h2 && since_rx > 14) err("ACK too late");
                        if (data_i[3:0] == 4'h2 && since_rx > n_ack_gap) n_ack_gap = since_rx;
                    end
                end else if (own && data_i[7:6] == 2'b10) begin nxt <= 1; ra = data_i; st = 4; end
            end
            1: begin rx[0] = {~cb[3:0], cb[3:0]}; rx_n = 1; b = -1; bad = 0; st = 2; nxt <= 1;
                     if (cb == 8'h40 && !chirp_mode) err("TX CMD without PID"); end
            2: begin
                if (stp) begin
                    if (data_i != 0) err("data not 00 with STP");
                    nxt <= 0; st = 0; since_stp = 0;
                    if (cb == 8'h40) since_chirp = 0;
                    else if (!hs_mode) begin if (present) err("packet while not in High-Speed"); end   // Nobody there: harmless
                    else if (dev_hs) begin
                        if (cb[3:0] == 4'h5) begin
                            c5 = 5'h1F; fr = {rx[2][2:0], rx[1]};
                            for (i = 0; i < 11; i = i + 1) c5 = {1'b0, c5[4:1]} ^ ((c5[0] ^ fr[i]) ? 5'h14 : 5'h00);
                            if (rx_n != 3 || rx[2][7:3] != ~c5) err("bad SOF");
                            if (n_sof > 0 && fr != last_fr && (fr != last_fr + 11'd1 || (n_sof > 8 && same != 8))) err("frame number");
                            if (n_sof > 0 && fr == last_fr && same >= 8) err("frame number stands still");
                            same = (fr == last_fr && n_sof > 0) ? same + 1 : 1; last_fr = fr;
                            if (since_sof >= 0 && (since_sof < 6900 || since_sof > 7600)) begin $display("%0d", since_sof); err("SOF not every 125 us"); end
                            since_sof = 0; n_sof = n_sof + 1;
                        end else begin
                            if (since_sof < 0 || since_sof > 7500) err("packet runs into the next SOF");
                            if (cb[1:0] == 2'b11) begin
                                c = 16'hFFFF; for (i = 1; i < rx_n; i = i + 1) c = crc(c, rx[i]);
                                if (c != 16'hB001) err("bad CRC16 from the host");
                            end
                            n = 4 + ($random(seed) & 31);   // Device and pipeline delay
                            got = ~got;
                        end
                    end
                    if (!present && hs_mode && cb[3:0] == 4'h5) gone_ev = 1;  // Seen by the PHY at the end of a SOF
                end else if (nxt) begin
                    if (cb == 8'h40) begin                  // Chirps: every 40 to 60 us the other way round
                        if (data_i != 8'h00 && data_i != 8'hFF) err("chirp is neither K nor J");
                        if (b == -1) begin if (data_i != 0) err("first chirp has to be K"); b = 0; bad = 0; end
                        else if (data_i[0] != b[0]) begin
                            if (bad < 2390 || bad > 3610) begin $display("%0d clocks", bad); err("chirp length"); end
                            b = data_i[0]; bad = 0; n_chirp = n_chirp + 1; if (n_chirp >= 6) dev_hs = present; end
                    end else begin rx[rx_n] = data_i; rx_n = rx_n + 1; end
                    nxt <= (rx_n < 4) || (($random(seed) & 7) != 0);        // Bit stuffing now and then
                end else nxt <= 1;
                bad = bad + 1;
            end
            4: begin st = 5; nxt <= 1; if (ra[5:0] == 6'h04 || ra[5:0] == 6'h0A) ; else err("unexpected register"); end
            5: begin if (nxt) begin if (ra[5:0] == 6'h04) begin fc = data_i; if (fc[5]) begin fc[5] = 0; por = 60; end end nxt <= 0; end
                     else begin if (!stp) err("no STP after register data"); st = 0; end end
            6: begin nxt <= 0; data_o <= cmd; st = 7; end    // RxActive status, then bytes
            7: begin
                if (i == tx_n) begin act = 0; st = 8; nxt <= 0; if ($random(seed) & 1) data_o <= cmd; else dir <= 0; since_rx = 0; end
                else if (($random(seed) & 15) == 0) begin nxt <= 0; data_o <= cmd; end
                else begin nxt <= 1; data_o <= tx[i]; i = i + 1; end end
            8: begin dir <= 0; nxt <= 0; st = 0; gone = go; lastc = cmd; end
        endcase
        // As usb3300_model: bytes of st 4/5 are taken on NXT
    end
endmodule
`default_nettype wire
