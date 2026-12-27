"""Physical Pano G2 Rev B board-specific clock/reset and button CSR adaptation.

Uses the exact selected upstream LiteX-Boards Rev B platform. Bench qualification pending.
"""
from migen import ClockDomain, Instance, Signal, If
from migen.genlib.cdc import MultiReg
from migen.genlib.resetsync import AsyncResetSynchronizer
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
        pll.create_clkout(self.cd_sys, clk_freq, with_reset=legacy_pll_false_path)
        if not legacy_pll_false_path:
            # The same reset LiteX makes, with its input under a name. The clock's lock presets two registers that
            # exist to take it at any moment, so no clock edge applies to it. ISE would time it through the PLL.
            self.async_reset = Signal(name_override="g2_sys_async_reset")
            self.comb += self.async_reset.eq(~pll.locked)
            self.specials += AsyncResetSynchronizer(self.cd_sys, self.async_reset)
            self.async_reset.attr.add("keep")
            platform.add_platform_command('NET "{reset}" TIG;', reset=self.async_reset)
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


def add_g2_reference_rx_timing(platform, clocks, pads):
    """What the network chip delivers at the ten receive pins: data steady 2.5 ns before its clock edge to 0.5 after.

    That is GMII's rule for the sending chip, and what Tom Verbeure's G2 design uses. GMII's 2 and 0 ns at the
    receiver cannot be met by a Spartan-6 at gigabit speed. Xilinx says so for its own Ethernet core (DS818, DS297)
    and asks for board margin and a fitting IODELAY setting instead. The history of the older 2 ns limit:


    Pano Blocks 09921e09fc7bdf52e131e031690d45629e3e0ce0,
    cores/g2/ethernet_mac/eth_g2.ucf: OFFSET IN 2 ns VALID 2 ns
    BEFORE mii_rx_clk_i RISING. Tom Verbeure's spinal/Pano.ucf
    uses 2.5 ns VALID 3 ns. Retain the former exact window;
    it requires the shorter setup delay but does not prove hold margin
    beyond the sampling edge. These are reference design assumptions,
    not an 88E1119R AC specification or measured board skew.
    """
    for i in range(8):
        platform.add_platform_command(
            'NET "{data}('+str(i)+')" TNM = "pmc_g2_rx_inputs";',
            data=pads.rx_data)
    for pin in (pads.rx_dv, pads.rx_er):
        platform.add_platform_command(
            'NET "{pin}" TNM = "pmc_g2_rx_inputs";', pin=pin)
    platform.add_platform_command(
        'TIMEGRP "pmc_g2_rx_inputs" OFFSET = IN 2.5 ns VALID 3 ns BEFORE "{rx}" RISING;',
        rx=clocks.rx)


def add_g2_reference_tx_timing(platform, clocks, pads):
    """Provisional historical MII output limit and GMII skew report.

    Pano Blocks includes GTX in its output timing group. The first
    separate-offset trial omitted it: TRACE Timing:3379 ignored
    REFERENCE_PIN and reported only data-to-data skew, and analyzed
    zero MII paths. Split MII active pins from the extra GMII lanes
    and explicitly include GTX in the GMII group. This does not prove
    clock propagation through the native mux; verify the actual report.
    TX_ER is constant zero in the native implementation.
    """
    # TRACE measured 5.257..6.757 ns data lag relative to GTX;
    # the worst fabric output route alone is 8.508 ns. Request
    # native output register packing (UG625 IOB HDL attribute).
    # No extra pipeline stage or output phase change. Verify MAP/PAR
    # actually honored the request and inspect both clock/data delays.
    pads.tx_data.attr.add(("iob","true"))
    pads.tx_en.attr.add(("iob","true"))
    for i in range(8):
        group = "pmc_g2_mii_outputs" if i < 4 else "pmc_g2_gmii_upper"
        platform.add_platform_command(
            'NET "{data}('+str(i)+')" TNM = "'+group+'";', data=pads.tx_data)
    platform.add_platform_command(
        'NET "{en}" TNM = "pmc_g2_mii_outputs";', en=pads.tx_en)
    platform.add_platform_command(
        'NET "{gtx}" TNM = "pmc_g2_gtx_ref";', gtx=clocks.gtx)
    platform.add_platform_command(
        'TIMEGRP "pmc_g2_gmii_outputs" = "pmc_g2_mii_outputs" "pmc_g2_gmii_upper" "pmc_g2_gtx_ref";')
    platform.add_platform_command(
        'TIMEGRP "pmc_g2_mii_outputs" OFFSET = OUT 25 ns AFTER "{tx}" RISING;', tx=clocks.tx)
    platform.add_platform_command(
        'TIMEGRP "pmc_g2_gmii_outputs" OFFSET = OUT AFTER "{rx}" REFERENCE_PIN "{gtx}" RISING;',
        rx=clocks.rx, gtx=clocks.gtx)


