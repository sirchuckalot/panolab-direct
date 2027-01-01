# SPDX-License-Identifier: GPL-3.0-or-later
"""The target's side of the network: LiteEth's ARP, IP and UDP on a stream of Ethernet frames, 32 bits wide.

`tx` and `rx` fit the PMC's app_tx and app_rx, or LiteEth's MAC in a simulation. It knows neither of them. The blocks are
put together as in shared/pmc/core.py, and the PMC's DHCPAddress gets the address.
"""
from migen import Case, Cat, If, Signal

from litex.gen import LiteXModule
from litex.soc.interconnect import stream
from liteeth.common import eth_phy_description, eth_udp_user_description, udp_protocol
from liteeth.core.arp import LiteEthARP
from liteeth.core.ip import LiteEthIP
from liteeth.core.udp import LiteEthUDPCrossbar, LiteEthUDPRX, LiteEthUDPTX
from liteeth.mac.common import LiteEthMACCrossbar, LiteEthMACDepacketizer, LiteEthMACPacketizer

from shared.pmc.dhcp import DHCPAddress
from shared.virtual_io import packets

WIDTH = 32


def packet_bytes(fields, **values):
    """The packet's bytes in the order of sending. A value is a number or a Signal"""
    return [value[8*i:8*(i + 1)] if isinstance(value, Signal) else (value >> 8*i) & 0xff
            for value, count in ((values[name], count) for name, count in fields) for i in reversed(range(count))]


class Network(LiteXModule):
    def __init__(self, mac_address, sys_clk_freq):
        self.tx = stream.Endpoint(eth_phy_description(WIDTH))
        self.rx = stream.Endpoint(eth_phy_description(WIDTH))
        self.ip_address = ip_address = Signal(32)
        self.address_valid = Signal()

        # # #

        # What LiteEth's ARP and IP expect of a MAC, without the MAC
        self.mac = mac = LiteXModule()
        mac.crossbar = LiteEthMACCrossbar(WIDTH)
        mac.packetizer = LiteEthMACPacketizer(WIDTH)
        mac.depacketizer = LiteEthMACDepacketizer(WIDTH)
        mac.tx_buffer = stream.Buffer(eth_phy_description(WIDTH), pipe_valid=True, pipe_ready=True)
        mac.rx_buffer = stream.Buffer(eth_phy_description(WIDTH), pipe_valid=True, pipe_ready=True)
        self.comb += [
            mac.crossbar.master.source.connect(mac.packetizer.sink),
            mac.packetizer.source.connect(mac.tx_buffer.sink),
            mac.tx_buffer.source.connect(self.tx),
            self.rx.connect(mac.rx_buffer.sink),
            mac.rx_buffer.source.connect(mac.depacketizer.sink),
            mac.depacketizer.source.connect(mac.crossbar.master.sink),
        ]

        self.arp = LiteEthARP(mac, mac_address, ip_address, sys_clk_freq, entries=1, dw=WIDTH)
        self.ip = LiteEthIP(mac, mac_address, ip_address, self.arp.table, with_broadcast=True, dw=WIDTH)
        self.ip.crossbar.with_pipelining = True
        self.udp = udp = LiteXModule()
        udp.tx = LiteEthUDPTX(ip_address, WIDTH)
        udp.rx = LiteEthUDPRX(ip_address, WIDTH)
        udp.rx_buffer = stream.Buffer(eth_udp_user_description(WIDTH), pipe_valid=True, pipe_ready=True)
        udp.crossbar = LiteEthUDPCrossbar(WIDTH)
        udp.crossbar.with_pipelining = True
        port = self.ip.crossbar.get_port(udp_protocol, WIDTH)
        self.comb += [
            udp.crossbar.master.source.connect(udp.tx.sink),
            udp.tx.source.connect(port.sink),
            port.source.connect(udp.rx.sink),
            udp.rx.source.connect(udp.rx_buffer.sink),
            udp.rx_buffer.source.connect(udp.crossbar.master.sink),
        ]
        self.dhcp = DHCPAddress(udp, mac_address, sys_clk_freq)
        self.comb += [ip_address.eq(self.dhcp.ip_address), self.address_valid.eq(self.dhcp.address_valid)]


class Hello(LiteXModule):
    """Answers each hello with the status. A hello that comes while the last answer is on its way gets none"""
    def __init__(self, network, name, sys_clk_freq):
        self.answered = Signal()            # One clock for each answer

        # # #

        port = network.udp.crossbar.get_port(packets.PORT, dw=WIDTH)
        ticks, milliseconds, hellos = Signal(max=sys_clk_freq//1000), Signal(32), Signal(32)
        self.sync += [
            ticks.eq(ticks + 1),
            If(ticks == sys_clk_freq//1000 - 1, ticks.eq(0), milliseconds.eq(milliseconds + 1))]

        # In
        rx, word, good = port.source, Signal(2), Signal()
        first = packets.pack(packets.HELLO_FIELDS, magic=packets.MAGIC, version=packets.VERSION, kind=packets.HELLO, number=0)
        expected = [int.from_bytes(first[:4], "little"), int.from_bytes(first[4:6], "little")]
        number, wanted, accept = Signal(16), Signal(), Signal()
        peer_address, peer_port = Signal(32), Signal(16)
        self.comb += [
            rx.ready.eq(1),
            accept.eq(rx.valid & rx.last & (word == 1) & good & (rx.data[:16] == expected[1]) & (rx.error == 0) &
                      (rx.length == packets.size(packets.HELLO_FIELDS)) & network.address_valid & ~wanted)]
        self.sync += [
            If(rx.valid,
                If(word == 0, good.eq((rx.data == expected[0]) & (rx.error == 0))),
                If(rx.last, word.eq(0)).Elif(word != 2, word.eq(word + 1))),
            If(accept,
                wanted.eq(1), hellos.eq(hellos + 1),
                number.eq(Cat(rx.data[24:32], rx.data[16:24])),
                peer_address.eq(rx.ip_address), peer_port.eq(rx.src_port)),
            If(self.answered, wanted.eq(0))]

        # Out
        tx, length = port.sink, packets.size(packets.STATUS_FIELDS)
        text = int.from_bytes(name.encode("ascii").ljust(16, b"\0")[:16], "big")
        now = Signal(32)
        data = packet_bytes(packets.STATUS_FIELDS, magic=packets.MAGIC, version=packets.VERSION, kind=packets.STATUS, number=number,
                     address=network.ip_address, milliseconds=now, hellos=hellos, name=text)
        count = Signal(max=length//4)
        self.comb += [
            tx.valid.eq(wanted),
            tx.last.eq(count == length//4 - 1),
            tx.be.eq(0xf), tx.length.eq(length),
            tx.ip_address.eq(peer_address), tx.dst_port.eq(peer_port), tx.src_port.eq(packets.PORT),
            Case(count, {i: [tx.data[8*j:8*(j + 1)].eq(data[4*i + j]) for j in range(4)] for i in range(length//4)}),
            self.answered.eq(tx.valid & tx.ready & tx.last)]
        self.sync += [
            If(accept, now.eq(milliseconds)),
            If(tx.valid & tx.ready, count.eq(count + 1), If(tx.last, count.eq(0)))]
