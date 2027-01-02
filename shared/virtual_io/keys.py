# SPDX-License-Identifier: GPL-3.0-or-later
"""The viewer's hands: remembers which keys and buttons are down, and for how long.

A press or a release counts from the moment the target has confirmed it, and then for a while in the target's own time. So no tap
is lost with a packet, and none is too short for a game that looks once in each picture. Arrows that steer like a lever count
longer: Pac-Man looks at the lever only where it can turn, and nobody holds a key as one holds a lever."""
LEAST, ARROWS = 50, 250                                         # Milliseconds. 50 are three pictures
RIGHT, LEFT, DOWN, UP, EXTRA, A, B, X, Y, LB, RB, SELECT, START, GUIDE, L3, R3 = range(16)         # As in the hello
# For cores without a keyboard. Keys by their USB numbers, which SDL uses as well
AS_GAMEPAD = {79: RIGHT, 80: LEFT, 81: DOWN, 82: UP,            # Arrows
              30: START, 40: START, 31: SELECT, 34: RB,         # 1 and Enter, 2, and 5 for a coin
              224: B, 226: A, 44: Y, 225: X}                    # Left Ctrl, left Alt, Space, left Shift


class Switch:
    def __init__(self):
        self.down, self.next = False, []
        self.since, self.waiting = None, False                  # Confirmed at this time of the target, or not yet

    def set(self, down):
        if (self.next or [self.down])[-1] != down:
            self.next.append(down)
            del self.next[3:-1]                                 # Hammering on a key must not go on for minutes
            if len(self.next) > 1 and self.next[-1] == self.next[-2]:
                del self.next[-1]

    def step(self, milliseconds, press):
        """Takes the next change if the last one has lasted. True if it did"""
        if not self.next or self.waiting:
            return False
        if self.since is not None and milliseconds - self.since < (press if self.down else LEAST):
            return False
        self.down, self.waiting = self.next.pop(0), True
        return True

    def heard(self, milliseconds):
        if self.waiting:
            self.since, self.waiting = milliseconds, False


class Hands:
    def __init__(self, as_gamepad):
        self.as_gamepad = as_gamepad
        self.switches = {}                                      # ("key", number), ("button", bit) or ("pad", bit)
        self.place = {"mouse_x": 0, "mouse_y": 0, "mouse_wheel": 0}
        self.sticks = dict.fromkeys(("pad_lx", "pad_ly", "pad_rx", "pad_ry", "pad_lt", "pad_rt"), 0)
        self.changed = False

    def take(self, event, *values):
        """An event of the window"""
        if event == "key":
            number, down = values
            kind = ("key", number)
            if self.as_gamepad:
                if number not in AS_GAMEPAD:
                    return
                kind = ("pad", AS_GAMEPAD[number])
            self.switches.setdefault(kind, Switch()).set(down)
        elif event in ("pad", "button"):
            self.switches.setdefault((event, values[0]), Switch()).set(values[1])
        elif event == "stick":
            self.sticks[values[0]] = values[1]
            self.changed = True
        elif event == "move":
            for name, way, size in zip(self.place, values, (1 << 16, 1 << 16, 1 << 8)):
                self.place[name] = (self.place[name] + way) % size
            self.changed = True
        elif event == "away":                                   # The window lost the keyboard: nobody will tell us of a release
            for switch in self.switches.values():
                switch.set(False)

    def heard(self, milliseconds):
        """The target has confirmed the newest state"""
        for switch in self.switches.values():
            switch.heard(milliseconds)

    def busy(self):
        """A change is on its way, or waits for its turn"""
        return any(switch.waiting or switch.next for switch in self.switches.values())

    def step(self, milliseconds):
        """True if the target has to hear something new"""
        changed = [s.step(milliseconds, ARROWS if self.as_gamepad and what == "pad" and number <= UP else LEAST)
                   for (what, number), s in self.switches.items()]
        new, self.changed = self.changed or any(changed), False
        return new

    def state(self):
        """For the hello"""
        down = [kind for kind, switch in self.switches.items() if switch.down]
        keys = [n for what, n in down if what == "key"]
        others = ([n for n in keys if n < 224] + [0]*6)[:6]
        pad = sum(1 << n for what, n in down if what == "pad")
        return {"modifiers": sum(1 << n - 224 for n in keys if 224 <= n < 232), **{f"key{i + 1}": k for i, k in enumerate(others)},
                "mouse_buttons": sum(1 << n for what, n in down if what == "button"), **self.place,
                "pad_dpad": pad & 15, "pad_buttons": pad >> 4, **{name: value & 0xff for name, value in self.sticks.items()}}
