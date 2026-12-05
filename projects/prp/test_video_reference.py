# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from migen import Module, Signal
from migen.sim import run_simulation
from litex.soc.cores.video import VideoTimingGenerator, ColorBarsPattern
from boards.pano_g2_rev_b.video import G2DVIClock, G2VideoWords, MODE, PIXEL_HZ

class VideoReferenceTests(unittest.TestCase):
    def test_exact_pll_frequency_and_phase(self):
        c=G2DVIClock(Signal(), Signal())
        p=c.pll.compute_config()
        self.assertEqual(PIXEL_HZ, 40_000_000)
        self.assertEqual(p["clkout0_freq"], PIXEL_HZ)
        self.assertEqual(p["clkout1_freq"], PIXEL_HZ)
        self.assertEqual(p["clkout0_phase"], 0)
        self.assertEqual(p["clkout1_phase"], 90)

    def test_data_control_alignment(self):
        d=G2VideoWords()
        vectors=[(1,1,1,0,0x12,0x34,0x56),(1,1,0,1,0xab,0xcd,0xef),
                 (1,0,1,1,255,255,255),(0,1,1,1,255,255,255)]
        def proc():
            for valid,de,h,v,r,g,b in vectors:
                for f,value in zip(("valid","de","hsync","vsync","r","g","b"),(valid,de,h,v,r,g,b)):
                    yield getattr(d.sink,f).eq(value)
                yield
                yield
                self.assertEqual((yield d.sink.ready),1)
                self.assertEqual((yield d.word_a), ((g&15)<<8|b) if valid and de else 0)
                self.assertEqual((yield d.word_b), (r<<4|g>>4) if valid and de else 0)
                self.assertEqual((yield d.de),valid&de)
                self.assertEqual((yield d.hsync),valid&h)
                self.assertEqual((yield d.vsync),valid&v)
        run_simulation(d,proc())

    def test_board_source_elaboration(self):
        import re
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from migen import ClockDomainsRenamer
        from litex.gen import LiteXModule
        from litex_boards.platforms.pano_logic_g2 import Platform
        from boards.pano_g2_rev_b.video import add_dvi_resources, G2DVIPHY
        p=Platform(revision="b")
        add_dvi_resources(p)
        top=LiteXModule()
        ref=p.request("clk125")
        top.clocks=G2DVIClock(ref,~p.request("rst_n"))
        p.add_period_constraint(ref,8.0)
        p.add_period_constraint(top.clocks.cd_video.clk,25.0)
        p.add_period_constraint(top.clocks.cd_video90.clk,25.0)
        top.vtg=ClockDomainsRenamer("video")(VideoTimingGenerator(MODE))
        top.bars=ClockDomainsRenamer("video")(ColorBarsPattern())
        top.phy=G2DVIPHY(p.request("prp_dvi"))
        # Source-only independent test; keep the transmitter in reset.
        top.comb += [top.vtg.source.connect(top.bars.vtg_sink),
                     top.bars.source.connect(top.phy.sink),
                     top.phy.release_reset.eq(0)]
        with TemporaryDirectory(dir="/repo/build") as out:
            p.build(top,build_dir=out,build_name="video_reference",run=False)
            v=(Path(out)/"video_reference.v").read_text()
            u=(Path(out)/"video_reference.ucf").read_text()
            self.assertEqual(v.count("ODDR2 #("),17)
            self.assertIn("PLL_ADV",v)
            self.assertIn("90.0",v)
            actual=dict(re.findall(r'NET "([^"]+)"\s+LOC\s*=\s*([A-Z]+[0-9]+)\b',u))
            expected={"prp_dvi_reset_n":"C15","prp_dvi_clk_p":"E14",
                      "prp_dvi_clk_n":"F15","prp_dvi_vsync":"C16",
                      "prp_dvi_hsync":"F12","prp_dvi_de":"F14"}
            expected.update({f"prp_dvi_d({i})":pin for i,pin in enumerate(
                "D17 A14 A15 A16 A17 A18 D14 B14 B16 B18 E16 D15".split())})
            self.assertEqual({k:actual[k] for k in expected},expected)
            self.assertEqual(len(set(actual.values())),len(actual))
            for name,period in (("clk125",8.0),("video_clk",25.0),("video90_clk",25.0)):
                self.assertIn(f'PERIOD "PRD{name}" {period} ns',u)

    def test_native_color_bars_to_words(self):
        top=Module()
        top.submodules.vtg=vtg=VideoTimingGenerator(MODE)
        top.submodules.bars=bars=ColorBarsPattern()
        top.submodules.words=d=G2VideoWords()
        top.comb += [vtg.source.connect(bars.vtg_sink), bars.source.connect(d.sink)]
        observed=set()
        def proc():
            for _ in range(4500):
                if (yield d.de):
                    a=(yield d.word_a); b=(yield d.word_b)
                    observed.add((b>>4, ((b&15)<<4)|(a>>8), a&255))
                yield
            self.assertEqual(observed,{(255,255,255),(255,255,0),(0,255,255),
                (0,255,0),(255,0,255),(255,0,0),(0,0,255),(0,0,0)})
        run_simulation(top,proc())

    def test_native_soc_colorbar_helper_and_full_lines(self):
        # Exercise the actual modern LiteX SoC integration method with
        # a minimal CPU-less fixture, not a replacement SoC or video core.
        from litex.gen import LiteXModule
        from litex.soc.integration.soc import LiteXSoC
        class Harness(LiteXModule):
            def check_if_exists(self, name):
                if hasattr(self, name):
                    raise ValueError("duplicate test fixture module")
        top=Harness()
        top.words=d=G2VideoWords()
        LiteXSoC.add_video_colorbars(top,phy=d,timings=MODE,clock_domain="sys")
        expected=[(255,255,255),(255,255,0),(0,255,255),(0,255,0),
                  (255,0,255),(255,0,0),(0,0,255),(0,0,0)]
        rows=[]
        def proc():
            row=[]
            prev_de=0
            for _ in range(6000):
                active=(yield d.de)
                if active:
                    a=(yield d.word_a); b=(yield d.word_b)
                    row.append((b>>4,((b&15)<<4)|(a>>8),a&255))
                if prev_de and not active:
                    rows.append(row)
                    row=[]
                prev_de=active
                yield
            self.assertGreaterEqual(len(rows),3)
            # Exclude the initial synchronization line; verify the
            # subsequent complete lines, including exact bar widths.
            for row in rows[1:]:
                self.assertEqual(len(row),800)
                self.assertEqual(row,[color for color in expected for _ in range(100)])
        run_simulation(top,proc())

