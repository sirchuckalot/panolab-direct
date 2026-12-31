# This file is part of MiSTeward.
# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes USB drives as files, FAT32 and exFAT: partition table, long names, a folder and a file in pieces."""
import struct

START, RESERVED, FAT_SECTORS, CLUSTERS, PER = 2048, 32, 520, 66000, 1       # FAT32 needs more than 65,525 clusters
TEXT = b"Hello from the USB drive. Every byte of this came through FatFs.\n"
FILES = [("boot0.rom", 65536), ("boot1.rom", 32768), ("Pac-Man (Midway).zip", 20001), ("dos622.vhd", 700000),
         ("misteward.txt", len(TEXT)*12)]
ROM = bytes((i*7 ^ i >> 8 ^ i >> 13) & 255 for i in range(100001))       # games/TESTCORE/boot.rom, in pieces
SWITCHES = bytes([0xff, 0xff, 0xc9, 0, 1, 2, 3, 4])                       # games/TESTCORE/switches.dip


def short(n): return b"FILE%04d   " % n


def entry(name, n, attribute, cluster, size):
    """A long name and its short twin, as Windows writes them"""
    alias = short(n)
    check = 0
    for c in alias: check = ((check >> 1 | check << 7) + c) & 255
    units = [ord(c) for c in name] + [0]
    units += [0xffff]*(-len(units) % 13)
    parts = [units[i:i + 13] for i in range(0, len(units), 13)]
    out = b""
    for i in range(len(parts), 0, -1):
        p = struct.pack("<13H", *parts[i - 1])
        out += bytes([i | (64 if i == len(parts) else 0)]) + p[:10] + bytes([15, 0, check]) + p[10:22] + b"\0\0" + p[22:]
    return out + alias + bytes([attribute]) + bytes(8) + struct.pack("<HHHHI", cluster >> 16, 0, 0x5d9e, cluster & 65535, size)


