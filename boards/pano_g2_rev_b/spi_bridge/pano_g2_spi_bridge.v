// Candidate Pano G2 adapter, using unmodified Apache-2.0 upstream core.
`default_nettype none
module pano_g2_spi_bridge(output wire csn,sck,sdi_dq0,input wire sdo_dq1);
wire capture,drck,sel,update,shift,tdi,tdo;
wire ver_sel,ver_cap,ver_shift,ver_drck,ver_tdi,ver_tdo;
BSCAN_SPARTAN6 #(.JTAG_CHAIN(1)) spi_tap(
 .CAPTURE(capture),.DRCK(drck),.RESET(),.RUNTEST(),.SEL(sel),
 .SHIFT(shift),.TCK(),.TDI(tdi),.TMS(),.UPDATE(update),.TDO(tdo));
BSCAN_SPARTAN6 #(.JTAG_CHAIN(4)) version_tap(
 .CAPTURE(ver_cap),.DRCK(ver_drck),.RESET(),.RUNTEST(),.SEL(ver_sel),
 .SHIFT(ver_shift),.TCK(),.TDI(ver_tdi),.TMS(),.UPDATE(),.TDO(ver_tdo));
spiOverJtag_core core(
 .sel(sel),.capture(capture),.update(update),.shift(shift),.drck(drck),.tdi(tdi),.tdo(tdo),
 .ver_sel(ver_sel),.ver_cap(ver_cap),.ver_shift(ver_shift),.ver_drck(ver_drck),.ver_tdi(ver_tdi),.ver_tdo(ver_tdo),
 .csn(csn),.sck(sck),.sdi_dq0(sdi_dq0),.sdo_dq1(sdo_dq1),.wpn_dq2(),.hldn_dq3());
endmodule
`default_nettype wire
