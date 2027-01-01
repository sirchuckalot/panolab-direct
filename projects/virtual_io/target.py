# SPDX-License-Identifier: GPL-3.0-or-later
"""A simulated target on a simulated network. Start it with host/target.py, see README.md"""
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

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from shared.source_registry import load_project, resolve
sys.path[1:1] = [str(p) for p in resolve(load_project(Path("projects/virtual_io/project.toml"))).values()]

from migen import Display, If, Signal
from migen.genlib.io import CRG
from litex.build.generic_platform import Pins, Subsignal
from litex.build.sim import SimPlatform
from litex.build.sim.config import SimConfig
from litex.gen import LiteXModule
from liteeth.mac.core import LiteEthMACCore
from liteeth.phy.model import LiteEthPHYModel

from shared.virtual_io.network import WIDTH, Hello, Network
from shared.virtual_io import packets

OUT = ROOT/"build/virtual-io"
FREQ = int(50e6)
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
    def __init__(self, platform):
        self.crg = CRG(platform.request("sys_clk"))
        # Takes the place of the PMC and its application port
        self.phy = LiteEthPHYModel(platform.request("eth"))
        self.mac = LiteEthMACCore(self.phy, WIDTH, with_preamble_crc=False, with_store_and_forward=True, sys_clk_freq=FREQ)

        self.network = network = Network(MAC, FREQ)
        self.hello = hello = Hello(network, "simulation", FREQ)
        self.comb += [network.tx.connect(self.mac.sink), self.mac.source.connect(network.rx)]

        # For whoever watches the simulation
        valid, seen, count, ticks, hundredths = Signal(), Signal(), Signal(32), Signal(max=FREQ//100), Signal(32)
        self.sync += [
            valid.eq(network.address_valid),
            If(network.address_valid & ~valid, Display("[address] %08x", network.ip_address)),
            If(hello.answered,
                count.eq(count + 1),
                If(~seen, seen.eq(1), Display("[hello]"))),
            ticks.eq(ticks + 1),
            If(ticks == FREQ//100 - 1,
                ticks.eq(0), hundredths.eq(hundredths + 1),
                Display("[time] %0d %0d", hundredths, count))]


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


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = (OUT/"report.txt").open("w")

    def say(text):
        print(text, flush=True)
        print(text, file=report, flush=True)

    say(f"Virtual I/O, step 1: the connection. {time.strftime('%Y-%m-%d %H:%M')}, source {os.environ.get('PANOLAB_COMMIT', 'unknown')}")
    make_tap()
    say("Network permission: OK")
    say("Compiling. This stays silent.")
    begin = time.time()
    platform = Platform()
    config = SimConfig()
    config.add_clocker("sys_clk", freq_hz=FREQ)
    config.add_module("ethernet", "eth", args={"interface": TAP, "ip": SERVER, "tx_mode": "bare"})
    platform.build(Target(platform), build_dir=str(OUT/"gateware"), run=False, sim_config=config, opt_level="O3", jobs=os.cpu_count())
    with (OUT/"build.log").open("w") as log:
        if subprocess.run(["bash", "build_sim.sh"], cwd=OUT/"gateware", stdout=log, stderr=log, stdin=subprocess.DEVNULL).returncode:
            say("\n".join((OUT/"build.log").read_text(errors="replace").splitlines()[-30:]))
            sys.exit("STOPPED: it does not compile. See build/virtual-io/build.log")
    say(f"Compiled in {time.time() - begin:.0f} s. The simulation runs now. Ctrl+C stops it.")

    give_address()
    sim = subprocess.Popen(["stdbuf", "-oL", "obj_dir/Vsim"], cwd=OUT/"gateware", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, start_new_session=True)
    for reason in (signal.SIGINT, signal.SIGTERM):                  # Ctrl+C and docker stop end the simulation, we still report
        signal.signal(reason, lambda *_: sim.send_signal(signal.SIGINT))
    begin = before = time.time()
    address, answers, told, last = None, 0, 0, 0
    for line in sim.stdout:
        text = line.decode("ascii", "replace").rstrip()
        now = time.time()
        if text.startswith("[address] "):
            address = socket.inet_ntoa(bytes.fromhex(text[10:]))
            say(f"Address received: {address}, after {now - begin:.1f} s. Waiting for a viewer.")
        elif text == "[hello]":
            say("VIEWER CONNECTED: first hello answered")
        elif text.startswith("[time] "):
            hundredths, answers = map(int, text[7:].split())
            if now - before >= 5:
                say(f"target's time {hundredths/100:8.2f} s   {(hundredths - last)/100/(now - before):6.3f} of real speed   answers {answers}")
                before, last = now, hundredths
        elif text and not re.match(r"\[\w+\] loaded|\[clocker\]|\[sim\]|MDEBUG", text):
            say(text)
    code = sim.wait()
    good = address == ADDRESS and code in (0, 130, -signal.SIGINT)
    say(f"\nStopped after {time.time() - begin:.0f} s. Address: {address or 'none'}. Answers to the viewer: {answers}")
    say("TARGET OK" if good else f"TARGET FAILED, code {code}")
    sys.exit(not good)


if __name__ == "__main__":
    main()
