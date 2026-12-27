// usb3300_model.v : Behavioral USB3300 host-mode model, FS / LS / PRE (simulation only)
// Register read/write phases match captures of a real USB3300 (panolab-direct R1.4).
// Bit-accurate D+/D-, ULPI turnaround, RX CMDs, register writes, plus link protocol checks.
`timescale 1ns/1ps
`default_nettype none
module usb3300_model #(
    parameter integer INJECT = 0,      // 1 = random VBUS RX CMDs that collide with link commands
    parameter integer BURST  = 1       // 1 = take first bytes back-to-back, 0 = slow NXT
) (
    input  wire       clk,
    output reg        dir = 1,
    output reg        nxt = 0,
    input  wire       stp,
    input  wire       reset,           // RESET pin, active high
    input  wire [7:0] data_i,          // from link
    input  wire       data_i_oe,
    output reg  [7:0] data_o = 0,
    input  wire       dp_i, dm_i,
    output reg        dp_o = 1, dm_o = 0, oe = 0,
    output wire       cpen
);
    reg [7:0] fc = 8'h41, ifc = 8'h00, otg = 8'h06;
    // Test hooks, set hierarchically
    reg [31:0] id = 32'h0004_0424;     // {PID, VID}
    reg        mute = 0;               // PHY stops answering
    reg        hit_rxerr = 0;          // next received packet reports RxError
    reg [7:0]  scratch = 8'h00;
    integer n_regrd = 0, n_start = 0;
    integer errors = 0, n_abort = 0, n_regwr = 0, n_pre = 0, n_ka = 0, n_gap = 0;
    integer gap_min_fs = 100000, gap_max_ack_fs = 0, gap_min_ls = 100000, gap_max_ack_ls = 0;
    assign cpen = otg[5] | otg[6];

    wire       se0_drive = (fc[1:0] == 2'b00) && !fc[2];
    wire       fs        = (fc[1:0] == 2'b01);
    wire       pre       = (fc[1:0] == 2'b11);
    wire       pol_fs    = (fc[1:0] != 2'b10);
    wire [1:0] J         = pol_fs ? 2'b10 : 2'b01;
    wire [1:0] K         = ~J;

    task err(input [8*48-1:0] m); begin
        $display("FAIL [ULPI_PROTOCOL] %0t: %0s", $time, m); errors = errors + 1; $fatal(1); end
    endtask

    // ---------------- TX serializer ----------------
    reg [7:0] q [0:3]; integer qn = 0;   // bytes waiting (depth 2)
    reg       tx_on = 0, tx_last = 0, ka = 0;
    integer   seg = 0, tcnt = 0, tb = 0, ones = 0, idle_n = 0;
    reg [7:0] sh; reg lvl = 1, fast = 0, stuffing = 0;
    task drv(input [1:0] v); begin oe <= 1; {dp_o, dm_o} <= v; end endtask
    task nrzi(input b); begin
        if (!b) begin lvl = ~lvl; ones = 0; end else ones = ones + 1;
        drv(lvl ? J : K); end
    endtask
    // seg: 0 idle 1 PRE bits 2 PRE idle 3 SYNC 4 data 5 SE0a 6 SE0b 7 J 8 release
    wire [15:0] pre_bits = {8'h3C, 8'h80};
    integer sdly = 0;
    always @(posedge clk) begin
        if (se0_drive) begin oe <= 1; dp_o <= 0; dm_o <= 0; seg = 0; tx_on = 0; qn = 0; end
        else if (seg == 0) begin
            oe <= 0;
            if (tx_on) begin
                sdly = sdly + 1;
                if (sdly == 6) begin
                    sdly = 0; tb = 0; tcnt = 0; lvl = 1; ones = 0; idle_n = 0;
                    if (ka) begin seg = 5; fast = 0; end
                    else if (pre) begin seg = 1; fast = 1; n_pre = n_pre + 1; end
                    else begin seg = 3; fast = fs; end
                end
            end
        end
        if (seg != 0) begin
            if (tcnt == 0) case (seg)
                1: begin if (ones == 6) begin nrzi(0); end
                         else begin nrzi(pre_bits[tb]); tb = tb + 1; if (tb == 16) begin seg = 2; tb = 0; end end end
                2: begin drv(J); lvl = 1; tb = tb + 1; if (tb == 5) begin seg = 3; tb = 0; ones = 0; end end
                3: begin fast = fs; nrzi(tb == 7); tb = tb + 1;
                         if (tb == 8) begin seg = 4; tb = 0;
                             if (qn == 0) err("TX underflow at SYNC"); sh = q[0]; q[0]=q[1]; q[1]=q[2]; qn = qn - 1; end end
                4: begin if (ones == 6) begin nrzi(0); if (tb == 8) begin seg = 5; end end
                         else begin nrzi(sh[tb]); tb = tb + 1;
                             if (tb == 8) begin
                                 if (qn != 0) begin sh = q[0]; q[0]=q[1]; q[1]=q[2]; qn = qn - 1; tb = 0; end
                                 else begin if (!tx_last) err("TX underflow"); if (ones != 6) seg = 5; end
                             end end end
                5: begin drv(2'b00); seg = 6; end
                6: begin drv(2'b00); seg = 7; end
                7: begin drv(J); seg = 8; end
                8: begin oe <= 0; seg = 0; tx_on = 0; end
            endcase
            tcnt = (tcnt == (fast ? 4 : 39)) ? 0 : tcnt + 1;
        end
    end

    // ---------------- Receiver ----------------
    reg [1:0] s1 = 0, ls = 0, lsf = 0; integer fcnt = 0;
    always @(posedge clk) begin
        s1 <= {dp_i, dm_i}; ls <= s1;                       // {dp,dm}
        // SE0 is filtered: 2 clocks FS, 14 clocks LS [ULPI 3.1]
        if (ls == 2'b00 && lsf != 2'b00) begin
            fcnt = fcnt + 1; if (fcnt >= (fs ? 2 : 14)) begin lsf <= ls; fcnt = 0; end
        end else begin fcnt = 0; lsf <= ls; end
    end
    reg rxa = 0, rxerr = 0, rxb = 0; reg [7:0] rxd; reg [7:0] rsh;
    integer rs = 0, rt = 0, rn = 0, ro = 0, zc = 0, rend = 0; reg rl = 1, rp = 1, bitv;
    wire [5:0] bt = fs ? 5 : 40;
    always @(posedge clk) begin
        rxb = 0;
        if (oe || tx_on || se0_drive) begin rs = 0; rl = 1; rp = 1; zc = 0; rxa <= 0; end
        else begin
            if ((ls == J || ls == K) && (ls == J) != rl) begin rl = (ls == J); rt = 1; end
            else rt = (rt + 1 >= bt) ? 0 : rt + 1;
            if (rt == bt/2) begin
                if (ls == 2'b00) begin
                    if (rs == 2) begin if (rn != 0) rxerr = 1; rs = 3; rend = 0; end
                    else if (rs != 3) rs = 0;
                end else begin
                    bitv = (rl == rp); rp = rl;
                    if (rs == 0) begin
                        if (bitv) begin ro = ro + 1;
                            if (!rl && ro == 1 && zc >= 3) begin rs = 2; rn = 0; ro = 1; rxa <= 1; rxerr = hit_rxerr; hit_rxerr = 0; end
                            zc = 0;
                        end else begin zc = zc + 1; ro = 0; end
                    end else if (rs == 2) begin
                        if (ro == 6) begin if (bitv) rxerr = 1; ro = 0; end
                        else begin ro = bitv ? ro + 1 : 0; rsh = {bitv, rsh[7:1]}; rn = rn + 1;
                             if (rn == 8) begin rn = 0; rxd = rsh; rxb = 1; end end
                    end
                end
            end
            if (rs == 3) begin rend = rend + 1;             // RX end delay [ULPI Table 9]
                if (rend == (fs ? 15 : 115)) begin rxa <= 0; rs = 0; zc = 0; rp = 1; rl = 1; end end
        end
        if (rxb) begin rxq <= rxd; rx_wr <= ~rx_wr; end
    end
    reg [7:0] rxq; reg rx_wr = 0, rx_rd = 0;    // toggle handshake

    // ---------------- ULPI bus ----------------
    reg [1:0] vb = 2'b11; reg [7:0] last_cmd = 8'hFF;
    wire [7:0] cur_cmd = {2'b00, (rxa & rxerr) , rxa, vb, lsf[0], lsf[1]};
    reg dir_d = 1; integer l = 0, rstc = 40, thr = 0, acc = 0; reg [7:0] ra; reg rxa_d = 0;
    reg [7:0] prevd = 0; reg prevown = 0, prevnxt = 0;
    integer since_j = 100000; reg [1:0] lsf_sent = 0; reg after_rx = 0;
    reg expect_stp = 0, stall = 0;
    reg guard = 1;                     // interface protection: ignoring the link while STP is high
    reg rst_d = 0; integer rst_len = 0, quiet = 100;
    reg prev_stp = 1, prev_oe = 0; reg [7:0] rdat;
    integer seed = 7;
    wire own = !dir && !dir_d;
    always @(posedge clk) begin : bus
        dir_d <= dir; rxa_d <= rxa; since_j = since_j + 1;
        if (data_i_oe && dir) err("link drives while DIR high");
        if (own && !data_i_oe && !stp) err   // STP high + bus released = link in reset
           ("link not driving in its slot");
        if (own && prevown && !prevnxt && prevd != 0 && data_i != prevd && (l == 1 || l == 2 || l == 4 || l == 5 || l == 7))
            err("link changed data without NXT");
        // RESET pin: longer than one clock, then two clocks of steady inputs [DS 6.1.11]
        rst_d <= reset; quiet = quiet + 1;
        if (reset) rst_len = rst_len + 1;
        if (rst_d && !reset) begin if (rst_len < 2) err("RESET too short"); rst_len = 0; quiet = 0; end
        if (quiet >= 1 && quiet <= 2 && (stp != prev_stp || data_i_oe != prev_oe)) err("input moved after RESET");
        prev_stp = stp; prev_oe = data_i_oe;
        if (stp && !data_i_oe && !dir) guard = 1;             // link in reset: STP high, bus released
        if (guard && own && !stp) begin guard = 0; n_start = n_start + 1;
            if (!data_i_oe || data_i != 0) err("STP released without idle on DATA"); end
        if (guard && data_i_oe && data_i != 0) err("link drives before start-up handshake");
        if (stp && own && data_i_oe && data_i != 0) err("data not 00 with STP");
        prevd = data_i; prevown = own; prevnxt = nxt;
        if (INJECT && ($random(seed) & 255) == 0) vb = ~vb;

        if (reset) begin guard = 1; rstc = 40 + ($random(seed) & 31); dir <= 1; nxt <= 0; end
        else if (mute) begin nxt <= 0; dir <= 0; l = 0; end
        else if (rstc > 0) begin                                    // POR / transceiver reset
            dir <= 1; nxt <= 0; rstc = rstc - 1; last_cmd = 8'hFF; l = 0;
        end else if (l == 0 || l == 9) begin
            nxt <= 0;
            if (own && stp && data_i_oe && l == 0 && !guard) err("unexpected STP");
            if (rxa && !rxa_d && !dir) begin dir <= 1; nxt <= 1; last_cmd = 8'hFF; end
            else if (dir) begin
                if (rx_wr != rx_rd && dir_d) begin nxt <= 1; data_o <= rxq; rx_rd <= rx_wr; end
                else if (cur_cmd != last_cmd || rxa || dir_d == 0) begin
                    data_o <= cur_cmd;
                    if (lsf_sent == 0 && lsf == J) since_j = 0;
                    lsf_sent = lsf; if (rxa) after_rx = 1;
                    last_cmd = cur_cmd;
                end else dir <= 0;
            end
            else if (cur_cmd != last_cmd) begin
                if (own && data_i[7:6] != 0) n_abort = n_abort + 1;
                dir <= 1; end
            else if (guard || stp) ;                           // link not up yet
            else if (own && data_i[7:6] != 0 && !stall) stall = 1;   // NXT comes one clock later [DS Fig 6.4, 6.5]
            else if (own && data_i[7:6] == 2'b01) begin
                if (tx_on) err("TX CMD while transmitting");
                if (since_j < 5000) begin
                    if (fs) begin if (since_j < gap_min_fs) gap_min_fs = since_j; if (after_rx && data_i == 8'h42 && since_j > gap_max_ack_fs) gap_max_ack_fs = since_j; end
                    else begin if (since_j < gap_min_ls) begin gap_min_ls = since_j; end if (after_rx && data_i == 8'h42 && since_j > gap_max_ack_ls) gap_max_ack_ls = since_j; end
                end
                after_rx = 0;
                nxt <= 1; l = 1; acc = 0; thr = 0; end
            else if (own && data_i[7:6] == 2'b10) begin nxt <= 1; l = 4; end
            else if (own && data_i[7:6] == 2'b11) begin nxt <= 1; l = 7; end
            if (nxt || dir || data_i[7:6] == 0) stall = 0;
        end else case (l)
            1: begin                                          // TX CMD consumed
                q[0] = {~data_i[3:0], data_i[3:0]}; qn = 1; tx_last = 0;
                ka = (fc[1:0] == 2'b10) && data_i[3:0] == 4'h5; if (ka) begin n_ka = n_ka + 1; qn = 0; end
                tx_on = 1; nxt <= BURST; acc = 1; l = 2; end
            2: begin
                if (stp) begin tx_last = 1; nxt <= 0; l = 0; after_rx = 0; end
                else begin
                    if (nxt) begin if (ka) err("keep-alive has payload"); q[qn] = data_i; qn = qn + 1; acc = acc + 1; end
                    // A real chip takes the PID and two bytes on consecutive clocks, the rest one per byte time
                    nxt <= (qn < ((BURST && acc < 3) ? 3 : 2)) && (BURST || (thr % 3 == 2)); thr = thr + 1; end end
            4: begin ra = data_i;                              // Register write: address consumed
                if (INJECT && ($random(seed) & 3) == 0) begin nxt <= 0; dir <= 1; vb = ~vb; l = 0; n_abort = n_abort + 1; end
                else l = 5; end
            5: begin prevd = 0; nxt <= 0; l = 6;
                case (ra[5:0])
                    6'h04: begin fc = data_i; if (data_i[5]) begin fc[5] = 0; end end
                    6'h07: ifc = data_i;
                    6'h0A: otg = data_i;
                    6'h16: scratch = data_i;
                    default: err("unexpected register address");
                endcase
                expect_stp = data_i[5] && ra[5:0] == 6'h04; n_regwr = n_regwr + 1; end
            7: begin ra = data_i; stall = 0;                   // Register read: command consumed, take the bus
                dir <= 1; nxt <= 0; l = 8;
                if (INJECT && ($random(seed) & 3) == 0) begin nxt <= 1; l = 0; last_cmd = 8'hFF; n_abort = n_abort + 1; end end
            8: begin                                           // One data clock, NXT low, then release
                case (ra[5:0])
                    6'h00: rdat = id[7:0];    6'h01: rdat = id[15:8];
                    6'h02: rdat = id[23:16];  6'h03: rdat = id[31:24];
                    6'h15: rdat = {6'b0, lsf[0], lsf[1]};
                    6'h16: rdat = scratch;
                    default: begin rdat = 8'h00; err("unexpected register read"); end
                endcase
                data_o <= rdat; l = 10;
                if (INJECT && ($random(seed) & 3) == 0) begin data_o <= {2'b00, 2'b00, vb, lsf[0], lsf[1]}; l = 11; n_abort = n_abort + 1; end end
            10: begin dir <= 0; l = 0; n_regrd = n_regrd + 1; end
            11: begin dir <= 1; l = 0; last_cmd = 8'hFF; end   // RX CMD won: DIR stays high past the read slot
            6: begin if (!stp) err("no STP after register data"); l = 0; if (expect_stp) rstc = 60; end
        endcase
    end
endmodule
`default_nettype wire
