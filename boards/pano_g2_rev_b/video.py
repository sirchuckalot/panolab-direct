# SPDX-License-Identifier: GPL-3.0-or-later
"""G2 Rev B DVI board-interface candidate; offline qualification only.

Board facts: owner-supplied panologic-g2-master archive, spinal/Pano.ucf,
ChrontelPads.scala and spinal/sw/dvi.c. DDR packing and 90-degree
forwarded clock agree with that board reference. Native LiteX stream
and SDR/DDR output primitives are used unchanged. The SP605 reference
(litex-boards 2ccda1274d9a00088af3407bc93f0c7dd4892981) uses the same
packing but BIOS-driven I2C and unshifted clock; do not copy those
board/CPU assumptions into G2. No physical use until init, reset,
electrical timing and device qualification are established.
"""
from migen import Cat, ClockDomain, ClockSignal, If, Signal, ClockDomainsRenamer
from litex.gen import LiteXModule
from litex.build.generic_platform import Pins, Subsignal, IOStandard, Misc
from litex.build.io import DDROutput, SDROutput
from litex.soc.cores.clock import S6PLL
from litex.soc.cores.video import video_data_layout, video_timings
from litex.soc.interconnect import stream

MODE = "800x600@60Hz"
PIXEL_HZ = int(video_timings[MODE]["pix_clk"])

def add_dvi_resources(platform):
    # Main DVI connector, not micro-HDMI. Common transmitter control bus.
    platform.add_extension([
        ("prp_dvi", 0,
            Subsignal("reset_n", Pins("C15")),
            Subsignal("clk_p", Pins("E14")),
            Subsignal("clk_n", Pins("F15")),
            Subsignal("vsync", Pins("C16")),
            Subsignal("hsync", Pins("F12")),
            Subsignal("de", Pins("F14")),
            Subsignal("d", Pins("D17 A14 A15 A16 A17 A18 D14 B14 B16 B18 E16 D15")),
            IOStandard("LVCMOS33"), Misc("SLEW=FAST"), Misc("DRIVE=24")),
        ("prp_dvi_i2c", 0,
            Subsignal("scl", Pins("E8")),
            Subsignal("sda", Pins("D9")),
            IOStandard("LVCMOS33")),
    ])

class G2DVIClock(LiteXModule):
    def __init__(self, ref, reset):
        self.cd_video = ClockDomain("video")
        self.cd_video90 = ClockDomain("video90")
        self.pll = pll = S6PLL(speedgrade=-2)
        self.locked = pll.locked
        self.comb += pll.reset.eq(reset)
        pll.register_clkin(ref, 125e6)
        pll.create_clkout(self.cd_video, PIXEL_HZ, margin=0, with_reset=False)
        # PLL LOCKED is an asynchronous status output. Use the same native
        # LiteX/Migen reset synchronizer explicitly, with a named net used
        # solely for the two asynchronous preset inputs.
        from migen.genlib.resetsync import AsyncResetSynchronizer
        self.async_reset=Signal(name="g2_video_async_reset")
        self.async_reset.attr.add("keep")
        self.comb += self.async_reset.eq(~pll.locked)
        self.specials += AsyncResetSynchronizer(self.cd_video,self.async_reset)
        pll.create_clkout(self.cd_video90, PIXEL_HZ, phase=90, margin=0,
                          with_reset=False)

class G2VideoWords(LiteXModule):
    """One aligned pipeline for data, DE and sync; native stream never stalls."""
    def __init__(self):
        self.sink = sink = stream.Endpoint(video_data_layout)
        self.word_a = Signal(12)
        self.word_b = Signal(12)
        self.de = Signal()
        self.hsync = Signal()
        self.vsync = Signal()
        self.comb += sink.ready.eq(1)
        self.sync += [
            self.de.eq(sink.valid & sink.de),
            self.hsync.eq(sink.valid & sink.hsync),
            self.vsync.eq(sink.valid & sink.vsync),
            If(sink.valid & sink.de,
                self.word_a.eq(Cat(sink.b, sink.g[:4])),
                self.word_b.eq(Cat(sink.g[4:], sink.r)),
            ).Else(self.word_a.eq(0), self.word_b.eq(0))
        ]

