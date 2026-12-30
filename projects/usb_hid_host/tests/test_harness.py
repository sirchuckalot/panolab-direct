# SPDX-License-Identifier: GPL-3.0-or-later
"""Simulate both ways into the harness, without the board parts."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from migen import ClockDomain
from litex.build.generic_platform import IOStandard, Pins, Subsignal
from litex.gen import LiteXModule

from projects.usb_hid_host.harness import CORE, BoardHarness, Harness, core_files
from shared.source_registry import ROOT

HERE = Path(__file__).parent
WINDOW = [("window", 0, *[Subsignal(name, Pins(" ".join(["X"]*width))) for name, width in (
    ("adr", 30), ("dat_w", 32), ("dat_r", 32), ("sel", 4), ("cyc", 1), ("stb", 1), ("ack", 1), ("we", 1),
    ("err", 1))], IOStandard("LVCMOS33")),
    ("ulpi", 0, *[Subsignal(name, Pins(" ".join(["X"]*width))) for name, width in (
    ("dir", 1), ("nxt", 1), ("stp", 1), ("di", 8), ("do", 8), ("oe", 1), ("clk", 1), ("rst_n", 1))],
    IOStandard("LVCMOS33"))]


class SimHarness(Harness):
    def __init__(self, platform):
        self.crg = LiteXModule()
        self.crg.cd_sys = ClockDomain()
        super().__init__(platform)
        self.comb += [self.crg.cd_sys.clk.eq(platform.request("clk125")),
                      self.crg.cd_sys.rst.eq(~platform.request("rst_n"))]
        pads = platform.request("window")
        for name in ("adr", "dat_w", "sel", "cyc", "stb", "we"):
            self.comb += getattr(self.window, name).eq(getattr(pads, name))
        for name in ("dat_r", "ack", "err"):
            self.comb += getattr(pads, name).eq(getattr(self.window, name))
        ulpi = platform.request("ulpi")
        for name in ("dir", "nxt", "di", "clk", "rst_n"):
            self.comb += getattr(self.usb.link, name).eq(getattr(ulpi, name))
        for name in ("stp", "do", "oe"):
            self.comb += getattr(ulpi, name).eq(getattr(self.usb.link, name))


def generate(folder):
    from litex_boards.platforms.pano_logic_g2 import Platform
    platform = Platform(revision="b")
    platform.add_extension(WINDOW)
    platform.build(SimHarness(platform), build_dir=str(folder), build_name="harness", run=False)
    core_files(Path(folder))


class HarnessTest(unittest.TestCase):
    def test_both_paths(self):
        with tempfile.TemporaryDirectory(dir=ROOT/"build") as folder:
            generate(folder)
            # Not Icarus: LiteX's combinational blocks can wake each other there without time moving.
            log = Path(folder)/"log"
            done = subprocess.run(["verilator", "--binary", "--timing", "--top-module", "harness_tb", "-Wno-fatal",
                                   "--Mdir", "obj_dir", "harness.v", "usb.v",
                                   str(CORE/"sim/usb3300_model.v"), str(HERE/"jtag_model.v"),
                                   str(HERE/"harness_tb.v")], cwd=folder, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True)
            errors = [line for line in done.stdout.splitlines() if "rror" in line]
            self.assertEqual(done.returncode, 0, "\n".join(errors[:10]))
            with log.open("w") as out:
                try:
                    subprocess.run(["./obj_dir/Vharness_tb"], cwd=folder, stdout=out, stderr=out, timeout=300)
                except subprocess.TimeoutExpired:
                    out.write("HARNESS TEST FAILED: stopped after 300 seconds\n")
            said = log.read_text()
        print("\n" + said)
        self.assertIn("HARNESS TEST PASSED", said)

    def test_only_harness_registers_on_the_bus(self):
        from litex_boards.platforms.pano_logic_g2 import Platform
        soc = BoardHarness(Platform(revision="b"), 0x020000000001)
        soc.finalize()
        self.assertEqual(sorted(soc.csr_regions), ["analyzer", "ctrl", "identifier_mem", "msc", "msc_data", "msc_send", "usb"])
