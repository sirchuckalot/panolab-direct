# SPDX-License-Identifier: GPL-3.0-or-later
"""What MiSTer's ARM would say to a core: load the files, set the switches, let it go, press buttons. As a list of words
for arm.v. MiSTeward takes this place later."""
import random

SELECT, WORD, WAIT, SAY, END = range(5)
FILES, COMMANDS = 1, 2


class Arm:
    def __init__(self):
        self.list = []

    def words(self, what, *words):
        self.list += [(SELECT, what), *((WORD, w) for w in words), (SELECT, 0)]

    def status(self, value):
        self.words(COMMANDS, 0x1e, *(value >> 16*i & 0xffff for i in range(8)))

    def file(self, index, data, kind=".ROM"):
        k = kind.encode()
        self.words(FILES, 0x55, index)
        self.words(FILES, 0x56, k[0] << 8 | k[1], k[2] << 8 | k[3])
        self.words(FILES, 0x53, 0xff)
        self.words(FILES, 0x54, *data)
        self.words(FILES, 0x53, 0)

    def wait(self, pictures):
        self.list.append((WAIT, pictures))

    def say(self, text):
        self.list += [(SAY, c) for c in (text + "\n").encode()]

    def press(self, bit, name, pictures=8):
        self.say(f"--- {name}")
        self.words(COMMANDS, 0x02, 1 << bit)
        self.wait(pictures)
        self.words(COMMANDS, 0x02, 0)

    def write(self, path):
        path.write_text("".join(f"{kind << 16 | value:05x}\n" for kind, value in self.list + [(END, 0)]))


class Gamepad(Arm):
    """The same kind of list for gamepad.v: what the USB core reports. pad_dpad in bits 0 to 3, pad_btns from bit 4 on"""
    def press(self, state, name, pictures=8):
        self.say(f"--- gamepad: {name}")
        self.list.append((WORD, state))
        self.wait(pictures)
        self.list.append((WORD, 0))


def play(plan, test, path, late=0):
    """A player with a gamepad. The test program is ready at once, the game needs its time. late: pictures until the drive
    is there. In the game he takes a new way every time, and a new coin now and then, so that it goes on all day"""
    pad, dice = Gamepad(), random.Random(1980)
    pad.wait(late + (12 if test else 340))
    if test:
        for _ in range(200):
            for state, name in (*((1 << b, n) for b, n in enumerate(("right", "left", "down", "up"))), (1 << 10, "R, a coin")):
                pad.press(state, name, 4)
                pad.wait(3)
        pad.write(path)
        return
    names, last = ("right", "left", "down", "up"), 1
    for game in range(30):
        for _ in range(3 if game == 0 else 1):
            pad.press(1 << 10, "R, a coin")
            pad.wait(40)
            pad.press(1 << 12, "Start")
            pad.wait(60)
        pad.wait(150)
        for _ in range(60):
            last = dice.choice([d for d in range(4) if d not in (last, last ^ 1)] * 3 + [last ^ 1])     # Seldom straight back
            pad.press(1 << last, names[last], dice.randrange(12, 60))
    pad.write(path)


def start(plan, rom, path):
    """The way MiSTer starts an arcade core. Then coins, Start, and a player who turns at every corner"""
    load, arm = plan["load"], Arm()
    arm.status(1)                                                       # Reset
    arm.file(0, rom)
    arm.file(254, bytes(load["switches"]).ljust(8, b"\0"))
    arm.say(f"--- {len(rom)} bytes loaded, the core starts")
    arm.status(0)
    arm.wait(330)
    for _ in range(3):
        arm.press(load["buttons"]["coin"], "Coin")
        arm.wait(40)
        arm.press(load["buttons"]["start"], "Start")
        arm.wait(60)
    arm.wait(200)
    for turn in range(400):
        bit, name = ((1, "left"), (2, "down"), (0, "right"), (3, "up"))[(turn*7 + turn//3) % 4]
        arm.press(bit, name, 35)
    arm.write(path)
