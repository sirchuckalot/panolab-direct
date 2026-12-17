// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module warm_tb;
 bit sys, rst=1, restart, clk, run=1;
 wire ready, fault, phy_reset, hub_n, stp;
 wire [7:0] data;
 always #4 sys=!sys;
 always #8.333 if(run) clk=!clk;
 g2_usb_board b(.sys(sys),.reference(sys),.source_ok(1'b1),.sys_rst(rst),
  .restart(restart),.busy(1'b0),.failed(1'b0),.permit(1'b0),.reset_hold(1'b0),
  .caught(1'b0),.clkout(clk),.dir(1'b0),.nxt(1'b0),.link_reset(1'b0),
  .link_oe(1'b1),.link_stp(1'b0),.tx(8'h00),.data(data),.phy_reset(phy_reset),
  .hub_n(hub_n),.stp(stp),.ready(ready),.fault(fault));
 initial #30000000 $fatal(1,"watchdog");
 initial begin
  repeat(8) @(negedge sys); rst=0;
  wait(ready); @(negedge sys); restart=1;
  @(negedge sys); restart=0; b.generator.loss=1;
  // Residual PHY edges while the forward generator is reacquiring.
  // Alternative hypothesis: interrupted acquisition cannot lock until reset.
  if ($test$plusargs("interrupted")) b.deskew.inhibit=1;
  repeat(32) @(negedge clk); run=0;
  $display("before gap: forward=%b dll_seen=%b",b.healthy,b.dll_seen);
  b.deskew.stopped=1;
  if ($test$plusargs("interrupted")) begin
   if (b.deskew.RST) b.deskew.inhibit=0;
   repeat(375000) @(negedge sys);
  end
  repeat(400) @(negedge sys);
  if({phy_reset,hub_n,stp,data}!=={3'b101,8'bz}) $fatal(1,"unsafe gap");
  b.generator.loss=0; wait(b.ref_pad);
  run=1; b.deskew.stopped=0;
  if ($test$plusargs("interrupted")) begin
   wait(ready || fault);
   $display("interrupted acquisition t=%0t ready=%b fault=%b",$time,ready,fault);
  end else repeat(220000) @(negedge sys);
  $display("after recovery: lock=%b dll_fault=%b guard=%b",b.dll_pipe[2],b.dll_fault,b.guard_fault);
  if({ready,fault,hub_n}!==3'b100) $fatal(1,"warm restart failed");
  $display("PASS delayed forward lock, residual CLKOUT, gap and recovery");
  $finish;
 end
endmodule
