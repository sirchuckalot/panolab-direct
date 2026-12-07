#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline native CLI/JTAG identification regression via a loopback XVC fixture.

This models only the TAP reset and IDCODE scan, not a physical cable, FPGA
configuration, flash, or the native XVC server. No hardware access occurs.
"""
import pathlib
import re
import socket
import struct
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
LOADER = ROOT / "build/pano-openfpgaloader/native-build/openFPGALoader"
# IEEE 1149.1 TAP transitions for TMS=0,1.
TAP = {
    "reset": ("idle", "reset"),
    "idle": ("idle", "select_dr"),
    "select_dr": ("capture_dr", "select_ir"),
    "capture_dr": ("shift_dr", "exit1_dr"),
    "shift_dr": ("shift_dr", "exit1_dr"),
    "exit1_dr": ("pause_dr", "update_dr"),
    "pause_dr": ("pause_dr", "exit2_dr"),
    "exit2_dr": ("shift_dr", "update_dr"),
    "update_dr": ("idle", "select_dr"),
    "select_ir": ("capture_ir", "reset"),
    "capture_ir": ("shift_ir", "exit1_ir"),
    "shift_ir": ("shift_ir", "exit1_ir"),
    "exit1_ir": ("pause_ir", "update_ir"),
    "pause_ir": ("pause_ir", "exit2_ir"),
    "exit2_ir": ("shift_ir", "update_ir"),
    "update_ir": ("idle", "select_dr"),
}


def exact(conn, length):
    result = bytearray()
    while len(result) < length:
        chunk = conn.recv(length - len(result))
        if not chunk:
            raise EOFError("truncated XVC request")
        result.extend(chunk)
    return bytes(result)


def command(conn):
    first = conn.recv(1)
    if not first:
        return None
    name = first
    while not name.endswith(b":"):
        if len(name) >= 8:
            raise AssertionError("invalid XVC command")
        name += exact(conn, 1)
    return name


class IdcodeTap:
    def __init__(self, idcode):
        self.idcode = idcode
        self.state = "reset"
        self.register = 0
        self.shifted = 0

    def shift(self, count, tms, tdi):
        result = bytearray((count + 7) // 8)
        for i in range(count):
            bit = 1 << (i % 8)
            mode = int(bool(tms[i // 8] & bit))
            data = int(bool(tdi[i // 8] & bit))
            if self.state == "capture_dr":
                self.register = self.idcode
            elif self.state == "shift_dr":
                if self.register & 1:
                    result[i // 8] |= bit
                self.register = (self.register >> 1) | (data << 31)
                self.shifted += 1
            elif self.state == "shift_ir":
                raise AssertionError("detect-only fixture received an IR shift")
            self.state = TAP[self.state][mode]
        return result


def detect(idcode, extra=()):
    tap = IdcodeTap(idcode)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(8)
        port = listener.getsockname()[1]
        args = [str(LOADER), "--detect", "--verbose-level", "2", "--cable", "xvc-client",
                "--ip", "127.0.0.1", "--port", str(port), *extra]
        with subprocess.Popen(args, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True) as proc:
            try:
                conn, _ = listener.accept()
                with conn:
                    conn.settimeout(8)
                    for _ in range(128):
                        cmd = command(conn)
                        if cmd is None:
                            break
                        if cmd == b"getinfo:":
                            conn.sendall(b"xvcServer_v1.0:2048\n")
                        elif cmd == b"settck:":
                            conn.sendall(exact(conn, 4))
                        elif cmd == b"shift:":
                            count, = struct.unpack("<I", exact(conn, 4))
                            if not 0 < count <= 8192:
                                raise AssertionError("unexpected XVC shift size")
                            n = (count + 7) // 8
                            conn.sendall(tap.shift(count, exact(conn, n), exact(conn, n)))
                        else:
                            raise AssertionError(f"unexpected XVC command {cmd!r}")
                    else:
                        raise AssertionError("too many XVC requests for detection")
                output, _ = proc.communicate(timeout=8)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()
    if tap.shifted < 32:
        raise AssertionError(f"no complete IDCODE scan: {output}")
    return proc.returncode, output


class NativeDetection(unittest.TestCase):
    def check_id(self, raw, normalized, model):
        rc, output = detect(raw)
        self.assertEqual(rc, 0, output)
        self.assertIn(f"0x{raw:08x}", output.lower())
        self.assertRegex(output, rf"(?m)^\s*idcode 0x{normalized:x}\s*$")
        self.assertRegex(output, rf"(?m)^\s*manufacturer xilinx\s*$")
        self.assertRegex(output, rf"(?m)^\s*family spartan6\s*$")
        self.assertRegex(output, rf"(?m)^\s*model\s+{re.escape(model)}\s*$")
        self.assertRegex(output, r"(?m)^\s*irlength 6\s*$")

    def test_lx150_measured_idcode(self):
        self.check_id(0x3401D093, 0x0401D093, "xc6slx150")

    def test_lx150_normalized_idcode(self):
        self.check_id(0x0401D093, 0x0401D093, "xc6slx150")

    def test_lx150_other_version(self):
        self.check_id(0x7401D093, 0x0401D093, "xc6slx150")

    def test_lx150t_existing_full_id(self):
        self.check_id(0x4403D093, 0x4403D093, "xc6slx150T")

    def test_lx100_existing_masked_id(self):
        self.check_id(0x34011093, 0x04011093, "xc6slx100")

    def test_unknown_device_fails(self):
        rc, output = detect(0x0BADC0DF)
        self.assertNotEqual(rc, 0, output)
        self.assertIn("unknown device with idcode: 0x0badc0df", output.lower())

    def test_listed_device(self):
        output = subprocess.check_output([str(LOADER), "--list-fpga"],
                                         text=True, timeout=8)
        self.assertRegex(output, r"(?m)^0x0401d093\s+xilinx\s+spartan6\s+xc6slx150\s*$")


class NativeBoardProfile(unittest.TestCase):
    def test_board_and_package_listing(self):
        output = subprocess.check_output([str(LOADER), "--list-boards"],
                                         text=True, timeout=8)
        self.assertRegex(output, r"(?m)^pano_g2_rev_b\s+Undefined\s+xc6slx150fgg484\s*$")
        self.assertRegex(output, r"(?m)^spec150\s+Undefined\s+xc6slx150tfgg484\s*$")

    def test_profile_with_explicit_cable(self):
        rc, output = detect(0x3401D093, ("--board", "pano_g2_rev_b"))
        self.assertEqual(rc, 0, output)
        self.assertRegex(output, r"(?m)^\s*idcode 0x401d093\s*$")
        self.assertRegex(output, r"(?m)^\s*model\s+xc6slx150\s*$")

    def test_package_override_parser(self):
        rc, output = detect(0x3401D093, ("--board", "pano_g2_rev_b",
                                          "--fpga-part", "xc6slx150fgg484"))
        self.assertEqual(rc, 0, output)
        self.assertIn("Board default fpga part overridden with xc6slx150fgg484", output)

    def test_existing_board_explicit_cable_override(self):
        rc, output = detect(0x04008093, ("--board", "pipistrello"))
        self.assertEqual(rc, 0, output)
        self.assertIn("Board default cable overridden with xvc-client", output)
        self.assertRegex(output, r"(?m)^\s*model\s+xc6slx45\s*$")

    def test_invalid_board(self):
        result = subprocess.run([str(LOADER), "--detect", "--board",
                                 "no_such_board", "--cable", "invalid-test-cable"],
                                capture_output=True, text=True, timeout=8)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot find board", result.stdout + result.stderr)

    def test_unqualified_operations_rejected_before_cable(self):
        cases = [
            ("--detect", "--write-flash"),
            ("--write-flash", "unqualified.bit"),
            ("--write-sram", "unqualified.bit"),
            ("--dump-flash", "unqualified.bin"),
            ("--bulk-erase",),
            ("--detect", "--spi"),
            ("--detect", "--dfu"),
            ("--detect", "--xvc"),
            ("--detect", "--reset"),
            ("--detect", "--bridge", "unqualified.bit"),
            ("--detect", "unqualified.bit"),
        ]
        for extra in cases:
            with self.subTest(extra=extra):
                # Invalid cable ensures this negative test cannot access
                # hardware, even if the qualification guard regresses.
                result = subprocess.run([str(LOADER), "--board", "pano_g2_rev_b",
                                         "--cable", "invalid-test-cable", *extra],
                                        capture_output=True, text=True, timeout=8)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("detect-only pending qualification",
                              result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
