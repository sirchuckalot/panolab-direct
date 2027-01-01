# SPDX-License-Identifier: GPL-3.0-or-later
"""What goes over the network, written once. The hardware, the relay and the viewer all use this file. Plain Python.

Each packet is a list of (name, bytes), sent in this order, the highest byte of a number first. Always a multiple of 4
bytes, the hardware works with 32 bits at a time.
"""
PORT = 4175                 # UDP. The target listens here
MAGIC = 0x504c5649          # "PLVI"
VERSION = 3
HELLO, STATUS, BYE = 0, 1, 2        # kind

# Viewer to target, several times a second and at once when something changes. It always holds the state of everything, so
# a lost packet does no harm. When they stop, the target releases all keys and stops its video after a second. BYE does it
# at once
START = [("magic", 4), ("version", 1), ("kind", 1), ("number", 2)]
HELLO_FIELDS = START + [
    ("every", 1),           # Video wanted: 0 none, 1 every picture, 2 every second one, up to 15
    ("modifiers", 1),       # Keyboard as in a USB report: bits for the keys like Shift, and up to six other keys
    *((f"key{i}", 1) for i in range(1, 7)),
    ("mouse_buttons", 1),   # Bits: left, right, middle
    ("mouse_wheel", 1),     # How far it has gone so far, over the end and on from 0. The same for x and y
    ("pad_dpad", 1),        # Bits: right, left, down, up
    ("spare", 1),
    ("mouse_x", 2), ("mouse_y", 2),
    ("pad_buttons", 2),     # Bits as in usb_hid_host: extra, A, B, X, Y, LB, RB, Select, Start, Guide, L3, R3
    *((f"pad_{n}", 1) for n in ("lx", "ly", "rx", "ry", "lt", "rt"))]       # Sticks -127 to 127, up is positive. Triggers 0 to 255
CONTROLS = [name for name, _ in HELLO_FIELDS[len(START) + 1:]]

# Target to viewer, one for each hello and with its number
STATUS_FIELDS = START + [
    ("address", 4),         # The target's own
    ("milliseconds", 4),    # Since its start, in its own time. A simulation is slower than the clock on the wall
    ("hellos", 4),          # How many it has answered, with this one
    ("pictures", 4),        # How many it has captured
    ("dropped", 4),         # Packets with video that it had to leave out
    ("busy", 1),            # 1: another computer is watching
    ("turn", 1),            # Quarter turns to the right that make the picture upright. Turning is the viewer's job
    ("keys", 1),            # 1: the core has no keyboard, so some keys should work as a gamepad
    ("spare", 1),
    ("name", 16)]           # Text, filled up with zeros

# Video, target to viewer: RTP (RFC 3550) with the payload of RFC 4175, one line or a piece of one in each packet
RTP_FIELDS = [
    ("flags", 1),           # 0x80: RTP version 2
    ("type", 1),            # LINE or END. The highest bit marks the last piece of a picture
    ("sequence", 2),
    ("stamp", 4),           # When the picture began, in 1/90000 s of the target's time. All its packets have the same one
    ("source", 4),
    ("sequence_high", 2),
    ("length", 2),          # Bytes of the piece. Zeros may follow, up to a multiple of 4
    ("line", 2),            # From 0
    ("offset", 2)]          # First dot of the piece
LINE, END = 96, 97          # LINE: dots, 3 bytes each, red green blue
DOTS = 320                  # At most in one packet, a multiple of 4. So a packet also fits through a tunnel
# Ours: END follows the last line. With it a picture is complete, and the viewer can prove it
END_FIELDS = [
    ("check", 4),           # CRC-32 of all dots, as zlib.crc32 calculates it
    ("width", 2), ("height", 2)]


def size(fields):
    return sum(count for _, count in fields)


def pack(fields, **values):
    return b"".join(values[name].to_bytes(count, "big") for name, count in fields)


def split(fields, data):
    values, at = {}, 0
    for name, count in fields:
        values[name] = int.from_bytes(data[at:at + count], "big")
        at += count
    return values


def hello(number, every=0, kind=HELLO, controls={}):
    return pack(HELLO_FIELDS, magic=MAGIC, version=VERSION, kind=kind, number=number & 0xffff, every=every,
                **{**dict.fromkeys(CONTROLS, 0), **controls})


def status(data):
    """None if this is not such a packet"""
    values = split(STATUS_FIELDS, data)
    if len(data) != size(STATUS_FIELDS) or (values["magic"], values["version"], values["kind"]) != (MAGIC, VERSION, STATUS):
        return None
    values["address"] = ".".join(str(b) for b in values["address"].to_bytes(4, "big"))
    values["name"] = values["name"].to_bytes(16, "big").rstrip(b"\0").decode("ascii", "replace")
    return values
