# SPDX-License-Identifier: GPL-3.0-or-later
"""Run with the pinned source_registry environment."""
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.source_registry import ROOT, digest, load_project
from shared.usb_host.assembler import image
from shared.usb_host.qualify import qualify
from shared.usb_host.application_host import ApplicationHost

tests = Path(__file__).resolve().parent
board = ROOT / "boards/pano_g2_rev_b"


def main():
    archive = load_project(tests.parent / "project.toml")["archive"]
    source = ROOT / "build/artifacts" / archive["id"] / "file-pano-g2-microcoded-usb-host-development.zip"
    assert digest(source) == archive["sha256"]
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        out = Path(tmp)
        with ZipFile(source) as z:
            reg = z.read("pano-g2-microcoded-usb-host-development/rtl/ulpi_reg_access.v")
        (out / "reg.v").write_bytes(qualify(reg, board_pads=True))
        subprocess.run(["python3", "-B", "shared/source_registry.py", "run", "--project", tests.parent / "project.toml", "--", "python3", "projects/g2-usb-console/soc/elaborate.py",
                        (out / "dut.v").relative_to(ROOT), "--simulate", "125000",
                        "operational"], check=True, cwd=ROOT)
        subprocess.run(["iverilog", "-g2012", "-DLIMIT=125000", "-I", tests,
                        "-s", "operational_tb", "-o", "sim", "dut.v", "reg.v",
                        *(board / name for name in ("usb.v", "usb_startup.v", "ulpi_host.v")),
                        *(ROOT / "shared/usb_host" / name for name in ApplicationHost.SOURCES),
                        *(tests / (name + "_tb.sv") for name in ("board", "diagnostic", "operational"))],
                       cwd=out, check=True)
        for profile in ("native", "bridge"):
            words, _ = image(profile)
            (out / "program.hex").write_text("".join(f"{w:05x}\n" for w in words))
            print(profile, flush=True)
            subprocess.run(["vvp", "sim"], cwd=out, check=True, timeout=60)


if __name__ == "__main__":
    main()
