# SPDX-License-Identifier: GPL-3.0-or-later
"""MiSTeward and the real USB core list the files of a USB drive, in simulation. See README.md"""
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from shared.source_registry import load_project, resolve

HERE = ROOT/"projects/misteward"
OUT = ROOT/"build/misteward-joint"


def main():
    short = "--short" in sys.argv[1:]
    paths = resolve(load_project(Path("projects/misteward/project.toml")))      # Checks every file of both snapshots
    usb, steward = paths["usb_hid_host"], paths["misteward"]
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    # MiSTeward compiles its firmware inside its own folder's Makefile, so it gets a copy
    shutil.copytree(steward, OUT/"misteward-src")
    sys.path[:0] = [str(OUT/"misteward-src"), str(OUT/"misteward-src/sim")]
    import image
    print("Building MiSTeward, the USB core's firmware and the simulation", flush=True)
    with (OUT/"build.log").open("w") as log:
        def run(*command, cwd=OUT):
            if subprocess.run([str(c) for c in command], cwd=cwd, stdout=log, stderr=log).returncode:
                raise SystemExit(f"{command[0]} failed. See {OUT/'build.log'}")
        run(sys.executable, "-B", "-m", "misteward.gen", "--output-dir", OUT, cwd=OUT/"misteward-src")
        run("make", "-s", "-C", usb, "fw", f"BUILD={OUT/'usb-fw'}", "OPT=bram", "BRAM_KB=8", "CFG_MSC=1", "CFG_HS=1")
        shutil.copy(OUT/"usb-fw/fw.hex", OUT)
        core = [f for d in ("third_party/serv/rtl", "rtl") for f in sorted((usb/d).glob("*.v"))
                if f.name not in ("serv_synth_wrapper.v", "usb_hid_host_v1.v")]
        run("verilator", "--binary", "--timing", "-O3", "-Wno-fatal", "-Wno-lint", "-Wno-style", "-j", "0", "-DINIT_BRAM_HEX",
            "--top-module", "joint_tb", "--Mdir", "obj", "-CFLAGS", "-O2", *sorted(OUT.glob("*.v")), *core,
            usb/"sim/usb3300_hs_model.v", HERE/"sim/usb_drive.v", HERE/"sim/joint_tb.v")
    plugs, bad = (1 if short else 3), []
    for name in ["FAT32"] if short else list(image.DRIVES):
        make, files, text = image.DRIVES[name]
        drive = OUT/f"{name}.img"
        make(drive)
        print(f"\n===== {name} drive, plugged in {plugs} time{'s' if plugs > 1 else ''}. This takes a while.", flush=True)
        start = time.time()
        sim = subprocess.run(["obj/Vjoint_tb", f"+image={drive}", f"+sectors={drive.stat().st_size//512}", f"+plugs={plugs}"],
                             cwd=OUT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        drive.unlink()
        seen = sim.stdout.replace(b"\r", b"")
        want = [f"File system: {name}", "    <folder>  games"] + [f"{size:12}  {file}" for file, size in files] \
            + [f"{len(files) + 1} entries"]
        missing = [w for w in want if seen.count(b"\n" + w.encode() + b"\n") != plugs]
        if seen.count(b"says:\n" + text + b"LIST DONE\n") != plugs:
            missing.append("the contents of misteward.txt")
        lines = seen.decode("ascii", "replace").splitlines()
        end = next((i for i, line in enumerate(lines) if line == "LIST DONE"), len(lines))
        shown = lines if sim.returncode or missing else lines[:end + 1] + [x for x in lines if x.startswith("USB:")]
        for i, line in enumerate(shown):
            if i < 2 or line != shown[i - 1] or line != shown[i - 2]:
                print(line)
        print(f"{name}: " + ("OK" if not sim.returncode and not missing else "FAILED " + ", ".join(missing))
              + f", {time.time() - start:.0f} seconds", flush=True)
        if sim.returncode or missing:
            bad.append(name)
    if bad:
        raise SystemExit("\nJOINT SIMULATION FAILED: " + ", ".join(bad))
    print("\nJOINT SIMULATION OK: MiSTeward lists USB drives through the real USB core")


if __name__ == "__main__":
    main()
