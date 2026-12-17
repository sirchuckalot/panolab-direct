// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
// Functional clock/IO models only. CLKOUT is supplied by the PHY bench.
module BUFG(input I, output O); assign O=I; endmodule
module OBUF(input I, output O); assign O=I; endmodule
module IOBUF(input I,T, output O, inout IO);
 assign IO=T ? 1'bz : I;
 assign O=IO;
endmodule
module DCM_CLKGEN #(parameter CLKFX_MULTIPLY=0, CLKFX_DIVIDE=0, CLKIN_PERIOD=0.0,
                   SPREAD_SPECTRUM="NONE")
 (input CLKIN,RST,FREEZEDCM,PROGCLK,PROGEN,PROGDATA, output CLKFX,LOCKED, output [2:1] STATUS);
 bit clk, loss;
 initial begin
  if(CLKFX_MULTIPLY!=24 || CLKFX_DIVIDE!=125 || CLKIN_PERIOD!=8) $fatal;
  forever #20.833 clk=~clk;
 end
 assign CLKFX=clk;
 assign LOCKED=!RST && !loss;
 assign STATUS=0;
endmodule
module ODDR2 #(parameter DDR_ALIGNMENT="NONE", INIT=0, SRTYPE="ASYNC")
 (input C0,C1,CE,D0,D1,R,S, output reg Q=INIT);
 always @(posedge C0 or posedge C1 or posedge R)
  if(R) Q<=0; else if(CE) Q<=C0 ? D0 : D1;
endmodule

