// SPDX-License-Identifier: GPL-3.0-or-later
module tb;
    reg sys_clk=0, sys_rst=0, usb_clk=0, enabled=0, quiescent=1, abort_upload=0;
    always #5 sys_clk = !sys_clk;
    always #7 if (enabled) usb_clk = !usb_clk;
    reg cyc=0, stb=0, we=0;
    reg [3:0] sel=15;
    reg [2:0] cti=0;
    reg [1:0] bte=0;
    reg [12:0] adr;
    reg [31:0] dat_w;
    reg [10:0] pc=0;
    wire [31:0] dat_r;
    wire [17:0] instruction;
    wire ack, err, exec_reset, fetch_valid, halt_request;
    microcode_store dut(.*);
    reg [13:0] gen=0;
    reg [31:0] result;
    integer i;
    function automatic [17:0] pattern(input integer n, input bit bank);
        pattern = (n * 18'h34567 + 18'h10321) ^ {18{bank}};
    endfunction
    task automatic access(input bit wr, input [12:0] a, input [17:0] value, input bit ok);
        begin
            @(negedge sys_clk);
            cyc=1; stb=1; we=wr; adr=a; dat_w={gen,value};
            @(posedge sys_clk);
            if (!wr && a==0 && ok && {ack,err} !== 0)
                $fatal(1,"early status response");
            if (wr && a[12:11]==1 && ok) begin
                if ({ack,err} !== 0) $fatal(1,"early LOAD response");
                @(negedge sys_clk);
                if (!dut.load_pending || dut.load_index !== a[10:0] ||
                    dut.load_data !== {gen,value} || dut.cursor !== a[10:0])
                    $fatal(1,"LOAD capture %h",a);
                @(posedge sys_clk);
            end else if (!ack && !err) @(posedge sys_clk);
            if ({ack,err} !== {ok,!ok})
                $fatal(1,"address %h data %h expected ok %b got %b%b status %h",a,dat_w,ok,ack,err,dat_r);
            result=dat_r;
            @(negedge sys_clk); cyc=0; stb=0;
        end
    endtask
    task automatic status(input [2:0] expected);
        begin
            access(0,0,0,1);
            if (result[2:0] !== expected || result[31:18] !== gen)
                $fatal(1,"expected state %d generation %d got %h",expected,gen,result);
        end
    endtask
    task automatic acquire_status;
        begin
            @(negedge sys_clk);
            cyc=1; stb=1; we=0; adr=0; dat_w={gen,18'd5};
            @(posedge sys_clk);
            if ({ack,err} !== 0) $fatal(1,"status acquisition");
            @(negedge sys_clk);
        end
    endtask
    task automatic cancel_status(input integer mode);
        begin
            acquire_status();
            case (mode)
                0: cyc=0;
                1: stb=0;
                2: adr=2049;
                3: we=1; // otherwise a legal ABORT command
                4: sel=7;
                5: cti=1;
                6: bte=1;
                7: abort_upload=1;
                8: sys_rst=1;
            endcase
            @(posedge sys_clk);
            if ({ack,err} !== {1'b0,cyc && stb && !sys_rst})
                $fatal(1,"status cancellation %d",mode);
            @(negedge sys_clk);
            cyc=0; stb=0; sel=15; cti=0; bte=0; abort_upload=0; sys_rst=0;
            #1;
            if ({ack,err} !== 0) $fatal(1,"stale status");
        end
    endtask
    task automatic start_load;
        begin
            access(1,0,1,1); gen=gen+1; status(2);
        end
    endtask
    task automatic load_trial(input integer mode);
        begin
            @(negedge sys_clk);
            cyc=1; stb=1; we=1; adr=2048; dat_w={gen,18'h1c106};
            @(posedge sys_clk);
            if ({ack,err} !== 0) $fatal(1,"LOAD acquisition");
            @(negedge sys_clk);
            if (dut.ram[0] !== 1 || dut.cursor !== 0) $fatal(1,"early write");
            case (mode)
                0: cyc=0;
                1: stb=0;
                2: adr=2049;
                3: we=0;
                4: sel=7;
                5: cti=1;
                6: bte=1;
                7: dat_w[16]=0;
                8: dat_w[18]=!dat_w[18];
                9: begin adr=0; dat_w={gen,18'd5}; end
                10: abort_upload=1;
                11: sys_rst=1;
                12: ; // Valid completion, then hold the same beat.
            endcase
            @(posedge sys_clk);
            if ({ack,err} !== {mode==12,mode!=12 && cyc && stb && !sys_rst})
                $fatal(1,"LOAD response %d",mode);
            if (mode==12) repeat(3) begin
                @(posedge sys_clk);
                if ({ack,err} !== 0) $fatal(1,"duplicate LOAD response");
            end
            @(negedge sys_clk);
            if (dut.cursor !== (mode==12 ? 1 : 0) ||
                dut.ram[0] !== (mode==12 ? 18'h1c106 : 18'd1))
                $fatal(1,"LOAD side effect %d",mode);
            cyc=0; stb=0; sel=15; cti=0; bte=0; abort_upload=0; sys_rst=0;
        end
    endtask
    task automatic fill(input bit bank);
        integer j;
        begin
            for (j=0;j<2048;j=j+1) access(1,2048+j,pattern(j,bank),1);
            status(3);
        end
    endtask
    task automatic interrupted(input integer mode);
        begin
            start_load(); fill(0);
            if (mode != 0) access(0,4096,0,1);
            @(negedge sys_clk);
            cyc=1; stb=1; we=(mode != 0); adr=4096; dat_w={gen,pattern(0,0)};
            @(posedge sys_clk);
            if ({ack,err} !== 0) $fatal(1,"missing RAM wait");
            @(negedge sys_clk);
            case (mode)
                0: cyc=0;
                1: stb=0;
                2: dat_w=dat_w ^ 1;
                3: adr=0;
                4: abort_upload=1;
                5: we=0;
                6: dat_w=dat_w ^ (1<<18);
            endcase
            @(posedge sys_clk);
            if ({ack,err} !== {1'b0,cyc && stb}) $fatal(1,"interruption %d",mode);
            @(negedge sys_clk); cyc=0; stb=0; abort_upload=0;
            status(1); access(1,0,2,0); access(1,0,3,0);
            if (exec_reset !== 1 || fetch_valid !== 0) $fatal(1,"interrupted release");
        end
    endtask
    task automatic upload(input bit bank);
        integer j;
        begin
            start_load();
            gen=gen-1; access(1,2048,0,0); gen=gen+1;
            access(0,4096,0,0);
            fill(bank);
            access(0,4097,0,0); access(0,6144,0,0);
            access(1,4096,pattern(0,bank),0);
            access(1,0,3,0);
            access(1,0,2,0);
            for (j=0;j<2048;j=j+1) begin
                access(0,4096+j,~pattern(j,bank),1);
                if (result !== {14'b0,pattern(j,bank)})
                    $fatal(1,"readback %d bank %b got %h",j,bank,result);
                if (j==1) begin
                    cancel_status(2); status(3);
                end
                if (j==2047) begin
                    access(1,0,2,0); access(1,0,3,0);
                    if (exec_reset !== 1 || fetch_valid !== 0) $fatal(1,"premature run");
                end
                access(1,4096+j,pattern(j,bank),1);
            end
            status(4); access(1,0,3,0);
            access(1,0,2,1); status(5);
            gen=gen-1; access(1,0,3,0); gen=gen+1;
            access(1,0,3,1);
            repeat(8) @(posedge sys_clk);
            status(6); access(1,2048,0,0);
            if (exec_reset !== 1 || fetch_valid !== 0) $fatal(1,"early release");
            enabled=1;
            repeat(10) @(posedge usb_clk);
            status(7); access(0,4096,0,0); access(1,4096,0,0);
            access(0,2048,0,0); access(1,2048,0,0); access(1,0,1,0);
            for (j=0;j<2048;j=j+1) begin
                @(negedge usb_clk); pc=j;
                @(posedge usb_clk); #1;
                if (fetch_valid !== 1 || instruction !== pattern(j,bank))
                    $fatal(1,"fetch %d bank %b got %h",j,bank,instruction);
            end
        end
    endtask
    initial #4000000 $fatal(1,"timeout");
    initial begin
        #1 sys_rst=1; #2;
        if (exec_reset !== 1 || fetch_valid !== 0) $fatal(1,"cold reset");
        repeat(4) @(negedge sys_clk); sys_rst=0;
        status(0); access(1,0,1,0); access(1,0,3,0);
        cancel_status(8); status(0);
        enabled=1;
        wait(dut.held_pipe[1]);
        // WAIT_HALT advances to HELD on the very edge that samples status.
        acquire_status();
        dat_w=~dat_w;
        if (dut.state !== 1 || {ack,err,dat_r} !== {2'b10,32'b0})
            $fatal(1,"snapshot did not retain WAIT_HALT");
        @(posedge sys_clk);
        if ({ack,err,dat_r} !== {2'b10,32'b0}) $fatal(1,"unstable snapshot");
        repeat(3) begin
            @(posedge sys_clk);
            if ({ack,err} !== 0) $fatal(1,"duplicate status response");
        end
        @(negedge sys_clk); cyc=0; stb=0;
        status(1);
        sel=7; access(0,0,0,0); sel=15;
        cti=1; access(0,0,0,0); cti=0;
        bte=1; access(0,0,0,0); bte=0;
        cancel_status(7); status(1);
        @(negedge usb_clk); enabled=0;
        start_load(); access(1,2048,1,1); access(1,2048,1,0);
        for (i=0;i<7;i=i+1) begin
            cancel_status(i); status(2);
            if (result !== {gen,4'b0,11'd1,3'd2}) $fatal(1,"lost load cursor");
        end
        access(1,2050,1,0); access(1,0,2,0); access(1,0,3,0);
        abort_upload=1; @(negedge sys_clk); abort_upload=0;
        status(1); access(1,2049,1,0);
        start_load();
        for (i=0;i<11;i=i+1) begin
            load_trial(i);
            if (i<10) status(2);
        end
        status(1); start_load(); load_trial(11);
        enabled=1; repeat(10) @(posedge usb_clk); status(1);
        @(negedge usb_clk); enabled=0;
        start_load(); load_trial(12); access(1,0,5,1);
        start_load(); fill(0);
        access(0,4096,0,1);
        access(1,4096,pattern(0,0)^18'h20000,0); status(1);
        for (i=0;i<7;i=i+1) interrupted(i);
        upload(0);
        quiescent=0;
        @(negedge usb_clk); enabled=0;
        access(1,0,4,1); repeat(10) @(posedge sys_clk);
        status(0); access(1,0,1,0);
        enabled=1; repeat(8) @(posedge usb_clk);
        status(0); access(1,2048,0,0);
        if (!halt_request || exec_reset) $fatal(1,"did not wait for drain");
        @(negedge usb_clk); quiescent=1;
        repeat(6) @(posedge usb_clk); status(1);
        @(negedge usb_clk); enabled=0;
        upload(1);
        @(negedge usb_clk); enabled=0; sys_rst=1;
        repeat(4) @(negedge sys_clk);
        if (exec_reset !== 1 || fetch_valid !== 0) $fatal(1,"stopped reset");
        sys_rst=0; status(0); access(1,0,3,0);
        enabled=1; repeat(9) @(posedge usb_clk); status(1);
        start_load(); access(1,2048,1,1);
        sys_rst=1; repeat(3) @(negedge sys_clk); sys_rst=0;
        repeat(9) @(posedge usb_clk); status(1); access(1,2049,1,0);
        while (gen != 14'h3fff) begin
            start_load(); access(1,0,5,1);
        end
        access(1,0,1,0); status(1);
        sys_rst=1; repeat(3) @(negedge sys_clk); sys_rst=0;
        repeat(9) @(posedge usb_clk); status(1); access(1,0,1,0);
        $display("PASS two 2048x18 readback/compare/fetch passes, running rejection, interruptions, mismatch, release interlocks, halt, stopped clock, reset and generation saturation");
        $finish;
    end
endmodule
