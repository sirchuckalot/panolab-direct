// SPDX-License-Identifier: GPL-3.0-or-later
module tb;
    reg sys_clk=0, usb_clk=0, sys_rst=0, abort_upload=0;
    integer half_period;
    initial begin
        half_period=$test$plusargs("slow_sys") ? 11 : 5;
        forever #(half_period) sys_clk=!sys_clk;
    end
    reg ticking=1, loader_access=0;
    always #7 if(ticking) usb_clk=!usb_clk;
    reg cyc=0, stb=0, we=0;
    reg [3:0] sel=15;
    reg [2:0] cti=0;
    reg [1:0] bte=0;
    reg [12:0] adr;
    reg [31:0] dat_w;
    wire [31:0] dat_r;
    wire ack,err,tx_valid,tx_last,adapter_abort;
    wire [7:0] tx_byte;
    reg [7:0] rx_byte;
    reg tx_ready=1,rx_valid=0,rx_last=0,rx_error=0;
    reg [3:0] request_endpoint;
    wire port_up=1, port_attached=1, port_busy=0, port_failed=0, port_detached=0, clock_fault=0;
    wire root_request, running;
    application_host #(.DEADLINE(1200)) dut(.*);
    `include "upload.svh"
    `include "packet_peer.svh"
    reg [15:0] epoch;
    task automatic bus(input bit wr,input integer addr,input [15:0] v,input bit ok);
        begin
            @(negedge sys_clk);
            cyc=1; stb=1; we=wr; adr=6144+addr; dat_w={epoch,v};
            @(posedge sys_clk);
            if({ack,err}!=={ok,!ok}) $fatal(1,"WB %d %h %b%b",addr,dat_w,ack,err);
            result=dat_r;
            @(negedge sys_clk); cyc=0; stb=0;
        end
    endtask
    task automatic poll(input [8:0] mask,expected);
        begin
            do bus(0,0,0,1); while((result[8:0]&mask)!==expected);
            if(result[7]) $fatal(1,"fault");
        end
    endtask
    task automatic configure(input [1:0] kind,input [9:0] n);
        begin
            poll(2,2);
            epoch=result[31:16];
            request_endpoint=kind;
            bus(1,1,{kind,1'b0,kind,request_endpoint,7'd5},1);
            bus(1,2,64,1);
            bus(1,3,n,1);
            if(kind==0) begin
                bus(1,4,'h0680,1); bus(1,5,'h0200,1);
                bus(1,6,0,1); bus(1,7,100,1);
            end
        end
    endtask
    task automatic check_result(input integer code,n);
        integer k;
        reg [31:0] first;
        begin
            repeat(80) @(posedge usb_clk);
            poll(8,8);
            bus(0,10,0,1); first=result;
            if(result[12:10]!==code || result[9:0]!==n) $fatal(1,"terminal %h",result);
            bus(1,8,1,0); bus(1,8,2,0); bus(1,512,0,0);
            epoch--; bus(1,8,3,0); epoch++;
            for(k=0;k<n;k++) begin
                bus(1,9,k,1);
                bus(1,8,3,0);
                poll('h110,'h100);
                bus(0,11,0,1);
                if(result!=={epoch,8'b0,k[7:0]}) $fatal(1,"byte %d %h",k,result);
            end
            bus(1,9,n,0);
            bus(0,10,0,1); if(result!==first) $fatal(1,"mutated");
            bus(1,8,3,1);
            poll(2,2);
            if(result[31:16]!==epoch+1) $fatal(1,"epoch");
            bus(1,1,5,0); bus(0,10,0,0); bus(0,11,0,0);
        end
    endtask
    task automatic control_read;
        begin
            configure(0,100);
            @(negedge usb_clk); ticking=0;
            bus(1,8,1,1); bus(1,8,1,0); bus(1,1,0,0);
            repeat(12) poll(12,4);
            ticking=1;
            token('h2d); data_out('hc3,8,1); send('hd2,1);
            token('h69); data_in('h4b,64,0,0);
            token('h69); data_in('hc3,36,64,0);
            token('he1); data_out('h4b,0,0); send('hd2,1);
            check_result(0,100);
        end
    endtask
    integer clocks=0;
    always @(posedge usb_clk) clocks<=clocks+1;
    task automatic select_bank(input integer b);
        begin
            bus(0,0,0,1); epoch=result[31:16];
            bus(1,13,b,1);
            bus(0,0,0,1); epoch=result[31:16];
        end
    endtask
    task automatic concurrent;
        integer b, first_poll, elapsed;
        begin
            select_bank(0);
            configure(2,512); bus(1,2,512,1);
            for(b=0;b<512;b++) begin
                bus(1,512+b,b&255,1); poll(16,0);
            end
            select_bank(1);
            configure(0,100); bus(1,8,1,1);
            token('h2d); data_out('hc3,8,1);
            @(negedge usb_clk); ticking=0;
            select_bank(0); bus(1,8,1,1);
            for(b=2;b<=6;b++) begin
                select_bank(b);
                poll(2,2);
                bus(1,1,{2'd1,3'd1,4'd1,7'd5},1);
                bus(1,2,64,1); bus(1,3,65,1);
                bus(1,14,1,1); bus(1,8,1,0);
                bus(1,3,8,1);
                if(b!=2) begin
                    bus(1,8,1,0); // same pipe already owned
                    bus(1,1,{2'd1,b[2:0],b[3:0],7'd5},1);
                end
                bus(1,8,1,1);
            end
            bus(0,13,0,1);
            if(result[9:3]!==127) $fatal(1,"admission");
            ticking=1; send('hd2,1);
            request_endpoint=2;
            token('he1); data_out('hc3,512,0); send('hd2,1);
            for(b=2;b<=6;b++) begin
                request_endpoint=b==2 ? 1 : b;
                token('h69);
                $display("periodic bank %d token cycle %d",b,clocks);
                if(b==2) first_poll=clocks;
                if(b<4) send('h5a,1);
                else data_in('hc3,8,0,0);
            end
            request_endpoint=0;
            token('h69); data_in('h4b,64,0,0);
            token('h69); data_in('hc3,36,64,0);
            token('he1); data_out('h4b,0,0); send('hd2,1);
            select_bank(3); bus(1,8,2,1);
            // No application reads while the next periodic window opens.
            request_endpoint=1;
            token('h69);
            elapsed=clocks-first_poll;
            if(elapsed<7500 || elapsed>7560) $fatal(1,"retry interval %d",elapsed);
            data_in('hc3,8,0,0);
            repeat(200) @(posedge usb_clk);
            bus(0,13,0,1);
            if(result[16:3]!==14'h3fff) $fatal(1,"retained %h",result);
            bus(1,8,1,0);
            check_result(3,0);
            select_bank(2); bus(0,10,0,1);
            if(result[17]) $fatal(1,"missed window");
            check_result(0,8);
            select_bank(1); check_result(0,100);
            select_bank(0); check_result(0,512);
            for(b=6;b>=4;b--) begin
                select_bank(b); check_result(0,8);
            end
            $display("PASS seven retained results, EP0, bulk, periodic retry %d cycles",elapsed);
        end
    endtask
    `include "tt_peer.svh"
    integer i;
    initial #5000000 $fatal(1,"timeout %h",result);
    initial begin
        #1 sys_rst=1; #40 sys_rst=0;
        if($test$plusargs("tt")) begin tt_test(); $finish; end
        bus(1,8,1,0);
        access(1,0,1,0);
        loader_access=1;
        $readmemh("native.hex",words); upload();
        loader_access=0;
        access(1,0,4,0);
        control_read();
        configure(1,8); bus(1,8,1,1); check_result(4,0);
        loader_access=1; access(1,0,4,1);
        $readmemh("bridge.hex",words); upload(); loader_access=0; control_read();
        configure(1,8);
        @(negedge usb_clk); ticking=0;
        bus(1,8,1,1); bus(1,8,2,1); bus(1,8,2,0);
        ticking=1;
        check_result(3,0);
        configure(1,8); bus(1,8,1,1);
        token('h69); send('h5a,1); token('h69); data_in('hc3,5,0,0);
        check_result(0,5);
        configure(1,8); bus(1,8,1,1);
        token('h69); data_in('h4b,0,0,0); check_result(0,0);
        configure(1,8); bus(1,8,1,1); token('h69);
        epoch--; bus(1,8,2,0); epoch++;
        bus(1,8,2,1); repeat(8) @(posedge usb_clk);
        data_in('hc3,8,0,0); check_result(3,8);
        configure(1,8);
        bus(1,1,{2'd1,3'd1,4'd3,7'd5},1);
        bus(1,8,1,0); // pipe already bound to endpoint 1
        bus(1,8,4,1);
        configure(2,8);
        bus(1,512,99,1); poll(16,0);
        bus(0,12,0,1); if(result!=={epoch,16'd1}) $fatal(1,"cursor");
        bus(1,514,99,0); bus(1,8,4,1);
        bus(1,513,99,0);
        configure(2,64); bus(1,8,1,0);
        for(i=0;i<64;i++) begin
            bus(1,512+i,i,1); bus(1,512+i,i,0); poll(16,0);
        end
        bus(1,8,1,1);
        token('he1); data_out('hc3,64,0); send('h5a,1);
        token('he1); data_out('hc3,64,0); send('hd2,1);
        check_result(0,64);
        configure(2,0); bus(1,8,1,1);
        token('he1); data_out('h4b,0,0); send('hd2,1);
        poll(8,8);
        loader_access=1; access(1,0,4,1); bus(0,10,0,0);
        upload(); loader_access=0; poll(2,2); bus(1,8,3,0);
        configure(1,8); bus(1,8,1,1); token('h69);
        @(negedge usb_clk); ticking=0;
        select_bank(0); configure(2,0); bus(1,8,1,1);
        bus(0,13,0,1);
        if(result[9:3]!==3) $fatal(1,"reset owners");
        select_bank(1);
        sys_rst=1;
        repeat(5) @(posedge sys_clk);
        if(!adapter_abort || tx_valid) $fatal(1,"reset");
        sys_rst=0; ticking=1;
        bus(0,10,0,0); loader_access=1; upload(); loader_access=0; poll(2,2); bus(1,8,2,0);
        bus(0,13,0,1);
        if(result[16:3]!==0) $fatal(1,"stale owners");
        control_read();
        concurrent();
        $display("PASS Wishbone native/bridge control, interrupt, bulk, CDC, retention, cancellation, reset");
        $finish;
    end
endmodule
