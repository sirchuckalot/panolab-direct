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
    """The packet's bytes in the order of sending. A value is a number or a signal"""
    return [value[8*i:8*(i + 1)] if not isinstance(value, int) else (value >> 8*i) & 0xff
            for value, count in ((values[name], count) for name, count in fields) for i in reversed(range(count))]


def send_word(endpoint, count, data):
    """Puts word number `count` of the packet on the stream"""
    return Case(count, {i: [endpoint.data[8*j:8*(j + 1)].eq(data[4*i + j]) for j in range(4)] for i in range(len(data)//4)})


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


class Session(LiteXModule):
    """Who is watching. Answers each hello with the status, and remembers the viewer until its hellos stop"""
    def __init__(self, network, name, turn, keys, sys_clk_freq):
        self.sink = rx = stream.Endpoint(eth_udp_user_description(WIDTH))
        self.source = tx = stream.Endpoint(eth_udp_user_description(WIDTH))
        self.active = active = Signal()
        self.address, self.port = Signal(32), Signal(16)    # The viewer's
        self.every = every = Signal(4)                      # As in the hello, 0 without a viewer
        self.pictures, self.dropped = Signal(32), Signal(32)
        self.answered = Signal()                            # One clock for each answer
        self.begin = Signal()                               # One clock for a new viewer, with its first state

        # # #

        tick, ticks, milliseconds = Signal(), Signal(max=sys_clk_freq//1000), Signal(32)
        self.comb += tick.eq(ticks == sys_clk_freq//1000 - 1)
        self.sync += ticks.eq(ticks + 1), If(tick, ticks.eq(0), milliseconds.eq(milliseconds + 1))

        # In. A hello that comes while the last answer is on its way gets none
        first = packets.hello(0)
        magic, version = int.from_bytes(first[:4], "little"), first[4]
        words = packets.size(packets.HELLO_FIELDS)//4
        word, good, kind, number = Signal(max=words + 1), Signal(), Signal(8), Signal(16)
        state, last = Signal(32*(words - 2)), Signal(32*(words - 2))      # What follows the first two words
        wanted, accept, ours = Signal(), Signal(), Signal()
        hellos, left = Signal(32), Signal(max=1001)
        to_address, to_port, busy = Signal(32), Signal(16), Signal()
        self.comb += [
            rx.ready.eq(1),
            accept.eq(rx.valid & rx.last & (word == words - 1) & good & (rx.error == 0) & (rx.length == packets.size(packets.HELLO_FIELDS)) &
                      ((kind == packets.HELLO) | (kind == packets.BYE)) & network.address_valid & ~wanted),
            # A new viewer from the same computer takes over. One from another computer has to wait
            ours.eq(~active | (rx.ip_address == self.address)),
            self.answered.eq(tx.valid & tx.ready & tx.last)]
        self.sync += [
            If(rx.valid,
                If(word == 0, good.eq((rx.data == magic) & (rx.error == 0))),
                If(word == 1,
                    If((rx.data[:8] != version) | (rx.error != 0), good.eq(0)),
                    kind.eq(rx.data[8:16]), number.eq(Cat(rx.data[24:32], rx.data[16:24]))),
                If(rx.last, word.eq(0)).Elif(word != words, word.eq(word + 1)),
                state.eq(Cat(state[32:], rx.data))),
            self.begin.eq(0),
            If(tick & active, left.eq(left - 1), If(left == 1, active.eq(0), every.eq(0))),
            If(accept,
                wanted.eq(1), hellos.eq(hellos + 1), busy.eq(~ours),
                to_address.eq(rx.ip_address), to_port.eq(rx.src_port),
                If(ours,
                    self.address.eq(rx.ip_address), self.port.eq(rx.src_port), left.eq(1000),
                    active.eq(kind == packets.HELLO), every.eq(0),
                    If(kind == packets.HELLO, every.eq(Cat(state[32:], rx.data)[:4]), last.eq(Cat(state[32:], rx.data)),
                        self.begin.eq(~active)))),
            If(self.answered, wanted.eq(0))]

        # What the viewer wants, by the names of the hello
        places, at = {}, -packets.size(packets.START)
        for field, size in packets.HELLO_FIELDS:
            places[field] = [last[8*i:8*(i + 1)] for i in reversed(range(at, at + size))] if at >= 0 else None
            at += size
        self.field = lambda field: Cat(*places[field])

        # Out
        length = packets.size(packets.STATUS_FIELDS)
        now, answer, count = Signal(32), Signal(16), Signal(max=length//4)
        data = packet_bytes(packets.STATUS_FIELDS, magic=packets.MAGIC, version=packets.VERSION, kind=packets.STATUS, number=answer,
                            address=network.ip_address, milliseconds=now, hellos=hellos, pictures=self.pictures,
                            dropped=self.dropped, busy=Cat(busy, Signal(7)), turn=turn, keys=keys, spare=0,
                            name=int.from_bytes(name.encode("ascii").ljust(16, b"\0")[:16], "big"))
        self.comb += [
            tx.valid.eq(wanted), tx.last.eq(count == length//4 - 1), tx.be.eq(0xf), tx.length.eq(length),
            tx.ip_address.eq(to_address), tx.dst_port.eq(to_port), tx.src_port.eq(packets.PORT),
            send_word(tx, count, data)]
        self.sync += [
            If(accept, now.eq(milliseconds), answer.eq(number)),
            If(tx.valid & tx.ready, count.eq(count + 1), If(tx.last, count.eq(0)))]
