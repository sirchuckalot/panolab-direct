// SPDX-License-Identifier: GPL-3.0-or-later
module tb;
    wire [2:0] scan;
    wire [6:0] cancel_mask=0;
    wire fetch_byte=0;
    wire retry_wait, packet_start;
    reg sys_clk=0, usb_clk=0, sys_rst=0, abort_upload=0;
    always #5 sys_clk=!sys_clk;
    always #7 usb_clk=!usb_clk;
    reg cyc=0, stb=0, we=0;
    reg [3:0] sel=15;
    reg [2:0] cti=0;
    reg [1:0] bte=0;
    reg [12:0] adr;
    reg [31:0] dat_w;
    wire [31:0] dat_r;
    wire [10:0] pc, serial;
    wire [17:0] instruction;
    wire ack, err, exec_reset, fetch_valid, halt_request, quiescent, fault;
    reg resume_ready=1;
    wire yielded;
    reg request_valid=0,cancel_valid=0,result_ready=0;
    reg [15:0] request_tag=0,cancel_tag=0;
    reg [1:0] request_kind;
    reg [2:0] request_pipe=0,request_bank=1,stage_bank=1;
    reg [63:0] request_setup=0;
    reg [9:0] request_length,request_mps=64;
    reg [6:0] request_address=5;
    reg [3:0] request_endpoint=0;
    wire [15:0] tag;
    wire [2:0] pipe_id,bank,result_code;
    wire [9:0] actual;
    wire request_ready,result_valid,stage_ready,read_valid,tx_valid,tx_last,adapter_abort;
    reg [8:0] stage_offset=0,read_offset=0;
    reg [7:0] stage_byte,rx_byte;
    wire [7:0] read_byte,tx_byte;
    wire [3:0] detail;
    reg stage_valid=0,tx_ready=1,rx_valid=0,rx_last=0,rx_error=0;
    microcode_store store(.*);
    wire [11:0] request_path=0; wire request_periodic=0; wire [2:0] request_window=0;
    wire [12:0] phase=0; wire [13:0] microframe=0;
    direct_host #(.DEADLINE(1200)) host(.*);
    `include "loader_tasks.svh"
    `include "packet_peer.svh"
    task automatic retire(input integer code,n);
        integer k;
        begin
            while(!result_valid) begin
                @(negedge usb_clk);
                if(tx_valid || fault) $fatal(1,"unexpected transmission or fault");
            end
            stage_valid=1; stage_offset=0; stage_byte=99;
            for(k=0;k<n+50;k++) begin
                read_offset=k%512;
                @(negedge usb_clk);
                if(!result_valid || result_code!==code || actual!==n || tag!==request_tag ||
                   bank!==request_bank || pipe_id!==request_pipe || stage_ready || request_ready ||
                   quiescent || tx_valid || fault) $fatal(1,"retire %d/%d detail %d",result_code,actual,detail);
                if(read_valid!==(read_offset<n) || (read_valid && read_byte!==read_offset[7:0]))
                    $fatal(1,"payload %d got %h",read_offset,read_byte);
            end
            stage_valid=0; result_ready=1; @(negedge usb_clk); result_ready=0;
            if(!quiescent || result_valid) $fatal(1,"release");
        end
    endtask
    task automatic control_read;
        begin
            submit(0,100);
            token('h2d); data_out('hc3,8,1); send('hd2,1);
            token('h69); data_in('h4b,64,0,0);
            token('h69); data_in('h4b,64,111,0);
            token('h69); data_in('hc3,36,64,0);
            token('he1); data_out('h4b,0,0); send('hd2,1);
            retire(0,100);
        end
    endtask
    integer i;
    initial #3000000 $fatal(1,"deadline tag %d pc %d detail %d",tag,pc,detail);
    initial begin
        #1 sys_rst=1; #40 sys_rst=0;
        $readmemh("native.hex",words); upload(); control_read();
        access(1,0,4,1);
        $readmemh("bridge.hex",words); upload();
        request_setup=64'h0064000002000680; control_read();
        request_setup=64'h0000000000010900; submit(0,0);
        token('h2d);
        // SET_CONFIGURATION has no data phase.
        take('hc3,0);
        begin : zero_setup
            reg [15:0] c;
            c='1;
            for(i=0;i<8;i++) begin
                take(request_setup>>(8*i),0); c=step(c,request_setup>>(8*i));
            end
            take(~c[7:0],0); take(~c[15:8],1);
        end
        send('hd2,1); token('h69); data_in('h4b,0,0,0); retire(0,0);
        request_pipe=1; request_endpoint=1; request_bank=2; stage_bank=2;
        submit(1,8); token('h69); send('h5a,1);
        token('h69); data_in('hc3,5,0,0); retire(0,5);
        submit(1,8); token('h69); data_in('h4b,8,0,1); retire(2,0);
        if(detail!=8) $fatal(1,"CRC classification");
        submit(1,8); token('h69); send('h52,1); retire(2,0);
        submit(1,8); token('h69); send('h1e,1); retire(5,0);
        submit(1,8); token('h69); retire(6,0);
        submit(1,8); token('h69);
        @(negedge usb_clk); cancel_tag=request_tag; cancel_valid=1;
        @(negedge usb_clk); cancel_valid=0;
        data_in('h4b,8,0,0); retire(3,8);
        submit(1,8); token('h69); data_in('hc3,0,0,0); retire(0,0);
        request_pipe=2; request_endpoint=2; request_bank=1; stage_bank=1; request_mps=512;
        submit(2,512); retire(4,0); // No staged payload
        for(i=0;i<512;i++) begin
            @(negedge usb_clk); stage_offset=i; stage_byte=i; stage_valid=1;
            @(posedge usb_clk); if(!stage_ready) $fatal(1,"stage");
        end
        @(negedge usb_clk); stage_valid=0;
        submit(2,512); token('he1); data_out('hc3,512,0); send('h5a,1);
        token('he1); data_out('hc3,512,0); send('hd2,1); retire(0,512);
        submit(2,0); token('he1); data_out('h4b,0,0); send('hd2,1); retire(0,0);
        request_pipe=1; request_endpoint=1; request_mps=8;
        submit(1,8); token('h69);
        access(1,0,4,1); wait(halt_request);
        repeat(5) @(posedge usb_clk);
        if(exec_reset || quiescent) $fatal(1,"premature STOP");
        data_in('h4b,8,0,0); retire(3,8);
        wait(exec_reset);
        $display("PASS loader native/bridge direct control, duplicate, status, poll, CRC/PID, timeout, cancel, pinned 512 OUT retry");
        $finish;
    end
endmodule
