#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""The viewer: shows the picture of a target in a window, and plays with keyboard, mouse and gamepad.

viewer.py USER@COMPUTER             the simulation that runs on that computer, over SSH
viewer.py USER@COMPUTER ADDRESS     a board on that computer's network, over SSH
viewer.py ADDRESS                   a board on your own network

--text                              no window, only numbers. Needs nothing but Python and ssh

In the window: F8 catches the mouse and lets it go, F9 video every picture, every second one, none. F10 turns the picture, F11
fills the screen. The X of the window or Ctrl+C in the terminal ends it. All other keys go to the core.

A core without a keyboard, like Pac-Man: the arrows steer, 5 is a coin, 1 or Enter starts, 2 starts two players. Left Ctrl, left
Alt, Space and left Shift are the buttons A, B, X, Y. Escape ends the viewer. A gamepad works with every core.
"""
import os
import select
import socket
import subprocess
import sys
import time

import packets
from keys import Hands
from picture import Assembler, is_video
from relay import READY, frame, frames

EVERY = 0.25            # Seconds between two hellos
SOON = 0.01, 0.1        # While a key is on its way: as fast as the answers come, within these limits
LOOK = 0.002            # Seconds between two looks at the keyboard. Packets come every 0.0001
FOLDER = "panolab-direct"


class Direct:
    """UDP on the same network"""
    def __init__(self, address):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 22)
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


class Viewer:
    def __init__(self, link, text):
        self.link, self.text, self.window = link, text, None
        self.every, self.number, self.answered, self.trips, self.sent = 1, 0, 0, [], {}
        self.status, self.last, self.busy = None, None, False
        self.changed, self.trip, self.looked = 0, SOON[1], 0    # Number of the hello with the newest keys
        self.assembler, self.hands, self.inputs = Assembler(), Hands(False), 0
        self.shown = self.right = self.wrong = self.incomplete = self.lines_lost = self.size = 0

    def hello(self, kind=packets.HELLO):
        self.number += 1
        self.sent[self.number & 0xffff] = time.monotonic()
        self.link.send(packets.hello(self.number, self.every, kind, self.hands.state()))

    def take(self, packet):
        if is_video(packet):
            self.size += len(packet)
            picture = self.assembler.add(packet)
            if picture:
                self.show(picture)
            return
        status = packets.status(packet)
        if not status:
            say(f"Not understood, {len(packet)} bytes: {packet[:48].hex(' ')}. Viewer and target may have different versions.")
            return
        asked = self.sent.pop(status["number"], None)
        if asked is None:
            return
        self.last = time.monotonic()
        self.trip = self.last - asked
        self.trips.append(self.trip)
        self.answered += 1
        if not self.status:
            say(f"\nTARGET REACHED: {status['name']}, address {status['address']}\n")
            if not self.text:
                from window import Window
                self.hands.as_gamepad = bool(status["keys"])
                self.window = Window(status["name"], status["turn"], self.hands.as_gamepad)
                if self.hands.as_gamepad:
                    say("Arrows steer, 5 is a coin, 1 starts. Or use a gamepad. Escape ends.")
        if status["busy"] and not self.busy:
            say("Another computer is watching this target. Waiting until it stops.")
        self.status, self.busy = status, status["busy"]
        if (status["number"] - self.changed & 0xffff) < 0x8000:
            self.hands.heard(status["milliseconds"])

    def show(self, picture):
        self.shown += 1
        if self.shown == 1:
            say(f"FIRST PICTURE: {picture.width}x{picture.height}")
        if picture.right:
            self.right += 1
        elif picture.complete:
            self.wrong += 1
            say(f"WRONG CHECKSUM in picture {self.shown}")
        else:
            self.incomplete += 1
            self.lines_lost += picture.lines_lost
        if self.window:
            self.window.show(*picture[:3])

    def work(self):
        """What happened in the window"""
        for event in self.window.events() if self.window else []:
            if event[0] == "quit":
                raise KeyboardInterrupt
            if event[0] == "video":
                self.every = (self.every + 1) % 3
                say(f"Video: {['none', 'every picture', 'every second picture'][self.every]}")
                self.hello()
            else:
                self.hands.take(*event)
        if self.status and self.hands.step(self.status["milliseconds"]):
            self.inputs += 1
            self.changed = self.number + 1
            self.hello()

    def run(self):
        begin = following = second = time.monotonic()
        told = shown = size = 0
        while True:
            now = time.monotonic()
            if now >= following:
                self.hello()
                following = now + EVERY
            if select.select([self.link.file], [], [], min(0.005, max(0, following - time.monotonic())))[0]:
                for packet in self.link.receive():
                    self.take(packet)
            now = time.monotonic()
            if now - self.looked >= LOOK:
                self.looked = now
                self.work()
                if self.hands.busy():                   # Until the target has confirmed it. A lost packet costs no time
                    following = min(following, now + min(max(self.trip, SOON[0]), SOON[1]))
            if now - second < 1:
                continue
            if self.trips:
                rate, trip = (self.shown - shown)/(now - second), 1000*sum(self.trips)/len(self.trips)
                say(f"pictures {self.shown:6}, {rate:5.2f} per second   right {self.right:6}   wrong {self.wrong}   "
                    f"with gaps {self.incomplete}   inputs {self.inputs}   {8e-6*(self.size - size)/(now - second):6.2f} Mbit/s   answer in {trip:5.0f} ms   "
                    f"target's time {self.status['milliseconds']/1000:8.2f} s")
                if self.window:
                    self.window.name(f"{rate:.1f} pictures per second")
                self.trips = []
            elif now - (self.last or begin) >= 3 and now - told >= 3:
                told = now
                say(f"No answer for {now - (self.last or begin):.0f} s. Still asking.")
            second, shown, size = now, self.shown, self.size

    def end(self):
        self.hello(packets.BYE)
        if self.window:
            self.window.close()
        if not self.answered:
            say("NO CONNECTION")
        elif not self.shown:
            say("CONNECTION OK, BUT NO PICTURE")
        else:
            say(f"{'VIDEO WRONG' if self.wrong or not self.right else 'VIDEO OK'}: {self.shown} pictures, {self.right} complete and "
                f"right, {self.wrong} wrong, {self.incomplete} with gaps ({self.lines_lost} lines lost)")
        return bool(self.wrong or not self.right)


def say(text):
    print(text, flush=True)


def main():
    where = [a for a in sys.argv[1:] if a != "--text"]
    if not 1 <= len(where) <= 2 or where[0].startswith("-"):
        sys.exit(__doc__)
    text = "--text" in sys.argv
    if not text:
        import window                       # Says at once if SDL is missing
    if "@" in where[0]:
        say(f"Logging in to {where[0]}.")
        link = Relayed(where[0], where[1] if len(where) > 1 else "simulation")
    else:
        link = Direct(where[0])
    say("Saying hello to the target. Ctrl+C stops.")
    viewer = Viewer(link, text)
    try:
        viewer.run()
    except KeyboardInterrupt:
        say("")
    except EOFError:
        say("\nThe relay has ended. Was the simulation stopped?")
    sys.exit(viewer.end())


if __name__ == "__main__":
    main()
