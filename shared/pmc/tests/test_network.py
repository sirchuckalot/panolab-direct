# SPDX-License-Identifier: GPL-3.0-or-later
"""Connected native Ethernet/ARP/IPv4/UDP/DHCP/Etherbone simulation."""
import struct
import zlib
import unittest
from migen import Module, Signal
from litex.gen.sim import run_simulation, passive
from litex.soc.interconnect import stream, wishbone
from liteeth.common import eth_phy_description
from litex.tools.remote.etherbone import EtherbonePacket, EtherboneRecord, EtherboneReads, EtherboneWrites
from shared.pmc.core import PanoLabManagementCore, LeaseRestart, PHYBoundary, ApplicationTransmit, ApplicationReceive

MAC=0x020000000001
PEER=0x020000000002
IP=0xc0a80164
SERVER=0xc0a80101
BCAST=0xffffffffffff
PREAMBLE=bytes.fromhex("55555555555555d5")

def checksum(data):
    total=sum(int.from_bytes(data[i:i+2],"big") for i in range(0,len(data),2))
    while total>>16: total=(total&0xffff)+(total>>16)
    return (~total)&0xffff

def l2(payload,typ,dest=MAC):
    return dest.to_bytes(6,"big")+PEER.to_bytes(6,"big")+typ.to_bytes(2,"big")+payload

def ipv4(payload,target=IP,dest=MAC,src_port=1234,dst_port=1234):
    udp=struct.pack("!HHHH",src_port,dst_port,len(payload)+8,0)+payload
    header=bytearray(struct.pack("!BBHHHBBHII",0x45,0,len(udp)+20,0,0,64,17,0,SERVER,target))
    header[10:12]=checksum(header).to_bytes(2,"big")
    return l2(header+udp,0x0800,dest)

def dhcp(xid,msg,lease=10,offered=IP,server=SERVER,dest=BCAST,target=0xffffffff,pad_to=0):
    p=bytearray(236)
    p[:4]=bytes([2,1,6,0])
    p[4:8]=xid
    p[16:20]=offered.to_bytes(4,"big")
    p[20:24]=server.to_bytes(4,"big")
    p[28:34]=MAC.to_bytes(6,"big")
    p+=bytes.fromhex("63825363")+bytes([53,1,msg,54,4])+server.to_bytes(4,"big")+bytes([51,4])+lease.to_bytes(4,"big")+bytes([255])
    return ipv4(p.ljust(pad_to,b'\x00'),target,dest,67,68)

def arp(op, target=IP):
    return l2(struct.pack("!HHBBH",1,0x0800,6,4,op)+PEER.to_bytes(6,"big")+SERVER.to_bytes(4,"big")+
              (MAC if op==2 else 0).to_bytes(6,"big")+target.to_bytes(4,"big"),0x0806,MAC if op==2 else BCAST)

def read_packet(addrs=(0,4,8,0x10), tag=0x1234):
    p=EtherbonePacket(32)
    r=EtherboneRecord(addr_size=4)
    r.reads=EtherboneReads(addr_size=4,addrs=list(addrs))
    r.reads.base_ret_addr=tag
    r.rcount=len(r.reads)
    p.records=[r];p.encode()
    return p.bytes

def write_packet(addr,data):
    p=EtherbonePacket(32)
    r=EtherboneRecord(addr_size=4)
    r.writes=EtherboneWrites(addr_size=4,base_addr=addr,datas=iter([data]))
    r.wcount=1
    p.records=[r];p.encode()
    return p.bytes

class PHY(Module):
    dw=8
    tx_clk_freq=125e6
    rx_clk_freq=125e6
    def __init__(self):
        self.source=stream.Endpoint(eth_phy_description(8))
        self.sink=stream.Endpoint(eth_phy_description(8))

