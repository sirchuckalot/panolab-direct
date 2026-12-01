# SPDX-License-Identifier: GPL-3.0-or-later
"""Management-only PMC network assembly using the native LiteEth components."""
from migen import Signal, FSM, If, NextState, ClockDomain, ClockSignal, ResetSignal, ClockDomainsRenamer, ResetInserter
from migen.genlib.cdc import MultiReg
from litex.soc.interconnect import stream
from liteeth.common import eth_phy_description
from litex.gen import LiteXModule
from liteeth.core import LiteEthUDPIPCore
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


class PanoLabManagementCore(LiteXModule):
    """Gate B2 management-only integration; no application Ethernet yet.

    Board supplies PHY, immutable identity, logical slot list and the
    reconfiguration handshake. The optional app bus is independent of L2.
    """
    def __init__(self, phy, sys_clk_freq, management_mac, board_id, image_id,
                 image_slot, qualified_slots, *, application_mac=None,
                 app_bus=None, app_base=None, app_size=None, timeout_cycles=1024):
        if application_mac is not None:
            raise NotImplementedError("application Ethernet belongs to Gate D")
        if type(sys_clk_freq) is not int or sys_clk_freq <= 0:
            raise ValueError("invalid system clock")
        self.ip_address = ip = Signal(32)
        self.address_valid = valid = Signal()

        # Preserve the native core and its single MAC. The only added hook
        # connects the externally owned admission stream at MAC RX.
        drained = Signal()
        self.restart = LeaseRestart(valid, drained)
        self.boundary = PHYBoundary(phy, self.restart.flush)
        self.admission = ClockDomainsRenamer("pmc_net")(ManagementAdmission(management_mac, ip, valid))
        # Management TX is bounded: DHCP REQUEST is the longest frame
        # (268-byte UDP payload + 42-byte L2/IP/UDP headers + 12-byte
        # preamble/FCS). Keep full-frame RX capacity for server replies.
        # Gate D must restore full-MTU TX storage for application frames.
        self.network = ClockDomainsRenamer({"sys":"pmc_net", "eth_rx":"pmc_rx", "eth_tx":"pmc_tx"})(LiteEthUDPIPCore(self.boundary, management_mac, ip, sys_clk_freq,
            arp_entries=1, dw=8, with_icmp=False, with_igmp=False,
            with_ip_broadcast=True, with_store_and_forward=True,
            rx_admission=self.admission, tx_packet_fifo_depth=512))
        self.dhcp = DHCPAddress(self.network.udp, management_mac, sys_clk_freq)
        # Clear partial parser/transmitter state, preserving the acquisition
        # FSM and its transaction ID sequence in the parent DHCP engine.
        for stage in (self.dhcp.engine.rx, self.dhcp.engine.tx):
            ResetInserter(["sys"])(stage)
            self.comb += stage.reset_sys.eq(self.restart.hold)
        self.management = PMCManagementEndpoint(self.network.udp, management_mac, board_id,
            image_id, image_slot, qualified_slots, app_bus=app_bus,
            app_base=app_base, app_size=app_size, timeout_cycles=timeout_cycles,
            lease_valid=valid)
        ClockDomainsRenamer("pmc_net")(self.management.etherbone)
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
        # No runtime PHY register exposure or application network logic.
    def csr_csv(self):
        return self.identity.csr_csv()
