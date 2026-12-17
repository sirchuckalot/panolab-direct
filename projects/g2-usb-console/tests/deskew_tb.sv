// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module deskew_tb;
 bit sys, rst=1, restart, clk, run=1, permit, dir;
 wire phy_reset,hub_n,stp,ready,fault;
 wire [7:0] data;
 always #4 sys=!sys;
 always #8.333 if(run) clk=!clk;
 g2_usb_board b(.sys(sys),.reference(sys),.source_ok(1'b1),.sys_rst(rst),
  .restart(restart),.busy(1'b0),.failed(1'b0),.permit(permit),.reset_hold(1'b0),
  .caught(1'b0),.clkout(clk),.dir(dir),.nxt(1'b0),.link_reset(1'b0),
  .link_oe(1'b1),.link_stp(1'b0),.tx(8'ha5),.data(data),.phy_reset(phy_reset),
  .hub_n(hub_n),.stp(stp),.ready(ready),.fault(fault));
 task safe;
  if({phy_reset,hub_n,stp,data,ready}!=={3'b101,8'bz,1'b0}) $fatal(1,"unsafe");
 endtask
 task reboot;
  @(negedge sys); restart=1; #1; safe();
  @(negedge sys); restart=0;
  repeat(4) begin @(posedge clk); if(!b.deskew.RST) $fatal(1,"short reset"); end
 endtask
 initial #50000000 $fatal(1,"watchdog");
 initial begin
  b.deskew.inhibit=1;
  repeat(8) @(negedge sys); rst=0;
  wait(b.guard.arm[1]); repeat(2499999) @(negedge sys);
  // First negedge follows arming, before the first counted tick.
  @(negedge sys); safe();
  if(b.guard.startup!==2499999 || fault!==0 || b.guard.release_ok!==1)
   $fatal(1,"raw windows or early expiry");
  @(negedge sys); safe(); if(fault!==1) $fatal(1,"late expiry");
  b.deskew.inhibit=0; repeat(20) @(negedge sys); safe();
  run=0; @(negedge sys); restart=1; @(negedge sys); restart=0;
  wait(b.guard.arm[1]); repeat(2500000) @(negedge sys); safe();
  if(fault!==0 || !b.deskew.RST) $fatal;
  @(negedge sys); safe(); if(fault!==1) $fatal;
  run=1; b.deskew.inhibit=1; reboot();
  wait(b.guard.release_ok); #1; safe(); if(fault) $fatal;
  b.deskew.inhibit=0; wait(ready); repeat(10) @(negedge sys);
  permit=1; wait(hub_n); @(negedge clk); run=0;
  if(data!==8'ha5) $fatal;
  dir=1; #1; dir=0; #1; if(data!==8'bz) $fatal;
  force sys=0; b.deskew.stopped=1; #1; safe();
  if(b.dll_locked!==1) $fatal;
  b.deskew.stopped=0; release sys; repeat(5) @(negedge sys);
  if(!fault || !b.dll_fault) $fatal;
  run=1; repeat(30) @(negedge sys); safe();
  reboot(); wait(ready); repeat(20) @(negedge sys);
  if(hub_n!==0 || fault!==0) $fatal(1,"stale permit");
  permit=0; repeat(3) @(negedge sys); permit=1; wait(hub_n);
  b.deskew.loss=1; #1; safe(); b.deskew.loss=0;
  repeat(20) @(negedge sys); safe(); if(!fault) $fatal;
  $display("PASS exact absent CLKOUT and never-lock deadlines, delayed lock, raw windows, stopped DIR, STATUS-only kill, restart, stale permit and LOCKED loss");
  $finish;
 end
endmodule