class NetworkTest(unittest.TestCase):
    def test_dhcp_and_etherbone(self):
        self.exercise('normal')

    def test_lease_turnover_with_outstanding_arp(self):
        self.exercise('arp')

    def test_lease_turnover_with_stalled_application(self):
        self.exercise('app')

    def test_lease_turnover_with_application_ethernet(self):
        self.exercise('arp-app-eth')

    def exercise(self, scenario):
        turnover = scenario != 'normal'
        top=Module()
        top.submodules.phy=PHY()
        if scenario == 'app':
            app = wishbone.Interface(adr_width=4)
            late_ack = Signal()
            top.comb += [app.ack.eq(late_ack), app.dat_r.eq(0xfeedface)]
            top.submodules.pmc=PanoLabManagementCore(top.phy,8192,MAC,1,0x12345678,0,(0,),
                app_bus=app, app_base=0x4000, app_size=64, timeout_cycles=4096)
        else:
            top.submodules.pmc=PanoLabManagementCore(top.phy,8192,MAC,1,0x12345678,0,(0,),
                application_mac=0x020000000003 if scenario=='arp-app-eth' else None)
        d=top.pmc; rx=top.phy.source; tx=top.phy.sink
        waiting_arp=d.network.ip.tx.fsm.ongoing('WAIT_MAC_ADDRESS_RESPONSE')
        sent=[]
        requests=[]
        lease_cycles=[]
        application_cycles=[]
        def monitor():
            buf=bytearray()
            yield tx.ready.eq(1)
            while True:
                if buf:
                    self.assertTrue((yield tx.valid), 'TX underrun within a frame')
                if (yield tx.valid) and (yield tx.ready):
                    buf.append((yield tx.data))
                    if (yield tx.last):
                        raw=bytes(buf);buf.clear()
                        self.assertLessEqual(len(raw),512)
                        self.assertEqual(raw[:8],PREAMBLE)
                        self.assertEqual(raw[-4:],zlib.crc32(raw[8:-4]).to_bytes(4,"little"))
                        if raw[20:22] == bytes.fromhex("0800"):
                            self.assertEqual(checksum(raw[22:42]),0)
                        sent.append(raw[8:-4])
                yield
        def commands():
            while True:
                if (yield d.address_valid): lease_cycles.append(1)
                if scenario == 'app' and (yield app.cyc): application_cycles.append(1)
                if (yield d.reconfigure_request):
                    requests.append((yield d.reconfigure_slot))
                yield
        def send(frame,bad_crc=False):
            frame=bytes(frame).ljust(60,b"\0")
            crc=zlib.crc32(frame)^(1 if bad_crc else 0)
            data=PREAMBLE+frame+crc.to_bytes(4,"little")
            for i,b in enumerate(data):
                yield rx.valid.eq(1);yield rx.data.eq(b);yield rx.be.eq(1)
                yield rx.first.eq(i==0);yield rx.last.eq(i==len(data)-1)
                yield
                self.assertTrue((yield rx.ready),"PHY stalled within frame")
            yield rx.valid.eq(0);yield
            for _ in range(12):yield
        def wait_frame(typ,limit=6000):
            for _ in range(limit):
                if sent:
                    f=sent.pop(0)
                    self.assertEqual(int.from_bytes(f[12:14],"big"),typ)
                    return f
                yield
            raise AssertionError("missing outgoing frame")
        def proc():
            discover=yield from wait_frame(0x0800)
            self.assertEqual(discover[:6],BCAST.to_bytes(6,"big"))
            self.assertEqual(discover[26:30],bytes(4))
            payload=discover[42:]
            self.assertEqual(payload[240:243],bytes([53,1,1]))
            xid=payload[4:8]
            yield from send(ipv4(read_packet()))
            yield from send(dhcp(xid,2,pad_to=1472 if not turnover else 0))
            request=yield from wait_frame(0x0800)
            self.assertEqual(request[42+240:42+243],bytes([53,1,3]))
            self.assertEqual(request[46:50],xid)
            self.assertEqual(len(request)+12,322)
            self.assertFalse((yield d.address_valid))
            yield from send(dhcp(xid,5,lease=1 if turnover else 10))
            for _ in range(2000):
                if (yield d.address_valid):break
                yield
            else:raise AssertionError("DHCP did not acquire")
            self.assertEqual((yield d.ip_address),IP)
            yield from send(ipv4(read_packet(),target=IP+1))
            yield from send(ipv4(read_packet(),dest=PEER))
            yield from send(ipv4(read_packet()),bad_crc=True)
            bad_ip=bytearray(ipv4(read_packet()))
            bad_ip[24] ^= 1 # valid Ethernet FCS, invalid IPv4 checksum
            yield from send(bad_ip)
            for _ in range(500):yield
            self.assertEqual(sent,[])
            if scenario.startswith('arp'):
                # Start resolution within one ARP retry interval of expiry.
                while len(lease_cycles)<7500: yield
            yield from send(ipv4(read_packet()))
            req=yield from wait_frame(0x0806)
            self.assertEqual(req[20:22],bytes([0,1]))
            if turnover:
                if scenario == 'app':
                    # Populate the old ARP cache, then start a stalled app
                    # access late enough that expiry occurs mid-transaction.
                    yield from send(arp(2))
                    yield from wait_frame(0x0800)
                    while len(lease_cycles)<6500: yield
                    yield from send(ipv4(read_packet([0x4000],tag=0x55)))
                    for _ in range(500):
                        if (yield app.cyc): break
                        yield
                    else: raise AssertionError("app transaction not admitted")
                    # Queue a valid command behind the blocked old request.
                    yield d.reconfigure_ready.eq(1)
                    yield from send(ipv4(write_packet(0x18,0)))
                    self.assertTrue((yield d.address_valid))
                    self.assertEqual(requests,[])
                # In the ARP scenario leave the old response unresolved.
                while (yield d.address_valid):
                    yield
                self.assertEqual((yield d.ip_address),0)
                if scenario.startswith('arp'):
                    # Prove the old IP TX request really is outstanding at expiry.
                    self.assertTrue((yield waiting_arp))
                if scenario == 'app':
                    self.assertTrue((yield app.cyc))
                    self.assertFalse((yield d.restart.hold))
                    self.assertFalse((yield d.restart.acquire_enable))
                    for _ in range(4500):
                        if (yield d.management.router.app_quarantined): break
                        self.assertFalse((yield d.restart.hold))
                        yield
                    else: raise AssertionError('app timeout missing')
                    yield late_ack.eq(1)
                # Old ARP retries may already have been sent before expiry;
                # the next IPv4 frame must be a new DHCP DISCOVER.
                for _ in range(3500):
                    if sent:
                        f=sent.pop(0)
                        if f[12:14]==bytes.fromhex("0800"):
                            self.assertEqual(f[26:30],bytes(4))
                            self.assertEqual(f[282:285],bytes([53,1,1]))
                            break
                    yield
                else:raise AssertionError("no new DHCP discover")
                new_xid=f[46:50]
                self.assertNotEqual(new_xid,xid)
                new_ip=IP if scenario=='app' else IP+1
                yield d.reconfigure_ready.eq(1)
                # Delayed ARP and protected command addressed to old lease.
                yield from send(arp(2))
                yield from send(ipv4(write_packet(0x18,0),target=IP))
                yield from send(dhcp(new_xid,2,offered=new_ip))
                request=yield from wait_frame(0x0800)
                self.assertEqual(request[46:50],new_xid)
                yield from send(dhcp(new_xid,5,offered=new_ip))
                for _ in range(2000):
                    if (yield d.address_valid):break
                    yield
                else:raise AssertionError("no new lease")
                self.assertEqual((yield d.ip_address),new_ip)
                if scenario=='arp-app-eth':
                    # The application's blocked receive queue survived the network reset.
                    self.assertTrue((yield d.app_rx.valid))
                if new_ip != IP:
                    yield from send(ipv4(write_packet(0x18,0),target=IP))
                addrs=(0x4000,0x10) if scenario=='app' else (0,4,8,0x10)
                before_app=len(application_cycles)
                yield from send(ipv4(read_packet(addrs,tag=0x5678),target=new_ip))
                req=yield from wait_frame(0x0806)
                self.assertEqual(req[28:32],new_ip.to_bytes(4,"big"))
                yield from send(arp(2,target=new_ip))
                reply=yield from wait_frame(0x0800)
                self.assertEqual(reply[26:30],new_ip.to_bytes(4,"big"))
                length=int.from_bytes(reply[38:40],"big")-8
                p=EtherbonePacket(32,reply[42:42+length]);p.decode()
                self.assertEqual(p.records[0].writes.base_addr,0x5678)
                expected=[0xffffffff,0x12345678] if scenario=='app' else [0x10000,0x0200,1,0x12345678]
                self.assertEqual(p.records[0].writes.get_datas(),expected)
                if scenario=='app':
                    self.assertTrue((yield d.management.router.app_quarantined))
                    self.assertEqual(len(application_cycles),before_app)
                self.assertEqual(requests,[])
                yield from send(ipv4(write_packet(0x18,0),target=new_ip))
                for _ in range(500): yield
                self.assertEqual(requests,[0])
                return
            yield from send(arp(2))
            reply=yield from wait_frame(0x0800)
            self.assertEqual(reply[:6],PEER.to_bytes(6,"big"))
            self.assertEqual(reply[26:30],IP.to_bytes(4,"big"))
            length=int.from_bytes(reply[38:40],"big")-8
            p=EtherbonePacket(32,reply[42:42+length]);p.decode()
            self.assertEqual(p.records[0].writes.base_addr,0x1234)
            self.assertEqual(p.records[0].writes.get_datas(),[0x10000,0x0200,1,0x12345678])
        run_simulation(top,{"sys":[proc(),passive(commands)()],"eth_tx":passive(monitor)()},clocks={"sys":10,"eth_tx":10,"eth_rx":10,"pmc_net":10,"pmc_tx":10,"pmc_rx":10})


