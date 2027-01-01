# SPDX-License-Identifier: GPL-3.0-or-later
"""Everything a target needs for virtual I/O. `tx` and `rx` go to the PMC's application port, or to a simulated network.
`video` takes the core's picture, as it is, next to any real video output."""
from litex.gen import LiteXModule
from litex.soc.interconnect.packet import Arbiter

from shared.virtual_io import packets
from shared.virtual_io.network import WIDTH, Network, Session
from shared.virtual_io.video import Video


class VirtualIO(LiteXModule):
    def __init__(self, name, mac_address, sys_clk_freq, turn=0, video_freq=None, video_cd="sys"):
        self.network = network = Network(mac_address, sys_clk_freq)
        self.session = session = Session(network, name, turn, sys_clk_freq)
        self.picture = picture = Video(session, video_freq or sys_clk_freq, video_cd)
        port = network.udp.crossbar.get_port(packets.PORT, dw=WIDTH)
        self.arbiter = Arbiter([session.source, picture.source], port.sink)
        self.comb += port.source.connect(session.sink)
        self.tx, self.rx, self.video = network.tx, network.rx, picture.sink
