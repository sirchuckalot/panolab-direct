// Simulation only: manually controlled BSCAN outputs, not a complete TAP model.
module BSCAN_SPARTAN6 #(parameter JTAG_CHAIN=1)(
 output reg CAPTURE,DRCK,RESET,RUNTEST,SEL,SHIFT,TCK,TDI,TMS,UPDATE,
 input wire TDO);
initial begin
 CAPTURE=0; DRCK=0; RESET=0; RUNTEST=0; SEL=0;
 SHIFT=0; TCK=0; TDI=0; TMS=0; UPDATE=0;
end
endmodule
