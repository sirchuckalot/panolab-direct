// SPDX-License-Identifier: GPL-3.0-or-later
// A gamepad as usb_hid_host reports it, playing the list of arm.py
module gamepad #(parameter FILE = "gamepad.hex") (
    input  wire        clk, vsync,
    output reg         pad_report = 0,
    output reg  [3:0]  pad_dpad = 0,
    output reg  [11:0] pad_btns = 0
);
    reg [18:0] list [0:262143];
    reg [17:0] at = 0;
    reg [15:0] pictures = 0;
    reg        was = 0;
    initial $readmemh(FILE, list);
    wire [18:0] now = list[at];
    always @(posedge clk) begin
        was <= vsync;
        pad_report <= 0;
        if (pictures != 0) begin
            if (vsync && !was) pictures <= pictures - 1;
        end else if (now[18:16] != 4) begin
            at <= at + 1;
            case (now[18:16])
                1: begin {pad_btns, pad_dpad} <= now[15:0]; pad_report <= 1; end
                2: pictures <= now[15:0];
                3: $write("%c", now[7:0]);
            endcase
        end
    end
endmodule
