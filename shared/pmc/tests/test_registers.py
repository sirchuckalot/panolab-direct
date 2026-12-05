# SPDX-License-Identifier: GPL-3.0-or-later
"""PMC v1 common CSR ABI and command boundary regression."""
import csv
import io
import unittest
from migen.sim import run_simulation
from shared.pmc.registers import PMCRegisters, validate_mac

MAC = 0x001122334455  # synthetic fixture, never deployed


class RegistersTest(unittest.TestCase):
    def make(self, slot=2):
        return PMCRegisters(MAC, 0x1234, 0x5678, slot, (0, 2, 7))

    def test_export_stable(self):
        expected = [
            ["csr_register", "pmc_interface_version", "0x00000000", "1", "ro"],
            ["csr_register", "pmc_management_mac", "0x00000004", "2", "ro"],
            ["csr_register", "pmc_board_id", "0x0000000c", "1", "ro"],
            ["csr_register", "pmc_image_id", "0x00000010", "1", "ro"],
            ["csr_register", "pmc_image_slot", "0x00000014", "1", "ro"],
            ["csr_register", "pmc_reconfigure", "0x00000018", "1", "rw"],
        ]
        for slot in (0, 2, 7):
            rows = list(csv.reader(io.StringIO(self.make(slot).csr_csv())))
            self.assertEqual([r for r in rows if r and r[0] == "csr_register"], expected)

    def test_host_consumes_generated_csv(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from litex.tools.remote.comm_udp import CommUDP
        from litex.tools.remote.csr_builder import CSRBuilder
        from unittest.mock import Mock
        d = self.make()
        with TemporaryDirectory(dir="/repo/build") as tmp:
            path = Path(tmp)/"csr.csv"
            path.write_text(d.csr_csv())
            # Constructor only: no network socket or physical device access.
            comm = CommUDP(csr_csv=str(path))
            self.assertEqual(comm.regs.pmc_management_mac.addr, 4)
            self.assertEqual(comm.port, 1234)
            fake = Mock()
            fake.read.return_value = [0x0011, 0x22334455]
            host = CSRBuilder(fake, str(path))
            self.assertEqual(host.regs.pmc_management_mac.read(), MAC)
            fake.read.assert_called_once_with(4, length=2)
            with self.assertRaises(KeyError):
                host.regs.pmc_image_id.write(1)
            host.regs.pmc_reconfigure.write(7)
            fake.write.assert_called_once_with(0x18, [7])

    def test_identity_and_command(self):
        d = self.make()
        requests = []
        def access(adr, we=0, data=0, sel=15):
            b = d.bus
            yield b.adr.eq(adr)
            yield b.we.eq(we)
            yield b.dat_w.eq(data)
            yield b.sel.eq(sel)
            yield b.cyc.eq(1)
            yield b.stb.eq(1)
            yield
            for _ in range(8):
                if (yield d.request):
                    requests.append((yield d.request_slot))
                if (yield b.ack):
                    result = (yield b.dat_r)
                    break
                yield
            else:
                raise AssertionError("bus failed to terminate")
            yield b.cyc.eq(0)
            yield b.stb.eq(0)
            yield
            return result

        def proc():
            yield d.ready.eq(1)
            values = [0x10000, 0x0011, 0x22334455, 0x1234, 0x5678, 2, 0]
            for a, v in enumerate(values):
                self.assertEqual((yield from access(a)), v)
                if a < 6:
                    yield from access(a, 1, 0xffffffff)
                    self.assertEqual((yield from access(a)), v)
            for a, sel in [(6, 1), (6, 0), (0x200006, 15), (7, 15), (512, 15)]:
                yield from access(a, 1, 0, sel)
            yield from access(6, 1, 99)
            self.assertEqual(requests, [])
            for slot in (2, 0, 7):
                yield from access(6, 1, slot)
            self.assertEqual(requests, [2, 0, 7])
            yield d.ready.eq(0)
            yield
            yield from access(6, 1, 2)
            self.assertEqual(requests, [2, 0, 7])
            self.assertEqual((yield from access(6)), 0)
            self.assertEqual((yield from access(0x200006)), 0xffffffff)
        run_simulation(d, proc())

    def test_invalid_parameters(self):
        for mac in (0, 0xffffffffffff, 0x010000000000, -1, 1<<48, True):
            with self.assertRaises(ValueError):
                validate_mac(mac)
        for slots in [(2,), (0,), (0, 2, 2), (0, 2, -1), (0, 2, 1<<32)]:
            with self.assertRaises(ValueError):
                PMCRegisters(MAC, 1, 2, 2, slots)
        with self.assertRaises(ValueError):
            PMCRegisters(MAC, 1<<32, 2, 2, (0, 2))


class Spartan6ICAPTest(unittest.TestCase):
    # Synthetic addresses/opcode: not a board-qualified flash layout.
    SLOTS = {0:0x123456, 2:0x654321, 7:0xabcdef}

    def test_exact_slot_words_and_one_shot(self):
        from boards.pano_g2_rev_b.bsp import Spartan6ICAP
        from migen import Module
        from migen.sim import passive

        for slot,address in self.SLOTS.items():
            top = Module()
            top.submodules.icap = d = Spartan6ICAP(self.SLOTS, 0x0b, 125_000_000,
                                                   simulation=True)
            top.submodules.regs = r = PMCRegisters(MAC, 1, 2, 2, tuple(self.SLOTS))
            top.comb += [d.request.eq(r.request), d.slot.eq(r.request_slot),
                         r.ready.eq(d.ready)]
            observed=[]
            def monitor():
                previous=0
                while True:
                    clock=(yield d.clock)
                    if clock and not previous and not (yield d.ce):
                        observed.append((yield d.wire_data))
                    previous=clock
                    yield
            def access(addr,data,sel=15):
                yield r.bus.adr.eq(addr)
                yield r.bus.dat_w.eq(data)
                yield r.bus.we.eq(1)
                yield r.bus.sel.eq(sel)
                yield r.bus.cyc.eq(1)
                yield r.bus.stb.eq(1)
                for _ in range(10):
                    yield
                    if (yield r.bus.ack): break
                else: raise AssertionError("missing Wishbone ACK")
                yield r.bus.cyc.eq(0)
                yield r.bus.stb.eq(0)
                yield
            def proc():
                yield from access(6, 99)
                yield from access(6, slot, 1)
                yield from access(0x200006, slot)
                for _ in range(32): yield
                self.assertEqual(observed,[])
                self.assertTrue((yield d.ready))
                yield from access(6,slot)
                yield from access(6,7 if slot!=7 else 0)
                for _ in range(300):
                    if (yield d.done):break
                    yield
                else:raise AssertionError("ICAP sequence did not terminate")
                self.assertFalse((yield d.ready))
                self.assertTrue((yield d.ce))
                yield from access(6,0)
                for _ in range(64): yield
                expected=[0xffff,0xaa99,0x5566,0x3261,address&0xffff,
                    0x3281,0x0b00|(address>>16),0x32a1,0x3456,
                    0x32c1,0x0b12,0x30a1,0x000e,0x2000]
                def reverse_byte(b): return int(format(b,"08b")[::-1],2)
                expected_wire=[reverse_byte(w>>8)*256+reverse_byte(w&255)
                               for w in expected]
                self.assertEqual(observed,expected_wire)
            run_simulation(top,[proc(),passive(monitor)()])

    def test_clock_phase_and_adapter_rejects_invalid_request(self):
        from boards.pano_g2_rev_b.bsp import Spartan6ICAP
        d = Spartan6ICAP(self.SLOTS, 0x0b, 125_000_000, simulation=True)
        def proc():
            # Direct adapter validation, independent of PMC CSR filtering.
            yield d.slot.eq(0xffffffff)
            yield d.request.eq(1)
            for _ in range(32):
                yield
                self.assertTrue((yield d.ready))
                self.assertTrue((yield d.ce))
            yield d.slot.eq(2)
            yield
            yield d.request.eq(0)
            previous = (yield d.clock)
            last_rise = None
            last_change = 0
            previous_data = ((yield d.ce), (yield d.wire_data))
            active_edges = 0
            for cycle in range(300):
                yield
                data = ((yield d.ce), (yield d.wire_data))
                if data != previous_data:
                    self.assertFalse((yield d.clock))
                    last_change = cycle
                clock=(yield d.clock)
                if clock and not previous:
                    if last_rise is not None:
                        self.assertEqual(cycle-last_rise,16)
                    last_rise=cycle
                    if not data[0]:
                        self.assertGreaterEqual(cycle-last_change,8)
                        active_edges += 1
                previous=clock
                previous_data=data
            self.assertEqual(active_edges,14)
            self.assertTrue((yield d.done))
            self.assertFalse((yield d.ready))
        run_simulation(d,proc())

    def test_conservative_icap_clock_bound(self):
        from boards.pano_g2_rev_b.bsp import Spartan6ICAP
        Spartan6ICAP(self.SLOTS,0x0b,192_000_000,simulation=True)
        with self.assertRaisesRegex(ValueError,"12 MHz"):
            Spartan6ICAP(self.SLOTS,0x0b,192_000_001,simulation=True)

    def test_invalid_slot_configuration(self):
        from boards.pano_g2_rev_b.bsp import Spartan6ICAP
        for slots in ({}, {1:0}, {0:-1}, {0:1<<24}, {0:1,2:1},
                      {0:1,-1:2}, {0:1,True:2}):
            with self.assertRaises(ValueError):
                Spartan6ICAP(slots,0x0b,125_000_000,simulation=True)
        with self.assertRaises(ValueError):
            Spartan6ICAP(self.SLOTS,0,125_000_000,simulation=True)

if __name__ == "__main__":
    unittest.main()
