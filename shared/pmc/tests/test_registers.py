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
        with TemporaryDirectory(dir="/workspace") as tmp:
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


if __name__ == "__main__":
    unittest.main()