class InitSequenceTests(unittest.TestCase):
    def test_reference_writes_and_nack_stop(self):
        from boards.pano_g2_rev_b.video import G2CH7301Init, CH7301_INIT_LOW
        for address, nack in ((0x75,False),(0x76,False),(0x75,True)):
            d=G2CH7301Init(address,1_000_000,100_000)
            transactions=[]
            def proc():
                yield d.engine.sda_i.eq(int(nack))
                yield d.begin.eq(1)
                yield
                yield d.begin.eq(0)
                prev_scl=1; prev_sda=1; bits=None
                for _ in range(20000):
                    scl=(yield d.engine.scl_o); sda=(yield d.engine.sda_o)
                    if scl and prev_scl and prev_sda and not sda:
                        self.assertIsNone(bits)
                        bits=[]
                    if scl and not prev_scl and bits is not None:
                        bits.append(sda)
                    if scl and prev_scl and not prev_sda and sda and bits is not None:
                        transactions.append(bits); bits=None
                    prev_scl=scl; prev_sda=sda
                    if (yield d.done) or (yield d.failed) and (yield d.engine.idle) and scl and sda:
                        break
                    yield
                else: self.fail("native I2C sequence exceeded simulation bound")
                self.assertEqual((yield d.done),int(not nack))
                self.assertEqual((yield d.failed),int(nack))
                self.assertIsNone(bits)
                self.assertEqual(len(transactions),1 if nack else len(CH7301_INIT_LOW))
                for i,bits in enumerate(transactions):
                    # Nine rising edges per byte (last is ACK release),
                    # plus the SCL rise used to generate STOP.
                    n=1 if nack else 3
                    self.assertEqual(len(bits),n*9+1)
                    values=[sum(bits[k*9+b]<<(7-b) for b in range(8)) for k in range(n)]
                    self.assertEqual(values,[address<<1] if nack else [address<<1,*CH7301_INIT_LOW[i]])
                    self.assertTrue(all(bits[k*9+8] for k in range(n)))
            with self.subTest(address=address,nack=nack):
                run_simulation(d,proc())