class RestartTest(unittest.TestCase):
    def test_independent_clock_reset_handshake(self):
        top=Module()
        valid=Signal()
        drained=Signal()
        top.submodules.restart=LeaseRestart(valid,drained)
        d=top.restart
        counts={"rx":0,"tx":0}
        def watch(side,domain):
            while True:
                if (yield domain.rst):
                    counts[side]+=1
                yield
        def proc():
            yield valid.eq(1)
            for _ in range(4): yield
            yield valid.eq(0)
            for _ in range(30):
                yield
                self.assertFalse((yield d.hold))
                self.assertTrue((yield d.flush))
                self.assertFalse((yield d.acquire_enable))
            yield drained.eq(1)
            for _ in range(250):
                if (yield d.acquire_enable): break
                yield
                if (yield d.hold):
                    self.assertTrue((yield d.flush))
            else: raise AssertionError("restart did not complete")
            self.assertGreaterEqual(counts["rx"],8)
            self.assertGreaterEqual(counts["tx"],8)
            self.assertFalse((yield d.cd_pmc_rx.rst))
            self.assertFalse((yield d.cd_pmc_tx.rst))
            self.assertFalse((yield d.cd_pmc_net.rst))
            self.assertFalse((yield d.flush))
        run_simulation(top,{"sys":proc(),"eth_rx":passive(watch)("rx",d.cd_pmc_rx),
            "eth_tx":passive(watch)("tx",d.cd_pmc_tx)},
            clocks={"sys":10,"pmc_net":10,"eth_rx":22,"pmc_rx":22,"eth_tx":50,"pmc_tx":50})

    def test_boundary_discards_partial_rx_and_stale_tx(self):
        top=Module()
        top.submodules.phy=PHY()
        flush=Signal()
        top.submodules.boundary=PHYBoundary(top.phy,flush)
        d=top.boundary
        phy=top.phy
        observed=[]
        def rx_watch():
            while True:
                if (yield d.source.valid) and (yield d.source.ready):
                    observed.append((yield d.source.data))
                yield
        def proc():
            yield d.source.ready.eq(1)
            yield phy.sink.ready.eq(1)
            yield d.sink.valid.eq(1)
            yield phy.source.valid.eq(1)
            yield phy.source.data.eq(1)
            yield
            yield phy.source.valid.eq(0)
            yield flush.eq(1)
            for _ in range(5): yield
            self.assertFalse((yield phy.sink.valid))
            self.assertTrue((yield d.sink.ready))
            # Drop a frame prefix during cleanup, then release halfway.
            yield phy.source.valid.eq(1)
            yield phy.source.data.eq(2)
            yield
            yield phy.source.valid.eq(0)
            yield flush.eq(0)
            for _ in range(5): yield
            yield phy.source.valid.eq(1)
            yield phy.source.last.eq(1)
            yield phy.source.data.eq(3)
            yield
            yield phy.source.valid.eq(0)
            yield phy.source.last.eq(0)
            yield
            yield phy.source.valid.eq(1)
            yield phy.source.last.eq(1)
            yield phy.source.data.eq(4)
            yield
            yield phy.source.valid.eq(0)
            yield
            self.assertEqual(observed,[1,4])
        run_simulation(top,{"sys":proc(),"eth_rx":passive(rx_watch)()},
            clocks={"sys":10,"eth_rx":10,"eth_tx":10})


