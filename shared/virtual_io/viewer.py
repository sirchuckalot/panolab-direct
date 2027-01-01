#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The viewer. So far it only shows that the target is there, as text.

viewer.py USER@COMPUTER             the simulation that runs on that computer, over SSH
viewer.py USER@COMPUTER ADDRESS     a board on that computer's network, over SSH
viewer.py ADDRESS                   a board on your own network

Needs nothing but Python and ssh. Ctrl+C stops it.
"""
import os
import select
import socket
import subprocess
import sys
import time

import packets
from relay import READY, frame, frames

EVERY = 0.25            # Seconds between two hellos
FOLDER = "panolab-direct"


class Direct:
    """UDP on the same network"""
    def __init__(self, address):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.connect((address, packets.PORT))
        self.file = self.socket

    def send(self, packet):
        try:
            self.socket.send(packet)
        except OSError:
            pass

    def receive(self):
        try:
            return [self.socket.recv(1 << 16)]
        except OSError:
            return []


class Relayed:
    """The same packets through SSH"""
    def __init__(self, login, target):
        self.ssh = subprocess.Popen(["ssh", "-T", login, f"python3 {FOLDER}/shared/virtual_io/relay.py {target}"],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, start_new_session=False)
        begin = b""
        while not begin.endswith(READY):                # A login may print something of its own first
            byte = os.read(self.ssh.stdout.fileno(), 1)
            if not byte:
                self.ssh.wait()
                sys.exit("STOPPED: the relay did not start. The reason is in the lines above.")
            begin += byte
        self.file, self.buffer = self.ssh.stdout, bytearray()
        print("Relay ready.", flush=True)

    def send(self, packet):
        try:
            os.write(self.ssh.stdin.fileno(), frame(packet))
        except OSError:
            pass

    def receive(self):
        data = os.read(self.file.fileno(), 1 << 16)
        if not data:
            raise EOFError
        self.buffer += data
        return frames(self.buffer)


def main():
    where = sys.argv[1:]
    if not 1 <= len(where) <= 2 or where[0].startswith("-"):
        sys.exit(__doc__)
    begin = time.monotonic()
    if "@" in where[0]:
        print(f"Logging in to {where[0]}.", flush=True)
        link = Relayed(where[0], where[1] if len(where) > 1 else "simulation")
    else:
        link = Direct(where[0])
    print("Saying hello to the target. Ctrl+C stops.", flush=True)

    number = answered = told = 0
    sent, trips, last, reached = {}, [], None, False
    begin = following = second = time.monotonic()
    try:
        while True:
            now = time.monotonic()
            if now >= following:
                number += 1
                sent[number & 0xffff] = now
                link.send(packets.hello(number))
                following = now + EVERY
            if select.select([link.file], [], [], max(0, following - time.monotonic()))[0]:
                for packet in link.receive():
                    status = packets.status(packet)
                    if not status:
                        print(f"Not understood, {len(packet)} bytes: {packet[:48].hex(' ')}", flush=True)
                        continue
                    asked = sent.pop(status["number"], None)
                    if asked is None:
                        continue
                    answered += 1
                    last = time.monotonic()
                    trips.append(last - asked)
                    if not reached:
                        reached = True
                        print(f"\nTARGET REACHED: {status['name']}, address {status['address']}, after {last - begin:.1f} s\n", flush=True)
            now = time.monotonic()
            if now - second >= 1:
                second = now
                if trips:
                    print(f"answers {answered:6}   round trip {1000*sum(trips)/len(trips):7.1f} ms   "
                          f"target's own time {status['milliseconds']/1000:9.3f} s", flush=True)
                    trips = []
                elif now - (last or begin) >= 3 and now - told >= 3:
                    told = now
                    print(f"No answer for {now - (last or begin):.0f} s. Still asking.", flush=True)
    except KeyboardInterrupt:
        print()
    except EOFError:
        print("\nThe relay has ended. Was the simulation stopped?")
    waiting = sum(1 for asked in sent.values() if time.monotonic() - asked < 2)
    print(f"{'CONNECTION OK' if answered else 'NO CONNECTION'}: {number} hellos, {answered} answers, {number - answered - waiting} lost")
    sys.exit(not answered)


if __name__ == "__main__":
    main()
