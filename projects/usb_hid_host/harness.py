# SPDX-License-Identifier: GPL-3.0-or-later
"""Test harness for the usb_hid_host core on the Pano G2 Rev B.

One LiteX bus with two ways in. Both see the same registers at the same addresses:

    Ethernet -> PMC (unchanged) -> its application window --+
                                                            +--> LiteX bus -> registers
    JTAG     -> LiteX JTAGBone -----------------------------+

On the bus: LiteX's scratch register and name string, the state of the USB core, and a USB drive's port (msc,
msc_data, msc_send) for tools/usbdrive.py. For tools/usbapp.py: events holds every report from the core's own outputs,
and the drive port can make and check long data by itself. The core's debug text is off: its firmware has no room for it next to the drive.
LiteScope, called analyzer, records the ULPI bus in the USB clock. Use litescope_cli with analyzer.csv.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from migen import (Array, Cat, ClockDomain, ClockDomainsRenamer, ClockSignal, Constant, If, Instance, Memory, Mux, Record,
                   Replicate, Signal)
from migen.genlib.cdc import MultiReg, PulseSynchronizer
from migen.genlib.fifo import AsyncFIFO
from litex.gen import LiteXModule
from litex.soc.integration.export import get_csr_csv
from litex.soc.integration.soc import SoCRegion
from litex.soc.integration.soc_core import SoCMini
from litex.soc.interconnect import wishbone
from litex.soc.interconnect.csr import CSRField, CSRStatus, CSRStorage
from litescope import LiteScopeAnalyzer

from shared.source_registry import ROOT, build_output

SYS_CLK = 62_500_000  # Half the board's 125 MHz. Gigabit Ethernet needs 31.25 at 32 bits, and timing gets room.
APP_BASE = 0x10000  # Registers start here on both paths. Below is the PMC's own page, Ethernet only.
APP_SIZE = 0x10000
EVENTS = 0x100000  # The ring of input events. In the PMC's window it takes the upper half, 0x18000 on
CORE = ROOT/"third_party/usb_hid_host/c616efe5/src"  # The commit project.toml names


def core_files(folder):
    """The core as one Verilog file, with its firmware beside it, as the ISE worker takes them."""
    firmware = ROOT/"build/usb-fw"
    subprocess.run(["make", "-s", "-C", str(CORE), "fw", f"BUILD={firmware}", "OPT=bram", "BRAM_KB=8",
                    "CFG_MSC=1", "CFG_HS=1"], check=True, stdout=subprocess.DEVNULL)
    shutil.copyfile(str(firmware/"fw.hex"), str(folder/"usb_fw.init"))
    skip = ("serv_synth_wrapper.v", "usb_hid_host_v1.v")
    files = [f for d in ("third_party/serv/rtl", "rtl") for f in sorted((CORE/d).glob("*.v")) if f.name not in skip]
    # Only in this copy: a port that shows the ULPI engine's state to LiteScope. The core itself stays as it is.
    probe = {"usb_hid_host.v": (("    output wire        ulpi_data_oe\n);", "    output wire        ulpi_data_oe,\n"
                                 "    output wire [12:0] lab_probe\n);"),
                                (") u_sie_ulpi (\n", ") u_sie_ulpi (\n                    .lab_probe    (lab_probe),\n")),
             "usb_sie_ulpi.v": (("    output wire              dev_fs\n);", "    output wire              dev_fs,\n"
                                 "    output wire [12:0]       lab_probe\n);"),
                                ("\nendmodule", "\n    assign lab_probe = {hs, mode[1:0], stat_res, stat_busy, ph, st};\nendmodule"))}
    parts = []
    for f in files:
        part = f.read_text()
        for old, new in probe.get(f.name, ()):
            if part.count(old) != 1:
                raise ValueError(f"the core changed: {old}")
            part = part.replace(old, new)
        parts.append(part)
    text = "`define INIT_BRAM_HEX\n" + "\n".join(parts)
    # The worker wants the name of the memory file in the text. The unused 12 MHz engine has no memory.
    for old, new in (("$readmemh(INIT_HEX, mem);", '$readmemh("usb_fw.init", mem);'),
                     ("initial $readmemh(ROM_HEX, mem);", "")):
        if text.count(old) != 1:
            raise ValueError(f"the core changed: {old}")
        text = text.replace(old, new)
    # ISE rejects $clog2 in a localparam, so the same number is worked out with plain comparisons.
    log2 = "".join(f"(x) <= {2**n} ? {n} : " for n in range(20))
    text = f"`define USB_CLOG2(x) ({log2}20)\n" + text.replace("$clog2(", "`USB_CLOG2(")
    (folder/"usb.v").write_text(text)


class UsbTrace(LiteXModule):
    """The USB conversation for LiteScope, without the wiggling of every bit, so one recording holds a whole start.

    It changes only when a byte passes, the USB3300 reports something, or the core's own state changes.
    Start-of-frame ticks are left out. The raw bus stays available as LiteScope's group 0.
    """
    def __init__(self, link, probe):
        dir_, nxt, oe, dir_d = Signal(), Signal(), Signal(), Signal(reset=1)
        di, do, state = Signal(8), Signal(8), Signal(12)
        self.sync.usb += [dir_.eq(link.dir), nxt.eq(link.nxt), oe.eq(link.oe), di.eq(link.di), do.eq(link.do),
                          state.eq(probe[:12]), dir_d.eq(dir_)]
        st, ph = state[0:3], state[3:6]
        self.byte, self.device, self.flip = Signal(8), Signal(), Signal()       # Last byte, who sent it, new byte
        self.rx, self.error, self.stir, self.se0 = Signal(), Signal(), Signal(), Signal()
        self.st, self.rest = Signal(3), Signal(9)
        real, sent, status = Signal(), Signal(), Signal()
        self.comb += [real.eq(ph != 0), sent.eq(oe & nxt & ~dir_ & real), status.eq(dir_ & dir_d & ~nxt)]
        self.sync.usb += [
            If(real, self.st.eq(st)).Else(self.st.eq(0)),
            self.rest.eq(state[3:]),                                            # ph, busy, result, mode
            If(sent, self.byte.eq(do), self.device.eq(0), self.flip.eq(~self.flip)),
            If(dir_ & dir_d & nxt, self.byte.eq(di), self.device.eq(1), self.flip.eq(~self.flip)),
            If(~dir_, self.rx.eq(0)).Elif(status, self.rx.eq(di[4])).Elif(nxt, self.rx.eq(1)),
            If(status & real, self.se0.eq(di[0:2] == 0)),
            # Since our last packet: did the USB3300 report an error, did the wires move while we waited?
            If(sent, self.error.eq(0), self.stir.eq(0)).Elif(status,
                If(di[4:6] == 3, self.error.eq(1)),
                If((ph == 5) & (di[0:2] == 2), self.stir.eq(1))),
        ]
        self.signals = [self.byte, self.device, self.flip, self.rx, self.error, self.stir, self.se0, self.st, self.rest]


class UsbDrive(LiteXModule):
    """The application side of the core's drive port, for a computer: write a SCSI command, raise go, wait for done.

    Data goes through 2 KB of memory for each direction, not a FIFO, so a lost network packet can simply be asked for again. Longer
    reads run at full speed and only their first 2 KB are kept: enough to measure the speed.
    """
    STEP = 0x9E3779B1
    def __init__(self):
        self.cdb = CSRStorage(128, description="First byte in bits 7:0")
        self.setup = CSRStorage(fields=[CSRField("cdb_len", size=5), CSRField("lun", size=4, offset=8),
                                        CSRField("from_drive", size=1, offset=12),
                                        CSRField("pattern", size=1, offset=13)])
        self.length = CSRStorage(32)
        self.go = CSRStorage()
        self.state = CSRStatus(fields=[CSRField("ready", size=1), CSRField("done", size=1),
                                       CSRField("status", size=2)])
        self.residue = CSRStatus(32)
        self.clocks = CSRStatus(32, description="System clocks from go to done")
        self.moved = CSRStatus(32, description="Bytes that passed")
        self.sent = CSRStatus(32, description="The last four bytes handed to the core, newest in bits 7:0")
        # Long data without the network. With pattern = 1 the bytes to the drive are made here: 32-bit words, low byte
        # first, start, start + STEP, start + 2*STEP... Bytes from the drive are always compared with the same words.
        self.start = CSRStorage(32)
        self.wrong = CSRStatus(32, description="Bytes from the drive that differ from the pattern")
        self.first = CSRStatus(32, description="Place of the first of them")
        self.crc = CSRStatus(32, description="CRC32 of all bytes that passed, as zlib has it")
        # One memory per direction, each written from one side only. First byte in bits 7:0.
        self.data, self.send = Memory(32, 512, name="data"), Memory(32, 512, name="send")
        self.data.bus_read_only = True
        self.rx_data, self.rx_valid, self.rx_ready = Signal(8), Signal(), Signal(reset=1)
        self.tx_data, self.tx_valid, self.tx_ready = Signal(8), Signal(), Signal()
        port, send = self.data.get_port(write_capable=True), self.send.get_port()
        self.specials += self.data, self.send, port, send
        pattern, made, crc, passed = Signal(32), Signal(8), Signal(32), Signal()
        go, done, pos, word, fetched = self.go.storage, self.state.fields.done, self.moved.status, Signal(24), Signal()
        self.comb += [
            port.adr.eq(pos[2:11]), send.adr.eq(pos[2:11]),
            # Every byte writes its word again, so an odd length needs no end
            port.dat_w.eq(Array([self.rx_data, Cat(word[:8], self.rx_data), Cat(word[:16], self.rx_data),
                                 Cat(word, self.rx_data)])[pos[:2]]),
            port.we.eq(self.rx_valid & (pos[11:] == 0)),
            made.eq(Array([pattern[8*i:8*i+8] for i in range(4)])[pos[:2]]),
            self.tx_data.eq(Mux(self.setup.fields.pattern, made, Array([send.dat_r[8*i:8*i+8] for i in range(4)])[pos[:2]])),
            self.tx_valid.eq(fetched & ~self.setup.fields.from_drive),
            passed.eq(self.rx_valid | (self.tx_valid & self.tx_ready)),
            self.crc.status.eq(~crc),
        ]
        shift = crc ^ Mux(self.rx_valid, self.rx_data, self.tx_data)
        for _ in range(8):
            shift = Cat(shift[1:], 0) ^ Mux(shift[0], 0xedb88320, 0)
        self.sync += [
            If(self.rx_valid, Array([word[:8], word[8:16], word[16:]])[pos[:2]].eq(self.rx_data)),
            fetched.eq(~(self.tx_valid & self.tx_ready)),                       # The memory answers a clock later
            If(passed, pos.eq(pos + 1), crc.eq(shift), If(pos[:2] == 3, pattern.eq(pattern + self.STEP))),
            If(self.rx_valid & (self.rx_data != made),
                self.wrong.status.eq(self.wrong.status + 1), If(self.wrong.status == 0, self.first.status.eq(pos))),
            If(self.tx_valid & self.tx_ready, self.sent.status.eq(Cat(self.tx_data, self.sent.status[:24]))),
            If(go & ~done, self.clocks.status.eq(self.clocks.status + 1)),
        ]
        last = Signal()
        self.sync += [last.eq(go), If(go & ~last, pos.eq(0), fetched.eq(0), self.clocks.status.eq(0),
            pattern.eq(self.start.storage), crc.eq(2**32 - 1), self.wrong.status.eq(0), self.first.status.eq(0))]

    def pins(self):
        go = Signal()
        self.sync += go.eq(self.go.storage)                                     # After pos has started at 0
        fields = self.setup.fields
        return dict(p_ENABLE_MSC=1, i_app_clk=ClockSignal("sys"), o_msc_ready=self.state.fields.ready,
                    i_msc_req=go & self.go.storage, i_msc_cdb=self.cdb.storage, i_msc_cdb_len=fields.cdb_len,
                    i_msc_lun=fields.lun, i_msc_in=fields.from_drive, i_msc_len=self.length.storage,
                    o_msc_done=self.state.fields.done, o_msc_status=self.state.fields.status,
                    o_msc_residue=self.residue.status, o_msc_rx_data=self.rx_data, o_msc_rx_valid=self.rx_valid,
                    i_msc_rx_ready=self.rx_ready, i_msc_tx_data=self.tx_data, i_msc_tx_valid=self.tx_valid,
                    o_msc_tx_ready=self.tx_ready)


class InputEvents(LiteXModule):
    """Every report of the core's keyboard, mouse and gamepad outputs, taken with their strobes as an application would.

    A ring of 1024 events of four words, so a late network packet loses nothing and can be asked for again:
        0  number of the event << 16 | slot << 4 | kind: 1 keyboard, 2 mouse, 3 gamepad
        1  microseconds
        2  keyboard: modifiers, key 1, 2, 3    mouse: buttons, wheel, 0, 0   gamepad: lx, ly, rx, ry   (first in bits 7:0)
        3  keyboard: key 4, 5, 6, 0            mouse: dx[15:0], dy[31:16]    gamepad: lt, rt, buttons[27:16], dpad[31:28]
    A gamepad says the same thing all the time. That is only counted, in same.
    """
    autocsr_exclude = {"bus"}

    def __init__(self):
        self.written = CSRStatus(32, description="Events since the board started")
        self.same = CSRStatus(32, description="Gamepad reports equal to the one before")
        self.lost = CSRStatus(16, description="Events that found no room on their way here. Has to stay 0")
        self.now = CSRStatus(32, description="Microseconds")
        self.kind, self.slot, self.data = Signal(2), Signal(2), Signal(64)      # In the USB clock
        memory = Memory(32, 4096, name="events")
        self.bus = wishbone.SRAM(memory, read_only=True)                        # It owns the memory
        port = memory.get_port(write_capable=True)
        self.specials += port
        fifo = ClockDomainsRenamer({"write": "usb", "read": "sys"})(AsyncFIFO(68, 16))
        self.submodules += fifo
        before, seen = Signal(66), Signal()
        this = Cat(self.slot, self.data)
        again = seen & (self.kind == 3) & (this == before)
        same, lost = PulseSynchronizer("usb", "sys"), PulseSynchronizer("usb", "sys")
        self.submodules += same, lost
        self.comb += [
            fifo.din.eq(Cat(self.kind, self.slot, self.data)),
            fifo.we.eq((self.kind != 0) & ~again),
            same.i.eq(again), lost.i.eq(fifo.we & ~fifo.writable),
        ]
        self.sync.usb += If(self.kind == 3, before.eq(this), seen.eq(1))
        part, tick, time = Signal(2), Signal(max=125), Signal(32)
        number = self.written.status
        self.comb += [
            port.adr.eq(Cat(part, number[:10])),
            port.dat_w.eq(Array([Cat(fifo.dout[:2], Constant(0, 2), fifo.dout[2:4], Constant(0, 10), number[:16]),
                                 time, fifo.dout[4:36], fifo.dout[36:]])[part]),
            port.we.eq(fifo.readable),
            fifo.re.eq(fifo.readable & (part == 3)),
            self.now.status.eq(time),
        ]
        self.sync += [
            If(fifo.readable, part.eq(part + 1), If(part == 3, number.eq(number + 1))),
            If(same.o, self.same.status.eq(self.same.status + 1)),
            If(lost.o, self.lost.status.eq(self.lost.status + 1)),
            If(tick >= 123, tick.eq(tick - 123), time.eq(time + 1)).Else(tick.eq(tick + 2)),     # 62.5 clocks each
        ]


class UsbCore(LiteXModule):
    """usb_hid_host with its ULPI side in link, its state in one register, and a restart for watching it start."""
    def __init__(self, drive):
        self.link = link = Record([("dir", 1), ("nxt", 1), ("stp", 1), ("di", 8), ("do", 8), ("oe", 1),
                                   ("clk", 1), ("rst_n", 1)])
        self.probe = Signal(13)                                                 # Top bit: High-Speed
        fields = (("slots", 4), ("type", 3), ("slot", 2), ("attached", 1), ("full_speed", 1), ("error", 1),
                  ("running", 1), ("high_speed", 1))
        self.state = CSRStatus(fields=[CSRField(name, size=size) for name, size in fields])
        # Restarts the core and its firmware only. The USB3300, the hub and LiteScope keep running.
        self.restart = CSRStorage()
        self.reports = CSRStatus(fields=[CSRField("keyboard", size=16), CSRField("mouse", size=16)],
                                 description="Reports from the core since the board started")
        restart = Signal()
        self.specials += MultiReg(self.restart.storage, restart, "usb")
        raw = {name: Signal(size) for name, size in fields}
        self.comb += [raw["running"].eq(link.rst_n), raw["high_speed"].eq(self.probe[12])]
        for name, _ in fields:
            self.specials += MultiReg(raw[name], getattr(self.state.fields, name))
        for name in ("keyboard", "mouse"):
            pulse = PulseSynchronizer("usb", "sys")
            self.submodules += pulse
            count = getattr(self.reports.fields, name)
            self.sync += If(pulse.o, count.eq(count + 1))
            setattr(self, name, pulse.i)
        # What an application sees of keyboard, mouse and gamepad
        self.inputs = events = InputEvents()
        pad_report, keys, mouse = Signal(), [Signal(8) for _ in range(7)], [Signal(8), Signal(12), Signal(12), Signal(8)]
        pad = [Signal(4), Signal(12), *[Signal(8) for _ in range(6)]]
        wide = lambda x: Cat(x, Replicate(x[11], 4))
        # The same by the names of the core, for whoever needs it in the USB clock
        self.outputs = dict(dev_type=raw["type"], dev_idx=raw["slot"], kbd_report=self.keyboard, mouse_report=self.mouse,
            pad_report=pad_report, kbd_modifiers=keys[0], **{f"kbd_key{i}": keys[i] for i in range(1, 7)},
            mouse_btn=mouse[0], mouse_dx=mouse[1], mouse_dy=mouse[2], mouse_wheel=mouse[3],
            **{f"pad_{name}": pad[i] for i, name in enumerate(("dpad", "btns", "lx", "ly", "rx", "ry", "lt", "rt"))})
        self.comb += [
            events.slot.eq(raw["slot"]),
            If(self.keyboard, events.kind.eq(1), events.data.eq(Cat(*keys)))
            .Elif(self.mouse, events.kind.eq(2), events.data.eq(Cat(mouse[0], mouse[3], Constant(0, 16), wide(mouse[1]), wide(mouse[2]))))
            .Elif(pad_report, events.kind.eq(3), events.data.eq(Cat(*pad[2:8], pad[1], pad[0]))),
        ]
        self.specials += Instance("usb_hid_host",
            o_kbd_modifiers=keys[0], **{f"o_kbd_key{i}": keys[i] for i in range(1, 7)},
            o_mouse_btn=mouse[0], o_mouse_dx=mouse[1], o_mouse_dy=mouse[2], o_mouse_wheel=mouse[3],
            o_pad_report=pad_report, **{f"o_pad_{name}": pad[i] for i, name in enumerate(("dpad", "btns", "lx", "ly", "rx", "ry", "lt", "rt"))},
            o_kbd_report=self.keyboard, o_mouse_report=self.mouse,
            p_PHY_ULPI=1, p_ENABLE_HS=1, p_BRAM_KB=8, p_COMPRESSED=1,
            i_usbclk=link.clk, i_usbrst_n=link.rst_n & ~restart, i_usb_dp_i=0, i_usb_dm_i=0, i_pad_rumble=0,
            i_ulpi_dir=link.dir, i_ulpi_nxt=link.nxt, o_ulpi_stp=link.stp,
            i_ulpi_data_i=link.di, o_ulpi_data_o=link.do, o_ulpi_data_oe=link.oe,
            o_dev_connected=raw["slots"], o_dev_type=raw["type"], o_dev_idx=raw["slot"],
            o_root_attached=raw["attached"], o_dev_fs=raw["full_speed"], o_conerr=raw["error"],
            o_lab_probe=self.probe, **drive.pins())


class Harness(SoCMini):
    csr_map = {"ctrl": 0, "identifier_mem": 1, "usb": 3, "analyzer": 4, "msc": 5, "msc_data": 6, "msc_send": 7}
    mem_map = {"csr": APP_BASE}
    drive = UsbDrive                    # What uses the drive port. projects/misteward puts something else here
    scope = True                        # LiteScope, which takes a quarter of the block RAM

    def __init__(self, platform):
        # A stuck register must end long before the PMC's 1024 cycles, or the PMC closes the window.
        SoCMini.__init__(self, platform, SYS_CLK, bus_timeout=256, with_ctrl=False,
                         ident="usb_hid_host harness on Pano G2", ident_version=False)
        # No remote reset: it would also restart the PMC and drop the network.
        self.add_controller("ctrl", with_reset=False)
        # Ethernet. The PMC counts from the start of its window, the bus from zero.
        self.window = wishbone.Interface(data_width=32, address_width=32, addressing="word")
        master = wishbone.Interface(data_width=32, address_width=32, addressing="word")
        self.comb += [self.window.connect(master, omit={"adr"}),
                      master.adr.eq(self.window.adr + APP_BASE//4),
                      If(self.window.adr[13], master.adr.eq(self.window.adr[:13] + EVENTS//4))]
        self.bus.add_master(name="pmc", master=master)
        # The core, and a USB drive's commands and data.
        self.msc = self.drive()
        self.usb = UsbCore(self.msc)
        self.bus.add_slave("events", self.usb.inputs.bus.bus,
                           SoCRegion(origin=EVENTS, size=4*4096, mode="r", cached=False))
        # LiteScope on the ULPI bus. With --rle, clocks without a change take almost no memory.
        link = self.usb.link
        self.cd_usb = ClockDomain(reset_less=True)
        self.comb += self.cd_usb.clk.eq(link.clk)
        if self.scope:
            self.trace = UsbTrace(link, self.usb.probe)
            self.analyzer = LiteScopeAnalyzer({0: [link.dir, link.nxt, link.stp, link.oe, link.di, link.do],
                                               1: self.trace.signals}, depth=32768,
                                              samplerate=60e6, clock_domain="usb", register=True, with_rle=True,
                                              rle_length=2**20, csr_csv=None)
        # JTAG, on LiteX's default USER1.
        self.add_jtagbone()
        platform.add_period_constraint(self.jtagbone_phy.cd_jtag.clk, 50.0)

    def map(self):
        return get_csr_csv(csr_regions=self.csr_regions, constants=self.constants, mem_regions=self.mem_regions)


class Board(LiteXModule):
    """The clock, the network chip and the PMC. Their registers stay off the harness bus, as the PMC wants."""
    def get_csrs(self, *args, **kwargs):
        return []


class BoardHarness(Harness):
    def __init__(self, platform, mac, application_mac=None):
        from boards.pano_g2_rev_b.bsp import attach_g2_management
        from boards.pano_g2_rev_b.usb3300 import attach_usb3300
        Harness.__init__(self, platform)
        self.board = board = Board()
        attach_g2_management(board, platform, freq=SYS_CLK, management_mac=mac, application_mac=application_mac, board_id=0x08010000,
                             image_id=0, image_slot=0, qualified_slots=(0, 1, 2),
                             app_bus=self.window, app_base=APP_BASE, app_size=APP_SIZE)
        attach_usb3300(self, platform, self.usb.link, board.crg.cd_sys.clk)
        # JTAG and the design share no timing.
        platform.add_false_path_constraints(board.crg.cd_sys.clk, self.jtagbone_phy.cd_jtag.clk)


def identity(path, which="management_mac"):
    """A network address that host/board.py stored for this board."""
    board = json.loads(build_output(path).read_text())
    if board["schema"] != 1 or board["target"] != "pano_g2_rev_b":
        raise ValueError("not a Pano G2 Rev B identity")
    return int(board[which].replace(":", ""), 16)


def build(out, mac, harness=BoardHarness, more_files=None):
    from litex_boards.platforms.pano_logic_g2 import Platform
    out = build_output(out)
    out.mkdir(parents=True, exist_ok=False)
    platform = Platform(revision="b")
    soc = harness(platform, mac)
    # board.py stages the file names of the PMC build, so this build uses the same ones.
    names = platform.build(soc, build_dir=str(out/"gateware"), build_name="pmc", run=False)
    (out/"csr.csv").write_text(soc.map())
    if soc.scope:
        soc.analyzer.export_csv(names, str(out/"analyzer.csv"))
    core_files(out/"gateware")
    if more_files:
        more_files(out/"gateware")
    with (out/"gateware/usb.v").open("a") as usb:
        usb.write((ROOT/"boards/pano_g2_rev_b/usb3300.v").read_text())
    ucf, rtl = (out/"gateware/pmc.ucf").read_text(), (out/"gateware/pmc.v").read_text()
    for what, text in (("JTAG block", "BSCAN_SPARTAN6"), ("network", "eth_clocks_rx")):
        if text not in rtl:
            raise ValueError(f"the generated design has no {what}")
    if not re.search(r'PERIOD "PRD\w*jtag\w*" 50.0 ns', ucf):
        raise ValueError("the JTAG clock has no timing constraint")
    print("HARNESS SOURCE OK:", out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("build", "test"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--device-config", type=Path, help="identity stored by host/board.py, under build/")
    args = parser.parse_args()
    if os.environ.get("PANOLAB_SOURCE_VERIFIED") != "1":
        parser.error("start it through shared/source_registry.py")
    if args.mode == "build":
        if not args.output or not args.device_config:
            parser.error("build needs --output and --device-config")
        build(args.output, identity(args.device_config))
        return 0
    tests = unittest.defaultTestLoader.discover(str(ROOT/"projects/usb_hid_host/tests"))
    return int(not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
