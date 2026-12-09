#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Offline native CLI/JTAG regression via bounded loopback XVC fixtures.

Synthetic TAP/bridge behavior is not a physical FPGA, cable, or flash model.
No hardware access occurs; no real bitstream is loaded by these fixtures.
"""
import contextlib
import pathlib
import shlex
import gzip
import os
import tempfile
import time
import re
import socket
import struct
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[3]
# The unified image build runs the same suite against the installed executable
# and links the synthetic FX2 fixture from that exact build's objects.
NATIVE_BUILD = pathlib.Path(os.environ.get(
    "OFL_NATIVE_BUILD", str(ROOT / "build/pano-openfpgaloader/native-build")))
LOADER = pathlib.Path(os.environ.get(
    "OFL_NATIVE_LOADER", str(NATIVE_BUILD / "openFPGALoader")))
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
                            conn.sendall(b"xvcServer_v1.0:")
                            conn.sendall(b"2048\n")
                        elif cmd == b"settck:":
                            conn.sendall(exact(conn, 4))
                        elif cmd == b"shift:":
                            count, = struct.unpack("<I", exact(conn, 4))
                            if not 0 < count <= 2048:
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
                self.assertIn("only Gate E read-only qualification or scoped Gate F",
                              result.stdout + result.stderr)

class BridgeTap(IdcodeTap):
    """Independent transaction observer: synthetic IR capture/status and
    USER4 response and scoped USER1 commands. Reject any other command."""
    def __init__(self, *, init=True, done=True, version=b"02.00",
                 jedec=b"\x20\x20\x18", status=0, idcode=0x3401D093,
                 stat_bits=16, init_delay=0):
        super().__init__(idcode)
        self.init = init
        self.init_delay = init_delay
        self.stat_bits = stat_bits
        self.stat_reads = []
        self.done = done
        self.version = version
        self.jedec = jedec
        self.status = status
        self.ir = 0x09
        self.ir_bits = []
        self.dr_bits = []
        self.instructions = []
        self.opcodes = []
        self.reads = []
        self.config_bits = []
        self.config_exit_bits = []
        self.started = False
        self.programmed = False
        self.restore_requested = False
        self.mutation = False
        self.storage = bytearray(b'\xff' * 0x40000)
        self.erases = []
        self.writes = []
        self.ignore_program = False
        self.hold_program_busy = False

    @staticmethod
    def number(bits, reverse=False):
        return sum(b << (len(bits)-1-i if reverse else i)
                   for i, b in enumerate(bits))

    def shift(self, count, tms, tdi):
        result = bytearray((count + 7) // 8)
        for i in range(count):
            bit = 1 << (i % 8)
            mode = int(bool(tms[i // 8] & bit))
            data = int(bool(tdi[i // 8] & bit))
            out = 0
            if self.state == "reset":
                self.ir = 0x09
            elif self.state == "capture_ir":
                ready = self.init and self.init_delay == 0
                if self.programmed and self.init_delay:
                    self.init_delay -= 1
                self.register = 1 | (0x10 if ready else 0)
                if self.started and self.done:
                    self.register |= 0x20
                self.ir_bits = []
            elif self.state == "shift_ir":
                out = self.register & 1
                self.register >>= 1
                self.ir_bits.append(data)
            elif self.state == "update_ir":
                if self.ir_bits:
                    assert len(self.ir_bits) == 6
                    self.ir = self.number(self.ir_bits)
                    self.instructions.append(self.ir)
                    if self.ir == 0x0D:
                        self.restore_requested = True
                    if self.ir == 0x0B:
                        self.programmed = True
                        self.started = self.restore_requested
                    if self.ir == 0x0C:
                        self.started = True
                    assert self.ir in (0x09, 0x3f, 0x0b, 0x05, 0x0c, 0x1b, 0x02, 0x0d, 0x04), self.ir
                    self.ir_bits = []
            elif self.state == "capture_dr":
                self.register = self.idcode
                self.dr_bits = []
            elif self.state == "shift_dr":
                pos = len(self.dr_bits)
                if self.ir == 0x09:
                    out = self.register & 1
                    self.register = (self.register >> 1) | (data << 31)
                    self.shifted += 1
                elif self.ir == 0x05:
                    self.config_bits.append(data)
                    if mode:
                        self.config_exit_bits.append(len(self.config_bits))
                elif self.ir == 0x04:
                    assert pos < self.stat_bits
                    out = (0x301c >> (self.stat_bits - 1 - pos)) & 1
                    if mode:
                        self.stat_reads.append(pos + 1)
                elif self.ir == 0x1b:
                    assert self.started
                    if 8 <= pos < 48:
                        out = (self.version[(pos-8)//8] >> ((pos-8)%8)) & 1
                elif self.ir == 0x02:
                    assert self.started
                    header = self.number(self.dr_bits[:8]) if pos >= 8 else 0
                    hlen = 8 if header & 6 == 2 else 16
                    # Host starts returned MISO one JTAG bit after opcode.
                    if pos >= hlen+9:
                        op = self.number(self.dr_bits[hlen:hlen+8], True)
                        k = pos-hlen-9
                        if op == 0x9f:
                            val = self.jedec[k//8] if k//8 < 3 else 0
                        elif op == 5:
                            val = self.status
                        elif op == 3:
                            addr = self.number(self.dr_bits[hlen+8:hlen+32], True)
                            val = (self.storage[addr+k//8-3-0x3c0000] if self.mutation else (addr+k//8-3)&255) if k//8 >= 3 else 0
                        elif self.mutation and op in (6,0xd8,2):
                            val = 0
                        else:
                            raise AssertionError(f"unexpected flash opcode {op:02x}")
                        out = (val >> (7-k%8)) & 1
                else:
                    assert self.ir == 0x3f
                self.dr_bits.append(data)
            elif self.state == "update_dr" and self.ir == 0x02 and self.dr_bits:
                header = self.number(self.dr_bits[:8])
                hlen = 8 if header & 6 == 2 else 16
                length = header >> 3
                if hlen == 16:
                    length |= self.number(self.dr_bits[8:16]) << 5
                op = self.number(self.dr_bits[hlen:hlen+8], True)
                assert op in ((0x9f,5,3,6,0xd8,2) if self.mutation else (0x9f,5,3)), op
                self.opcodes.append(op)
                if op == 3:
                    addr = self.number(self.dr_bits[hlen+8:hlen+32], True)
                    self.reads.append((addr,length-4))
                elif op == 6:
                    assert length == 1 and self.status == 0
                    self.status = 2
                elif op in (0xd8,2):
                    assert self.status == 2
                    addr = self.number(self.dr_bits[hlen+8:hlen+32], True)
                    if op == 0xd8:
                        assert length == 4 and addr == 0x3c0000
                        self.erases.append(addr)
                        self.storage[:] = b"\xff"*0x40000
                    else:
                        n = length-4
                        assert n > 0 and 0x3c0000 <= addr < addr+n <= 0x400000
                        assert (addr&255)+n <= 256
                        self.writes.append((addr,n))
                        for j in range(n):
                            val = self.number(self.dr_bits[hlen+32+j*8:hlen+40+j*8],True)
                            if not self.ignore_program:
                                self.storage[addr-0x3c0000+j] &= val
                    self.status = 3 if op == 2 and self.hold_program_busy else 0
            if out:
                result[i//8] |= bit
            self.state = TAP[self.state][mode]
        return result


def bridge_session(tap, directory, extra, *, short_reply=False, interrupt_after=None,
                   board="pano_g2_rev_b", loader=None, xvc_capacity=2048):
    # Deliberately tiny parser-only bitstream; never used outside loopback.
    target = pathlib.Path(directory) / "spiOverJtag_pano_g2_rev_b.bit.gz"
    payload = b"\xaa\x99\x55\x66" + bytes(range(12))
    fields = [(b"a", b"fixture\0"), (b"b", b"6slx150fgg484\0"),
              (b"c", b"test\0"), (b"d", b"test\0")]
    raw = b"\0\1\0\0\1" + b"".join(key+struct.pack(">H",len(val))+val
                                          for key,val in fields)
    raw += b"e"+struct.pack(">I",len(payload))+payload
    target.write_bytes(gzip.compress(raw))
    env = dict(os.environ, OPENFPGALOADER_SOJ_DIR=directory)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(8)
        args = [str(loader or LOADER), "--freq", "750000",
                "--cable", "xvc-client", "--ip", "127.0.0.1",
                "--port", str(listener.getsockname()[1])]
        if board:
            args.extend(("--board", board))
        args.extend(extra)
        with subprocess.Popen(args, env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True) as proc:
            try:
                conn, _ = listener.accept()
                with conn:
                    conn.settimeout(8)
                    deadline = time.monotonic()+20
                    while time.monotonic() < deadline:
                        cmd = command(conn)
                        if cmd is None:
                            break
                        if cmd == b"getinfo:":
                            conn.sendall(f"xvcServer_v1.0:{xvc_capacity}\n".encode("ascii"))
                        elif cmd == b"settck:":
                            conn.sendall(exact(conn,4))
                        elif cmd == b"shift:":
                            count, = struct.unpack("<I",exact(conn,4))
                            assert 0 < count <= 2048
                            n = (count+7)//8
                            reply = tap.shift(count,exact(conn,n),exact(conn,n))
                            if (short_reply and tap.programmed) or (interrupt_after is not None and interrupt_after in tap.opcodes):
                                conn.sendall(reply[:-1])
                                conn.shutdown(socket.SHUT_WR)
                                break
                            conn.sendall(reply)
                        else:
                            raise AssertionError(cmd)
                    else:
                        raise AssertionError("loopback test deadline")
                output, _ = proc.communicate(timeout=8)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()
    return proc.returncode, output


class NativeLegacyXilinx(unittest.TestCase):
    # The pinned client interprets the advertised value as bytes for both
    # vectors, so 512 keeps its requests within the peer's 2048-bit bound.
    # Both loaders use this advertisement for the same TAP comparisons.
    XVC_CAPACITY = 512

    def test_legacy_stat_and_reset(self):
        # Optional exact-pin executable for differential verification. The
        # same TAP and arguments exercise the legacy path in both builds.
        reference = os.environ.get("PANOLAB_OFL_PINNED_REFERENCE")
        observations = []
        for loader in (LOADER, *([pathlib.Path(reference)] if reference else [])):
            with self.subTest(loader=loader), tempfile.TemporaryDirectory(
                    dir=ROOT/"build/pano-openfpgaloader") as d:
                tap = BridgeTap(idcode=0x4403D093, stat_bits=32)
                rc, output = bridge_session(tap, d, ("--read-register", "STAT", "--reset"),
                                            board=None, loader=loader,
                                            xvc_capacity=self.XVC_CAPACITY)
                self.assertEqual(rc, 0, output)
                self.assertEqual(tap.stat_reads, [32])
                self.assertTrue(tap.restore_requested)
                self.assertNotIn("Pano G2", output)
                observations.append((tap.instructions, tap.config_bits, tap.stat_reads))
        self.assertTrue(all(trace == observations[0] for trace in observations))

    def test_legacy_dump_failure_still_resets(self):
        reference = os.environ.get("PANOLAB_OFL_PINNED_REFERENCE")
        for loader in (LOADER, *([pathlib.Path(reference)] if reference else [])):
            with self.subTest(loader=loader), tempfile.TemporaryDirectory(
                    dir=ROOT/"build/pano-openfpgaloader") as d:
                tap = BridgeTap(idcode=0x4403D093)
                output_file = pathlib.Path(d)/"unavailable.bin"
                rc, output = bridge_session(
                    tap, d, ("--dump-flash", "--file-size", "1", "--reset", str(output_file)),
                    board=None, loader=loader, xvc_capacity=self.XVC_CAPACITY)
                self.assertEqual(rc, 0, output)
                self.assertIn("missing device-package information", output)
                self.assertTrue(tap.restore_requested)
                self.assertFalse(output_file.exists())

    def test_legacy_sram_bursts(self):
        reference = os.environ.get("PANOLAB_OFL_PINNED_REFERENCE")
        for length in (200, 201):
            observations = []
            for loader in (LOADER, *([pathlib.Path(reference)] if reference else [])):
                with self.subTest(loader=loader, length=length), tempfile.TemporaryDirectory(
                        dir=ROOT/"build/pano-openfpgaloader") as d:
                    app = pathlib.Path(d)/"synthetic-app.bit"
                    payload = bytes.fromhex("aa995566") + bytes(range(length - 4))
                    part = b"6slx150tfgg484\0"
                    app.write_bytes(b"\0\1\0\0\1b" + struct.pack(">H", len(part)) + part
                                    + b"e" + struct.pack(">I", len(payload)) + payload)
                    tap = BridgeTap(idcode=0x4403D093, init_delay=3)
                    rc, output = bridge_session(tap, d, ("--write-sram", str(app)),
                                                board=None, loader=loader,
                                            xvc_capacity=self.XVC_CAPACITY)
                    self.assertEqual(rc, 0, output)
                    self.assertEqual(tap.init_delay, 0)
                    expected = [(byte >> i) & 1 for byte in payload for i in range(7, -1, -1)]
                    # Upstream leaves the final exact burst in SHIFT_DR.
                    # The later state change exits with one extra TDI clock.
                    if loader != LOADER and length == 200:
                        expected.append(1)
                    self.assertEqual(tap.config_bits, expected)
                    self.assertEqual(tap.config_exit_bits, [len(expected)])
                    observations.append(tap.instructions)
            self.assertTrue(all(trace == observations[0] for trace in observations))


class NativeGateE(unittest.TestCase):
    def run_session(self, tap, *, short=False, extra=("--detect","-f","--skip-reset")):
        with tempfile.TemporaryDirectory(dir=ROOT/"build/pano-openfpgaloader") as d:
            return bridge_session(tap,d,extra,short_reply=short)

    def test_gate_g2_native_application_sram(self):
        # A synthetic parser fixture, used exclusively with the loopback TAP.
        for explicit, length in ((False, 16), (True, 200), (True, 201)):
            payload = b"\xaa\x99\x55\x66" + bytes(range(length - 4))
            with self.subTest(explicit=explicit, length=length), tempfile.TemporaryDirectory(
                    dir=ROOT/"build/pano-openfpgaloader") as d:
                app = pathlib.Path(d)/"synthetic-app.bit"
                fields = [(b"a", b"fixture\0"), (b"b", b"6slx150fgg484\0"),
                          (b"c", b"test\0"), (b"d", b"test\0")]
                app.write_bytes(b"\0\1\0\0\1" + b"".join(
                    k+struct.pack(">H", len(v))+v for k,v in fields)
                    + b"e"+struct.pack(">I", len(payload))+payload)
                tap = BridgeTap()
                args = ("--write-sram", str(app)) if explicit else (str(app),)
                rc,out = bridge_session(tap,d,args)
                self.assertEqual(rc,0,out)
                self.assertEqual(tap.config_bits,
                    [(b >> i)&1 for b in payload for i in range(7,-1,-1)])
                self.assertEqual(tap.config_exit_bits, [len(payload) * 8])
                self.assertIn(0x0c,tap.instructions)
                self.assertFalse(tap.opcodes)
                self.assertFalse(tap.erases)
                self.assertFalse(tap.writes)

    def test_gate_g2_invalid_application(self):
        for part,payload,declared in (
                (b"6slx150tfgg484\0",b"\xaa\x99\x55\x66",4),
                (b"6slx150fgg484\0",b"\xaa",4),
                (b"6slx150fgg484\0",b"",0)):
            with self.subTest(part=part,declared=declared), tempfile.TemporaryDirectory(
                    dir=ROOT/"build/pano-openfpgaloader") as d:
                app = pathlib.Path(d)/"invalid-app.bit"
                fields = [(b"a",b"fixture\0"),(b"b",part),
                          (b"c",b"test\0"),(b"d",b"test\0")]
                app.write_bytes(b"\0\1\0\0\1"+b"".join(
                    k+struct.pack(">H",len(v))+v for k,v in fields)
                    +b"e"+struct.pack(">I",declared)+payload)
                tap=BridgeTap()
                rc,out=bridge_session(tap,d,("--write-sram",str(app)))
                self.assertNotEqual(rc,0,out)
                self.assertFalse(tap.programmed)
                self.assertFalse(tap.config_bits)
                self.assertFalse(tap.opcodes)

    def test_startup_and_readonly_identification(self):
        tap=BridgeTap()
        rc,out=self.run_session(tap)
        self.assertEqual(rc,0,out)
        self.assertIn("SOJ version: 2.000000",out)
        self.assertIn(0x1b,tap.instructions)
        self.assertNotIn(0x23,tap.instructions)
        self.assertIn("JEDEC ID: 0x202018",out)
        self.assertIn("RDSR : 0x00",out)
        self.assertEqual(len(tap.config_bits),128)
        self.assertEqual(tap.opcodes,[0x9f,0x9f,5,5])

    def test_init_deadline(self):
        tap=BridgeTap(init=False)
        rc,out=self.run_session(tap)
        self.assertNotEqual(rc,0,out)
        self.assertIn("INIT_B startup deadline exceeded",out)
        self.assertFalse(tap.config_bits)
        self.assertFalse(tap.opcodes)

    def test_missing_done(self):
        tap=BridgeTap(done=False)
        rc,out=self.run_session(tap)
        self.assertNotEqual(rc,0,out)
        self.assertIn("INIT/DONE/IR check failed",out)
        self.assertFalse(tap.opcodes)

    def test_wrong_version(self):
        tap=BridgeTap(version=b"02.01")
        rc,out=self.run_session(tap)
        self.assertNotEqual(rc,0,out)
        self.assertIn("USER4 version response mismatch",out)
        self.assertFalse(tap.opcodes)

    def test_wrong_fpga(self):
        tap=BridgeTap(idcode=0x34011093)
        rc,out=self.run_session(tap)
        self.assertNotEqual(rc,0,out)
        self.assertIn("physical target mismatch",out)
        self.assertFalse(tap.programmed)

    def test_wrong_flash(self):
        tap=BridgeTap(jedec=b"\x20\x20\x17")
        rc,out=self.run_session(tap)
        self.assertNotEqual(rc,0,out)
        self.assertIn("Board flash JEDEC identity mismatch",out)
        self.assertEqual(tap.opcodes,[0x9f])

    def test_busy_or_write_enabled(self):
        for status in (1,2):
            with self.subTest(status=status):
                tap=BridgeTap(status=status)
                rc,out=self.run_session(tap)
                self.assertNotEqual(rc,0,out)
                self.assertIn("unexpectedly busy or write-enabled",out)
                self.assertEqual(tap.opcodes,[0x9f,0x9f,5])

    def test_short_transport_reply(self):
        tap=BridgeTap()
        rc,out=self.run_session(tap,short=True)
        self.assertNotEqual(rc,0,out)
        self.assertFalse(tap.opcodes)

    def test_spartan6_stat_register(self):
        tap=BridgeTap()
        rc,out=self.run_session(tap,extra=("--read-register","STAT"))
        self.assertEqual(rc,0,out)
        self.assertIn("Spartan-6 STAT: 0x301c",out)
        self.assertIn("DONE=1 INIT_B=1 GWE=1 GTS_CFG_B=1",out)
        expected=bytes.fromhex("aa99556629012000200020002000")
        self.assertEqual(tap.config_bits,[int(bool(b & (1<<i))) for b in expected for i in range(7,-1,-1)])
        self.assertFalse(tap.programmed)
        self.assertFalse(tap.opcodes)

    def test_normal_boot_restore(self):
        tap=BridgeTap()
        rc,out=self.run_session(tap,extra=("--reset",))
        self.assertEqual(rc,0,out)
        self.assertIn("normal boot INIT/DONE/IR check passed",out)
        self.assertTrue(tap.restore_requested)
        self.assertFalse(tap.config_bits)
        self.assertFalse(tap.opcodes)

    def test_readout(self):
        tap=BridgeTap()
        with tempfile.TemporaryDirectory(dir=ROOT/"build/pano-openfpgaloader") as d:
            output=pathlib.Path(d)/"read.bin"
            rc,out=bridge_session(tap,d,("--dump-flash","--offset","0x3fff0",
                "--file-size","300","--skip-reset",str(output)))
            self.assertEqual(rc,0,out)
            self.assertEqual(output.read_bytes(),bytes((0x3fff0+i)&255 for i in range(300)))
            self.assertEqual(tap.reads,[(0x3fff0,256),(0x400f0,44)])

    def test_gate_f_scoped_write(self):
        for ignore in (False,True):
            with self.subTest(ignore=ignore):
                tap=BridgeTap()
                tap.mutation=True
                tap.ignore_program=ignore
                with tempfile.TemporaryDirectory(dir=ROOT/"build/pano-openfpgaloader") as d:
                    f=pathlib.Path(d)/"pattern.bin"
                    data=bytes(i&255 for i in range(300))
                    f.write_bytes(data)
                    rc,out=bridge_session(tap,d,("--write-flash","--verify","--skip-reset","--offset","0x3c00f0",str(f)))
                    self.assertEqual(rc!=0,ignore,out)
                    self.assertEqual(tap.erases,[0x3c0000])
                    self.assertEqual(tap.writes,[(0x3c00f0,16),(0x3c0100,256),(0x3c0200,28)])
                    if not ignore:
                        self.assertEqual(tap.storage[240:540],data)
                        self.assertEqual(tap.storage[:240],b"\xff"*240)
                        self.assertEqual(tap.storage[540:],b"\xff"*(0x40000-540))

    def test_gate_f_mutation_transport_interrupt_and_read_recovery(self):
        # The TAP fixture accepts one mutation and loses the reply. The
        # client must report failure and must not silently replay it.
        for op in (0xd8,2,3):
            with self.subTest(op=op), tempfile.TemporaryDirectory(dir=ROOT/"build/pano-openfpgaloader") as d:
                tap=BridgeTap()
                tap.mutation=True
                f=pathlib.Path(d)/"pattern.bin"
                data=bytes((i*31+7)&255 for i in range(300))
                f.write_bytes(data)
                rc,out=bridge_session(tap,d,("--write-flash","--verify","--skip-reset","--offset","0x3c00f0",str(f)),interrupt_after=op)
                self.assertNotEqual(rc,0,out)
                self.assertEqual(tap.erases,[0x3c0000])
                if op == 0xd8:
                    self.assertEqual(tap.writes,[])
                elif op == 2:
                    self.assertEqual(tap.writes,[(0x3c00f0,16)])
                else:
                    self.assertEqual(tap.writes,[(0x3c00f0,16),(0x3c0100,256),(0x3c0200,28)])
                # Fresh independent TAP session uses only the observed
                # persistent state; no repeated destructive command.
                fresh=BridgeTap()
                fresh.mutation=True
                fresh.storage[:]=tap.storage
                recovered=pathlib.Path(d)/"recovered.bin"
                rc,out=bridge_session(fresh,d,("--dump-flash","--offset","0x3c00f0","--file-size","300","--skip-reset",str(recovered)))
                self.assertEqual(rc,0,out)
                self.assertEqual(recovered.read_bytes(),tap.storage[240:540])
                self.assertFalse(fresh.erases or fresh.writes)

    def test_gate_f_program_busy_deadline(self):
        with tempfile.TemporaryDirectory(dir=ROOT/"build/pano-openfpgaloader") as d:
            tap=BridgeTap()
            tap.mutation=True
            tap.hold_program_busy=True
            f=pathlib.Path(d)/"pattern.bin"
            f.write_bytes(b"\x00"*300)
            rc,out=bridge_session(tap,d,("--write-flash","--verify","--skip-reset","--offset","0x3c00f0",str(f)))
            self.assertNotEqual(rc,0,out)
            self.assertIn("Flash status deadline exceeded",out)
            self.assertEqual(tap.erases,[0x3c0000])
            self.assertEqual(tap.writes,[(0x3c00f0,16)])
            self.assertFalse(tap.reads)
            self.assertEqual(tap.status,3)

    def test_gate_f_protected_device_rejected_without_mutation(self):
        # BP=7 covers the whole device. No permission to modify BP/SRWD.
        with tempfile.TemporaryDirectory(dir=ROOT/"build/pano-openfpgaloader") as d:
            tap=BridgeTap(status=0x9c)
            tap.mutation=True
            f=pathlib.Path(d)/"pattern.bin"
            f.write_bytes(b"\x00")
            rc,out=bridge_session(tap,d,("--write-flash","--verify","--skip-reset","--offset","0x3c0000",str(f)))
            self.assertNotEqual(rc,0,out)
            self.assertIn("block protection is set",out)
            self.assertFalse(tap.erases or tap.writes)
            self.assertNotIn(6,tap.opcodes)
            self.assertEqual(tap.status,0x9c)

    def test_gate_f_file_and_extent_rejections(self):
        with tempfile.TemporaryDirectory(dir=ROOT/"build/pano-openfpgaloader") as d:
            f=pathlib.Path(d)/"pattern.bin"
            for off,size,options in ((0x1000000,1,()),(0x1000001,1,()),
                (0xffffff,2,()),(0x3c0000,0,()),(0xfc0000,0x40001,()),
                (0x3c0000,1,("--unprotect-flash",)),(0x3c0000,1,("--bulk-erase",))):
                f.write_bytes(b"\x00"*size)
                p=subprocess.run([str(LOADER),"--board","pano_g2_rev_b",
                    "--freq","750000","--cable","invalid-test-cable","--write-flash",
                    "--verify","--skip-reset","--offset",hex(off),str(f),*options],
                    capture_output=True,text=True,timeout=8)
                self.assertNotEqual(p.returncode,0)
                self.assertIn("only Gate E read-only qualification or scoped Gate F",p.stdout+p.stderr)

    def test_gate_e_rejects_mutation_and_invalid_range(self):
        for args in (("--write-flash","unsafe.bit"),("--bulk-erase",),
                     ("--write-sram","unsafe.bit"),("--unprotect-flash",),
                     ("--dump-flash","--offset","0xffffff","--file-size","2","unsafe.bin"),
                     ("--dump-flash","--file-size","1","--reset","unsafe.bin"),
                     ("--dump-flash","--file-size","1","unsafe.bin"),
                     ("--detect","-f"),
                     ("--detect","-f","unsafe.bit")):
            with self.subTest(args=args):
                p=subprocess.run([str(LOADER),"--board","pano_g2_rev_b",
                    "--freq","750000","--cable","invalid-test-cable",*args],
                    capture_output=True,text=True,timeout=8)
                self.assertNotEqual(p.returncode,0)
                self.assertIn("only Gate E read-only qualification or scoped Gate F",p.stdout+p.stderr)


class NativeXVCServer(unittest.TestCase):
    """Run the native executable with only FX2 USB methods replaced by
    the maintained synthetic fixture. Actual client/server code, socket
    negotiation, cable framing and CLI guard are under test."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(dir=NATIVE_BUILD.parent)
        cls.addClassCleanup(cls.tmp.cleanup)
        out = pathlib.Path(cls.tmp.name)
        source = ROOT/"third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/src"
        fixture = pathlib.Path(__file__).with_name("test_xpcu_framing.cpp")
        obj = out/"fake-fx2.o"
        cls.server = out/"openFPGALoader-fake-fx2"
        includes = shlex.split(subprocess.check_output(
            ["pkg-config","--cflags","libusb-1.0"],text=True,timeout=5))
        subprocess.run(["g++","-std=c++17","-O2","-Wall","-Wextra",
                        "-DOFL_FAKE_NATIVE","-I"+str(source),*includes,
                        "-c",str(fixture),"-o",str(obj)],check=True,timeout=30)
        link = shlex.split((NATIVE_BUILD/"CMakeFiles/openFPGALoader.dir/link.txt").read_text())
        indexes = [i for i,x in enumerate(link) if x.endswith("/fx2_ll.cpp.o")]
        if len(indexes)!=1: raise AssertionError("expected exact FX2 replacement")
        link[indexes[0]] = str(obj)
        link[link.index("-o")+1] = str(cls.server)
        subprocess.run(link,cwd=NATIVE_BUILD,check=True,timeout=30)

    def test_generic_jtag_backend_contract(self):
        out = pathlib.Path(self.tmp.name)
        source = ROOT/"third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/src"
        fixture = pathlib.Path(__file__).with_name("test_jtag_backend_contract.cpp")
        fixture_obj = out/"jtag-backend-contract.o"
        binary = out/"jtag-backend-contract"
        subprocess.run(
            ["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-I"+str(source),
             "-c", str(fixture), "-o", str(fixture_obj)],
            check=True, timeout=30,
        )
        link = shlex.split((NATIVE_BUILD/"CMakeFiles/openFPGALoader.dir/link.txt").read_text())
        for filename in ("main.cpp.o", "remoteBitbang_client.cpp.o", "xvc_client.cpp.o"):
            indexes = [i for i, arg in enumerate(link) if arg.endswith("/"+filename)]
            self.assertEqual(len(indexes), 1, filename)
            link[indexes[0]:indexes[0]+1] = [str(fixture_obj)] if filename == "main.cpp.o" else []
        link[link.index("-o")+1] = str(binary)
        subprocess.run(link, cwd=NATIVE_BUILD, check=True, timeout=30)
        subprocess.run([str(binary)], check=True, timeout=5)
        subprocess.run([str(binary), "xvc"], check=True, timeout=5)

    @contextlib.contextmanager
    def running(self, *, model=False, fail=False):
        with socket.socket() as reserve:
            reserve.bind(("127.0.0.1",0))
            port=reserve.getsockname()[1]
        env=dict(os.environ)
        env.pop("OFL_FAKE_TAP_IDCODE",None)
        env.pop("OFL_FAKE_XVC_FAULT",None)
        if model: env["OFL_FAKE_TAP_IDCODE"]="1"
        if fail: env["OFL_FAKE_XVC_FAULT"]="1"
        args=[str(self.server),"-b","pano_g2_rev_b","--xvc",
              "--cable","xilinxPlatformCableUsb","--ip","127.0.0.1",
              "--port",str(port),"--pid","0x000d","--probe-firmware","synthetic",
              "--freq","750000"]
        with tempfile.TemporaryFile() as log:
            proc=subprocess.Popen(args,env=env,stdin=subprocess.PIPE,
                                  stdout=log,stderr=subprocess.STDOUT)
            try:
                deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    if proc.poll() is not None:
                        break
                    # Wait for actual bind/start log without a probing client.
                    if b"Press to quit" in os.pread(log.fileno(),65536,0):
                        break
                    time.sleep(.02)
                else: raise AssertionError("native server startup deadline")
                if proc.poll() is not None:
                    log.seek(0); raise AssertionError(log.read().decode(errors="replace"))
                yield port,proc
                if not fail:
                    proc.stdin.write(b"\n")
                    proc.stdin.flush()
                rc=proc.wait(timeout=6)
                log.seek(0)
                output=log.read().decode(errors="replace")
                if fail:
                    self.assertNotEqual(rc,0,output)
                    self.assertIn("XVC backend transfer failed",output)
                else:
                    self.assertEqual(rc,0,output)
                with socket.socket() as check:
                    self.assertNotEqual(check.connect_ex(("127.0.0.1",port)),0)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=5)
                proc.stdin.close()

    @staticmethod
    def connect(port):
        conn=socket.create_connection(("127.0.0.1",port),timeout=3)
        conn.settimeout(3)
        return conn

    def info(self,conn):
        conn.sendall(b"getinfo:")
        self.assertEqual(exact(conn,len(b"xvcServer_v1.0:8192\n")),
                         b"xvcServer_v1.0:8192\n")

    def test_g5_native_protocol_and_exclusive_recovery(self):
        with self.running() as (port,_):
            with self.connect(port) as first:
                self.info(first)
                first.sendall(b"settck:"+struct.pack("<I",1333))
                self.assertEqual(struct.unpack("<I",exact(first,4)),(1334,))
                with self.connect(port) as second:
                    try:
                        second.sendall(b"getinfo:")
                        self.assertEqual(second.recv(32),b"")
                    except (ConnectionResetError,BrokenPipeError):
                        pass
                for n in (1,17,8191,8192):
                    size=(n+7)//8
                    tms=bytes((i*73+17)&255 for i in range(size))
                    tdi=bytes((i*37+19)&255 for i in range(size))
                    first.sendall(b"shift:"+struct.pack("<I",n)+tms+tdi)
                    expected=bytearray(b^255 for b in tdi)
                    if n%8: expected[-1]&=(1<<(n%8))-1
                    self.assertEqual(exact(first,size),expected)
            with self.connect(port) as resumed:
                self.info(resumed)

    def test_g5_native_client_detect_and_reconnect(self):
        with self.running(model=True) as (port,_):
            for _ in range(2):
                r=subprocess.run([str(LOADER),"-b","pano_g2_rev_b","--detect",
                                  "--cable","xvc-client","--ip","127.0.0.1",
                                  "--port",str(port),"--freq","750000"],
                                 capture_output=True,text=True,timeout=10)
                output=r.stdout+r.stderr
                self.assertEqual(r.returncode,0,output)
                self.assertRegex(output,r"(?m)^\s*idcode 0x401d093\s*$")
                self.assertRegex(output,r"(?m)^\s*model\s+xc6slx150\s*$")

    def test_g5_malformed_and_truncated_requests(self):
        with self.running() as (port,_):
            for data in (b"shift:"+struct.pack("<I",0),
                         b"shift:"+struct.pack("<I",8193),
                         b"shift:"+struct.pack("<I",0xffffffff),
                         b"settck:"+struct.pack("<I",0),
                         b"settck:"+struct.pack("<I",5000),
                         b"geWRONG!"):
                with self.connect(port) as conn:
                    self.info(conn)
                    conn.sendall(data)
                    try: self.assertEqual(conn.recv(32),b"")
                    except ConnectionResetError: pass
            for truncate in (True,False):
                with self.connect(port) as conn:
                    self.info(conn)
                    conn.sendall(b"shift:"+struct.pack("<I",32)+b"\x00")
                    if truncate:
                        conn.shutdown(socket.SHUT_WR)
                    self.assertEqual(conn.recv(32),b"")
            with self.connect(port) as conn:
                self.info(conn)

    def test_g5_backend_failure_is_terminal(self):
        with self.running(fail=True) as (port,_):
            with self.connect(port) as conn:
                self.info(conn)
                conn.sendall(b"shift:"+struct.pack("<I",8)+b"\x00\x5a")
                self.assertEqual(conn.recv(32),b"")

    def test_g5_bind_failure_is_reported(self):
        with socket.socket() as occupied:
            occupied.bind(("127.0.0.1",0))
            occupied.listen(1)
            r=subprocess.run([str(self.server),"-b","pano_g2_rev_b","--xvc",
                              "--cable","xilinxPlatformCableUsb","--ip","127.0.0.1",
                              "--port",str(occupied.getsockname()[1]),
                              "--freq","750000","--probe-firmware","synthetic"],
                             input="",capture_output=True,text=True,timeout=5)
            self.assertNotEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertIn("Socket bind error",r.stdout+r.stderr)

    def test_g5_non_loopback_server_rejected(self):
        # This executable contains the fake FX2 implementation, so even a
        # regression cannot access the physical cable.
        for ip,freq in (("0.0.0.0","750000"),("127.0.0.1","1500000")):
            r=subprocess.run([str(self.server),"-b","pano_g2_rev_b","--xvc",
                              "--cable","xilinxPlatformCableUsb","--ip",ip,
                              "--freq",freq,"--probe-firmware","synthetic"],
                             input="",capture_output=True,text=True,timeout=5)
            self.assertNotEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertIn("Pano G2 development profile",r.stdout+r.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
