# SPDX-License-Identifier: GPL-3.0-or-later
"""Connected native Ethernet/ARP/IPv4/UDP/DHCP/Etherbone simulation."""
import struct
import zlib
import unittest
from migen import Module
from migen.sim import run_simulation, passive
from litex.soc.interconnect import stream
from liteeth.common import eth_phy_description
from litex.tools.remote.etherbone import EtherbonePacket, EtherboneRecord, EtherboneReads
from shared.pmc.core import PanoLabManagementCore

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

def dhcp(xid,msg,lease=10,offered=IP,server=SERVER,dest=BCAST,target=0xffffffff):
    p=bytearray(236)
    p[:4]=bytes([2,1,6,0])
    p[4:8]=xid
    p[16:20]=offered.to_bytes(4,"big")
    p[20:24]=server.to_bytes(4,"big")
    p[28:34]=MAC.to_bytes(6,"big")
    p+=bytes.fromhex("63825363")+bytes([53,1,msg,54,4])+server.to_bytes(4,"big")+bytes([51,4])+lease.to_bytes(4,"big")+bytes([255])
    return ipv4(p,target,dest,67,68)

def arp(op):
    return l2(struct.pack("!HHBBH",1,0x0800,6,4,op)+PEER.to_bytes(6,"big")+SERVER.to_bytes(4,"big")+
              (MAC if op==2 else 0).to_bytes(6,"big")+IP.to_bytes(4,"big"),0x0806,MAC if op==2 else BCAST)

def read_packet():
    p=EtherbonePacket(32)
    r=EtherboneRecord(addr_size=4)
    r.reads=EtherboneReads(addr_size=4,addrs=[0,4,8,0x10])
    r.reads.base_ret_addr=0x1234
    r.rcount=len(r.reads)
    p.records=[r];p.encode()
    return p.bytes

class PHY(Module):
    dw=8
    tx_clk_freq=125e6
    def __init__(self):
        self.source=stream.Endpoint(eth_phy_description(8))
        self.sink=stream.Endpoint(eth_phy_description(8))

class NetworkTest(unittest.TestCase):
    def test_dhcp_and_etherbone(self):
        top=Module()
        top.submodules.phy=PHY()
        top.submodules.pmc=PanoLabManagementCore(top.phy,8192,MAC,1,0x12345678,0,(0,))
        d=top.pmc; rx=top.phy.source; tx=top.phy.sink
        sent=[]
        def monitor():
            buf=bytearray()
            yield tx.ready.eq(1)
            while True:
                if (yield tx.valid) and (yield tx.ready):
                    buf.append((yield tx.data))
                    if (yield tx.last):
                        raw=bytes(buf);buf.clear()
                        self.assertEqual(raw[:8],PREAMBLE)
                        self.assertEqual(raw[-4:],zlib.crc32(raw[8:-4]).to_bytes(4,"little"))
                        sent.append(raw[8:-4])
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
        def wait_frame(typ,limit=2500):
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
            yield from send(dhcp(xid,2))
            request=yield from wait_frame(0x0800)
            self.assertEqual(request[42+240:42+243],bytes([53,1,3]))
            self.assertEqual(request[46:50],xid)
            self.assertFalse((yield d.address_valid))
            yield from send(dhcp(xid,5))
            for _ in range(2000):
                if (yield d.address_valid):break
                yield
            else:raise AssertionError("DHCP did not acquire")
            self.assertEqual((yield d.ip_address),IP)
            yield from send(ipv4(read_packet(),target=IP+1))
            yield from send(ipv4(read_packet(),dest=PEER))
            yield from send(ipv4(read_packet()),bad_crc=True)
            for _ in range(500):yield
            self.assertEqual(sent,[])
            yield from send(ipv4(read_packet()))
            req=yield from wait_frame(0x0806)
            self.assertEqual(req[20:22],bytes([0,1]))
            yield from send(arp(2))
            reply=yield from wait_frame(0x0800)
            self.assertEqual(reply[:6],PEER.to_bytes(6,"big"))
            self.assertEqual(reply[26:30],IP.to_bytes(4,"big"))
            length=int.from_bytes(reply[38:40],"big")-8
            p=EtherbonePacket(32,reply[42:42+length]);p.decode()
            self.assertEqual(p.records[0].writes.base_addr,0x1234)
            self.assertEqual(p.records[0].writes.get_datas(),[0x10000,0x0200,1,0x12345678])
        run_simulation(top,{"sys":proc(),"eth_tx":passive(monitor)()},clocks={"sys":10,"eth_tx":10,"eth_rx":10})
