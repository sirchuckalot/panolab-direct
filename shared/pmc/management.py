# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded Etherbone management endpoint, independent of the application bus."""
from migen import If, Signal, FSM, NextState, Cat, Constant, Mux
from litex.gen import LiteXModule
from litex.soc.interconnect import wishbone, stream
from liteeth.frontend.etherbone import LiteEthEtherbone
from liteeth.core.udp import LiteEthUDPUserPort
from liteeth.common import eth_udp_user_description
from liteeth.fifo import PacketDropFIFO
from types import SimpleNamespace
from .registers import PMCRegisters, CSR_BASE, CSR_PAGE_BYTES, ETHERBONE_PORT


class ManagementBus(LiteXModule):
    """Route one Etherbone master to PMC CSRs and an optional designated slave.

    App addresses are byte addresses relative to app_base on the remote side,
    translated to local word addresses on the app side. An application slave
    that times out is quarantined until PMC reset: a delayed ACK cannot satisfy
    a later access. ERR is translated to ACK/all-ones for the pinned Etherbone
    master (which does not terminate on ERR alone).
    """
    def __init__(self, master, common, *, app_bus=None, app_base=None,
                 app_size=None, timeout_cycles=1024):
        if master.data_width != 32 or master.adr_width != 30 or master.addressing != "word":
            raise ValueError("expected 32-bit word-addressed Etherbone master")
        if app_bus is None:
            if app_base is not None or app_size is not None:
                raise ValueError("app window requires a designated slave")
            self.comb += master.connect(common)
            return

        if (app_bus.data_width != 32 or app_bus.addressing != "word" or
            type(app_base) is not int or type(app_size) is not int or
            app_base < CSR_BASE + CSR_PAGE_BYTES or app_base % 4 or
            app_size <= 0 or app_size % 4 or app_base + app_size > 1 << 32 or
            app_size // 4 > 1 << app_bus.adr_width or
            type(timeout_cycles) is not int or timeout_cycles < 2):
            raise ValueError("invalid designated application window or timeout")

        common_sel = Signal()
        app_sel = Signal()
        self.app_quarantined = quarantined = Signal()
        access = wishbone.Interface.like(master)
        self.timeout = timeout = wishbone.Timeout(access, timeout_cycles)
        forward = {"adr", "dat_w", "sel", "we", "cti", "bte"}
        self.comb += [
            common_sel.eq((master.adr >= CSR_BASE//4) &
                          (master.adr < (CSR_BASE + CSR_PAGE_BYTES)//4)),
            app_sel.eq((master.adr >= app_base//4) &
                       (master.adr < (app_base + app_size)//4) & ~quarantined),
            master.connect(common, keep=forward),
            master.connect(access, keep=forward),
            common.cyc.eq(master.cyc & common_sel),
            common.stb.eq(master.stb & common_sel),
            access.cyc.eq(master.cyc & app_sel),
            access.stb.eq(master.stb & app_sel),
            access.connect(app_bus, keep=forward - {"adr"}),
            app_bus.adr.eq(access.adr - app_base//4),
            app_bus.cyc.eq(access.cyc),
            app_bus.stb.eq(access.stb),
            access.ack.eq((app_bus.ack | app_bus.err) & access.cyc & access.stb),
            access.dat_r.eq(app_bus.dat_r),
            If(app_bus.err, access.dat_r.eq(0xffffffff)),
            # Timeout's completion overrides slave response as needed.
            master.err.eq(0),
            If(common_sel,
                master.ack.eq(common.ack & master.cyc & master.stb),
                master.dat_r.eq(common.dat_r),
            ).Elif(app_sel,
                master.ack.eq(access.ack & master.cyc & master.stb),
                master.dat_r.eq(access.dat_r),
            ).Else(
                master.ack.eq(master.cyc & master.stb),
                master.dat_r.eq(0xffffffff),
            ),
        ]
        # Timeout is not a reset of application logic. Keep all later
        # application requests disconnected until a full PMC reset.
        self.sync += If(timeout.error, quarantined.eq(1))


class LeaseBusGate(LiteXModule):
    """Reject new management transactions while the lease is invalid.

    An already admitted bus transaction retains its routing until ACK.
    This avoids aborting an app cycle and misinterpreting a late ACK.
    The downstream router still bounds the app completion time.
    """
    def __init__(self, master, downstream, lease_valid):
        self.fsm = fsm = FSM(reset_state="IDLE")
        self.drained = Signal()
        self.comb += self.drained.eq(~fsm.ongoing("FORWARD"))
        # R5 TRACE: Etherbone address addition through common CSR decode
        # feeds native transaction ready. Capture the full word address
        # on the existing admission cycle, before presenting the cycle.
        # All other Wishbone fields remain stable until completion.
        admitted_address = Signal.like(master.adr)
        self.sync += If(fsm.ongoing("IDLE") & master.cyc & master.stb & lease_valid,
            admitted_address.eq(master.adr))
        fsm.act("IDLE",
            If(master.cyc & master.stb,
                If(lease_valid, NextState("FORWARD")).Else(NextState("DENY"))
            )
        )
        fsm.act("FORWARD",
            master.connect(downstream, omit={"adr"}),
            downstream.adr.eq(admitted_address),
            If(~master.cyc | (master.stb & master.ack), NextState("IDLE"))
        )
        fsm.act("DENY",
            master.ack.eq(master.cyc & master.stb),
            master.dat_r.eq(0xffffffff),
            NextState("IDLE")
        )


class EtherboneAddressAdmission(LiteXModule):
    """Whole-datagram guard before the native Etherbone word-address decoder.

    Native Etherbone validates packet/record format, but truncates the low
    address bits and wraps incrementing writes. Reject such records before
    any part reaches that decoder. Probe metadata is not a bus address.
    """
    def __init__(self, udp, port_number, buffer_depth):
        assert udp.crossbar.dw == 32
        port = udp.crossbar.get_port(port_number, dw=32)
        view = LiteEthUDPUserPort(32)
        self.view = SimpleNamespace(crossbar=SimpleNamespace(
            dw=32, get_port=lambda number, dw=32, cd="sys": view))
        # Two maximum-sized native records, with whole-frame discard.
        self.fifo = fifo = PacketDropFIFO(eth_udp_user_description(32), 16)
        sink = port.source
        # R5 TRACE: record sender length arithmetic through Etherbone TX
        # and UDP TX to IPv4 input register. Break at the native UDP port.
        # This buffer shares the management admission reset domain.
        self.tx_buffer = stream.Buffer(eth_udp_user_description(32),
                                       pipe_valid=True, pipe_ready=True)
        # TRACE: committed guard RAM read -> native record discard/busy.
        # Only the forward data path was implicated; avoid an extra
        # ready skid stage and its wide register/mux fanout.
        self.rx_buffer = stream.Buffer(eth_udp_user_description(32),
                                       pipe_valid=True, pipe_ready=False)
        self.comb += [
            view.sink.connect(self.tx_buffer.sink),
            self.tx_buffer.source.connect(port.sink),
            sink.connect(fifo.sink),
            fifo.source.connect(self.rx_buffer.sink),
            self.rx_buffer.source.connect(view.source),
        ]
        index = Signal(max=17)
        probe = Signal()
        wcount = Signal(8)
        rcount = Signal(8)
        # Register the expected record length one beat after header capture.
        # Non-probe records have at least five words, so no valid record
        # can terminate before this registered value is available.
        words = Signal(10)
        self.sync += If(sink.valid & sink.ready,
            If(index == 3,
                words.eq(3 + wcount + rcount + (wcount != 0) + (rcount != 0))),
            If(index == 0, probe.eq(sink.data[16])),
            If(index == 2, wcount.eq(sink.data[16:24]), rcount.eq(sink.data[24:32])),
            If(sink.last, index.eq(0)).Elif(index < 16, index.eq(index+1)))
        address = Cat(sink.data[24:32], sink.data[16:24],
                      sink.data[8:16], sink.data[:8])
        end = Signal(33)
        self.comb += end.eq(Cat(address, Constant(0,1)) + ((wcount-1) << 2))
        write_base = ~probe & (index == 3) & (wcount != 0)
        read_address = ~probe & (rcount != 0) & (
            index > Mux(wcount != 0, 4+wcount, 3))
        # Bounds and exact record length also prevent truncated/oversized
        # probes reaching the native one-word probe FIFO.
        self.comb += fifo.discard.eq(
            (sink.be != 15) | (sink.error != 0) |
            (index >= 3 + buffer_depth + 1) |
            (write_base & ((address[:2] != 0) | end[32])) |
            (read_address & (address[:2] != 0)) |
            (sink.last & ((sink.length != 4*(index+1)) |
                Mux(probe, index != 2,
                    (index < 4) | (words != index+1) |
                    (words > 3+buffer_depth+1) |
                    ((wcount == 0) & (rcount == 0))))))
    

class PMCManagementEndpoint(LiteXModule):
    """Bind the existing Etherbone engine to the isolated management bank.

    The caller MUST supply the management UDP crossbar with packet admission
    already enforced. This is a component, not the complete PMC network.
    """
    def __init__(self, udp, management_mac, board_id, image_id, image_slot,
                 qualified_slots, *, app_bus=None, app_base=None,
                 app_size=None, timeout_cycles=1024, lease_valid=None):
        self.identity = PMCRegisters(management_mac, board_id, image_id,
                                     image_slot, qualified_slots)
        self.admission = EtherboneAddressAdmission(udp, ETHERBONE_PORT, 4)
        self.etherbone = LiteEthEtherbone(self.admission.view, ETHERBONE_PORT,
                                         mode="master", buffer_depth=4)
        master = self.etherbone.wishbone.bus
        if lease_valid is not None:
            gated = wishbone.Interface.like(master)
            self.lease_gate = LeaseBusGate(master, gated, lease_valid)
            master = gated
        self.router = ManagementBus(master, self.identity.bus,
                                    app_bus=app_bus, app_base=app_base,
                                    app_size=app_size, timeout_cycles=timeout_cycles)
