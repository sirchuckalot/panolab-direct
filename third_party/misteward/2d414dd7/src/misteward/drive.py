# This file is part of MiSTeward.
# SPDX-License-Identifier: GPL-3.0-or-later
"""A USB drive for the CPU: SCSI commands in registers, data straight into memory or straight to the MiSTer core.

The other side is the msc_* port of usb_hid_host. Bytes from the drive pass a LiteX width converter and a LiteX DMA
writer, or the mover in mister.py. The CPU only gives the command and waits.
"""
from migen import Cat, Mux, ResetInserter

from litex.gen import LiteXModule
from litex.soc.cores.dma import WishboneDMAWriter
from litex.soc.interconnect import stream, wishbone
from litex.soc.interconnect.csr import CSRField, CSRStatus, CSRStorage

from misteward.mister import Mover


class Drive(LiteXModule):
    def __init__(self, port, wide, address_width=32):
        self.cdb0    = CSRStorage(32, description="SCSI command, first byte in bits 7:0")
        self.cdb1    = CSRStorage(32)
        self.cdb2    = CSRStorage(32)
        self.cdb_len = CSRStorage(5)
        self.address = CSRStorage(32, description="Where the data goes, a multiple of 4")
        self.length  = CSRStorage(32, description="Bytes from the drive, a multiple of 4, or 0")
        self.to_core = CSRStorage(description="1 sends the data to the MiSTer core, 0 to memory")
        self.skip    = CSRStorage(9,  description="To the core: bytes to leave out at the start")
        self.count   = CSRStorage(32, description="To the core: bytes to send after that. The rest is left out")
        self.go      = CSRStorage(description="Hold at 1 until done. 0 ends or cancels the command")
        self.state   = CSRStatus(fields=[
            CSRField("ready",  size=1, description="A drive is there"),
            CSRField("done",   size=1, description="The command has ended"),
            CSRField("status", size=2, description="0 good, 1 refused by the drive, 2 USB failure"),
            CSRField("stored", size=1, description="All data has arrived")])
        self.residue = CSRStatus(32, description="Bytes that did not come")
        self.moved   = CSRStatus(32, description="To the core: bytes sent by this command")

        # # #

        go, to_core = self.go.storage, self.to_core.storage
        self.bus = wishbone.Interface(data_width=32, address_width=address_width, addressing="word")
        self.converter = converter = ResetInserter()(stream.Converter(8, 32))
        self.dma = dma = WishboneDMAWriter(self.bus, with_byteswap=False)
        dma.add_ctrl(ready_on_idle=0)
        self.mover = mover = Mover(wide)
        self.comb += [
            port.req.eq(go),
            port.cdb.eq(Cat(self.cdb0.storage, self.cdb1.storage, self.cdb2.storage)),
            port.cdb_len.eq(self.cdb_len.storage),
            getattr(port, "in").eq(1),                                  # Only reading, so far
            port.len.eq(self.length.storage),

            converter.reset.eq(~go),
            converter.sink.valid.eq(port.rx_valid & ~to_core),
            converter.sink.data.eq(port.rx_data),
            mover.sink.valid.eq(port.rx_valid & to_core),
            mover.sink.data.eq(port.rx_data),
            port.rx_ready.eq(Mux(to_core, mover.sink.ready, converter.sink.ready)),
            converter.source.connect(dma.sink, keep={"valid", "ready", "data"}),

            dma.base.eq(self.address.storage),
            dma.length.eq(self.length.storage),
            dma.enable.eq(go & ~to_core),

            mover.go.eq(go & to_core),
            mover.length.eq(self.length.storage),
            mover.skip.eq(self.skip.storage),
            mover.count.eq(self.count.storage),
            self.moved.status.eq(mover.moved),

            self.state.fields.ready.eq(port.ready),
            self.state.fields.done.eq(port.done),
            self.state.fields.status.eq(port.status),
            self.state.fields.stored.eq(Mux(to_core, mover.done, dma.done & ~dma.error)),
            self.residue.status.eq(port.residue),
        ]
