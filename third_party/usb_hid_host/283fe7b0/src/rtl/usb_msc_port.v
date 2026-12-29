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
// app_clk may be any clock. msc_* are in app_clk, except that msc_status and msc_residue are valid with msc_done.

`default_nettype none

module usb_msc_port (
    input  wire         clk,            // usbclk
    input  wire         rst_n,

    // DMA port of the USB engine
    input  wire         dma_set,        // CPU writes DMA_ADDR: [31]=payload here, [30:28]=header bytes in BRAM, [25:16]=offset
    input  wire         dma_req, dma_we, dma_ack,
    input  wire [7:0]   dma_wdata,
    output wire         dma_hit,        // This byte is payload
    output reg  [7:0]   dma_rdata,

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
    reg [7:0] mem [0:1023];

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
    assign dma_hit = on && (hdr == 3'd0);

    always @(posedge clk)
        if (dma_req && !dma_ack && dma_hit) begin
            if (!dma_we)                         dma_rdata <= mem[ptr];
            else if (running && u_act && !cancel) mem[ptr] <= dma_wdata;
        end

    // Read: 0 = state, 8..30 = that byte of the CBW, so the firmware only copies
    wire [255:0] cbw = {8'd0, msc_cdb, 3'd0, msc_cdb_len, 4'd0, msc_lun, msc_in, 7'd0, msc_len, 59'd0,
                        cancel, msc_in ? ~u_full : u_full, msc_in, u_act && !done && !cancel};
    assign reg_rdata = {24'd0, cbw[{reg_addr, 3'd0} +: 8]};

    always @(posedge clk) begin
        echo <= u_act;
        if (!rst_n) begin
            {on, ready, done, running, cancel, t_usb, echo} <= 8'd0;
        end else begin
            if (dma_set)
                {on, hdr, ptr} <= {reg_wdata[31:28], reg_wdata[25:16]};
            else if (dma_ack) begin
                if (dma_hit) ptr <= ptr + 10'd1;
                else         hdr <= hdr - 3'd1;
            end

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

    always @(posedge app_clk) begin
        if (tx_put)      mem[{half, pos}] <= msc_tx_data;
        else if (rx_get) msc_rx_data      <= mem[{half, pos}];
    end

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
