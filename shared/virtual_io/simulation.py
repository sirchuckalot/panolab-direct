# SPDX-License-Identifier: GPL-3.0-or-later
"""Any core as a simulated target on a simulated network, for viewers. Only works in the container of host/target.py.

A design gets a Platform, adds a Target, and connects its picture to target.video. run() compiles it silently, runs it and
reports live."""
import fcntl
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

from migen import Display, If, Signal
from litex.build.generic_platform import Pins, Subsignal
from litex.build.sim import SimPlatform
from litex.build.sim.config import SimConfig
from litex.gen import LiteXModule
from liteeth.mac.core import LiteEthMACCore
from liteeth.phy.model import LiteEthPHYModel

from shared.virtual_io.network import WIDTH
from shared.virtual_io.target import VirtualIO

MAC = 0x020000000075
TAP, SERVER, ADDRESS = "tap0", "10.75.0.1", "10.75.0.2"         # ADDRESS is also in relay.py


class Platform(SimPlatform):
    default_clk_name = "sys_clk"

    def __init__(self):
        SimPlatform.__init__(self, "SIM", [
            ("sys_clk", 0, Pins(1)),
            ("sys_rst", 0, Pins(1)),
            ("eth_clocks", 0, Subsignal("tx", Pins(1)), Subsignal("rx", Pins(1))),
            ("eth", 0, Subsignal("source_valid", Pins(1)), Subsignal("source_ready", Pins(1)), Subsignal("source_data", Pins(8)),
                Subsignal("sink_valid", Pins(1)), Subsignal("sink_ready", Pins(1)), Subsignal("sink_data", Pins(8)))])


class Target(LiteXModule):
    """Goes into a design with a clock domain "sys" of its own. LiteEth's MAC takes the place of the PMC"""
    def __init__(self, platform, name, freq, turn=0, keys=0):
        self.phy = LiteEthPHYModel(platform.request("eth"))
        self.mac = LiteEthMACCore(self.phy, WIDTH, with_preamble_crc=False, with_store_and_forward=True, sys_clk_freq=freq)
        self.io = io = VirtualIO(name, MAC, freq, turn, keys)
        self.video, self.usb, self.hid = io.video, io.usb, io.hid
        self.comb += [io.tx.connect(self.mac.sink), self.mac.source.connect(io.rx)]

        # For whoever watches the simulation
        network, session = io.network, io.session
        valid, active, count = Signal(), Signal(), Signal(32)
        touched, reports = Signal(), Signal(32)
        seen, pictures, was_vsync, ticks, hundredths = Signal(), Signal(32), Signal(), Signal(max=freq//100), Signal(32)
        self.sync += [
            valid.eq(network.address_valid), active.eq(session.active),
            If(network.address_valid & ~valid, Display("[address] %08x", network.ip_address)),
            If(session.active & ~active, Display("[viewer] 1")), If(~session.active & active, Display("[viewer] 0")),
            If(session.answered, count.eq(count + 1)),
            If(io.input.reported, reports.eq(reports + 1), If(~touched, touched.eq(1), Display("[input]"))),
            If(self.video.valid,
                was_vsync.eq(self.video.vsync),
                If(self.video.vsync & ~was_vsync, pictures.eq(pictures + 1)),
                If(self.video.de & ~seen, seen.eq(1), Display("[dot]"))),
            ticks.eq(ticks + 1),
            If(ticks == freq//100 - 1,
                ticks.eq(0), hundredths.eq(hundredths + 1),
                Display("[time] %0d %0d %0d %0d %0d %0d", hundredths, count, pictures, session.pictures, session.dropped, reports))]


def make_tap():
    """The simulator's network cable. It only exists in the container of this run"""
    try:
        tap = os.open("/dev/net/tun", os.O_RDWR)
        fcntl.ioctl(tap, 0x400454ca, struct.pack("16sH22x", TAP.encode(), 0x1002))      # TUNSETIFF: TAP, no extra header
        fcntl.ioctl(tap, 0x400454cb, 1)                                                 # TUNSETPERSIST
        os.close(tap)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            for request, address in ((0x8916, SERVER), (0x891c, "255.255.255.0")):      # SIOCSIFADDR, SIOCSIFNETMASK
                fcntl.ioctl(s, request, struct.pack("16sH2x4s8x", TAP.encode(), socket.AF_INET, socket.inet_aton(address)))
            fcntl.ioctl(s, 0x8914, struct.pack("16sH14x", TAP.encode(), 0x1043))        # SIOCSIFFLAGS: up, broadcast, multicast
    except OSError as error:
        sys.exit(f"STOPPED: no simulated network possible: {error}\nStart this with host/target.py")


def give_address():
    """The DHCP server that a real network has in its router. Answers with ADDRESS"""
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, TAP.encode())
    server.bind(("", 67))

    def serve():
        own, offer = socket.inet_aton(SERVER), socket.inet_aton(ADDRESS)
        while True:
            request = server.recv(2000)
            kind = request.find(b"\x35\x01", 240)
            if len(request) < 243 or request[0] != 1 or kind < 0:
                continue
            answer = {1: 2, 3: 5}.get(request[kind + 2])            # DISCOVER: OFFER. REQUEST: ACK
            if answer:
                # Linux needs up to a second until a new cable counts as plugged in, and drops what is sent before that
                while not struct.unpack("16xH14x", fcntl.ioctl(server, 0x8913, struct.pack("32s", TAP.encode())))[0] & 0x40:
                    time.sleep(0.01)
                server.sendto(b"\x02\x01\x06\0" + request[4:8] + bytes(8) + offer + own + bytes(4) + request[28:44] + bytes(192)
                              + b"\x63\x82\x53\x63" + bytes([53, 1, answer]) + b"\x36\x04" + own + b"\x33\x04" + struct.pack(">I", 86400)
                              + b"\x01\x04\xff\xff\xff\0\xff", ("255.255.255.255", 68))
    threading.Thread(target=serve, daemon=True).start()


