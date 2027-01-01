# SPDX-License-Identifier: GPL-3.0-or-later
"""What goes over the network, written once. The hardware, the relay and the viewer all use this file. Plain Python.

Each packet is a list of (name, bytes), sent in this order, the highest byte of a number first. Always a multiple of 4
bytes, the hardware works with 32 bits at a time.
"""
PORT = 4175                 # UDP. The target listens here
MAGIC = 0x504c5649          # "PLVI"
VERSION = 2
HELLO, STATUS, BYE = 0, 1, 2        # kind

# Viewer to target, several times a second. Without them the target stops its video after a second. BYE stops it at once
START = [("magic", 4), ("version", 1), ("kind", 1), ("number", 2)]
HELLO_FIELDS = START + [
    ("every", 1),           # Video wanted: 0 none, 1 every picture, 2 every second one, up to 15
    ("spare", 3)]

# Target to viewer, one for each hello and with its number
STATUS_FIELDS = START + [
    ("address", 4),         # The target's own
    ("milliseconds", 4),    # Since its start, in its own time. A simulation is slower than the clock on the wall
    ("hellos", 4),          # How many it has answered, with this one
    ("pictures", 4),        # How many it has captured
    ("dropped", 4),         # Packets with video that it had to leave out
    ("busy", 1),            # 1: another computer is watching
    ("turn", 1),            # Quarter turns to the right that make the picture upright. Turning is the viewer's job
    ("spare", 2),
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


def hello(number, every=0, kind=HELLO):
    return pack(HELLO_FIELDS, magic=MAGIC, version=VERSION, kind=kind, number=number & 0xffff, every=every, spare=0)


def status(data):
    """None if this is not such a packet"""
    values = split(STATUS_FIELDS, data)
    if len(data) != size(STATUS_FIELDS) or (values["magic"], values["version"], values["kind"]) != (MAGIC, VERSION, STATUS):
        return None
    values["address"] = ".".join(str(b) for b in values["address"].to_bytes(4, "big"))
    values["name"] = values["name"].to_bytes(16, "big").rstrip(b"\0").decode("ascii", "replace")
    return values
