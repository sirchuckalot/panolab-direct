# This file is part of MiSTeward.
# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes the service core as plain Verilog, firmware included: python3 -m misteward.gen --clk-freq 62.5e6"""
import argparse
import os
import re
import shutil
import subprocess
from pathlib import Path

from litex.soc.integration.builder import Builder, soc_directory
from litex.soc.integration.common import get_mem_data

from misteward.core import MiSTeward

FIRMWARE = Path(__file__).resolve().parent/"firmware"


def copy_fatfs(target):
    """LiteX's FatFs with exFAT and the map of a file's pieces switched on. LiteX's own copy stays as it is."""
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(Path(soc_directory)/"software"/"libfatfs", target)
    settings = target/"ffconf.h"
    text, changed = re.subn(r"(#define\s+(?:FF_FS_EXFAT|FF_USE_FASTSEEK)\s+)0", r"\g<1>1", settings.read_text())
    if changed != 2:
        raise SystemExit("LiteX's FatFs has changed: FF_FS_EXFAT and FF_USE_FASTSEEK are not there to switch on")
    settings.chmod(0o644)
    settings.write_text(text)


def generate(out, clk_freq, cpu_variant="minimal"):
    """Verilog, memory contents and firmware in out. Returns the size of the firmware in bytes."""
    out = Path(out).resolve()
    # First pass: the headers with the registers, and LiteX's libraries
    soc = MiSTeward(clk_freq, cpu_variant=cpu_variant)
    builder = Builder(soc, output_dir=str(out/"firmware"), compile_gateware=False, compile_software=True)
    builder.software_packages, builder.software_libraries = [], []
    for name in ("libc", "libcompiler_rt", "libbase"):
        builder.add_software_package(name)
        builder.add_software_library(name)
    builder.build(run=False)
    copy_fatfs(out/"firmware"/"fatfs"/"libfatfs")
    subprocess.run(["make", "-s", "-C", str(FIRMWARE), f"BUILD_DIR={out/'firmware'}"], check=True)
    image = out/"firmware"/"misteward.bin"
    # Second pass: the same system with the firmware in its memory
    soc = MiSTeward(clk_freq, get_mem_data(str(image), endianness="little", data_width=32), cpu_variant)
    soc.platform.build(soc, build_dir=str(out))
    for source in soc.platform.sources:
        shutil.copy(source[0], out)
    return os.path.getsize(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="build")
    parser.add_argument("--clk-freq", type=float, default=62.5e6)
    parser.add_argument("--cpu-variant", default="minimal")
    args = parser.parse_args()
    size = generate(args.output_dir, int(args.clk_freq), args.cpu_variant)
    print(f"MISTEWARD WRITTEN to {args.output_dir}. Firmware: {size} of 32768 bytes.")


if __name__ == "__main__":
    main()
