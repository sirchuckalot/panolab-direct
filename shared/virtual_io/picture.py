# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts the packets of the target's video together to whole pictures, and proves them with the target's checksum"""
import zlib
from collections import namedtuple

from packets import END, END_FIELDS, LINE, RTP_FIELDS, size, split

HEADER = size(RTP_FIELDS)
# dots: 3 bytes each. complete: every dot arrived. right: complete, and the checksum agrees. lines_lost: lines with a gap
Picture = namedtuple("Picture", "width height dots complete right lines_lost")


def is_video(packet):
    return packet[0] == 0x80 and packet[1] & 0x7f in (LINE, END)


def stamp(packet):
    """The same for all packets of a picture"""
    return packet[4:8]


class Assembler:
    def __init__(self):
        self.stamp, self.pieces = None, []
        self.canvas, self.shape = bytearray(), None

    def add(self, packet):
        """Returns a Picture when one has ended, otherwise None. Dots that got lost stay as they were in the picture before"""
        part = split(RTP_FIELDS, packet)
        kind, done = part["type"] & 0x7f, None
        if part["stamp"] != self.stamp:
            if self.pieces and self.shape:          # Its END got lost
                done = self.finish(*self.shape, None)
            self.stamp, self.pieces = part["stamp"], []
        content = packet[HEADER:HEADER + part["length"]]
        if kind == LINE:
            self.pieces.append((part["line"], part["offset"], content))
        else:
            end = split(END_FIELDS, content)
            done = self.finish(end["width"], end["height"], end["check"])
        return done

    def finish(self, width, height, check):
        if self.shape != (width, height):
            self.shape, self.canvas = (width, height), bytearray(3*width*height)
        row = 3*width
        got = [0]*height
        for line, offset, content in self.pieces:
            if line < height and 3*offset + len(content) <= row:
                at = line*row + 3*offset
                self.canvas[at:at + len(content)] = content
                got[line] += len(content)
        self.pieces = []
        lost = sum(1 for count in got if count != row)
        complete = not lost and check is not None
        return Picture(width, height, self.canvas, complete, complete and zlib.crc32(self.canvas) == check, lost)
