// This file is part of MiSTeward.
// SPDX-License-Identifier: GPL-3.0-or-later
// The msc_* port of usb_hid_host with a drive behind it, contents from a file. Refuses the first commands, as a real
// drive does after it was plugged in, sends its data with gaps, breaks off one long read in the middle, and stops the
// simulation at any command that writes.
module drive_model (
    input  wire         clk, plugged,
    output reg          msc_ready,
    input  wire         msc_req,
    input  wire [127:0] msc_cdb,
    input  wire [4:0]   msc_cdb_len,
    input  wire         msc_in,
    input  wire [31:0]  msc_len,
    output reg          msc_done,
    output reg  [1:0]   msc_status,
    output reg  [31:0]  msc_residue,
    output reg  [7:0]   msc_rx_data,
    output reg          msc_rx_valid,
    input  wire         msc_rx_ready
);
    reg [31:0]     sectors;
    integer        file, got, n, left, wait_for;
    reg [1023:0]   name;
    reg [7:0]      reply [0:63];
    reg            from_file, unit_attention, busy;
    reg [15:0]     noise;
    reg [7:0]      byte_in;
    wire [31:0]    lba   = {msc_cdb[23:16], msc_cdb[31:24], msc_cdb[39:32], msc_cdb[47:40]};
    wire [15:0]    count = {msc_cdb[63:56], msc_cdb[71:64]};
    integer        failures, breaks;        // One read fails, one long one stops in the middle: the firmware has to go on

    initial begin
        if (!$value$plusargs("image=%s", name)) $fatal(1, "no image");
        if (!$value$plusargs("sectors=%d", sectors)) $fatal(1, "no size");
        file = $fopen(name, "rb");
        if (file == 0) $fatal(1, "cannot open the image");
        {msc_ready, msc_done, msc_rx_valid, busy, unit_attention} = 5'b00001;
        msc_status = 0; msc_residue = 0; msc_rx_data = 0; noise = 16'hACE1; failures = 1; breaks = 1; left = 0; n = 0; wait_for = 0;
        from_file = 0;
    end

    task text(input [36*8-1:0] s); integer i; for (i = 0; i < 36; i = i + 1) reply[i] = s[(35 - i)*8 +: 8]; endtask

    always @(posedge clk) begin
        noise     <= {noise[14:0], noise[15] ^ noise[13] ^ noise[12] ^ noise[10]};
        msc_ready <= plugged;
        if (!plugged) unit_attention <= 1'b1;
        if (msc_rx_valid && msc_rx_ready) msc_rx_valid <= 1'b0;
        if (!msc_req) begin
            {busy, msc_done, msc_rx_valid} <= 3'b000;
        end else if (!plugged && !msc_done) begin
            msc_done <= 1'b1; msc_status <= 2'd2;
        end else if (!busy) begin
            busy <= 1'b1; msc_status <= 2'd0; msc_residue <= 32'd0; from_file <= 1'b0; n <= 0; left <= msc_len; wait_for <= 100;
            if (!msc_in || msc_cdb[127:96] != 0) $fatal(1, "bad request");
            case (msc_cdb[7:0])
                8'h00: if (unit_attention) begin msc_status <= 2'd1; end
                8'h03: begin text(0); reply[0] = 8'h70; reply[2] = 6; reply[12] = 8'h28; unit_attention <= 1'b0; end
                8'h12: begin text({64'h0080040220000000, "MODEL   USB DRIVE       1.00"}); end
                8'h25: begin {reply[0], reply[1], reply[2], reply[3]} = sectors - 1;
                             {reply[4], reply[5], reply[6], reply[7]} = 32'd512; end
                8'h28: begin
                    if (msc_len != count*512 || lba + count > sectors) $fatal(1, "READ of %0d at %0d, length %0d", count, lba, msc_len);
                    from_file <= 1'b1;
                    got = $fseek(file, lba*512, 0);
                    if (failures > 0) begin failures <= failures - 1; msc_status <= 2'd1; unit_attention <= 1'b1; left <= 0; msc_residue <= msc_len; end
                    else if (breaks > 0 && count > 4) begin breaks <= 0; msc_status <= 2'd1; left <= 1361; msc_residue <= msc_len - 1361; end
                end
                default: $fatal(1, "The firmware sent command %h. Only reading is allowed.", msc_cdb[7:0]);
            endcase
        end else if (wait_for != 0) begin
            wait_for <= wait_for - 1;
        end else if (left != 0) begin
            if ((!msc_rx_valid || msc_rx_ready) && noise[1:0] != 0) begin
                if (from_file) begin got = $fread(byte_in, file); msc_rx_data <= byte_in; end
                else msc_rx_data <= reply[n];
                msc_rx_valid <= 1'b1;
                n <= n + 1; left <= left - 1;
            end
        end else msc_done <= 1'b1;           // The last bytes may still be waiting, as in the real port
    end
endmodule
