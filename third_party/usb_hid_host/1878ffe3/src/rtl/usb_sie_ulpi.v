// usb_sie_ulpi.v : USB 2.0 FS/LS/PRE Host SIE for a ULPI PHY (runs on hardware with a USB3300)
//                   ENABLE_HS=1 adds High-Speed, and splits for slower devices behind a High-Speed hub.
//
// Byte-level counterpart of usb_sie_phy.v. Same registers, same DMA port, same firmware
// (contract: doc/usb_sie_regs.md). One clock: the PHY's 60 MHz CLKOUT.
//
// The PHY does SYNC, NRZI, bit stuffing, EOP, clock recovery, PRE and LS keep-alive.
// What is left is one loop, the same for every packet in either direction:
//
//     S_IDLE -> S_LOAD -> S_CMD -> S_TX -> S_WAIT -> S_GAP -> (next packet or S_IDLE)
//               fetch PID  TX CMD   bytes   for SE0   turnaround, then decide
//
// A PHY register write takes the same S_CMD/S_TX path: command, one data byte, STP.
//
// Pads: DATA out and STP come straight from flip-flops. DIR acts directly on the output enable
// (required, the PHY takes the bus in that clock). NXT selects the next byte, one step deep.
//
// References: [DS] USB3300 datasheet    [ULPI] ULPI specification rev 1.1

