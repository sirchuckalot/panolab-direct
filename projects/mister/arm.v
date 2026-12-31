// SPDX-License-Identifier: GPL-3.0-or-later
// Plays the list of arm.py into the HPS_BUS of a core
module arm #(parameter FILE = "arm.hex") (
    input  wire        clk, vsync, core_wait,
    output reg  [15:0] dout = 0,
    output reg         strobe = 0,
    output reg  [2:0]  select = 0
);
    reg [18:0] list [0:262143];
    reg [17:0] at = 0;
    reg [15:0] pictures = 0;
    reg [2:0]  pause = 0;
    reg        was = 0;
    initial $readmemh(FILE, list);
    wire [18:0] now = list[at];
    always @(posedge clk) begin
        was <= vsync;
        strobe <= 0;
        if (pictures != 0) begin
            if (vsync && !was) pictures <= pictures - 1;
        end else if (pause != 0) pause <= pause - 1;
        else if (!core_wait && !strobe && now[18:16] != 4) begin
            at <= at + 1;
            case (now[18:16])
                0: begin select <= now[2:0]; pause <= 3; end
                1: begin dout <= now[15:0]; strobe <= 1; pause <= 3; end
                2: pictures <= now[15:0];
                3: $write("%c", now[7:0]);
            endcase
        end
    end
endmodule