class PanoG2ReceiveCapture(LiteXModule):
    """The ten GMII receive pins, caught as Xilinx does it on Spartan-6 (gmii_if of the Tri-Mode Ethernet MAC, UG138):

        clock pin -> BUFIO2 -> IOCLK  -> the flip-flops in the pins
                            -> DIVCLK -> LiteEth's BUFG -> the rest of the receiver
        data pin  -> IODELAY2, fixed -> flip-flop in the pin

    No routed wire takes part, so the timing at the pins does not depend on the rest of the design.
    Simulations leave clocks out and get the same flip-flops without the Xilinx parts.
    """
    # IODELAY2 steps, set for this chip and board as Xilinx asks. With 10, ISE found the pins to need 0.954 ns
    # before the clock edge and 0.742 after it. The network chip delivers 2.5 and 0.5, so the data has to come later.
    DELAY = 32

    def __init__(self, pads, clocks=None):
        from types import SimpleNamespace
        self.pads = SimpleNamespace(**{entry[0]:getattr(pads,entry[0])
                                       for entry in pads.layout})
        if clocks is not None:
            divided = Signal()
            self.cd_eth_rx_io = ClockDomain(reset_less=True)
            self.specials += [
                Instance("BUFIO2", p_DIVIDE=1, p_DIVIDE_BYPASS="TRUE",
                    i_I=clocks.rx, o_IOCLK=self.cd_eth_rx_io.clk, o_DIVCLK=divided, o_SERDESSTROBE=Signal())]
            # ISE adds the pin's own input buffer. One added here collides with the period constraint on the pin.
            self.clocks = clocks
            self.divided = divided
        for name in ("rx_data", "rx_dv", "rx_er"):
            pin = getattr(pads,name)
            captured = Signal.like(pin, name="capture_"+name, reset_less=True)
            captured.attr.update({("iob","true"), "no_shreg_extract"})
            setattr(self.pads,name,captured)
            if clocks is None:
                self.sync.eth_rx += captured.eq(pin)
                continue
            delayed = Signal(len(pin))
            for i in range(len(pin)):
                buffered = Signal()
                self.specials += [
                    Instance("IBUF", i_I=pin[i], o_O=buffered),
                    Instance("IODELAY2", p_IDELAY_TYPE="FIXED", p_IDELAY_VALUE=self.DELAY, p_DELAY_SRC="IDATAIN",
                        i_IDATAIN=buffered, o_DATAOUT=delayed[i], i_T=1, i_ODATAIN=0, i_CAL=0, i_CE=0, i_CLK=0,
                        i_INC=0, i_IOCLK0=0, i_IOCLK1=0, i_RST=0)]
            self.sync.eth_rx_io += captured.eq(delayed)

    def drive(self, phy):
        """Feed LiteEth's receive BUFG from the BUFIO2. DIVCLK reaches clock parts only, so nothing else gets it."""
        found = [item for x in phy.crg._fragment.specials if isinstance(x, Instance) and x.of == "BUFG"
                 for item in x.items if isinstance(item, Instance.Input) and item.expr is self.clocks.rx]
        if len(found) != 1:
            raise ValueError("expected exactly one native receive clock buffer")
        found[0].expr = self.divided


