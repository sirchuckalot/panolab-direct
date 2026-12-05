# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from device_config import allocate_macs, check_conflicts

class AllocationTests(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(allocate_macs(0x02000000007d),
                         (0x02000000007d, 0x02000000007e, 0x02000000007f))

    def test_carry(self):
        self.assertEqual(allocate_macs(0x020000ffffff),
                         (0x020000ffffff, 0x020001000000, 0x020001000001))

    def test_prefix_carry(self):
        self.assertEqual(allocate_macs(0x001c02ffffff),
                         (0x001c02ffffff, 0x001c03000000, 0x001c03000001))

    def test_invalid_factory(self):
        for value in (0, -1, 1<<48, 0x010000000000, 0xffffffffffff, True, "bad", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                allocate_macs(value)

    def test_multicast_carry(self):
        for value in (0x00fffffffffe, 0x00ffffffffff, 0xfefffffffffe):
            with self.subTest(value=value), self.assertRaises(ValueError):
                allocate_macs(value)

    def test_explicit_override(self):
        self.assertEqual(allocate_macs(0x020000000001, app_a_override=0x020000000010),
                         (0x020000000001, 0x020000000010, 0x020000000003))

    def test_duplicate_override(self):
        for kw in ({"app_a_override": 1}, {"app_a_override": 3}, {"app_b_override": 2},
                   {"app_a_override": 4, "app_b_override": 4}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                allocate_macs(1, **kw)

    def test_invalid_override(self):
        for value in (0, -1, 1<<48, 0x010000000000, True):
            for key in ("app_a_override","app_b_override"):
                with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                    allocate_macs(1, **{key:value})

    def test_conflicts(self):
        allocation = allocate_macs(0x020000000001)
        check_conflicts(allocation, [0x020000000004])
        for value in allocation:
            with self.subTest(value=value), self.assertRaises(ValueError):
                check_conflicts(allocation, [value])

    def test_conflict_resolved_explicitly(self):
        occupied=[0x020000000002]
        with self.assertRaises(ValueError):
            check_conflicts(allocate_macs(0x020000000001), occupied)
        check_conflicts(allocate_macs(0x020000000001, app_a_override=0x020000000004), occupied)

if __name__ == "__main__":
    unittest.main()
