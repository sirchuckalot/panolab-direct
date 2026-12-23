// SPDX-License-Identifier: GPL-3.0-or-later
`timescale 1ns/1ps
module operational_tb;
 bit sys_clk,sys_rst=1,source_ok=1,usb_clkout,usb_dir,usb_nxt,ticking=1;
 bit cyc,stb,we,driving;
 bit [7:0] payload;
 bit [29:0] adr;
 bit [31:0] dat_w;
 bit [3:0] sel=15;
 bit [2:0] cti;
 bit [1:0] bte;
 wire ack,err,usb_hub_n,usb_phy_reset,usb_stp,usb_ref_pad;
 wire [31:0] dat_r;
 wire [7:0] usb_data;
 assign usb_data=driving ? payload : 'z;
 localparam DIAG=512, HOST=DIAG+8192, APP=HOST+6144;
 wire [29:0] address=HOST+adr;
 dut u(.adr(address),.*);
 always #4 sys_clk=~sys_clk;
 always #8.333 if(ticking) usb_clkout=~usb_clkout;
 `include "upload.svh"
 initial #12000000 $fatal(1,"timeout bus=%h result=%h pins=%h",address,result,usb_data);
 task automatic wb(input bit wr,input integer a,input [31:0] v);
  @(negedge sys_clk); cyc=1; stb=1; we=wr; adr=a-HOST; dat_w=v;
  @(posedge sys_clk);
  if(!ack || err) $fatal(1,"PMC %h",a);
  result=dat_r;
  @(negedge sys_clk); cyc=0; stb=0;
 endtask
 task tick;
  @(negedge usb_clkout);
 endtask
 task automatic expect_cmd(input [7:0] cmd);
  do tick(); while(usb_data===0 || usb_data===8'bz);
  if(usb_data!==cmd) $fatal(1,"command %h expected %h",usb_data,cmd);
  tick(); if(usb_data!==cmd) $fatal(1,"NXT stall");
  usb_nxt=1; tick();
 endtask
 task automatic reg_write(input [7:0] a,v);
  expect_cmd(8'h80|a);
  if(usb_data!==v) $fatal(1,"register %h expected %h",usb_data,v);
  tick(); usb_nxt=0; if(!usb_stp) $fatal(1,"write STP");
  tick(); if(usb_stp) $fatal;
 endtask
 task automatic diag(input bit write_op,input [5:0] a,input [7:0] v);
  wb(1,DIAG,{write_op ? v : 8'b0,write_op,a});
  if(write_op) reg_write(a,v);
  else begin
   expect_cmd(8'hc0|a);
   usb_nxt=0; usb_dir=1; tick();
   if(usb_data!==8'bz) $fatal;
   payload=v; driving=1; tick(); driving=0; usb_dir=0;
   #1; if(usb_data!==8'bz) $fatal;
   tick();
  end
  do wb(0,DIAG+2,0); while(!result[8]);
  if(result!==(256+(write_op ? 0 : v))) $fatal(1,"diag %h",result);
  wb(1,DIAG+3,1);
 endtask
 task automatic rxcmd(input [7:0] v);
  tick(); usb_dir=1; tick();
  if(usb_data!==8'bz) $fatal(1,"DIR");
  driving=1; payload=v; tick(); driving=0; usb_dir=0;
  #1; if(usb_data!==8'bz) $fatal(1,"turnaround");
  tick();
 endtask
 reg [15:0] epoch;
 task automatic put(input integer a,input [15:0] v);
  wb(1,APP+a,{epoch,v});
  if(result==='1) $fatal(1,"rejected %d %h",a,v);
 endtask
 task automatic negotiate;
  integer n;
  wb(0,APP+16,0);
  if(!result[0]) $fatal(1,"not attached %h",result);
  epoch=result[31:16]; put(16,1);
  reg_write(4,'h50);
  rxcmd(0); rxcmd(2); repeat(12) tick(); rxcmd(0);
  expect_cmd('h40); n=0;
  while(!usb_stp) begin
   if(usb_data!==((n/100)%2 ? 8'hff : 8'h00)) $fatal(1,"chirp %d %h",n,usb_data);
   n++; tick();
  end
  if(n<99800 || n%200!=0) $fatal(1,"chirp duration %d",n);
  usb_nxt=0; reg_write(4,'h40);
  do wb(0,APP+16,0); while(!result[4]);
  token('h45,2); token('h45,2);
  do wb(0,APP,0); while(!result[1]);
  epoch=result[31:16];
 endtask
 task automatic token(input [7:0] cmd,input integer bytes);
  integer k;
  expect_cmd(cmd);
  for(k=0;k<bytes;k++) begin
   if(usb_stp || ^usb_data===1'bx) $fatal(1,"token");
   if(k==0 && cmd=='h49 && usb_data!==8'h05) $fatal(1,"route");
   if(k==0 && cmd=='h48 && usb_data!==3) $fatal(1,"SSPLIT");
   tick();
  end
  if(!usb_stp) $fatal(1,"missing STP");
  usb_nxt=0; tick();
 endtask
 task automatic reply(input bit handshake);
  usb_dir=1; usb_nxt=1; tick(); driving=1;
  payload=handshake ? 8'hd2 : 8'h4b; tick();
  if(!handshake) begin
   payload='h5a; tick(); payload='hc0; tick(); payload='h84; tick();
  end
  usb_nxt=0; payload=0; tick(); driving=0; usb_dir=0; tick();
 endtask
 task automatic submit(input bit translated);
  put(1,translated ? 'h0806 : 5); put(2,64); put(3,100);
  put(4,'h0680); put(5,'h0200); put(6,0); put(7,100);
  if(translated) put(15,101);
  put(8,1);
  if(translated) token('h48,3);
  token('h4d,2); token('h43,10); reply(1);
  if(!translated) begin
   token('h49,2); reply(0); token('h42,0);
   token('h41,2); token('h4b,2); reply(1);
  end
  if(translated) begin
   repeat(50) tick(); wb(0,APP,0);
   if(result[3:2]!==1) $fatal(1,"split not pending %h",result);
  end
 endtask
 initial begin
  $readmemh("program.hex",words);
  repeat(8) @(negedge sys_clk); sys_rst=0;
  wait(!usb_phy_reset); wait(!usb_stp); repeat(24) tick();
  wb(1,DIAG+4,1); if(result!=='1 || usb_hub_n) $fatal(1,"permit");
  diag(0,0,'h24); diag(0,1,4); diag(0,2,4); diag(0,3,0);
  diag(1,22,'ha5); diag(0,22,'ha5);
  upload();
  wb(1,DIAG+4,1); reg_write(4,'h41);
  if(!usb_hub_n) $fatal;
  wb(1,DIAG,0); if(result!=='1) $fatal(1,"diagnostic collision");
  rxcmd(1); negotiate();
  submit(0);
  token('h45,2); token('h45,2);
  wb(0,APP+10,0); if(result!==1) $fatal(1,"delayed short IN %h",result);
  put(9,0);
  do wb(0,APP,0); while(!result[8] || result[4]);
  wb(0,APP+11,0); if(result!=={epoch,16'h5a}) $fatal(1,"retained payload");
  wb(0,APP+18,0);
  if(result!=={1'b1,epoch[10:0],3'd1,17'd1}) $fatal(1,"terminal trace %h",result);
  wb(0,APP+17,0); if(result[31:25]<3) $fatal(1,"trace %h",result);
  put(8,3); repeat(16) tick(); wb(0,APP,0); epoch=result[31:16];
  submit(1); negotiate();
  wb(0,APP+13,0); if(result[16:3]!==0) $fatal(1,"reset ownership");
  submit(1); rxcmd('h20); reg_write(4,'h41);
  wb(0,APP+16,0);
  if(result[4:3]!==1 || result[31:16]==epoch) $fatal(1,"detach %h",result);
  wb(1,APP+8,{epoch,16'd1}); if(result!=='1) $fatal(1,"stale generation");
  rxcmd(1); negotiate();
  submit(1); ticking=0; repeat(60) @(posedge sys_clk);
  if({usb_phy_reset,usb_hub_n,usb_stp,usb_data}!=={3'b101,8'bz}) $fatal(1,"unsafe");
  wb(0,APP+16,0); if(!result[5] || result[4]) $fatal(1,"clock %h",result);
  wb(0,0,0); if(result!=='h12345678) $fatal(1,"PMC stalled");
  $display("PASS qualified boot, upload, HS chirps, short IN/ACK/status ZLP, stalled consumer SOFs, pending splits reset/detach/clock loss");
  $finish;
 end
endmodule
