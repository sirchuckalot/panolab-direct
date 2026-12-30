// tb_usb_hid_host.v : Full-system verification of usb_hid_host v2 (SERV + 8-bit BRAM + fused usb_sie_phy)
//
// PHY_ULPI=0 : D+/D- pins at 48 MHz    PHY_ULPI=1 : ULPI through usb3300_model at 60 MHz (same firmware image)
// HS=1       : High-Speed through usb3300_hs_model, only with DEV_MODE=4, 6 and 7. Slower devices on the hub need splits
// DEV_MODE=0 : FS Composite HID Keyboard + Mouse (intf=0 Kbd, intf=1 Mouse)
// DEV_MODE=1 : FS Generic HID Gamepad with custom HID Report Descriptor (Report ID + Hat + Axes + Buttons)
// DEV_MODE=2 : FS Wired Xbox 360 / XInput (4 intfs, 153B config, LED init OUT, 20B report IN, Rumble OUT)
// DEV_MODE=3 : FS USB-MIDI (Audio 01/01 + MIDIStreaming 01/03, 4-byte Event Packets)
// DEV_MODE=4 : FS 4-Port USB Hub (addr 1) + downstream Port 1 FS Xbox 360 (addr 2, proto 0x81) + Port 2 LS Keyboard w/ PRE (addr 3)
// DEV_MODE=5 : FS Switch Pro (057e:2009) w/ empty 1st probe + double-reset + {80,04} wake + 0x30 report + disconnect release
`timescale 1ns/1ps
`include "fw_sim_cfg.vh"

