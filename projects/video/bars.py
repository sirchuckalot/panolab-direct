# SPDX-License-Identifier: GPL-3.0-or-later
"""LiteX's color bars with a square that bounces across them, in simulation. See README.md"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from shared.source_registry import load_project, resolve
sys.path[1:1] = [str(p) for p in resolve(load_project(Path("projects/video/project.toml"))).values()]

from migen import If, Module, Signal
from migen.genlib.io import CRG
from litex.soc.cores.video import ColorBarsPattern, VideoGenericPHY, VideoTimingGenerator
from shared.video.simulation import Count, Platform, watch

MODE, WIDTH, HEIGHT, SIDE = "640x480@60Hz", 640, 480, 64


class Bounce(Module):
    """A white square with a black edge on top of a picture, one step further in every picture"""
    def __init__(self, timing, picture, source, width=WIDTH, height=HEIGHT, side=SIDE):
        x, y, left, up = Signal(11, reset=100), Signal(11, reset=60), Signal(), Signal()
        px, py = Signal(11), Signal(11)
        dx, dy = Signal(12), Signal(12)
        self.comb += [
            timing.connect(picture.vtg_sink),
            picture.source.connect(source, omit={"r", "g", "b"}),
            source.r.eq(picture.source.r), source.g.eq(picture.source.g), source.b.eq(picture.source.b),
            dx.eq(px - x), dy.eq(py - y),
            If((dx < side) & (dy < side),
                source.r.eq(0xff), source.g.eq(0xff), source.b.eq(0xff),
                If((dx < 6) | (dy < 6) | (dx >= side - 6) | (dy >= side - 6),
                    source.r.eq(0), source.g.eq(0), source.b.eq(0))),
        ]
        going, vsync = Signal(), Signal()
        self.sync += If(source.valid & source.ready,
            going.eq(source.de), vsync.eq(source.vsync),
            If(source.de, px.eq(px + 1)).Else(px.eq(0)),
            If(going & ~source.de, py.eq(py + 1)),
            If(source.vsync & ~vsync,
                py.eq(0),
                If(left, x.eq(x - 4)).Else(x.eq(x + 4)),
                If(up, y.eq(y - 3)).Else(y.eq(y + 3))),
            If(x >= width - side - 4, left.eq(1)), If(x <= 4, left.eq(0)),
            If(y >= height - side - 3, up.eq(1)), If(y <= 3, up.eq(0)))


class Bars(Module):
    def __init__(self, platform):
        pads = platform.request("vga")
        self.submodules.crg = CRG(platform.request("sys_clk"))
        self.submodules.timing = timing = VideoTimingGenerator(MODE)
        self.submodules.bars = bars = ColorBarsPattern()
        self.submodules.phy = phy = VideoGenericPHY(pads)
        self.submodules.bounce = Bounce(timing.source, bars, phy.sink)
        self.submodules.count = Count(pads.vsync)


if __name__ == "__main__":
    platform = Platform()
    watch(Bars(platform), platform, ROOT/"build/video-bars", 25e6)
    print("COLOR BARS OK")