class ApplicationEthernetTest(unittest.TestCase):
    APP = 0x020000000003
    TYPE = 0x88b5

    def test_shared_mac_full_stack(self):
        top=Module()
        top.submodules.phy=PHY()
        top.submodules.pmc=d=PanoLabManagementCore(top.phy,8192,MAC,1,0x12345678,0,(0,),
                                                     application_mac=self.APP)
        rx,tx=top.phy.source,top.phy.sink
        app_tx,app_rx=d.app_tx,d.app_rx
        sent, received, commands = [], [], []
        busy=Signal()
        traffic=l2((bytes(range(256))*6)[:1516],self.TYPE,PEER)
        traffic=traffic[:6]+self.APP.to_bytes(6,"big")+traffic[12:]
        def wire_monitor():
            buf=bytearray()
            yield tx.ready.eq(1)
            while True:
                if buf:
                    self.assertTrue((yield tx.valid),"TX underrun")
                if (yield tx.valid) and (yield tx.ready):
                    buf.append((yield tx.data))
                    if (yield tx.last):
                        raw=bytes(buf);buf.clear()
                        self.assertEqual(raw[:8],PREAMBLE)
                        self.assertEqual(raw[-4:],zlib.crc32(raw[8:-4]).to_bytes(4,"little"))
                        if raw[20:22] == bytes.fromhex("0800"):
                            self.assertEqual(checksum(raw[22:42]),0)
                        sent.append(raw[8:-4])
                yield
        def app_monitor():
            buf=bytearray()
            while True:
                if (yield app_rx.valid) and (yield app_rx.ready):
                    self.assertEqual((yield app_rx.first),not buf)
                    self.assertEqual((yield app_rx.error),0)
                    self.assertEqual((yield app_rx.be),1)
                    buf.append((yield app_rx.data))
                    if (yield app_rx.last):
                        received.append(bytes(buf));buf.clear()
                if (yield d.reconfigure_request):
                    commands.append((yield d.reconfigure_slot))
                yield
        def feed(frame,bad_crc=False):
            frame=frame.ljust(60,b"\0")
            raw=PREAMBLE+frame+(zlib.crc32(frame)^int(bad_crc)).to_bytes(4,"little")
            for i,b in enumerate(raw):
                yield rx.valid.eq(1);yield rx.data.eq(b);yield rx.be.eq(1)
                yield rx.first.eq(i==0);yield rx.last.eq(i==len(raw)-1)
                yield
                self.assertTrue((yield rx.ready))
            yield rx.valid.eq(0)
            for _ in range(12):yield
        def app_send(frame,complete=True):
            for i,b in enumerate(frame):
                yield app_tx.valid.eq(1);yield app_tx.data.eq(b);yield app_tx.be.eq(1)
                yield app_tx.first.eq(i==0);yield app_tx.last.eq(complete and i==len(frame)-1)
                yield
                self.assertTrue((yield app_tx.ready))
            yield app_tx.valid.eq(0)
            yield
        def wait_wire(typ,limit=12000):
            for _ in range(limit):
                if sent:
                    f=sent.pop(0)
                    if int.from_bytes(f[12:14],"big")==typ:
                        return f
                    self.assertEqual(f,traffic)
                yield
            raise AssertionError("missing management response")
        def proc():
            yield app_rx.ready.eq(1)
            discover=yield from wait_wire(0x0800)
            xid=discover[46:50]
            offer=dhcp(xid,2)
            yield from feed(offer)
            request=yield from wait_wire(0x0800)
            self.assertEqual(request[46:50],xid)
            ack=dhcp(xid,5,lease=30)
            yield from feed(ack)
            for _ in range(2000):
                if (yield d.address_valid):break
                yield
            else:raise AssertionError("no lease")
            self.assertEqual((yield d.ip_address),IP)
            # Broadcast DHCP is copied to application, management unicast is not.
            for _ in range(700):yield
            self.assertEqual(received,[offer,ack])
            received.clear()
            a=l2(b"a"*46,self.TYPE,self.APP)
            b=l2(b"b"*46,self.TYPE,BCAST)
            m=l2(b"m"*46,self.TYPE,0x01005e010203)
            for frame in (a,b,m,l2(b"x"*46,self.TYPE,PEER),l2(b"y"*46,self.TYPE,MAC)):
                yield from feed(frame)
            yield from feed(a,bad_crc=True)
            for _ in range(800):yield
            self.assertEqual(received,[a,b,m])
            received.clear()
            # Saturate app RX; it must not throttle DHCP/ARP/Etherbone.
            yield app_rx.ready.eq(0)
            large=l2(b"r"*1500,self.TYPE,self.APP)
            yield from feed(large)
            yield from feed(large)
            yield from feed(large)
            app_command=ipv4(write_packet(0x18,0),dest=self.APP).ljust(60,b"\0")
            yield d.reconfigure_ready.eq(1)
            yield from feed(app_command)
            # Start a partial application TX and leave it stalled indefinitely.
            yield from app_send(traffic[:30],complete=False)
            yield from feed(ipv4(read_packet()))
            yield from wait_wire(0x0806)
            yield from feed(arp(2))
            reply=yield from wait_wire(0x0800)
            p=EtherbonePacket(32,reply[42:42+int.from_bytes(reply[38:40],"big")-8]);p.decode()
            self.assertEqual(p.records[0].writes.get_datas(),[0x10000,0x0200,1,0x12345678])
            self.assertEqual(commands,[])
            # Complete the partial TX (with a valid final byte); it is allowed
            # to transmit only after last. Drain it before continuous traffic.
            yield app_tx.valid.eq(1);yield app_tx.last.eq(1)
            yield app_tx.data.eq(0x99);yield
            yield app_tx.valid.eq(0);yield app_tx.last.eq(0)
            for _ in range(400):
                if sent:break
                yield
            self.assertEqual(sent.pop(0),(traffic[:30]+b"\x99").ljust(60,b"\0"))
            yield app_rx.ready.eq(1)
            for _ in range(2500):yield
            self.assertEqual(received,[large,app_command])
            # Reuse the same queue after overflow.
            yield from feed(a)
            for _ in range(300):yield
            self.assertEqual(received,[large,app_command,a])
            # Continuous complete application TX, with management demand
            # injected concurrently. At least one app frame must exit intact.
            yield busy.eq(1)
            for _ in range(2200):yield
            yield from feed(ipv4(read_packet(tag=0x4567)))
            reply=yield from wait_wire(0x0800)
            p=EtherbonePacket(32,reply[42:42+int.from_bytes(reply[38:40],"big")-8]);p.decode()
            self.assertEqual(p.records[0].writes.base_addr,0x4567)
            yield busy.eq(0)
            for _ in range(6000):yield
            self.assertTrue(sent)
            self.assertTrue(all(f==traffic for f in sent))
            self.assertEqual(commands,[])
        def app_traffic():
            while True:
                if (yield busy):
                    yield from app_send(traffic)
                else:yield
        run_simulation(top,{"sys":[proc(),passive(app_monitor)(),passive(app_traffic)()],
            "eth_tx":passive(wire_monitor)()},clocks={"sys":10,"eth_tx":10,"eth_rx":10,
            "pmc_net":10,"pmc_rx":10,"pmc_tx":10})

    def test_invalid_application_mac(self):
        for mac in (MAC,0,0xffffffffffff,0x010000000000):
            with self.assertRaises(ValueError):
                PanoLabManagementCore(PHY(),8192,MAC,1,1,0,(0,),application_mac=mac)


    def test_application_queues_at_restart(self):
        from shared.pmc.admission import ManagementAdmission
        top=Module()
        flush=Signal()
        top.submodules.admission=ManagementAdmission(MAC,Signal(32),Signal())
        top.submodules.receiver=r=ApplicationReceive(top.admission,self.APP,flush)
        top.submodules.transmitter=t=ApplicationTransmit(flush)
        frames=[l2(bytes([i])*46,self.TYPE,self.APP) for i in (1,2,3)]
        out_rx,out_tx=[],[]
        def watch(ep,output):
            packet=bytearray()
            while True:
                if (yield ep.valid) and (yield ep.ready):
                    packet.append((yield ep.data))
                    if (yield ep.last):
                        output.append(bytes(packet));packet.clear()
                yield
        def feed(ep,data,last=True):
            for i,b in enumerate(data):
                yield ep.valid.eq(1);yield ep.data.eq(b);yield ep.be.eq(1)
                yield ep.last.eq(last and i==len(data)-1);yield ep.first.eq(i==0)
                yield
                self.assertTrue((yield ep.ready))
            yield ep.valid.eq(0);yield
        def proc():
            yield r.app_rx.ready.eq(0)
            yield t.source.ready.eq(0)
            yield from feed(r.sink,frames[0])
            yield from feed(r.sink,frames[1][:25],False)
            yield from feed(t.app_tx,frames[0])
            yield from feed(t.app_tx,frames[1])
            for _ in range(10):yield
            self.assertTrue((yield t.source.valid))
            # Simulate a MAC restart while the selected TX is blocked,
            # and the native RX stream has an uncommitted partial frame.
            yield flush.eq(1)
            for _ in range(100):yield
            self.assertFalse((yield t.source.valid))
            self.assertTrue((yield r.app_rx.valid))
            yield flush.eq(0)
            yield t.source.ready.eq(1)
            yield r.app_rx.ready.eq(1)
            yield from feed(r.sink,frames[2])
            for _ in range(200):yield
            self.assertEqual(out_rx,[frames[0],frames[2]])
            self.assertEqual(out_tx,[frames[1]])
            # Malformed oversized TX is dropped through last, and the
            # queue can accept a following valid frame.
            yield from feed(t.app_tx,bytes(1531))
            yield from feed(t.app_tx,frames[2])
            for _ in range(100):yield
            self.assertEqual(out_tx,[frames[1],frames[2]])
        run_simulation(top,[proc(),passive(watch)(r.app_rx,out_rx),passive(watch)(t.source,out_tx)])