module tb_usb_hid_host #(
    parameter integer DEV_MODE = 0,
    parameter integer CLEAN    = 0,  // DEV_MODE=6, 7: 1 = the drive never says NAK and no handshake gets lost
    parameter real    APP_NS   = 14.6, // DEV_MODE=6, 7: clock period of the application
    parameter integer PHY_ULPI = 0,
    parameter integer HS       = 0,
    parameter integer INJECT   = 0,  // PHY_ULPI=1: random RX CMDs that collide with the link
    parameter integer BURST    = 1   // PHY_ULPI=1: 1 = PHY takes first bytes back-to-back, 0 = slow NXT
);
    reg clk = 0;
    always #10.4166667 clk = ~clk; // 48 MHz (device side)
    localparam HUB = (DEV_MODE == 4 || DEV_MODE == 7);
    localparam P1  = (DEV_MODE == 7) ? 7 : 2;   // Device on hub port 1
    localparam BULK = HS ? 512 : 64;
    reg clk60 = 0;
    always #8.3333333 clk60 = ~clk60;
    wire hclk = PHY_ULPI ? clk60 : clk; // host side

    reg rst_n = 0;

    // USB bus wires
    wire host_dp_o, host_dm_o, host_oe;
    wire dev_dp_o,  dev_dm_o,  dev_oe;
    reg  dev_present = 1'b1;
    reg  dev_is_fs   = 1'b1;

    wire bus_dp = host_oe ? host_dp_o : (dev_oe ? dev_dp_o : (dev_present ? (dev_is_fs ? 1'b1 : 1'b0) : 1'b0));
    wire bus_dm = host_oe ? host_dm_o : (dev_oe ? dev_dm_o : (dev_present ? (dev_is_fs ? 1'b0 : 1'b1) : 1'b0));

    // DUT outputs
    wire [3:0]  dev_connected;
    wire [2:0]  dev_type;
    wire [1:0]  dev_idx;
    wire        root_attached, dev_fs, conerr;

    wire        kbd_report;
    wire [7:0]  kbd_modifiers, kbd_key1, kbd_key2, kbd_key3, kbd_key4, kbd_key5, kbd_key6;

    wire        mouse_report;
    wire [7:0]  mouse_btn;
    wire signed [11:0] mouse_dx, mouse_dy;
    wire signed [7:0]  mouse_wheel;

    wire        pad_report;
    wire [3:0]  pad_dpad;
    wire [11:0] pad_btns;
    wire signed [7:0] pad_lx, pad_ly, pad_rx, pad_ry;
    wire [7:0]  pad_lt, pad_rt;
    reg  [15:0] pad_rumble = 16'd0;

    wire        midi_valid;
    wire [31:0] midi_pkt;
    wire        dbg_uart_tx;

    // Application side of the drive port, on a clock of its own
    reg          app_clk = 0;
    always #(APP_NS / 2.0) app_clk = ~app_clk;
    reg          msc_req = 0, msc_in = 0, msc_rx_ready = 0, msc_tx_valid = 0;
    reg  [127:0] msc_cdb = 0;
    reg  [4:0]   msc_cdb_len = 0;
    reg  [31:0]  msc_len = 0;
    reg  [7:0]   msc_tx_data = 0;
    wire         msc_ready, msc_done, msc_rx_valid, msc_tx_ready;
    wire [1:0]   msc_status;
    wire [31:0]  msc_residue;
    wire [7:0]   msc_rx_data;

    wire       gpio_dp_o, gpio_dm_o, gpio_oe;
    wire       u_dir, u_nxt, u_stp, u_oe;
    wire [7:0] u_di, u_do;

    generate if (HS) begin : gen_hs
        usb3300_hs_model u_phy (.clk(hclk), .dir(u_dir), .nxt(u_nxt), .stp(u_stp), .data_i(u_do), .data_i_oe(u_oe),
                                .data_o(u_di), .present(dev_present));
        assign {host_dp_o, host_dm_o, host_oe} = 3'd0;
        integer q;
        // The hub's transaction translator: takes a transaction for a slower device, has the result 60 us later
        reg       tt = 0, tt_go = 0, tt_ls = 0;     // tt: a SPLIT came just before. tt_go: the device is answering the hub
        integer   tt_n = -1, tt_want = 0, tt_nyet = 0, sc = 0;
        real      tt_t = 0;
        reg [7:0] tt_buf [0:127];
        reg [7:0] tok [0:2];
        reg [18:0] sp;
        reg [4:0]  c5;
        task send(input integer len); if (tt_go) begin
            for (q = 0; q < len; q = q + 1) tt_buf[q] = tx_buf[q];
            tt_n = len;
        end else begin
            for (q = 0; q < len; q = q + 1) u_phy.tx[q] = tx_buf[q];
            u_phy.tx_n = len; u_phy.go = ~u_phy.go; #1 wait (!u_phy.busy);
        end endtask
        always @(u_phy.got) begin
            for (q = 0; q < u_phy.rx_n; q = q + 1) rx_buf[q] = u_phy.rx[q];
            if (rx_buf[0] == 8'h78) begin
                sp = {rx_buf[3][2:0], rx_buf[2], rx_buf[1]}; c5 = 5'h1F;
                for (q = 0; q < 19; q = q + 1) c5 = {1'b0, c5[4:1]} ^ ((c5[0] ^ sp[q]) ? 5'h14 : 5'h00);
                if (u_phy.rx_n != 4 || rx_buf[3][7:3] != ~c5 || sp[6:0] != hub_addr || sp[18:16] != 0) begin
                    $display("FAIL [SPLIT] bad token %02x %02x %02x", rx_buf[1], rx_buf[2], rx_buf[3]); $fatal(1); end
                tt = 1; tt_want = 0;
            end else if (!tt) begin
                if (rx_buf[0] == 8'hD2 && tt_want == 9) begin $display("FAIL [SPLIT] ACK after a split IN"); $fatal(1); end
                tt_want = 0;
                handle_packet(1'b0, u_phy.rx_n);
            end else if (sp[7]) begin                                           // Complete: the result
                tt = 0;
                if (tt_n < 0) begin $display("FAIL [SPLIT] nothing to complete"); $fatal(1); end
                if ($realtime < tt_t) begin tt_nyet = tt_nyet + 1; tx_buf[0] = 8'h96; send(1); end
                else begin
                    for (q = 0; q < tt_n; q = q + 1) tx_buf[q] = tt_buf[q];
                    if (tt_n == 0) begin tx_buf[0] = 8'h1E; tt_n = 1; end       // The device never answered
                    sc = tt_n; tt_n = -1; tt_want = 9; send(sc);
                end
            end else begin                                                      // Start
                if (rx_buf[0] == 8'h69 || tt_want == 1) begin
                    if (tt_want == 0) for (q = 0; q < 3; q = q + 1) tok[q] = rx_buf[q];
                    tt = 0; tt_n = 0; tt_go = 1; tt_ls = sp[15];
                    if (tt_ls != (sp[14:8] == 2)) begin $display("FAIL [SPLIT] port %0d ls %b", sp[14:8], sp[15]); $fatal(1); end
                    sc = u_phy.rx_n;
                    for (q = 0; q < 3; q = q + 1) if (tt_ls) ls_rx_buf[q] = tok[q]; else rx_buf[q] = tok[q];
                    handle_packet(tt_ls, 3);
                    if (tt_want == 1) begin
                        for (q = 0; q < sc; q = q + 1) if (tt_ls) ls_rx_buf[q] = u_phy.rx[q]; else rx_buf[q] = u_phy.rx[q];
                        handle_packet(tt_ls, sc);
                    end
                    tt_go = 0; tt_t = $realtime + 60000; tx_buf[0] = 8'hD2; send(1);
                end else begin for (q = 0; q < 3; q = q + 1) tok[q] = rx_buf[q]; tt_want = 1; end
            end
        end
    end else if (PHY_ULPI) begin : gen_ulpi
        usb3300_model #(.INJECT(INJECT), .BURST(BURST)) u_phy (
            .clk(hclk), .reset(1'b0),
            .dir(u_dir), .nxt(u_nxt), .stp(u_stp),
            .data_i(u_do), .data_i_oe(u_oe), .data_o(u_di),
            .dp_i(bus_dp), .dm_i(bus_dm),
            .dp_o(host_dp_o), .dm_o(host_dm_o), .oe(host_oe), .cpen()
        );
    end else begin : gen_gpio
        assign {host_dp_o, host_dm_o, host_oe} = {gpio_dp_o, gpio_dm_o, gpio_oe};
        assign {u_dir, u_nxt, u_di}            = 10'd0;
    end endgenerate

    usb_hid_host #(
        .MINIMAL         (1'b0),
        .PHY_ULPI        (PHY_ULPI[0]),
        .BRAM_KB         (`USB_HOST_BRAM_KB),
        .CPU_W           (`USB_HOST_CPU_W),
        .COMPRESSED      (`USB_HOST_COMPRESSED),
        .ENABLE_KBD      (`USB_HOST_ENABLE_KBD),
        .ENABLE_MOUSE    (`USB_HOST_ENABLE_MOUSE),
        .ENABLE_GAMEPAD  (`USB_HOST_ENABLE_GAMEPAD),
        .ENABLE_RUMBLE   (`USB_HOST_ENABLE_RUMBLE),
        .ENABLE_MIDI     (`USB_HOST_ENABLE_MIDI),
        .ENABLE_MSC      (`USB_HOST_ENABLE_MSC),
        .ENABLE_HUB_PRE  (`USB_HOST_ENABLE_HUB_PRE),
        .ENABLE_HS       (`USB_HOST_ENABLE_HS),
        .ENABLE_UART_DBG (`USB_HOST_ENABLE_UART_DBG),
        .INIT_HEX        (`USB_HOST_INIT_HEX)
    ) u_dut (
        .usbclk        (hclk),
        .usbrst_n      (rst_n),
        .usb_dp_i      (bus_dp),
        .usb_dm_i      (bus_dm),
        .usb_dp_o      (gpio_dp_o),
        .usb_dm_o      (gpio_dm_o),
        .usb_oe        (gpio_oe),
        .dev_connected (dev_connected),
        .dev_type      (dev_type),
        .dev_idx       (dev_idx),
        .root_attached (root_attached),
        .dev_fs        (dev_fs),
        .conerr        (conerr),
        .kbd_report    (kbd_report),
        .kbd_modifiers (kbd_modifiers),
        .kbd_key1      (kbd_key1),
        .kbd_key2      (kbd_key2),
        .kbd_key3      (kbd_key3),
        .kbd_key4      (kbd_key4),
        .kbd_key5      (kbd_key5),
        .kbd_key6      (kbd_key6),
        .mouse_report  (mouse_report),
        .mouse_btn     (mouse_btn),
        .mouse_dx      (mouse_dx),
        .mouse_dy      (mouse_dy),
        .mouse_wheel   (mouse_wheel),
        .pad_report    (pad_report),
        .pad_dpad      (pad_dpad),
        .pad_btns      (pad_btns),
        .pad_lx        (pad_lx),
        .pad_ly        (pad_ly),
        .pad_rx        (pad_rx),
        .pad_ry        (pad_ry),
        .pad_lt        (pad_lt),
        .pad_rt        (pad_rt),
        .pad_rumble    (pad_rumble),
        .midi_valid    (midi_valid),
        .midi_pkt      (midi_pkt),
        .app_clk (app_clk), .msc_ready (msc_ready), .msc_req (msc_req), .msc_cdb (msc_cdb), .msc_cdb_len (msc_cdb_len),
        .msc_lun (4'd0), .msc_in (msc_in), .msc_len (msc_len), .msc_done (msc_done), .msc_status (msc_status),
        .msc_residue (msc_residue), .msc_rx_data (msc_rx_data), .msc_rx_valid (msc_rx_valid), .msc_rx_ready (msc_rx_ready),
        .msc_tx_data (msc_tx_data), .msc_tx_valid (msc_tx_valid), .msc_tx_ready (msc_tx_ready),
        .dbg_uart_tx   (dbg_uart_tx),
        .ulpi_dir      (u_dir),
        .ulpi_nxt      (u_nxt),
        .ulpi_stp      (u_stp),
        .ulpi_data_i   (u_di),
        .ulpi_data_o   (u_do),
        .ulpi_data_oe  (u_oe)
    );

    // =========================================================================
    // Behavioral USB Device(s) & 4-Port Hub Responder
    // =========================================================================
    // In DEV_MODE=4 (Hub), the PHY switches dynamically to LS whenever a FS PRE PID is received!
    reg  phy_speed_fs = 1'b1;
    reg  pre_seen     = 1'b0;
    wire dev_tx_ready, dev_tx_busy;
    reg  dev_tx_start = 0, dev_tx_valid = 0;
    reg  [7:0] dev_tx_data = 0;
    wire dev_rx_active, dev_rx_valid, dev_rx_eop, dev_rx_err;
    wire [7:0] dev_rx_data;

    // For LS-over-FS Hub (DEV_MODE=4), we instantiate a second LS PHY that listens after PRE!
    wire ls_dp_o, ls_dm_o, ls_oe, ls_tx_ready, ls_tx_busy;
    reg  ls_tx_start = 0, ls_tx_valid = 0;
    reg  [7:0] ls_tx_data = 0;
    wire ls_rx_active, ls_rx_valid, ls_rx_eop, ls_rx_err;
    wire [7:0] ls_rx_data;

    wire fs_dp_o, fs_dm_o, fs_oe;
    assign dev_oe   = pre_seen ? ls_oe   : fs_oe;
    assign dev_dp_o = pre_seen ? ls_dp_o : fs_dp_o;
    assign dev_dm_o = pre_seen ? ls_dm_o : fs_dm_o;

    usb_phy_gpio u_fs_phy (
        .clk(clk), .rst_n(rst_n),
        .usb_dp_i(bus_dp), .usb_dm_i(bus_dm),
        .usb_dp_o(fs_dp_o), .usb_dm_o(fs_dm_o), .usb_oe(fs_oe),
        .cfg_fs(1'b1), .cfg_pol_fs(1'b1), .bus_reset(1'b0),
        .line_state(),
        .tx_start(dev_tx_start), .tx_keepalive(1'b0), .tx_no_eop(1'b0),
        .tx_valid(dev_tx_valid), .tx_data(dev_tx_data), .tx_ready(dev_tx_ready), .tx_busy(dev_tx_busy),
        .tx_bit_valid(), .tx_bit_val(),
        .rx_active(dev_rx_active), .rx_bit_valid(), .rx_bit_val(),
        .rx_valid(dev_rx_valid), .rx_data(dev_rx_data), .rx_eop(dev_rx_eop), .rx_err(dev_rx_err)
    );

    usb_phy_gpio u_ls_phy (
        .clk(clk), .rst_n(rst_n),
        .usb_dp_i(bus_dp), .usb_dm_i(bus_dm),
        .usb_dp_o(ls_dp_o), .usb_dm_o(ls_dm_o), .usb_oe(ls_oe),
        .cfg_fs(1'b0), .cfg_pol_fs(1'b1), .bus_reset(1'b0),
        .line_state(),
        .tx_start(ls_tx_start), .tx_keepalive(1'b0), .tx_no_eop(1'b0),
        .tx_valid(ls_tx_valid), .tx_data(ls_tx_data), .tx_ready(ls_tx_ready), .tx_busy(ls_tx_busy),
        .tx_bit_valid(), .tx_bit_val(),
        .rx_active(ls_rx_active), .rx_bit_valid(), .rx_bit_val(),
        .rx_valid(ls_rx_valid), .rx_data(ls_rx_data), .rx_eop(ls_rx_eop), .rx_err(ls_rx_err)
    );

    function [15:0] crc16_byte;
        input [15:0] c_in;
        input [7:0]  d_in;
        reg [15:0] c;
        integer i;
        reg fb;
        begin
            c = c_in;
            for (i = 0; i < 8; i = i + 1) begin
                fb = c[0] ^ d_in[i];
                c  = {1'b0, c[15:1]} ^ (fb ? 16'hA001 : 16'h0000);
            end
            crc16_byte = c;
        end
    endfunction

    reg [7:0] rx_buf [0:1023];
    integer   rx_len = 0;
    reg [7:0] ls_rx_buf [0:127];
    integer   ls_rx_len = 0;

    reg [7:0] tx_buf [0:1023];
    reg [7:0] ep0_resp [0:255];
    integer   ep0_len = 0, ep0_off = 0;
    reg       ep0_tog = 1;
    reg [6:0] pending_addr = 0;
    reg       set_addr_pending = 0;

    // Device state (supports single device OR Hub + 2 downstream devices in DEV_MODE=4)
    // addr_hub (1), addr_dev1 (2), addr_dev2 (3)
    reg [6:0] cur_addr = 0;
    reg [3:0] cur_ep   = 0;
    reg [7:0] cur_tok  = 0;
    reg       in_hub_port1 = 0; // tracks which downstream port is currently at addr 0 during hub enum
    reg       in_hub_port2 = 0;
    reg [6:0] hub_addr  = 0;
    reg [6:0] dev1_addr = 0; // FS Xbox360 on Hub Port 1 (or single device in modes 0..3)
    reg [6:0] dev2_addr = 0; // LS Keyboard on Hub Port 2
    reg [3:0] hub_port_pwr = 0;
    reg [3:0] hub_port_rst = 0;

    reg       ep1_tog = 0, ep2_tog = 0, ls_ep1_tog = 0;
    integer   led_init_ok    = 0;
    integer   xinput_magic_ok = 0;
    integer   swp_wake_ok    = 0;
    integer   rumble_ok      = 0;
    integer   pre_pkt_cnt    = 0;
    reg       swp_empty_done = 0;

    generate if (HS) begin : gen_send task go(input integer len); gen_hs.send(len); endtask end
    else begin : gen_send task go(input integer len); begin end endtask end endgenerate
    task hs_send(input integer len); gen_send.go(len); endtask

    task send_fs_pkt;
        input integer len;
        integer j;
        if (HS) hs_send(len); else begin
            repeat (12) @(posedge clk);
            dev_tx_data  <= tx_buf[0];
            dev_tx_valid <= 1'b1;
            dev_tx_start <= 1'b1;
            @(posedge clk);
            dev_tx_start <= 1'b0;
            for (j = 0; j < len; j = j + 1) begin
                while (!dev_tx_ready) @(posedge clk);
                if (j + 1 < len) begin
                    dev_tx_data  <= tx_buf[j + 1];
                    dev_tx_valid <= 1'b1;
                end else begin
                    dev_tx_valid <= 1'b0;
                end
                @(posedge clk);
            end
            while (dev_tx_busy) @(posedge clk);
        end
    endtask

    task send_ls_pkt;
        input integer len;
        integer j;
        if (HS) hs_send(len); else begin
            repeat (96) @(posedge clk);
            ls_tx_data  <= tx_buf[0];
            ls_tx_valid <= 1'b1;
            ls_tx_start <= 1'b1;
            @(posedge clk);
            ls_tx_start <= 1'b0;
            for (j = 0; j < len; j = j + 1) begin
                while (!ls_tx_ready) @(posedge clk);
                if (j + 1 < len) begin
                    ls_tx_data  <= tx_buf[j + 1];
                    ls_tx_valid <= 1'b1;
                end else begin
                    ls_tx_valid <= 1'b0;
                end
                @(posedge clk);
            end
            while (ls_tx_busy) @(posedge clk);
            pre_seen <= 1'b0; // return bus to FS after LS transaction
        end
    endtask

    task send_data_pkt;
        input       is_ls;
        input       tog;
        input integer plen;
        integer k;
        reg [15:0] c;
        begin
            tx_buf[0] = tog ? 8'h4B : 8'hC3;
            c = 16'hFFFF;
            for (k = 0; k < plen; k = k + 1)
                c = crc16_byte(c, tx_buf[1 + k]);
            tx_buf[1 + plen]     = ~c[7:0];
            tx_buf[1 + plen + 1] = ~c[15:8];
            if (is_ls) send_ls_pkt(plen + 3);
            else       send_fs_pkt(plen + 3);
        end
    endtask

    // Build descriptors for a given virtual device kind:
    //   0 = Composite Kbd+Mouse, 1 = Custom HID Gamepad, 2 = Xbox360, 3 = MIDI, 4 = Hub, 5 = LS Boot Kbd, 6 = Switch Pro
    task load_dev_desc;
        input integer kind;
        integer k;
        begin
            for (k = 0; k < 18; k = k + 1) ep0_resp[k] = 8'h00;
            ep0_resp[0] = 8'h12; ep0_resp[1] = 8'h01; // Device
            ep0_resp[2] = 8'h00; ep0_resp[3] = 8'h02; // USB 2.0
            ep0_resp[4] = (kind == 4) ? 8'h09 : ((kind == 2) ? 8'hFF : 8'h00);
            ep0_resp[7] = (kind == 5) ? 8'd8  : (HS && kind != 2) ? 8'd64 : 8'd16; // bMaxPacketSize0
            if (kind == 0) begin ep0_resp[8]=8'h6D; ep0_resp[9]=8'h04; ep0_resp[10]=8'h34; ep0_resp[11]=8'hC5; end
            else if (kind == 1) begin ep0_resp[8]=8'h34; ep0_resp[9]=8'h12; ep0_resp[10]=8'h78; ep0_resp[11]=8'h56; end
            else if (kind == 2) begin ep0_resp[8]=8'h5E; ep0_resp[9]=8'h04; ep0_resp[10]=8'h8E; ep0_resp[11]=8'h02; end
            else if (kind == 3) begin ep0_resp[8]=8'h09; ep0_resp[9]=8'h12; ep0_resp[10]=8'h01; ep0_resp[11]=8'h50; end
            else if (kind == 4) begin ep0_resp[8]=8'h40; ep0_resp[9]=8'h1A; ep0_resp[10]=8'h01; ep0_resp[11]=8'h01; end
            else if (kind == 6) begin ep0_resp[8]=8'h7E; ep0_resp[9]=8'h05; ep0_resp[10]=8'h09; ep0_resp[11]=8'h20; end
            else begin ep0_resp[8]=8'hAD; ep0_resp[9]=8'hDE; ep0_resp[10]=8'h01; ep0_resp[11]=8'h00; end
            ep0_resp[17] = 8'h01;
            ep0_len = 18;
        end
    endtask

    task load_cfg_desc;
        input integer kind;
        integer k;
        begin
            for (k = 0; k < 160; k = k + 1) ep0_resp[k] = 8'h00;
            if (kind == 0) begin
                // Composite HID: intf0 Boot Kbd (EP1 IN 8B) + intf1 Boot Mouse (EP2 IN 4B) = 59 bytes
                ep0_resp[0]=9; ep0_resp[1]=2; ep0_resp[2]=59; ep0_resp[3]=0; ep0_resp[4]=2; ep0_resp[5]=1; ep0_resp[7]=8'hA0; ep0_resp[8]=50;
                // Intf 0: Kbd
                ep0_resp[9]=9; ep0_resp[10]=4; ep0_resp[11]=0; ep0_resp[13]=1; ep0_resp[14]=3; ep0_resp[15]=1; ep0_resp[16]=1;
                ep0_resp[18]=9; ep0_resp[19]=8'h21; ep0_resp[20]=8'h11; ep0_resp[21]=1; ep0_resp[23]=1; ep0_resp[24]=8'h22; ep0_resp[25]=63;
                ep0_resp[27]=7; ep0_resp[28]=5; ep0_resp[29]=8'h81; ep0_resp[30]=3; ep0_resp[31]=8; ep0_resp[33]=4;
                // Intf 1: Mouse
                ep0_resp[34]=9; ep0_resp[35]=4; ep0_resp[36]=1; ep0_resp[38]=1; ep0_resp[39]=3; ep0_resp[40]=1; ep0_resp[41]=2;
                ep0_resp[43]=9; ep0_resp[44]=8'h21; ep0_resp[45]=8'h11; ep0_resp[46]=1; ep0_resp[48]=1; ep0_resp[49]=8'h22; ep0_resp[50]=50;
                ep0_resp[52]=7; ep0_resp[53]=5; ep0_resp[54]=8'h82; ep0_resp[55]=3; ep0_resp[56]=4; ep0_resp[58]=4;
                ep0_len = 59;
            end else if (kind == 7) begin
                // Boot keyboard (EP1 IN) + flash drive (EP2 IN, EP3 OUT) = 57 bytes
                ep0_resp[0]=9; ep0_resp[1]=2; ep0_resp[2]=57; ep0_resp[4]=2; ep0_resp[5]=1; ep0_resp[7]=8'h80; ep0_resp[8]=50;
                ep0_resp[9]=9; ep0_resp[10]=4; ep0_resp[11]=0; ep0_resp[13]=1; ep0_resp[14]=3; ep0_resp[15]=1; ep0_resp[16]=1;
                ep0_resp[18]=9; ep0_resp[19]=8'h21; ep0_resp[20]=8'h11; ep0_resp[21]=1; ep0_resp[23]=1; ep0_resp[24]=8'h22; ep0_resp[25]=63;
                ep0_resp[27]=7; ep0_resp[28]=5; ep0_resp[29]=8'h81; ep0_resp[30]=3; ep0_resp[31]=8; ep0_resp[33]=4;
                ep0_resp[34]=9; ep0_resp[35]=4; ep0_resp[36]=1; ep0_resp[38]=2; ep0_resp[39]=8; ep0_resp[40]=6; ep0_resp[41]=8'h50;
                ep0_resp[43]=7; ep0_resp[44]=5; ep0_resp[45]=8'h82; ep0_resp[46]=2; {ep0_resp[48], ep0_resp[47]}=BULK[15:0];
                ep0_resp[50]=7; ep0_resp[51]=5; ep0_resp[52]=8'h03; ep0_resp[53]=2; {ep0_resp[55], ep0_resp[54]}=BULK[15:0];
                ep0_len = 57;
            end else if (kind == 1) begin
                // Generic HID Gamepad (proto=0) with 48-byte Report Descriptor
                ep0_resp[0]=9; ep0_resp[1]=2; ep0_resp[2]=34; ep0_resp[3]=0; ep0_resp[4]=1; ep0_resp[5]=1; ep0_resp[7]=8'h80; ep0_resp[8]=50;
                ep0_resp[9]=9; ep0_resp[10]=4; ep0_resp[11]=0; ep0_resp[13]=1; ep0_resp[14]=3; ep0_resp[15]=0; ep0_resp[16]=0;
                ep0_resp[18]=9; ep0_resp[19]=8'h21; ep0_resp[20]=8'h11; ep0_resp[21]=1; ep0_resp[23]=1; ep0_resp[24]=8'h22; ep0_resp[25]=48;
                ep0_resp[27]=7; ep0_resp[28]=5; ep0_resp[29]=8'h81; ep0_resp[30]=3; ep0_resp[31]=8; ep0_resp[33]=4;
                ep0_len = 34;
            end else if (kind == 2) begin
                // Wired Xbox 360: 4 interfaces, 153-byte config descriptor (intf0 = FF/5D/01, EP1 IN 32B, EP1 OUT 32B)
                ep0_resp[0]=9; ep0_resp[1]=2; ep0_resp[2]=153; ep0_resp[3]=0; ep0_resp[4]=4; ep0_resp[5]=1; ep0_resp[7]=8'hA0; ep0_resp[8]=250;
                // Intf 0 (9B) + Vendor (17B) + EP1 IN (7B) + EP1 OUT (7B) = 40B
                // Use protocol 0x81 in Hub mode (DEV_MODE=4) and 0x01 in DEV_MODE=2 to verify both!
                ep0_resp[9]=9; ep0_resp[10]=4; ep0_resp[11]=0; ep0_resp[13]=2; ep0_resp[14]=8'hFF; ep0_resp[15]=8'h5D; ep0_resp[16]=(DEV_MODE == 4) ? 8'h81 : 8'h01;
                ep0_resp[18]=17; ep0_resp[19]=8'h21;
                ep0_resp[35]=7; ep0_resp[36]=5; ep0_resp[37]=8'h81; ep0_resp[38]=3; ep0_resp[39]=32; ep0_resp[41]=4;
                ep0_resp[42]=7; ep0_resp[43]=5; ep0_resp[44]=8'h01; ep0_resp[45]=3; ep0_resp[46]=32; ep0_resp[48]=8;
                // Intf 1..3 dummy vendor interfaces totaling 153 bytes
                ep0_resp[49]=9; ep0_resp[50]=4; ep0_resp[51]=1; ep0_resp[53]=0; ep0_resp[54]=8'hFF; ep0_resp[55]=8'h5D; ep0_resp[56]=8'h03;
                ep0_resp[58]=9; ep0_resp[59]=4; ep0_resp[60]=2; ep0_resp[62]=0; ep0_resp[63]=8'hFF; ep0_resp[64]=8'h5D; ep0_resp[65]=8'h02;
                ep0_resp[67]=9; ep0_resp[68]=4; ep0_resp[69]=3; ep0_resp[71]=0; ep0_resp[72]=8'hFF; ep0_resp[73]=8'hFD; ep0_resp[74]=8'h13;
                ep0_resp[76]=77; ep0_resp[77]=8'h41; // pad descriptor to exact 153B
                ep0_len = 153;
            end else if (kind == 3) begin
                // USB-MIDI: Intf 0 AudioControl (01/01) + Intf 1 MIDIStreaming (01/03) EP1 IN Bulk 64B = 41 bytes
                ep0_resp[0]=9; ep0_resp[1]=2; ep0_resp[2]=41; ep0_resp[3]=0; ep0_resp[4]=2; ep0_resp[5]=1; ep0_resp[7]=8'h80; ep0_resp[8]=50;
                ep0_resp[9]=9; ep0_resp[10]=4; ep0_resp[11]=0; ep0_resp[13]=0; ep0_resp[14]=1; ep0_resp[15]=1; ep0_resp[16]=0;
                ep0_resp[18]=9; ep0_resp[19]=4; ep0_resp[20]=1; ep0_resp[22]=1; ep0_resp[23]=1; ep0_resp[24]=3; ep0_resp[25]=0;
                ep0_resp[27]=7; ep0_resp[28]=8'h24; // CS_INTERFACE
                ep0_resp[34]=7; ep0_resp[35]=5; ep0_resp[36]=8'h81; ep0_resp[37]=2; ep0_resp[38]=64; ep0_resp[40]=1;
                ep0_len = 41;
            end else if (kind == 4) begin
                // 4-port USB Hub (class 09) = 25 bytes
                ep0_resp[0]=9; ep0_resp[1]=2; ep0_resp[2]=25; ep0_resp[3]=0; ep0_resp[4]=1; ep0_resp[5]=1; ep0_resp[7]=8'hE0; ep0_resp[8]=50;
                ep0_resp[9]=9; ep0_resp[10]=4; ep0_resp[11]=0; ep0_resp[13]=1; ep0_resp[14]=9; ep0_resp[15]=0; ep0_resp[16]=0;
                ep0_resp[18]=7; ep0_resp[19]=5; ep0_resp[20]=8'h81; ep0_resp[21]=3; ep0_resp[22]=1; ep0_resp[24]=12;
                ep0_len = 25;
            end else if (kind == 6) begin
                // Nintendo Switch Pro (057e:2009): HID (03/00/00), EP1 IN 64B, EP2 OUT 64B = 41 bytes
                ep0_resp[0]=9; ep0_resp[1]=2; ep0_resp[2]=41; ep0_resp[3]=0; ep0_resp[4]=1; ep0_resp[5]=1; ep0_resp[7]=8'hA0; ep0_resp[8]=250;
                ep0_resp[9]=9; ep0_resp[10]=4; ep0_resp[11]=0; ep0_resp[13]=2; ep0_resp[14]=3; ep0_resp[15]=0; ep0_resp[16]=0;
                ep0_resp[18]=9; ep0_resp[19]=8'h21; ep0_resp[20]=8'h11; ep0_resp[21]=1; ep0_resp[23]=1; ep0_resp[24]=8'h22; ep0_resp[25]=64;
                ep0_resp[27]=7; ep0_resp[28]=5; ep0_resp[29]=8'h81; ep0_resp[30]=3; ep0_resp[31]=64; ep0_resp[33]=8;
                ep0_resp[34]=7; ep0_resp[35]=5; ep0_resp[36]=8'h02; ep0_resp[37]=3; ep0_resp[38]=64; ep0_resp[40]=8;
                ep0_len = 41;
            end else begin
                // LS Boot Keyboard = 34 bytes
                ep0_resp[0]=9; ep0_resp[1]=2; ep0_resp[2]=34; ep0_resp[3]=0; ep0_resp[4]=1; ep0_resp[5]=1; ep0_resp[7]=8'hA0; ep0_resp[8]=50;
                ep0_resp[9]=9; ep0_resp[10]=4; ep0_resp[11]=0; ep0_resp[13]=1; ep0_resp[14]=3; ep0_resp[15]=1; ep0_resp[16]=1;
                ep0_resp[18]=9; ep0_resp[19]=8'h21; ep0_resp[20]=8'h11; ep0_resp[21]=1; ep0_resp[23]=1; ep0_resp[24]=8'h22; ep0_resp[25]=63;
                ep0_resp[27]=7; ep0_resp[28]=5; ep0_resp[29]=8'h81; ep0_resp[30]=3; ep0_resp[31]=8; ep0_resp[33]=10;
                ep0_len = 34;
            end
        end
    endtask

    task load_gamepad_hid_report_desc;
        begin
            // 45-byte HID Report Descriptor:
            // Usage Page (Generic Desktop), Usage (Gamepad), Collection (App),
            // Report ID (1),
            // Usage (X), Usage (Y), Logical Min (0), Logical Max (255), Report Size (8), Report Count (2), Input (Data,Var,Abs)
            // Usage (Hat Switch), Logical Min (0), Logical Max (7), Report Size (4), Report Count (1), Input (Data,Var,Abs)
            // Usage Page (Button), Usage Min (1), Usage Max (12), Logical Min (0), Logical Max (1), Report Size (1), Report Count (12), Input (Data,Var,Abs)
            // End Collection
            ep0_resp[0]=8'h05; ep0_resp[1]=8'h01; // Usage Page (GD)
            ep0_resp[2]=8'h09; ep0_resp[3]=8'h05; // Usage (Gamepad)
            ep0_resp[4]=8'hA1; ep0_resp[5]=8'h01; // Collection (App)
            ep0_resp[6]=8'h85; ep0_resp[7]=8'h01; // Report ID (1)
            ep0_resp[8]=8'h09; ep0_resp[9]=8'h30; // Usage (X)
            ep0_resp[10]=8'h09; ep0_resp[11]=8'h31; // Usage (Y)
            ep0_resp[12]=8'h15; ep0_resp[13]=8'h00; // Log Min 0
            ep0_resp[14]=8'h26; ep0_resp[15]=8'hFF; ep0_resp[16]=8'h00; // Log Max 255
            ep0_resp[17]=8'h75; ep0_resp[18]=8'h08; // Report Size 8
            ep0_resp[19]=8'h95; ep0_resp[20]=8'h02; // Report Count 2
            ep0_resp[21]=8'h81; ep0_resp[22]=8'h02; // Input
            ep0_resp[23]=8'h09; ep0_resp[24]=8'h39; // Usage (Hat)
            ep0_resp[25]=8'h15; ep0_resp[26]=8'h00; // Log Min 0
            ep0_resp[27]=8'h25; ep0_resp[28]=8'h07; // Log Max 7
            ep0_resp[29]=8'h75; ep0_resp[30]=8'h04; // Report Size 4
            ep0_resp[31]=8'h95; ep0_resp[32]=8'h01; // Report Count 1
            ep0_resp[33]=8'h81; ep0_resp[34]=8'h02; // Input
            ep0_resp[35]=8'h05; ep0_resp[36]=8'h09; // Usage Page (Button)
            ep0_resp[37]=8'h19; ep0_resp[38]=8'h01; // Usage Min 1
            ep0_resp[39]=8'h29; ep0_resp[40]=8'h0C; // Usage Max 12
            ep0_resp[41]=8'h75; ep0_resp[42]=8'h01; // Report Size 1
            ep0_resp[43]=8'h95; ep0_resp[44]=8'h0C; // Report Count 12 -> total 45 bytes? Add Input at 45..47
            ep0_resp[45]=8'h81; ep0_resp[46]=8'h02; // Input
            ep0_resp[47]=8'hC0;                     // End Collection
            ep0_len = 48;
        end
    endtask

    // ---- Flash drive: 64 sectors, one bad one. NAKs, loses handshakes, is not ready at first ----
    reg [7:0] disk [0:64*512-1];
    reg [7:0] cbw [0:30];
    reg       d_itog = 0, d_otog = 0, d_stall = 0;
    integer   d_st = 0, d_n = 0, d_stat = 0, d_tur = 0, d_naks = 0, d_cnt = 0, d_rep = 0, d_lba = 0, d_len = 0, d_resets = 0, d_silent = 0, di;
    reg       p1_gone = 0;
    reg [1:0] p_chg = 2'b11;                                // DEV_MODE=7: hub ports with a changed connection
    reg       d_dead = 0;                                   // No answer to the next few packets
    initial for (di = 0; di < 64*512; di = di + 1) disk[di] = di[7:0] ^ di[15:8] ^ 8'h5A;

    task hs(input [7:0] pid); begin tx_buf[0] = pid; send_fs_pkt(1); end endtask

    task disk_out(input integer plen, input tog);
        integer k;
        begin
            d_cnt = d_cnt + 1;
            if (tog != d_otog) begin d_rep = d_rep + 1; hs(8'hD2); end        // A repeat: ACK and drop
            else if (d_cnt % 5 == 0 && !CLEAN) begin d_naks = d_naks + 1; hs(8'h5A); end
            else begin
                d_otog = ~d_otog;
                if (d_st == 0) begin
                    if (plen != 34) begin $display("FAIL CBW length %0d", plen); $fatal(1); end
                    for (k = 0; k < 31; k = k + 1) cbw[k] = rx_buf[1 + k];
                    d_len = {cbw[9], cbw[8]}; d_lba = {cbw[17], cbw[18], cbw[19], cbw[20]};
                    d_n = 0; d_stat = 0; d_st = (d_len == 0) ? 2 : 1;
                    if (cbw[15] == 8'h00) begin d_tur = d_tur + 1; d_stat = (d_tur < 3); end
                    if (cbw[15] == 8'h12) d_len = 36;
                    if (cbw[15] == 8'h28 && d_lba == 40) begin d_stat = 1; d_stall = 1; d_st = 2; end
                end else begin
                    for (k = 0; k < BULK; k = k + 1) disk[d_lba * 512 + d_n + k] = rx_buf[1 + k];
                    d_n = d_n + BULK; if (d_n == d_len) d_st = 2;
                end
                if (HS && d_cnt % 3 == 0) hs(8'h96);                    // NYET: taken, but the next one has to wait
                else if (d_cnt % 7 != 0 || CLEAN) hs(8'hD2);                                 // Now and then our ACK gets lost
            end
        end
    endtask

    task disk_in;
        integer k;
        begin
            d_cnt = d_cnt + 1;
            if (d_stall) hs(8'h1E);
            else if (d_st == 0 || d_cnt % 5 == 0 && !CLEAN) begin d_naks = d_naks + 1; hs(8'h5A); end
            else begin
                if (d_st == 1) begin
                    k = (d_len - d_n > BULK) ? BULK : d_len - d_n;
                    for (di = 0; di < k; di = di + 1)
                        tx_buf[1 + di] = (cbw[15] == 8'h28) ? disk[d_lba * 512 + d_n + di] :
                                         (cbw[15] == 8'h25) ? (di == 3 ? 8'd63 : di == 6 ? 8'd2 : 8'd0) : 8'd0;
                end else begin
                    k = 13;
                    for (di = 0; di < 13; di = di + 1) tx_buf[1 + di] = 0;
                    tx_buf[1] = "U"; tx_buf[2] = "S"; tx_buf[3] = "B"; tx_buf[4] = "S"; tx_buf[5] = cbw[4]; tx_buf[13] = d_stat;
                    if (cbw[15] == 8'h12) tx_buf[9] = 60;
                end
                send_data_pkt(1'b0, d_itog, k);
                // Our data arrived but the ACK did not: the same packet comes again
                if (!CLEAN && d_cnt % 11 == 0 && d_st == 1) d_rep = d_rep + 1;
                else begin
                    d_itog = ~d_itog;
                    if (d_st == 2) d_st = 0;
                    else begin d_n = d_n + k; if (d_n == d_len) d_st = 2; end
                end
            end
        end
    endtask

    // ---- The application: plain SCSI, no idea of USB ----
    real         t0;
    integer      disk_ok = 0, ai, got, bad, slow = 0;
    reg  [31:0]  aw;
    reg  [7:0]   seen [0:4095];

    task scsi(input [79:0] cdb, input [4:0] clen, input dir_in, input [31:0] len, input [1:0] want);
        integer k;
        begin
            @(posedge app_clk);
            for (k = 0; k < 10; k = k + 1) msc_cdb[8*k +: 8] <= cdb[8*(9-k) +: 8];
            msc_cdb_len <= clen; msc_in <= dir_in; msc_len <= len; msc_req <= 1; got = 0; t0 = $realtime;
            fork : xfer
                forever begin                               // Read, now and then slowly
                    @(posedge app_clk);
                    if (msc_rx_valid && msc_rx_ready) begin if (got < 4096) seen[got] = msc_rx_data; got = got + 1; end
                    msc_rx_ready <= dir_in && !(slow && ($random & 7) != 0);
                end
                if (!dir_in) begin                          // Write
                    k = 0;
                    while (k < len) begin
                        msc_tx_data <= k[7:0] ^ k[15:8] ^ 8'hC3; msc_tx_valid <= !(slow && ($random & 7) != 0);
                        @(posedge app_clk); #0.1;
                        if (msc_tx_valid && taken) k = k + 1;
                    end
                    msc_tx_valid <= 0;
                end
                begin
                    while (!msc_done) @(posedge app_clk);
                    while (dir_in && msc_status != 2 && got < len - msc_residue) @(posedge app_clk);
                    disable xfer;
                end
            join
            msc_tx_valid <= 0; msc_rx_ready <= 0;
            $display("  op %02x len %0d: status=%0d residue=%0d got=%0d, %0.0f us", cdb[79:72], len, msc_status, msc_residue, got,
                     ($realtime - t0) / 1000.0);
            if (msc_status != want) begin $display("FAIL status, wanted %0d", want); $fatal(1); end
            msc_req <= 0;
            @(posedge app_clk);
        end
    endtask
    reg taken = 0;                                          // tx handshake as it was at the clock edge
    always @(posedge app_clk) taken <= msc_tx_valid && msc_tx_ready;

    task rw(input wr, input [31:0] lba, input [15:0] n, input [1:0] want);
        scsi({wr ? 8'h2A : 8'h28, 8'd0, lba, 8'd0, n, 8'd0}, 10, !wr, n * 512, want);
    endtask
    task check(input [31:0] lba, input integer n, input mine);
        for (ai = 0; ai < n * 512; ai = ai + 1) begin
            aw = mine ? ai : lba * 512 + ai;
            if (seen[ai] !== (aw[7:0] ^ aw[15:8] ^ (mine ? 8'hC3 : 8'h5A))) begin
                $display("FAIL lba %0d byte %0d: %02x", lba, ai, seen[ai]); $fatal(1);
            end
        end
    endtask

    initial if (DEV_MODE >= 6) begin
        wait (rst_n); #1000;
        scsi(80'h0, 6, 0, 0, 2);                            // No drive yet: fails at once, does not hang
        wait (msc_ready);
        scsi(80'h0, 6, 0, 0, 1);                            // TEST UNIT READY: not yet
        scsi(80'h03000000120000000000, 6, 1, 18, 0);        // REQUEST SENSE
        scsi(80'h0, 6, 0, 0, 1);
        scsi(80'h0, 6, 0, 0, 0);
        scsi(80'h25000000000000000000, 10, 1, 8, 0);        // READ CAPACITY
        if ({seen[0], seen[1], seen[2], seen[3], seen[4], seen[5], seen[6], seen[7]} != 64'h0000003F_00000200) begin
            $display("FAIL capacity"); $fatal(1); end
        scsi(80'h12000000600000000000, 6, 1, 96, 0);        // INQUIRY, 96 asked, 36 there: short packet
        if (got != 36 || msc_residue != 60) begin $display("FAIL short data"); $fatal(1); end
        rw(0, 3, 1, 0); check(3, 1, 0);
        rw(0, 10, 5, 0); check(10, 5, 0);                   // More than both buffers, odd number
        rw(0, 0, 64, 0);                                    // 32 KB, for the speed
        if (got != 32768) begin $display("FAIL 32 KB: %0d", got); $fatal(1); end
        rw(1, 0, 64, 0);
        for (ai = 0; ai < 32768; ai = ai + 1) if (disk[ai] !== (ai[7:0] ^ ai[15:8] ^ 8'hC3)) begin
            $display("FAIL 32 KB written, byte %0d", ai); $fatal(1); end
        for (ai = 0; ai < 32768; ai = ai + 1) disk[ai] = ai[7:0] ^ ai[15:8] ^ 8'h5A;
        slow = 1;
        rw(0, 20, 4, 0); check(20, 4, 0);
        rw(1, 30, 3, 0);
        slow = 0;
        rw(0, 30, 3, 0); check(30, 3, 1);
        rw(0, 33, 1, 0); check(33, 1, 0);                   // Its neighbor is untouched
        rw(0, 40, 1, 1);                                    // Bad sector: STALL, then status 1
        rw(0, 63, 1, 0); check(63, 1, 0);

        // Let go in the middle of a read, ask for something else at once
        @(posedge app_clk);
        msc_cdb <= 80'h0004_00_05000000_0028; msc_cdb_len <= 10; msc_in <= 1; msc_len <= 2048; msc_req <= 1;
        wait (d_st == 1 && d_n >= 128); @(posedge app_clk) msc_req <= 0; @(posedge app_clk);
        rw(0, 7, 2, 0); check(7, 2, 0);
        if (d_resets != 1) begin $display("FAIL cancel: %0d resets", d_resets); $fatal(1); end

        // The drive dies in the middle of a command: error, recovery, and then it works again
        d_dead = 1; rw(0, 8, 1, 2);
        rw(0, 8, 1, 0); check(8, 1, 0);

        begin                                               // Pulled out in the middle of a read
            msc_cdb <= 80'h0004_00_05000000_0028; msc_len <= 2048; msc_req <= 1;
            wait (d_st == 1 && d_n >= 128);
            if (HUB) begin p1_gone = 1; p_chg[0] = 1; end else dev_present <= 0;
            wait (msc_done); if (msc_status != 2) begin $display("FAIL unplug"); $fatal(1); end
            $display("  pulled out: status=%0d", msc_status);
            @(posedge app_clk) msc_req <= 0;
            wait (!msc_ready);
            if (HUB) begin                                  // And put back
                #2000000 p1_gone = 0; p_chg[0] = 1; dev1_addr = 0; d_st = 0; d_itog = 0; d_otog = 0;
                wait (msc_ready); rw(0, 9, 2, 0); check(9, 2, 0);
            end
        end
        disk_ok = 1;
    end

    // Handle a decoded packet (from either FS PHY or LS PHY after PRE)
    task handle_packet;
        input is_ls;
        input integer plen;
        integer k, kind, mps0, chunk;
        reg [7:0] pid, bmReq, bReq;
        reg [15:0] wVal, wIdx, wLen;
        begin
            pid = is_ls ? ls_rx_buf[0] : rx_buf[0];
            if ((pid == 8'h2D || pid == 8'h69 || pid == 8'hE1) && !is_ls && p1_gone && rx_buf[1][6:0] == dev1_addr) begin
                cur_tok = 0; pid = 0;                       // Nobody there
            end

            // Determine active device kind for cur_addr
            if (DEV_MODE == 5) begin
                kind = 6;
            end else if (DEV_MODE == 6) begin
                kind = 7;
            end else if (!HUB) begin
                kind = DEV_MODE;
            end else begin
                if (is_ls) kind = 5; // LS Keyboard on Hub Port 2
                else if (cur_addr == 7'd0 && in_hub_port1) kind = P1; // FS Xbox360 on Hub Port 1
                else if (cur_addr == dev1_addr && dev1_addr != 0) kind = P1;
                else kind = 4; // Root Hub
            end
            mps0 = (kind == 5) ? 8 : (HS && kind != 2) ? 64 : 16;

            if (pid == 8'h2D || pid == 8'h69 || pid == 8'hE1) begin
                cur_tok  = pid;
                cur_addr = is_ls ? ls_rx_buf[1][6:0] : rx_buf[1][6:0];
                cur_ep   = is_ls ? {ls_rx_buf[2][2:0], ls_rx_buf[1][7]} : {rx_buf[2][2:0], rx_buf[1][7]};

                // Recompute kind with updated cur_addr
                if (DEV_MODE == 5) kind = 6;
                else if (DEV_MODE == 6) kind = 7;
                else if (!HUB) kind = DEV_MODE;
                else if (is_ls) kind = 5;
                else if ((cur_addr == 7'd0 && in_hub_port1) || (cur_addr == dev1_addr && dev1_addr != 0)) kind = P1;
                else kind = 4;
                mps0 = (kind == 5) ? 8 : (HS && kind != 2) ? 64 : 16;

                if (pid == 8'h69 && kind == 7 && cur_ep == 4'd2 && d_dead) begin
                    d_silent = d_silent + 1; if (d_silent == 3) begin d_dead = 0; d_silent = 0; end
                end else if (pid == 8'h69) begin // IN
                    if (cur_ep == 4'd0) begin
                        if (set_addr_pending) begin
                            send_data_pkt(is_ls, 1'b1, 0); // ZLP status
                            if (!HUB) dev1_addr = pending_addr;
                            else if (is_ls) begin dev2_addr = pending_addr; in_hub_port2 = 0; end
                            else if (in_hub_port1) begin dev1_addr = pending_addr; in_hub_port1 = 0; end
                            else hub_addr = pending_addr;
                            set_addr_pending = 0;
                        end else if (ep0_off < ep0_len) begin
                            chunk = (ep0_len - ep0_off > mps0) ? mps0 : (ep0_len - ep0_off);
                            for (k = 0; k < chunk; k = k + 1)
                                tx_buf[1 + k] = ep0_resp[ep0_off + k];
                            send_data_pkt(is_ls, ep0_tog, chunk);
                            ep0_off = ep0_off + chunk;
                            ep0_tog = ~ep0_tog;
                        end else begin
                            send_data_pkt(is_ls, 1'b1, 0);
                        end
                    end else if (cur_ep == 4'd1) begin
                        if (kind == 0 || kind == 5 || kind == 7) begin
                            // Keyboard report: modifiers=0x02 (LShift), key1=0x04 ('a'), key2=0x05 ('b')
                            tx_buf[1]=8'h02; tx_buf[2]=0; tx_buf[3]=8'h04; tx_buf[4]=8'h05;
                            tx_buf[5]=0; tx_buf[6]=0; tx_buf[7]=0; tx_buf[8]=0;
                            if (is_ls) begin send_data_pkt(1'b1, ls_ep1_tog, 8); ls_ep1_tog = ~ls_ep1_tog; end
                            else       begin send_data_pkt(1'b0, ep1_tog, 8);    ep1_tog = ~ep1_tog; end
                        end else if (kind == 1) begin
                            // Custom HID Gamepad: ReportID=1, X=0xC0 (+64), Y=0x40 (-64), Hat=2 (East/Right) + Btns=0x0A5
                            tx_buf[1]=8'h01; tx_buf[2]=8'hC0; tx_buf[3]=8'h40;
                            tx_buf[4]=8'h52; // low nibble Hat=2, high nibble Btns[3:0]=5
                            tx_buf[5]=8'h0A; // Btns[11:4]=0x0A -> Btns = 12'h0A5
                            send_data_pkt(1'b0, ep1_tog, 5);
                            ep1_tog = ~ep1_tog;
                        end else if (kind == 2) begin
                            // Xbox 360 20-byte report: Dpad UP+RIGHT, A+START, LT=0x80, RT=0xFF, LX=+100, LY=-50, RX=+30, RY=-20
                            for (k = 0; k < 20; k = k + 1) tx_buf[1 + k] = 8'h00;
                            tx_buf[1]=8'h00; tx_buf[2]=8'h14;
                            tx_buf[3]=8'h19; // UP(0x01) | RIGHT(0x08) | START(0x10)
                            tx_buf[4]=8'h10; // A(0x10)
                            tx_buf[5]=8'h80; // LT
                            tx_buf[6]=8'hFF; // RT
                            tx_buf[8]=8'h64; // LX MSB (+100)
                            tx_buf[10]=8'hCE; // LY MSB (-50)
                            tx_buf[12]=8'h1E; // RX MSB (+30)
                            tx_buf[14]=8'hEC; // RY MSB (-20)
                            send_data_pkt(1'b0, ep1_tog, 20);
                            ep1_tog = ~ep1_tog;
                        end else if (kind == 3) begin
                            // USB-MIDI: 2 x 4-byte Event Packets (Note On C4 vel 127 + Note Off C4)
                            tx_buf[1]=8'h09; tx_buf[2]=8'h90; tx_buf[3]=8'h3C; tx_buf[4]=8'h7F;
                            tx_buf[5]=8'h08; tx_buf[6]=8'h80; tx_buf[7]=8'h3C; tx_buf[8]=8'h00;
                            send_data_pkt(1'b0, ep1_tog, 8);
                            ep1_tog = ~ep1_tog;
                        end else if (kind == 6 && swp_wake_ok >= 1) begin
                            // Switch Pro 12B report 0x30: A|R|Plus|Up|Right|ZL, LX=+64, LY=-65, RX=-64, RY=+63
                            for (k = 0; k < 12; k = k + 1) tx_buf[1 + k] = 8'h00;
                            tx_buf[1]  = 8'h30;
                            tx_buf[4]  = 8'h48; // A (bit3) | R/RB (bit6)
                            tx_buf[5]  = 8'h02; // Plus/Start (bit1)
                            tx_buf[6]  = 8'h86; // Up (bit1) | Right (bit2) | ZL/LT (bit7)
                            tx_buf[7]  = 8'h00; tx_buf[8]  = 8'h0C; tx_buf[9]  = 8'hC0;
                            tx_buf[10] = 8'h00; tx_buf[11] = 8'h04; tx_buf[12] = 8'h40;
                            send_data_pkt(1'b0, ep1_tog, 12);
                            ep1_tog = ~ep1_tog;
                        end
                    end else if (cur_ep == 4'd2 && kind == 7) begin
                        disk_in;
                    end else if (cur_ep == 4'd2 && kind == 0) begin
                        // Boot Mouse on intf1 EP2 IN: Left+Right btn=3, dx=+12, dy=-7, wheel=+1
                        tx_buf[1]=8'h03; tx_buf[2]=8'h0C; tx_buf[3]=8'hF9; tx_buf[4]=8'h01;
                        send_data_pkt(1'b0, ep2_tog, 4);
                        ep2_tog = ~ep2_tog;
                    end
                end
            end else if (pid == 8'hC3 || pid == 8'h4B) begin // DATA0/DATA1
                if (cur_tok == 8'h2D && plen >= 11) begin // SETUP payload
                    bmReq = is_ls ? ls_rx_buf[1] : rx_buf[1];
                    bReq  = is_ls ? ls_rx_buf[2] : rx_buf[2];
                    wVal  = is_ls ? {ls_rx_buf[4], ls_rx_buf[3]} : {rx_buf[4], rx_buf[3]};
                    wIdx  = is_ls ? {ls_rx_buf[6], ls_rx_buf[5]} : {rx_buf[6], rx_buf[5]};
                    wLen  = is_ls ? {ls_rx_buf[8], ls_rx_buf[7]} : {rx_buf[8], rx_buf[7]};
                    ep0_off = 0; ep0_len = 0; ep0_tog = 1;
                    if (kind == 7 && bmReq == 8'h21 && bReq == 8'hFF) begin d_resets = d_resets + 1; d_st = 0; d_stall = 0; end
                    if (kind == 7 && bmReq == 8'h02 && bReq == 8'h01) begin
                        if (wIdx[7]) begin d_itog = 0; d_stall = 0; end else d_otog = 0;
                    end

                    if (bmReq == 8'h80 && bReq == 8'h06) begin
                        if (wVal[15:8] == 8'h01) begin
                            if (kind == 6 && cur_addr == 7'd0 && !swp_empty_done) begin
                                // Simulate 8BitDo M30 empty first probe packet!
                                ep0_len = 0;
                                swp_empty_done = 1'b1;
                            end else begin
                                load_dev_desc(kind);
                            end
                        end else if (wVal[15:8] == 8'h02) load_cfg_desc(kind);
                        if (wLen < ep0_len) ep0_len = wLen;
                    end else if (bmReq == 8'hC1 && bReq == 8'h01 && wVal == 16'h0100) begin
                        // Linux xpad.c optional third-party Xbox 360 magic init read
                        xinput_magic_ok = xinput_magic_ok + 1;
                        for (k = 0; k < 20; k = k + 1) ep0_resp[k] = 8'h00;
                        ep0_len = (wLen < 20) ? wLen : 20;
                    end else if (bmReq == 8'h81 && bReq == 8'h06 && wVal[15:8] == 8'h22) begin
                        load_gamepad_hid_report_desc();
                        if (wLen < ep0_len) ep0_len = wLen;
                    end else if (bmReq == 8'h00 && bReq == 8'h05) begin
                        pending_addr = wVal[6:0];
                        set_addr_pending = 1;
                    end else if (bmReq == 8'hA0 && bReq == 8'h06 && wVal[15:8] == 8'h29) begin
                        // Hub descriptor: 2 active ports (Port 1 FS Xbox360, Port 2 LS Keyboard)
                        ep0_resp[0]=9; ep0_resp[1]=8'h29; ep0_resp[2]=2; ep0_resp[5]=1;
                        ep0_len = (wLen < 9) ? wLen : 9;
                    end else if (bmReq == 8'h23 && bReq == 8'h03) begin
                        // Hub SET_FEATURE
                        if (wVal == 16'd8) hub_port_pwr[wIdx[3:0] - 1] = 1'b1;
                        if (wVal == 16'd4) begin
                            hub_port_rst[wIdx[3:0] - 1] = 1'b1;
                            if (wIdx == 16'd1) in_hub_port1 = 1'b1;
                            if (wIdx == 16'd2) in_hub_port2 = 1'b1;
                        end
                    end else if (bmReq == 8'h23 && bReq == 8'h01 && wVal == 16'd16) begin
                        p_chg[wIdx[1:0] - 1] = 1'b0;
                    end else if (bmReq == 8'hA3 && bReq == 8'h00) begin
                        // Hub GET_PORT_STATUS
                        if (wIdx == 16'd1) begin
                            // Port 1: FS device connected & powered
                            ep0_resp[0] = 8'h03; ep0_resp[1] = 8'h01; // POWER | ENABLE | CONN (FS)
                            ep0_resp[2] = 8'h01; ep0_resp[3] = 8'h00;
                        end else if (wIdx == 16'd2) begin
                            // Port 2: LS device connected & powered (bit 9 = 0x0200 = LOW_SPEED!)
                            ep0_resp[0] = 8'h03; ep0_resp[1] = 8'h03; // LOW_SPEED | POWER | ENABLE | CONN
                            ep0_resp[2] = 8'h01; ep0_resp[3] = 8'h00;
                        end else begin
                            ep0_resp[0]=0; ep0_resp[1]=8'h01; ep0_resp[2]=0; ep0_resp[3]=0;
                        end
                        if (DEV_MODE == 7 && (wIdx == 16'd1 || wIdx == 16'd2)) begin
                            ep0_resp[2] = p_chg[wIdx[1:0] - 1];
                            if (HS && wIdx == 16'd1) ep0_resp[1] = 8'h05;       // High-Speed
                            if (wIdx == 16'd1 && p1_gone) begin ep0_resp[0] = 8'h00; ep0_resp[1] = 8'h01; end
                        end
                        ep0_len = 4;
                    end
                    tx_buf[0] = 8'hD2; // ACK
                    if (is_ls) send_ls_pkt(1);
                    else       send_fs_pkt(1);
                end else if (cur_tok == 8'hE1 && kind == 7 && cur_ep == 4'd3) begin
                    disk_out(plen, pid == 8'h4B);
                end else if (cur_tok == 8'hE1) begin // OUT payload
                    if (cur_ep == 4'd1 && kind == 2) begin
                        if (plen == 6 && rx_buf[1] == 8'h01 && rx_buf[2] == 8'h03 && rx_buf[3] == 8'h06)
                            led_init_ok = led_init_ok + 1;
                        if (plen == 11 && rx_buf[1] == 8'h00 && rx_buf[2] == 8'h08 && rx_buf[4] == 8'hAA && rx_buf[5] == 8'h55)
                            rumble_ok = rumble_ok + 1;
                    end else if (cur_ep == 4'd2 && kind == 6) begin
                        if (plen == 5 && rx_buf[1] == 8'h80 && rx_buf[2] == 8'h04)
                            swp_wake_ok = swp_wake_ok + 1;
                    end
                    tx_buf[0] = 8'hD2; // ACK
                    if (is_ls) send_ls_pkt(1);
                    else       send_fs_pkt(1);
                end
            end
        end
    endtask

    // FS RX monitor (also catches PRE PID 0x3C which has NO EOP!)
    always @(posedge clk) begin
        if (dev_rx_valid) begin
            if (!pre_seen && rx_len == 0 && dev_rx_data == 8'h3C) begin
                pre_seen    <= 1'b1;
                pre_pkt_cnt <= pre_pkt_cnt + 1;
                rx_len      <= 0;
            end else if (!pre_seen) begin
                rx_buf[rx_len] <= dev_rx_data;
                rx_len <= rx_len + 1;
            end
        end
        if (dev_rx_eop && !pre_seen) begin
            if (rx_len > 0) handle_packet(1'b0, rx_len);
            rx_len <= 0;
        end
    end

    // LS RX monitor (active after PRE in Hub mode)
    always @(posedge clk) begin
        if (pre_seen) begin
            if (ls_rx_valid) begin
                ls_rx_buf[ls_rx_len] <= ls_rx_data;
                ls_rx_len <= ls_rx_len + 1;
            end
            if (ls_rx_eop) begin
                if (ls_rx_len > 0) handle_packet(1'b1, ls_rx_len);
                ls_rx_len <= 0;
                pre_seen  <= 1'b0;
            end
        end else begin
            ls_rx_len <= 0;
        end
    end

    // Check output assertions
    integer kbd_ok = 0, mouse_ok = 0, pad_ok = 0, rel_ok = 0, midi_on_ok = 0, midi_off_ok = 0;
    integer hub_xbox_ok = 0, hub_lskbd_ok = 0;

    always @(posedge hclk) begin
        if (kbd_report) begin
            if (kbd_modifiers == 8'h02 && kbd_key1 == 8'h04 && kbd_key2 == 8'h05) begin
                kbd_ok <= kbd_ok + 1;
                if (HUB && dev_idx == 2'd1) hub_lskbd_ok <= hub_lskbd_ok + 1;
            end
        end
        if (mouse_report) begin
            if (mouse_btn == 8'h03 && mouse_dx == 12'sd12 && mouse_dy == -12'sd7 && mouse_wheel == 8'sd1)
                mouse_ok <= mouse_ok + 1;
        end
        if (pad_report) begin
            if (DEV_MODE == 1) begin
                // Generic HID Gamepad: X=0xC0 -> +64, Y=0x40 -> -64, Hat=2 (Right=0x1), Btns=12'h0A5
                if (pad_lx == 8'sd64 && pad_ly == -8'sd64 && pad_dpad == 4'h1 && pad_btns == 12'h0A5)
                    pad_ok <= pad_ok + 1;
            end else if (DEV_MODE == 2 || DEV_MODE == 4) begin
                // Xbox 360: UP|RIGHT=4'h9, A(bit1)|START(bit8)=12'h102, LT=0x80, RT=0xFF, LX=100, LY=-50, RX=30, RY=-20
                if (pad_dpad == 4'h9 && pad_btns == 12'h102 && pad_lt == 8'h80 && pad_rt == 8'hFF &&
                    pad_lx == 8'sd100 && pad_ly == -8'sd50 && pad_rx == 8'sd30 && pad_ry == -8'sd20) begin
                    pad_ok <= pad_ok + 1;
                    if (DEV_MODE == 4 && dev_idx == 2'd0) hub_xbox_ok <= hub_xbox_ok + 1;
                    if (DEV_MODE == 2) pad_rumble <= 16'hAA55; // trigger rumble OUT test!
                end
            end else if (DEV_MODE == 5) begin
                if (pad_ok == 0 && pad_dpad == 4'h9 && pad_btns == 12'h142 &&
                    pad_lt == 8'hFF && pad_rt == 8'h00 &&
                    pad_lx == 8'sd64 && pad_ly == -8'sd65 && pad_rx == -8'sd64 && pad_ry == 8'sd63) begin
                    pad_ok      <= 1;
                    dev_present <= 1'b0; // trigger hot-unplug release test!
                end else if (pad_ok >= 1 && dev_connected == 4'd0 &&
                             pad_dpad == 4'd0 && pad_btns == 12'd0 &&
                             pad_lx == 8'sd0 && pad_ly == 8'sd0 && pad_lt == 8'd0) begin
                    rel_ok <= 1;
                end
            end
        end
        if (midi_valid) begin
            if (midi_pkt == 32'h0990_3C7F) midi_on_ok  <= midi_on_ok + 1;
            if (midi_pkt == 32'h0880_3C00) midi_off_ok <= midi_off_ok + 1;
        end
    end

    // Debug UART receiver (CFG_UART_DBG=1). Bit time is real time, not usbclk, so it only reads
    // correctly if the divider matches the clock of the selected engine.
    localparam real UART_BIT = 1.0e9 / 115200.0; // ns
    reg [7:0]    uart_ch;
    reg [8*80:1] uart_line = 0;
    integer      uart_i;
    always @(negedge dbg_uart_tx) if (rst_n && `USB_HOST_ENABLE_UART_DBG) begin
        #(UART_BIT * 1.5);
        for (uart_i = 0; uart_i < 8; uart_i = uart_i + 1) begin
            uart_ch[uart_i] = dbg_uart_tx;
            #(UART_BIT);
        end
        if (!dbg_uart_tx || uart_ch > 8'h7E || (uart_ch < 8'h20 && uart_ch != 8'h0A && uart_ch != 8'h0D)) begin
            $display("FAIL [DEBUG_UART]: stop=%b char=%02x, wrong baud rate?", dbg_uart_tx, uart_ch);
            $fatal(1);
        end
        if (uart_ch == 8'h0A) begin
            $display("UART: %0s", uart_line);
            uart_line = 0;
        end else if (uart_ch != 8'h0D)
            uart_line = {uart_line[8*79:1], uart_ch};
    end

    integer cyc = 0;
    initial begin
        rst_n = 0;
        repeat (16) @(posedge clk);
        rst_n = 1;

        while (cyc < (DEV_MODE >= 6 ? 40000000 : `USB_HOST_ENABLE_UART_DBG ? 8000000 : 4000000)) begin // debug text takes time
            @(posedge clk);
            cyc = cyc + 1;
            if (DEV_MODE == 0 && kbd_ok >= 1 && mouse_ok >= 1) begin
                $display("PASS [DEV_MODE=0 Composite Kbd+Mouse]: conn=%b kbd=%0d mouse=%0d (cycles=%0d)",
                         dev_connected, kbd_ok, mouse_ok, cyc);
                $finish(0);
            end
            if (DEV_MODE == 1 && pad_ok >= 1) begin
                $display("PASS [DEV_MODE=1 HID Gamepad ReportDesc]: conn=%b pad_lx=%0d pad_ly=%0d dpad=%x btns=%03x (cycles=%0d)",
                         dev_connected, pad_lx, pad_ly, pad_dpad, pad_btns, cyc);
                $finish(0);
            end
            if (DEV_MODE == 2 && pad_ok >= 1 && led_init_ok >= 1 && xinput_magic_ok >= 1 && rumble_ok >= 1) begin
                $display("PASS [DEV_MODE=2 Xbox360 XInput]: conn=%b led=%0d magic=%0d pad=%0d rumble=%0d (cycles=%0d)",
                         dev_connected, led_init_ok, xinput_magic_ok, pad_ok, rumble_ok, cyc);
                $finish(0);
            end
            if (DEV_MODE == 3 && midi_on_ok >= 1 && midi_off_ok >= 1) begin
                $display("PASS [DEV_MODE=3 USB-MIDI]: conn=%b note_on=%0d note_off=%0d (cycles=%0d)",
                         dev_connected, midi_on_ok, midi_off_ok, cyc);
                $finish(0);
            end
            if (DEV_MODE == 4 && hub_xbox_ok >= 1 && hub_lskbd_ok >= 1 && (pre_pkt_cnt >= 1 || HS)) begin
                $display("PASS [DEV_MODE=4 4-Port Hub + FS Xbox(0x81) + LS Kbd(PRE)]: conn=%b xbox=%0d lskbd=%0d pre=%0d (cycles=%0d)",
                         dev_connected, hub_xbox_ok, hub_lskbd_ok, pre_pkt_cnt, cyc);
                $finish(0);
            end
            if (DEV_MODE >= 6 && disk_ok && kbd_ok >= 1 && (!HUB || hub_lskbd_ok >= 5)) begin
                $display("PASS [DEV_MODE=%0d%0s Flash drive + %0s]: conn=%b kbd=%0d naks=%0d repeats=%0d (cycles=%0d)",
                         DEV_MODE, HS ? " HS" : "", HUB ? "LS kbd, on a hub" : "kbd, one device ", dev_connected, kbd_ok, d_naks, d_rep, cyc);
                $finish(0);
            end
            if (DEV_MODE == 5 && pad_ok >= 1 && swp_wake_ok >= 1 && rel_ok >= 1) begin
                $display("PASS [DEV_MODE=5 SwitchPro(057e:2009)+EmptyProbe+UnplugRelease]: wake=%0d pad=%0d release=%0d (cycles=%0d)",
                         swp_wake_ok, pad_ok, rel_ok, cyc);
                $finish(0);
            end
        end

        $display("FAIL [DEV_MODE=%0d]: timeout! conn=%b conerr=%b kbd=%0d mouse=%0d pad=%0d rel=%0d led=%0d mag=%0d swp=%0d rmb=%0d midi=%0d/%0d hub=%0d/%0d pre=%0d",
                 DEV_MODE, dev_connected, conerr, kbd_ok, mouse_ok, pad_ok, rel_ok, led_init_ok,
                 xinput_magic_ok, swp_wake_ok, rumble_ok,
                 midi_on_ok, midi_off_ok, hub_xbox_ok, hub_lskbd_ok, pre_pkt_cnt);
        $fatal(1);
    end
endmodule
