# SPDX-License-Identifier: GPL-3.0-or-later
"""PMC-local slave with a USB-domain packet adapter boundary."""
from migen import ClockSignal, Instance, Module, ResetSignal, Signal
from litex.soc.interconnect import wishbone


class ApplicationHost(Module):
    SIZE = 0x8000
    APPLICATION_BASE = 0x6000
    SOURCES = ("microcode_store.v", "microsequencer.v", "direct_host.v",
               "application_host.v")

    def __init__(self, usb_domain="ulpi"):
        self.bus = b = wishbone.Interface(data_width=32, adr_width=13, addressing="word")
        self.abort_upload, self.loader_access = Signal(), Signal()
        self.tx_valid, self.tx_ready, self.tx_last = Signal(), Signal(), Signal()
        self.rx_valid, self.rx_error, self.rx_last = Signal(), Signal(), Signal()
        self.tx_byte, self.rx_byte = Signal(8), Signal(8)
        self.port_up, self.port_attached, self.port_busy = Signal(), Signal(), Signal()
        self.port_failed, self.port_detached, self.clock_fault = Signal(), Signal(), Signal()
        self.root_request, self.running = Signal(), Signal()
        self.adapter_abort = Signal()
        self.specials += Instance("application_host",
            i_port_up=self.port_up, i_port_attached=self.port_attached,
            i_port_busy=self.port_busy, i_port_failed=self.port_failed,
            i_port_detached=self.port_detached, i_clock_fault=self.clock_fault,
            o_root_request=self.root_request, o_running=self.running,
            i_sys_clk=ClockSignal(), i_sys_rst=ResetSignal(),
            i_usb_clk=ClockSignal(usb_domain), i_abort_upload=self.abort_upload,
            i_loader_access=self.loader_access,
            i_cyc=b.cyc, i_stb=b.stb, i_we=b.we, i_sel=b.sel,
            i_cti=b.cti, i_bte=b.bte, i_adr=b.adr, i_dat_w=b.dat_w,
            o_dat_r=b.dat_r, o_ack=b.ack, o_err=b.err,
            o_tx_valid=self.tx_valid, o_tx_last=self.tx_last, o_tx_byte=self.tx_byte,
            i_tx_ready=self.tx_ready, i_rx_valid=self.rx_valid, i_rx_last=self.rx_last,
            i_rx_error=self.rx_error, i_rx_byte=self.rx_byte,
            o_adapter_abort=self.adapter_abort)
