// SPDX-License-Identifier: GPL-3.0-or-later
// The real usb_hid_host with its firmware, and behind it a USB3300 and a USB drive that talks in packets. Says now and
// then what went over the bus.
module usb_side (
    input  wire         clk, plugged, vsync,
    output wire         msc_ready,
    input  wire         msc_req,
    input  wire [127:0] msc_cdb,
    input  wire [4:0]   msc_cdb_len,
    input  wire         msc_in,
    input  wire [31:0]  msc_len,
    output wire         msc_done,
    output wire [1:0]   msc_status,
    output wire [31:0]  msc_residue,
    output wire [7:0]   msc_rx_data,
    output wire         msc_rx_valid,
    input  wire         msc_rx_ready
);
    // The USB core has to run before the model of the USB3300 gives the bus free, so it does not wait for the others
    reg  [3:0] start = 0;
    always @(posedge clk) if (!start[3]) start <= start + 1;
    wire       dir, nxt, stp, oe;
    wire [7:0] to_phy, from_phy;
    usb_hid_host #(.PHY_ULPI(1), .ENABLE_MSC(1), .ENABLE_HS(1), .BRAM_KB(8), .COMPRESSED(1), .INIT_HEX("fw.hex")) core (
        .usbclk(clk), .usbrst_n(start[3]), .usb_dp_i(1'b0), .usb_dm_i(1'b0), .pad_rumble(16'd0),
        .ulpi_dir(dir), .ulpi_nxt(nxt), .ulpi_stp(stp), .ulpi_data_i(from_phy), .ulpi_data_o(to_phy), .ulpi_data_oe(oe),
        .app_clk(clk), .msc_ready(msc_ready), .msc_req(msc_req), .msc_cdb(msc_cdb), .msc_cdb_len(msc_cdb_len), .msc_lun(4'd0),
        .msc_in(msc_in), .msc_len(msc_len), .msc_done(msc_done), .msc_status(msc_status), .msc_residue(msc_residue),
        .msc_rx_data(msc_rx_data), .msc_rx_valid(msc_rx_valid), .msc_rx_ready(msc_rx_ready), .msc_tx_data(8'd0),
        .msc_tx_valid(1'b0), .msc_tx_ready());
    usb_drive drive (.clk(clk), .plugged(plugged), .dir(dir), .nxt(nxt), .stp(stp), .data_i(to_phy), .data_i_oe(oe), .data_o(from_phy));

    integer pictures = 0, said = 0;
    reg     was = 0, was_ready = 0;
    always @(posedge clk) begin
        was <= vsync; was_ready <= msc_ready;
        if (msc_ready != was_ready) $display("[USB: the drive is %0s]", msc_ready ? "ready" : "gone");
        if (vsync && !was) begin
            pictures = pictures + 1;
            if (pictures % 10 == 0 && drive.reads != said) begin
                said = drive.reads;
                $display("[USB: %0d reads, %0d bytes, %0d NAKs, %0d packets repeated]", drive.reads, drive.bytes, drive.naks, drive.repeats);
            end
        end
    end
endmodule
