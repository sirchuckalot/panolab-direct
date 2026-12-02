# SPDX-License-Identifier: GPL-3.0-or-later
"""Gate A pinned-source admission and real Rev B elaboration smoke.

This is not a network integration test or a deployable PMC. No ICAP
primitive, real device MAC, real slot map, vendor build or hardware access.
"""
import sys
import unittest
from pathlib import Path

from migen import Signal, Memory
from litex.gen import LiteXModule
from liteeth.core import LiteEthUDPIPCore
from liteeth.frontend.etherbone import LiteEthEtherbone
from liteeth.phy import LiteEthPHY
from liteeth.phy.parallel.gmii_mii import LiteEthPHYGMIIMII
from litex_boards.platforms.pano_logic_g2 import Platform
from boards.pano_g2_rev_b.bsp import RescueClock
from shared.pmc.dhcp import DHCPAddress
from shared.pmc.core import PanoLabManagementCore
from shared.pmc.registers import PMCRegisters, ETHERBONE_PORT
from shared.source_registry import resolve

FREQUENCY = 125_000_000
MAC = 0x020000000001  # Test fixture only.

class SourceAdmissionTest(unittest.TestCase):
    def test_pinned_revb_component_elaboration(self):
        pins = {"migen":"e19524c9", "litex":"afed6623",
                "liteeth":"a54c730c", "litex-boards":"2ccda127"}
        paths = resolve({"name":"pmc", "dependencies":[
            {"name":name, "revision":revision} for name, revision in pins.items()]})

        platform = Platform(revision="b")
        self.assertEqual(platform.device, "xc6slx150-2-fgg484")
        top = LiteXModule()
        top.crg = RescueClock(platform, FREQUENCY)
        top.phy = LiteEthPHY(platform.request("eth_clocks"),
                             platform.request("eth"), clk_freq=FREQUENCY,
                             with_hw_init_reset=False)
        self.assertIsInstance(top.phy, LiteEthPHYGMIIMII)
        self.assertEqual(top.phy.dw, 8)
        ip = Signal(32)
        top.network = LiteEthUDPIPCore(top.phy, MAC, ip, FREQUENCY,
            arp_entries=1, dw=8, with_icmp=False, with_igmp=False,
            with_ip_broadcast=True, with_store_and_forward="auto")
        self.assertFalse(hasattr(top.network, "icmp"))
        self.assertFalse(hasattr(top.network, "igmp"))
        top.dhcp = DHCPAddress(top.network.udp, MAC, FREQUENCY)
        top.comb += ip.eq(top.dhcp.ip_address)
        top.etherbone = LiteEthEtherbone(top.network.udp, ETHERBONE_PORT,
                                        mode="master", buffer_depth=4)
        # Exposed only for source elaboration; real network gating and
        # bus connection deliberately wait for Gate B.
        top.identity = PMCRegisters(MAC, 1, 1, 0, (0,))
        rtl = platform.get_verilog(top, name="pmc_source_smoke").main_source
        self.assertTrue("module pmc_source_smoke" in rtl, "top module absent")
        self.assertTrue("PLL_ADV" in rtl, "Spartan-6 PLL primitive absent")
        # Verify every loaded FPGA-library submodule, not just top imports.
        package_map = {"migen":"migen","litex":"litex",
                       "liteeth":"liteeth","litex_boards":"litex-boards"}
        for name, module in list(sys.modules.items()):
            root = name.split(".")[0]
            if root not in package_map:
                continue
            file = getattr(module, "__file__", None)
            if file:
                self.assertTrue(Path(file).resolve().is_relative_to(paths[package_map[root]]),
                                f"unexpected source {name}: {file}")

    def test_connected_pmc_revb_elaboration(self):
        platform = Platform(revision="b")
        top = LiteXModule()
        top.crg = RescueClock(platform, FREQUENCY)
        top.phy = LiteEthPHY(platform.request("eth_clocks"),
                             platform.request("eth"), clk_freq=FREQUENCY,
                             with_hw_init_reset=False)
        top.pmc = PanoLabManagementCore(top.phy, FREQUENCY, MAC, 1, 1, 0, (0,))
        self.assertIsInstance(top.pmc.network, LiteEthUDPIPCore)
        self.assertFalse(hasattr(top.pmc.network, "icmp"))
        self.assertFalse(hasattr(top.pmc.network, "igmp"))
        self.assertFalse(hasattr(top.pmc, "app_tx"))
        self.assertFalse(hasattr(top.pmc, "app_rx"))
        self.assertFalse(hasattr(top.pmc, "application_rx"))
        self.assertFalse(hasattr(top.pmc, "application_tx"))
        self.assertFalse(hasattr(top.pmc.management.router, "timeout"))
        rtl = platform.get_verilog(top, name="pmc_network_smoke").main_source
        self.assertIn("module pmc_network_smoke", rtl)
        self.assertIn("PLL_ADV", rtl)

    def test_management_buffer_inventory(self):
        platform = Platform(revision="b")
        top = LiteXModule()
        top.crg = RescueClock(platform, FREQUENCY)
        top.phy = LiteEthPHY(platform.request("eth_clocks"),
                             platform.request("eth"), clk_freq=FREQUENCY,
                             with_hw_init_reset=False)
        top.pmc = PanoLabManagementCore(top.phy, FREQUENCY, MAC, 1, 1, 0, (0,))
        memories = [(m.width, m.depth) for m in top.get_fragment().specials
                    if isinstance(m, Memory)]
        self.assertEqual(memories.count((12,2048)),2)
        self.assertEqual(memories.count((12,512)),1)
        self.assertLessEqual(sum(w*d for w,d in memories),57225)

    def test_application_buffer_inventory(self):
        platform = Platform(revision="b")
        top = LiteXModule()
        top.crg = RescueClock(platform, FREQUENCY)
        top.phy = LiteEthPHY(platform.request("eth_clocks"),
                             platform.request("eth"), clk_freq=FREQUENCY,
                             with_hw_init_reset=False)
        top.pmc = PanoLabManagementCore(top.phy, FREQUENCY, MAC, 1, 1, 0, (0,),
                                        application_mac=0x020000000003)
        top.comb += top.pmc.app_rx.connect(top.pmc.app_tx)
        fragment = top.get_fragment()
        memories = [(m.width,m.depth) for m in fragment.specials if isinstance(m,Memory)]
        self.assertEqual(memories.count((12,2048)),5)
        self.assertEqual(memories.count((12,512)),0)
        self.assertLessEqual(sum(w*d for w,d in memories),124833)
        rtl = platform.get_verilog(fragment,name="pmc_application_smoke").main_source
        self.assertIn("module pmc_application_smoke",rtl)
        self.assertIn("PLL_ADV",rtl)

if __name__ == "__main__":
    unittest.main()
