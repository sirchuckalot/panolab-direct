# SPDX-License-Identifier: GPL-3.0-or-later
"""A MiSTer core in simulation, in a window: python3 host/window.py python3 projects/mister/watch.py pacman

--drive lets MiSTeward load it from a USB drive and pass on the gamepad, as on a real board
--usb   the same, with the real USB core and its firmware in between, and a USB drive that talks in packets
--compile  stops before it runs
--test  runs our own small test program instead of the game
--viewer  for the viewer on another computer, which also plays. Start it with host/target.py. Always with a drive
--demo  lets the built-in player play as well, as a second gamepad
--big   doubles the window. That is four times as much to send"""
import argparse
import importlib.util
import shutil
import subprocess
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
import thumbdrive
from convert import convert, recipe


FREQ = int(25e6)


def virtual_io():
    """Only for --viewer, it needs LiteEth"""
    sys.path.insert(1, str(SOURCES["liteeth"]))
    import shared.virtual_io.simulation as simulation
    return simulation


class Watch(Module):
    def __init__(self, platform, plan, big, steward, usb, viewer, demo):
        self.clock_domains.cd_sys = ClockDomain(reset_less=not viewer)        # LiteEth wants a reset, even one that never comes
        self.comb += self.cd_sys.clk.eq(platform.request("sys_clk"))
        picture = plan["picture"]
        hold = Signal(6, reset=63)
        self.sync += If(hold != 0, hold.eq(hold - 1))
        s = {name: Signal(size, name="core_" + name) for name, size in dict(
            wait=1, dout=16, din=16, strobe=1, select=3, ce=1, de=1, vs=1, r=8, g=8, b=8).items()}
        self.specials += Instance("core", i_clk=self.cd_sys.clk, i_reset=hold != 0, o_core_wait=s["wait"], i_dout=s["dout"], o_din=s["din"],
                                  i_strobe=s["strobe"], i_select=s["select"], **{"o_" + n: s[n] for n in ("ce", "de", "vs", "r", "g", "b")})
        if viewer:
            self.submodules.target = target = virtual_io().Target(platform, plan["title"], FREQ, 1 if picture["turned"] else 0,
                                                                  1 if plan.get("keys") == "gamepad" else 0)
            video = target.video
            self.comb += [video.valid.eq(s["ce"]), video.de.eq(s["de"]), video.vsync.eq(s["vs"]), video.r.eq(s["r"]),
                          video.g.eq(s["g"]), video.b.eq(s["b"])]
            self.steward(s, hold != 0, usb, target, demo)
            return
        if steward:
            self.steward(s, hold != 0, usb)
        else:
            self.specials += Instance("arm", i_clk=self.cd_sys.clk, i_vsync=s["vs"], i_core_wait=s["wait"] | (hold != 0),
                                      o_dout=s["dout"], o_strobe=s["strobe"], o_select=s["select"])
        pads = platform.request("vga")
        self.submodules.screen = Screen(pads, *(s[n] for n in ("ce", "de", "vs", "r", "g", "b")), picture["width"],
                                        picture["height"], picture["turned"], 2 if big else 1)
        self.submodules.count = Count(pads.vsync)

    def steward(self, s, reset, usb, target=None, demo=True):
        """MiSTeward between a USB drive and the core. The gamepad is a model, also with the real USB core. With a target the
        viewer's input is added to it"""
        clk = self.cd_sys.clk
        port = {name: Signal(size, name="msc_" + name) for name, size in dict(
            ready=1, req=1, cdb=128, cdb_len=5, len=32, done=1, status=2, residue=32, rx_data=8, rx_valid=1, rx_ready=1).items()}
        port["in"] = Signal(name="msc_in")
        ours = ("req", "cdb", "cdb_len", "in", "len", "rx_ready")
        text, valid, plugged = Signal(8), Signal(), Signal(16)
        self.sync += If(~plugged[15], plugged.eq(plugged + 1))
        pad = {name: Signal(size, name="pad_" + name) for name, size in dict(report=1, dpad=4, btns=12).items()}
        quiet = ("dev_idx", "kbd_report", "kbd_modifiers", *(f"kbd_key{i}" for i in range(1, 7)), "mouse_report", "mouse_btn",
                 "mouse_dx", "mouse_dy", "mouse_wheel", "pad_lx", "pad_ly", "pad_rx", "pad_ry", "pad_lt", "pad_rt",
                 "console_rx_data", "console_rx_valid")
        inputs = {"dev_type": 3, **{"pad_" + n: p for n, p in pad.items()}, **{n: 0 for n in quiet}}
        if target:
            self.comb += [getattr(target.usb, n).eq(v) for n, v in inputs.items() if hasattr(target.usb, n)]
            inputs.update({n: getattr(target.hid, n) for n in inputs if hasattr(target.hid, n)})
        self.specials += Instance("misteward", i_clk=clk, i_rst=reset, i_usbclk=clk,
                                  **{f"o_msc_{n}" if n in ours else f"i_msc_{n}": p for n, p in port.items()},
                                  i_hps_clk=clk, i_hps_wide=0, i_hps_wait=s["wait"], i_hps_din=s["din"], o_hps_dout=s["dout"],
                                  o_hps_strobe=s["strobe"], o_hps_select=s["select"],
                                  **{"i_" + n: v for n, v in inputs.items()},
                                  o_console_tx_data=text, o_console_tx_valid=valid, i_console_tx_ready=1)
        self.specials += Instance("usb_side" if usb else "drive_model", i_clk=clk, i_plugged=plugged[15],
                                  **({"i_vsync": s["vs"]} if usb else {}),
                                  **{f"i_msc_{n}" if n in ours else f"o_msc_{n}": p for n, p in port.items()})
        self.specials += Instance("console", i_clk=clk, i_valid=valid & ~reset, i_data=text)
        if demo:
            self.specials += Instance("gamepad", i_clk=clk, i_vsync=s["vs"], **{f"o_pad_{n}": p for n, p in pad.items()})