class G2DVIPHY(LiteXModule):
    """Board-owned native stream-to-CH7301 interface.

    Caller must implement verified transmitter initialization/reset sequencing;
    reset_n stays low until explicitly enabled by that independent path.
    """
    def __init__(self, pads):
        self.words = w = ClockDomainsRenamer("video")(G2VideoWords())
        self.sink = w.sink
        self.release_reset = Signal()
        self.comb += pads.reset_n.eq(self.release_reset)
        self.specials += [
            DDROutput(w.word_a, w.word_b, pads.d, ClockSignal("video")),
            SDROutput(w.de, pads.de, ClockSignal("video")),
            SDROutput(w.hsync, pads.hsync, ClockSignal("video")),
            SDROutput(w.vsync, pads.vsync, ClockSignal("video")),
            DDROutput(1, 0, pads.clk_p, ClockSignal("video90")),
            DDROutput(0, 1, pads.clk_n, ClockSignal("video90")),
        ]



# Low-frequency transmitter setup from the G2 reference dvi.c.
# IDF 0x98 adapts HSP/VSP to the native active-high 800x600 timing.
# CH7301C rev 2.1 register 1Fh bits 3 and 4. The
# existing reference writes both 0x75 and 0x76; the selected physical
# transmitter address must be verified, not inferred from the SP605.
CH7301_INIT_LOW = (
    (0x1c, 0x00), (0x1d, 0x40), (0x1f, 0x98), (0x21, 0x09),
    (0x33, 0x08), (0x34, 0x16), (0x36, 0x60),
    (0x48, 0x18), (0x49, 0xc0),
)

class G2CH7301Init(LiteXModule):
    """One bounded write sequence using LiteX's existing I2C bit engine.

    Explicit address is a qualification input, not a measured board fact.
    Caller owns reset release/settling and pad connection. No retries.
    Native engine does not implement SCL stretching; verify actual device
    compatibility before physical acceptance.
    """
    def __init__(self, address, sys_hz=125_000_000, bus_hz=100_000):
        from migen import Array, FSM, NextState, NextValue
        from litex.soc.cores.i2c import I2CMasterMachine
        if address not in (0x75, 0x76):
            raise ValueError("explicit reference transmitter address required")
        if (type(sys_hz) is not int or type(bus_hz) is not int
                or bus_hz <= 0 or bus_hz > 100_000 or sys_hz < 2*bus_hz
                or sys_hz % (2*bus_hz)):
            raise ValueError("exact standard-mode I2C divider required")
        divider=sys_hz//(2*bus_hz)-1
        if divider >= (1<<20):
            raise ValueError("I2C divider exceeds native clock width")
        self.begin=Signal()
        self.done=Signal()
        self.failed=Signal()
        self.engine=e=I2CMasterMachine(20)
        self.comb += e.cg.load.eq(divider)
        words=Array(x for reg,val in CH7301_INIT_LOW for x in (address<<1,reg,val))
        idx=Signal(max=len(words))
        byte=Signal(max=3)
        self.fsm=f=FSM(reset_state="WAIT")
        f.act("WAIT", If(self.begin,NextState("START")))
        f.act("START", e.start.eq(1),NextState("WAIT_START"))
        f.act("WAIT_START", If(e.idle,NextState("LOAD")))
        f.act("LOAD",NextValue(e.data,words[idx]),NextState("WRITE"))
        f.act("WRITE",e.write.eq(1),NextState("WAIT_WRITE"))
        f.act("WAIT_WRITE",
            If(e.idle,
                If(~e.ack,NextValue(self.failed,1),NextState("STOP"))
                .Elif(byte==2,NextState("STOP"))
                .Else(NextValue(byte,byte+1),NextValue(idx,idx+1),NextState("LOAD"))))
        f.act("STOP",e.stop.eq(1),NextState("WAIT_STOP"))
        f.act("WAIT_STOP",
            If(e.idle,
                If(self.failed,NextState("FAIL"))
                .Elif(idx==len(words)-1,NextState("DONE"))
                .Else(NextValue(idx,idx+1),NextValue(byte,0),NextState("START"))))
        f.act("DONE",self.done.eq(1))
        f.act("FAIL",NextState("FAIL"))


