# SPDX-License-Identifier: GPL-3.0-or-later
"""MiSTeward on the Pano G2: the USB test harness, with the service core on the drive port instead of the laptop.

Everything else is the harness of projects/usb_hid_host as it is: PMC, USB3300, LiteScope, JTAG. What MiSTeward prints
goes into 2 KB of memory. tools/files.py reads it over the network and says how far it has read, so no text gets lost.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from migen import Array, Cat, ClockSignal, If, Instance, Memory, ResetSignal, Signal
from litex.gen import LiteXModule
from litex.soc.interconnect.csr import CSRField, CSRStatus, CSRStorage

from projects.usb_hid_host.harness import SYS_CLK, BoardHarness, build, identity
from shared.source_registry import ROOT

STEWARD = ROOT/"third_party/misteward/fd459749/src"     # The commit project.toml names
SIGNALS = dict(ready=1, req=1, cdb=128, cdb_len=5, len=32, done=1, status=2, residue=32, rx_data=8, rx_valid=1, rx_ready=1)


class Steward(LiteXModule):
    def __init__(self):
        self.restart = CSRStorage(description="1 holds MiSTeward in reset and empties the text")
        self.taken = CSRStorage(32, description="Bytes of text the laptop has read")
        self.state = CSRStatus(fields=[CSRField("drive", size=1), CSRField("command", size=1)])
        self.printed = CSRStatus(32, description="Bytes of text since the restart")
        self.data = Memory(32, 512, name="data")        # The last 2 KB, first byte in bits 7:0
        self.data.bus_read_only = True
        port = self.data.get_port(write_capable=True)
        self.specials += self.data, port
        self.wires = w = {name: Signal(size, name="steward_" + name) for name, size in SIGNALS.items()}
        reading = Signal()
        text, valid, ready, word, pos = Signal(8), Signal(), Signal(), Signal(24), self.printed.status
        self.comb += [
            self.state.fields.drive.eq(w["ready"]), self.state.fields.command.eq(w["req"]),
            ready.eq((pos - self.taken.storage)[11:] == 0),
            port.adr.eq(pos[2:11]), port.we.eq(valid & ready),
            # Every byte writes its word again, as in the USB harness
            port.dat_w.eq(Array([text, Cat(word[:8], text), Cat(word[:16], text), Cat(word, text)])[pos[:2]]),
        ]
        self.sync += [
            If(valid & ready, pos.eq(pos + 1), Array([word[:8], word[8:16], word[16:]])[pos[:2]].eq(text)),
            If(self.restart.storage, pos.eq(0)),
        ]
        out = ("req", "cdb", "cdb_len", "len", "rx_ready")
        self.specials += Instance("misteward", **self.more(),
            i_clk=ClockSignal("sys"), i_rst=ResetSignal("sys") | self.restart.storage,
            **{("o_msc_" if name in out else "i_msc_") + name: w[name] for name in SIGNALS}, o_msc_in=reading,
            o_console_tx_data=text, o_console_tx_valid=valid, i_console_tx_ready=ready,
            i_console_rx_data=0, i_console_rx_valid=0)
        self.reading = reading

    def more(self):
        """Further pins, for a newer MiSTeward"""
        return {}

    def pins(self):
        w = self.wires
        return dict(p_ENABLE_MSC=1, i_app_clk=ClockSignal("sys"), i_msc_lun=0, i_msc_in=self.reading,
                    i_msc_tx_data=0, i_msc_tx_valid=0,
                    **{("i_msc_" if name in ("req", "cdb", "cdb_len", "len", "rx_ready") else "o_msc_") + name: w[name]
                       for name in SIGNALS})


class StewardHarness(BoardHarness):
    drive = Steward


def steward_files(folder, source=STEWARD):
    """MiSTeward as Verilog with its firmware, made by its own generator with the container's LiteX."""
    work = folder.parent/"misteward"
    shutil.copytree(str(source), str(work/"src"))
    env = dict(os.environ)
    upstream = env.get("PANOLAB_RESCUE_UPSTREAM")       # The generator also needs picolibc, which the harness does not
    if upstream:
        env["PYTHONPATH"] = os.pathsep.join([f"{upstream}/{name}" for name in ("pythondata-software-picolibc", "migen", "litex")]
                                            + [env["PANOLAB_RESCUE_PYDEPS"]])
    with (work/"log").open("w") as log:
        if subprocess.run([sys.executable, "-B", "-m", "misteward.gen", "--output-dir", str(work/"out"), "--clk-freq", str(SYS_CLK)],
                          cwd=str(work/"src"), env=env, stdout=log, stderr=log).returncode:
            log.flush()
            print((work/"log").read_text()[-3000:])
            raise ValueError("MiSTeward was not generated")
    for file in [*(work/"out").glob("*.v"), *(work/"out").glob("*.init")]:
        shutil.copyfile(str(file), str(folder/file.name))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("build",))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device-config", type=Path, required=True, help="identity stored by host/board.py, under build/")
    args = parser.parse_args()
    if os.environ.get("PANOLAB_SOURCE_VERIFIED") != "1":
        parser.error("start it through shared/source_registry.py")
    build(args.output, identity(args.device_config), StewardHarness, steward_files)


if __name__ == "__main__":
    main()