def run(design, platform, out, freq, title, options=()):
    """freq: the clock that the design believes in, with a period of an even number of picoseconds, as LiteX wants it"""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    report = (out/"report.txt").open("w")

    def say(text):
        print(text, flush=True)
        print(text, file=report, flush=True)

    say(f"Target: {title}. {time.strftime('%Y-%m-%d %H:%M')}, source {os.environ.get('PANOLAB_COMMIT', 'unknown')}")
    make_tap()
    say("Network permission: OK")
    say("Compiling. This stays silent.")
    begin = time.time()
    config = SimConfig()
    config.add_clocker("sys_clk", freq_hz=int(freq))
    config.add_module("ethernet", "eth", args={"interface": TAP, "ip": SERVER, "tx_mode": "bare"})
    platform.build(design, build_dir=str(out), run=False, sim_config=config, opt_level="O3", jobs=os.cpu_count())
    with (out/"build.log").open("w") as log:
        if subprocess.run(["bash", "build_sim.sh"], cwd=out, stdout=log, stderr=log, stdin=subprocess.DEVNULL).returncode:
            say("\n".join((out/"build.log").read_text(errors="replace").splitlines()[-30:]))
            sys.exit(f"STOPPED: it does not compile. See {out/'build.log'}")
    say(f"Compiled in {time.time() - begin:.0f} s. The simulation runs now. Ctrl+C stops it.")

    give_address()
    sim = subprocess.Popen(["stdbuf", "-oL", "obj_dir/Vsim", *options], cwd=out, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, start_new_session=True)
    for reason in (signal.SIGINT, signal.SIGTERM):                  # Ctrl+C and docker stop end the simulation, we still report
        signal.signal(reason, lambda *_: sim.send_signal(signal.SIGINT))
    begin = before = time.time()
    address, now_values, old_values = None, [0]*6, [0]*6
    for line in sim.stdout:
        text = line.decode("ascii", "replace").rstrip()
        now = time.time()
        if text.startswith("[address] "):
            address = socket.inet_ntoa(bytes.fromhex(text[10:]))
            say(f"Address received: {address}, after {now - begin:.1f} s. Waiting for a viewer.")
        elif text.startswith("[viewer] "):
            say("VIEWER CONNECTED" if text[9:] == "1" else "VIEWER GONE. Waiting for the next one.")
        elif text == "[input]":
            say("FIRST INPUT from the viewer")
        elif text == "[dot]":
            say(f"The core sends a picture, after {now - begin:.1f} s")
        elif text.startswith("[time] "):
            now_values = list(map(int, text[7:].split()))
            if now - before >= 5:
                hundredths, answers, pictures, sent, dropped, reports = now_values
                say(f"target's time {hundredths/100:8.2f} s   pictures {pictures:6}, {(pictures - old_values[2])/(now - before):5.2f} "
                    f"per second   sent {sent:6}   packets left out {dropped}   input reports {reports}")
                before, old_values = now, now_values
        elif text and not re.match(r"\[\w+\] loaded|\[clocker\]|\[sim\]|MDEBUG", text):
            say(text)
    code = sim.wait()
    good = address == ADDRESS and code in (0, 130, -signal.SIGINT)
    say(f"\nStopped after {time.time() - begin:.0f} s. Pictures: {now_values[2]}, sent to a viewer: {now_values[3]}, "
        f"packets left out: {now_values[4]}, input reports: {now_values[5]}")
    say("TARGET OK" if good else f"TARGET FAILED, code {code}")
    sys.exit(not good)
