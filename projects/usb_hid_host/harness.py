# SPDX-License-Identifier: GPL-3.0-or-later
"""Test harness for the usb_hid_host core on the Pano G2 Rev B.

One LiteX bus with two ways in. Both see the same registers at the same addresses:

    Ethernet -> PMC (unchanged) -> its application window --+
                                                            +--> LiteX bus -> registers
    JTAG     -> LiteX JTAGBone -----------------------------+

On the bus: LiteX's scratch register and name string, the state of the USB core, and the core's debug
text in a LiteX UART called usb_text. Read it with litex_term crossover --crossover-name usb_text.
LiteScope, called analyzer, records the ULPI bus in the USB clock. Use litescope_cli with analyzer.csv.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from migen import ClockDomain, Instance, Record, Signal
from migen.genlib.cdc import MultiReg
from litex.gen import LiteXModule
from litex.soc.cores.uart import RS232PHY, UART
from litex.soc.integration.export import get_csr_csv
from litex.soc.integration.soc_core import SoCMini
from litex.soc.interconnect import wishbone
from litex.soc.interconnect.csr import CSRField, CSRStatus
from litescope import LiteScopeAnalyzer

from shared.source_registry import ROOT, build_output

SYS_CLK = 62_500_000  # Half the board's 125 MHz. Gigabit Ethernet needs 31.25 at 32 bits, and timing gets room.
APP_BASE = 0x10000  # Registers start here on both paths. Below is the PMC's own page, Ethernet only.
APP_SIZE = 0x10000
CORE = ROOT/"third_party/usb_hid_host/8e9a4e97/src"  # The commit project.toml names
BAUD = 1_000_000  # Inside the chip only. Faster than a cable, so printing hardly slows the firmware.


def core_files(folder):
    """The core as one Verilog file, with its firmware beside it, as the ISE worker takes them."""
    firmware = ROOT/"build/usb-fw"
    subprocess.run(["make", "-s", "-C", str(CORE), "fw", f"BUILD={firmware}", "OPT=bram", "BRAM_KB=8",
                    "CFG_UART_DBG=1"], check=True, stdout=subprocess.DEVNULL)
    shutil.copyfile(str(firmware/"fw.hex"), str(folder/"usb_fw.init"))
    skip = ("serv_synth_wrapper.v", "usb_hid_host_v1.v")
    files = [f for d in ("third_party/serv/rtl", "rtl") for f in sorted((CORE/d).glob("*.v")) if f.name not in skip]
    text = "`define INIT_BRAM_HEX\n" + "\n".join(f.read_text() for f in files)
    # The worker wants the name of the memory file in the text. The unused 12 MHz engine has no memory.
    for old, new in (("$readmemh(INIT_HEX, mem);", '$readmemh("usb_fw.init", mem);'),
                     ("initial $readmemh(ROM_HEX, mem);", "")):
        if text.count(old) != 1:
            raise ValueError(f"the core changed: {old}")
        text = text.replace(old, new)
    # ISE rejects $clog2 in a localparam, so the same number is worked out with plain comparisons.
    log2 = "".join(f"(x) <= {2**n} ? {n} : " for n in range(20))
    text = f"`define USB_CLOG2(x) ({log2}20)\n" + text.replace("$clog2(", "`USB_CLOG2(")
    (folder/"usb.v").write_text(text)


class UsbCore(LiteXModule):
    """usb_hid_host with its ULPI side in link, and its state in one register."""
    def __init__(self):
        self.link = link = Record([("dir", 1), ("nxt", 1), ("stp", 1), ("di", 8), ("do", 8), ("oe", 1),
                                   ("clk", 1), ("rst_n", 1)])
        self.text = Signal(reset=1)
        fields = (("slots", 4), ("type", 3), ("slot", 2), ("attached", 1), ("full_speed", 1), ("error", 1),
                  ("running", 1))
        self.state = CSRStatus(fields=[CSRField(name, size=size) for name, size in fields])
        raw = {name: Signal(size) for name, size in fields}
        self.comb += raw["running"].eq(link.rst_n)
        for name, _ in fields:
            self.specials += MultiReg(raw[name], getattr(self.state.fields, name))
        self.specials += Instance("usb_hid_host",
            p_PHY_ULPI=1, p_BRAM_KB=8, p_COMPRESSED=1, p_ENABLE_UART_DBG=1, p_DBG_BAUD=BAUD,
            i_usbclk=link.clk, i_usbrst_n=link.rst_n, i_usb_dp_i=0, i_usb_dm_i=0, i_pad_rumble=0,
            i_ulpi_dir=link.dir, i_ulpi_nxt=link.nxt, o_ulpi_stp=link.stp,
            i_ulpi_data_i=link.di, o_ulpi_data_o=link.do, o_ulpi_data_oe=link.oe,
            o_dev_connected=raw["slots"], o_dev_type=raw["type"], o_dev_idx=raw["slot"],
            o_root_attached=raw["attached"], o_dev_fs=raw["full_speed"], o_conerr=raw["error"],
            o_dbg_uart_tx=self.text)


class Harness(SoCMini):
    csr_map = {"ctrl": 0, "identifier_mem": 1, "usb_text": 2, "usb": 3, "analyzer": 4}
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
        # The core, and its debug text through LiteX's UART. Nothing is sent to the core.
        self.usb = UsbCore()
        wires = Record([("tx", 1), ("rx", 1)])
        self.comb += wires.rx.eq(self.usb.text)
        self.usb_text = UART(RS232PHY(wires, SYS_CLK, BAUD), rx_fifo_depth=2048, rx_fifo_rx_we=True)
        # LiteScope on the ULPI bus. With --rle, clocks without a change take almost no memory.
        link = self.usb.link
        self.cd_usb = ClockDomain(reset_less=True)
        self.comb += self.cd_usb.clk.eq(link.clk)
        self.analyzer = LiteScopeAnalyzer([link.dir, link.nxt, link.stp, link.oe, link.di, link.do], depth=4096,
                                          samplerate=60e6, clock_domain="usb", register=True, with_rle=True,
                                          rle_length=2**16, csr_csv=None)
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
        from boards.pano_g2_rev_b.usb3300 import attach_usb3300
        Harness.__init__(self, platform)
        self.board = board = Board()
        attach_g2_management(board, platform, freq=SYS_CLK, management_mac=mac, board_id=0x08010000,
                             image_id=0, image_slot=0, qualified_slots=(0, 1, 2),
                             app_bus=self.window, app_base=APP_BASE, app_size=APP_SIZE)
        attach_usb3300(self, platform, self.usb.link, board.crg.cd_sys.clk)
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
    names = platform.build(soc, build_dir=str(out/"gateware"), build_name="pmc", run=False)
    (out/"csr.csv").write_text(soc.map())
    soc.analyzer.export_csv(names, str(out/"analyzer.csv"))
    core_files(out/"gateware")
    with (out/"gateware/usb.v").open("a") as usb:
        usb.write((ROOT/"boards/pano_g2_rev_b/usb3300.v").read_text())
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
