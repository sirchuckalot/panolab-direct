// SPDX-License-Identifier: GPL-3.0-or-later
    function automatic [15:0] step(input [15:0] c,input [7:0] d);
        integer k;
        begin
            step=c^d;
            for(k=0;k<8;k++) step=step[0] ? (step>>1)^16'ha001 : step>>1;
        end
    endfunction
    task automatic take(input [7:0] b,input bit last);
        begin
            do @(posedge usb_clk); while(!tx_valid || !tx_ready);
            if({tx_byte,tx_last}!=={b,last}) $fatal(1,"expected %h got %h last %b",b,tx_byte,tx_last);
        end
    endtask
    task automatic token(input [7:0] pid);
        reg [15:0] bits;
        reg [4:0] residue;
        integer k;
        begin
            do begin
                do @(posedge usb_clk); while(!tx_valid || !tx_ready);
                if(tx_byte==8'ha5) begin
                    repeat(2) @(posedge usb_clk);
                    if(!tx_last) $fatal(1,"SOF length");
                end else if(tx_byte!==pid || tx_last) $fatal(1,"token PID %h expected %h",tx_byte,pid);
            end while(tx_last);
            take({request_endpoint[0],7'd5},0);
            @(posedge usb_clk);
            if(!tx_valid || !tx_last || tx_byte[2:0]!==request_endpoint[3:1]) $fatal(1,"token");
            bits={tx_byte,request_endpoint[0],7'd5};
            residue=31;
            for(k=0;k<16;k++) residue=((residue^bits[k])&1) ? (residue>>1)^20 : residue>>1;
            if(residue!==6) $fatal(1,"CRC5");
        end
    endtask
    task automatic send(input [7:0] b,input bit last);
        begin
            @(negedge usb_clk); rx_valid=1; rx_byte=b; rx_last=last;
            @(posedge usb_clk);
            if(tx_valid) $fatal(1,"collision");
            if(last) begin @(negedge usb_clk); rx_valid=0; rx_last=0; end
        end
    endtask
    task automatic data_in(input [7:0] pid,input integer n,offset,input bit corrupt);
        integer k;
        reg [15:0] c;
        begin
            c='1;
            send(pid,0);
            for(k=0;k<n;k++) begin send(k+offset,0); c=step(c,k+offset); end
            send(~c[7:0],0); send((~c[15:8])^corrupt,1);
            if(!corrupt) begin
                if(!tx_valid) $fatal(1,"late ACK");
                take(8'hd2,1);
            end
        end
    endtask
    task automatic data_out(input [7:0] pid,input integer n,input bit setup);
        integer k;
        reg [7:0] b;
        reg [15:0] c;
        begin
            c='1;
            take(pid,0);
            for(k=0;k<n;k++) begin
                b=setup ? (64'h0064000002000680>>(8*k)) : k;
                if(k==3) begin
                    @(negedge usb_clk); tx_ready=0;
                    repeat(3) begin @(posedge usb_clk); if(!tx_valid || tx_byte!==b) $fatal(1,"stall"); end
                    @(negedge usb_clk); tx_ready=1;
                end
                take(b,0); c=step(c,b);
            end
            take(~c[7:0],0); take(~c[15:8],1);
        end
    endtask
