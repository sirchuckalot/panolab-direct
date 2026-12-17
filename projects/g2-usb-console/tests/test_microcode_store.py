# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the standalone control store with unrelated, stoppable clocks."""
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from shared.usb_host.microcode_store import MicrocodeStore


def main():
    MicrocodeStore().get_fragment()
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
        binary = Path(directory) / "store"
        subprocess.run(["iverilog", "-g2012", "-Wall", "-s", "tb", "-o", binary,
                        ROOT / "shared/usb_host/microcode_store.v",
                        Path(__file__).with_name("microcode_store_tb.sv")], check=True)
        subprocess.run(["vvp", binary], check=True, timeout=30)


if __name__ == "__main__":
    main()
