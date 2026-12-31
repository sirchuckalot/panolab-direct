# This file is part of MiSTeward.
# SPDX-License-Identifier: GPL-3.0-or-later
"""Keyboard, mouse and gamepad reports of usb_hid_host for the CPU. They cross from the USB clock and wait their turn."""
from migen import Cat, ClockDomain, If, Mux, ResetSignal
from migen.genlib.cdc import MultiReg

from litex.gen import LiteXModule
from litex.soc.interconnect import stream
from litex.soc.interconnect.csr import CSR, CSRField, CSRStatus


class Input(LiteXModule):
    def __init__(self, usbclk, dev, kbd, mouse, pad, depth=16):
        self.report = CSRStatus(fields=[
            CSRField("valid", size=1, description="A report is there"),
            CSRField("kind",  size=2, description="0 keyboard, 1 mouse, 2 gamepad"),
            CSRField("idx",   size=2, description="dev_idx of the USB core"),
            CSRField("type",  size=3, description="dev_type of the USB core")])
        self.data0  = CSRStatus(32, description="Modifiers, keys 1 to 3. Or buttons, dx, dy. Or left stick, d-pad, buttons")
        self.data1  = CSRStatus(32, description="Keys 4 to 6. Or wheel. Or right stick, triggers")
        self.next   = CSR()                             # Any write: done with this report

        # # #

        self.cd_usb = ClockDomain()
        self.comb += self.cd_usb.clk.eq(usbclk)
        self.specials += MultiReg(ResetSignal("sys"), self.cd_usb.rst, "usb", reset=1)
        self.fifo = fifo = stream.ClockDomainCrossing([("kind", 2), ("idx", 2), ("type", 3), ("data0", 32), ("data1", 32)],
                                                      cd_from="usb", cd_to="sys", depth=depth)
        self.comb += [
            # The USB core reports one thing at a time
            fifo.sink.valid.eq(kbd.report | mouse.report | pad.report),
            fifo.sink.kind.eq(Mux(pad.report, 2, mouse.report)),
            fifo.sink.idx.eq(dev.idx),
            fifo.sink.type.eq(dev.type),
            If(pad.report,
                fifo.sink.data0.eq(Cat(pad.lx, pad.ly, pad.dpad, pad.btns)),
                fifo.sink.data1.eq(Cat(pad.rx, pad.ry, pad.lt, pad.rt))
            ).Elif(mouse.report,
                fifo.sink.data0.eq(Cat(mouse.btn, mouse.dx, mouse.dy)),
                fifo.sink.data1.eq(mouse.wheel)
            ).Else(
                fifo.sink.data0.eq(Cat(kbd.modifiers, kbd.key1, kbd.key2, kbd.key3)),
                fifo.sink.data1.eq(Cat(kbd.key4, kbd.key5, kbd.key6))
            ),
            self.report.fields.valid.eq(fifo.source.valid),
            self.report.fields.kind.eq(fifo.source.kind),
            self.report.fields.idx.eq(fifo.source.idx),
            self.report.fields.type.eq(fifo.source.type),
            self.data0.status.eq(fifo.source.data0),
            self.data1.status.eq(fifo.source.data1),
            fifo.source.ready.eq(self.next.re),
        ]
