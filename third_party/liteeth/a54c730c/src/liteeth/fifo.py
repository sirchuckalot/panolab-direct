#
# This file is part of LiteEth.
#
# Copyright (c) 2026 Scott Torborg <scott@quadraturecat.com>
# SPDX-License-Identifier: BSD-2-Clause

from migen import *

from litex.gen import *

from litex.soc.interconnect import stream

# Packet Drop FIFO ---------------------------------------------------------------------------------

class PacketDropFIFO(LiteXModule):
    """Store complete packets, dropping overflowed or explicitly discarded packets.

    Assert ``discard`` with any valid input beat to reject its whole packet. The input remains ready
    through ``last`` by default; no part of a rejected packet is exposed.
    compact_bytes stores only data and last, rejecting any byte with
    error or be != 1 and regenerating first at committed packet boundaries.
    backpressure waits for storage rather than dropping on congestion;
    the producer must bound each packet to payload_depth words.
    """
    def __init__(self, layout, payload_depth, param_depth=4, *, compact_bytes=False, backpressure=False):
        self.sink   = sink   = stream.Endpoint(layout)
        self.source = source = stream.Endpoint(layout)
        self.discard = Signal() # Reject the current packet.
        self.drop   = Signal() # For diagnostics, pulsed per packet dropped.

        # # #

        assert payload_depth == 2**log2_int(payload_depth), "payload_depth must be a power of two."
        addr_bits = log2_int(payload_depth)

        param_layout = sink.description.param_layout
        if param_layout == []:
            param_layout = [("dummy", 1)]
        self.param_fifo = param_fifo = stream.SyncFIFO(
            stream.EndpointDescription(param_layout=param_layout), param_depth)

        if compact_bytes:
            if sink.description.payload_layout != [("data", 8), ("be", 1), ("error", 1)]:
                raise ValueError("compact FIFO requires byte data/be/error layout")
            data_bits = 8
            stored = Cat(sink.data, sink.last)
            discard = self.discard | sink.error | ~sink.be
        else:
            data_bits = len(sink.payload.raw_bits())
            stored = Cat(sink.payload.raw_bits(), sink.first, sink.last)
            discard = self.discard
        mem = Memory(data_bits + (1 if compact_bytes else 2), payload_depth)
        wr_port = mem.get_port(write_capable=True)
        rd_port = mem.get_port(has_re=True)
        self.specials += mem, wr_port, rd_port

        wr_ptr     = Signal(addr_bits + 1) # Next slot to write, uncommitted words included.
        commit_ptr = Signal(addr_bits + 1) # One past the last committed word.
        rd_ptr     = Signal(addr_bits + 1) # Next word to fetch out of the memory.
        out_valid  = Signal()              # rd_port.dat_r holds a fetched word.
        used       = Signal(addr_bits + 1)
        full       = Signal()
        overflow   = Signal()              # This packet has already lost a word.
        invalid    = Signal()              # This packet has been explicitly discarded.
        commit     = Signal()
        fetch      = Signal()

        self.comb += [
            used.eq(wr_ptr - (rd_ptr - out_valid)),
            full.eq(used == payload_depth),
            sink.ready.eq((~full & param_fifo.sink.ready) if backpressure else 1),
        ]

        accepted = sink.valid & sink.ready

        # Write side
        # ----------
        self.comb += [
            wr_port.adr.eq(wr_ptr[:addr_bits]),
            wr_port.dat_w.eq(stored),
            wr_port.we.eq(accepted & ~overflow & ~full),
            # Keep the packet only if every word of it was stored with parameters.
            commit.eq(accepted & sink.last & ~overflow & ~full &
                ~invalid & ~discard & param_fifo.sink.ready),
            sink.connect(param_fifo.sink, keep=set([e[0] for e in param_layout])),
            param_fifo.sink.valid.eq(commit),
            param_fifo.sink.last.eq(1),
            self.drop.eq(accepted & sink.last & ~commit),
        ]
        self.sync += [
            If(accepted,
                invalid.eq(invalid | discard),
                If(~overflow & ~full,
                    wr_ptr.eq(wr_ptr + 1),
                ).Else(
                    overflow.eq(1),
                ),
                If(sink.last,
                    overflow.eq(0),
                    invalid.eq(0),
                    If(commit,
                        commit_ptr.eq(wr_ptr + 1),
                    ).Else(
                        # Rewind: as far as the read side knows, this packet never arrived.
                        wr_ptr.eq(commit_ptr),
                    ),
                ),
            ),
        ]

        # Read side
        # ---------
        self.comb += [
            fetch.eq((rd_ptr != commit_ptr) & (~out_valid | (source.valid & source.ready))),
            rd_port.adr.eq(rd_ptr[:addr_bits]),
            rd_port.re.eq(fetch),
            param_fifo.source.connect(source, omit={"valid", "ready", "first", "last", "dummy"}),
            source.valid.eq(out_valid & param_fifo.source.valid),
            param_fifo.source.ready.eq(source.valid & source.last & source.ready),
        ]
        self.sync += [
            If(fetch,
                rd_ptr.eq(rd_ptr + 1),
                out_valid.eq(1),
            ).Elif(source.valid & source.ready,
                out_valid.eq(0),
            ),
        ]

        if compact_bytes:
            first = Signal(reset=1)
            self.comb += [source.data.eq(rd_port.dat_r[:8]),
                          source.be.eq(1), source.error.eq(0),
                          source.first.eq(first), source.last.eq(rd_port.dat_r[8])]
            self.sync += If(source.valid & source.ready, first.eq(source.last))
        else:
            self.comb += [
                source.payload.raw_bits().eq(rd_port.dat_r[:data_bits]),
                source.first.eq(rd_port.dat_r[data_bits]),
                source.last.eq(rd_port.dat_r[data_bits + 1]),
            ]
