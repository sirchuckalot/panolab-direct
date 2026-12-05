# SPDX-License-Identifier: GPL-3.0-or-later
"""PRP native LiteX terminal integration, with explicit pinned font input."""
from migen import ClockDomainsRenamer
from litex.gen import LiteXModule
from litex.soc.cores.video import VideoTimingGenerator, VideoTerminal, import_bdf_font
from litex.soc.interconnect import stream
from boards.pano_g2_rev_b.video import MODE

def load_terminal_font(paths):
    # Explicitly supply native imported rows, avoiding VideoTerminal's
    # fallback network fetch. Source registry verifies the BDF/license.
    source=paths["terminus-font"]/"contrib/terminus/ter-u16b.bdf"
    rows=import_bdf_font(str(source))
    if len(rows)!=4096 or any(not 0<=v<=255 for v in rows):
        raise ValueError("expected native 256-character 8x16 terminal font")
    if any(rows[32*16:33*16]) or not any(rows[65*16:66*16]):
        raise ValueError("invalid space or A glyph")
    return rows

class NativeTerminalMirror(LiteXModule):
    """Same accepted-UART-byte tap as native SoCCore.add_video_terminal.

    This minimal local wiring is required because the pinned native helper
    does not expose the font argument. Do not change upstream.
    The display is observational only: if its FIFO is full or clock absent,
    drop only display bytes, never drive CPU or crossover flow control.
    """
    def __init__(self,uart,phy_sink,font,clock_domain="video"):
        self.vtg=ClockDomainsRenamer(clock_domain)(VideoTimingGenerator(MODE))
        self.terminal=ClockDomainsRenamer(clock_domain)(VideoTerminal(
            hres=800,vres=600,visible_cols=100,font=font,destructive_cr=False))
        # One bounded native FIFO absorbs initial screen clear/burst
        # output. It is not a second terminal/transport protocol.
        self.uart_cdc=cdc=stream.ClockDomainCrossing([("data",8)],
            cd_from="sys",cd_to=clock_domain,depth=256)
        tx=uart.tx_fifo.source
        self.comb += [
            self.vtg.source.connect(self.terminal.vtg_sink),
            cdc.sink.valid.eq(tx.valid & tx.ready),
            cdc.sink.data.eq(tx.data),
            cdc.source.connect(self.terminal.uart_sink),
            self.terminal.source.connect(phy_sink)]
