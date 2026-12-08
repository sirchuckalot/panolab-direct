#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the actual XVC protocol sources on loopback with synthetic cables.

Set OFL_XVC_PIN_INPUTS to a directory containing the three exact pin blobs
(xvc_client.cpp, xvc_server.cpp and xvc_server.hpp) to include the upstream
comparison. No USB, GPIO or FTDI device is opened by the harness.
"""
import contextlib
import os
from pathlib import Path
import socket
import struct
import subprocess
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[3]
BUILD = ROOT / "build/pano-openfpgaloader"
PIN = "ea44bb1beab9057da40815ef34df3e5b05938e76"
SRC = ROOT / "third_party/openfpgaloader" / PIN / "src/src"

MOCK = r"""
#ifndef XVC_PROTOCOL_CABLE_MOCK
#define XVC_PROTOCOL_CABLE_MOCK
#include "jtagInterface.hpp"
#include <cstdio>
#include <cstring>

class CableMock : public JtagInterface {
public:
    template<typename... Args> CableMock(Args&&...) {}
    int setClkFreq(uint32_t hz) override {
        std::printf("clock %u\n", hz);
        return hz - (hz != 750000);
    }
    int writeTMS(const uint8_t*, uint32_t, bool, uint8_t) override { return -1; }
    int writeTDI(const uint8_t*, uint8_t*, uint32_t, bool) override { return -1; }
    int toggleClk(uint8_t, uint8_t, uint32_t) override { return -1; }
    int get_buffer_size() override { return 0; }
    bool isFull() override { return false; }
    int flush() override { return 0; }
    bool writeTMSTDI(const uint8_t* tms, const uint8_t* tdi, uint8_t* tdo,
                     uint32_t bits) override {
        std::printf("shift %u %02x %02x\n", bits, tms[0], tdi[0]);
        if (bits == 8 && tdi[0] == 0xfe)
            return false;
        std::memset(tdo, 0, (bits + 7) / 8);
        for (uint32_t bit = 0; bit < bits; ++bit)
            if (!(tdi[bit / 8] & (1u << (bit % 8))))
                tdo[bit / 8] |= 1u << (bit % 8);
        return true;
    }
};
#endif
"""

HARNESS = r"""
#include <cstring>
#include "xvc_client.hpp"
#include "xvc_server.hpp"

