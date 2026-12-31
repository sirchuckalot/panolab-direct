# SPDX-License-Identifier: GPL-3.0-or-later
"""A USB drive as a file, FAT32, with folders. The format is the one of MiSTeward's own test, sim/image.py"""
import struct

SECTOR = 512


def make(path, files, image):
    """files: {"games/A.PACMAN/boot.rom": bytes}. image: MiSTeward's module"""
    start, reserved, fat_sectors = image.START, image.RESERVED, image.FAT_SECTORS
    data = start + reserved + 2*fat_sectors
    total = reserved + 2*fat_sectors + image.CLUSTERS
    tree = {}
    for name, content in files.items():
        *folders, last = name.split("/")
        at = tree
        for folder in folders:
            at = at.setdefault(folder, {})
        at[last] = content
    fat, free, number = {0: 0x0ffffff8, 1: 0x0fffffff}, 3, 0

    with open(path, "wb") as f:
        f.truncate((start + total)*SECTOR)

        def put(sector, content):
            f.seek(sector*SECTOR)
            f.write(content)

        def store(content, first=None):
            nonlocal free
            count = max(1, (len(content) + SECTOR - 1)//SECTOR)
            chain = list(range(free, free + count)) if first is None else [first, *range(free, free + count - 1)]
            free = max(free, max(chain) + 1)
            for i, c in enumerate(chain):
                put(data + c - 2, content[i*SECTOR:(i + 1)*SECTOR])
            for a, b in zip(chain, chain[1:] + [0x0fffffff]):
                fat[a] = b
            return chain[0]

        def folder(tree, own, parent):
            nonlocal number, free
            out = b""
            if own != 2:
                for name, cluster in ((b".          ", own), (b"..         ", 0 if parent == 2 else parent)):
                    out += name + b"\x10" + bytes(8) + struct.pack("<HHHHI", cluster >> 16, 0, 0x5d9e, cluster & 65535, 0)
            for name, item in tree.items():
                number += 1
                if isinstance(item, dict):
                    cluster, free = free, free + 1
                    out += image.entry(name, number, 16, cluster, 0)
                    folder(item, cluster, own)
                else:
                    out += image.entry(name, number, 32, store(item), len(item))
            store(out, own)

        put(0, bytes(446) + struct.pack("<B3sB3sII", 0, b"\xfe\xff\xff", 12, b"\xfe\xff\xff", start, total) + bytes(48) + b"\x55\xaa")
        boot = (b"\xeb\x58\x90MSWIN4.1" + struct.pack("<HBHBHHBHHHII", SECTOR, 1, reserved, 2, 0, 0, 0xf8, 0, 63, 255, start, total)
                + struct.pack("<IHHIHH", fat_sectors, 0, 0, 2, 1, 6) + bytes(12) + b"\x80\0\x29" + b"1234" + b"MISTEWARD  FAT32   ")
        put(start, boot.ljust(510, b"\0") + b"\x55\xaa")
        folder(tree, 2, 2)
        table = bytearray(fat_sectors*SECTOR)
        for c, v in fat.items():
            struct.pack_into("<I", table, c*4, v)
        put(start + reserved, table)
        put(start + reserved + fat_sectors, table)
    return path.stat().st_size//SECTOR
