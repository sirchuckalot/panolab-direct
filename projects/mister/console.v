// SPDX-License-Identifier: GPL-3.0-or-later
// What the service core prints, a line at a time, so that nothing else gets into the middle of it
module console (input wire clk, valid, input wire [7:0] data);
    reg [8*400-1:0] line = 0;
    integer i, n = 0;
    always @(posedge clk) if (valid) begin
        if (data == 10) begin
            for (i = n - 1; i >= 0; i = i - 1) $write("%c", line[i*8 +: 8]);
            $write("\n");
            n = 0;
        end else if (data != 13 && n < 400) begin
            line = {line[8*399-1:0], data};
            n = n + 1;
        end
    end
endmodule
