# This file is part of MiSTeward.
# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds the service core and simulates it between a USB drive and MiSTer's hps_io: python3 sim/run.py

It lists the drive, loads games/TESTCORE/boot.rom into the core and passes on keys, mouse and gamepads. FAT32 and exFAT, cores with 8 and 16 bits.
--short does FAT32 with 8 bits only."""
import re
import subprocess
import sys
from itertools import zip_longest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import image
from misteward.gen import generate


# What hid_model.sv does, as the core has to see it. Bits of a player: Coin, Start 1P, none, Fire 2, Fire 1, up, down, left, right
LOADING = """[core: key 01c down]
[core: mouse buttons 00000000, x 15, y 9, wheel 0, too far 00]
[core: mouse buttons 00000001, x 0, y 0, wheel 0, too far 00]
[core: mouse buttons 00000000, x 0, y 0, wheel 0, too far 00]
Gamepad in USB slot 2 is player 1
[core: player 1 000000010001]
[core: player 1 000000000000]
[core: key 01c up]""".splitlines()
PLAY = """[core: key 012 down]
[core: key 032 down]
[core: key 032 up]
[core: key 012 up]
[core: key 174 down]
[core: key 015 down]
[core: key 174 up]
[core: key 015 up]
[core: key 17c down]
[core: key 17c up]
[core: key 177 down]
[core: mouse buttons 00001010, x 255, y -255, wheel -2, too far 11]
[core: mouse buttons 00000000, x -3, y 4, wheel 1, too far 00]
[core: player 1 000000001010]
[core: player 1 000010100000]
[core: player 1 000000000000]
Gamepad in USB slot 0 is player 2
[core: player 2 000000001000]
[core: player 2 000100010000]
[core: player 2 000000000000]""".splitlines()
INPUT = LOADING + PLAY + ["[core: key 076 down]", "[core: key 076 up]"]
INPUT += [line for line in LOADING + PLAY if not line.startswith("Gamepad")]


def main():
    short = "--short" in sys.argv[1:]
    out = HERE.parent/"build"/"sim"
    out.mkdir(parents=True, exist_ok=True)
    print("Building the service core and its firmware", flush=True)
    size = generate(out, int(62.5e6))
    print(f"Firmware: {size} of 32768 bytes", flush=True)
    (out/"boot.rom").write_bytes(image.ROM)
    bad = []
    for wide in (0,) if short else (0, 1):
        print(f"Building the simulation, core with {16 if wide else 8} bits", flush=True)
        log = out/"build.log"
        with log.open("w") as f:
            built = subprocess.run(["verilator", "--binary", "--timing", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-PROCASSWIRE", "-Wno-BLKANDNBLK", "-j", "0",
                                    "--top-module", "tb", f"-GWIDE={wide}", "--Mdir", f"obj{wide}", "-CFLAGS", "-O2",
                                    *(str(p) for p in sorted(out.glob("*.v"))),
                                    *(str(HERE/name) for name in ("mister/hps_io.sv", "hid_model.sv", "core_model.sv", "drive_model.v", "tb.sv"))],
                                   cwd=out, stdout=f, stderr=f)
        if built.returncode:
            raise SystemExit(f"The simulation does not build. See {log}")
        for name in ("FAT32",) if short else image.DRIVES:
            if not run(out, name, wide):
                bad.append(f"{name} with {16 if wide else 8} bits")
    if bad:
        raise SystemExit("\nMISTEWARD SIMULATION FAILED: " + ", ".join(bad))
    print("\nMISTEWARD SIMULATION OK: files listed, and boot.rom loaded into MiSTer's hps_io, with the switches,\n"
          "while the core is in reset. Every byte checked. "
          "Keyboard, mouse and two gamepads arrive, and wait while the file is loading")


def run(out, name, wide):
    make, files, text = image.DRIVES[name]
    drive = out/f"{name}.img"
    make(drive)
    print(f"\n===== {name} drive, core with {16 if wide else 8} bits. This is what the service core prints:", flush=True)
    sim = subprocess.Popen([f"obj{wide}/Vtb", f"+image={drive}", f"+sectors={drive.stat().st_size//512}", f"+rom={out/'boot.rom'}",
                            f"+switches={image.SWITCHES.hex()}"], cwd=out, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    seen, last, again = b"\n", None, 0
    for line in sim.stdout:                                             # Live. The same line over and over: twice is enough
        line = line.replace(b"\r", b"")
        seen += line
        again = again + 1 if line == last else 0
        last = line
        if again < 2:
            print(line.decode("ascii", "replace"), end="", flush=True)
    sim.wait()
    drive.unlink()
    want = {f"File system: {name}": 3, "    <folder>  games": 3, f"{len(files) + 1} entries": 3,
            f"Loading games/TESTCORE/boot.rom, {len(image.ROM)} bytes": 2, f"[core: {len(image.ROM)} bytes, all right]": 2,
            f"Loading games/TESTCORE/switches.dip, {len(image.SWITCHES)} bytes": 2, f"[core: {len(image.SWITCHES)} bytes, all right]": 2,
            "[core: reset]": 2, "[core: runs]": 2,
            "CORE READY": 2, "No MiSTer core": 1}
    want.update({f"{size:12}  {file}": 3 for file, size in files})
    missing = [w for w, times in want.items() if seen.count(b"\n" + w.encode() + b"\n") != times]
    if seen.count(b"core: TESTCORE;;F1,ROM,Load a file;O1,Aspect ratio,4:3,16:9;R0,Reset;J1,Fire 1,Fire 2,-,Start 1P,Coin;"
                  b"jn,A,B,Start,Select|P;V,v261231\nButtons: Fire 1=A Fire 2=B Start 1P=Start Coin=Select\n") != 2:
        missing.append("the menu text")
    if seen.count(b"says:\n" + text + b"LIST DONE\n") != 3:
        missing.append("the contents of misteward.txt")
    lines = seen.decode("ascii", "replace").splitlines()
    came = [line for line in lines if line.startswith("[core: ") and not re.search("all right|reset|runs", line) or line.startswith("Gamepad")]
    if came != INPUT:
        missing.append("keys, mouse and gamepads")
        print(f"{'WANTED':52}CAME")
        for a, b in zip_longest(INPUT, came, fillvalue=""):
            print(f"{a:52}{b}{'' if a == b else '   <--'}")
    if missing:
        print("MISSING OR WRONG:", ", ".join(missing))
    return not missing and not sim.returncode


if __name__ == "__main__":
    main()
