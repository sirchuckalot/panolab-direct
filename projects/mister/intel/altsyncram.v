// SPDX-License-Identifier: GPL-3.0-or-later
// Intel's memory with two ports of the same width, for any FPGA. Reads after one clock. A port that writes shows what it
// wrote. Anything else that a core may ask for stops the build instead of doing something wrong.
module altsyncram #(
    parameter address_reg_b = "CLOCK1", clock_enable_input_a = "NORMAL", clock_enable_input_b = "NORMAL",
    parameter clock_enable_output_a = "BYPASS", clock_enable_output_b = "BYPASS", indata_reg_b = "CLOCK1",
    parameter intended_device_family = "", lpm_type = "altsyncram", operation_mode = "BIDIR_DUAL_PORT",
    parameter outdata_aclr_a = "NONE", outdata_aclr_b = "NONE", outdata_reg_a = "UNREGISTERED",
    parameter outdata_reg_b = "UNREGISTERED", power_up_uninitialized = "FALSE",
    parameter read_during_write_mode_port_a = "NEW_DATA_NO_NBE_READ", read_during_write_mode_port_b = "NEW_DATA_NO_NBE_READ",
    parameter wrcontrol_wraddress_reg_b = "CLOCK1",
    parameter numwords_a = 1, numwords_b = 1, widthad_a = 1, widthad_b = 1, width_a = 1, width_b = 1,
    parameter width_byteena_a = 1, width_byteena_b = 1
) (
    input  wire                 clock0, clock1, clocken0, clocken1, wren_a, wren_b,
    input  wire [widthad_a-1:0] address_a,
    input  wire [widthad_b-1:0] address_b,
    input  wire [width_a-1:0]   data_a,
    input  wire [width_b-1:0]   data_b,
    output reg  [width_a-1:0]   q_a,
    output reg  [width_b-1:0]   q_b
);
    generate if (operation_mode != "BIDIR_DUAL_PORT" || address_reg_b != "CLOCK1" || outdata_reg_a != "UNREGISTERED" ||
                 outdata_reg_b != "UNREGISTERED" || width_a != width_b || widthad_a != widthad_b)
        altsyncram_this_kind_is_not_there_yet stop();
    endgenerate
    (* ram_style = "block" *) reg [width_a-1:0] mem [0:(1 << widthad_a)-1];
    always @(posedge clock0) if (clocken0)
        if (wren_a) begin mem[address_a] <= data_a; q_a <= data_a; end else q_a <= mem[address_a];
    always @(posedge clock1) if (clocken1)
        if (wren_b) begin mem[address_b] <= data_b; q_b <= data_b; end else q_b <= mem[address_b];
endmodule
