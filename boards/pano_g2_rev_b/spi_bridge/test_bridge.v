`timescale 1ns/1ps
module test_bridge;
wire csn,sck,mosi;
reg miso=0;
pano_g2_spi_bridge dut(.csn(csn),.sck(sck),.sdi_dq0(mosi),.sdo_dq1(miso));
integer clocks=0;
reg [7:0] first_cmd=0;
reg monitor_spi=0;
always @(posedge sck) if(monitor_spi && !csn) begin
 if(clocks<8) first_cmd={first_cmd[6:0],mosi};
 clocks=clocks+1;
end
task spi_bit(input reg v);
begin dut.spi_tap.TDI=v; #5; dut.spi_tap.DRCK=1; #5; dut.spi_tap.DRCK=0; #1; end
endtask
task spi_byte(input reg [7:0] v);
integer k;
begin for(k=0;k<8;k=k+1) spi_bit(v[k]); end
endtask
task ver_bit(input reg v);
begin dut.version_tap.TDI=v; #5; dut.version_tap.DRCK=1; #5; dut.version_tap.DRCK=0; #1; end
endtask
reg [39:0] version;
integer i;
task begin_spi;
begin
 dut.spi_tap.SEL=1; #1; dut.spi_tap.CAPTURE=1; #1; dut.spi_tap.CAPTURE=0;
 dut.spi_tap.SHIFT=1; clocks=0; first_cmd=0; monitor_spi=1;
end
endtask
task end_spi;
begin
 dut.spi_tap.UPDATE=1; #2; dut.spi_tap.UPDATE=0; monitor_spi=0;
 if(csn!==1) $fatal(1,"CS not inactive after UPDATE");
end
endtask
initial begin
 dut.version_tap.SEL=1; #1; dut.version_tap.CAPTURE=1;
 #1; dut.version_tap.CAPTURE=0; dut.version_tap.SHIFT=1;
 ver_bit(1); for(i=0;i<7;i=i+1) ver_bit(0);
 for(i=0;i<40;i=i+1) begin version[i]=dut.version_tap.TDO; ver_bit(0); end
 if(version!==40'h30_30_2e_32_30) $fatal(1,"USER4 version %h",version);
 $display("VERSION_02_00=PASS");
 begin_spi; spi_byte(8'h23);
 if(csn!==1) $fatal(1,"CS asserted in header");
 spi_byte(8'hf9); for(i=0;i<3;i=i+1) spi_byte(0); spi_bit(0);
 if(clocks!==32 || first_cmd!==8'h9f || csn!==1)
  $fatal(1,"short clocks %d command %h cs %b",clocks,first_cmd,csn);
 end_spi; $display("SHORT_JEDEC_FRAME=PASS");
 begin_spi; spi_byte(8'h09); spi_byte(8'h02);
 if(csn!==1) $fatal(1,"CS asserted in extended header");
 spi_byte(8'hc0); for(i=0;i<64;i=i+1) spi_byte(0); spi_bit(0);
 if(clocks!==520 || first_cmd!==8'h03 || csn!==1)
  $fatal(1,"extended clocks %d command %h cs %b",clocks,first_cmd,csn);
 end_spi; $display("EXTENDED_READ_FRAME=PASS");
 begin_spi; spi_byte(8'h23); spi_bit(1);
 if(csn!==0) $fatal(1,"expected active transaction");
 end_spi; $display("UPDATE_ABORT=PASS");
 miso=1; #1; if(dut.spi_tap.TDO!==1) $fatal(1,"MISO high");
 miso=0; #1; if(dut.spi_tap.TDO!==0) $fatal(1,"MISO low");
 $display("MISO_RETURN=PASS"); $finish;
end
endmodule
