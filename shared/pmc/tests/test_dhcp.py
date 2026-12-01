"""Directed simulation of the PMC DHCP ownership controller."""
import unittest
from migen import Module, Signal
from migen.sim import run_simulation
from shared.pmc.dhcp import DHCPLease, DHCPAddress
from liteeth.core.udp import LiteEthUDPCrossbar

FREQ = 8
IP = 0xc0a80164

class Engine(Module):
    def __init__(self):
        self.start = Signal()
        self.done = Signal(reset=1)
        self.timeout = Signal()
        self.ip_address = Signal(32)
        self.lease_time = Signal(32)

class DUT(Module):
    def __init__(self):
        self.submodules.engine = Engine()
        self.submodules.lease = DHCPLease(self.engine, FREQ)

def await_start(dut, bound=40):
    for _ in range(bound):
        if (yield dut.engine.start):
            yield
            yield dut.engine.done.eq(0)
            yield
            yield
            return
        yield
    raise AssertionError("no acquisition start")

def complete(dut, ip, lease, timeout=False):
    e = dut.engine
    yield e.ip_address.eq(ip)
    yield e.lease_time.eq(lease)
    if timeout:
        yield e.timeout.eq(1)
        yield
        yield e.timeout.eq(0)
        yield
    yield e.done.eq(1)
    yield
    yield

