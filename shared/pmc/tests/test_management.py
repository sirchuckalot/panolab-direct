# SPDX-License-Identifier: GPL-3.0-or-later
"""Actual pinned Etherbone packet path and bounded management bus tests."""
import unittest
from migen import Module, Signal, If
from litex.gen.sim import run_simulation
from litex.soc.interconnect import wishbone
from liteeth.core.udp import LiteEthUDPCrossbar
from litex.tools.remote.etherbone import EtherbonePacket, EtherboneRecord, EtherboneReads, EtherboneWrites
from shared.pmc.management import ManagementBus, PMCManagementEndpoint, LeaseBusGate
from shared.pmc.registers import PMCRegisters

MAC = 0x020000000001
BASE = 0x4000
PEER = 0xc0a80109


class RouterDUT(Module):
    def __init__(self, with_app=True):
        self.master = wishbone.Interface()
        self.submodules.identity = PMCRegisters(MAC, 1, 0x12345678, 2, (0,2))
        if with_app:
            self.app = wishbone.Interface(adr_width=4)
            self.respond = Signal()
            self.fail = Signal()
            self.late = Signal()
            self.writes = Signal(8)
            self.comb += [
                self.app.ack.eq((self.app.cyc & self.app.stb & self.respond) | self.late),
                self.app.err.eq(self.app.cyc & self.app.stb & self.fail),
                self.app.dat_r.eq(0xabcdef00 | self.app.adr),
            ]
            self.sync += If(self.app.cyc & self.app.stb & self.app.we & self.app.ack,
                            self.writes.eq(self.writes + 1))
            self.submodules.router = ManagementBus(self.master,self.identity.bus,
                app_bus=self.app, app_base=BASE, app_size=32, timeout_cycles=8)
        else:
            self.submodules.router = ManagementBus(self.master,self.identity.bus)


