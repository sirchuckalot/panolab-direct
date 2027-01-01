# SPDX-License-Identifier: GPL-3.0-or-later
"""The viewer's keyboard, mouse and gamepad as reports, the way usb_hid_host gives them. Real USB devices keep working.

`usb` takes the outputs of usb_hid_host, `hid` goes to MiSTeward. All names are the ones of usb_hid_host. Both belong to
its clock. The viewer counts as one more device, in the last of the four slots.
"""
from migen import Cat, If, Mux, Record, Signal

from litex.gen import LiteXModule
from litex.soc.interconnect import stream

HID = [("dev_type", 3), ("dev_idx", 2),
       ("kbd_report", 1), ("kbd_modifiers", 8), *((f"kbd_key{i}", 8) for i in range(1, 7)),
       ("mouse_report", 1), ("mouse_btn", 8), ("mouse_dx", 12), ("mouse_dy", 12), ("mouse_wheel", 8),
       ("pad_report", 1), ("pad_dpad", 4), ("pad_btns", 12), *((f"pad_{n}", 8) for n in ("lx", "ly", "rx", "ry", "lt", "rt"))]
SLOT = 3
KEYBOARD, MOUSE, GAMEPAD = 1, 2, 4          # dev_type. 4 is an Xbox gamepad, whose sticks count upwards
FARTHEST = 2047                             # In one report of the mouse


class Input(LiteXModule):
    def __init__(self, session, cd="sys"):
        self.usb, self.hid = usb, hid = Record(HID), Record(HID)
        self.reported = Signal()            # One clock for each report of the viewer

        # # #

        want, active = session.field, session.active
        reports = stream.Endpoint([("type", 3), ("data", 64)])

        # Without a viewer everything is released. Only what has changed becomes a report
        def held(signal):
            return Mux(active, signal, 0)
        keyboard, was_keyboard = Signal(56), Signal(56)
        gamepad, was_gamepad = Signal(64), Signal(64)
        buttons, was_buttons = Signal(8), Signal(8)
        self.comb += [
            keyboard.eq(held(Cat(want("modifiers"), *(want(f"key{i}") for i in range(1, 7))))),
            gamepad.eq(held(Cat(want("pad_dpad")[:4], want("pad_buttons")[:12],
                                *(want("pad_" + n) for n in ("lx", "ly", "rx", "ry", "lt", "rt"))))),
            buttons.eq(held(want("mouse_buttons")))]

        # The viewer sends where its mouse is, not how far it went. So nothing is lost with a packet
        steps = {}
        for name, bits, most in (("mouse_x", 16, FARTHEST), ("mouse_y", 16, FARTHEST), ("mouse_wheel", 8, 127)):
            here, way, step = Signal(bits), Signal((bits, True)), Signal((bits, True))
            self.comb += [
                way.eq(want(name) - here),
                step.eq(way), If(way > most, step.eq(most)).Elif(way < -most, step.eq(-most))]
            self.sync += If(session.begin, here.eq(want(name))).Elif(self.reported & (reports.type == MOUSE), here.eq(here + step))
            steps[name] = (way, step)
        moved = active & ~session.begin & ((steps["mouse_x"][0] != 0) | (steps["mouse_y"][0] != 0) | (steps["mouse_wheel"][0] != 0))
        self.comb += [
            self.reported.eq(reports.valid & reports.ready),
            If(keyboard != was_keyboard,
                reports.valid.eq(1), reports.type.eq(KEYBOARD), reports.data.eq(keyboard)
            ).Elif((buttons != was_buttons) | moved,
                reports.valid.eq(1), reports.type.eq(MOUSE),
                reports.data.eq(Cat(buttons, *(Mux(moved, steps[n][1][:size], 0) for n, size in
                                               (("mouse_x", 12), ("mouse_y", 12), ("mouse_wheel", 8)))))
            ).Elif(gamepad != was_gamepad,
                reports.valid.eq(1), reports.type.eq(GAMEPAD), reports.data.eq(gamepad))]
        self.sync += If(self.reported,
            If(reports.type == KEYBOARD, was_keyboard.eq(keyboard)),
            If(reports.type == MOUSE, was_buttons.eq(buttons)),
            If(reports.type == GAMEPAD, was_gamepad.eq(gamepad)))

        # A report goes in where the USB core is silent
        self.cdc = cdc = stream.ClockDomainCrossing(reports.description, cd_from="sys", cd_to=cd, depth=8)
        ours, busy = cdc.source, Signal()
        parts = {KEYBOARD: ["kbd_modifiers", *(f"kbd_key{i}" for i in range(1, 7))],
                 MOUSE: ["mouse_btn", "mouse_dx", "mouse_dy", "mouse_wheel"],
                 GAMEPAD: ["pad_dpad", "pad_btns", *(f"pad_{n}" for n in ("lx", "ly", "rx", "ry", "lt", "rt"))]}
        self.comb += [
            reports.connect(cdc.sink),
            busy.eq(usb.kbd_report | usb.mouse_report | usb.pad_report),
            ours.ready.eq(~busy),
            hid.eq(usb),
            If(ours.valid & ~busy,
                hid.dev_type.eq(ours.type), hid.dev_idx.eq(SLOT),
                hid.kbd_report.eq(ours.type == KEYBOARD), hid.mouse_report.eq(ours.type == MOUSE), hid.pad_report.eq(ours.type == GAMEPAD),
                *(Cat(*(getattr(hid, n) for n in names)).eq(ours.data) for names in parts.values()))]