class LeaseTests(unittest.TestCase):
    def test_acquire_expire_and_reacquire(self):
        d = DUT()
        def proc():
            yield from await_start(d)
            assert not (yield d.lease.address_valid)
            yield from complete(d, IP, 2)
            assert (yield d.lease.address_valid)
            assert (yield d.lease.ip_address) == IP
            count = 0
            while (yield d.lease.address_valid):
                count += 1
                assert (yield d.lease.ip_address) == IP
                assert count <= 2*FREQ
                yield
            assert count == 2*FREQ
            assert (yield d.lease.ip_address) == 0
            yield from await_start(d)
            # The pinned engine may retain the previous successful outputs.
            yield from complete(d, IP, 2, timeout=True)
            assert not (yield d.lease.address_valid)
            assert (yield d.lease.ip_address) == 0
            for _ in range(3):
                assert not (yield d.engine.start)
                yield
            yield from await_start(d)
            yield from complete(d, IP+1, 1)
            assert (yield d.lease.address_valid)
            assert (yield d.lease.ip_address) == IP+1
        run_simulation(d, proc())

    def test_reject_invalid_acquisitions(self):
        d = DUT()
        def proc():
            for ip, seconds in [(IP,0),(0,5),(0xffffffff,5),(0xe0010203,5),(0x7f000001,5)]:
                yield from await_start(d)
                yield from complete(d, ip, seconds)
                assert not (yield d.lease.address_valid)
                assert (yield d.lease.ip_address) == 0
            yield from await_start(d)
            yield from complete(d, IP, 1)
            assert (yield d.lease.address_valid)
        run_simulation(d, proc())

    def test_idle_is_not_success(self):
        d = DUT()
        def proc():
            yield d.engine.ip_address.eq(IP)
            yield d.engine.lease_time.eq(100)
            for _ in range(12):
                assert not (yield d.lease.address_valid)
                yield
        run_simulation(d, proc())

    def test_existing_engine_integration_elaborates(self):
        class UDP(Module):
            def __init__(self):
                self.submodules.crossbar = LiteEthUDPCrossbar(dw=8)
        top = Module()
        top.submodules.udp = UDP()
        top.submodules.dhcp = DHCPAddress(top.udp, 0x020000000001, 50_000_000)
        top.get_fragment()

    def test_real_engine_packet_exchange(self):
        from liteeth.core.dhcp import LiteEthDHCP
        from liteeth.core.udp import LiteEthUDPUserPort
        top = Module()
        port = LiteEthUDPUserPort(32)
        freq = 4096
        mac = 0x020000000001
        top.submodules.engine = LiteEthDHCP(port, freq, strict_reply=True)
        top.submodules.lease = DHCPLease(top.engine, freq)
        top.comb += top.engine.mac_address.eq(mac)

        def receive_tx():
            data = bytearray()
            for _ in range(3*freq):
                if (yield port.sink.valid) and (yield port.sink.ready):
                    data.extend((yield port.sink.data).to_bytes(4, "little"))
                    if (yield port.sink.last):
                        yield
                        return bytes(data)
                yield
            raise AssertionError("no DHCP TX packet")

        def send_reply(xid, message_type, address, seconds, server=0xc0a80101, identifier=True, op=2):
            header = bytearray(236)
            header[:4] = bytes([op,1,6,0])
            header[4:8] = xid
            header[16:20] = address.to_bytes(4, "big")
            header[20:24] = server.to_bytes(4,'big')
            header[28:34] = mac.to_bytes(6, "big")
            packet = bytes(header) + bytes.fromhex("63825363") + bytes([53,1,message_type]) + ((bytes([54,4]) + server.to_bytes(4,'big')) if identifier else b'') + bytes([51,4]) + seconds.to_bytes(4,"big") + bytes([255])
            yield port.source.src_port.eq(67)
            yield port.source.dst_port.eq(68)
            yield port.source.ip_address.eq(0xc0a80101)
            yield port.source.length.eq(len(packet))
            for offset in range(0, len(packet), 4):
                word = packet[offset:offset+4]
                yield port.source.valid.eq(1)
                yield port.source.data.eq(int.from_bytes(word,"little"))
                yield port.source.be.eq((1 << len(word))-1)
                yield port.source.last.eq(offset+4 >= len(packet))
                yield
                for _ in range(100):
                    if (yield port.source.ready):
                        break
                    yield
                else:
                    raise AssertionError("DHCP RX stalled")
            yield port.source.valid.eq(0)
            yield

        def proc():
            yield port.sink.ready.eq(1)
            discover = yield from receive_tx()
            assert discover[240:243] == bytes([53,1,1]), discover[240:243]
            assert not (yield top.lease.address_valid)
            yield from send_reply(discover[4:8], 2, IP, 1)
            request = yield from receive_tx()
            assert request[240:243] == bytes([53,1,3]), request[240:243]
            assert request[4:8] == discover[4:8]
            assert not (yield top.lease.address_valid)
            # Wrong offer/address, server, missing identifier, BOOTREQUEST, XID and zero lease.
            for xid,ip,seconds,server,identifier,op in [
                (request[4:8],IP+1,1,0xc0a80101,True,2),
                (request[4:8],IP,1,0xc0a80102,True,2),
                (request[4:8],IP,1,0xc0a80101,False,2),
                (request[4:8],IP,1,0xc0a80101,True,1),
                (bytes(4),IP,1,0xc0a80101,True,2),
                (request[4:8],IP,0,0xc0a80101,True,2),
            ]:
                yield from send_reply(xid,5,ip,seconds,server,identifier,op)
                for _ in range(40):yield
                assert not (yield top.lease.address_valid)
            yield from send_reply(request[4:8], 5, IP, 1)
            for _ in range(100):
                if (yield top.lease.address_valid):
                    break
                yield
            else:
                raise AssertionError("real engine did not acquire lease")
            assert (yield top.lease.ip_address) == IP
            for _ in range(freq):
                assert (yield top.lease.address_valid)
                yield
            assert not (yield top.lease.address_valid)
            assert (yield top.lease.ip_address) == 0
            second = yield from receive_tx()
            assert second[4:8] != discover[4:8]
            for _ in range(freq+100):
                assert not (yield top.lease.address_valid)
                assert (yield top.lease.ip_address) == 0
                yield
            # The actual pinned engine may clear its outputs on reset;
            # ownership is invalid independently of that implementation detail.
            third = yield from receive_tx()
            assert third[4:8] not in (second[4:8], discover[4:8])
            # A delayed OFFER from a prior acquisition must not start REQUEST.
            yield from send_reply(discover[4:8], 2, IP, 1)
            for _ in range(80):
                assert not (yield port.sink.valid)
                assert not (yield top.lease.address_valid)
                yield
            yield from send_reply(third[4:8], 2, IP+1, 1)
            request = yield from receive_tx()
            assert request[4:8] == third[4:8]
            yield from send_reply(request[4:8], 5, IP+1, 1)
            for _ in range(100):
                if (yield top.lease.address_valid): break
                yield
            else: raise AssertionError("retry acquisition failed")
            assert (yield top.lease.ip_address) == IP+1
        run_simulation(top, proc())

if __name__ == "__main__":
    unittest.main()
