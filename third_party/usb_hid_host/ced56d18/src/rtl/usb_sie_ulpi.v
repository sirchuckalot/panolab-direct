// usb_sie_ulpi.v : USB 2.0 FS/LS/PRE Host SIE for a ULPI PHY (runs on hardware with a USB3300)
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
        NIB_ACK   = 4'h2, NIB_NAK   = 4'hA, NIB_STALL = 4'hE;

    localparam [2:0]
        NIB_DATA    = 3'h3,     // DATA0 = 3, DATA1 = B
        RES_ACK     = 3'd0,
        RES_NAK     = 3'd1,
        RES_STALL   = 3'd2,
        RES_TIMEOUT = 3'd3,
        RES_CRC_ERR = 3'd4,
        RES_PID_ERR = 3'd5;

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
        PH_RX   = 3'd5; // Device response

    // XcvrSelect. The same two bits are the whole PHY mode: 00 is used only to drive SE0.
    localparam [1:0] M_SE0 = 2'b00;   // 01 = FS, 10 = LS, 11 = LS behind an FS hub (PHY adds PRE)

    // =========================================================================
    // 1. Registers
    // =========================================================================
    reg        ctrl_reset, ctrl_sof_en, ctrl_root_fs;
    reg        xfer_is_tx;
    reg [1:0]  xfer_mode;       // XcvrSelect for this transfer
    reg [6:0]  xfer_tx_len;
    reg        stat_busy;       // Set by the CPU. Busy while in S_IDLE = transfer not yet started
    reg [2:0]  stat_res;        // TIMEOUT until the device's PID arrives, then the verdict so far

    reg [5:0]  us_presc;
    reg [9:0]  sof_us;
    reg [10:0] ms_cnt;
    reg        sof_pending;

    reg        attach_r, attach_fs_r;

    // Keep these encodings: tools that re-encode them make the module larger
    (* fsm_encoding = "none" *) reg [2:0] st, ph;
    reg [1:0]  mode;            // XcvrSelect currently in the PHY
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
    reg [6:0]  byte_cnt;        // TX: bytes left to fetch, counts up to 0. RX: length.
                                // The CPU reads the length after busy clears, so SOF, ACK and
                                // register writes must never touch it.
    // One counter, one job at a time. Counts up to 31:
    //   S_IDLE  us without a line change (attach filter)   S_WAIT  us without SE0 (timeout)
    //   S_GAP   turnaround                                 S_TX    bytes sent that are not from BRAM
    // 31 us covers the 18 bit times a device may take [USB 2.0 7.1.19] at either speed.
    reg [4:0]  timer;
    localparam [4:0] T_ATTACH = ~5'd5, T_GAP_FS = ~5'd19, T_GAP_LS = ~5'd4;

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
    wire line_chg = rx_cmd && ({ulpi_data_i[0], ulpi_data_i[1]} != line_state);

    // =========================================================================
    // 3. PHY mode wanted by the next action
    // =========================================================================
    wire       xfer_go  = stat_busy && !sof_pending && (!ctrl_sof_en || (sof_us[9:7] != 3'b111));
    wire [1:0] mode_req = ctrl_reset ? M_SE0 :
                          xfer_go    ? xfer_mode :
                                       {!ctrl_root_fs, ctrl_root_fs};   // 01 or 10
    wire       is_fs    = ~mode[1];

    // Function Control: SuspendM | Reset | OpMode | TermSelect | XcvrSelect.
    // SE0 = HS termination, OpMode 10b [ULPI 3.8.5.1]. Leaving SE0 (and at power-up) also resets
    // the transceiver, which makes the PHY send a fresh LineState [ULPI 3.5].
    wire [7:0] func_ctrl = {2'b01, (mode == M_SE0), (mode_req == M_SE0), 1'b0,
                            (mode_req != M_SE0), mode_req};

    // =========================================================================
    // 4. Byte path: BRAM -> hold3 -> hold2 -> hold -> tx_byte -> PHY, and PHY -> hold -> BRAM
    //    The PHY may take bytes on consecutive clocks at the start of a packet and the next byte
    //    must follow NXT at once [ULPI 3.8.2.2]. A USB3300 takes the PID and two bytes that way, so the
    //    byte after those has to be here too. The command waits until everything before it is.
    // =========================================================================
    wire from_ram = ph[1];                      // PH_TOK, PH_DATA
    wire more     = (byte_cnt != 7'd0);
    wire load_go  = (st == S_LOAD) && hold_v && (hold3_v ? hold2_v : !more);
    wire pop      = load_go || (accept && hold_v);
    wire shift    = hold2_v && (!hold_v || pop);
    wire shift3   = hold3_v && (!hold2_v || shift);

    wire fetch    = from_ram && (st == S_LOAD || st == S_CMD || st == S_TX) && more &&
                    !hold3_v && !dma_ack;

    // Bytes made here once hold is empty: CRC16 (low byte first), SOF frame number 0 with its
    // CRC5 (as upstream), or register data. On LS the SOF PID goes alone: the PHY turns it into
    // a keep-alive [DS 6.1.7.2].
    wire       own_left = (ph == PH_DATA || (ph == PH_SOF && is_fs)) ? !timer[1] :
                          (ph == PH_REG) && !timer[0];
    wire [7:0] own_byte = (ph == PH_DATA) ? ~crc[7:0] :
                          (ph == PH_SOF)  ? {3'd0, timer[0], 4'd0} :
                          boot            ? OTG_CTRL : func_ctrl;

    wire rx_len_ok = !(byte_cnt[6] && (byte_cnt[5] || byte_cnt[0]));   // 0..64
    wire rx_dma_ok = byte_cnt[6] ? byte_cnt[5] : !(&byte_cnt[5:1]);  // -2..61 = 64 bytes
    wire rx_first  = rx_rdy && (ph == PH_RX) && (stat_res == RES_TIMEOUT);
    wire rx_pay    = rx_rdy && (ph == PH_RX) && (stat_res != RES_TIMEOUT);
    wire pid_ok    = (hold[7:4] == ~hold[3:0]);
    wire rx_wr     = rx_pay && !xfer_is_tx && rx_dma_ok;

    assign dma_req   = fetch | rx_wr;
    assign dma_we    = rx_wr;
    assign dma_wdata = hold;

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
                      (st == S_IDLE || st == S_WAIT) && us_tick && !dir_q;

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
            byte_cnt     <= 7'd0;        // CPU-visible registers need a defined value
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
        end else begin
            // ---- 1 us prescaler, frame timer, SOF request ----
            us_presc <= us_tick ? 6'd0 : us_presc + 6'd1;
            if (us_tick) begin
                if (sof_us == 10'd999) begin
                    sof_us      <= 10'd0;
                    ms_cnt      <= ms_cnt + 11'd1;
                    sof_pending <= 1'b1;
                end else begin
                    sof_us <= sof_us + 10'd1;
                end
            end
            if (!ctrl_sof_en || ctrl_reset)
                sof_pending <= 1'b0;

            // ---- ULPI receive ----
            dir_q  <= ulpi_dir;
            rx_rdy <= phy_own & ulpi_nxt;
            if (rx_cmd)
                line_state <= {ulpi_data_i[0], ulpi_data_i[1]};
            line_live <= !line_se0 | (line_live & (st != S_CMD));

            // The verdict builds up in stat_res while the packet comes in
            if (rx_first)
                rx_data1 <= hold[3];
            if (rx_first)
                stat_res <= (pid_ok && hold[3:0] == NIB_NAK)                  ? RES_NAK   :
                            (pid_ok && hold[3:0] == NIB_STALL)                ? RES_STALL :
                            (pid_ok && (xfer_is_tx ? hold[3:0] == NIB_ACK
                                                   : hold[2:0] == NIB_DATA))  ? RES_ACK   : RES_PID_ERR;
            if (rx_cmd && (&ulpi_data_i[5:4]) && ph == PH_RX)
                stat_res <= RES_CRC_ERR;                    // PHY saw a stuffing or framing error

            // ---- Byte path ----
            if (shift)                    hold <= hold2;
            else if (phy_own && ulpi_nxt) hold <= ulpi_data_i;
            if (pop)   hold_v  <= 1'b0;
            if (shift) begin
                hold_v  <= 1'b1;
                hold2_v <= 1'b0;
            end
            if (shift3) begin
                hold2   <= hold3;
                hold2_v <= 1'b1;
                hold3_v <= 1'b0;
            end
            if (dma_ack) begin
                dma_addr <= dma_addr + 1'b1;
                hold3    <= dma_rdata;
                if (from_ram) begin
                    hold3_v  <= 1'b1;
                    byte_cnt <= byte_cnt + 7'd1;
                end
            end
            if (rx_pay) begin
                crc <= crc_next;
                if (!xfer_is_tx && byte_cnt != 7'd65)
                    byte_cnt <= byte_cnt + 7'd1;
            end

            timer    <= timer + {4'd0, timer_en & ~timer_end};
            ulpi_stp <= ulpi_stp & boot & ~bus_own; // Drops once, when the PHY offers the bus
            if (ulpi_stp)
                crc  <= 16'hFFFF;               // Ready for the next packet, either direction

            // ---- Packet loop ----
            case (st)
                S_IDLE: begin
                    // Attach filter. Status bytes also report VBUS, so compare the line itself.
                    if (line_chg || ctrl_reset)
                        timer <= T_ATTACH;
                    else if (timer_end && line_state != 2'b11) begin
                        attach_r <= !line_se0;
                        if (!line_se0) attach_fs_r <= line_state[1];
                    end
                    if (boot || mode != mode_req) begin
                        if (!ulpi_stp) begin
                            ph       <= PH_REG;
                            tx_byte  <= boot ? 8'h8A : 8'h84;
                            st       <= S_CMD;
                        end
                    end else if (sof_pending) begin
                        sof_pending <= 1'b0;
                        ph          <= PH_SOF;
                        tx_byte     <= 8'h45;
                        st          <= S_CMD;
                    end else if (xfer_go) begin
                        ph       <= PH_TOK;
                        stat_res <= RES_TIMEOUT;
                        byte_cnt <= 7'd125;                 // PID, b0, b1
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
                        timer <= 5'd0;
                    if (ulpi_dir && st == S_TX) begin
                        tx_byte <= 8'h00;
                        st      <= (ph == PH_REG) ? S_IDLE : S_WAIT;
                    end else if (accept) begin
                        st  <= S_TX;
                        crc <= crc_next;
                        if (hold_v) begin                   // Token or payload byte
                            tx_byte  <= hold;
                        end else if (own_left) begin
                            tx_byte  <= own_byte;
                            timer    <= {3'd0, timer[0], 1'b1};
                        end else begin
                            tx_byte  <= 8'h00;
                            ulpi_stp <= 1'b1;
                            st       <= S_WAIT;
                            if (ph == PH_REG) begin
                                st <= S_IDLE;
                                timer <= T_ATTACH;
                                if (boot) boot <= 1'b0;
                                else      mode <= tx_byte[1:0];
                            end
                        end
                    end
                end

                S_WAIT: begin
                    hold_v  <= 1'b0;                        // Leftovers of an aborted packet
                    hold2_v <= 1'b0;
                    hold3_v <= 1'b0;
                    if (line_se0 && line_live) begin    // With nothing plugged in it is SE0 before, too
                        // From SE0. FS: 2 bits SE0 + 2 bits gap. LS: 1.3 us SE0 + gap [ULPI Table 10]
                        timer <= is_fs ? T_GAP_FS : T_GAP_LS;
                        st    <= S_GAP;
                    end else if (timer_end) begin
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
                        PH_TOK, PH_DATA: begin
                            if (ph == PH_TOK && xfer_is_tx) begin
                                ph       <= PH_DATA;
                                byte_cnt <= ~xfer_tx_len;   // DATA_PID + payload
                                st       <= S_LOAD;
                            end else begin
                                ph       <= PH_RX;
                                byte_cnt <= 7'h7E;          // -2, so CRC16 is not counted
                                st       <= S_WAIT;
                            end
                        end
                        PH_RX: begin
                            if (stat_res != RES_ACK || xfer_is_tx) stat_busy <= 1'b0;
                            else if (!rx_len_ok || crc != 16'hB001) begin
                                stat_res  <= rx_len_ok ? RES_CRC_ERR : RES_PID_ERR;
                                stat_busy <= 1'b0;
                            end else begin                    // Good data: ACK it first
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
                        xfer_tx_len <= reg_wdata[9:3];
                        stat_busy   <= 1'b1;
                    end
                    default: ;
                endcase
            end
            if (ctrl_reset)
                stat_busy <= 1'b0;
        end
    end

    // 0x00 = STAT+LINE, 0x04 = {ms_cnt[10:0], sof_us[9:0]}
    assign reg_rdata = reg_addr[2] ? {11'd0, ms_cnt, sof_us}
                                   : {16'd0, rx_data1, attach_fs_r, attach_r, line_state, byte_cnt, stat_res, stat_busy};

endmodule
`default_nettype wire
