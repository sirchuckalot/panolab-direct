# SPDX-License-Identifier: GPL-3.0-or-later
"""A MiSTer core in simulation, in a window: python3 host/window.py python3 projects/mister/watch.py pacman

--test  runs our own small test program instead of the game
--big   doubles the window. That is four times as much to send"""
import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT/"projects/mister"
sys.path.insert(0, str(ROOT))
from shared.source_registry import load_project, resolve
SOURCES = resolve(load_project(Path("projects/mister/project.toml")))
sys.path[1:1] = [str(HERE), *(str(SOURCES[name]) for name in ("migen", "litex"))]

from migen import ClockDomain, If, Instance, Module, Signal
from shared.video.screen import Screen
from shared.video.simulation import Count, Platform, watch
import arm
import rom
import testrom
from convert import convert, recipe


class Watch(Module):
    def __init__(self, platform, plan, big):
        self.clock_domains.cd_sys = ClockDomain(reset_less=True)
        self.comb += self.cd_sys.clk.eq(platform.request("sys_clk"))
        pads, picture = platform.request("vga"), plan["picture"]
        hold = Signal(6, reset=63)
        self.sync += If(hold != 0, hold.eq(hold - 1))
        s = {name: Signal(size, name="core_" + name) for name, size in dict(
            wait=1, dout=16, strobe=1, select=3, ce=1, de=1, vs=1, r=8, g=8, b=8).items()}
        self.specials += Instance("core", i_clk=self.cd_sys.clk, i_reset=hold != 0, o_core_wait=s["wait"], i_dout=s["dout"],
                                  i_strobe=s["strobe"], i_select=s["select"], **{"o_" + n: s[n] for n in ("ce", "de", "vs", "r", "g", "b")})
        self.specials += Instance("arm", i_clk=self.cd_sys.clk, i_vsync=s["vs"], i_core_wait=s["wait"] | (hold != 0),
                                  o_dout=s["dout"], o_strobe=s["strobe"], o_select=s["select"])
        self.submodules.screen = Screen(pads, *(s[n] for n in ("ce", "de", "vs", "r", "g", "b")), picture["width"],
                                        picture["height"], picture["turned"], 2 if big else 1)
        self.submodules.count = Count(pads.vsync)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("core")
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--big", action="store_true")
    args = parser.parse_args()
    plan, out = recipe(args.core), ROOT/f"build/mister-{args.core}"
    source = SOURCES[plan["snapshot"]]
    out.mkdir(parents=True, exist_ok=True)
    data = None if args.test else rom.make(plan, source)
    if data is None:
        if not args.test:
            print("\nNO COMPLETE ROM in build/mister-roms, so this is our own test program and not the game.\n")
        data = testrom.make(out/"test.rom")
    print(f"Converting {args.core} to Verilog", flush=True)
    files = convert(args.core, source, out/"core")
    (out/"sim").mkdir(exist_ok=True)
    arm.start(plan, data.read_bytes(), out/"sim/arm.hex")
    platform = Platform()
    for file in [*files, HERE/"arm.v", HERE/"core.v"]:
        platform.add_source(str(file))
    watch(Watch(platform, plan, args.big), platform, out/"sim", 25e6)
    print("MISTER CORE OK" + (" with the game" if data.name == "boot.rom" else " with the test program"))


if __name__ == "__main__":
    main()