def fat32(path):
    total = RESERVED + 2*FAT_SECTORS + CLUSTERS*PER
    fat = {0: 0x0ffffff8, 1: 0x0fffffff, 3: 0x0fffffff}
    data, root = START + RESERVED + 2*FAT_SECTORS, b""
    with open(path, "wb") as f:
        f.truncate((START + total)*512)
        def put(sector, content): f.seek(sector*512); f.write(content)
        put(0, bytes(446) + struct.pack("<B3sB3sII", 0, b"\xfe\xff\xff", 12, b"\xfe\xff\xff", START, total) + bytes(48) + b"\x55\xaa")
        boot = (b"\xeb\x58\x90MSWIN4.1" + struct.pack("<HBHBHHBHHHII", 512, PER, RESERVED, 2, 0, 0, 0xf8, 0, 63, 255, START, total)
                + struct.pack("<IHHIHH", FAT_SECTORS, 0, 0, 2, 1, 6) + bytes(12) + b"\x80\0\x29" + b"1234" + b"MISTEWARD  FAT32   ")
        put(START, boot.ljust(510, b"\0") + b"\x55\xaa")
        free = 10
        root += entry("games", 0, 16, 3, 0)
        put(data + 1, b".          \x10" + bytes(8) + struct.pack("<HHHHI", 0, 0, 0x5d9e, 3, 0)
            + b"..         \x10" + bytes(8) + struct.pack("<HHHHI", 0, 0, 0x5d9e, 0, 0) + entry("TESTCORE", 20, 16, 4, 0))
        chain = [40000 + i + i//5*3 for i in range((len(ROM) + 511)//512)]
        for i, c in enumerate(chain): put(data + (c - 2)*PER, ROM[i*512:(i + 1)*512])
        for a, b in zip(chain, chain[1:] + [0x0fffffff]): fat[a] = b
        fat[4] = 0x0fffffff
        put(data + 2, b".          \x10" + bytes(8) + struct.pack("<HHHHI", 0, 0, 0x5d9e, 4, 0)
            + b"..         \x10" + bytes(8) + struct.pack("<HHHHI", 0, 0, 0x5d9e, 3, 0) + entry("boot.rom", 21, 32, chain[0], len(ROM))
            + entry("switches.dip", 22, 32, 5, len(SWITCHES)))
        fat[5] = 0x0fffffff
        put(data + 3, SWITCHES)
        for n, (name, size) in enumerate(FILES, 1):
            content = TEXT*12 if name.endswith(".txt") else bytes((i*7 + n) & 255 for i in range(size))
            chain = []
            for i in range(0, size, 512):
                chain.append(free)
                put(data + (free - 2)*PER, content[i:i + 512])
                free += 5 if name.endswith(".txt") else 1                 # The text lies in pieces
            for a, b in zip(chain, chain[1:] + [0x0fffffff]): fat[a] = b
            root += entry(name, n, 32, chain[0], size)
        clusters = [2] + [free + 1 + 3*i for i in range(len(root)//512)]    # So does the folder, if it is long
        for a, b in zip(clusters, clusters[1:] + [0x0fffffff]): fat[a] = b
        for i, c in enumerate(clusters): put(data + (c - 2)*PER, root[i*512:(i + 1)*512])
        table = bytearray(FAT_SECTORS*512)
        for c, v in fat.items(): struct.pack_into("<I", table, c*4, v)
        put(START + RESERVED, table); put(START + RESERVED + FAT_SECTORS, table)


BIG = ("win95.vhd", 5*2**30 + 1)             # Too long for FAT32. Only its size is read, never its data


def exfat(path):
    shift, clusters = 6, 2**18               # 32 KB each, 8 GB
    size, fat_sectors = 512 << shift, (clusters + 2)*4//512 + 1
    heap = 2048 + (fat_sectors + 63)//64*64
    total = heap + (clusters << shift)
    fat, used = {0: 0xfffffff8, 1: 0xffffffff}, set()
    with open(path, "wb") as f:
        f.truncate((START + total)*512)
        def put(sector, content): f.seek((START + sector)*512); f.write(content)
        def place(chain, content):
            used.update(chain)
            for i, c in enumerate(chain): put(heap + (c - 2 << shift), content[i*size:(i + 1)*size])
        def link(chain):
            for a, b in zip(chain, chain[1:] + [0xffffffff]): fat[a] = b
        def total16(data, skip=()):
            s = 0
            for i, c in enumerate(data):
                if i not in skip: s = ((s >> 1 | s << 15) + c) & 65535
            return s
        def item(name, attribute, first, length, pieces=False):
            units = name.encode("utf-16-le")
            names = [units[i:i + 30].ljust(30, b"\0") for i in range(0, len(units), 30)]
            code = total16(name.upper().encode("utf-16-le"))
            time = 0x5d9e0000
            e = bytearray(struct.pack("<BBHHHIII12x", 0x85, 1 + len(names), 0, attribute, 0, time, time, time))
            e += struct.pack("<BBBBHHQIIQ", 0xc0, 1 if pieces else 3, 0, len(name), code, 0, length, 0, first, length)
            for n in names: e += b"\xc1\0" + n
            struct.pack_into("<H", e, 2, total16(e, (2, 3)))
            return bytes(e)

        root, bitmap, upcase, folder, free = 2, 3, 5, 6, 10
        table = b"".join(struct.pack("<H", c - 32 if 97 <= c <= 122 else c) for c in range(128)) + struct.pack("<HH", 0xffff, 65536 - 128)
        check = 0
        for c in table: check = ((check >> 1 | check << 31) + c) & 0xffffffff
        listing = struct.pack("<BB18xIQ", 0x81, 0, bitmap, clusters//8) + struct.pack("<BB2xI12xIQ", 0x82, 0, check, upcase, len(table))
        listing += b"\x83\x09" + "MISTEWARD".encode("utf-16-le").ljust(30, b"\0")
        place([upcase], table); link([upcase])
        chain = [1000 + 3*i for i in range((len(ROM) + size - 1)//size)]
        place(chain, ROM); link(chain)
        place([folder], item("TESTCORE", 16, folder + 1, size)); place([folder + 1], item("boot.rom", 32, chain[0], len(ROM), True)
                                      + item("switches.dip", 32, 8, len(SWITCHES)))
        place([8], SWITCHES)
        listing += item("games", 16, folder, size)
        text = TEXT*1200                     # More than one piece of 32 KB
        for n, (name, length) in enumerate(FILES, 1):
            pieces = name.endswith(".txt")
            content = text if pieces else bytes((i*7 + n) & 255 for i in range(length))
            chain = [free + i*(5 if pieces else 1) for i in range((len(content) + size - 1)//size)]
            free = chain[-1] + 1
            place(chain, content)
            if pieces: link(chain)
            listing += item(name, 32, chain[0], len(content), pieces)
        listing += item(BIG[0], 32, 2000, BIG[1]); used.update(range(2000, 2000 + BIG[1]//size + 1))
        place([root], listing); link([root])
        chain = [bitmap]; used.update(chain); link(chain)
        bits = bytearray(clusters//8)
        for c in used: bits[(c - 2)//8] |= 1 << (c - 2)%8
        put(heap + (bitmap - 2 << shift), bits)
        for c, v in fat.items(): f.seek((START + 2048)*512 + c*4); f.write(struct.pack("<I", v))
        boot = (b"\xeb\x76\x90EXFAT   " + bytes(53) + struct.pack("<QQIIIIIIHHBBBBB", START, total, 2048, fat_sectors, heap, clusters,
                root, 0x1234, 0x100, 0, 9, shift, 1, 0x80, 100*len(used)//clusters))
        region = boot.ljust(510, b"\0") + b"\x55\xaa" + (bytes(508) + b"\0\0\x55\xaa")*8 + bytes(1024)
        check = 0
        for i, c in enumerate(region):
            if i not in (106, 107, 112): check = ((check >> 1 | check << 31) + c) & 0xffffffff
        region += struct.pack("<I", check)*128
        put(0, region); put(12, region)
        f.seek(0)
        f.write(bytes(446) + struct.pack("<B3sB3sII", 0, b"\xfe\xff\xff", 7, b"\xfe\xff\xff", START, total) + bytes(48) + b"\x55\xaa")


DRIVES = {      # What has to come out: names with sizes, and the text
    "FAT32": (fat32, FILES, TEXT*12),
    "exFAT": (exfat, [(n, len(TEXT)*1200 if n.endswith(".txt") else size) for n, size in FILES] + [BIG], TEXT*1200),
}
