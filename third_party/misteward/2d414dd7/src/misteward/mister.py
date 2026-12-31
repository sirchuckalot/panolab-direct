# This file is part of MiSTeward.
# SPDX-License-Identifier: GPL-3.0-or-later
"""The other side of MiSTer's HPS_BUS: what the ARM is on a DE10-Nano.

A MiSTer core brings hps_io, which waits for 16-bit words with a strobe, while an enable says what they are for. Words
come from the CPU, one at a time and each with an answer, or from the mover, which takes them from the USB drive.
"""
from migen import ClockDomain, ClockDomainsRenamer, FSM, If, Mux, NextState, NextValue, ResetSignal, Signal
from migen.genlib.cdc import MultiReg

from litex.gen import LiteXModule
from litex.soc.interconnect import stream
from litex.soc.interconnect.csr import CSRField, CSRStatus, CSRStorage


class Mover(LiteXModule):
    """Bytes of a drive command to words for the core: first skip bytes are dropped, then count bytes go, the rest is dropped."""
    def __init__(self, wide):
        self.sink   = sink   = stream.Endpoint([("data", 8)])
        self.source = source = stream.Endpoint([("data", 16)])
        self.go     = go     = Signal()
        self.length = Signal(32)                # Of the drive command
        self.skip   = Signal(9)
        self.count  = Signal(32)
        self.moved  = moved  = Signal(32)       # Bytes the core has got or will get for sure
        self.done   = Signal()                  # Every byte of the command has arrived

        # # #

        arrived, skipped, taken = Signal(32), Signal(9), Signal(32)
        half, low, last = Signal(), Signal(8), Signal()
        use = Signal()
        self.comb += [
            use.eq((skipped == self.skip) & (taken != self.count)),
            last.eq(taken + 1 == self.count),
            source.valid.eq(go & sink.valid & use & (~wide | half | last)),
            source.data.eq(Mux(half, low | (sink.data << 8), sink.data)),
            sink.ready.eq(go & (~use | source.ready | (wide & ~half & ~last))),
            self.done.eq(arrived == self.length),
        ]
        self.sync += If(~go,
            arrived.eq(0), skipped.eq(0), taken.eq(0), half.eq(0), moved.eq(0)
        ).Elif(sink.valid & sink.ready,
            arrived.eq(arrived + 1),
            If(skipped != self.skip,
                skipped.eq(skipped + 1)
            ).Elif(use,
                taken.eq(taken + 1),
                If(source.valid, half.eq(0), moved.eq(taken + 1)).Else(half.eq(1), low.eq(sink.data))
            )
        )


class Bus(LiteXModule):
    def __init__(self, pads, pause=8):
        """pause: clocks of the core from one word to the next. The ARM is slower, and hps_io counts on some room."""
        self.select = CSRStorage(fields=[
            CSRField("file", size=1, description="Words are for loading files (fp_enable)"),
            CSRField("io",   size=1, description="Words are commands (io_enable)"),
            CSRField("osd",  size=1, description="Words are for the on-screen display (io_osd)")])
        self.word   = CSRStorage(16, description="Writing it sends the word")
        self.state  = CSRStatus(fields=[
            CSRField("busy", size=1, description="The core has not answered the last word or select yet"),
            CSRField("wide", size=1, description="The core takes files with 16 bits per word")])
        self.answer = CSRStatus(16, description="What the core had to say to the last word")
        self.sink   = stream.Endpoint([("data", 16)])           # From the mover, in the clock of the CPU
        self.wide   = Signal()

        # # #

        self.cd_core = ClockDomain()
        self.comb += self.cd_core.clk.eq(pads.clk)
        self.specials += MultiReg(ResetSignal("sys"), self.cd_core.rst, "core", reset=1), MultiReg(pads.wide, self.wide)
        self.there = there = stream.ClockDomainCrossing([("data", 16), ("select", 3), ("strobe", 1), ("cpu", 1)],
                                                        cd_from="sys", cd_to="core", depth=8)
        self.back  = back  = stream.ClockDomainCrossing([("data", 16)], cd_from="core", cd_to="sys", depth=4)

        # The CPU has the way first. It sends nothing while the mover works anyway.
        send, strobe, busy = Signal(), Signal(), Signal()
        self.comb += [
            there.sink.select.eq(self.select.storage),
            there.sink.cpu.eq(send),
            there.sink.strobe.eq(strobe | ~send),
            there.sink.data.eq(Mux(send, self.word.storage, self.sink.data)),
            there.sink.valid.eq(send | self.sink.valid),
            self.sink.ready.eq(there.sink.ready & ~send),
            back.source.ready.eq(1),
            self.state.fields.busy.eq(busy),
            self.state.fields.wide.eq(self.wide),
        ]
        self.sync += [
            If(send & there.sink.ready, send.eq(0)),
            If(back.source.valid, busy.eq(0), self.answer.status.eq(back.source.data)),
            If(self.select.re | self.word.re, send.eq(1), busy.eq(1), strobe.eq(self.word.re)),
        ]

        # In the clock of the core. All outputs come from registers.
        fsm = ClockDomainsRenamer("core")(FSM(reset_state="WORD"))
        self.fsm = fsm
        wait, count, cpu = Signal(), Signal(max=pause), Signal()
        words = there.source
        fsm.act("WORD",
            NextValue(count, pause - 1),
            If(words.valid,
                words.ready.eq(1),
                NextValue(pads.select, words.select),
                NextValue(pads.strobe, words.strobe),
                If(words.strobe, NextValue(pads.dout, words.data)),
                NextValue(cpu, words.cpu),
                NextState("PAUSE")))
        fsm.act("PAUSE",
            NextValue(pads.strobe, 0),
            NextValue(wait, pads.wait),
            If(count != 0, NextValue(count, count - 1)
            ).Elif(~wait & (~cpu | back.sink.ready),
                back.sink.valid.eq(cpu),
                NextState("WORD")))
        self.comb += back.sink.data.eq(pads.din)