class PanoG2ReceiveError(LiteXModule):
    """Preserve the physical RX_ER indication at the native PHY boundary.

    The native GMII/MII receiver registers/converts data but does not
    propagate RX_ER. Hold each frame's error through its final native
    beat; the Ethernet inter-frame gap exceeds the receiver pipeline.
    The native PHY still owns framing, data conversion and clocking.
    """
    def __init__(self, phy, pads):
        from litex.soc.interconnect import stream
        from liteeth.common import eth_phy_description
        if phy.dw != 8:
            raise ValueError("expected native GMII/MII byte stream")
        self.dw = phy.dw
        self.sink = phy.sink
        self.source = stream.Endpoint(eth_phy_description(phy.dw))
        for name in ("tx_clk_freq", "rx_clk_freq", "tx_gap_cycles",
                     "with_preamble_crc", "with_padding",
                     "integrated_ifg_inserter", "with_store_and_forward"):
            if hasattr(phy, name):
                setattr(self, name, getattr(phy, name))
        was_dv = Signal()
        frame_error = Signal()
        self.sync.eth_rx += [
            was_dv.eq(pads.rx_dv),
            If(pads.rx_dv,
                If(~was_dv, frame_error.eq(pads.rx_er))
                .Elif(pads.rx_er, frame_error.eq(1))),
        ]
        self.comb += [
            phy.source.connect(self.source, omit={"error", "last"}),
            self.source.error.eq(phy.source.error | frame_error),
            # Native MII converter can carry an idle last flag into the
            # first byte. A real end-of-frame requires sampled DV low.
            self.source.last.eq(phy.source.last & ~was_dv),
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
        if type(sys_clk_freq) is not int or not 0 < sys_clk_freq <= 16*12_000_000:
            raise ValueError("ICAP clock outside conservative G2 12 MHz vendor timing bound")
        self.request = Signal()
        self.slot = Signal(32)
        self.ready = Signal()
        self.done = Signal()
        # Stable board-level names are part of the routed timing checker contract.
        self.clock = Signal(name_override="spartan6icap_pmc_icap_clk")
        self.ce = Signal(reset=1, name_override="spartan6icap_ce")
        self.word = Signal(16, reset=0xffff, name_override="spartan6icap_word")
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
        # The sequencer works one clock ahead. Registers that only feed the ICAP take over its result, at the
        # same moment as before: eight sys clocks ahead of the ICAP edge.
        ce, word, finished = Signal(reset=1), Signal(16, reset=0xffff), Signal()
        self.sync += [self.ce.eq(ce), self.word.eq(word), self.done.eq(finished)]
        self.fsm = fsm = FSM(reset_state="WAIT")
        fsm.act("WAIT",
            self.ready.eq(1),
            If(self.request & allowed,
                NextValue(destination, selected),
                NextValue(count, 0),
                NextState("WRITE")))
        fsm.act("WRITE",
            If(phase == 14,
                If(count == len(words),
                    NextValue(ce, 1),
                    NextState("DONE")
                ).Else(
                    NextValue(ce, 0),
                    Case(count, {i: NextValue(word, w) for i,w in enumerate(words)}),
                    NextValue(count, count+1))))
        # IPROG normally destroys this fabric. Never automatically retry or
        # accept another request if configuration did not restart.
        fsm.act("DONE", finished.eq(1))
        if not simulation:
            self.specials += Instance("ICAP_SPARTAN6", i_CLK=self.clock,
                i_CE=self.ce, i_WRITE=0, i_I=self.wire_data,
                o_BUSY=Signal(), o_O=Signal(16))

    def add_timing_constraints(self, platform, sys_clk_freq):
        # This is a derived clock, not an asynchronous domain. Do not TIG
        # the command/data paths; routed timing remains a separate gate.
        platform.add_period_constraint(self.clock, 16*1e9/sys_clk_freq)
        # Xilinx DS586 v5.01a (2011-06-22), pp. 4/15: LX100/LX150
        # ICAP <=12 MHz; TRACE does not treat ICAP inputs as synchronous.
        # Adopt its 2 ns NET MAXDELAY route budget on every changing
        # input. WRITE is tied low, not a timed fabric signal.
        # This constrains routing, not intrinsic setup/hold or C-to-Q.
        # The sequencer registers data/CE eight sys cycles before sampling.
        self.word.attr.update({"keep", "no_shreg_extract"})
        self.ce.attr.update({"keep", "no_shreg_extract"})
        for i in range(16):
            platform.add_platform_command(
                'NET "{word}('+str(i)+')" MAXDELAY = 2 ns;', word=self.word)
        platform.add_platform_command(
            'NET "{ce}" MAXDELAY = 2 ns;', ce=self.ce)
        # R5 placement trial: TRACE shows the ICAP data FFs placed at
        # X100..102/Y74..75 and CE at X85/Y91, 6..8 ns from ICAP.
        # Project Combine Spartan-6 interconnect identifies ICAP in
        # CNR_SE; LX150 has a 128-column by 192-row nominal slice grid
        # (Bouillaguet et al., SAC 2013, extended version, section 2.4).
        # Constrain only the launch logic in a small southeast slice range.
        # This proposed range must be confirmed by NGDBuild/MAP/TRACE;
        # it is not evidence of existing placement or timing closure.
        # UG625 AREA_GROUP/RANGE, no exclusion of unrelated logic.
        platform.add_platform_command(
            'INST "{word}*" AREA_GROUP = "pmc_icap_launch";', word=self.word)
        platform.add_platform_command(
            'INST "{ce}*" AREA_GROUP = "pmc_icap_launch";', ce=self.ce)
        platform.add_platform_command(
            'AREA_GROUP "pmc_icap_launch" RANGE = SLICE_X120Y2:SLICE_X127Y15;')




def attach_g2_management(top, platform, *, freq, management_mac, board_id,
                         image_id, image_slot, qualified_slots,
                         application_mac=None, slots=None, spi_read_opcode=None,
                         app_bus=None, app_base=None, app_size=None):
    """Common G2 Rev B/ISE management attachment, not a separate PMC.

    Keep top-level module names stable for generated placement constraints.
    The caller provides explicit image/device identity and optional verified
    slot mapping; absent mapping inhibits reconfiguration. Synthetic fixture
    authorization and deployability remain the project's responsibility.
    This integration selects the established board timing solution before
    every application's first elaboration.
    """
    from liteeth.phy import LiteEthPHY
    from shared.pmc.core import PanoLabManagementCore
    if platform.device != "xc6slx150-2-fgg484" or freq not in (125_000_000, 62_500_000):
        raise ValueError("G2 Rev B management baseline requires LX150 -2 and 125 or 62.5 MHz")
    if (slots is None) != (spi_read_opcode is None):
        raise ValueError("slot map and read opcode must be supplied together")
    # PLL input and output are related clocks. Do not inherit Rescue's
    # legacy TIG on the synthesized-away clkin alias.
    top.crg = RescueClock(platform, freq, legacy_pll_false_path=False)
    platform.add_period_constraint(platform.lookup_request("clk125"), 8.0)
    clocks = platform.request("eth_clocks")
    eth_pads = platform.request("eth")
    top.rx_capture = PanoG2ReceiveCapture(eth_pads, clocks)
    top.phy = LiteEthPHY(top.rx_capture.clocks, top.rx_capture.pads, clk_freq=freq,
                         with_hw_init_reset=False)
    top.rx_capture.drive(top.phy)
    # Rev B physical GMII correction: forward GTX half a cycle from the
    # native data launch edge. In MII both DDR inputs remain high; internal
    # PHY clocks, native MAC logic and the pinned upstream source are unchanged.
    # See the BSP README for physical A/B evidence and qualification limits.
    from litex.build.io import DDROutput
    ddr = [x for x in top.phy.crg._fragment.specials
           if isinstance(x, DDROutput) and x.o is clocks.gtx]
    if len(ddr) != 1:
        raise ValueError("expected exactly one native forwarded GTX output")
    ddr[0].i1, ddr[0].i2 = ddr[0].i2, ddr[0].i1
    top.phy_receive = PanoG2ReceiveError(top.phy, top.rx_capture.pads)
    # Physical input clocks; routed reference analysis is documented in README.
    platform.add_period_constraint(clocks.rx, 8.0)
    platform.add_period_constraint(clocks.tx, 40.0)
    add_g2_reference_rx_timing(platform, clocks, eth_pads)
    add_g2_reference_tx_timing(platform, clocks, eth_pads)
    # The native GMII/MII mux may select the 125 MHz RX clock. Constrain
    # its generated TX domain at the fastest real mode, not just the
    # 25 MHz MII input pad. No false-path waiver or clock reduction.
    platform.add_period_constraint(top.phy.crg.cd_eth_tx.clk, 8.0)
    top.pmc = PanoLabManagementCore(top.phy_receive, freq, management_mac,
        board_id, image_id, image_slot,
        qualified_slots,
        application_mac=application_mac, app_bus=app_bus,
        app_base=app_base, app_size=app_size)
    if slots is not None:
        if set(slots) != set(qualified_slots):
            raise ValueError("fixture slot map differs from PMC allowlist")
        top.icap = Spartan6ICAP(slots, spi_read_opcode, freq)
        top.icap.add_timing_constraints(platform, freq)
        top.comb += [
            top.icap.request.eq(top.pmc.reconfigure_request),
            top.icap.slot.eq(top.pmc.reconfigure_slot),
            top.pmc.reconfigure_ready.eq(top.icap.ready)]
    else:
        top.comb += top.pmc.reconfigure_ready.eq(0)
