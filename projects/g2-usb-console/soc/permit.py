# SPDX-License-Identifier: GPL-3.0-or-later
from migen import Cat, If, Module, Mux, Signal
from litex.soc.interconnect import wishbone


class HubPermit(Module):
    """Observe acknowledged results in sys. A separate host write attests external conditions."""
    SIZE = 72 * 4

    def __init__(self, diag):
        d = diag.bus
        self.bus = b = wishbone.Interface.like(d)
        self.permit = permit = Signal()
        self.observe_data = Signal(32)
        # Words 0..3 belong to Diagnostic. Keep the observation range
        # comparisons off its restart enable, including for high aliases.
        diagnostic = b.adr[2:] == 0
        observe = (b.adr >= 5) & (b.adr < self.SIZE // 4)
        control = b.adr == 4
        held = Signal()
        self.sync += held.eq(b.cyc & b.stb)
        attempt = b.cyc & b.stb & control & ~held
        read = b.cyc & b.stb & observe & ~held
        invalid = b.cyc & b.stb & (b.adr >= self.SIZE // 4) & ~held
        framed_read = ~b.we & (b.sel == 15) & (b.cti == 0) & (b.bte == 0)
        ids = Signal(4)
        written, matched = Signal(), Signal()
        scratch = Signal(8)
        current = Signal()
        command = Signal(15)
        addr = command[:6]
        expected = Mux(addr == 0, 0x24, Mux(addr == 3, 0, 4))
        qualified = (ids == 15) & matched & diag.ready & ~diag.safe_reset
        valid = (b.sel == 15) & (b.cti == 0) & (b.bte == 0) & (
            ~b.we | (b.dat_w == 0) | ((b.dat_w == 1) & qualified & ~permit))
        self.comb += [
            d.adr.eq(b.adr), d.dat_w.eq(b.dat_w), d.sel.eq(b.sel),
            d.cti.eq(b.cti), d.bte.eq(b.bte), d.we.eq(b.we),
            d.cyc.eq(b.cyc & diagnostic), d.stb.eq(b.stb & diagnostic),
            b.ack.eq(d.ack | (attempt & valid) | (read & framed_read)),
            b.err.eq(d.err | invalid | (attempt & ~valid) | (read & ~framed_read)),
            b.dat_r.eq(Mux(control, Cat(permit, qualified), Mux(observe, self.observe_data, d.dat_r))),
        ]
        result = d.dat_r
        self.sync += If(diag.safe_reset | (attempt & valid & b.we & ~b.dat_w[0]),
            current.eq(0), permit.eq(0), ids.eq(0), written.eq(0), matched.eq(0)
        ).Elif(attempt & valid & b.we,
            permit.eq(1)
        ).Elif(~permit & d.ack,
            If(d.we & (d.adr == 0),
                current.eq(1), command.eq(d.dat_w[:15]),
                If(d.dat_w[:6] < 4,
                    ids.eq(ids & ~(1 << d.dat_w[:2]))
                ).Else(matched.eq(0), If(d.dat_w[6], written.eq(0)))
            ).Elif(current & ~d.we & (d.adr == 2) & (result[8:11] == 1),
                If(addr < 4,
                    If(result[:8] == expected, ids.eq(ids | (1 << addr[:2])))
                ).Elif(addr == 0x16,
                    If(command[6], scratch.eq(command[7:]), written.eq(1)
                    ).Else(matched.eq(written & (scratch == result[:8]))))
            )
        )
