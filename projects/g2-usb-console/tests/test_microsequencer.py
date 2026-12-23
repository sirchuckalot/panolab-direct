# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from shared.usb_host.assembler import assemble, image


def main(direct=False, application=False):
    for invalid in ("call missing", "byte 8 0", "put 1 256", "ret 1",
                    "x:\nx:\nret", "ret\n" * 2049):
        try:
            assemble(invalid)
        except ValueError:
            continue
        raise AssertionError(invalid)
    (ROOT / "build").mkdir(exist_ok=True)
    rtl = ROOT / "shared/usb_host"
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        for profile in ("native", "bridge"):
            words, listing = image(profile)
            print(profile, listing, sep="\n", flush=True)
            Path(tmp, profile + ".hex").write_text("".join(f"{w:05x}\n" for w in words))
        subprocess.run(["iverilog", "-g2012", "-Wall", "-I", Path(__file__).resolve().parent, "-s", "tb", "-o", "sim",
                        rtl / "microcode_store.v", rtl / "microsequencer.v",
                        *([rtl / "direct_host.v"] if direct or application else []),
                        *([rtl / "application_host.v"] if application else []),
                        Path(__file__).resolve().with_name(
                            "application_tb.sv" if application else
                            "direct_packet_tb.sv" if direct else "microsequencer_tb.sv")],
                       cwd=tmp, check=True)
        subprocess.run(["vvp", "sim"], cwd=tmp, check=True, timeout=30)
        if application:
            for flags in ([], ["+slow_sys"], ["+exhaust"], ["+revoke"]):
                subprocess.run(["vvp", "sim", "+tt", *flags], cwd=tmp, check=True, timeout=30)
            subprocess.run(["vvp", "sim", "+slow_sys"], cwd=tmp, check=True, timeout=30)


if __name__ == "__main__":
    main()