module board_tb;
 bit sys_clk,sys_rst=1,source_ok=1,usb_clkout,usb_dir,usb_nxt,running=1;
 bit cyc,stb,we,phy_drive;
 bit [7:0] payload;
 bit [29:0] adr;
 bit [31:0] dat_w;
 bit [3:0] sel=15;
 bit [2:0] cti;
 bit [1:0] bte;
 wire ack,err,usb_hub_n,usb_phy_reset,usb_stp,usb_ref_pad;
 wire [31:0] dat_r;
 wire [7:0] usb_data;
 assign usb_data=phy_drive ? payload : 'z;
 dut u(.*);
 always #4 sys_clk=~sys_clk;
 always #8.333 if(running) usb_clkout=~usb_clkout;
 initial #18000000 $fatal(1,"board timeout");
 task safe;
  if({usb_phy_reset,usb_hub_n,usb_stp,usb_data}!=={3'b101,8'bz}) $fatal(1,"unsafe");
 endtask
 logic [31:0] value;
 task access(input bit wr,input integer a,w,input bit reject);
  @(negedge sys_clk); cyc=1; stb=1; we=wr; adr=a; dat_w=w;
  #1; if({ack,err}!=={!reject,reject}) $fatal(1,"bus %d %h reject=%b ack=%b err=%b ids=%h match=%b ready=%b",a,w,reject,ack,err,u.hubpermit_ids,u.hubpermit_matched,u.diagnostic6);
  value=dat_r;
  @(negedge sys_clk); cyc=0; stb=0;
 endtask
 task boot;
  wait(!usb_phy_reset); wait(!usb_stp); repeat(20) @(posedge usb_clkout);
  access(0,1,0,0);
  if(value!=1 || usb_hub_n || usb_data!==0) $fatal(1,"boot %h",value);
  access(1,4,1,1);
 endtask
 task tick;
  @(negedge usb_clkout);
 endtask
 task transaction(input bit write_op,input [5:0] address,input [7:0] byteval);
  access(1,0,{write_op ? byteval : 8'b0,write_op,address},0);
  do tick(); while(usb_data!=={1'b1,!write_op,address});
  usb_nxt=1; tick();
  if(write_op) begin
   if(usb_data!==byteval) $fatal;
   tick(); usb_nxt=0; #1; if(!usb_stp) $fatal;
   tick(); if(usb_stp) $fatal;
  end else begin
   if(usb_data!==8'bz) $fatal(1,"read release");
   usb_nxt=0; usb_dir=1; tick();
   if(usb_data!==8'bz) $fatal;
   payload=byteval; phy_drive=1; tick(); phy_drive=0; usb_dir=0;
   #1; if(usb_data!==8'bz) $fatal(1,"turnaround");
   tick(); if(usb_data!==0) $fatal;
  end
  do access(0,2,0,0); while(!value[8]);
  if(value!==(256+(write_op ? 0 : byteval))) $fatal(1,"result %h",value);
  access(1,3,1,0);
 endtask
 initial begin
  repeat(8) @(negedge sys_clk); safe(); sys_rst=0;
  repeat(15) @(negedge sys_clk); if(usb_ref_pad || !u.usb_board.generator.RST) $fatal;
  boot();
  tick(); usb_dir=1; #1; if(usb_data!==8'bz || usb_stp) $fatal;
  tick(); usb_dir=0; #1; if(usb_data!==8'bz) $fatal;
  tick(); if(usb_data!==0) $fatal;
  transaction(0,0,8'h24); transaction(0,1,4); transaction(0,2,4); transaction(0,3,0);
  transaction(1,22,8'ha5); transaction(0,22,8'h55); access(1,4,1,1);
  transaction(0,22,8'ha5); if(usb_hub_n) $fatal;
  // Reject control lookalikes without restarting or losing qualification.
  access(1,4,2,1); access(1,7,2,1); access(1,71,2,1);
  access(1,72,2,1); access(1,75,2,1); access(1,30'h20000003,2,1);
  sel=7; access(1,3,2,1); sel=15;
  cti=1; access(1,3,2,1); cti=0;
  bte=1; access(1,3,2,1); bte=0;
  access(1,3,32'h80000002,1);
  access(1,4,1,0); repeat(4) @(negedge sys_clk); if(!usb_hub_n) $fatal;
  access(1,3,2,0); #1; safe(); boot();
  transaction(0,0,8'h24); transaction(0,1,4); transaction(0,2,4); transaction(0,3,0);
  transaction(1,22,8'h5a); transaction(0,22,8'h5a); access(1,4,1,0);
  repeat(4) @(negedge sys_clk); if(!usb_hub_n) $fatal;
  running=0; repeat(45) @(negedge sys_clk); safe();
  running=1;
  @(negedge sys_clk); cyc=1; stb=1; we=1; adr=3; dat_w=2;
  #1; if({ack,err}!==2'b10) $fatal(1,"restart termination");
  @(negedge sys_clk);
  if({u.usb_board.restart,ack,err}!==3'b100) $fatal(1,"restart pulse");
  repeat(4) begin
   @(negedge sys_clk);
   if({u.usb_board.restart,ack,err}!==0) $fatal(1,"held restart");
  end
  cyc=0; stb=0; boot();
  running=0; u.usb_board.generator.loss=1; #1; safe();
  u.usb_board.generator.loss=0; repeat(20) @(negedge sys_clk); safe();
  u.usb_board.generator.loss=1; access(1,3,2,0);
  repeat(1250010) @(negedge sys_clk); safe();
  access(0,1,0,0); if(value!==4 || !u.usb_board.timeout) $fatal(1,"lock deadline");
  $display("PASS board read/write, DIR, STP, permit, restart, stopped CLKOUT and raw lock kill");
  $finish;
 end
endmodule

module BUFIO2 #(parameter DIVIDE_BYPASS="", DIVIDE=0)(input I, output DIVCLK);
 initial if(DIVIDE_BYPASS!="TRUE" || DIVIDE!=1) $fatal;
 assign DIVCLK=I;
endmodule
module BUFIO2FB #(parameter DIVIDE_BYPASS="")(input I, output O);
 initial if(DIVIDE_BYPASS!="TRUE") $fatal;
 assign O=I;
endmodule
// Functional only. Pass edges without phase modeling. Inject input loss
// independently of LOCKED to exercise the stopped-clock interlock.
module DCM_SP #(parameter CLK_FEEDBACK="", CLKIN_PERIOD=0.0,
 DESKEW_ADJUST="", CLKOUT_PHASE_SHIFT="", PHASE_SHIFT=1)
 (input CLKIN,CLKFB,RST,DSSEN,PSCLK,PSEN,PSINCDEC,
 output CLK0,LOCKED,output [7:0] STATUS);
 bit inhibit, stopped, loss;
 integer edges=0;
 initial if(CLK_FEEDBACK!="1X" || CLKIN_PERIOD!=16.667 ||
  DESKEW_ADJUST!="SYSTEM_SYNCHRONOUS" || CLKOUT_PHASE_SHIFT!="NONE" ||
  PHASE_SHIFT!=0) $fatal;
 always @(posedge CLKIN or posedge RST)
  if(RST) edges<=0;
  else if(edges<8) edges<=edges+1;
 assign CLK0=CLKIN;
 assign LOCKED=edges==8 && !inhibit && !loss && !RST;
 assign STATUS={6'b0,stopped,1'b0};
endmodule
