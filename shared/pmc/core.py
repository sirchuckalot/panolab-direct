# SPDX-License-Identifier: GPL-3.0-or-later
"""Management-only PMC network assembly using the native LiteEth components."""
from migen import Signal, FSM, If, NextState, Cat, ClockDomain, ClockSignal, ResetSignal, ClockDomainsRenamer, ResetInserter
from migen.genlib.cdc import MultiReg
from litex.soc.interconnect import stream
from liteeth.common import eth_phy_description, eth_mtu_default, eth_udp_user_description, udp_protocol
from liteeth.fifo import PacketDropFIFO
from .registers import validate_mac
from litex.gen import LiteXModule
from liteeth.mac.core import LiteEthMACCore
from liteeth.mac.common import LiteEthMACCrossbar, LiteEthMACPacketizer, LiteEthMACDepacketizer
from liteeth.core.arp import LiteEthARP
from liteeth.core.ip import LiteEthIP
from liteeth.core.udp import LiteEthUDPCrossbar, LiteEthUDPRX, LiteEthUDPTX
from .admission import ManagementAdmission
from .dhcp import DHCPAddress
from .management import PMCManagementEndpoint


class LeaseRestart(LiteXModule):
    """Hold acquisition until the old bus cycle and network reset finish.

    Reset only the management network domains. PHY clocks are not gated.
    Each physical clock acknowledges eight sampled cycles of reset and
    release, allowing the existing MAC CDC reset propagation to settle.
    """
    def __init__(self, valid, drained):
        self.acquire_enable = Signal()
        self.hold = hold = Signal()
        self.flush = flush = Signal()
        self.cd_pmc_net = ClockDomain("pmc_net")
        self.cd_pmc_rx = ClockDomain("pmc_rx")
        self.cd_pmc_tx = ClockDomain("pmc_tx")
        self.comb += [
            self.cd_pmc_net.clk.eq(ClockSignal("sys")),
            self.cd_pmc_net.rst.eq(ResetSignal("sys", allow_reset_less=True) | hold),
        ]
        ready_hi = []
        ready_lo = []
        for side, domain in (("rx", self.cd_pmc_rx), ("tx", self.cd_pmc_tx)):
            clock = "eth_" + side
            local_hold = Signal()
            samples = Signal(8)
            high = Signal()
            low = Signal()
            self.specials += MultiReg(hold, local_hold, odomain=clock)
            self.comb += [
                domain.clk.eq(ClockSignal(clock)),
                domain.rst.eq(ResetSignal(clock, allow_reset_less=True) | local_hold),
            ]
            getattr(self.sync, clock).__iadd__([samples.eq((samples << 1) | local_hold)])
            all_high = Signal()
            all_low = Signal()
            getattr(self.sync, clock).__iadd__([all_high.eq(samples == 255), all_low.eq(samples == 0)])
            self.specials += [
                MultiReg(all_high, high, odomain="sys"),
                MultiReg(all_low, low, odomain="sys"),
            ]
            ready_hi.append(high)
            ready_lo.append(low)
        self.fsm = fsm = FSM(reset_state="ACQUIRE")
        fsm.act("ACQUIRE",
            self.acquire_enable.eq(1),
            If(valid, NextState("ONLINE"))
        )
        fsm.act("ONLINE", If(~valid, flush.eq(1), NextState("DRAIN")))
        fsm.act("DRAIN", flush.eq(1),
            If(drained, NextState("RESET")))
        fsm.act("RESET", flush.eq(1), hold.eq(1),
            If(ready_hi[0] & ready_hi[1], NextState("RELEASE")))
        fsm.act("RELEASE", flush.eq(1),
            If(ready_lo[0] & ready_lo[1], NextState("ACQUIRE")))


