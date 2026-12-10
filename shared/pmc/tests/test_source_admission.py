# SPDX-License-Identifier: GPL-3.0-or-later
"""Pinned-source, physical-interface and Rev B elaboration regressions.

Simulation and source elaboration only; no hardware access.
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
from shared.pmc.core import PanoLabManagementCore, NativeManagementNetwork
from shared.pmc.registers import PMCRegisters, ETHERBONE_PORT
from shared.source_registry import resolve

FREQUENCY = 125_000_000
MAC = 0x020000000001  # Test fixture only.

class SourceAdmissionTest(unittest.TestCase):
    def test_physical_rx_error_alignment(self):
        from migen import Record, Constant, ClockDomainsRenamer
        from litex.gen.sim import run_simulation, passive
        from litex.soc.interconnect import stream
        from liteeth.common import eth_phy_description
        from liteeth.phy.parallel.gmii_mii import LiteEthPHYGMIIMIIRX, rx_pads_layout
        from boards.pano_g2_rev_b.bsp import PanoG2ReceiveError, PanoG2ReceiveCapture
        from types import SimpleNamespace
        for mode in (0,1):
            with self.subTest(mii=bool(mode)):
                top=LiteXModule()
                pads=Record(rx_pads_layout)
                top.capture=PanoG2ReceiveCapture(pads)
                top.rx=ClockDomainsRenamer("eth_rx")(LiteEthPHYGMIIMIIRX(top.capture.pads,Constant(mode)))
                phy=SimpleNamespace(dw=8,sink=stream.Endpoint(eth_phy_description(8)),
                                    source=top.rx.source)
                top.adapter=PanoG2ReceiveError(phy,top.capture.pads)
                out=top.adapter.source
                frames=[]
                def watch():
                    data=bytearray()
                    errors=[]
                    while True:
                        if (yield out.valid):
                            data.append((yield out.data))
                            errors.append((yield out.error))
                            if (yield out.last):
                                frames.append((bytes(data),list(errors)))
                                data.clear();errors.clear()
                        yield
                def proc():
                    yield out.ready.eq(1)
                    for _ in range(32): yield
                    for length,bad in ((72,None),(73,0),(74,7),(75,-1),(76,None)):
                        payload=bytes((i+3)&255 for i in range(length))
                        raw=list(payload) if not mode else [n for b in payload for n in (b&15,b>>4)]
                        for i,b in enumerate(raw):
                            yield pads.rx_dv.eq(1)
                            yield pads.rx_data.eq(b)
                            yield pads.rx_er.eq(i==bad or (bad==-1 and i==len(raw)-1))
                            yield
                        yield pads.rx_dv.eq(0)
                        yield pads.rx_er.eq(0)
                        for _ in range(32):yield
                        self.assertTrue(frames,"missing native frame")
                        data,errors=frames.pop(0)
                        self.assertEqual(data,payload)
                        self.assertEqual(bool(errors[-1]),bad is not None)
                        self.assertEqual(any(errors),bad is not None)
                        self.assertEqual(frames,[])
                run_simulation(top,{"eth_rx":[proc(),passive(watch)()]},
                    clocks={"sys":10,"eth_rx":10})

    def test_gmii_pins_dhcp_end_to_end(self):
        """Exercise real native GMII digital pin interfaces, not abstract MAC streams."""
        from migen import Record, Constant, ClockDomainsRenamer
        from litex.gen.sim import run_simulation, passive
        from liteeth.phy.parallel.gmii_mii import (LiteEthPHYGMIIMIIRX,
            LiteEthPHYGMIIMIITX, rx_pads_layout, tx_pads_layout)
        from boards.pano_g2_rev_b.bsp import PanoG2ReceiveError, PanoG2ReceiveCapture
        from types import SimpleNamespace
        import struct, zlib
        # RFC 7042 documentation address, deliberately nonzero in all low lanes.
        mac = bytes.fromhex("00005e005301")
        peer = bytes.fromhex("00005e005302")
        ip, server = 0xc0a80164, 0xc0a80101
        top = LiteXModule()
        rxpads, txpads = Record(rx_pads_layout), Record(tx_pads_layout)
        top.capture = PanoG2ReceiveCapture(rxpads)
        top.rx = ClockDomainsRenamer("eth_rx")(LiteEthPHYGMIIMIIRX(top.capture.pads,Constant(0)))
        top.tx = ClockDomainsRenamer("eth_tx")(LiteEthPHYGMIIMIITX(txpads,Constant(0)))
        phy = SimpleNamespace(dw=8,source=top.rx.source,sink=top.tx.sink,
                              tx_clk_freq=125e6,rx_clk_freq=125e6)
        top.adapter = PanoG2ReceiveError(phy,top.capture.pads)
        top.pmc = PanoLabManagementCore(top.adapter,8192,int.from_bytes(mac,"big"),1,1,0,(0,))
        frames = []
        replies = []
        def checksum(data):
            n=sum(int.from_bytes(data[i:i+2],"big") for i in range(0,len(data),2))
            while n>>16:n=(n&65535)+(n>>16)
            return (~n)&65535
        def decode(wire, kind):
            self.assertEqual(wire[:8],b"\x55"*7+b"\xd5")
            self.assertEqual(wire[-4:],zlib.crc32(wire[8:-4]).to_bytes(4,"little"))
            f=wire[8:-4]
            self.assertEqual(f[:14],b"\xff"*6+mac+b"\x08\x00")
            self.assertEqual(f[14],0x45)
            self.assertEqual(checksum(f[14:34]),0)
            self.assertEqual(f[26:34],bytes(4)+b"\xff"*4)
            total=int.from_bytes(f[16:18],"big")
            sport,dport,ulen,udp_checksum=struct.unpack("!4H",f[34:42])
            self.assertEqual((sport,dport,ulen),(68,67,total-20))
            self.assertEqual(len(f),14+total)
            p=f[42:42+ulen-8]
            self.assertEqual(p[:4],bytes([1,1,6,0]))
            self.assertEqual(p[28:34],mac)
            self.assertEqual(p[236:240],bytes.fromhex("63825363"))
            opts={}
            i=240
            while i<len(p):
                k=p[i];i+=1
                if k==255:break
                if not k:continue
                self.assertLess(i,len(p));n=p[i];i+=1
                self.assertLessEqual(i+n,len(p));opts[k]=p[i:i+n];i+=n
            else:self.fail("missing DHCP END")
            self.assertEqual(opts[53],bytes([kind]))
            self.assertEqual(opts[55],bytes([1,3]))
            # Characterize the existing native encoder without implying
            # that a server must reject this opaque identifier.
            self.assertIn(opts[61],(mac,b"\x01"+mac))
            print("GMII_DHCP_PACKET",kind,"payload_bytes",len(p),
                  "client_id",opts[61].hex(),"FCS_and_IP_checksum=PASS")
            return p[4:8],opts
        def reply(xid,kind):
            p=bytearray(236);p[:4]=bytes([2,1,6,0]);p[4:8]=xid
            p[16:20]=ip.to_bytes(4,"big");p[28:34]=mac
            # Realistic option order, unknown options, standard minimum
            # BOOTP-sized padding and a nonzero UDP checksum.
            p+=bytes.fromhex("63825363")+bytes([53,1,kind,1,4,255,255,255,0,3,4])+server.to_bytes(4,"big")
            p+=bytes([54,4])+server.to_bytes(4,"big")+bytes([51,4])+struct.pack("!I",120)
            p+=bytes([6,4])+server.to_bytes(4,"big")+bytes([255])
            p=p.ljust(300,b"\x00")
            udp=bytearray(struct.pack("!4H",67,68,len(p)+8,0)+p)
            pseudo=struct.pack("!IIBBH",server,0xffffffff,0,17,len(udp))
            udp[6:8]=struct.pack("!H",checksum(pseudo+udp) or 65535)
            h=bytearray(struct.pack("!BBHHHBBHII",0x45,0,len(udp)+20,0,0,64,17,0,server,0xffffffff))
            h[10:12]=struct.pack("!H",checksum(h))
            f=b"\xff"*6+peer+b"\x08\x00"+h+udp
            return b"\x55"*7+b"\xd5"+f+zlib.crc32(f).to_bytes(4,"little")
        @passive
        def monitor():
            buf=bytearray()
            while True:
                if (yield txpads.tx_en):buf.append((yield txpads.tx_data))
                elif buf:frames.append(bytes(buf));buf.clear()
                yield
        @passive
        def receive():
            while True:
                if replies:
                    for b in replies.pop(0):
                        yield rxpads.rx_dv.eq(1);yield rxpads.rx_data.eq(b);yield
                    yield rxpads.rx_dv.eq(0)
                    for _ in range(12):yield
                else:yield
        def wait():
            for _ in range(6000):
                if frames:return frames.pop(0)
                yield
            self.fail("no DHCP frame at physical TX pins")
        def exercise():
            xid,_=decode((yield from wait()),1)
            replies.append(reply(xid,2))
            request,opts=decode((yield from wait()),3)
            self.assertEqual(request,xid)
            self.assertEqual(opts[50],ip.to_bytes(4,"big"))
            self.assertEqual(opts[54],server.to_bytes(4,"big"))
            replies.append(reply(xid,5))
            for _ in range(3000):
                if (yield top.pmc.address_valid):break
                yield
            else:self.fail("valid padded DHCP ACK did not establish lease")
            self.assertEqual((yield top.pmc.ip_address),ip)
            print("GMII_PIN_DHCP_DORA=PASS")
        run_simulation(top,{"sys":exercise(),"eth_tx":monitor(),"eth_rx":receive()},
            clocks={"sys":10,"pmc_net":10,"eth_tx":10,"pmc_tx":10,"eth_rx":10,"pmc_rx":10})

    def test_physical_rx_error_complete_mac(self):
        from migen import Record, Constant, ClockDomainsRenamer
        from litex.gen.sim import run_simulation, passive
        from litex.soc.interconnect import stream
        from liteeth.common import eth_phy_description
        from liteeth.phy.parallel.gmii_mii import LiteEthPHYGMIIMIIRX, rx_pads_layout
        from boards.pano_g2_rev_b.bsp import PanoG2ReceiveError, PanoG2ReceiveCapture
        from types import SimpleNamespace
        import zlib
        app_mac=0x020000000003
        for mode,period in ((0,10),(1,50),(1,500)):
            with self.subTest(mii=bool(mode), clock_period=period):
                top=LiteXModule()
                pads=Record(rx_pads_layout)
                top.capture=PanoG2ReceiveCapture(pads)
                top.rx=ClockDomainsRenamer("eth_rx")(LiteEthPHYGMIIMIIRX(top.capture.pads,Constant(mode)))
                phy=SimpleNamespace(dw=8,sink=stream.Endpoint(eth_phy_description(8)),
                                    source=top.rx.source)
                top.comb += phy.sink.ready.eq(1)
                top.adapter=PanoG2ReceiveError(phy,top.capture.pads)
                top.pmc=PanoLabManagementCore(top.adapter,8192,MAC,1,1,0,(0,),
                                              application_mac=app_mac)
                out=top.pmc.app_rx
                frames=[]
                expected=[]
                def watch():
                    data=bytearray()
                    yield out.ready.eq(1)
                    while True:
                        if (yield out.valid) and (yield out.ready):
                            self.assertEqual((yield out.error),0)
                            word=(yield out.data).to_bytes(4,"little")
                            mask=(yield out.be)
                            data.extend(word[i] for i in range(4) if mask & (1<<i))
                            if (yield out.last):
                                frames.append(bytes(data))
                                data.clear()
                        yield
                def proc():
                    for _ in range(32):yield
                    for length,bad in ((60,None),(61,0),(62,23),(63,-1),(64,None)):
                        payload=app_mac.to_bytes(6,"big")+MAC.to_bytes(6,"big")+b"\x88\xb5"+bytes([length])*(length-14)
                        wire=b"\x55"*7+b"\xd5"+payload+zlib.crc32(payload).to_bytes(4,"little")
                        raw=list(wire) if not mode else [n for b in wire for n in (b&15,b>>4)]
                        for i,b in enumerate(raw):
                            yield pads.rx_dv.eq(1)
                            yield pads.rx_data.eq(b)
                            yield pads.rx_er.eq(i==bad or (bad==-1 and i==len(raw)-1))
                            yield
                        yield pads.rx_dv.eq(0)
                        yield pads.rx_er.eq(0)
                        if bad is None:expected.append(payload)
                        # IEEE Ethernet minimum idle gap: 12 bytes / 24 nibbles.
                        for _ in range(24 if mode else 12):yield
                    for _ in range(max(128, 4096//period)):yield
                    self.assertEqual(frames,expected)
                run_simulation(top,{"eth_rx":proc(),"sys":passive(watch)()},
                    clocks={"sys":10,"pmc_net":10,"eth_rx":period,"pmc_rx":period,
                            "eth_tx":period,"pmc_tx":period})


    def test_receive_mode_transition_characterization(self):
        """Digital receive recovery after a mode change, not clock-mux safety."""
        from migen import Record, Signal, ClockDomainsRenamer
        from litex.gen.sim import run_simulation, passive
        from litex.soc.interconnect import stream
        from liteeth.common import eth_phy_description
        from liteeth.phy.parallel.gmii_mii import LiteEthPHYGMIIMIIRX, rx_pads_layout
        from boards.pano_g2_rev_b.bsp import PanoG2ReceiveError, PanoG2ReceiveCapture
        from types import SimpleNamespace
        import zlib
        app_mac = 0x020000000003
        top = LiteXModule()
        pads = Record(rx_pads_layout)
        mode = Signal()
        top.capture = PanoG2ReceiveCapture(pads)
        top.rx = ClockDomainsRenamer("eth_rx")(LiteEthPHYGMIIMIIRX(top.capture.pads, mode))
        phy = SimpleNamespace(dw=8, sink=stream.Endpoint(eth_phy_description(8)),
                              source=top.rx.source)
        top.comb += phy.sink.ready.eq(1)
        top.adapter = PanoG2ReceiveError(phy, top.capture.pads)
        top.pmc = PanoLabManagementCore(top.adapter,8192,MAC,1,1,0,(0,),
                                        application_mac=app_mac)
        out = top.pmc.app_rx
        frames = []
        expected = []
        def watch():
            data = bytearray()
            yield out.ready.eq(1)
            while True:
                if (yield out.valid) and (yield out.ready):
                    self.assertEqual((yield out.error),0)
                    word = (yield out.data).to_bytes(4,"little")
                    mask = (yield out.be)
                    data.extend(word[i] for i in range(4) if mask & (1<<i))
                    if (yield out.last):
                        frames.append(bytes(data))
                        data.clear()
                yield
        def wire_frame(length, marker):
            payload = app_mac.to_bytes(6,"big")+MAC.to_bytes(6,"big")+b"\x88\xb5"+bytes([marker])*(length-14)
            wire = b"\x55"*7+b"\xd5"+payload+zlib.crc32(payload).to_bytes(4,"little")
            return payload, wire
        def put(data, mii):
            raw = list(data) if not mii else [n for b in data for n in (b&15,b>>4)]
            for b in raw:
                yield pads.rx_dv.eq(1)
                yield pads.rx_data.eq(b)
                yield
        def idle(cycles):
            yield pads.rx_dv.eq(0)
            for _ in range(cycles): yield
        def clean(mii,length,marker):
            payload, wire = wire_frame(length,marker)
            expected.append(payload)
            yield from put(wire,mii)
            yield from idle(24 if mii else 12)
        def proc():
            yield from idle(32)
            yield from clean(0,60,1)
            for old,new in ((0,1),(1,0)):
                # Interrupt a CRC-bearing frame, change selection with DV
                # asserted, and finish with deliberately invalid wire bytes.
                _, wire = wire_frame(75,9)
                yield from put(wire[:30],old)
                yield mode.eq(new)
                yield from put(b"\xff"*9,new)
                yield from idle(32)
                yield from clean(new,61+new,2+new)
            yield from idle(256)
            self.assertEqual(frames,expected)
        # Constant simulation clocks isolate the digital data-path behavior;
        # physical clock source selection, pulse widths and CDC are excluded.
        run_simulation(top,{"eth_rx":proc(),"sys":passive(watch)()},
                       clocks={"sys":10,"pmc_net":10,"eth_rx":10,"pmc_rx":10,
                               "eth_tx":10,"pmc_tx":10})

    def test_native_mode_detection_stable_rates(self):
        from litex.gen.sim import run_simulation
        from liteeth.phy.parallel.gmii_mii import LiteEthGMIIMIIModeDetection
        for period, expected in ((10,0),(50,1),(500,1)):
            with self.subTest(phy_clock_hz=FREQUENCY*10//period):
                dut=LiteEthGMIIMIIModeDetection(FREQUENCY)
                def check():
                    for _ in range(3100*(period//10)):
                        yield
                    self.assertEqual((yield dut.mode),expected)
                run_simulation(dut,check(),clocks={"sys":10,"eth_rx":period})

    def test_native_mode_detection_transition_characterization(self):
        """Characterize the native detector, not physical mux safety."""
        from migen.sim.core import Simulator
        from liteeth.phy.parallel.gmii_mii import LiteEthGMIIMIIModeDetection
        dut = LiteEthGMIIMIIModeDetection(FREQUENCY)
        def settle(period, expected, previous):
            elapsed = 0
            first = None
            changes = []
            last = previous
            # Allow three complete detector intervals, then check stability.
            for elapsed in range(1, 4100*(period//10)+1):
                yield
                mode = (yield dut.mode)
                if mode != last:
                    changes.append((elapsed, mode))
                    last = mode
                if mode == expected and first is None:
                    first = elapsed
            self.assertEqual((yield dut.mode), expected)
            self.assertIsNotNone(first)
            print("mode-characterization", period, previous, expected,
                  "first_sys_cycles", first, "changes", changes)
        def check():
            yield from settle(10, 0, 0)
            rx = sim.time.clocks["eth_rx"]
            rx.half_period = 25
            yield from settle(50, 1, 0)
            rx.half_period = 250
            yield from settle(500, 1, 1)
            # A stopped clock is represented by a postponed next edge.
            # The detector exposes no valid/link-down indication.
            rx.time_before_trans = 10**9
            for _ in range(4096):
                yield
                self.assertEqual((yield dut.mode), 1)
            print("mode-characterization stopped RX: old MII mode retained for 4096 sys cycles")
            rx.half_period = 5
            rx.time_before_trans = 5
            yield from settle(10, 0, 1)
        with Simulator(dut, check(), clocks={"sys":10, "eth_rx":10}) as sim:
            sim.run()

    def test_pinned_revb_component_elaboration(self):
        pins = {"migen":"22514969", "litex":"afed6623-pristine",
                "liteeth":"a54c730c-pristine", "litex-boards":"2ccda127"}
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
            arp_entries=1, dw=32, with_sys_datapath=True, with_icmp=False, with_igmp=False,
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
        self.assertIsInstance(top.pmc.network, NativeManagementNetwork)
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
        # Keep native full-frame buffering, no app queues in management-only.
        self.assertEqual(memories.count((42,512)),2)
        self.assertEqual(memories.count((12,2048)),1)
        self.assertFalse(hasattr(top.pmc,"application_rx"))
        self.assertFalse(hasattr(top.pmc,"application_tx"))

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
        # Two added app packet memories, same 2048-byte payload capacity each.
        self.assertEqual(memories.count((42,512)),4)
        self.assertEqual(memories.count((12,2048)),1)
        self.assertEqual(len(top.pmc.app_tx.data),32)
        self.assertEqual(len(top.pmc.app_rx.data),32)
        rtl = platform.get_verilog(fragment,name="pmc_application_smoke").main_source
        self.assertIn("module pmc_application_smoke",rtl)
        self.assertIn("PLL_ADV",rtl)

if __name__ == "__main__":
    unittest.main()
