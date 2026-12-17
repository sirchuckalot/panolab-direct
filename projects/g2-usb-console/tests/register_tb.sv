// SPDX-License-Identifier: GPL-3.0-or-later
// Sample only the external interface. Each step ends after the rising edge.
`timescale 1ns/1ps
module register_tb;
 reg clk=0, rst=1, dir=0, nxt=0, valid=0, wr=0, take=0;
 reg [5:0] addr;
 reg [7:0] wdata, payload;
 tri [7:0] data;
 reg drive=0;
 assign data=drive ? payload : 8'hzz;
 wire ready, done, err, stp;
 wire [7:0] result;
 ulpi_link #(.TIMEOUT_CYCLES(10)) dut(clk,rst,data,dir,nxt,stp,
     valid,ready,wr,addr,wdata,done,take,result,err);
 always #5 clk=~clk;
 initial #120000 $fatal(1,"watchdog");
 integer cases=0, i, j;
 task automatic step(input bit d,n, input [7:0] p, expected, input bit stop);
 begin
   dir=d; nxt=n; drive=d && p!==8'hzz; payload=p;
   #2;
   if(data!==expected || stp!==stop)
     $fatal(1,"case %0d bus %h/%b expected %h/%b",cases,data,stp,expected,stop);
   @(posedge clk); #1;
 end endtask
 task automatic idle;
   step(0,0,'z,0,0);
 endtask
 task automatic pending;
   if(done!==0 || ready!==0) $fatal(1,"premature completion/admission %0d",cases);
 endtask
 task automatic launch(input bit write_op, input [5:0] a);
 begin
   wr=write_op; addr=a; wdata='ha5; valid=1;
   #1; if(ready!==1) $fatal(1,"not ready %0d",cases);
   idle; pending;
   addr=0; wdata=0;
 end endtask
 task automatic cmd(input bit accept);
 begin
   step(0,accept,'z,wr ? 8'h96 : 8'hd6,0);
   pending;
 end endtask
 task automatic finish_case(input bit error, input [7:0] value);
 reg [8:0] held;
 begin
   if(done!==1 || err!==error || ready!==0 || (!error && result!==value))
     $fatal(1,"case %0d done=%b error=%b byte=%h",cases,done,err,result);
   held={err,result};
   repeat(12) begin
     idle;
     if({done,ready,err,result}!=={2'b10,held}) $fatal(1,"unstable response");
   end
   take=1; idle; take=0;
   repeat(3) begin idle; pending; end
   valid=0; idle;
   if(!ready || done) $fatal(1,"rearm");
   cases=cases+1;
 end endtask
 task automatic read_byte(input [7:0] value);
 begin
   step(1,0,'z,'z,0); pending;
   step(1,0,value,value,0); pending;
   step(0,0,'z,'z,0); pending;
   idle;
 end endtask
 initial begin
   repeat(2) step(0,0,'z,'z,0);
   rst=0; step(0,0,'z,'z,0);
   // Pending request through RX CMD, RX data and return turnaround.
   valid=1; addr=0; wdata=0;
   step(1,0,'z,'z,0); pending;
   step(1,1,'h24,'h24,0); pending;
   step(0,0,'z,'z,0);
   idle; pending; step(0,1,'z,'hc0,0); pending;
   read_byte('h5a); finish_case(0,'h5a);
   for(i=0;i<256;i=i+1) begin
     launch(0,'h16); cmd(1); read_byte(i); finish_case(0,i);
   end
   // Preempt TXCMD, A+1, A+2, return or final idle. Cover RX CMD
   // and RX data, including an extended 10 indistinguishable until A+3.
   for(i=0;i<5;i=i+1) for(j=0;j<2;j=j+1) begin
     launch(0,'h16);
     if(i>0) cmd(1);
     if(i>1) begin step(1,0,'z,'z,0); pending; end
     if(i>2) begin step(1,0,'h5a,'h5a,0); pending; end
     if(i>3) begin step(0,0,'z,'z,0); pending; end
     step(1,j,'z,'z,0);
     step(1,0,'h24,'h24,0);
     step(1,1,'ha5,'ha5,0);
     step(0,0,'z,'z,0);
     finish_case(1,0);
   end
   // Missing/late DIR, short pulse, dirty return and dirty idle.
   for(i=1;i<=4;i=i+1) begin
     launch(0,'h16); cmd(1);
     if(i>1) step(1,0,'z,'z,0);
     if(i>2) step(1,0,'h24,'h24,0);
     if(i>3) step(0,0,'z,'z,0);
     step(0,i>=3,'z,i==4 ? 8'h00 : 8'hzz,0);
     step(1,0,'z,'z,0); step(1,0,'h5a,'h5a,0);
     step(0,0,'z,'z,0); finish_case(1,0);
   end
   // A+4 at active edge 9 succeeds, edge 10 times out.
   for(i=4;i<=5;i=i+1) begin
     launch(0,'h16); repeat(i) cmd(0); cmd(1);
     read_byte('h24); finish_case(i==5,'h24);
   end
   launch(0,'h16); repeat(9) cmd(0);
   step(0,0,'z,'hd6,0); finish_case(1,0);
   for(i=0;i<=8;i=i+1) begin
     launch(1,'h16); cmd(1);
     repeat(i) begin step(0,0,'z,'ha5,0); pending; end
     step(0,1,'z,'ha5,0); pending;
     step(0,i%2,'z,0,1); pending; idle;
     finish_case(i>=6,0);
   end
   launch(1,'h16); cmd(1); repeat(9) step(0,0,'z,'ha5,0);
   finish_case(1,0);
   for(i=0;i<=3;i=i+1) for(j=0;j<2;j=j+1) begin
     launch(1,'h16);
     if(i>0) cmd(1);
     if(i>1) step(0,1,'z,'ha5,0);
     if(i>2) step(0,0,'z,0,1);
     step(1,j,'z,'z,0); step(1,1,'h5a,'h5a,0);
     step(0,0,'z,'z,0); finish_case(1,0);
   end
   launch(1,'h16); cmd(1); step(0,1,'z,'ha5,0);
   step(0,1,'z,0,1); step(0,1,'z,0,0); finish_case(1,0);
   // A at the deadline still releases a read or presents the requested
   // write byte. A coincident W must still be terminated, never retried.
   launch(1,'h16); repeat(9) cmd(0); cmd(1);
   step(0,1,'z,'ha5,0); step(0,0,'z,0,1); idle; finish_case(1,0);
   launch(0,'h16); repeat(9) cmd(0); cmd(1);
   step(1,0,'z,'z,0); step(1,0,'h24,'h24,0);
   step(0,0,'z,'z,0); finish_case(1,0);
   // No late-window search even if the entire delayed return looks legal.
   launch(0,'h16); cmd(1); step(0,0,'z,'z,0);
   step(1,0,'z,'z,0); step(1,0,'ha5,'ha5,0);
   step(0,0,'z,'z,0); finish_case(1,0);
   // Post-success receive traffic cannot change the held result.
   launch(0,'h16); cmd(1); read_byte('ha5);
   if(done!==1 || err!==0 || result!==8'ha5) $fatal(1,"missing completion");
   step(1,0,'z,'z,0); step(1,1,'h24,'h24,0);
   step(0,0,'z,'z,0); finish_case(0,'ha5);
   // Reset before W, during STP and with an unconsumed result.
   for(i=0;i<3;i=i+1) begin
     launch(1,'h16); cmd(1);
     if(i>0) step(0,1,'z,'ha5,0);
     if(i>1) begin step(0,0,'z,0,1); idle; end
     rst=1; step(0,0,'z,'z,0); rst=0;
     step(0,0,'z,'z,0); repeat(3) begin idle; pending; end
     valid=0; idle;
     launch(0,'h16); cmd(1); read_byte('ha5); finish_case(0,'ha5);
   end
   $display("PASS %0d register scenarios",cases);
   $finish;
 end
endmodule
