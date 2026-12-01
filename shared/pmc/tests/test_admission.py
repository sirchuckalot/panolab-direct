# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from migen import Signal
from migen.sim import run_simulation
from shared.pmc.admission import ManagementAdmission

MAC=0x020000000001
PEER=0x020000000002
IP=0xc0a80164
SERVER=0xc0a80101

def frame(payload, target=IP, dest=MAC, src_port=1234, dst_port=1234):
    udp=struct.pack("!HHHH",src_port,dst_port,len(payload)+8,0)+payload
    header=struct.pack("!BBHHHBBHII",0x45,0,len(udp)+20,0,0,64,17,0,SERVER,target)
    return dest.to_bytes(6,"big")+PEER.to_bytes(6,"big")+b"\x08\x00"+header+udp

def arp(dest=MAC):
    return dest.to_bytes(6,"big")+PEER.to_bytes(6,"big")+b"\x08\x06"+bytes(28)

def dhcp_payload():
    p=bytearray(252)
    p[16:20]=IP.to_bytes(4,"big")
    return bytes(p)

class AdmissionTests(unittest.TestCase):
    def test_destination_policy_and_complete_drop(self):
        ip=Signal(32,reset=IP)
        valid=Signal()
        d=ManagementAdmission(MAC,ip,valid,depth=512)
        packets=[]
        def monitor():
            b=bytearray()
            while True:
                if (yield d.source.valid) and (yield d.source.ready):
                    b.append((yield d.source.data))
                    if (yield d.source.last):
                        packets.append(bytes(b));b.clear()
                yield
        def send(data,error=False):
            for i,b in enumerate(data):
                yield d.sink.valid.eq(1)
                yield d.sink.data.eq(b)
                yield d.sink.be.eq(1)
                yield d.sink.first.eq(i==0)
                yield d.sink.last.eq(i==len(data)-1)
                yield d.sink.error.eq(error and i==len(data)-1)
                yield
                self.assertTrue((yield d.sink.ready))
            yield d.sink.valid.eq(0)
            yield
        def proc():
            yield d.source.ready.eq(1)
            good_dhcp=frame(dhcp_payload(),target=0xffffffff,dest=0xffffffffffff,src_port=67,dst_port=68)
            unicast=frame(dhcp_payload(),src_port=67,dst_port=68)
            for p in [frame(b"12345678"),arp(),frame(dhcp_payload(),target=IP+1,src_port=67,dst_port=68),good_dhcp,unicast]:
                yield from send(p)
            for _ in range(700): yield
            self.assertEqual(packets,[good_dhcp,unicast])
            yield valid.eq(1)
            yield
            good=frame(b"12345678")
            a=arp(0xffffffffffff)
            bad=[frame(b"12345678",target=IP+1),frame(b"12345678",dest=PEER),frame(b"12345678",dest=0xffffffffffff),good[:-1],good_dhcp,frame(b"12345678",dst_port=99)]
            for p in bad: yield from send(p)
            yield from send(good,error=True)
            yield from send(a)
            yield from send(good)
            for _ in range(200): yield
            self.assertEqual(packets,[good_dhcp,unicast,a,good])
            yield valid.eq(0)
            yield
            yield from send(good)
            for _ in range(100): yield
            self.assertEqual(packets,[good_dhcp,unicast,a,good])
        from migen.sim import passive
        run_simulation(d,[proc(),passive(monitor)()])

    def test_lease_generation_and_overflow(self):
        ip=Signal(32,reset=IP)
        valid=Signal(reset=1)
        d=ManagementAdmission(MAC,ip,valid,depth=128)
        packets=[]
        def monitor():
            b=bytearray()
            while True:
                if (yield d.source.valid) and (yield d.source.ready):
                    b.append((yield d.source.data))
                    if (yield d.source.last):
                        packets.append(bytes(b)); b.clear()
                yield
        def send(data, invalidate_at=None):
            for i,b in enumerate(data):
                if i==invalidate_at:
                    yield valid.eq(0)
                yield d.sink.valid.eq(1)
                yield d.sink.data.eq(b)
                yield d.sink.be.eq(1)
                yield d.sink.first.eq(i==0)
                yield d.sink.last.eq(i==len(data)-1)
                yield
                self.assertTrue((yield d.sink.ready))
            yield d.sink.valid.eq(0)
            yield
        def proc():
            # Hold a presented frame and queue another. A third frame
            # exceeds the remaining capacity and must not leak a prefix.
            yield d.source.ready.eq(0)
            first=frame(b"first123")
            queued=frame(b"queued12")
            overflow=frame(b"overflow")
            yield from send(first)
            for _ in range(5): yield
            self.assertTrue((yield d.source.valid))
            yield from send(queued)
            yield from send(overflow)
            yield valid.eq(0)
            yield
            yield valid.eq(1)
            yield ip.eq(IP+1)
            yield d.source.ready.eq(1)
            for _ in range(200): yield
            # Only the already-presented packet may complete.
            self.assertEqual(packets,[first])
            interrupted=frame(b"interrup",target=IP+1)
            yield from send(interrupted,invalidate_at=30)
            for _ in range(100): yield
            self.assertEqual(packets,[first])
            yield valid.eq(1)
            yield
            new=frame(b"newlease",target=IP+1)
            yield from send(new)
            for _ in range(100): yield
            self.assertEqual(packets,[first,new])
        from migen.sim import passive
        run_simulation(d,[proc(),passive(monitor)()])
