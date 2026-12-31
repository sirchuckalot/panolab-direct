# This file is part of MiSTeward.
# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds the service core and lets it list a USB drive in simulation: python3 sim/run.py"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import image
from misteward.gen import generate


def main():
    out = HERE.parent/"build"/"sim"
    log = out/"build.log"
    out.mkdir(parents=True, exist_ok=True)
    print("Building the service core and its firmware", flush=True)
    size = generate(out, int(62.5e6))
    print(f"Firmware: {size} of 32768 bytes", flush=True)
    print("Building the simulation", flush=True)
    with log.open("w") as f:
        built = subprocess.run(["verilator", "--binary", "--timing", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-j", "0",
                                "--top-module", "tb", "--Mdir", "obj",
                                "-CFLAGS", "-O2", *(str(p) for p in sorted(out.glob("*.v"))), str(HERE/"tb.v"), str(HERE/"drive_model.v")],
                               cwd=out, stdout=f, stderr=f)
    if built.returncode:
        raise SystemExit(f"The simulation does not build. See {log}")
    bad = [name for name in image.DRIVES if not run(out, name)]
    if bad:
        raise SystemExit("\nMISTEWARD SIMULATION FAILED: " + ", ".join(bad))
    print("\nMISTEWARD SIMULATION OK: FAT32 and exFAT, every name, every size and the file's contents, before and after a replug")


def run(out, name):
    make, files, text = image.DRIVES[name]
    drive = out/f"{name}.img"
    make(drive)
    print(f"\n===== {name} drive. This is what the service core prints:", flush=True)
    sim = subprocess.run(["obj/Vtb", f"+image={drive}", f"+sectors={drive.stat().st_size//512}"], cwd=out, stdout=subprocess.PIPE)
    seen = sim.stdout.replace(b"\r", b"")
    shown = seen.decode("ascii", "replace").splitlines()
    for i, line in enumerate(shown):
        if i < 2 or line != shown[i - 1] or line != shown[i - 2]:     # The same line over and over: twice is enough
            print(line)
    drive.unlink()
    want = [f"File system: {name}", "    <folder>  games"] + [f"{size:12}  {file}" for file, size in files] + [f"{len(files) + 1} entries"]
    missing = [w for w in want if seen.count(b"\n" + w.encode() + b"\n") != 2]
    if seen.count(b"says:\n" + text + b"LIST DONE\n") != 2:
        missing.append("the contents of misteward.txt")
    if missing:
        print("MISSING OR WRONG:", ", ".join(missing))
    return sim.returncode == 0 and not missing

if __name__ == "__main__":
    main()