class PHYBoundary(LiteXModule):
    """Suppress stale MAC output and drain physical RX during cleanup.

    Physical PHY remains outside the reset domain. An interrupted wire
    frame is lost (no valid FCS guaranteed); never resume its suffix.
    """
    def __init__(self, phy, flush):
        self.sink = stream.Endpoint(eth_phy_description(phy.dw))
        self.source = stream.Endpoint(eth_phy_description(phy.dw))
        self.dw = phy.dw
        for name in ("tx_clk_freq", "rx_clk_freq", "with_preamble_crc",
                     "with_padding", "integrated_ifg_inserter", "tx_gap_cycles"):
            if hasattr(phy, name):
                setattr(self, name, getattr(phy, name))
        tx_block = Signal()
        rx_block = Signal()
        rx_partial = Signal()
        rx_drop = Signal()
        self.specials += [
            MultiReg(flush, tx_block, odomain="eth_tx"),
            MultiReg(flush, rx_block, odomain="eth_rx"),
        ]
        self.comb += [
            self.sink.connect(phy.sink, omit={"valid", "ready"}),
            phy.sink.valid.eq(self.sink.valid & ~tx_block),
            self.sink.ready.eq(phy.sink.ready | tx_block),
            rx_drop.eq(rx_block | rx_partial),
            phy.source.connect(self.source, omit={"valid", "ready"}),
            self.source.valid.eq(phy.source.valid & ~rx_drop),
            phy.source.ready.eq(self.source.ready | rx_drop),
        ]
        self.sync.eth_rx += If(phy.source.valid & phy.source.ready,
            If(phy.source.last, rx_partial.eq(0)).Elif(rx_block, rx_partial.eq(1)))


