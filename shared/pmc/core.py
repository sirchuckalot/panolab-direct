# SPDX-License-Identifier: GPL-3.0-or-later
"""Management-only PMC network assembly using the native LiteEth components."""
from migen import Signal
from litex.gen import LiteXModule
from liteeth.core import LiteEthUDPIPCore
from .admission import ManagementAdmission
from .dhcp import DHCPAddress
from .management import PMCManagementEndpoint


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
        self.admission = ManagementAdmission(management_mac, ip, valid)
        self.network = LiteEthUDPIPCore(phy, management_mac, ip, sys_clk_freq,
            arp_entries=1, dw=8, with_icmp=False, with_igmp=False,
            with_ip_broadcast=True, with_store_and_forward=True,
            rx_admission=self.admission)
        self.dhcp = DHCPAddress(self.network.udp, management_mac, sys_clk_freq)
        self.management = PMCManagementEndpoint(self.network.udp, management_mac, board_id,
            image_id, image_slot, qualified_slots, app_bus=app_bus,
            app_base=app_base, app_size=app_size, timeout_cycles=timeout_cycles,
            lease_valid=valid)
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
