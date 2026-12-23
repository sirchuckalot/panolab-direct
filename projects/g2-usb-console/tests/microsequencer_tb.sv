// SPDX-License-Identifier: GPL-3.0-or-later
module tb #(parameter WITNESS=0);
    wire [2:0] scan;
    wire [6:0] cancel_mask=0;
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
    reg request_valid=0, cancel_valid=0, service_ready=0, response_valid=0, result_ready=0;
    reg [15:0] request_tag=0, cancel_tag=0, response_tag;
    reg [1:0] request_kind;
    reg [2:0] request_pipe=2, request_bank=1, response_code;
    reg [63:0] request_setup=64'h0064000002000680;
    reg [9:0] request_length;
    reg [9:0] request_mps=64, response_count;
    reg [10:0] response_serial;
    wire [15:0] tag;
    wire [2:0] pipe_id, bank, result_code;
    wire [63:0] setup_bytes;
    wire [9:0] actual;
    wire [(WITNESS ? 5 : 1):0] service_op;
    wire [9:0] service_length;
    wire request_ready, service_valid, response_ready, result_valid;
    microcode_store store(.*);
    microsequencer #(.ADAPTER_SERVICES(WITNESS)) seq(.*);
    `include "loader_tasks.svh"
    // Transaction service double, no USB packet or payload implementation.
    task automatic issue(input integer op, n, id);
        begin
            wait(service_valid);
            if(id==0) $display("kind %d dispatch %d cycles",request_kind,cycles-started);
            repeat(4) begin
                @(negedge usb_clk);
                if({service_valid,service_op,service_length,serial,tag,pipe_id,bank} !==
                   {1'b1,op[(WITNESS ? 5 : 1):0],n[9:0],id[10:0],request_tag,3'd2,3'd1})
                    $fatal(1,"issue pc=%d",pc);
                if(op==0 && setup_bytes !== 64'h0064000002000680) $fatal(1,"setup");
            end
            service_ready=1; @(negedge usb_clk); service_ready=0;
        end
    endtask
    task automatic reply(input integer id, code, n, old);
        begin
            repeat(3) @(negedge usb_clk);
            if(service_valid || result_valid || !response_ready) $fatal(1,"early completion");
            response_tag=request_tag-old; response_serial=id;
            response_code=code; response_count=n; response_valid=1;
            @(negedge usb_clk); response_valid=0;
        end
    endtask
    task automatic retire(input integer code,n);
        begin
            wait(result_valid);
            repeat(50) begin
                @(negedge usb_clk);
                if({result_valid,result_code,actual,tag,bank} !==
                   {1'b1,code[2:0],n[9:0],request_tag,3'd1} ||
                   request_ready || service_valid || quiescent || fault)
                    $fatal(1,"retire code=%d actual=%d",result_code,actual);
            end
            result_ready=1; @(negedge usb_clk); result_ready=0;
            if(!quiescent || result_valid) $fatal(1,"ownership");
        end
    endtask
    task automatic control_read;
        begin
            submit(0,100);
            issue(0,8,0); reply(0,0,8,0);
            issue(1,64,1); reply(1,0,64,1); reply(0,0,8,0); reply(1,0,64,0);
            issue(1,36,2); reply(2,0,36,0);
            issue(2,0,3); reply(3,0,0,0);
            retire(0,100);
        end
    endtask
    initial begin
        #3000000 $fatal(1,"timeout pc=%d fault=%d tag=%d",pc,fault,tag);
    end
    integer i;
    `include "adapter_witness.svh"
    initial begin
        #1 sys_rst=1; #40 sys_rst=0;
        if ($test$plusargs("witness")) begin run_witness(); $finish; end
        $readmemh("native.hex",words); upload();
        request_setup=0; control_read();
        submit(1,8); retire(4,0);
        access(1,0,4,1);
        $readmemh("bridge.hex",words); upload();
        request_setup=64'h0064000002000680; control_read();
        submit(1,8); issue(1,8,0); reply(0,1,0,0);
        issue(1,8,1); reply(1,0,5,0); retire(0,5);
        resume_ready=0; submit(1,8); wait(yielded);
        repeat(10) begin
            @(negedge usb_clk);
            if(!yielded || service_valid) $fatal(1,"yield");
        end
        resume_ready=1; wait(service_valid);
        @(negedge usb_clk); cancel_tag=request_tag; cancel_valid=1;
        @(negedge usb_clk); cancel_valid=0; retire(3,0);
        submit(1,8); issue(1,8,0); reply(0,0,9,0); retire(2,0);
        submit(2,64); issue(3,64,0); reply(0,1,0,0);
        issue(3,64,1); reply(1,0,64,0); retire(0,64);
        submit(1,8);
        for(i=0;i<4;i++) begin issue(1,8,i); reply(i,1,0,0); end
        retire(2,0);
        submit(0,100); issue(0,8,0); reply(0,0,8,0);
        issue(1,64,1); cancel_tag=request_tag; cancel_valid=1;
        @(negedge usb_clk); cancel_valid=0;
        reply(1,0,64,0); retire(3,64);
        submit(1,8); issue(1,8,0);
        sys_rst=1; #40;
        if(!exec_reset || !quiescent || result_valid || service_valid) $fatal(1,"reset");
        sys_rst=0; upload();
        submit(1,8); issue(1,8,0); reply(0,0,8,1); reply(0,0,0,0); retire(0,0);
        access(1,0,4,1);
        words[0]=18'h06000; upload(); // RET underflow
        wait(fault); repeat(10) @(negedge usb_clk); access(1,0,4,1);
        words[0]=18'h04000; upload(); // recursive CALL
        wait(fault); repeat(10) @(negedge usb_clk); access(1,0,4,1);
        words[0]=18'h3e000; upload();
        wait(fault);
        repeat(10) @(negedge usb_clk);
        if(!fault || request_ready || service_valid || result_valid) $fatal(1,"illegal");
        $display("PASS native/bridge loader, transaction double, flow control, retry, cancellation, reset, stale, illegal");
        $finish;
    end
endmodule
