// SPDX-License-Identifier: GPL-3.0-or-later
    `include "upload.svh"
    integer cycles=0, started;
    always @(posedge usb_clk) cycles <= cycles+1;
    task automatic submit(input integer k, n);
        begin
            @(negedge usb_clk);
            request_tag++; request_kind=k; request_length=n; request_valid=1;
            do @(posedge usb_clk); while(!request_ready);
            started=cycles;
            @(negedge usb_clk); request_valid=0;
        end
    endtask
