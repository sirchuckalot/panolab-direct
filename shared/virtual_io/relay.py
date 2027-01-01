# SPDX-License-Identifier: GPL-3.0-or-later
"""Joins a viewer behind SSH to a target near this computer. The viewer starts it, nobody has to call it by hand.

relay.py simulation     the simulation that host/target.py runs on this computer
relay.py ADDRESS        a board on this computer's network

Input and output carry the same packets as the network, each with its length in front (2 bytes).
"""
import os
import select
import socket
import subprocess
import sys

from packets import BYE, PORT, hello
from picture import is_video, stamp

READY = b"PANOLAB RELAY 1\n"
BOX = "panolab-target"                  # host/target.py starts it
SIMULATION = "10.75.0.2"                # Only exists inside that container


def frames(buffer):
    """Takes the complete packets out of the buffer"""
    found = []
    while len(buffer) >= 2 and len(buffer) >= 2 + int.from_bytes(buffer[:2], "big"):
        end = 2 + int.from_bytes(buffer[:2], "big")
        found.append(bytes(buffer[2:end]))
        del buffer[:end]
    return found


def frame(packet):
    return len(packet).to_bytes(2, "big") + packet


class Queue:
    """What still has to go through SSH. When SSH is slower than the target, pictures in the middle are left out: the one
    on its way is finished, then comes the newest. So the viewer never falls behind"""
    def __init__(self):
        self.first, self.pictures = [], []              # Answers go before video

    def add(self, packet):
        if not is_video(packet):
            self.first.append(frame(packet))
            return
        if not self.pictures or self.pictures[-1][0] != stamp(packet):
            self.pictures.append((stamp(packet), []))
            del self.pictures[1:-2]
        self.pictures[-1][1].append(frame(packet))

    def take(self):
        if self.first:
            out, self.first = b"".join(self.first), []
            return out
        while self.pictures:
            if self.pictures[0][1]:
                some = self.pictures[0][1]
                out = b"".join(some[:32])
                del some[:32]
                return out
            if len(self.pictures) == 1:
                break
            del self.pictures[0]
        return b""


def main():
    target = sys.argv[1]
    if target == "simulation":
        os.environ.setdefault("DOCKER_HOST", f"unix://{os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')}/docker.sock")
        runs = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", BOX], capture_output=True, text=True,
                              stdin=subprocess.DEVNULL)
        if runs.stdout.strip() != "true":
            sys.exit("STOPPED: no simulation runs on that computer. Start it there with host/target.py")
        os.execvp("docker", ["docker", "exec", "-i", BOX, "python3", "/repo/shared/virtual_io/relay.py", SIMULATION])

    network = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    network.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 22)
    network.connect((target, PORT))
    network.setblocking(False)
    os.write(1, READY)
    os.set_blocking(1, False)
    queue, out, buffer = Queue(), b"", bytearray()
    while True:
        out = out or queue.take()
        readable, writable, _ = select.select([0, network], [1] if out else [], [])
        if 0 in readable:
            data = os.read(0, 1 << 16)
            if not data:
                try:
                    network.send(hello(0, kind=BYE))    # The viewer has gone, for whatever reason. No key may stay pressed
                except OSError:
                    pass
                return
            buffer += data
            for packet in frames(buffer):
                try:
                    network.send(packet)
                except OSError:
                    pass                                # The target is not there, or not yet. The viewer keeps asking
        if network in readable:
            try:
                while True:
                    queue.add(network.recv(1 << 16))
            except OSError:
                pass
        if writable:
            try:
                out = out[os.write(1, out):]
            except BlockingIOError:
                pass
            except BrokenPipeError:
                return


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
