// SPDX-License-Identifier: GPL-3.0-or-later
    reg [17:0] words[0:2047];
    reg [13:0] gen=0;
    reg [31:0] result;
    task automatic access(input bit wr, input [12:0] a, input [17:0] value, input bit ok);
        begin
            @(negedge sys_clk);
            cyc=1; stb=1; we=wr; adr=a; dat_w={gen,value};
            @(posedge sys_clk);
            if (!ack && !err) @(posedge sys_clk);
            if ({ack,err} !== {ok,!ok})
                $fatal(1,"address %h data %h expected ok %b got %b%b status %h",a,dat_w,ok,ack,err,dat_r);
            result=dat_r;
            @(negedge sys_clk); cyc=0; stb=0;
        end
    endtask
    task automatic upload;
        integer j;
        begin
            repeat(12) @(posedge sys_clk);
            access(1,0,1,1); gen=gen+1;
            for(j=0;j<2048;j++) access(1,2048+j,words[j],1);
            for(j=0;j<2048;j++) begin
                access(0,4096+j,0,1);
                if(result !== {14'b0,words[j]}) $fatal(1,"readback %d",j);
                access(1,4096+j,words[j],1);
            end
            access(1,0,2,1); access(1,0,3,1);
        end
    endtask
