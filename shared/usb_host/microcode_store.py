# SPDX-License-Identifier: GPL-3.0-or-later
"""Local PMC application slave. Include adjacent microcode_store.v in the project."""
from migen import ClockSignal, Instance, Module, ResetSignal, Signal
from litex.soc.interconnect import wishbone


class MicrocodeStore(Module):
    SIZE = 0x6000

    def __init__(self, usb_domain="ulpi"):
        self.bus = b = wishbone.Interface(data_width=32, adr_width=13, addressing="word")
        self.pc = Signal(11)
        self.instruction = Signal(18)
        self.fetch_valid, self.exec_reset = Signal(), Signal()
        self.halt_request, self.quiescent, self.abort_upload = Signal(), Signal(), Signal()
        self.specials += Instance("microcode_store",
            i_sys_clk=ClockSignal(), i_sys_rst=ResetSignal(),
            i_usb_clk=ClockSignal(usb_domain), i_pc=self.pc,
            i_quiescent=self.quiescent, i_abort_upload=self.abort_upload,
            o_instruction=self.instruction, o_fetch_valid=self.fetch_valid,
            o_exec_reset=self.exec_reset, o_halt_request=self.halt_request,
            i_cyc=b.cyc, i_stb=b.stb, i_we=b.we, i_sel=b.sel,
            i_cti=b.cti, i_bte=b.bte, i_adr=b.adr, i_dat_w=b.dat_w,
            o_dat_r=b.dat_r, o_ack=b.ack, o_err=b.err)
