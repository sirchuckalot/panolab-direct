`timescale 1ns/1ps
module test_bridge;
wire csn,sck,mosi;
reg miso=0;
`ifndef spartan6_no_aux_spi
wire wpn,hldn;
`endif
spiOverJtag dut(.csn(csn),.sck(sck),.sdi_dq0(mosi),.sdo_dq1(miso)
`ifndef spartan6_no_aux_spi
 ,.wpn_dq2(wpn),.hldn_dq3(hldn)
`endif
);
`ifndef spartan6_no_aux_spi
always @(posedge sck) begin
 if(wpn!==1'b1 || hldn!==1'b1) $fatal(1,"default auxiliary SPI pins not held high");
end
`endif
`define SPI dut.bscane2_inst
`define VER dut.bscane2_version

integer clocks=0;
reg monitor_spi=0;
reg [7:0] sampled [0:8191];
always @(posedge sck) if(monitor_spi && !csn) begin
 if(clocks>=65536) $fatal(1,"unexpected SPI clocks");
 sampled[clocks/8]={sampled[clocks/8][6:0],mosi};
 clocks=clocks+1;
end
task spi_bit(input reg v);
begin
 `SPI.TDI=v; #5; `SPI.DRCK=1; #5; `SPI.DRCK=0; #1;
 if(`SPI.TDO!==miso) $fatal(1,"MISO return mismatch");
end
endtask
task spi_byte(input reg [7:0] v);
integer k;
begin for(k=0;k<8;k=k+1) spi_bit(v[k]); end
endtask
task payload_byte(input reg [7:0] v);
integer k;
begin
 for(k=7;k>=0;k=k-1) begin miso=v[k]^k[0]; spi_bit(v[k]); end
end
endtask
task ver_bit(input reg v);
begin `VER.TDI=v; #5; `VER.DRCK=1; #5; `VER.DRCK=0; #1; end
endtask
task begin_spi;
begin
 `SPI.SEL=1; #1; `SPI.CAPTURE=1; #1; `SPI.CAPTURE=0;
 `SPI.SHIFT=1; clocks=0; monitor_spi=1;
 if(csn!==1) $fatal(1,"CS not inactive after CAPTURE");
end
endtask
task end_spi;
begin
 `SPI.UPDATE=1; #2; `SPI.UPDATE=0; monitor_spi=0;
 `SPI.SHIFT=0; `SPI.SEL=0;
 if(csn!==1) $fatal(1,"CS not inactive after UPDATE");
end
endtask
task frame(input integer n,input reg [7:0] opcode);
integer j;
reg [7:0] expected;
begin
 begin_spi;
 // Upstream native v2: bit 0 start, bits 2:1 mode,
 // bits 7:3 length low; extended length high in second byte.
 spi_byte(((n&31)<<3)|((n<32)?3:1));
 if(csn!==1 || clocks!=0) $fatal(1,"CS asserted in header");
 if(n>=32) begin
  spi_byte(n>>5);
  if(csn!==1 || clocks!=0) $fatal(1,"CS asserted in extended header");
 end
 for(j=0;j<n;j=j+1) begin
  expected=(j==0)?opcode:((j*17+3)&255);
  payload_byte(expected);
 end
 spi_bit(0);
 if(clocks!==n*8 || csn!==1) $fatal(1,"length %d clocks %d CS %b",n,clocks,csn);
 for(j=0;j<n;j=j+1) begin
  expected=(j==0)?opcode:((j*17+3)&255);
  if(sampled[j]!==expected) $fatal(1,"byte %d expected %h got %h",j,expected,sampled[j]);
 end
 repeat(8) spi_bit(1);
 if(clocks!==n*8 || csn!==1) $fatal(1,"extra clocks after completed frame");
 end_spi;
 $display("FRAME_%0d_BYTES_OPCODE_%h=PASS",n,opcode);
end
endtask
reg [39:0] version;
integer i;
initial begin
 `VER.SEL=1; #1; `VER.CAPTURE=1;
 #1; `VER.CAPTURE=0; `VER.SHIFT=1;
 ver_bit(1); for(i=0;i<7;i=i+1) ver_bit(0);
 for(i=0;i<40;i=i+1) begin version[i]=`VER.TDO; ver_bit(0); end
 if(version!==40'h30_30_2e_32_30) $fatal(1,"USER4 version %h",version);
 `VER.SEL=0; `VER.SHIFT=0;
 $display("VERSION_02_00=PASS");
 frame(1,8'h06); frame(4,8'h9f); frame(31,8'h03);
 frame(32,8'h03); frame(33,8'h03); frame(65,8'h03);
 frame(260,8'h02); frame(8191,8'h03);
 begin_spi; spi_byte(8'h23); spi_bit(1);
 if(csn!==0) $fatal(1,"expected active transaction");
 end_spi; $display("UPDATE_ABORT=PASS");
 // Infinite native mode: clocks continue until UPDATE.
 begin_spi; spi_byte(8'h05);
 for(i=0;i<20;i=i+1) payload_byte(8'ha5);
 if(csn!==0 || clocks!=160) $fatal(1,"infinite mode length");
 end_spi; $display("INFINITE_UPDATE=PASS");
 frame(4,8'h05);
 $display("MISO_RETURN_AND_CONSECUTIVE=PASS"); $finish;
end
endmodule
