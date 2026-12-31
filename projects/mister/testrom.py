# SPDX-License-Identifier: GPL-3.0-or-later
"""A small program of our own for Pac-Man's machine, for a look without the game: text, a counter, and the inputs."""
LETTERS = {
    "A": "0E 11 11 1F 11 11 11", "C": "0E 11 10 10 10 11 0E", "E": "1F 10 10 1E 10 10 1F", "I": "0E 04 04 04 04 04 0E",
    "M": "11 1B 15 15 11 11 11", "N": "11 19 15 13 11 11 11", "O": "0E 11 11 11 11 11 0E", "P": "1E 11 11 1E 10 10 10",
    "R": "1E 11 11 1E 14 12 11", "S": "0F 10 10 0E 01 01 1E", "T": "1F 04 04 04 04 04 04", "U": "11 11 11 11 11 11 0E",
    "0": "0E 11 13 15 19 11 0E", "1": "04 0C 04 04 04 04 0E", "2": "0E 11 01 06 08 10 1F", "3": "1F 02 04 02 01 11 0E",
    "4": "02 06 0A 12 1F 02 02", "5": "1F 10 1E 01 01 11 0E", "6": "06 08 10 1E 11 11 0E", "7": "1F 01 02 04 08 08 08",
    "8": "0E 11 11 0E 11 11 0E", "9": "0E 11 11 0F 01 02 0C"}


def place(column, row):
    """Where a letter of the upright picture lies: 28 columns, 36 rows, without the two at the top and at the bottom"""
    return 0x4040 + (27 - column)*32 + row - 2


def tile(rows):
    """8x8 dots, upright, as Pac-Man's chip keeps them: on its side, two bits per dot. All dots get color 3"""
    out = bytearray(16)
    for up_y, row in enumerate(rows):
        for up_x in range(8):
            if row >> (7 - up_x) & 1:
                x, y = up_y, 7 - up_x
                out[y + (8 if x < 4 else 0)] |= 0x11 << (3 - x % 4)
    return bytes(out)


def program():
    text = b""
    for column, row, words, color in ((7, 8, "MISTER CORE", 1), (6, 10, "TEST PICTURE", 2), (10, 22, "INPUT", 4)):
        for i, letter in enumerate(words):
            if letter != " ":
                text += place(column + i, row).to_bytes(2, "little") + bytes([ord(letter), color])
    text += bytes(2)

    def ld(address):                            # LD (address),A
        return b"\x32" + address.to_bytes(2, "little")
    digit = b"\xe6\x0f\xc6\x30"                 # AND 15, ADD '0'
    number = b"".join(byte + turn + digit + ld(place(12 + i, 15)) for i, (byte, turn) in enumerate(
        ((b"\x78", b"\x0f"*4), (b"\x78", b""), (b"\x79", b"\x0f"*4), (b"\x79", b""))))
    loop = (ld(0x50c0)                          # Watchdog
            + b"\x79\xc6\x01\x27\x4f\x78\xce\x00\x27\x47" + number              # BC counts in decimal
            + b"\xc5\x3a\x00\x50\x4f\x06\x08\x21" + place(10, 24).to_bytes(2, "little") + b"\x11\xe0\xff"
            + b"\xcb\x01\x3e\x30\xce\x00\x77\x19\x10\xf6\xc1"                   # Port 0, bit 7 first
            + b"\x11\x00\x06\x1b\x7a\xb3\x20\xfb")                              # Waits about one picture
    begin = (b"\xf3\x31\xc0\x4f"
             + b"\x21\x00\x40\x11\x01\x40\x01\xff\x03\x36\x20\xed\xb0"          # Blanks
             + b"\x21\x00\x44\x11\x01\x44\x01\xff\x03\x36\x03\xed\xb0")         # Color 3 everywhere
    copy = b"\x5e\x23\x56\x23\x7a\xb7\x28\x0c\x7e\x23\x12\x7a\xc6\x04\x57\x7e\x23\x12\x18\xec"
    at = len(begin) + 3 + len(copy) + 3
    start = begin + b"\x21" + (at + len(loop) + 3).to_bytes(2, "little") + copy + b"\x01\x00\x00"
    assert len(start) == at
    return start + loop + b"\xc3" + at.to_bytes(2, "little") + text


def make(path):
    code = program().ljust(0x4000, b"\0")
    tiles = bytearray(0x1000)
    for letter, rows in LETTERS.items():
        tiles[ord(letter)*16:ord(letter)*16 + 16] = tile([int(r, 16) << 1 for r in rows.split()] + [0])
    palette = bytes([0x00, 0xf6, 0x3f, 0x07, 0xf8, 0x38]).ljust(32, b"\0")
    lookup = bytes(n >> 2 if n & 3 == 3 and n < 24 else 0 for n in range(256))
    path.write_bytes(code*2 + bytes(tiles) + bytes(0x4000) + bytes(256) + lookup + bytes(256) + palette)
    return path
