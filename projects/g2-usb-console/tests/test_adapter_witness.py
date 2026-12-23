# SPDX-License-Identifier: GPL-3.0-or-later
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from shared.usb_host.assembler import assemble, ILLEGAL


def main():
    rtl = ROOT / "shared/usb_host"
    tests = Path(__file__).resolve().parent
    for source, enabled in (("escape 1 0", False), ("escape 32 0", True),
                            ("escape -1 0", True), ("escape 1 256", True),
                            ("escape 1 -1", True), ("escape 1", True)):
        try:
            assemble(source, adapter_services=enabled)
        except ValueError:
            continue
        raise AssertionError(source)
    common = (rtl / "witness.usb").read_bytes()
    print("common", sha256(common).hexdigest())
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        images = []
        for name, private in (("a", 0x3f03c), ("b", 0x3fdc3)):
            fragment = (rtl / f"witness_{name}.usb").read_bytes()
            source = common + fragment
            words, listing = assemble(source.decode(), adapter_services=True)
            assert words[3] == 0x4008 and words[5] == 0x3e1a5
            assert words[8:10] == [private, 0x6000]
            assert words[10:] == [ILLEGAL] * 2038
            images.append(words)
            rom = "".join(f"{w:05x}\n" for w in words).encode()
            Path(tmp, name + ".hex").write_bytes(rom)
            print(name, listing, sep="\n")
            for data in (fragment, source, listing.encode(), rom):
                print(sha256(data).hexdigest(), flush=True)
        assert [i for i, pair in enumerate(zip(*images)) if pair[0] != pair[1]] == [8]
        for enabled in (0, 1):
            subprocess.run(["iverilog", "-g2012", "-Wall", "-I", tests, "-s", "tb",
                            f"-Ptb.WITNESS={enabled}", "-o", "sim", rtl / "microcode_store.v",
                            rtl / "microsequencer.v", tests / "microsequencer_tb.sv"],
                           cwd=tmp, check=True)
            subprocess.run(["vvp", "sim", "+witness"], cwd=tmp, check=True, timeout=30)


if __name__ == "__main__":
    main()
