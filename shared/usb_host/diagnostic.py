# SPDX-License-Identifier: GPL-3.0-or-later
"""One outstanding ULPI register transaction, classic Wishbone control."""
from migen import Cat, ClockDomain, ClockSignal, If, Mux, ResetSignal, Signal
from migen.genlib.cdc import MultiReg
from migen.genlib.resetsync import AsyncResetSynchronizer
from litex.gen import LiteXModule
from litex.soc.interconnect import wishbone
from shared.usb_host.core import RegisterSlice


class Diagnostic(LiteXModule):
    SIZE = 16

    def __init__(self, timeout=125000, *, split_pads=False):
        if not 2 <= timeout <= 125000:
            raise ValueError("invalid sys deadline")
        self.cd_ulpi = ClockDomain("ulpi")
        self.slice = link = RegisterSlice(split_pads=split_pads)
        self.bus = b = wishbone.Interface(data_width=32, adr_width=30, addressing="word")
        self.healthy, self.guard_ready = Signal(), Signal()
        self.guard_fault, self.peer_reset = Signal(), Signal()
        self.restart, self.safe_reset = Signal(), Signal()
        self.ready, self.busy, self.fault = ready, busy, fault = Signal(), Signal(), Signal()

        # Catch an independent reset even without a single CLKOUT edge.
        self.cd_catch = ClockDomain("catch")
        self.comb += self.cd_catch.clk.eq(ClockSignal())
        self.specials += AsyncResetSynchronizer(self.cd_catch, self.peer_reset)
        reset = ResetSignal()
        bad = self.guard_fault | self.cd_catch.rst | ~self.healthy | ~self.guard_ready
        self.comb += self.safe_reset.eq(reset | bad | fault | self.restart)
        ulpi_clear = self.safe_reset
        if split_pads:
            # Factor the low-urgency terms away from the final async LUT.
            # Keep its output separate from sys-side safe_reset consumers.
            self.reset_hold = Signal(name="usb_reset_hold")
            self.reset_hold.attr.add("keep")
            self.comb += self.reset_hold.eq(reset | ~self.guard_ready | fault | self.restart)
            self.pad_clear = ulpi_clear = Signal(name="usb_pad_clear")
        self.specials += AsyncResetSynchronizer(self.cd_ulpi, ulpi_clear)

        command, request = Signal(15, reset_less=True), Signal()
        response, done = Signal(9, reset_less=True), Signal()
        incoming, req = Signal(15), Signal()
        returned, ack = Signal(9), Signal()
        self.specials += [
            MultiReg(command, incoming, "ulpi"), MultiReg(request, req, "ulpi", n=3),
            MultiReg(response, returned), MultiReg(done, ack, n=3),
        ]
        # MultiReg pipelines are reset-less. Drain stale request samples
        # under inhibition before announcing a new generation.
        warm = Signal(4)
        online = Signal()
        active = Signal()
        self.sync.ulpi += [
            warm.eq(Cat(1, warm[:3])),
            If(link.valid & link.ready, active.eq(1)),
            If(link.rsp_valid & link.rsp_ready,
                response.eq(Cat(link.rdata, link.error)), done.eq(1), active.eq(0)
            ).Elif(~req, done.eq(0))
        ]
        live = warm[3] & ~self.cd_ulpi.rst
        self.specials += MultiReg(live, online, n=3)
        self.comb += [
            Cat(link.addr, link.write, link.wdata).eq(incoming),
            link.valid.eq(live & req & ~active & ~done),
            link.rsp_ready.eq(live & active),
        ]
        # Mask the entire return pipeline after reset. A stopped peer
        # holds its reset asserted until it gets release edges.
        settle = Signal(5)
        self.sync += If(self.safe_reset, settle.eq(0)).Else(
            settle.eq(Cat(1, settle[:4])))
        armed = settle[4] & online & ~self.safe_reset
        valid, error, uncertain = Signal(), Signal(), Signal()
        data = Signal(8)
        self.comb += ready.eq(armed & ~busy & ~valid & ~ack)

        access = b.cyc & b.stb
        held = Signal(reset_less=True)
        self.sync += held.eq(access)
        first = access & ~held & ~reset
        word = b.dat_w
        addr, write = word[:6], word[6]
        legal = (word[15:] == 0) & (write | (word[7:15] == 0)) & (
            (addr == 0x16) | (~write & (addr < 4)))
        launch = b.we & (b.adr == 0) & legal & ready
        control = b.we & (b.adr == 3)
        clear = control & (word == 1) & valid
        restart = control & (word == 2) & ~busy
        status = ~b.we & (b.adr == 1)
        result = ~b.we & (b.adr == 2)
        framing = (b.sel == 15) & (b.cti == 0) & (b.bte == 0)
        ok = framing & (launch | clear | restart | status | result)
        # Decode each accepted write directly. Keep the shared read/ACK
        # tree off the command, clear and restart register enables.
        accepted = first & framing
        self.comb += [
            b.ack.eq(first & ok), b.err.eq(first & ~ok),
            b.dat_r.eq(Mux(status, Cat(ready, busy, fault),
                           Mux(result & valid, Cat(data, valid, error, uncertain), 0))),
        ]
        self.sync += self.restart.eq(accepted & restart)

        # Keep write exposure across sys reset until software consumes
        # the result. Even a lost completion must not invite a retry.
        exposed = Signal(reset_less=True)
        timer = Signal(max=timeout)
        # Predecode the final busy cycle. Failure still wins over a
        # simultaneous completion on edge timeout (125000 at 125 MHz).
        final_cycle = Signal()
        self.sync += final_cycle.eq(busy & (timer == timeout - 2))
        failed = reset | bad | final_cycle | (request & ack & returned[8])
        self.sync += [
            If((accepted & restart) | self.restart, fault.eq(0)
            ).Elif(self.guard_fault | (settle[4] & bad), fault.eq(1)),
            If(accepted & clear,
                valid.eq(0), error.eq(0), uncertain.eq(0), data.eq(0), exposed.eq(0)
            ).Elif(accepted & launch,
                command.eq(word[:15]), request.eq(1), busy.eq(1),
                exposed.eq(write), timer.eq(0)
            ).Elif(busy,
                timer.eq(timer + 1),
                If(failed,
                    busy.eq(0), request.eq(0), fault.eq(1), valid.eq(1),
                    data.eq(0), error.eq(1), uncertain.eq(exposed)
                ).Elif(request & ack,
                    request.eq(0), data.eq(Mux(exposed, 0, returned[:8]))
                ).Elif(~request & ~ack,
                    busy.eq(0), valid.eq(1), exposed.eq(0)
                )
            ).Elif(exposed & ~valid,
                fault.eq(1), valid.eq(1), error.eq(1), uncertain.eq(1)
            )
        ]
