# SPDX-License-Identifier: GPL-3.0-or-later
"""What goes over the network, written once. The hardware, the relay and the viewer all use this file. Plain Python.

Each packet is a list of (name, bytes), sent in this order, the highest byte of a number first. Always a multiple of 4
bytes, the hardware works with 32 bits at a time.
"""
PORT = 4175                 # UDP. The target listens here
MAGIC = 0x504c5649          # "PLVI"
VERSION = 1
HELLO, STATUS = 0, 1        # kind

# Viewer to target, several times a second
HELLO_FIELDS = [("magic", 4), ("version", 1), ("kind", 1), ("number", 2)]

# Target to viewer, one for each hello and with its number
STATUS_FIELDS = HELLO_FIELDS + [
    ("address", 4),         # The target's own
    ("milliseconds", 4),    # Since its start, in its own time. A simulation is slower than the clock on the wall
    ("hellos", 4),          # How many it has answered, with this one
    ("name", 16)]           # Text, filled up with zeros


def size(fields):
    return sum(count for _, count in fields)


def pack(fields, **values):
    return b"".join(values[name].to_bytes(count, "big") for name, count in fields)


def unpack(fields, data):
    """None if this is not such a packet"""
    if len(data) != size(fields):
        return None
    values, at = {}, 0
    for name, count in fields:
        values[name] = int.from_bytes(data[at:at + count], "big")
        at += count
    return values if values["magic"] == MAGIC and values["version"] == VERSION else None


def hello(number):
    return pack(HELLO_FIELDS, magic=MAGIC, version=VERSION, kind=HELLO, number=number & 0xffff)


def status(data):
    values = unpack(STATUS_FIELDS, data)
    if not values or values["kind"] != STATUS:
        return None
    values["address"] = ".".join(str(b) for b in values["address"].to_bytes(4, "big"))
    values["name"] = values["name"].to_bytes(16, "big").rstrip(b"\0").decode("ascii", "replace")
    return values