int main(int argc, char** argv) {
    if (argc != 3)
        return 99;
    const std::string mode = argv[1];
    const int port = std::stoi(argv[2]);
    if (mode == "ftdi" || mode == "gpio" || mode == "xpcu") {
        auto cable = mode == "ftdi" ? MODE_FTDI_SERIAL :
                    mode == "gpio" ? MODE_LIBGPIOD_BITBANG : MODE_XPCU;
        cable_t config{};
        config.type = cable;
        XVC_server server(port, config, nullptr, "", "", 750000, 0,
                          mode == "xpcu" ? "127.0.0.1" : "192.0.2.1", false, "");
        return server.open_connection() && server.listen_loop() ? 0 : 1;
    }
    try {
        XVC_client client("127.0.0.1", port, 750000, 0);
        if (mode == "clock")
            return client.getClkFreq() == 749625 ? 0 : 3;
        uint8_t tx[3] = {0x35, 0xa6, 0x13}, rx[3] = {};
        if (mode == "short") {
            for (int attempt = 0; attempt < 2; ++attempt) {
                try {
                    if (client.writeTDI(tx, rx, 16, true) >= 0)
                        return 4;
                } catch (const std::exception&) {}
            }
            return 0;
        }
        if (client.writeTDI(mode == "null" ? nullptr : tx, rx, 21, true) != 21)
            return 5;
        const uint8_t expected[] = {0x35, 0xa6, 0x13};
        for (unsigned bit = 0; bit < 21; ++bit) {
            const bool tdi = mode != "null" && (expected[bit / 8] & (1 << (bit % 8)));
            if (bool(rx[bit / 8] & (1 << (bit % 8))) == tdi)
                return 6;
        }
        return 0;
    } catch (const std::exception&) {
        return 2;
    }
}
"""


def read_exact(conn, count):
    data = bytearray()
    while len(data) < count:
        part = conn.recv(count - len(data))
        if not part:
            raise EOFError(f"received {len(data)} of {count} bytes")
        data.extend(part)
    return bytes(data)


def fragments(conn, *parts):
    for part in parts:
        conn.sendall(part)
        time.sleep(0.02)


def shift(conn, count, tms, tdi):
    conn.sendall(b"shift:" + struct.pack("<I", count) + bytes((tms, tdi)))
    return read_exact(conn, 1)


class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="xvc-protocol-", dir=BUILD)
        cls.addClassCleanup(temporary.cleanup)
        work = Path(temporary.name)
        for header, cable in (
            ("ftdiJtagMPSSE.hpp", "FtdiJtagMPSSE"),
            ("libgpiodJtagBitbang.hpp", "LibgpiodJtagBitbang"),
            ("xilinxPlatformCableUSB.hpp", "XilinxPlatformCableUSB"),
        ):
            (work / header).write_text(MOCK + f"\nusing {cable} = CableMock;\n")
        # The three intercepted headers share a single mock definition.
        harness = work / "harness.cpp"
        harness.write_text(HARNESS)
        cls.sources = {"candidate": SRC}
        if pinned := os.environ.get("OFL_XVC_PIN_INPUTS"):
            cls.sources["pinned"] = Path(pinned).resolve()
        cls.tools = {}
        for name, sources in cls.sources.items():
            cmd = [
                os.environ.get("CXX", "c++"), "-std=c++17", "-pthread",
                "-DENABLE_LIBGPIOD", "-DENABLE_XILINX_PLATFORM_CABLE_USB",
                "-I", str(work), "-I", str(sources), "-I", str(SRC),
            ]
            server = work / f"{name}-server.o"
            # Stream the translation unit so quoted cable headers use the mocks.
            with (sources / "xvc_server.cpp").open("rb") as source:
                subprocess.run(cmd + ["-x", "c++", "-c", "-", "-o", str(server)],
                               stdin=source, check=True, timeout=60)
            program = work / name
            subprocess.run(cmd + [str(harness), str(sources / "xvc_client.cpp"),
                                  str(SRC / "display.cpp"), str(server), "-o", str(program)],
                           check=True, timeout=60)
            cls.tools[name] = program

    @contextlib.contextmanager
    def process(self, tool, mode, port):
        proc = subprocess.Popen([self.tools[tool], mode, str(port)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT)
        try:
            yield proc
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.communicate(timeout=5)

    def legacy(self, tool, backend):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        with self.process(tool, backend, port) as proc, contextlib.ExitStack() as stack:
            deadline = time.monotonic() + 3
            while True:
                try:
                    first = stack.enter_context(socket.create_connection(("127.0.0.1", port), 1))
                    break
                except ConnectionRefusedError:
                    if time.monotonic() >= deadline or proc.poll() is not None:
                        raise
                    time.sleep(0.02)
            second = stack.enter_context(socket.create_connection(("127.0.0.1", port), 2))
            info = b"xvcServer_v1.0:1048576\n"
            for conn in (first, second):
                conn.settimeout(3)
                conn.sendall(b"geWRONG!")
                self.assertEqual(read_exact(conn, len(info)), info)
            period = struct.pack("<I", 1000)
            first.sendall(b"settck:" + period)
            self.assertEqual(read_exact(first, 4), period)
            self.assertEqual(shift(first, 4, 9, 0), b"\x0f")
            # A legacy shift keeps the handler on this client until it yields.
            first.sendall(b"getinfo:")
            self.assertEqual(read_exact(first, len(info)), info)
            self.assertEqual(shift(second, 4, 0x6B, 0), b"\x00")
            second.close()
            with socket.create_connection(("127.0.0.1", port), 2) as replacement:
                replacement.sendall(b"getinfo:")
                self.assertEqual(read_exact(replacement, len(info)), info)
            first.close()
            output, _ = proc.communicate(b"\n", timeout=4)
            self.assertEqual(proc.returncode, 0, output)
            return [line for line in output.splitlines() if line.startswith((b"clock ", b"shift "))]

    def test_legacy_backends(self):
        for backend in ("ftdi", "gpio"):
            with self.subTest(backend=backend):
                pinned_trace = self.legacy("pinned", backend) if "pinned" in self.tools else None
                trace = self.legacy("candidate", backend)
                self.assertEqual(trace, [b"clock 1000000", b"shift 4 09 00"])
                if pinned_trace is not None:
                    self.assertEqual(trace, pinned_trace)

    def test_xpcu_forwards_exact_vectors_after_reconnect_and_stops_on_fault(self):
        with socket.socket() as reservation:
            reservation.bind(("127.0.0.1", 0))
            port = reservation.getsockname()[1]
        with self.process("candidate", "xpcu", port) as proc:
            deadline = time.monotonic() + 3
            while True:
                try:
                    first = socket.create_connection(("127.0.0.1", port), 1)
                    break
                except ConnectionRefusedError:
                    if time.monotonic() >= deadline or proc.poll() is not None:
                        raise
                    time.sleep(0.02)
            with first:
                first.settimeout(3)
                first.sendall(b"settck:" + struct.pack("<I", 1333))
                self.assertEqual(read_exact(first, 4), struct.pack("<I", 1334))
                self.assertEqual(shift(first, 8, 0x55, 0xa6), b"\x59")
                first.sendall(b"shift:" + struct.pack("<I", 8) + b"\x00")
                first.shutdown(socket.SHUT_WR)
                self.assertEqual(first.recv(1), b"")
            with socket.create_connection(("127.0.0.1", port), 2) as second:
                self.assertEqual(shift(second, 7, 0x3f, 0x00), b"\x7f")
                second.sendall(b"shift:" + struct.pack("<I", 8) + b"\xaa\xfe")
                self.assertEqual(second.recv(1), b"")
            # The worker must exit without stdin or a retry of the faulted shift.
            self.assertEqual(proc.wait(timeout=4), 1)
            output, _ = proc.communicate(timeout=4)
            trace = [line for line in output.splitlines() if line.startswith(b"shift ")]
            self.assertEqual(trace, [b"shift 8 55 a6", b"shift 7 3f 00",
                                     b"shift 8 aa fe"])

    def peer(self, mode, width, tool="candidate", fragmented=True):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            listener.settimeout(3)
            with self.process(tool, mode, listener.getsockname()[1]) as proc:
                conn, _ = listener.accept()
                with conn:
                    conn.settimeout(3)
                    self.assertEqual(read_exact(conn, 8), b"getinfo:")
                    info = f"xvcServer_v1.0:{width}\n".encode()
                    trace = []
                    try:
                        if fragmented:
                            fragments(conn, info[:4], info[4:15], info[15:])
                        else:
                            conn.sendall(info)
                        self.assertEqual(read_exact(conn, 7), b"settck:")
                        self.assertEqual(read_exact(conn, 4), struct.pack("<I", 1333))
                        fragments(conn, b"\x36", b"\x05\x00\x00")
                        while mode != "clock":
                            first = conn.recv(1)
                            if not first:
                                break
                            self.assertEqual(first + read_exact(conn, 5), b"shift:")
                            bits, = struct.unpack("<I", read_exact(conn, 4))
                            size = (bits + 7) // 8
                            tms, tdi = read_exact(conn, size), read_exact(conn, size)
                            trace.append((bits, tms, tdi))
                            if mode == "short":
                                # EOF after one byte of a two-byte answer.
                                conn.sendall(b"\x00")
                                conn.shutdown(socket.SHUT_WR)
                                self.assertEqual(conn.recv(1), b"")
                                break
                            if bits > width:
                                break
                            reply = bytes(b ^ 255 for b in tdi)
                            if size > 1:
                                fragments(conn, reply[:1], reply[1:])
                            else:
                                conn.sendall(reply)
                    except (EOFError, BrokenPipeError, ConnectionResetError):
                        if tool != "pinned":
                            raise
                output, _ = proc.communicate(timeout=4)
                return proc.returncode, trace, output

    def test_client_fragmented_clock_and_vectors(self):
        for mode, width, lengths in (("clock", 8192, []), ("shift", 17, [16, 5]),
                                     ("null", 17, [16, 5]), ("shift", 3, [3] * 7)):
            with self.subTest(mode=mode, width=width):
                code, trace, output = self.peer(mode, width)
                self.assertEqual(code, 0, output)
                self.assertEqual([bits for bits, _, _ in trace], lengths)
                if trace:
                    self.assertTrue(all(int.from_bytes(tms, "little") == 0 for _, tms, _ in trace[:-1]))
                    final_bits, tms, _ = trace[-1]
                    self.assertEqual(int.from_bytes(tms, "little"), 1 << (final_bits - 1))
                if mode == "null":
                    self.assertTrue(all(not any(tdi) for _, _, tdi in trace))

    def test_client_short_response_is_terminal(self):
        code, trace, output = self.peer("short", 8192)
        self.assertEqual(code, 0, output)
        self.assertEqual([bits for bits, _, _ in trace], [16])

    def test_pin_exhibits_original_client_defects(self):
        if "pinned" not in self.tools:
            self.skipTest("OFL_XVC_PIN_INPUTS was not provided")
        for mode, width, fragmented in (
            ("clock", 8192, True), ("clock", 8192, False),
            ("shift", 17, False), ("null", 8192, False), ("short", 8192, False),
        ):
            with self.subTest(mode=mode, width=width, fragmented=fragmented):
                code, trace, output = self.peer(mode, width, "pinned", fragmented)
                self.assertNotEqual(code, 0, output)
                if mode == "shift":
                    self.assertGreater(trace[0][0], width)


if __name__ == "__main__":
    unittest.main()
