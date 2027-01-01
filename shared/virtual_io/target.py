# SPDX-License-Identifier: GPL-3.0-or-later
"""Everything a target needs for virtual I/O.

tx, rx    to the PMC's application port, or to a simulated network
video     takes the core's picture, as it is, next to any real video output
usb, hid  the input of real USB devices, and the same with the viewer's added, for MiSTeward. In the clock of the USB core"""
from litex.gen import LiteXModule
from litex.soc.interconnect.packet import Arbiter

from shared.virtual_io import packets
from shared.virtual_io.input import Input
from shared.virtual_io.network import WIDTH, Network, Session
from shared.virtual_io.video import Video


class VirtualIO(LiteXModule):
    def __init__(self, name, mac_address, sys_clk_freq, turn=0, keys=0, video_freq=None, video_cd="sys", input_cd="sys"):
        self.network = network = Network(mac_address, sys_clk_freq)
        self.session = session = Session(network, name, turn, keys, sys_clk_freq)
        self.picture = picture = Video(session, video_freq or sys_clk_freq, video_cd)
        self.input = Input(session, input_cd)
        port = network.udp.crossbar.get_port(packets.PORT, dw=WIDTH)
        self.arbiter = Arbiter([session.source, picture.source], port.sink)
        self.comb += port.source.connect(session.sink)
        self.tx, self.rx, self.video = network.tx, network.rx, picture.sink
        self.usb, self.hid = self.input.usb, self.input.hid
