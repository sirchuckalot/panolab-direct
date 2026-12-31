# SPDX-License-Identifier: GPL-3.0-or-later
"""Any design with a picture, simulated with LiteX's simulator and shown in LiteX's video window.

The design gets a Platform and connects LiteX's VideoGenericPHY to platform.request("vga"). It knows nothing about
windows. watch() compiles it silently, runs it, prints live what it says, and counts the pictures.
"""
import ctypes
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

from migen import Display, If, Module, Signal

from litex.build.generic_platform import Pins, Subsignal
from litex.build.sim import SimPlatform
from litex.build.sim.config import SimConfig

# SDL draws by itself and sends finished pictures. 3D commands do not get through SSH
WINDOW = {"SDL_VIDEODRIVER": "x11", "SDL_RENDER_DRIVER": "software", "SDL_FRAMEBUFFER_ACCELERATION": "0"}


class Platform(SimPlatform):
    default_clk_name = "sys_clk"

    def __init__(self):
        SimPlatform.__init__(self, "SIM", [
            ("sys_clk", 0, Pins(1)),
            ("sys_rst", 0, Pins(1)),
            ("vga", 0, Subsignal("hsync", Pins(1)), Subsignal("vsync", Pins(1)), Subsignal("de", Pins(1)),
                Subsignal("r", Pins(8)), Subsignal("g", Pins(8)), Subsignal("b", Pins(8)))])


class Count(Module):
    """Says when a picture has ended. watch() turns that into a number per second"""
    def __init__(self, vsync):
        before = Signal()
        self.sync += before.eq(vsync), If(vsync & ~before, Display("[picture]"))


def window_there():
    os.environ.update(WINDOW)
    try:
        sdl = ctypes.CDLL("libSDL2-2.0.so.0")
    except OSError:
        sys.exit("STOPPED: this container has no SDL2 yet")
    if sdl.SDL_Init(0x20):
        sdl.SDL_GetError.restype = ctypes.c_char_p
        sys.exit("STOPPED: no window possible: " + sdl.SDL_GetError().decode())
    sdl.SDL_Quit()


def watch(design, platform, out, freq, options=(), run=True):
    """freq: the clock that the design believes in, with a period of an even number of picoseconds, as LiteX wants it.
    options: for the simulation, like +name=value. run=False only compiles"""
    if run:
        window_there()
    print("Compiling. This stays silent.", flush=True)
    begin = time.time()
    config = SimConfig()
    config.add_clocker("sys_clk", freq_hz=int(freq))
    config.add_module("video", "vga", args={"render_on_vsync": True})      # Whole pictures, SSH would not keep up with lines
    platform.build(design, build_dir=str(out), run=False, sim_config=config, video=True, opt_level="O3", jobs=os.cpu_count())
    with (Path(out)/"build.log").open("w") as log:
        if subprocess.run(["bash", "build_sim.sh"], cwd=out, stdout=log, stderr=log, stdin=subprocess.DEVNULL).returncode:
            print("\n".join(Path(log.name).read_text(errors="replace").splitlines()[-30:]))
            sys.exit(f"STOPPED: it does not compile. See {log.name}")
    print(f"Compiled in {time.time() - begin:.0f} s." + (" The simulation runs now." if run else ""), flush=True)
    if not run:
        return
    print("To stop: click in the window and press Escape, or press Ctrl+C here.", flush=True)

    signal.signal(signal.SIGINT, lambda *_: None)       # Ctrl+C is for the simulation, we still report
    sim = subprocess.Popen(["stdbuf", "-oL", "obj_dir/Vsim", *options], cwd=out, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL)
    pictures = count = 0
    begin = since = time.time()
    for line in sim.stdout:
        text = line.decode("ascii", "replace").rstrip()
        if re.match(r"\[\w+\] loaded|MDEBUG", text):          # LiteX naming its own parts
            continue
        if text != "[picture]":
            print(text, flush=True)
            continue
        pictures += 1
        count += 1
        now = time.time()
        if now - since >= 1:
            print(f"picture {pictures:6}   {count/(now - since):6.2f} per second", flush=True)
            since, count = now, 0
    code, seconds = sim.wait(), time.time() - begin
    print(f"\nStopped after {pictures} pictures in {seconds:.0f} s, {pictures/seconds:.2f} per second", flush=True)
    # LiteX ends with 1 when the window is closed or Escape is pressed
    if code not in (0, 1, 130, -signal.SIGINT) or pictures < 2:
        sys.exit(f"SIMULATION FAILED, code {code}")
    return pictures
