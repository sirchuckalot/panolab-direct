// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
// Functional model of the reset synchronizer flip-flops.
module FDPE #(parameter INIT=1)(input C,CE,D,PRE, output reg Q=INIT);
 always @(posedge C or posedge PRE) if(PRE) Q<=1; else if(CE) Q<=D;
endmodule

module diagnostic_tb;
 bit sys_clk, sys_rst=1, ulpi_clk, running, healthy=1, guard_ready=1;
 bit guard_fault, peer_reset, dir, nxt, cyc, stb, we, drive;
 bit [7:0] payload;
 bit [29:0] adr;
 bit [31:0] dat_w;
 bit [3:0] sel=15;
 bit [2:0] cti;
 bit [1:0] bte;
 wire [31:0] dat_r;
 wire [7:0] data;
 assign data=drive ? payload : 'z;
 wire ack,err,busy,fault,ready,restart,safe_reset,valid,rsp_ready,rsp_valid,stp;
 dut u(.*);
 always #4 sys_clk=~sys_clk;
 integer phase=3, count=0, starts=0;
 initial begin
   if($value$plusargs("phase=%d",phase)) $display("phase %d",phase);
   #(phase); forever #8.333 if(running) ulpi_clk=~ulpi_clk;
 end
 always @(posedge ulpi_clk) if(valid && !dir && !nxt) starts++;
 always @(posedge sys_clk) if(restart) count++;
 initial #10000000 $fatal(1,"watchdog %t busy=%b fault=%b ready=%b",$time,busy,fault,ready);
`ifdef router
 localparam BASE=512;
`else
 localparam BASE=0;
`endif
 task automatic wb(input integer a,input bit w,input [31:0] v,input bit reject,
                   input integer hold=1);
 begin
   @(negedge sys_clk); adr=BASE+a; we=w; dat_w=v; stb=1; cyc=1; #1;
`ifdef router
   if({ack,err}!==2'b10 || (reject && dat_r!=='1)) $fatal(1,"router %d %h",a,dat_r);
`else
   if({ack,err}!=={!reject,reject}) $fatal(1,"WB %d %h %b%b %t",a,v,ack,err,$time);
`endif
   if(!w && !reject && dat_r!==v) $fatal(1,"read %d %h want %h %t",a,dat_r,v,$time);
   repeat(hold) begin
     @(posedge sys_clk); #1;
     if(a>=0 && a<4 && (ack || err)) $fatal(1,"repeated termination");
   end
   @(negedge sys_clk); stb=0; cyc=0;
 end endtask
 task automatic recover(input [31:0] result);
 begin
   wait(!busy); #1;
   if(!fault || !safe_reset) $fatal(1,"missing fault");
   wb(2,0,result,0); wb(3,1,1,0); wb(0,1,0,1);
   wb(3,1,2,0,4);
   repeat(10) @(posedge sys_clk);
   if(!running && ready) $fatal(1,"stale ready");
   running=1; wait(ready); wb(2,0,0,0);
 end endtask
 task automatic phy(input [7:0] opcode,input [7:0] value,input bit fail=0);
 begin
   wait(data===opcode); @(negedge ulpi_clk); nxt=1;
   @(negedge ulpi_clk);
   if(opcode[6]) begin
     nxt=0; dir=1; @(negedge ulpi_clk);
     drive=1; payload=value; @(negedge ulpi_clk);
     drive=0; dir=fail;
     @(negedge ulpi_clk); dir=0;
   end else begin
     if(data!==value) $fatal(1,"write payload");
     @(negedge ulpi_clk); nxt=0; #1;
     if(!stp) $fatal(1,"missing STP");
   end
 end endtask
 task automatic normal(input integer a);
 begin
   wait(ready);
   wb(0,1,a,0); wb(0,1,1,1); wb(3,1,2,1);
   phy('hc0+a,'h50+a); wait(!busy);
   wb(2,0,'h150+a,0); wb(0,1,0,1,9); wb(2,0,'h150+a,0);
   wb(3,1,1,0);
 end endtask
 integer i, elapsed=0;
 always @(posedge sys_clk) begin
   if(busy) elapsed++;
   else elapsed=0;
   if(elapsed > `LIMIT) $fatal(1,"deadline exceeded");
 end
 initial begin
   repeat(4) @(negedge sys_clk); sys_rst=0;
   repeat(20) @(posedge sys_clk);
   wb(1,0,0,0); wb(0,1,0,1);
`ifdef router
   wb(-512,0,'h12345678,0);
`endif
   running=1; wait(ready);
   wb(1,0,1,0); wb(0,1,4,1); wb(0,1,'h40,1); wb(0,1,'h80,1);
   wb(0,1,'h8000,1); wb(3,1,3,1); wb(3,1,1,1); wb(4,0,0,1);
   wb(1,1,0,1); wb(0,0,0,1);
   sel=7; wb(0,1,1,1); sel=15; cti=2; wb(0,1,1,1); cti=0;
   for(i=0;i<4;i++) normal(i);
   wb(0,1,('ha5<<7)|'h56,0,5); phy('h96,'ha5);
   wait(!busy); wb(2,0,'h100,0); wb(3,1,1,0); normal('h16);
   if(starts!=6) $fatal(1,"admissions %d",starts);
   // Captured byte followed by bad release may never surface as ID.
   wb(0,1,0,0); phy('hc0,'hde,1); recover('h300);
   running=0; wb(0,1,0,0); wb(1,0,2,0);
`ifdef router
   wb(-512,0,'h12345678,0);
`endif
   wait(!busy);
   if(elapsed != `LIMIT) $fatal(1,"timeout %d",elapsed);
   recover('h300); normal(1);
   wb(0,1,'h56,0); wait(data===8'h96); running=0; recover('h700);
   normal(2);
   wb(0,1,3,0); phy('hc3,'he1); wait(rsp_valid); running=0;
   recover('h300); normal(0);
   wb(0,1,1,0); phy('hc1,'h99); wait(rsp_valid); @(posedge ulpi_clk);
   #1; running=0; recover('h300); normal(2);
   wb(0,1,'h56,0); wait(valid); running=0; peer_reset=1; #2; peer_reset=0;
   recover('h700); normal(3);
   wb(0,1,'h56,0); wait(data===8'h96); running=0;
   @(negedge sys_clk); sys_rst=1; repeat(3) @(negedge sys_clk); sys_rst=0;
   repeat(2) @(posedge sys_clk); recover('h700); normal(0);
   wb(0,1,0,0); wait(valid); guard_fault=1; wait(fault); guard_fault=0;
   recover('h300); normal(1);
   // Force a register-stage failure after admission of a write.
   wb(0,1,'h56,0); wait(data===8'h96); @(negedge ulpi_clk); dir=1;
   @(negedge ulpi_clk); dir=0; recover('h700); normal(2);
   // A rejected request held past rearm must stay rejected.
   guard_ready=0; wait(fault); wb(3,1,2,0);
   fork
     wb(0,1,'h56,1,40);
     begin repeat(5) @(posedge sys_clk); guard_ready=1; end
   join
   if(!ready || busy || starts!=20) $fatal(1,"replay %d",starts);
   if(count!=10) $fatal(1,"restart count %d",count);
   $display("PASS diagnostic starts=%d restarts=%d",starts,count); $finish;
 end
endmodule
