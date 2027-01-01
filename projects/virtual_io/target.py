# SPDX-License-Identifier: GPL-3.0-or-later
"""LiteX's color bars with a bouncing square, as a simulated target for the viewer. Start it with host/target.py"""
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from shared.source_registry import load_project, resolve
sys.path[1:1] = [str(ROOT/"projects/video"), *(str(p) for p in resolve(load_project(Path("projects/virtual_io/project.toml"))).values())]

from migen import CEInserter, Module, Signal
from migen.genlib.io import CRG
from litex.soc.cores.video import ColorBarsPattern, VideoTimingGenerator, video_data_layout
from litex.soc.interconnect import stream
from bars import Bounce
from shared.virtual_io.simulation import Platform, Target, run

FREQ = int(25e6)
MODE, WIDTH, HEIGHT = "320x200@60Hz", 320, 200


class Bars(Module):
    """A dot in every clock. LiteX's bars start again from white when a dot has to wait"""
    def __init__(self):
        self.picture = stream.Endpoint(video_data_layout)
        self.submodules.timing = timing = VideoTimingGenerator(MODE)
        self.submodules.bars = bars = ColorBarsPattern()
        self.submodules.bounce = Bounce(timing.source, bars, self.picture, WIDTH, HEIGHT, 48)
        self.comb += self.picture.ready.eq(1)


class Design(Module):
    def __init__(self, platform):
        self.submodules.crg = CRG(platform.request("sys_clk"))
        self.submodules.bars = bars = CEInserter()(Bars())
        self.submodules.target = target = Target(platform, "color bars", FREQ)
        pace = Signal(2)                        # Works in every fourth clock only, like MiSTer's cores
        self.sync += pace.eq(pace + 1)
        self.comb += [bars.ce.eq(pace == 0), bars.picture.connect(target.video, omit={"valid", "ready"}),
                      target.video.valid.eq(bars.picture.valid & bars.ce)]


if __name__ == "__main__":
    platform = Platform()
    run(Design(platform), platform, ROOT/"build/target-bars", FREQ, "color bars")