`default_nettype none

module usb_sie_ulpi #(
    parameter integer ADDR_W         = 13,
    parameter [0:0]   ENABLE_HUB_PRE = 1'b1,
    parameter [0:0]   ENABLE_HS      = 1'b0,
    // OTG Control: both pulldowns, VBUS on through CPEN. Use 8'h06 if CPEN does not switch VBUS.
    parameter [7:0]   OTG_CTRL       = 8'h66
) (
    input  wire              clk,          // 60 MHz ULPI CLKOUT
    input  wire              rst_n,

    // ULPI
    input  wire              ulpi_dir,
    input  wire              ulpi_nxt,
    output reg               ulpi_stp,
    input  wire [7:0]        ulpi_data_i,
    output wire [7:0]        ulpi_data_o,
    output wire              ulpi_data_oe,

    // Slim 2-read / 3-write MMIO interface (0x1000_0000 .. 0x1000_000B)
    input  wire              reg_sel,
    input  wire              reg_we,
    input  wire [3:2]        reg_addr,
    input  wire [31:0]       reg_wdata,
    output wire [31:0]       reg_rdata,

    // Zero-copy byte-DMA to unified 8-bit BRAM
    output wire              dma_req,
    output wire              dma_we,
    output reg  [ADDR_W-1:0] dma_addr,
    output wire [7:0]        dma_wdata,
    input  wire [7:0]        dma_rdata,
    input  wire              dma_ack,

    // Status outputs
    output wire              dev_attached,
    output wire              dev_fs
);

    localparam [3:0]
        NIB_ACK   = 4'h2, NIB_NAK   = 4'hA, NIB_STALL = 4'hE,
        NIB_NYET  = 4'h6;       // HS OUT: taken, but no room for another one. That one will get a NAK.

    localparam [2:0]
        NIB_DATA    = 3'h3,     // DATA0 = 3, DATA1 = B
        RES_ACK     = 3'd0,
        RES_NAK     = 3'd1,
        RES_STALL   = 3'd2,
        RES_TIMEOUT = 3'd3,
        RES_CRC_ERR = 3'd4,
        RES_PID_ERR = 3'd5,
        RES_NYET    = 3'd6;     // Splits only: the hub is not done yet

    localparam [2:0]
        S_IDLE = 3'd0,
        S_LOAD = 3'd1,  // Fetch the PID byte from BRAM
        S_CMD  = 3'd2,  // Command byte on the bus, waiting for the PHY to take it
        S_TX   = 3'd3,  // Bytes, CRC16, STP
        S_WAIT = 3'd4,  // Packet on the wire (ours or the device's): wait for its SE0
        S_GAP  = 3'd5;  // EOP + inter-packet gap, then decide what comes next

    localparam [2:0]    // What the current packet is
        PH_SOF  = 3'd0,
        PH_REG  = 3'd1, // Not a packet: PHY register write
        PH_TOK  = 3'd2,
        PH_DATA = 3'd3,
        PH_ACK  = 3'd4,
        PH_RX   = 3'd5, // Device response
        PH_SPL  = 3'd7, // SPLIT token in front of the token
        PH_CHP  = 3'd6; // Not a packet: our answer to the device's chirp, K and J in turns until reset ends

    // PHY mode: [1:0] = XcvrSelect. 01 = FS, 10 = LS, 11 = LS behind an FS hub (PHY adds PRE)
    localparam [2:0] M_HS  = 3'b000,
                     M_SE0 = 3'b100;  // Bus reset. Chirps use the same mode.

    localparam integer LW = ENABLE_HS ? 10 : 7;     // Packet length: up to 512 or 64 bytes

    // =========================================================================
    // 1. Registers
    // =========================================================================
    reg        ctrl_reset, ctrl_sof_en, ctrl_root_fs;
    reg        xfer_is_tx;
    reg [1:0]  xfer_mode;       // XcvrSelect for this transfer
    reg [LW-1:0] xfer_tx_len;   // IN: 512 = that many bytes are fine, else 64
    reg        stat_busy;       // Set by the CPU. Busy while in S_IDLE = transfer not yet started
    reg [2:0]  stat_res;        // TIMEOUT until the device's PID arrives, then the verdict so far

    reg [5:0]  us_presc;
    reg [9:0]  sof_us;
    reg [10:0] ms_cnt;
    reg        sof_pending;

    reg        attach_r, attach_fs_r;

    // Keep these encodings: tools that re-encode them make the module larger
    (* fsm_encoding = "none" *) reg [2:0] st, ph;
    reg [2:0]  mode;            // Currently in the PHY
    reg        boot;            // OTG Control not written yet
    reg        dir_q;
    reg [1:0]  line_state;      // {D+, D-}
    reg        line_live;       // Not SE0 at some time since S_CMD, so an SE0 now ends a packet
    reg [7:0]  tx_byte;         // Drives the pads
    reg [7:0]  hold;            // Next TX byte, or the RX byte just received
    reg [7:0]  hold2, hold3;    // TX bytes after that
    reg        hold_v, hold2_v, hold3_v;
    reg        rx_rdy;
    reg        rx_data1;        // The last packet received was DATA1
    reg [15:0] crc;
    reg [LW-1:0] byte_cnt;      // TX: bytes left to fetch, counts up to 0. RX: length.
                                // The CPU reads the length after busy clears, so SOF, ACK and
                                // register writes must never touch it.
    // One counter, one job at a time. Counts up to 31:
    //   S_IDLE  us without a line change (attach filter)   S_WAIT  us without SE0 (timeout)
    //   S_GAP   turnaround                                 S_TX    bytes sent that are not from BRAM
    // 31 us covers the 18 bit times a device may take [USB 2.0 7.1.19] at either speed.
    reg [4:0]  timer;
    localparam [4:0] T_ATTACH = ~5'd5, T_GAP_FS = ~5'd19, T_GAP_LS = ~5'd4;
    // HS [ULPI Table 10]: 15 clocks or more between our packets, 14 or less before our ACK, 92 or more for the device
    localparam [4:0] T_GAP_HS = ~5'd22, T_ACK_HS = ~5'd3, T_WAIT_HS = ~5'd3 /* us */, T_CHIRP = ~5'd25 /* 2 us */;

    // High-Speed. All of this is constant with ENABLE_HS=0.
    reg        hs_r;            // Host and device have agreed on it: from the end of reset until the next one
    reg        chirp_k;         // The device has sent its chirp K
    reg        chirp_j;         // We are sending J
    reg        rx_act_r;        // RxActive
    reg        xfer_split;      // This transfer starts with a SPLIT token
    reg [6:0]  uframe;          // us, 0..124
    wire       hs = ENABLE_HS & hs_r;
    wire       split    = hs & xfer_split;
    wire       tok_only = split & !xfer_mode[1];    // No data after the token, a handshake is all there is

    assign dev_attached = attach_r;
    assign dev_fs       = attach_fs_r;

    // =========================================================================
    // 2. ULPI bus. A clock where DIR just changed belongs to nobody.
    // =========================================================================
    wire bus_own = ~ulpi_dir & ~dir_q;
    wire phy_own =  ulpi_dir &  dir_q;
    wire accept  = bus_own & ulpi_nxt;          // PHY takes tx_byte
    wire rx_cmd  = phy_own & ~ulpi_nxt;         // Status byte: [1:0] LineState, [5:4] event

    assign ulpi_data_o  = tx_byte;
    assign ulpi_data_oe = bus_own;

    wire us_tick  = (us_presc == 6'd59);
    wire line_se0 = (line_state == 2'b00);
    wire line_k   = (line_state == 2'b01);      // Chirp K, with the PHY in M_SE0
    wire line_chg = rx_cmd && ({ulpi_data_i[0], ulpi_data_i[1]} != line_state);

    // =========================================================================
    // 3. PHY mode wanted by the next action
    // =========================================================================
    // No start in the last 104 us of a frame. HS: in the last 13 us of a microframe, 512 bytes take 11.
    wire       late     = hs ? (uframe[6:4] == 3'b111) : (sof_us[9:7] == 3'b111);
    wire       xfer_go  = stat_busy && !sof_pending && (!ctrl_sof_en || !late);
    wire [2:0] mode_req = ctrl_reset ? M_SE0 :
                          hs         ? M_HS  :
                          xfer_go    ? {1'b0, xfer_mode} :
                                       {1'b0, !ctrl_root_fs, ctrl_root_fs};   // 01 or 10
    wire       is_fs    = ~mode[1];

    // Function Control: SuspendM | Reset | OpMode | TermSelect | XcvrSelect.
    // SE0 = HS termination, OpMode 10b [ULPI 3.8.5.1]. Leaving SE0 (and at power-up) also resets
    // the transceiver, which makes the PHY send a fresh LineState [ULPI 3.5]. Not needed for HS, all bits but SuspendM 0.
    wire [7:0] func_ctrl = {2'b01, (mode == M_SE0) & !hs, (mode_req == M_SE0), 1'b0,
                            (mode_req != M_SE0) & !hs, mode_req[1:0]};

    // =========================================================================
    // 4. Byte path: BRAM -> hold, hold2 or hold3 -> tx_byte -> PHY, and PHY -> hold -> BRAM
    //    A byte from BRAM goes to the first free place, so HS can take one on every clock.
    //    The PHY may take bytes on consecutive clocks at the start of a packet and the next byte
    //    must follow NXT at once [ULPI 3.8.2.2]. A USB3300 takes the PID and two bytes that way, so the
    //    byte after those has to be here too. The command waits until everything before it is.
    // =========================================================================
    wire from_ram = ph[1];                      // PH_TOK, PH_DATA
    wire more     = (byte_cnt != 0);
    wire load_go  = (st == S_LOAD) && hold_v && (hold3_v || (!more && !dma_ack));
    wire pop      = load_go || (accept && hold_v);
    wire put      = dma_ack && from_ram;

    wire fetch    = from_ram && (st == S_LOAD || st == S_CMD || st == S_TX) && more &&
                    !hold3_v && !(dma_ack && (hold2_v || !ENABLE_HS));

    // Bytes made here once hold is empty: CRC16 (low byte first), SOF frame number with its CRC5
    // (always 0 as upstream, but High-Speed hubs find the start of a frame by it), or register data. On LS the SOF PID goes alone: the PHY turns it into
    // a keep-alive [DS 6.1.7.2].
    wire       chirping = ENABLE_HS && (ph == PH_CHP);
    wire       own_left = chirping ? ctrl_reset :
                          (ph == PH_DATA || (ph == PH_SOF && is_fs)) ? !timer[1] :
                          (ph == PH_REG) && !timer[0];
    wire [7:0] own_byte = (ph == PH_DATA) ? ~crc[7:0] :
                          (ph == PH_SOF)  ? (ENABLE_HS ? (timer[0] ? {sof_crc5, ms_cnt[10:8]} : ms_cnt[7:0]) : {3'd0, timer[0], 4'd0}) :
                          chirping        ? {8{chirp_j}} :
                          boot            ? OTG_CTRL : func_ctrl;

    // byte_cnt starts at -2 and stops at 65 (513). OK: 0..64 (512), and -2..61 (509) still go to BRAM.
    wire rx_big    = ENABLE_HS & xfer_tx_len[LW-1];
    wire rx_neg    = ENABLE_HS ? (&byte_cnt[LW-1:LW-2]) : (&byte_cnt[6:5]);
    wire [9:0] cnt = byte_cnt;
    wire rx_top    = rx_big ? cnt[9] : cnt[6];
    wire rx_full   = !rx_neg && rx_top && cnt[0];
    wire rx_len_ok = !rx_neg && !rx_full;
    wire rx_dma_ok = rx_neg || !(rx_top || ((&cnt[5:1]) && (!rx_big || (&cnt[8:6]))));
    wire rx_first  = rx_rdy && (ph == PH_RX) && (stat_res == RES_TIMEOUT);
    wire rx_pay    = rx_rdy && (ph == PH_RX) && (stat_res != RES_TIMEOUT);
    wire pid_ok    = (hold[7:4] == ~hold[3:0]);
    wire rx_wr     = rx_pay && !xfer_is_tx && rx_dma_ok;

    assign dma_req   = fetch | rx_wr;
    assign dma_we    = rx_wr;
    assign dma_wdata = hold;

    wire [4:0]  sof_crc5 = ~crc5_frame(ms_cnt);
    function [4:0] crc5_frame(input [10:0] d);
        integer i;
        begin
            crc5_frame = 5'h1F;
            for (i = 0; i < 11; i = i + 1)
                crc5_frame = {1'b0, crc5_frame[4:1]} ^ ((crc5_frame[0] ^ d[i]) ? 5'h14 : 5'h00);
        end
    endfunction

    // CRC16, one byte per step. x = 0 turns the step into a plain 8-bit shift, which brings up
    // the second CRC byte while sending.
    wire [7:0]  x = (crc[7:0] ^ hold) & {8{hold_v | rx_rdy}};
    wire [15:0] crc_next = {8'd0, crc[15:8]} ^ crc_mix(x);

    function [15:0] crc_mix(input [7:0] d);
        integer i;
        begin
            crc_mix = {8'd0, d};
            for (i = 0; i < 8; i = i + 1)
                crc_mix = {1'b0, crc_mix[15:1]} ^ (crc_mix[0] ? 16'hA001 : 16'h0000);
        end
    endfunction

    // =========================================================================
    // 5. Everything clocked
    // =========================================================================
    wire timer_end = &timer;
    wire timer_en  = (st == S_GAP) ? (is_fs | us_tick) :
                     (chirping && st == S_TX) ? (us_tick & sof_us[0]) :
                      (st == S_IDLE || st == S_WAIT) && us_tick && !dir_q;

    // RxActive: DIR rises together with NXT, or a status byte says so. Over when DIR falls or a status byte says so.
    wire rx_act    = ENABLE_HS && ulpi_dir && (!dir_q ? ulpi_nxt : rx_cmd ? ulpi_data_i[4] : rx_act_r);
    wire hs_gone   = hs && rx_cmd && (ulpi_data_i[5:4] == 2'b10);    // HostDisconnect

    always @(posedge clk) begin
        if (!rst_n) begin
            ulpi_stp     <= 1'b1;   // Interface protection until the PHY offers the bus [DS 6.1.9.3]
            dir_q        <= 1'b1;
            line_state   <= 2'b00;
            line_live    <= 1'b0;
            tx_byte      <= 8'h00;
            hold_v       <= 1'b0;
            hold2_v      <= 1'b0;
            hold3_v      <= 1'b0;
            rx_rdy       <= 1'b0;
            timer        <= 5'd0;
            byte_cnt     <= 0;           // CPU-visible registers need a defined value
            stat_res     <= RES_TIMEOUT;
            attach_fs_r  <= 1'b0;
            st           <= S_IDLE;
            ph           <= PH_SOF;
            mode         <= M_SE0;
            boot         <= 1'b1;
            ctrl_reset   <= 1'b0;
            ctrl_sof_en  <= 1'b0;
            ctrl_root_fs <= 1'b1;
            stat_busy    <= 1'b0;
            us_presc     <= 6'd0;
            sof_us       <= 10'd0;
            ms_cnt       <= 11'd0;
            sof_pending  <= 1'b0;
            attach_r     <= 1'b0;
            hs_r         <= 1'b0;
            xfer_split   <= 1'b0;
            chirp_k      <= 1'b0;
            chirp_j      <= 1'b0;
            rx_act_r     <= 1'b0;
            uframe       <= 7'd0;
        end else begin
            // ---- 1 us prescaler, frame timer, SOF request ----
            us_presc <= us_tick ? 6'd0 : us_presc + 6'd1;
            if (us_tick) begin
                if (sof_us == 10'd999) begin
                    sof_us      <= 10'd0;
                    ms_cnt      <= ms_cnt + 11'd1;
                    sof_pending <= !hs;
                end else begin
                    sof_us <= sof_us + 10'd1;
                end
                uframe <= uframe + 7'd1;
            end
            if (ENABLE_HS && us_tick && uframe == 7'd124) begin
                uframe <= 7'd0;                 // In step with sof_us, so ms_cnt can be the frame number
                if (hs) sof_pending <= 1'b1;
            end
            if (!ctrl_sof_en || ctrl_reset)
                sof_pending <= 1'b0;

            // ---- ULPI receive ----
            dir_q    <= ulpi_dir;
            rx_act_r <= rx_act;
            rx_rdy <= phy_own & ulpi_nxt;
            if (rx_cmd)
                line_state <= {ulpi_data_i[0], ulpi_data_i[1]};
            line_live <= !line_se0 | (line_live & (st != S_CMD));

            // The verdict builds up in stat_res while the packet comes in
            if (rx_first)
                rx_data1 <= hold[3];
            if (rx_first)
                stat_res <= (pid_ok && hold[3:0] == NIB_NAK)                  ? RES_NAK   :
                            (split && pid_ok && hold[3:0] == NIB_NYET)        ? RES_NYET  :
                            (hs && pid_ok && xfer_is_tx && hold[3:0] == NIB_NYET) ? RES_ACK :
                            (pid_ok && hold[3:0] == NIB_STALL)                ? RES_STALL :
                            (pid_ok && (xfer_is_tx ? hold[3:0] == NIB_ACK
                                                   : hold[2:0] == NIB_DATA))  ? RES_ACK   : RES_PID_ERR;
            if (rx_cmd && (&ulpi_data_i[5:4]) && ph == PH_RX)
                stat_res <= RES_CRC_ERR;                    // PHY saw a stuffing or framing error

            // ---- Byte path ----
            if (phy_own && ulpi_nxt)      hold <= ulpi_data_i;
            else if (pop || !hold_v)      hold <= (pop && hold2_v) ? hold2 : dma_rdata;
            if (pop || !hold2_v)          hold2 <= (pop && hold3_v) ? hold3 : dma_rdata;
            if (!hold3_v)                 hold3 <= dma_rdata;
            if (pop) begin
                hold_v  <= hold2_v | put;
                hold2_v <= hold3_v | (hold2_v & put);
                hold3_v <= 1'b0;
            end else if (put) begin
                hold_v  <= 1'b1;
                hold2_v <= hold_v;
                hold3_v <= hold2_v;
            end
            if (dma_req) dma_addr <= dma_addr + 1'b1;       // Always granted at once
            if (fetch)   byte_cnt <= byte_cnt + 1'b1;
            if (rx_pay) begin
                crc <= crc_next;
                if (!xfer_is_tx && !rx_full)
                    byte_cnt <= byte_cnt + 1'b1;
            end

            timer    <= timer + {4'd0, timer_en & ~timer_end};
            ulpi_stp <= ulpi_stp & boot & ~bus_own; // Drops once, when the PHY offers the bus
            if (ulpi_stp)
                crc  <= 16'hFFFF;               // Ready for the next packet, either direction

            // ---- Packet loop ----
            case (st)
                S_IDLE: begin
                    // Attach filter. Status bytes also report VBUS, so compare the line itself.
                    // In a reset, the same filter looks for the device's chirp K. In HS the line says nothing.
                    if (line_chg || (ctrl_reset && !(ENABLE_HS && line_k && mode == M_SE0)))
                        timer <= T_ATTACH;
                    else if (ctrl_reset)
                        chirp_k <= chirp_k | timer_end;
                    else if (timer_end && line_state != 2'b11 && !hs) begin
                        attach_r <= !line_se0;
                        if (!line_se0) attach_fs_r <= line_state[1];
                    end
                    if (boot || mode != mode_req) begin
                        if (!ulpi_stp) begin
                            ph       <= PH_REG;
                            tx_byte  <= boot ? 8'h8A : 8'h84;
                            st       <= S_CMD;
                        end
                    end else if (ENABLE_HS && ctrl_reset && chirp_k && !line_k) begin
                        ph       <= PH_CHP;
                        tx_byte  <= 8'h40;                  // TX CMD without PID: bytes go out as they are
                        byte_cnt <= 0;
                        chirp_j  <= 1'b0;
                        st       <= S_CMD;
                    end else if (sof_pending) begin
                        sof_pending <= 1'b0;
                        ph          <= PH_SOF;
                        tx_byte     <= 8'h45;
                        st          <= S_CMD;
                    end else if (xfer_go) begin
                        ph       <= split ? PH_SPL : PH_TOK;
                        stat_res <= RES_TIMEOUT;
                        byte_cnt <= ~{{(LW-2){1'b0}}, 1'b1, split};     // -3: PID, b0, b1. SPLIT has one more
                        st       <= S_LOAD;
                    end
                end

                S_LOAD: if (load_go) begin
                    timer   <= 5'd0;
                    tx_byte <= {4'b0100, hold[3:0]};        // TX CMD with PID
                    st      <= S_CMD;
                end

                // An RX CMD that wins the bus in S_CMD only delays us, tx_byte stays put.
                // Losing the bus after that is an error: S_WAIT times out, a register write retries.
                S_CMD, S_TX: begin
                    if (st == S_CMD)
                        timer <= chirping ? T_CHIRP : 5'd0;
                    else if (chirping && timer_end) begin
                        timer   <= T_CHIRP;
                        chirp_j <= !chirp_j;
                    end
                    if (ulpi_dir && st == S_TX) begin
                        tx_byte <= 8'h00;
                        st      <= (ph == PH_REG || chirping) ? S_IDLE : S_WAIT;
                    end else if (accept) begin
                        st  <= S_TX;
                        crc <= crc_next;
                        if (hold_v) begin                   // Token or payload byte
                            tx_byte  <= hold;
                        end else if (own_left) begin
                            tx_byte  <= own_byte;
                            if (!chirping) timer <= {3'd0, timer[0], 1'b1};
                        end else begin
                            tx_byte  <= 8'h00;
                            ulpi_stp <= 1'b1;
                            st       <= S_WAIT;
                            if (ph == PH_REG) begin
                                st <= S_IDLE;
                                timer <= T_ATTACH;
                                if (boot) boot <= 1'b0;
                                else      mode <= {tx_byte[4], tx_byte[1:0]};   // OpMode 10b is only used with SE0
                            end
                            if (chirping) begin
                                st   <= S_IDLE;
                                hs_r <= 1'b1;
                            end
                            // HS has no SE0 to wait for, and an answer comes quickly
                            if (hs && ph != PH_REG && !chirping) begin
                                timer <= T_GAP_HS;
                                st    <= S_GAP;
                                if (ph == PH_DATA || (ph == PH_TOK && (!xfer_is_tx || tok_only))) begin
                                    ph       <= PH_RX;
                                    byte_cnt <= ~{{(LW-1){1'b0}}, 1'b1};    // -2
                                    timer    <= T_WAIT_HS;
                                    st       <= S_WAIT;
                                end
                            end
                        end
                    end
                end

                S_WAIT: begin
                    hold_v  <= 1'b0;                        // Leftovers of an aborted packet
                    hold2_v <= 1'b0;
                    hold3_v <= 1'b0;
                    if (hs && rx_act_r && !rx_act) begin
                        timer <= T_ACK_HS;
                        st    <= S_GAP;
                    end else if (!hs && line_se0 && line_live) begin    // With nothing plugged in it is SE0 before, too
                        // From SE0. FS: 2 bits SE0 + 2 bits gap. LS: 1.3 us SE0 + gap [ULPI Table 10]
                        timer <= is_fs ? T_GAP_FS : T_GAP_LS;
                        st    <= S_GAP;
                    end else if (timer_end && !rx_act) begin
                        if (ph != PH_SOF)
                            stat_busy <= 1'b0;              // stat_res is still TIMEOUT
                        st <= S_IDLE;
                    end
                end

                default: if (timer_end && !dir_q) begin     // S_GAP, PHY done with the bus
                    timer <= 5'd0;
                    st    <= S_IDLE;
                    if (!ctrl_reset) case (ph)
                        PH_SOF: ;
                        PH_SPL: if (ENABLE_HS) begin
                            ph       <= PH_TOK;
                            byte_cnt <= ~{{(LW-2){1'b0}}, 2'd2};
                            st       <= S_LOAD;
                        end
                        PH_TOK, PH_DATA: begin
                            if (ph == PH_TOK && xfer_is_tx) begin
                                ph       <= PH_DATA;
                                byte_cnt <= ~xfer_tx_len;   // DATA_PID + payload
                                st       <= S_LOAD;
                            end else begin
                                ph       <= PH_RX;
                                byte_cnt <= ~{{(LW-1){1'b0}}, 1'b1};    // -2, so CRC16 is not counted
                                st       <= S_WAIT;
                            end
                        end
                        PH_RX: begin
                            if (stat_res != RES_ACK || xfer_is_tx) stat_busy <= 1'b0;
                            else if (!rx_len_ok || crc != 16'hB001) begin
                                stat_res  <= rx_len_ok ? RES_CRC_ERR : RES_PID_ERR;
                                stat_busy <= 1'b0;
                            end else if (split)               // The hub has sent the ACK already
                                stat_busy <= 1'b0;
                            else begin                        // Good data: ACK it first
                                ph        <= PH_ACK;
                                tx_byte   <= {4'b0100, NIB_ACK};
                                st        <= S_CMD;
                            end
                        end
                        default: stat_busy <= 1'b0;           // PH_ACK sent
                    endcase
                end
            endcase

            // ---- CPU writes ----
            if (reg_sel && reg_we) begin
                case (reg_addr)
                    2'd0: {ctrl_root_fs, ctrl_sof_en, ctrl_reset} <= reg_wdata[2:0];
                    2'd1: dma_addr <= reg_wdata[ADDR_W-1:0];
                    2'd2: if (!stat_busy && !ctrl_reset) begin
                        xfer_is_tx  <= reg_wdata[0];
                        xfer_mode   <= {!reg_wdata[1], reg_wdata[1] | (ENABLE_HUB_PRE & reg_wdata[2])};
                        xfer_tx_len <= reg_wdata[LW+2:3];
                        xfer_split  <= reg_wdata[2];
                        stat_busy   <= 1'b1;
                    end
                    default: ;
                endcase
            end
            if (ctrl_reset) begin
                stat_busy <= 1'b0;
                hs_r      <= 1'b0;                          // Only the end of our chirps sets it
            end else
                chirp_k   <= 1'b0;
            if (hs_gone) begin
                hs_r     <= 1'b0;                           // Back to FS, which can see the next device
                attach_r <= 1'b0;
            end
        end
    end

    wire [2:0] rx_len_hi = ENABLE_HS ? byte_cnt[LW-1:LW-3] : 3'd0;      // Bits 9:7

    // 0x00 = STAT+LINE, 0x04 = {ms_cnt[10:0], sof_us[9:0]}
    assign reg_rdata = reg_addr[2] ? {11'd0, ms_cnt, sof_us}
                                   : {12'd0, hs, rx_len_hi, rx_data1, attach_fs_r, attach_r, line_state, byte_cnt[6:0], stat_res, stat_busy};

endmodule
`default_nettype wire
