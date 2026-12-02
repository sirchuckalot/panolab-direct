# SPDX-License-Identifier: GPL-3.0-or-later
"""PMC receive admission at the native MAC byte-stream boundary.

Only fixed header fields needed for admission are inspected. LiteEth still
owns all protocol packet processing, checksums and transactions.
"""
from migen import If, Signal, Case, FSM, NextState
from litex.gen import LiteXModule
from liteeth.common import eth_phy_description
from liteeth.fifo import PacketDropFIFO
from litex.soc.interconnect import stream
from .registers import validate_mac, ETHERBONE_PORT


class ManagementAdmission(LiteXModule):
    """Commit only whole admitted L2 frames, never a rejected prefix.

    Input/output are sys-domain L2 frames after MAC FCS/preamble removal.
    The input is always ready. Overflow, bad byte enables and MAC errors
    discard a complete frame. This is destination admission, not peer auth.
    """
    def __init__(self, mac, ip_address, address_valid, depth=2048):
        validate_mac(mac)
        self.sink = sink = stream.Endpoint(eth_phy_description(8))
        self.source = source = stream.Endpoint(eth_phy_description(8))
        # A one-bit generation changes on loss of a lease. A stale frame
        # cannot survive two acquisitions in this ordered FIFO: the next
        # DHCP response must traverse the same queue.
        generation = Signal()
        was_valid = Signal()
        current_generation = Signal()
        self.sync += [was_valid.eq(address_valid), generation.eq(current_generation)]
        self.comb += current_generation.eq(generation ^ (was_valid & ~address_valid))
        description = stream.EndpointDescription(eth_phy_description(8).payload_layout,
            [("lease",1),("generation",1)])
        self.fifo = fifo = PacketDropFIFO(description, depth, compact_bytes=True)
        self.comb += [sink.connect(fifo.sink), fifo.sink.lease.eq(address_valid),
                      fifo.sink.generation.eq(current_generation)]
        # Select once per packet. Complete a packet already presented to
        # the downstream stream, but drain queued old-generation frames.
        self.output = output = FSM(reset_state="CHECK")
        output.act("CHECK", If(fifo.source.valid,
            If((fifo.source.lease == address_valid) &
               (fifo.source.generation == current_generation),
                NextState("PASS")
            ).Else(NextState("DROP"))))
        output.act("PASS", fifo.source.connect(source, omit={"lease", "generation"}),
            If(source.valid & source.ready & source.last, NextState("CHECK")))
        output.act("DROP", fifo.source.ready.eq(1),
            If(fifo.source.valid & fifo.source.last, NextState("CHECK")))
        count = Signal(16)
        frame_lease = Signal()
        frame_generation = Signal()
        dest = Signal(48)
        ethertype = Signal(16)
        version = Signal(8)
        total = Signal(16)
        fragment = Signal(16)
        protocol = Signal(8)
        target = Signal(32)
        sport = Signal(16)
        dport = Signal(16)
        udp_length = Signal(16)
        yiaddr = Signal(32)
        # Header slices are network-order. No protocol processing is
        # duplicated; the native LiteEth parsers still validate headers.
        fields = {}
        for offset, signal, length in [
            (0,dest,6),(12,ethertype,2),(14,version,1),(16,total,2),
            (20,fragment,2),(23,protocol,1),(30,target,4),
            (34,sport,2),(36,dport,2),(38,udp_length,2),(58,yiaddr,4),
        ]:
            for i in range(length):
                fields[offset+i] = signal[8*(length-i-1):8*(length-i)].eq(sink.data)
        self.sync += If(sink.valid & sink.ready,
            If(count == 0, frame_lease.eq(address_valid),
                frame_generation.eq(current_generation)),
            Case(count, fields),
            If(sink.last, count.eq(0)).Elif(count != 0xffff, count.eq(count+1))
        )
        # IPv4 options/fragments are unsupported by the pinned stack.
        # Limit the admitted DHCP exception to BOOTREPLY's address or broadcast.
        local = dest == mac
        broadcast = dest == 0xffffffffffff
        ipv4 = (ethertype == 0x0800) & (version == 0x45) & (protocol == 17) & (
            (fragment & 0xbfff) == 0) & (total >= 29) & (udp_length > 8) & (
            udp_length == total - 20) & (count + 1 >= total + 14)
        arp = (ethertype == 0x0806) & (count + 1 >= 42) & address_valid & (local | broadcast)
        dhcp = ipv4 & ~address_valid & (local | broadcast) & (sport == 67) & (dport == 68) & (
            udp_length >= 248) & ((target == 0xffffffff) | ((yiaddr != 0) & (target == yiaddr)))
        etherbone = ipv4 & address_valid & local & (target == ip_address) & (dport == ETHERBONE_PORT)
        self.comb += fifo.discard.eq((sink.error != 0) | (sink.be != 1) |
            (count == 0xffff) | (sink.last & (~(arp | dhcp | etherbone) |
                (frame_lease != address_valid) | (frame_generation != current_generation))))