class G2DVIStartup(LiteXModule):
    """Offline candidate: board-owned, one-shot reset and I2C startup.

    Inputs are synchronized to sys by the pad/clock wrapper. The 1 ms
    hold/settle defaults are conservative engineering choices, not measured
    transmitter minima. No retry after a NACK, busy bus or loss of lock;
    a system reset starts a new qualification attempt.
    """
    def __init__(self, address, sys_hz=125_000_000, bus_hz=100_000,
                 hold_cycles=None, settle_cycles=None):
        from migen import FSM, NextState, NextValue, ResetInserter
        hold = sys_hz//1000 if hold_cycles is None else hold_cycles
        settle = sys_hz//1000 if settle_cycles is None else settle_cycles
        if min(hold,settle)<2:
            raise ValueError("invalid reset/settle delay")
        self.locked=Signal()
        self.scl_i=Signal(reset=1)
        self.sda_i=Signal(reset=1)
        self.scl_low=Signal()
        self.sda_low=Signal()
        self.reset_n=Signal()
        self.done=Signal()
        self.failed=Signal()
        self.init=i=ResetInserter()(G2CH7301Init(address,sys_hz,bus_hz))
        e=i.engine
        self.fsm=f=FSM(reset_state="HOLD")
        count=Signal(max=max(hold,settle))
        active=Signal()
        fail=Signal()
        # Follow the native I2CMaster pad behavior: change SDA only
        # after the sampled SCL matches the requested SCL state.
        # This avoids changing data before an actual falling SCL edge.
        drive_sda=Signal()
        self.sync += If(~active | ~self.locked,drive_sda.eq(0)).Elif(
            self.scl_i==e.scl_o,drive_sda.eq(~e.sda_o))
        self.comb += [
            i.reset.eq(~active | ~self.locked),
            e.sda_i.eq(self.sda_i),
            self.scl_low.eq(active & self.locked & ~e.scl_o),
            self.sda_low.eq(active & self.locked & drive_sda),
            self.failed.eq(fail),
        ]
        f.act("HOLD",
            If(~self.locked,NextValue(count,0))
            .Elif(count==hold-1,NextValue(count,0),NextState("SETTLE"))
            .Else(NextValue(count,count+1)))
        f.act("SETTLE",
            self.reset_n.eq(self.locked),
            If(~self.locked,NextValue(fail,1),NextState("FAIL"))
            .Elif(count==settle-1,
                If(self.scl_i & self.sda_i,NextState("START"))
                .Else(NextValue(fail,1),NextState("FAIL")))
            .Else(NextValue(count,count+1)))
        f.act("START",
            self.reset_n.eq(self.locked),active.eq(1),i.begin.eq(self.locked),
            If(self.locked,NextState("RUN"))
            .Else(NextValue(fail,1),NextState("FAIL")))
        f.act("RUN",
            self.reset_n.eq(self.locked),active.eq(1),
            If(~self.locked,NextValue(fail,1),NextState("FAIL"))
            # Wait for the native engine's STOP completion on NACK.
            .Elif(i.failed & e.idle & e.scl_o & e.sda_o,
                NextValue(fail,1),NextState("FAIL"))
            .Elif(i.done,NextState("DONE")))
        f.act("DONE",
            self.reset_n.eq(self.locked),self.done.eq(self.locked),
            If(~self.locked,NextValue(fail,1),NextState("FAIL")))
        f.act("FAIL",NextState("FAIL"))


class G2DVI(LiteXModule):
    """Reusable G2 physical video adapter with a native LiteX stream sink.

    Requires an explicit candidate address, shared sys domain and existing
    125 MHz reference. All artifacts remain non-deployable pending physical
    transmitter identity, pull-up/electrical checks and routed output timing.
    """
    def __init__(self, platform, ref, reset, address, sys_hz=125_000_000):
        from migen import TSTriple
        from migen.genlib.cdc import MultiReg
        add_dvi_resources(platform)
        self.clocks=c=G2DVIClock(ref,reset)
        platform.add_period_constraint(c.cd_video.clk,25.0)
        platform.add_period_constraint(c.cd_video90.clk,25.0)
        # A PLL loss-of-lock assertion is asynchronous by design; only
        # this preset net is excepted. Synchronized release and all normal
        # video/sys data paths retain their original clock requirements.
        platform.add_platform_command('NET "{async_reset}" TIG;',async_reset=c.async_reset)
        video_pads=platform.request("prp_dvi")
        add_dvi_reference_timing(platform,ref,video_pads)
        self.phy=p=G2DVIPHY(video_pads)
        self.sink=p.sink
        self.startup=s=G2DVIStartup(address,sys_hz)
        self.specials += MultiReg(c.locked,s.locked)
        self.comb += p.release_reset.eq(s.reset_n & ~reset)
        pads=platform.request("prp_dvi_i2c")
        for pin,drive,level in ((pads.scl,s.scl_low,s.scl_i),
                                (pads.sda,s.sda_low,s.sda_i)):
            t=TSTriple()
            self.specials += t.get_tristate(pin)
            self.specials += MultiReg(t.i,level,reset=1)
            self.comb += [t.o.eq(0),t.oe.eq(drive & ~reset)]
        self.done=s.done
        self.failed=s.failed