class ApplicationReceive(LiteXModule):
    """Copy complete addressed 32-bit frames without backpressuring PMC."""
    def __init__(self, admission, mac, flush):
        desc = eth_phy_description(32)
        self.sink = sink = stream.Endpoint(desc)
        self.source = admission.source
        self.fifo = fifo = PacketDropFIFO(desc, 512)
        # R5 TRACE: RX packet RAM first -> application TX abandon/commit.
        # Register the application-facing output, even for an app that
        # connects RX directly to TX. Complete queued frames survive flush.
        self.app_output = stream.Buffer(desc, pipe_valid=True, pipe_ready=False)
        self.comb += fifo.source.connect(self.app_output.sink)
        self.app_rx = self.app_output.source
        count = Signal(max=513)
        dest = Signal(48)
        partial = Signal()
        valid_be = (sink.be == 1) | (sink.be == 3) | (sink.be == 7) | (sink.be == 15)
        self.comb += [
            sink.connect(admission.sink, omit={"valid","ready"}),
            admission.sink.valid.eq(sink.valid & ~flush),
            sink.ready.eq(admission.sink.ready | flush),
            sink.connect(fifo.sink, omit={"valid","ready","last","first"}),
            fifo.sink.valid.eq((sink.valid & sink.ready & ~flush) | (flush & partial)),
            fifo.sink.last.eq(sink.last | flush),
            fifo.sink.first.eq(~partial),
            fifo.discard.eq(flush | (sink.error != 0) | ~valid_be |
                (~sink.last & (sink.be != 15)) | (count >= 512) |
                (sink.last & ((count < 3) | ((count == 3) & (sink.be < 3)) | (count > (eth_mtu_default-1)//4) | ((count == (eth_mtu_default-1)//4) & (sink.be > (1 << ((eth_mtu_default-1)%4+1))-1)) |
                              ~((dest == mac) | dest[40])))),
        ]
        self.sync += If(flush,
            partial.eq(0), count.eq(0)
        ).Elif(sink.valid & sink.ready,
            If(count == 0, dest[16:48].eq(Cat(sink.data[24:32], sink.data[16:24],
                                              sink.data[8:16], sink.data[:8]))),
            If(count == 1, dest[:16].eq(Cat(sink.data[8:16], sink.data[:8]))),
            partial.eq(~sink.last),
            If(sink.last, count.eq(0)).Elif(count < 512, count.eq(count+1)))


class ApplicationTransmit(LiteXModule):
    """Commit whole frames before frame-locked management-priority TX."""
    def __init__(self, flush):
        desc = eth_phy_description(32)
        self.sink = sink = stream.Endpoint(desc)
        self.source = source = stream.Endpoint(desc)
        self.app_tx = app = stream.Endpoint(desc)
        self.fifo = fifo = PacketDropFIFO(desc, 512)
        count = Signal(max=513)
        partial = Signal()
        abandon = Signal()
        valid_be = (app.be == 1) | (app.be == 3) | (app.be == 7) | (app.be == 15)
        self.comb += [
            # An asserted first after an interrupted application frame
            # abandons the incomplete prefix; hold the new beat for one
            # cycle while the native FIFO receives the discard terminator.
            abandon.eq(app.valid & app.first & partial),
            app.connect(fifo.sink, omit={"valid","ready","first","last"}),
            app.ready.eq(fifo.sink.ready & ~abandon),
            fifo.sink.valid.eq(app.valid),
            fifo.sink.first.eq(~partial),
            fifo.sink.last.eq(app.last | abandon),
            fifo.discard.eq(abandon | (app.error != 0) | ~valid_be |
                (~app.last & (app.be != 15)) | (count >= 512) |
                (app.last & ((count < 3) | ((count == 3) & (app.be < 3)) | (count > (eth_mtu_default-1)//4) | ((count == (eth_mtu_default-1)//4) & (app.be > (1 << ((eth_mtu_default-1)%4+1))-1))))),
        ]
        self.sync += If(abandon,
            count.eq(0), partial.eq(0)
        ).Elif(app.valid & app.ready,
            partial.eq(~app.last),
            If(app.last, count.eq(0)).Elif(count < 512, count.eq(count+1)))
        self.fsm = fsm = FSM(reset_state="IDLE")
        fsm.act("IDLE",
            If(~flush,
                If(sink.valid, NextState("MANAGEMENT"))
                .Elif(fifo.source.valid, NextState("APPLICATION"))))
        fsm.act("MANAGEMENT",
            If(flush, NextState("IDLE")).Else(
                sink.connect(source),
                If(source.valid & source.ready & source.last, NextState("IDLE"))))
        fsm.act("APPLICATION",
            If(flush,
                fifo.source.ready.eq(1),
                If(fifo.source.valid & fifo.source.last, NextState("IDLE"))
                .Else(NextState("DISCARD"))
            ).Else(
                fifo.source.connect(source),
                If(source.valid & source.ready & source.last, NextState("IDLE"))))
        fsm.act("DISCARD",
            fifo.source.ready.eq(1),
            If(fifo.source.valid & fifo.source.last, NextState("IDLE")))


class NativeManagementNetwork(LiteXModule):
    """Compose native components around the PMC-owned L2 admission boundary."""
    def __init__(self, phy, management_mac, ip, freq, admission, tx_path=None):
        dw = 32
        self.mac = mac = LiteXModule()
        mac.core = LiteEthMACCore(phy, dw, with_sys_datapath=False,
            with_preamble_crc=True, with_store_and_forward=True,
            tx_cdc_buffered=True, rx_cdc_buffered=True, sys_clk_freq=freq)
        # R5: native PHY-clocked byte-wide formatting/checking avoids the
        # repeated 32-bit per-lane CRC selection critical path. The core
        # boundary remains 32 bits; native converters, CDC and full-frame
        # buffering retain ownership. No internal stage insertion needed.
        mac.crossbar = LiteEthMACCrossbar(dw)
        mac.packetizer = LiteEthMACPacketizer(dw)
        mac.depacketizer = LiteEthMACDepacketizer(dw)
        # R5 TRACE in both variants: native CRC/error/BE cone reaches
        # admission packet RAM commit/write logic. Register the complete
        # receive beat, retaining native backpressure and frame boundaries.
        mac.rx_buffer = stream.Buffer(eth_phy_description(dw),
                                     pipe_valid=True, pipe_ready=True)
        self.comb += [
            mac.crossbar.master.source.connect(mac.packetizer.sink),
            mac.core.source.connect(mac.rx_buffer.sink),
            mac.rx_buffer.source.connect(admission.sink),
            admission.source.connect(mac.depacketizer.sink),
            mac.depacketizer.source.connect(mac.crossbar.master.sink),
        ]
        # R5 TRACE: TX CDC writable -> packetizer/IP/UDP ready ->
        # Etherbone sender FIFO. Cut backward ready and forward payload
        # at the single shared MAC boundary, reset with pmc_net.
        mac.tx_buffer = stream.Buffer(eth_phy_description(dw),
                                     pipe_valid=True, pipe_ready=True)
        self.comb += mac.tx_buffer.source.connect(mac.core.sink)
        if tx_path is None:
            self.comb += mac.packetizer.source.connect(mac.tx_buffer.sink)
        else:
            self.comb += [mac.packetizer.source.connect(tx_path.sink),
                          tx_path.source.connect(mac.tx_buffer.sink)]
        self.arp = LiteEthARP(mac, management_mac, ip, freq, entries=1, dw=dw)
        self.ip = LiteEthIP(mac, management_mac, ip, self.arp.table,
            with_broadcast=True, dw=dw)
        # Native crossbar RX pipeline: cut the measured protocol-select
        # to UDP ready/first-state cone (R5 routed TRACE).
        self.ip.crossbar.with_pipelining = True
        self.udp = udp = LiteXModule()
        udp.tx = LiteEthUDPTX(ip, dw)
        udp.rx = LiteEthUDPRX(ip, dw)
        ip_port = self.ip.crossbar.get_port(udp_protocol, dw)
        udp.crossbar = LiteEthUDPCrossbar(dw, eth_mtu=eth_mtu_default,
            with_store_and_forward=mac.core.with_store_and_forward)
        udp.crossbar.with_pipelining = True
        # Register the complete receive beat before destination-port dispatch.
        udp.rx_buffer = stream.Buffer(eth_udp_user_description(dw),
                                      pipe_valid=True, pipe_ready=True)
        self.comb += [
            udp.tx.source.connect(ip_port.sink),
            ip_port.source.connect(udp.rx.sink),
            udp.crossbar.master.source.connect(udp.tx.sink),
            udp.rx.source.connect(udp.rx_buffer.sink),
            udp.rx_buffer.source.connect(udp.crossbar.master.sink),
        ]


class PanoLabManagementCore(LiteXModule):
    """Single shared MAC with compile-time optional application Ethernet.

    Board supplies PHY, immutable identity, logical slot list and the
    reconfiguration handshake. The optional app bus is independent of L2.
    """
    def __init__(self, phy, sys_clk_freq, management_mac, board_id, image_id,
                 image_slot, qualified_slots, *, application_mac=None,
                 app_bus=None, app_base=None, app_size=None, timeout_cycles=1024):
        if application_mac is not None:
            validate_mac(application_mac)
            if application_mac == management_mac:
                raise ValueError("application and management MACs must differ")
        if type(sys_clk_freq) is not int or sys_clk_freq <= 0:
            raise ValueError("invalid system clock")
        self.ip_address = ip = Signal(32)
        self.address_valid = valid = Signal()

        drained = Signal()
        self.restart = LeaseRestart(valid, drained)
        self.boundary = PHYBoundary(phy, self.restart.flush)
        self.admission = ClockDomainsRenamer("pmc_net")(ManagementAdmission(management_mac, ip, valid))
        rx_path = self.admission
        tx_path = None
        if application_mac is not None:
            self.application_rx = ApplicationReceive(self.admission, application_mac, self.restart.flush)
            self.application_tx = ApplicationTransmit(self.restart.flush)
            self.app_rx = self.application_rx.app_rx
            self.app_tx = self.application_tx.app_tx
            rx_path = self.application_rx
            tx_path = self.application_tx
        self.network = ClockDomainsRenamer({"sys":"pmc_net", "eth_rx":"pmc_rx", "eth_tx":"pmc_tx"})(
            NativeManagementNetwork(self.boundary, management_mac, ip, sys_clk_freq, rx_path, tx_path))
        self.dhcp = DHCPAddress(self.network.udp, management_mac, sys_clk_freq)
        self.comb += self.dhcp.engine.flush.eq(self.restart.hold)
        self.management = PMCManagementEndpoint(self.network.udp, management_mac, board_id,
            image_id, image_slot, qualified_slots, app_bus=app_bus,
            app_base=app_base, app_size=app_size, timeout_cycles=timeout_cycles,
            lease_valid=valid)
        ClockDomainsRenamer("pmc_net")(self.management.etherbone)
        ClockDomainsRenamer("pmc_net")(self.management.admission)
        self.comb += [
            drained.eq(self.management.lease_gate.drained),
            self.dhcp.lease.acquire_enable.eq(self.restart.acquire_enable),
        ]
        object.__setattr__(self, 'identity', self.management.identity)
        self.reconfigure_ready = Signal()
        self.reconfigure_request = self.identity.request
        self.reconfigure_slot = self.identity.request_slot
        self.comb += [
            ip.eq(self.dhcp.ip_address), valid.eq(self.dhcp.address_valid),
            self.identity.ready.eq(self.reconfigure_ready & valid),
        ]
        # No runtime PHY register exposure or application protocol stack.
    def csr_csv(self):
        return self.identity.csr_csv()