class StartupTests(unittest.TestCase):
    def test_startup_ack_nack_busy_and_lock_loss(self):
        from boards.pano_g2_rev_b.video import G2DVIStartup, CH7301_INIT_LOW
        self.assertEqual(dict(CH7301_INIT_LOW)[0x1f],0x98)
        for scenario in ("ack","nack","busy","lock_loss"):
            d=G2DVIStartup(0x75,sys_hz=2_000_000,bus_hz=100_000,
                           hold_cycles=8,settle_cycles=8)
            def proc():
                # No initialization or pad drive without a locked clock.
                for _ in range(15):
                    self.assertEqual((yield d.reset_n),0)
                    self.assertEqual((yield d.scl_low)|(yield d.sda_low),0)
                    yield
                yield d.locked.eq(1)
                if scenario=="busy":
                    yield d.sda_i.eq(0)
                yield
                yield
                cycles=0; released_at=None; started_at=None
                prev_scl=prev_sda=1
                rises=0; bits=None; transactions=[]; ack=False
                for cycle in range(20000):
                    scl=1-(yield d.scl_low)
                    master_sda=1-(yield d.sda_low)
                    # Target ACKs only during each ninth clock. Simulate
                    # open-drain bus by AND of master and target levels.
                    if prev_scl and not scl:
                        ack=(bits is not None and rises%9==8 and scenario!="nack")
                    sda=master_sda & int(not ack) & int(scenario!="busy")
                    if (yield d.reset_n) and released_at is None:
                        released_at=cycle
                    if scl and prev_scl and prev_sda and not sda and scenario!="busy":
                        self.assertIsNone(bits)
                        bits=[];rises=0
                        if started_at is None:started_at=cycle
                    if scl and not prev_scl and bits is not None:
                        bits.append(sda);rises+=1
                    if scl and prev_scl and not prev_sda and sda and bits is not None:
                        transactions.append(bits);bits=None
                    prev_scl,prev_sda=scl,sda
                    yield d.scl_i.eq(scl)
                    yield d.sda_i.eq(sda)
                    if scenario=="lock_loss" and started_at is not None and cycle>started_at+30:
                        yield d.locked.eq(0)
                    if (yield d.done) or (yield d.failed):
                        break
                    yield
                else:self.fail("startup not bounded")
                self.assertIsNotNone(released_at)
                self.assertGreaterEqual(released_at,6)
                if scenario in ("ack","nack","lock_loss"):
                    self.assertGreaterEqual(started_at-released_at,8)
                self.assertEqual((yield d.done),int(scenario=="ack"))
                self.assertEqual((yield d.failed),int(scenario!="ack"))
                if scenario=="ack":
                    self.assertEqual(len(transactions),len(CH7301_INIT_LOW))
                    for i,bits in enumerate(transactions):
                        self.assertEqual(len(bits),28)
                        values=[sum(bits[k*9+b]<<(7-b) for b in range(8)) for k in range(3)]
                        self.assertEqual(values,[0xea,*CH7301_INIT_LOW[i]])
                        self.assertEqual([bits[k*9+8] for k in range(3)],[0,0,0])
                    # Once configured, loss of lock is still terminal.
                    yield d.locked.eq(0)
                    yield
                    yield
                    self.assertEqual((yield d.failed),1)
                elif scenario=="nack":
                    self.assertEqual(len(transactions),1)
                    self.assertEqual(len(transactions[0]),10)
                    self.assertEqual(transactions[0][8],1)
                elif scenario=="busy":
                    self.assertIsNone(started_at)
                # No implicit retry; pad drivers released, transmitter reset.
                yield d.locked.eq(1)
                yield d.scl_i.eq(1)
                yield d.sda_i.eq(1)
                for _ in range(25):
                    yield
                    self.assertEqual((yield d.failed),1)
                    self.assertEqual((yield d.done)|(yield d.reset_n),0)
                    self.assertEqual((yield d.scl_low)|(yield d.sda_low),0)
            with self.subTest(scenario=scenario):
                run_simulation(d,proc())

    def test_complete_board_adapter_elaboration(self):
        import re
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from migen import ClockDomainsRenamer
        from litex.gen import LiteXModule
        from litex_boards.platforms.pano_logic_g2 import Platform
        from boards.pano_g2_rev_b.bsp import RescueClock
        from boards.pano_g2_rev_b.video import G2DVI
        p=Platform(revision="b")
        top=LiteXModule()
        top.crg=RescueClock(p,125_000_000,legacy_pll_false_path=False)
        ref=p.lookup_request("clk125")
        rst_n=p.lookup_request("rst_n")
        p.add_period_constraint(ref,8.0)
        top.dvi=G2DVI(p,ref,~rst_n,0x75)
        top.vtg=ClockDomainsRenamer("video")(VideoTimingGenerator(MODE))
        top.bars=ClockDomainsRenamer("video")(ColorBarsPattern())
        top.comb += [top.vtg.source.connect(top.bars.vtg_sink),
                     top.bars.source.connect(top.dvi.sink)]
        with TemporaryDirectory(dir="/repo/build") as out:
            p.build(top,build_dir=out,build_name="video_reference",run=False)
            v=(Path(out)/"video_reference.v").read_text()
            u=(Path(out)/"video_reference.ucf").read_text()
            self.assertEqual(v.count("ODDR2 #("),17)
            self.assertEqual(v.count("PLL_ADV #("),2)
            names=re.findall(r'^NET "([A-Za-z0-9_]*g2_video_async_reset)" TIG;$',u,re.M)
            self.assertEqual(len(names),1)
            self.assertEqual(v.count(f".PRE ({names[0]})"),2)
            self.assertEqual(len(re.findall(r"\b"+re.escape(names[0])+r"\b",v)),4)
            self.assertTrue(re.search(r'inout\s+(?:wire\s+)?prp_dvi_i2c_scl\b',v),[line for line in v.splitlines() if "inout" in line])
            self.assertTrue(re.search(r'inout\s+(?:wire\s+)?prp_dvi_i2c_sda\b',v),[line for line in v.splitlines() if "inout" in line])
            for name,pin in (("prp_dvi_i2c_scl","E8"),("prp_dvi_i2c_sda","D9")):
                self.assertRegex(u,rf'NET "{name}"\s+LOC\s*=\s*{pin}\b')
            for name,period in (("clk125",8.0),("video_clk",25.0),("video90_clk",25.0)):
                self.assertIn(f'PERIOD "PRD{name}" {period} ns',u)

if __name__=="__main__":
    unittest.main()
