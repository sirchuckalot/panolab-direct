# SPDX-License-Identifier: GPL-3.0-or-later
"""A MiSTer core on the Pano G2, seen and played from the viewer: python3 host/board.py build pacman

    USB3300 <-> usb_hid_host <-> MiSTeward <-> the core -> its picture -+
                     |              ^                                   |
                     +-- input -----+---- virtual I/O <-----------------+
                                               |
    Ethernet <-> PMC <-- application port -----+

The PMC, the USB core and the window with MiSTeward's text are the harness of projects/misteward. LiteScope stays out, for its
memory. The core makes its own clocks, here out of the system clock. Nothing of a game is in the FPGA's file: MiSTeward reads it
from the USB drive.
"""
import argparse
import os
import sys
from pathlib import Path

from migen import ClockDomain, ClockSignal, Instance, Record, ResetSignal, Signal
from migen.genlib.resetsync import AsyncResetSynchronizer

from projects.misteward.harness import Steward, steward_files
from projects.usb_hid_host.harness import SYS_CLK, BoardHarness, build, identity
from shared.source_registry import ROOT, load_project, resolve
from shared.virtual_io.input import HID
from shared.virtual_io.target import VirtualIO

sys.path.insert(1, str(ROOT/"projects/mister"))
from convert import convert, recipe
from netlist import clocks, netlist, pll

HPS = dict(wait=1, din=16, dout=16, strobe=1, select=3)     # Between MiSTeward and the core, in the core's clock


class CoreSteward(Steward):
    """MiSTeward with the core and the input on it as well"""
    def more(self):
        self.hid = Record(HID)
        self.hps = {name: Signal(size, name="hps_" + name) for name, size in HPS.items()}
        return dict(i_usbclk=ClockSignal("usb"), i_hps_clk=ClockSignal("core"), i_hps_wide=0,
                    **{("i_hps_" if name in ("wait", "din") else "o_hps_") + name: s for name, s in self.hps.items()},
                    **{"i_" + name: getattr(self.hid, name) for name, _ in HID})


class CoreHarness(BoardHarness):
    drive = CoreSteward
    scope = False

    def __init__(self, platform, mac, application_mac, plan, video_freq):
        BoardHarness.__init__(self, platform, mac, application_mac)
        sys_clk = self.board.crg.cd_sys.clk
        # The core's two clocks come out of the core. Restarting MiSTeward also resets the core
        self.cd_core, self.cd_video = ClockDomain("core"), ClockDomain("video")
        self.specials += [AsyncResetSynchronizer(self.cd_core, ResetSignal("sys") | self.msc.restart.storage),
                          AsyncResetSynchronizer(self.cd_video, ResetSignal("sys"))]
        # They come from the system clock, so ISE would want to time the way between them. Only FIFOs and synchronizers cross there
        for clk in (self.cd_core.clk, self.cd_video.clk):
            platform.add_false_path_constraints(sys_clk, clk)

        self.io = io = VirtualIO(plan["title"], application_mac, SYS_CLK, turn=1 if plan["picture"]["turned"] else 0,
                                 keys=1 if plan.get("keys") == "gamepad" else 0, video_freq=video_freq, video_cd="video", input_cd="usb")
        hps, video = self.msc.hps, io.video
        self.comb += [
            io.tx.connect(self.board.pmc.app_tx), self.board.pmc.app_rx.connect(io.rx),
            *(getattr(io.usb, name).eq(s) for name, s in self.usb.outputs.items()),
            self.msc.hid.eq(io.hid)]
        self.specials += Instance("core",
            i_clk=ClockSignal("sys"), i_reset=ResetSignal("core"), o_clk_sys=self.cd_core.clk, o_clk_video=self.cd_video.clk,
            o_core_wait=hps["wait"], o_din=hps["din"], i_dout=hps["dout"], i_strobe=hps["strobe"], i_select=hps["select"],
            o_ce=video.valid, o_de=video.de, o_vs=video.vsync, o_r=video.r, o_g=video.g, o_b=video.b)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("build",))
    parser.add_argument("--core", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device-config", type=Path, required=True, help="identity stored by host/board.py, under build/")
    args = parser.parse_args()
    if os.environ.get("PANOLAB_SOURCE_VERIFIED") != "1":
        parser.error("start it through shared/source_registry.py")
    plan, sources = recipe(args.core), resolve(load_project(Path("projects/mister/project.toml")))
    wanted = clocks(sources[plan["snapshot"]])
    clock, made = pll(wanted, SYS_CLK/1e6)

    def more_files(folder):
        steward_files(folder, sources["misteward"])
        netlist(convert(args.core, sources[plan["snapshot"]], folder.parent/"core"), clock, folder)

    build(args.output, identity(args.device_config),
          lambda platform, mac: CoreHarness(platform, mac, identity(args.device_config, "application_a_mac"), plan,
                                            round(made[plan["video_clock"]]*1e6)), more_files)


if __name__ == "__main__":
    main()
