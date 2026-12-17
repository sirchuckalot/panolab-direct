# SPDX-License-Identifier: GPL-3.0-or-later
"""Port binding for the owner-supplied register-only Verilog hierarchy."""
from migen import ClockSignal, Instance, Module, ResetSignal, Signal


class RegisterSlice(Module):
    def __init__(self, *, split_pads=False):
        self.data = Signal(8, name="ulpi_data")
        self.dir = Signal(name="ulpi_dir")
        self.nxt = Signal(name="ulpi_nxt")
        self.stp = Signal(name="ulpi_stp")
        self.valid, self.ready, self.write = Signal(), Signal(), Signal()
        self.addr, self.wdata = Signal(6), Signal(8)
        self.rsp_valid, self.rsp_ready = Signal(), Signal()
        self.rdata, self.error = Signal(8), Signal()
        if split_pads:
            self.tx, self.oe = Signal(8), Signal()
            self.specials += Instance("ulpi_reg_access", p_PAD_INTENT=1,
                i_clk=ClockSignal("ulpi"), i_rst=ResetSignal("ulpi"),
                i_phy_data_in=self.data, i_phy_dir=self.dir, i_phy_nxt=self.nxt,
                o_link_data_out=self.tx, o_link_data_oe=self.oe, o_link_stp=self.stp,
                i_cmd_valid=self.valid, o_cmd_ready=self.ready, i_cmd_write=self.write,
                i_cmd_addr=self.addr, i_cmd_wdata=self.wdata, o_rsp_valid=self.rsp_valid,
                i_rsp_ready=self.rsp_ready, o_rsp_rdata=self.rdata, o_rsp_error=self.error)
            return
        self.specials += Instance("usb_subsystem",
            i_ulpi_clk=ClockSignal("ulpi"), i_ulpi_reset=ResetSignal("ulpi"),
            io_ulpi_data=self.data, i_ulpi_dir=self.dir, i_ulpi_nxt=self.nxt,
            o_ulpi_stp=self.stp, i_reg_cmd_valid=self.valid,
            o_reg_cmd_ready=self.ready, i_reg_cmd_write=self.write,
            i_reg_cmd_addr=self.addr, i_reg_cmd_wdata=self.wdata,
            o_reg_rsp_valid=self.rsp_valid, i_reg_rsp_ready=self.rsp_ready,
            o_reg_rsp_rdata=self.rdata, o_reg_rsp_error=self.error)