def access(bus, addr, data=None, sel=15, bound=24):
    yield bus.adr.eq(addr//4)
    yield bus.we.eq(data is not None)
    yield bus.dat_w.eq(0 if data is None else data)
    yield bus.sel.eq(sel)
    yield bus.cyc.eq(1)
    yield bus.stb.eq(1)
    yield
    for elapsed in range(bound):
        if (yield bus.ack):
            value = (yield bus.dat_r)
            break
        yield
    else:
        raise AssertionError("bus did not terminate")
    yield bus.cyc.eq(0)
    yield bus.stb.eq(0)
    yield
    yield
    return value, elapsed


class ManagementTest(unittest.TestCase):
    def test_lease_gate(self):
        d=Module()
        master=wishbone.Interface()
        slave=wishbone.Interface()
        valid=Signal()
        respond=Signal()
        writes=Signal(8)
        d.submodules.gate=LeaseBusGate(master,slave,valid)
        d.comb += [slave.ack.eq(slave.cyc & slave.stb & respond),
                   slave.dat_r.eq(0x12345678)]
        d.sync += If(slave.ack & slave.we,writes.eq(writes+1))
        def proc():
            yield respond.eq(1)
            self.assertEqual((yield from access(master,0,1))[0],0xffffffff)
            self.assertEqual((yield writes),0)
            yield valid.eq(1)
            yield respond.eq(0)
            yield master.adr.eq(0x1234567)
            yield master.dat_w.eq(1)
            yield master.sel.eq(15)
            yield master.we.eq(1)
            yield master.cyc.eq(1)
            yield master.stb.eq(1)
            for _ in range(5):
                if (yield slave.cyc): break
                yield
            else: raise AssertionError("admitted transaction not forwarded")
            self.assertEqual((yield slave.adr),0x1234567)
            yield valid.eq(0)
            yield
            self.assertTrue((yield slave.cyc))
            self.assertEqual((yield slave.adr),0x1234567)
            yield respond.eq(1)
            yield
            self.assertTrue((yield master.ack))
            yield master.cyc.eq(0)
            yield master.stb.eq(0)
            yield
            yield
            self.assertEqual((yield writes),1)
            self.assertEqual((yield from access(master,0,2))[0],0xffffffff)
            self.assertEqual((yield writes),1)
            yield valid.eq(1)
            self.assertEqual((yield from access(master,0))[0],0x12345678)
            self.assertEqual((yield from access(master,0x10018))[0],0x12345678)
        run_simulation(d,proc())

    def test_no_app_elaboration(self):
        d = RouterDUT(False)
        self.assertFalse(hasattr(d.router, "timeout"))
        self.assertFalse(hasattr(d.router, "app_quarantined"))
        def proc():
            self.assertEqual((yield from access(d.master, 0x10))[0], 0x12345678)
            self.assertEqual((yield from access(d.master, BASE))[0], 0xffffffff)
        run_simulation(d, proc())

    def test_window_bounds_error_timeout_and_late_ack(self):
        d = RouterDUT()
        def proc():
            yield d.respond.eq(1)
            self.assertEqual((yield from access(d.master, BASE+28))[0], 0xabcdef07)
            for addr in (BASE-4, BASE+32, BASE+0x100, 0xffff4000):
                self.assertEqual((yield from access(d.master, addr, 1))[0], 0xffffffff)
            self.assertEqual((yield d.writes), 0)
            yield from access(d.master, BASE, 0xa5)
            self.assertEqual((yield d.writes), 1)
            yield d.respond.eq(0)
            yield d.fail.eq(1)
            self.assertEqual((yield from access(d.master, BASE))[0], 0xffffffff)
            self.assertFalse((yield d.router.app_quarantined))
            yield d.fail.eq(0)
            val, elapsed = yield from access(d.master, BASE)
            self.assertEqual(val, 0xffffffff)
            self.assertLessEqual(elapsed, 10)
            self.assertTrue((yield d.router.app_quarantined))
            yield d.late.eq(1)
            self.assertEqual((yield from access(d.master, 0x10))[0], 0x12345678)
            self.assertEqual((yield from access(d.master, BASE, 2))[0], 0xffffffff)
            self.assertFalse((yield d.app.cyc))
            self.assertEqual((yield d.writes), 1)
            self.assertEqual((yield from access(d.master, 0))[0], 0x10000)
        run_simulation(d, proc())

    def test_bad_window(self):
        for base,size in [(0,4),(0x7fc,4),(BASE+1,4),(BASE,0),(BASE,68),(0xfffffffc,8)]:
            with self.assertRaises(ValueError):
                ManagementBus(wishbone.Interface(),wishbone.Interface(),
                    app_bus=wishbone.Interface(adr_width=4),app_base=base,app_size=size)

    def test_real_etherbone_over_udp(self):
        top = Module()
        class UDP(Module):
            def __init__(self):
                self.submodules.crossbar = LiteEthUDPCrossbar(dw=32)
        top.submodules.udp = UDP()
        top.app = wishbone.Interface(adr_width=4)
        top.app_respond = Signal()
        top.app_late = Signal()
        top.comb += [top.app.ack.eq((top.app.cyc & top.app.stb & top.app_respond) | top.app_late),
                     top.app.dat_r.eq(0xabcd0000 | top.app.adr)]
        top.submodules.endpoint = PMCManagementEndpoint(top.udp, MAC,1,0x12345678,2,(0,2),
            app_bus=top.app, app_base=BASE, app_size=32, timeout_cycles=8)
        rx = top.udp.crossbar.master.sink
        tx = top.udp.crossbar.master.source
        requests = []
        bus_cycles = []
        replies = []

        def monitor():
            # Consume actual UDP replies.
            buf = bytearray()
            while True:
                bus = top.endpoint.etherbone.wishbone.bus
                if (yield bus.cyc) and (yield bus.stb) and (yield bus.ack):
                    bus_cycles.append(((yield bus.adr),(yield bus.we)))
                if (yield top.endpoint.identity.request):
                    requests.append((yield top.endpoint.identity.request_slot))
                if (yield tx.valid) and (yield tx.ready):
                    self.assertEqual((yield tx.src_port), 1234)
                    self.assertEqual((yield tx.dst_port), 1234)
                    self.assertEqual((yield tx.ip_address), PEER)
                    word = (yield tx.data).to_bytes(4, 'little')
                    mask = (yield tx.be)
                    buf.extend(word[i] for i in range(4) if mask & (1 << i))
                    if (yield tx.last):
                        self.assertEqual(len(buf),(yield tx.length))
                        replies.append(bytes(buf))
                        buf.clear()
                yield

        def send(packet, padding=b''):
            packet.encode()
            yield from send_payload(packet.bytes + padding)

        def send_payload(payload):
            yield rx.ip_address.eq(PEER)
            yield rx.src_port.eq(1234)
            yield rx.dst_port.eq(1234)
            yield rx.length.eq(len(payload))
            for i in range(0, len(payload), 4):
                word = payload[i:i+4]
                yield rx.valid.eq(1)
                yield rx.data.eq(int.from_bytes(word, 'little'))
                yield rx.be.eq((1 << len(word))-1)
                yield rx.first.eq(i==0)
                yield rx.last.eq(i+4>=len(payload))
                yield
                for _ in range(1000):
                    if (yield rx.ready):
                        break
                    yield
                else:
                    raise AssertionError("UDP input stalled")
            yield rx.valid.eq(0)
            yield

        def read_packet(addrs, tag):
            p = EtherbonePacket(32)
            r = EtherboneRecord(addr_size=4)
            r.reads = EtherboneReads(addr_size=4, addrs=addrs)
            r.reads.base_ret_addr = tag
            r.rcount = len(r.reads)
            p.records = [r]
            return p

        def write_packet(addr,data):
            p=EtherbonePacket(32)
            r=EtherboneRecord(addr_size=4)
            values = data if isinstance(data,list) else [data]
            r.writes=EtherboneWrites(addr_size=4,base_addr=addr,datas=iter(values))
            r.wcount=len(values)
            p.records=[r]
            return p

        def expect_reply(tag, values):
            for _ in range(1200):
                if replies:
                    break
                yield
            else:
                raise AssertionError("Etherbone reply missing")
            p=EtherbonePacket(32,replies.pop(0))
            p.decode()
            record=p.records[0]
            self.assertEqual(record.writes.base_addr,tag)
            self.assertEqual(record.writes.get_datas(),values)

        def proc():
            yield tx.ready.eq(1)
            yield top.endpoint.identity.ready.eq(1)
            probe = EtherbonePacket(32)
            probe.pf = 1
            yield from send(probe, bytes(4))
            for _ in range(1000):
                if replies: break
                yield
            else: raise AssertionError('probe response missing')
            response = EtherbonePacket(32,replies.pop(0))
            response.decode()
            self.assertEqual(response.pr, 1)
            self.assertEqual(response.pf, 0)
            # The native TX buffer must hold complete response metadata
            # and the presented first word during downstream backpressure.
            yield tx.ready.eq(0)
            yield from send(read_packet([0,4,8,0x10],0x103))
            for _ in range(1200):
                if (yield tx.valid): break
                yield
            else: raise AssertionError("no buffered response")
            fields=(tx.data,tx.be,tx.last,tx.length,tx.ip_address,tx.src_port,tx.dst_port)
            snapshot=[]
            for field in fields: snapshot.append((yield field))
            for _ in range(32):
                yield
                self.assertTrue((yield tx.valid))
                for field,value in zip(fields,snapshot):
                    self.assertEqual((yield field),value)
            yield tx.ready.eq(1)
            yield from expect_reply(0x103,[0x10000,0x0200,1,0x12345678])
            yield from send(write_packet(0x10,0))
            yield from send(write_packet(0x18,99))
            yield from send(write_packet(0x10018,0))
            for _ in range(100): yield
            before = list(bus_cycles)
            for address in (0x19,0x1a,0x1b):
                yield from send(write_packet(address,2))
            yield from send(write_packet(0xfffffffc,[0,0]))
            yield from send(read_packet([0,0x11],0x101))
            # The registered word count must never leak across a truncated
            # record. Exercise all header cut points, an excessive count,
            # and a valid frame immediately after the rejected prefix.
            short=write_packet(0x18,2)
            short.encode()
            for n in (4,8,12,16):
                yield from send_payload(short.bytes[:n])
            oversized=bytearray(short.bytes)
            oversized[10]=255
            yield from send_payload(oversized)
            yield from send_payload(short.bytes+b'\x00'*4)
            # A mixed record must be rejected atomically, including its
            # valid reconfiguration write, when a later read is unaligned.
            mixed=write_packet(0x18,2)
            mixed.records[0].reads=EtherboneReads(addr_size=4,addrs=[0x11])
            mixed.records[0].reads.base_ret_addr=0x101
            mixed.records[0].rcount=1
            yield from send(mixed)
            for _ in range(200): yield
            self.assertEqual(requests,[])
            self.assertEqual(replies,[])
            self.assertEqual(bus_cycles,before)
            yield from send(read_packet([0],0x115))
            yield from expect_reply(0x115,[0x10000])
            yield from send(write_packet(0x18,2))
            for _ in range(200): yield
            self.assertEqual(requests,[2])
            yield top.app_respond.eq(1)
            yield from send(read_packet([BASE+4,0x10],0x104))
            yield from expect_reply(0x104,[0xabcd0001,0x12345678])
            yield top.app_respond.eq(0)
            yield from send(read_packet([BASE,0x10],0x108))
            yield from expect_reply(0x108,[0xffffffff,0x12345678])
            self.assertTrue((yield top.endpoint.router.app_quarantined))
            yield top.app_late.eq(1)
            yield from send(read_packet([BASE,0x10],0x10c))
            yield from expect_reply(0x10c,[0xffffffff,0x12345678])
        from litex.gen.sim import passive
        run_simulation(top,[proc(),passive(monitor)()])


if __name__ == "__main__":
    unittest.main()
