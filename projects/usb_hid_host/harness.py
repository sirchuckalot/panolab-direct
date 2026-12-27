# SPDX-License-Identifier: GPL-3.0-or-later
"""Test harness for the usb_hid_host core on the Pano G2 Rev B.

One LiteX bus with two ways in. Both see the same registers at the same addresses:

    Ethernet -> PMC (unchanged) -> its application window --+
                                                            +--> LiteX bus -> registers
    JTAG     -> LiteX JTAGBone -----------------------------+

Step 1, now: LiteX's own scratch register and name string, to prove both paths.
Next: the USB core, its debug text and LiteScope, on the same bus.
"""
import argparse
import json
import os
import re
import sys
import unittest
from pathlib import Path

from litex.gen import LiteXModule
from litex.soc.integration.export import get_csr_csv
from litex.soc.integration.soc_core import SoCMini
from litex.soc.interconnect import wishbone

from shared.source_registry import ROOT, build_output

SYS_CLK = 62_500_000  # Half the board's 125 MHz. Gigabit Ethernet needs 31.25 at 32 bits, and timing gets room.
APP_BASE = 0x10000  # Registers start here on both paths. Below is the PMC's own page, Ethernet only.
APP_SIZE = 0x10000


class Harness(SoCMini):
    csr_map = {"ctrl": 0, "identifier_mem": 1}
    mem_map = {"csr": APP_BASE}

    def __init__(self, platform):
        # A stuck register must end long before the PMC's 1024 cycles, or the PMC closes the window.
        SoCMini.__init__(self, platform, SYS_CLK, bus_timeout=256, with_ctrl=False,
                         ident="usb_hid_host harness on Pano G2", ident_version=False)
        # No remote reset: it would also restart the PMC and drop the network.
        self.add_controller("ctrl", with_reset=False)
        # Ethernet. The PMC counts from the start of its window, the bus from zero.
        self.window = wishbone.Interface(data_width=32, address_width=32, addressing="word")
        master = wishbone.Interface(data_width=32, address_width=32, addressing="word")
        self.comb += [self.window.connect(master, omit={"adr"}),
                      master.adr.eq(self.window.adr + APP_BASE//4)]
        self.bus.add_master(name="pmc", master=master)
        # JTAG, on LiteX's default USER1.
        self.add_jtagbone()
        platform.add_period_constraint(self.jtagbone_phy.cd_jtag.clk, 50.0)

    def map(self):
        return get_csr_csv(csr_regions=self.csr_regions, constants=self.constants, mem_regions=self.mem_regions)


class Board(LiteXModule):
    """The clock, the network chip and the PMC. Their registers stay off the harness bus, as the PMC wants."""
    def get_csrs(self, *args, **kwargs):
        return []


class BoardHarness(Harness):
    def __init__(self, platform, mac):
        from boards.pano_g2_rev_b.bsp import attach_g2_management
        Harness.__init__(self, platform)
        self.board = board = Board()
        attach_g2_management(board, platform, freq=SYS_CLK, management_mac=mac, board_id=0x08010000,
                             image_id=0, image_slot=0, qualified_slots=(0, 1, 2),
                             app_bus=self.window, app_base=APP_BASE, app_size=APP_SIZE)
        # JTAG and the design share no timing.
        platform.add_false_path_constraints(board.crg.cd_sys.clk, self.jtagbone_phy.cd_jtag.clk)


def identity(path):
    """The network address that host/board.py stored for this board."""
    board = json.loads(build_output(path).read_text())
    if board["schema"] != 1 or board["target"] != "pano_g2_rev_b":
        raise ValueError("not a Pano G2 Rev B identity")
    return int(board["management_mac"].replace(":", ""), 16)


def build(out, mac):
    from litex_boards.platforms.pano_logic_g2 import Platform
    out = build_output(out)
    out.mkdir(parents=True, exist_ok=False)
    platform = Platform(revision="b")
    soc = BoardHarness(platform, mac)
    # board.py stages the file names of the PMC build, so this build uses the same ones.
    platform.build(soc, build_dir=str(out/"gateware"), build_name="pmc", run=False)
    (out/"csr.csv").write_text(soc.map())
    ucf, rtl = (out/"gateware/pmc.ucf").read_text(), (out/"gateware/pmc.v").read_text()
    for what, text in (("JTAG block", "BSCAN_SPARTAN6"), ("network", "eth_clocks_rx")):
        if text not in rtl:
            raise ValueError(f"the generated design has no {what}")
    if not re.search(r'PERIOD "PRD\w*jtag\w*" 50.0 ns', ucf):
        raise ValueError("the JTAG clock has no timing constraint")
    print("HARNESS SOURCE OK:", out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("build", "test"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--device-config", type=Path, help="identity stored by host/board.py, under build/")
    args = parser.parse_args()
    if os.environ.get("PANOLAB_SOURCE_VERIFIED") != "1":
        parser.error("start it through shared/source_registry.py")
    if args.mode == "build":
        if not args.output or not args.device_config:
            parser.error("build needs --output and --device-config")
        build(args.output, identity(args.device_config))
        return 0
    tests = unittest.defaultTestLoader.discover(str(ROOT/"projects/usb_hid_host/tests"))
    return int(not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