class CompactChecksumTest(unittest.TestCase):
    def test_native_equivalence_with_ce_and_reset(self):
        import random
        from liteeth.core.ip import LiteEthIPV4Checksum
        rng=random.Random(0x504d43)
        headers=[bytes(20),bytes([255])*20,bytes(range(20))]
        headers += [bytes(rng.randrange(256) for _ in range(20)) for _ in range(128)]
        for skip in (False,True):
            top=Module()
            top.submodules.reference=a=LiteEthIPV4Checksum(skip_checksum=skip)
            top.submodules.compact=b=LiteEthIPV4Checksum(skip_checksum=skip,compact=True)
            top.comb += [b.header.eq(a.header),b.ce.eq(a.ce),b.reset.eq(a.reset)]
            def proc():
                # Abort a partially accumulated header before starting another.
                yield a.header.eq((1<<160)-1)
                yield a.ce.eq(1)
                for _ in range(4): yield
                self.assertFalse((yield b.done))
                for index,raw in enumerate(headers):
                    yield a.reset.eq(1)
                    yield a.ce.eq(1)
                    yield a.header.eq(int.from_bytes(raw,"little"))
                    yield
                    yield a.reset.eq(0)
                    for cycle in range(40):
                        yield a.ce.eq((cycle+index)%4!=0)
                        yield
                        self.assertEqual((yield a.done),(yield b.done))
                        if (yield a.done):break
                    else:raise AssertionError("checksum did not finish")
                    expected=bytearray(raw)
                    if skip:expected[10:12]=bytes(2)
                    self.assertEqual((yield b.value),checksum(expected))
                    self.assertEqual((yield a.value),(yield b.value))
                    for _ in range(3):
                        yield
                        self.assertTrue((yield b.done))
                        self.assertEqual((yield b.value),checksum(expected))
            run_simulation(top,proc())
