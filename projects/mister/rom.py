# SPDX-License-Identifier: GPL-3.0-or-later
"""boot.rom for a core, from your own ROM zips in build/mister-roms and the list of parts that comes with the core."""
import hashlib
import sys
import zipfile
import zlib
from pathlib import Path
from xml.etree import ElementTree

ZIPS = Path(__file__).resolve().parents[2]/"build/mister-roms"


def parts_of(choice, source):
    """Checksums in the order of the core's memory, and the MD5 of the whole if MiSTer knows it"""
    if "parts" in choice:
        return choice["parts"], None
    tree = ElementTree.parse(source/choice["mra"])
    rom = next(r for r in tree.iter("rom") if r.get("index") == "0" and len(r))
    return [part.get("crc").lower() for part in rom], rom.get("md5")


def make(plan, source):
    """The path of boot.rom, or None if no set of ROMs is complete"""
    pieces = {}
    for file in sorted(ZIPS.glob("*.zip")) if ZIPS.is_dir() else []:
        try:
            with zipfile.ZipFile(file) as z:
                for info in z.infolist():
                    if info.file_size <= 1 << 20:
                        data = z.read(info)
                        pieces[f"{zlib.crc32(data):08x}"] = data
        except (zipfile.BadZipFile, NotImplementedError, RuntimeError) as error:
            print(f"{file.name} cannot be read: {error}")
    for choice in plan["rom"]:
        parts, md5 = parts_of(choice, source)
        missing = [p for p in parts if p not in pieces]
        if missing:
            if pieces and len(set(missing)) < len(set(parts)):
                print(f"{choice['title']}: {len(set(missing))} of {len(set(parts))} parts are missing")
            continue
        rom = b"".join(pieces[p] for p in parts)
        if md5 and hashlib.md5(rom).hexdigest() != md5:
            sys.exit(f"STOPPED: {choice['title']} is complete, but not what MiSTer expects")
        folder = ZIPS/plan["load"]["name"]
        folder.mkdir(exist_ok=True)
        (folder/"boot.rom").write_bytes(rom)
        print(f"{choice['title']}: complete, {len(rom)} bytes")
        return folder/"boot.rom"
    return None
