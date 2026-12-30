// usb_msc_port.v : Application port for USB drives (ENABLE_MSC=1)
//
// The application sends SCSI commands and moves bytes. Everything USB stays on the other side.
//
// Command: set msc_cdb, msc_cdb_len, msc_lun, msc_in and msc_len, raise msc_req and hold all of them until msc_done.
//          msc_status: 0 = good, 1 = the drive refused (ask it with REQUEST SENSE), 2 = USB failure or no drive,
//          then assume that nothing was transferred.
//          msc_residue: how many of the msc_len bytes were not transferred (status 0 and 1).
//          Lowering msc_req ends the command and drops unread data. Before msc_done it cancels: a drive may think
//          for a long time, so how long to wait is up to the application.
// Data:    valid/ready in either direction, two buffers of 512 bytes inside. Received bytes show up only after
//          their packets passed CRC. Bytes to send stay in the buffer until the drive has accepted them.
//
// Packets: the firmware starts the first one, then this module starts the next as the firmware would: DMA_ADDR, XFER.
//          The engine cannot tell the difference, and the firmware sees one long transfer.
//          64 bytes each, or 512 in High-Speed: then a packet is exactly one buffer.
//
// app_clk may be any clock. msc_* are in app_clk, except that msc_status and msc_residue are valid with msc_done.

