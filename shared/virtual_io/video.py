# SPDX-License-Identifier: GPL-3.0-or-later
"""A core's picture as RTP packets: LiteX's video stream in, UDP out. Nothing in here belongs to one board or core.

No picture is stored. Each line gets its number, and the buffer holds about 4 KB of them. When the network is too slow,
whole packets are left out. The core is never stopped.
"""
from migen import Cat, ClockDomainsRenamer, FSM, If, NextState, NextValue, Signal
from migen.genlib.cdc import MultiReg

from litex.gen import LiteXModule
from litex.soc.cores.video import video_data_layout
from litex.soc.interconnect import stream
from liteeth.common import eth_udp_user_description
from liteeth.fifo import PacketDropFIFO
from liteeth.mac.crc import LiteEthMACCRCEngine

from shared.virtual_io import packets
from shared.virtual_io.network import WIDTH, packet_bytes, send_word

# Between the two halves. One more word follows the dots and ends the packet. The parameters count in that word
PIECE = stream.EndpointDescription([("data", WIDTH)], [
    ("end", 1), ("stamp", 32), ("line", 16), ("offset", 16), ("length", 16), ("marker", 1)])


class Capture(LiteXModule):
    """In the clock of the picture, `freq`. It takes dots at any pace, up to one in each clock"""
    def __init__(self, freq):
        self.sink = sink = stream.Endpoint(video_data_layout)
        self.source = source = stream.Endpoint(PIECE)       # Never waits for ready
        self.every = Signal(4)

        # # #

        on, skipped, was_de, was_vsync = Signal(), Signal(4), Signal(), Signal()
        x, y, dots, width, height = Signal(16), Signal(16), Signal(max=packets.DOTS + 1), Signal(16), Signal(16)
        dot, split, line_end, begin = Signal(), Signal(), Signal(), Signal()
        self.comb += [
            sink.ready.eq(1),
            dot.eq(sink.valid & sink.de & on),
            split.eq(dot & (dots == packets.DOTS - 1)),
            line_end.eq(sink.valid & ~sink.de & was_de & on),
            begin.eq(sink.valid & sink.vsync & ~was_vsync)]

        # The target's time in 1/90000 s, as RTP wants it
        part, now, stamp = Signal(max=freq), Signal(32), Signal(32)
        self.sync += If(part >= freq - 90000, part.eq(part + 90000 - freq), now.eq(now + 1)).Else(part.eq(part + 90000))

        # CRC-32 of the picture
        self.crc = crc = LiteEthMACCRCEngine(24, 32, 0x04c11db7)
        state = Signal(32, reset=0xffffffff)
        self.comb += [crc.data.eq(Cat(sink.r, sink.g, sink.b)), crc.crc_prev.eq(state)]
        check = Cat(*reversed([~state[i] for i in range(32)]))

        # Four dots become three words. `keep` holds the bytes that wait for the next dot
        keep, rest, close = Signal(24), Signal(), Signal()
        piece = {name: Signal(size) for name, size in dict(line=16, offset=16, length=16, marker=1).items()}
        end, end_check, end_width, end_height, end_stamp = Signal(2), Signal(32), Signal(16), Signal(16), Signal(32)
        big = lambda value: Cat(value[8:], value[:8])       # The high byte goes first
        self.comb += [
            source.stamp.eq(stamp),
            *(getattr(source, name).eq(value) for name, value in piece.items()),
            If(dot & (x[:2] != 0),
                source.valid.eq(1),
                If(x[:2] == 1, source.data.eq(Cat(keep[:24], sink.r)))
                .Elif(x[:2] == 2, source.data.eq(Cat(keep[:16], sink.r, sink.g)))
                .Else(source.data.eq(Cat(keep[:8], sink.r, sink.g, sink.b)))
            ).Elif(rest,
                source.valid.eq(1), source.data.eq(keep)
            ).Elif(close,
                source.valid.eq(1), source.last.eq(1)
            ).Elif(end != 0,
                source.valid.eq(1), source.last.eq(end == 3),
                source.end.eq(1), source.stamp.eq(end_stamp), source.line.eq(0), source.offset.eq(0),
                source.length.eq(packets.size(packets.END_FIELDS)), source.marker.eq(0),
                If(end == 1, source.data.eq(Cat(*[end_check[i:i + 8] for i in (24, 16, 8, 0)])))
                .Else(source.data.eq(Cat(big(end_width), big(end_height)))))]
        self.sync += [
            If(sink.valid, was_de.eq(sink.de), was_vsync.eq(sink.vsync)),
            If(~(dot & (x[:2] != 0)),
                If(rest, rest.eq(0)).Elif(close, close.eq(0)).Elif(end != 0, end.eq(end + 1))),
            If(dot,
                x.eq(x + 1), dots.eq(dots + 1), state.eq(crc.crc_next),
                If(x[:2] == 0, keep.eq(Cat(sink.r, sink.g, sink.b)))
                .Elif(x[:2] == 1, keep.eq(Cat(sink.g, sink.b)))
                .Else(keep.eq(sink.b))),
            If(split,
                close.eq(1), dots.eq(0),
                piece["line"].eq(y), piece["offset"].eq(x - (packets.DOTS - 1)), piece["length"].eq(3*packets.DOTS),
                piece["marker"].eq((y == height - 1) & (x == width - 1))),
            If(line_end,
                If(dots != 0,
                    rest.eq(x[:2] != 0), close.eq(1),
                    piece["line"].eq(y), piece["offset"].eq(x - dots), piece["length"].eq(dots + (dots << 1)),
                    piece["marker"].eq(y == height - 1)),
                dots.eq(0), x.eq(0), y.eq(y + 1), width.eq(x)),
            If(begin,
                If(on & (y != 0),
                    end.eq(1), end_check.eq(check), end_width.eq(width), end_height.eq(y), end_stamp.eq(stamp), height.eq(y)),
                x.eq(0), y.eq(0), dots.eq(0), state.eq(0xffffffff), stamp.eq(now),
                on.eq(0), skipped.eq(0),
                If(self.every != 0,
                    If(skipped + 1 >= self.every, on.eq(1)).Else(skipped.eq(skipped + 1))))]


