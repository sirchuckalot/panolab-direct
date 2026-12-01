# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression for write-only memory ports in the pinned Migen simulator."""
import unittest
from migen import Module, Memory
from migen.fhdl.specials import WRITE_FIRST, READ_FIRST, NO_CHANGE
from migen.sim import run_simulation


class WriteOnlyMemoryTest(unittest.TestCase):
    def test_write_only_memory_modes(self):
        for mode in (WRITE_FIRST, READ_FIRST, NO_CHANGE):
            with self.subTest(mode=mode):
                top = Module()
                mem = Memory(16, 4, init=[0x1234, 0, 0, 0])
                wr = mem.get_port(write_capable=True, read_capable=False,
                                  we_granularity=8, mode=mode)
                rd = mem.get_port(has_re=True)
                top.specials += mem, wr, rd
                self.assertIsNone(wr.dat_r)
                def proc():
                    yield wr.adr.eq(0)
                    yield wr.dat_w.eq(0xabcd)
                    yield wr.we.eq(1)
                    yield
                    yield wr.we.eq(0)
                    yield rd.adr.eq(0)
                    yield rd.re.eq(1)
                    yield
                    yield
                    self.assertEqual((yield rd.dat_r), 0x12cd)
                    yield wr.adr.eq(1)
                    yield wr.dat_w.eq(0x5678)
                    yield wr.we.eq(3)
                    yield
                    yield wr.we.eq(0)
                    yield rd.adr.eq(1)
                    yield
                    yield
                    self.assertEqual((yield rd.dat_r), 0x5678)
                run_simulation(top, proc())


if __name__ == "__main__":
    unittest.main()
