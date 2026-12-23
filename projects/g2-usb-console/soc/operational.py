# SPDX-License-Identifier: GPL-3.0-or-later
from migen import ClockSignal, Instance, Module, Mux, ResetSignal, Signal
from migen.genlib.cdc import MultiReg
from litex.soc.interconnect import wishbone
from shared.usb_host.application_host import ApplicationHost


class Operational(Module):
    """Gate 1 on the low page. Host at +0x8000, application at +0xe000."""
    SIZE = 0x10000

    def __init__(self, diag, hub, us=60):
        self.submodules.host = h = ApplicationHost()
        self.bus = b = wishbone.Interface.like(hub.bus)
        self.active, self.drive, self.stop = Signal(), Signal(8), Signal()
        select = b.adr[13]
        # While released only allow observation, revocation and restart.
        blocked = hub.permit & b.we & (b.adr == 0)
        for target, enable in [(hub.bus, ~select & ~blocked), (h.bus, select)]:
            self.comb += b.connect(target, keep={"we", "sel", "dat_w", "cti", "bte", "stb"})
            self.comb += [target.adr.eq(b.adr[:13]), target.cyc.eq(b.cyc & enable)]
        self.comb += [
            b.dat_r.eq(Mux(select, h.bus.dat_r, hub.bus.dat_r)),
            b.ack.eq(h.bus.ack | hub.bus.ack),
            b.err.eq(h.bus.err | hub.bus.err | (blocked & b.cyc & b.stb)),
            h.loader_access.eq(select & (b.adr[11:13] != 3)),
            h.abort_upload.eq(diag.safe_reset), h.clock_fault.eq(diag.safe_reset),
        ]
        request = Signal()
        link = diag.slice
        self.specials += [
            MultiReg(hub.permit, self.active, "ulpi"),
            MultiReg(h.root_request, request, "ulpi"),
            Instance("g2_ulpi_host", p_US=us,
                i_clk=ClockSignal("ulpi"), i_rst=ResetSignal("ulpi") | ~self.active,
                i_dir=link.dir, i_nxt=link.nxt, i_data=link.data,
                o_drive=self.drive, o_stop=self.stop, i_request=request, i_run=h.running,
                o_attached=h.port_attached, o_high_speed=h.port_up,
                o_busy=h.port_busy, o_failed=h.port_failed, o_detached=h.port_detached,
                i_tx_valid=h.tx_valid, i_tx_last=h.tx_last, i_tx_byte=h.tx_byte,
                o_tx_ready=h.tx_ready, i_adapter_abort=h.adapter_abort,
                o_rx_valid=h.rx_valid, o_rx_last=h.rx_last,
                o_rx_error=h.rx_error, o_rx_byte=h.rx_byte),
        ]