`default_nettype none

module usb_msc_port #(
    parameter [0:0] DMA_FAST = 1'b0     // As in serv_8bit_bram.v
) (
    input  wire         clk,            // usbclk
    input  wire         rst_n,

    // Engine registers, between CPU and engine. Extra bits in the CPU's writes:
    //   DMA_ADDR  [31]=payload here, [30:28]=header bytes in BRAM, [25:22]=place in the buffers in 64 bytes
    //   XFER      [21:16]=number of packets, [22]=DATA0/1 of the first
    input  wire         cpu_sel, cpu_we,
    input  wire [3:2]   cpu_addr,
    input  wire [31:0]  cpu_wdata,
    output wire [31:0]  cpu_rdata,
    output wire         sie_sel, sie_we,
    output wire [3:2]   sie_addr,
    output wire [31:0]  sie_wdata,
    input  wire [31:0]  sie_rdata,

    // DMA port of the engine
    input  wire         dma_req, dma_we, dma_ack,
    input  wire [7:0]   dma_wdata,
    output wire         dma_hit,        // The byte asked for is ours
    output reg          dma_ours,       // The byte in dma_rdata is, one clock later
    output wire [7:0]   dma_rdata,

    // MMIO (0x2000_0080 .. 0x2000_00FF), see fw/common/regmap.h
    input  wire         reg_sel, reg_we,
    input  wire [6:2]   reg_addr,
    input  wire [31:0]  reg_wdata,
    output wire [31:0]  reg_rdata,

    // Application
    input  wire         app_clk,
    output wire         msc_ready,      // A drive is there
    input  wire         msc_req,
    input  wire [127:0] msc_cdb,        // First byte in [7:0]
    input  wire [4:0]   msc_cdb_len,    // 6, 10, 12 or 16
    input  wire [3:0]   msc_lun,
    input  wire         msc_in,         // 1 = data from the drive
    input  wire [31:0]  msc_len,        // Data bytes, 0 = none
    output wire         msc_done,
    output reg  [1:0]   msc_status,
    output reg  [31:0]  msc_residue,
    output reg  [7:0]   msc_rx_data,
    output wire         msc_rx_valid,
    input  wire         msc_rx_ready,
    input  wire [7:0]   msc_tx_data,
    input  wire         msc_tx_valid,
    output wire         msc_tx_ready
);
    // One memory per direction: one side writes, the other reads. Every tool builds that right.
    reg [7:0] rx_mem [0:1023];
    reg [7:0] tx_mem [0:1023];

    // =========================================================================
    // 1. Crossing. Buffer i is full while its two toggles differ. Everything wider than a bit is held still.
    // =========================================================================
    reg       act;                      // msc_req, but a low phase always lasts until usbclk has seen it
    reg [1:0] t_app;                    // Toggles: application side filled (TX) or emptied (RX) buffer i
    reg [1:0] t_usb;                    // Same for the USB side
    reg       ready, done, echo;
    reg [9:0] cnt0, cnt1;               // Received bytes in buffer i

    (* ASYNC_REG = "TRUE", SHREG_EXTRACT = "NO" *) reg [2:0] u0, u1;  // act, t_app
    (* ASYNC_REG = "TRUE", SHREG_EXTRACT = "NO" *) reg [4:0] a0, a1;  // echo, done, ready, t_usb
    always @(posedge clk)     {u1, u0} <= {u0, act, t_app};
    always @(posedge app_clk) {a1, a0} <= {a0, echo, done, ready, t_usb};
    wire       u_act  = u1[2];
    wire [1:0] u_full = u1[1:0] ^ t_usb;
    wire [1:0] a_full = a1[1:0] ^ t_app;

    // =========================================================================
    // 2. USB side
    // =========================================================================
    reg       on;
    reg [2:0] hdr;
    reg [9:0] ptr;
    reg       running;                  // The firmware works on a command
    reg       cancel;                   // ... and the application has let go of it

    // The run of packets
    reg        run;
    reg [1:0]  phase;                   // 0 = packet under way, 1 = gap and decision, 2 = DMA_ADDR, 3 = XFER
    reg [12:0] head;                    // DMA_ADDR of the header
    reg [12:0] xfer;
    reg [3:0]  place;                   // 64-byte place of the current packet
    reg        tog, part;               // part = the last packet was not full
    reg [5:0]  todo, moved;             // Packets
    reg [5:0]  tries;                   // Also counts NAKs, so a busy drive cannot hold up the keyboard
    reg [3:0]  gap;                     // Bus turnaround, more than 2 bit times

    wire       dma_pay = on && (hdr == 3'd0);
    wire       dma_pid = on && (hdr == 3'd1) && xfer[0];    // OUT: DATA0/1 changes with every packet
    wire       dma_next = dma_req && (DMA_FAST || !dma_ack);
    reg  [7:0] mem_q;
    reg        pid_q;
    assign dma_hit   = dma_pay || dma_pid;
    always @(posedge clk) {dma_ours, pid_q} <= {dma_hit, dma_pid};
    assign dma_rdata = pid_q ? (tog ? 8'h4B : 8'hC3) : mem_q;

    wire       cpu_wr   = cpu_sel && cpu_we;
    wire       st_ack   = (sie_rdata[3:1] == 3'd0);
    wire       st_nak   = (sie_rdata[3:1] == 3'd1);
    wire       hs       = sie_rdata[19];                                    // High-Speed, while STAT is read
    wire       st_full  = hs ? (xfer[0] ? xfer[12] : sie_rdata[18])         // 512 bytes
                             : (xfer[0] ? xfer[9]  : sie_rdata[10]);        // 64 bytes
    wire       st_new   = st_ack && (xfer[0] || sie_rdata[15] == tog);      // Not a repeat of the last packet
    wire       buf_ours = u_full[place[3]] ^ msc_in;

    assign sie_sel   = run ? phase[1] : cpu_sel;
    assign sie_we    = run ? phase[1] : cpu_we;
    assign sie_addr  = run ? (phase[1] ? {phase[0], !phase[0]} : 2'd0) : cpu_addr;     // STAT while waiting
    assign sie_wdata = run ? (phase[0] ? {19'd0, xfer} : {19'd0, head}) : cpu_wdata;
    assign cpu_rdata = {sie_rdata[31:1], sie_rdata[0] | run};

    wire rx_put = dma_next && dma_we && dma_pay && running && u_act && !cancel;
    always @(posedge clk) if (rx_put) rx_mem[ptr] <= dma_wdata;
    always @(posedge clk) mem_q <= tx_mem[ptr];

    // Read: 0 = state, 1 = result of the run, 8..30 = that byte of the CBW, so the firmware only copies
    wire [255:0] cbw = {8'd0, msc_cdb, 3'd0, msc_cdb_len, 4'd0, msc_lun, msc_in, 7'd0, msc_len, 48'd0,
                        tog, part, moved, 3'd0, cancel, msc_in ? ~u_full : u_full, msc_in, u_act && !done && !cancel};
    assign reg_rdata = {24'd0, cbw[{reg_addr, 3'd0} +: 8]};

    always @(posedge clk) begin
        echo <= u_act;
        if (!rst_n) begin
            {on, ready, done, running, cancel, t_usb, echo, run} <= 9'd0;
        end else begin
            if (dma_next) begin
                if (dma_pay) ptr <= ptr + 10'd1;
                else         hdr <= hdr - 3'd1;
            end

            // First packet: the CPU's writes pass through to the engine
            if (cpu_wr && cpu_addr == 2'd1) begin
                {on, hdr, place} <= {cpu_wdata[31:28], cpu_wdata[25:22]};
                ptr  <= {cpu_wdata[25:22], 6'd0};
                head <= cpu_wdata[12:0];
            end
            if (cpu_wr && cpu_addr == 2'd2) begin
                xfer <= cpu_wdata[12:0];
                {tog, todo}    <= cpu_wdata[22:16];
                {part, moved} <= 7'd0;
                tries <= 6'd40;
                phase  <= 2'd0;
                run   <= on;
            end
            // Then one after the other
            if (run) case (phase)
                2'd0: if (!sie_rdata[0]) begin
                    gap  <= 4'd0;
                    phase <= 2'd1;
                    if (st_new) begin
                        tog   <= ~tog;
                        todo  <= todo - 6'd1;
                        moved <= moved + 6'd1;
                        part <= !st_full;
                        place <= place + (hs ? 4'd8 : 4'd1);
                        if (st_full && (hs || (&place[2:0]))) begin                 // Buffer complete
                            t_usb <= t_usb ^ {place[3], ~place[3]};
                            if (place[3]) cnt1 <= 10'd512; else cnt0 <= 10'd512;
                        end
                    end
                end
                2'd1: begin
                    gap <= gap + 4'd1;
                    if (&gap) begin
                        phase  <= 2'd2;
                        tries <= tries - 6'd1;
                        if (part || todo == 6'd0 || tries == 6'd0 || !buf_ours || !(st_ack || st_nak) || cancel)
                            run <= 1'b0;
                    end
                end
                2'd2: begin
                    phase <= 2'd3;
                    hdr  <= xfer[0] ? 3'd4 : 3'd3;
                    ptr  <= {place, 6'd0};
                end
                2'd3: phase <= 2'd0;
            endcase

            if (reg_sel && reg_we) case (reg_addr[3:2])
                2'd0: begin             // Status
                    {running, ready, msc_status} <= {reg_wdata[4:3], reg_wdata[1:0]};
                    if (!reg_wdata[2]) cancel <= 1'b0;
                    else if (!cancel)  done   <= 1'b1;  // Never report an old command to a new request
                end
                2'd1: begin             // Buffer reg_wdata[16] changes sides
                    t_usb <= t_usb ^ {reg_wdata[16], ~reg_wdata[16]};
                    if (reg_wdata[16]) cnt1 <= reg_wdata[9:0];
                    else               cnt0 <= reg_wdata[9:0];
                end
                2'd2: msc_residue <= reg_wdata;
                default: ;
            endcase

            if (!u_act) begin
                done  <= 1'b0;
                t_usb <= 2'b00;
                if (running) cancel <= 1'b1;
            end else if (cancel) begin
                t_usb <= 2'b00;
            end else if (!ready && !done) begin     // No drive, or pulled out
                done        <= 1'b1;
                msc_status  <= 2'd2;
            end
            if (!ready) {running, cancel} <= 2'b00;
        end
    end

    // =========================================================================
    // 3. Application side
    // =========================================================================
    reg        half, rx_v;
    reg [8:0]  pos;
    reg [31:0] left;                    // Bytes the application still has to send
    wire [9:0] cnt    = half ? cnt1 : cnt0;
    wire       rx_end = ({1'b0, pos} == cnt);
    wire       rx_get = act && msc_in && a_full[half] && !rx_end && (!rx_v || msc_rx_ready);
    wire       tx_put = msc_tx_valid && msc_tx_ready;

    assign msc_ready    = a1[2];
    assign msc_done     = act && a1[3];
    assign msc_rx_valid = rx_v;
    assign msc_tx_ready = act && !msc_in && !a_full[half] && (left != 32'd0);

    initial begin
        act   = 1'b0;
        t_app = 2'b00;
        half  = 1'b0;
        rx_v  = 1'b0;
        pos   = 9'd0;
    end

    always @(posedge app_clk) if (tx_put) tx_mem[{half, pos}] <= msc_tx_data;
    always @(posedge app_clk) if (rx_get) msc_rx_data <= rx_mem[{half, pos}];

    always @(posedge app_clk) begin
        act <= msc_req && (act || !a1[4]);
        if (!act || !msc_req) begin
            t_app <= 2'b00;
            half  <= 1'b0;
            pos   <= 9'd0;
            rx_v  <= 1'b0;
            left  <= msc_len;
        end else begin
            if (!rx_v || msc_rx_ready) rx_v <= rx_get;
            if (tx_put) left <= left - 32'd1;
            if (rx_get || tx_put) pos <= pos + 9'd1;
            // 512 received bytes wrap pos to 0, so the end of a full buffer is seen on its last byte
            if ((rx_get && (pos == 9'd511)) || (msc_in && a_full[half] && rx_end) ||
                (tx_put && (pos == 9'd511 || left == 32'd1))) begin
                t_app <= t_app ^ {half, ~half};
                half  <= ~half;
                pos   <= 9'd0;
            end
        end
    end
endmodule
`default_nettype wire