def make_steward(out):
    """Builds MiSTeward with its firmware. Returns its Verilog files. It needs a copy, because it compiles in its folder"""
    source, place = SOURCES["misteward"], out/"steward"
    shutil.rmtree(place, ignore_errors=True)
    shutil.copytree(source, place/"src")
    with (out/"steward.log").open("w") as log:
        if subprocess.run([sys.executable, "-B", "-m", "misteward.gen", "--output-dir", str(place), "--clk-freq", "25e6"],
                          cwd=place/"src", stdout=log, stderr=log).returncode:
            sys.exit(f"STOPPED: MiSTeward does not build. See {log.name}")
    for file in place.glob("*.init"):
        shutil.copy(file, out/"sim")
    return [*sorted(place.glob("*.v")), source/"sim/drive_model.v", HERE/"console.v", HERE/"gamepad.v"]


def make_usb(out):
    """The real USB core with its firmware, and the drive and the USB3300 it talks to"""
    usb = SOURCES["usb_hid_host"]
    with (out/"usb.log").open("w") as log:
        if subprocess.run(["make", "-s", "-C", str(usb), "fw", f"BUILD={out/'usb-fw'}", "OPT=bram", "BRAM_KB=8", "CFG_MSC=1",
                           "CFG_HS=1"], stdout=log, stderr=log).returncode:
            sys.exit(f"STOPPED: the firmware of the USB core does not build. See {log.name}")
    shutil.copy(out/"usb-fw/fw.hex", out/"sim")
    core = [f for d in ("third_party/serv/rtl", "rtl") for f in sorted((usb/d).glob("*.v"))
            if f.name not in ("serv_synth_wrapper.v", "usb_hid_host_v1.v")]
    (out/"usb-fw/define.v").write_text("`define INIT_BRAM_HEX\n")       # The USB core loads fw.hex
    return [out/"usb-fw/define.v", *core, usb/"sim/usb3300_hs_model.v", ROOT/"projects/misteward/sim/usb_drive.v", HERE/"usb_side.v"]


def make_drive(out, plan, data):
    spec = importlib.util.spec_from_file_location("image", SOURCES["misteward"]/"sim/image.py")
    image = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(image)
    folder = f"games/{plan['load']['name']}/"
    drive = out/"sim/drive.img"
    sectors = thumbdrive.make(drive, {folder + "boot.rom": data, folder + "switches.dip": bytes(plan["load"]["switches"]),
                                      "README.txt": b"A drive for MiSTeward\n"}, image)
    return [f"+image={drive}", f"+sectors={sectors}"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("core")
    parser.add_argument("--drive", action="store_true")
    parser.add_argument("--usb", action="store_true")
    parser.add_argument("--compile", action="store_true")
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--big", action="store_true")
    parser.add_argument("--viewer", action="store_true")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()
    args.drive |= args.viewer
    # A folder for each kind. LiteX's simulator loads every module that it finds, also the window of an earlier build
    plan, out = recipe(args.core), ROOT/f"build/mister-{args.core}{'-viewer' if args.viewer else ''}"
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
    options = []
    if args.drive or args.usb:
        print("Building MiSTeward with its firmware", flush=True)
        files += make_steward(out)
        options = make_drive(out, plan, data.read_bytes())
        arm.play(plan, data.name != "boot.rom", out/"sim/gamepad.hex", 60 if args.usb else 0)
        if args.usb:
            print("Building the firmware of the USB core", flush=True)
            files = [f for f in files if Path(f).name != "drive_model.v"] + make_usb(out)
    else:
        files.append(HERE/"arm.v")
        arm.start(plan, data.read_bytes(), out/"sim/arm.hex")
    platform = virtual_io().Platform() if args.viewer else Platform()
    for file in [*files, HERE/"core.v"]:
        platform.add_source(str(file))
    design = Watch(platform, plan, args.big, args.drive or args.usb, args.usb, args.viewer, args.demo)
    if args.viewer:
        virtual_io().run(design, platform, out/"sim", FREQ, plan["title"] + ("" if data.name == "boot.rom" else ", test program"), options)
    watch(design, platform, out/"sim", FREQ, options, not args.compile)
    if args.compile:
        return print("COMPILED OK")
    print("MISTER CORE OK" + (" with the game" if data.name == "boot.rom" else " with the test program"))


if __name__ == "__main__":
    main()
