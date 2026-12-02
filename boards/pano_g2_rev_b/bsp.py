"""Physical Pano G2 Rev B board-specific clock/reset and button CSR adaptation.

Uses the exact selected upstream LiteX-Boards Rev B platform. Bench qualification pending.
"""
from migen import ClockDomain, Signal, If
from migen.genlib.cdc import MultiReg
from litex.gen import LiteXModule
from litex.soc.cores.clock import S6PLL
from litex.soc.interconnect.csr import AutoCSR, CSRStatus

SYS_CLK = 50_000_000
FLASH_BYTES = 16 * 1024 * 1024

class RescueClock(LiteXModule):
    """G2 PHY clock/PLL from official platform, but *not* button-held reset.

    The upstream target resets PLL whenever the Pano button is held. That
    works as reset for generic applications but prevents Rescue from
    observing a button held while power is applied. Use dedicated board
    reset input here. Real PHY startup/clock sequencing needs bench proof.
    """
    def __init__(self, platform, clk_freq, *, legacy_pll_false_path=True):
        self.rst = Signal()
        self.cd_sys = ClockDomain()
        self.pll = pll = S6PLL(speedgrade=-2)
        reset_n = platform.request("rst_n")
        self.comb += pll.reset.eq(~reset_n | self.rst)
        pll.register_clkin(platform.request("clk125"), 125e6)
        pll.create_clkout(self.cd_sys, clk_freq)
        if legacy_pll_false_path:
            platform.add_false_path_constraints(self.cd_sys.clk, pll.clkin)


class RescueButton(LiteXModule, AutoCSR):
    """Synchronize and latch a held recovery button after PLL reset.

    The software may read held_latched before deciding to boot an app.
    This circuit does not reconfigure an FPGA or provide auth by itself.
    """
    def __init__(self, button_n, sample_cycles=50_000):
        if sample_cycles <= 1:
            raise ValueError("sample_cycles must be > 1")
        synced = Signal(reset=1)
        self.specials += MultiReg(button_n, synced)
        count = Signal(max=sample_cycles + 1)
        low_count = Signal(max=sample_cycles + 1)
        held = Signal(reset=0)
        done = Signal(reset=0)
        # Require sustained active-low assertion, not just one sampled glitch.
        self.sync += If(~done,
            If(~synced,
                If(low_count < sample_cycles, low_count.eq(low_count + 1))
            ).Else(low_count.eq(0)),
            If(count == sample_cycles - 1,
                done.eq(1),
                held.eq(low_count >= (sample_cycles // 2)),
            ).Else(count.eq(count + 1))
        )
        self.held_latched = CSRStatus(1, description="Recovery button was held at startup sampling.")
        self.sampled = CSRStatus(1, description="Recovery button startup sample has completed.")
        self.comb += [
            self.held_latched.status.eq(held),
            self.sampled.status.eq(done),
        ]


class Spartan6ICAP(LiteXModule):
    """One-shot board-qualified MultiBoot writer for XC6SLX150-2.

    Architecture adapted from LiteX soc/cores/icap.py,
    afed66238638fac1d1e13c3edd6568cdccea5356.
    Copyright (c) 2019-2023 Florent Kermarrec <florent@enjoy-digital.fr>
    Upstream template: BSD-2-Clause (retained snapshot LICENSE).
    PanoLab adaptation: GPL-3.0-or-later.
    UG380 v2.5 table 4-2, table 7-1: 16-bit ICAP, GENERAL1-4, IPROG.
    No generic read/write or runtime flash address interface.
    """
    def __init__(self, slot_addresses, spi_read_opcode, sys_clk_freq,
                 *, simulation=False):
        from migen import Cat, Case, Constant, FSM, Instance, NextState, NextValue
        if (not isinstance(slot_addresses, dict) or 0 not in slot_addresses or
            any(type(k) is not int or not 0 <= k < 2**32 or
                type(v) is not int or not 0 <= v < FLASH_BYTES
                for k,v in slot_addresses.items()) or
            len(set(slot_addresses.values())) != len(slot_addresses)):
            raise ValueError("unique qualified slots/24-bit addresses including recovery required")
        if type(spi_read_opcode) is not int or spi_read_opcode not in (0x0b,0x3b,0x6b):
            raise ValueError("explicit supported SPI read opcode required")
        if type(sys_clk_freq) is not int or not 0 < sys_clk_freq <= 16*35_000_000:
            raise ValueError("ICAP clock outside XC6SLX150 limit")
        self.request = Signal()
        self.slot = Signal(32)
        self.ready = Signal()
        self.done = Signal()
        self.clock = Signal(name="pmc_icap_clk")
        self.ce = Signal(reset=1)
        self.word = Signal(16, reset=0xffff)
        self.wire_data = Signal(16)
        self.comb += self.wire_data.eq(Cat(*[self.word[8*i:8*(i+1)][::-1]
                                             for i in range(2)]))
        # Same divide-by-16 principle as LiteX. Keep the sequencer in sys;
        # register data and CE at the falling phase, eight sys clocks before
        # the ICAP rising edge. No asynchronous multi-bit command crossing.
        phase = Signal(4)
        self.sync += phase.eq(phase+1)
        if simulation:
            self.comb += self.clock.eq(phase[-1])
        else:
            self.specials += Instance("BUFG", i_I=phase[-1], o_O=self.clock)
        selected = Signal(24)
        allowed = Signal()
        self.comb += Case(self.slot, {
            k: [selected.eq(v), allowed.eq(1)]
            for k,v in slot_addresses.items()})
        destination = Signal(24)
        # LiteX-style bounded word-index FSM; UG380's 16-bit Type 1 packet
        # headers and IPROG differ from the 7-series constants.
        fallback = slot_addresses[0]
        words = [0xffff, 0xaa99, 0x5566,
                 0x3261, destination[:16],
                 0x3281, Cat(destination[16:24], Constant(spi_read_opcode, 8)),
                 0x32a1, fallback & 0xffff,
                 0x32c1, (spi_read_opcode << 8) | (fallback >> 16),
                 0x30a1, 0x000e, 0x2000]
        count = Signal(max=len(words)+1)
        self.fsm = fsm = FSM(reset_state="WAIT")
        fsm.act("WAIT",
            self.ready.eq(1),
            If(self.request & allowed,
                NextValue(destination, selected),
                NextValue(count, 0),
                NextState("WRITE")))
        fsm.act("WRITE",
            If(phase == 15,
                If(count == len(words),
                    NextValue(self.ce, 1),
                    NextState("DONE")
                ).Else(
                    NextValue(self.ce, 0),
                    Case(count, {i: NextValue(self.word, w) for i,w in enumerate(words)}),
                    NextValue(count, count+1))))
        # IPROG normally destroys this fabric. Never automatically retry or
        # accept another request if configuration did not restart.
        fsm.act("DONE", self.done.eq(1))
        if not simulation:
            self.specials += Instance("ICAP_SPARTAN6", i_CLK=self.clock,
                i_CE=self.ce, i_WRITE=0, i_I=self.wire_data,
                o_BUSY=Signal(), o_O=Signal(16))

    def add_timing_constraints(self, platform, sys_clk_freq):
        # This is a derived clock, not an asynchronous domain. Do not TIG
        # the command/data paths; routed timing remains a separate gate.
        platform.add_period_constraint(self.clock, 16*1e9/sys_clk_freq)