def add_dvi_reference_timing(platform, ref, pads):
    """Provisional board-owned, source-synchronous report views.

    UG612 DDR source-synchronous OFFSET OUT REFERENCE_PIN. ISE reports
    17 C0-aligned output endpoints using the input rising-edge view. Its
    input FALLING view has zero paths for the multiplied PLL clocks;
    do not confuse that with the forwarded DDR falling edge. Verify both
    ODDR clock pins and mapped inversion separately.
    This is report-only, not a numerical external timing waiver or
    proof of CH7301C 0.5 ns setup/hold at the physical receiver.
    """
    for i in range(12):
        platform.add_platform_command(
            'NET "{data}('+str(i)+')" TNM = "prp_dvi_ddr_outputs";',data=pads.d)
    for pin in (pads.hsync,pads.vsync,pads.de,pads.clk_p,pads.clk_n):
        platform.add_platform_command(
            'NET "{pin}" TNM = "prp_dvi_ddr_outputs";',pin=pin)
    platform.add_platform_command(
        'TIMEGRP "prp_dvi_ddr_outputs" OFFSET = OUT AFTER "{ref}" REFERENCE_PIN "{clk}" RISING;',
        ref=ref,clk=pads.clk_p)

def constrain_terminal_gray_cdc(platform, cdc):
    """Bound only native terminal FIFO Gray-pointer synchronizer inputs.

    The 125 MHz system and 40 MHz video domains use a native asynchronous
    FIFO. Related PLL edge analysis otherwise imposes a 1 ns setup
    relationship on the first synchronizer stage, not a synchronous
    transfer. Use explicit datapath bounds (half the fast period) on
    both nine-bit pointer groups; retain all second-stage and ordinary
    synchronous timing. Verify mapped endpoints and coverage in TRACE.
    No change to native pointer/FIFO logic or other PMC crossings.
    """
    from migen.genlib.cdc import MultiReg, MultiRegImpl
    wrappers=[m for _,m in cdc._submodules if isinstance(m,stream.AsyncFIFO)]
    if len(wrappers)!=1:
        raise ValueError("unexpected native terminal CDC wrapper")
    fifo=wrappers[0].fifo
    regs=[s for s in fifo._fragment.specials if isinstance(s,MultiReg)]
    if len(regs)!=2 or {s.odomain for s in regs}!={"read","write"}:
        raise ValueError("unexpected native terminal FIFO pointer synchronizers")
    for mr in sorted(regs,key=lambda x:x.odomain):
        if mr.n!=2 or len(mr.i)!=9 or len(mr.o)!=9:
            raise ValueError("unexpected native terminal pointer width/stages")
        direction="sys_video" if mr.odomain=="read" else "video_sys"
        src="prp_gray_"+direction+"_src"
        dst="prp_gray_"+direction+"_first"
        mr.i.name_override=src
        mr.i.attr.add("keep")
        impl=MultiRegImpl(mr.i,mr.o,mr.odomain,mr.n,mr.reset)
        for n,reg in enumerate(impl.regs):
            reg.name_override=dst if n==0 else "prp_gray_"+direction+"_second"
            reg.attr.update({"keep","async_reg","no_shreg_extract","no_retiming"})
        fifo._fragment.specials.remove(mr)
        fifo.submodules += impl
        platform.add_platform_command('INST "'+src+'_*" TNM = "'+src+'";')
        platform.add_platform_command('INST "'+dst+'_*" TNM = "'+dst+'";')
        platform.add_platform_command('TIMESPEC "TS_prp_gray_'+direction+'" = FROM "'+src+'" TO "'+dst+'" 4 ns DATAPATHONLY;')
