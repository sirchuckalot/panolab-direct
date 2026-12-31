# SPDX-License-Identifier: GPL-3.0-or-later
"""A core's picture for the window: two pictures of memory, turned upright if the monitor stood on its side, larger if
wanted, with a black margin, because some desktops cover the edge of a window. The core may send its dots at any pace,
the window gets one in every clock."""
from migen import If, Memory, Module, Signal


class Screen(Module):
    def __init__(self, pads, ce, de, vs, r, g, b, width, height, turned=False, scale=1, margin=8):
        """The window needs one clock per dot and a few more, so a picture of the core must take longer than that"""
        memory = Memory(24, 1 << 18)
        write, read = memory.get_port(write_capable=True), memory.get_port()
        self.specials += memory, write, read
        x, y, bank, was_de, was_vs = Signal(9), Signal(8), Signal(), Signal(), Signal()
        wide, high = (height, width) if turned else (width, height)
        px, py = Signal(11), Signal(11)                 # In the window
        ox, oy, sx, sy = Signal(9), Signal(9), Signal(3), Signal(3)     # In the picture, and how often a dot was repeated
        run, gap, end, inside, shown, begin = Signal(), Signal(4), Signal(4), Signal(), Signal(), Signal()
        row = (py >= margin) & (py < margin + high*scale)
        self.comb += [
            write.adr[:9].eq(x), write.adr[9:17].eq(y), write.adr[17].eq(bank), write.dat_w[:8].eq(r), write.dat_w[8:16].eq(g),
            write.dat_w[16:].eq(b), write.we.eq(ce & de),
            read.adr[17].eq(~bank),
            If(turned, read.adr[:9].eq(oy), read.adr[9:17].eq(height - 1 - ox)).Else(read.adr[:9].eq(ox), read.adr[9:17].eq(oy)),
            begin.eq(vs & ~was_vs),
            inside.eq(run & (gap == 0) & row & (px >= margin) & (px < margin + wide*scale)),
            If(shown, pads.r.eq(read.dat_r[:8]), pads.g.eq(read.dat_r[8:16]), pads.b.eq(read.dat_r[16:])),
            pads.hsync.eq(gap != 0), pads.vsync.eq(end != 0),
        ]
        self.sync += [
            was_vs.eq(vs),
            If(ce, was_de.eq(de), If(de, x.eq(x + 1)).Else(x.eq(0), If(was_de, y.eq(y + 1)))),
            pads.de.eq(run & (gap == 0)), shown.eq(inside),
            If(end != 0, end.eq(end - 1)),
            If(gap != 0, gap.eq(gap - 1)),
            If(inside, sx.eq(sx + 1), If(sx == scale - 1, sx.eq(0), ox.eq(ox + 1))),
            If(run & (gap == 0),
                px.eq(px + 1),
                If(px == wide*scale + 2*margin - 1,
                    px.eq(0), ox.eq(0), gap.eq(8), py.eq(py + 1),
                    If(row, sy.eq(sy + 1), If(sy == scale - 1, sy.eq(0), oy.eq(oy + 1))),
                    If(py == high*scale + 2*margin - 1, run.eq(0), end.eq(15), gap.eq(0)))),
            If(begin, x.eq(0), y.eq(0), bank.eq(~bank), run.eq(1), px.eq(0), py.eq(0), ox.eq(0), oy.eq(0), sx.eq(0), sy.eq(0)),
        ]