class Sender(LiteXModule):
    """The lines wait here for the network, then leave with their headers"""
    def __init__(self, session, depth=1024):
        self.sink = sink = stream.Endpoint(PIECE)
        self.source = tx = stream.Endpoint(eth_udp_user_description(WIDTH))

        # # #

        self.fifo = fifo = PacketDropFIFO(PIECE, depth, param_depth=16)
        line = fifo.source
        self.comb += [sink.connect(fifo.sink), fifo.discard.eq(~session.active)]
        self.sync += [
            If(fifo.drop & session.active, session.dropped.eq(session.dropped + 1)),
            If(sink.valid & sink.last & sink.end, session.pictures.eq(session.pictures + 1))]

        sequence, count, words = Signal(32), Signal(max=packets.DOTS), Signal(14)
        header = packet_bytes(packets.RTP_FIELDS, flags=0x80, type=Cat(line.end, Signal(4), 1, 1, line.marker), sequence=sequence[:16],
                              stamp=line.stamp, source=0x504c5649, sequence_high=sequence[16:], length=line.length,
                              line=line.line, offset=line.offset)
        to_address, to_port = Signal(32), Signal(16)
        self.comb += [
            words.eq(line.length[2:] + (line.length[:2] != 0)),
            tx.be.eq(0xf), tx.length.eq(packets.size(packets.RTP_FIELDS) + Cat(0, 0, words)),
            tx.ip_address.eq(to_address), tx.dst_port.eq(to_port), tx.src_port.eq(packets.PORT)]
        self.fsm = fsm = FSM(reset_state="WAIT")
        fsm.act("WAIT",
            NextValue(count, 0), NextValue(to_address, session.address), NextValue(to_port, session.port),
            If(line.valid, NextState("HEADER")))
        fsm.act("HEADER",
            tx.valid.eq(1),
            send_word(tx, count[:3], header),
            If(tx.ready, NextValue(count, count + 1), If(count == len(header)//4 - 1, NextValue(count, 0), NextState("DOTS"))))
        fsm.act("DOTS",
            tx.valid.eq(line.valid), line.ready.eq(tx.ready),
            tx.data.eq(line.data), tx.last.eq(count == words - 1),
            If(tx.valid & tx.ready, NextValue(count, count + 1), If(tx.last, NextState("CLOSE"))))
        fsm.act("CLOSE",
            line.ready.eq(1),
            If(line.valid & line.last, NextValue(sequence, sequence + 1), NextState("WAIT")))


class Video(LiteXModule):
    """Both halves. The picture may have a clock of its own, `cd` with `freq`. The system clock must not be slower"""
    def __init__(self, session, freq, cd="sys"):
        self.capture = capture = ClockDomainsRenamer(cd)(Capture(freq))
        self.sender = sender = Sender(session)
        self.cdc = cdc = stream.ClockDomainCrossing(PIECE, cd_from=cd, cd_to="sys", depth=16)
        self.sink, self.source = capture.sink, sender.source
        self.comb += [capture.source.connect(cdc.sink), cdc.source.connect(sender.sink)]
        if cd == "sys":
            self.comb += capture.every.eq(session.every)
        else:
            self.specials += MultiReg(session.every, capture.every, cd)
