# This file is part of MiSTeward.
# SPDX-License-Identifier: GPL-3.0-or-later
"""The service core: a small LiteX system with a VexRiscv, its memory, the USB devices and
MiSTer's bus. It names no board."""
from litex.build.generic_platform import GenericPlatform, Pins, Subsignal
from litex.gen import LiteXModule
from litex.soc.cores.uart import UART
from litex.soc.integration.soc_core import SoCCore

from migen import ClockDomain

from misteward.drive import Drive
from misteward.input import Input
from misteward.mister import Bus

PORTS = [
    ("clk", 0, Pins(1)),
    ("rst", 0, Pins(1)),
    # Same names and meaning as in usb_hid_host. Its app_clk is this clk.
    ("msc", 0,
        Subsignal("ready",    Pins(1)),
        Subsignal("req",      Pins(1)),
        Subsignal("cdb",      Pins(128)),
        Subsignal("cdb_len",  Pins(5)),
        Subsignal("in",       Pins(1)),
        Subsignal("len",      Pins(32)),
        Subsignal("done",     Pins(1)),
        Subsignal("status",   Pins(2)),
        Subsignal("residue",  Pins(32)),
        Subsignal("rx_data",  Pins(8)),
        Subsignal("rx_valid", Pins(1)),
        Subsignal("rx_ready", Pins(1))),
    # Keyboard, mouse and gamepads. Same names and meaning as in usb_hid_host, in its usbclk
    ("usbclk", 0, Pins(1)),
    ("dev", 0,
        Subsignal("type", Pins(3)),
        Subsignal("idx",  Pins(2))),
    ("kbd", 0,
        Subsignal("report",    Pins(1)),
        Subsignal("modifiers", Pins(8)),
        *(Subsignal(f"key{i}", Pins(8)) for i in range(1, 7))),
    ("mouse", 0,
        Subsignal("report", Pins(1)),
        Subsignal("btn",    Pins(8)),
        Subsignal("dx",     Pins(12)),
        Subsignal("dy",     Pins(12)),
        Subsignal("wheel",  Pins(8))),
    ("pad", 0,
        Subsignal("report", Pins(1)),
        Subsignal("dpad",   Pins(4)),
        Subsignal("btns",   Pins(12)),
        *(Subsignal(n, Pins(8)) for n in ("lx", "ly", "rx", "ry", "lt", "rt"))),
    # To the hps_io of a MiSTer core, all in the core's own clock. Its place in HPS_BUS is in brackets.
    ("hps", 0,
        Subsignal("clk",    Pins(1)),           # [36], the core's clk_sys. 0 if there is no core
        Subsignal("wide",   Pins(1)),           # [32]
        Subsignal("wait",   Pins(1)),           # [37]
        Subsignal("din",    Pins(16)),          # [15:0]
        Subsignal("dout",   Pins(16)),          # [31:16]
        Subsignal("strobe", Pins(1)),           # [33]
        Subsignal("select", Pins(3))),          # 0: [35] files, 1: [34] commands, 2: io_osd of MiSTer's osd.v
    # Text, byte by byte. A board or a lab decides where it goes.
    ("console", 0,
        Subsignal("tx_data",  Pins(8)),
        Subsignal("tx_valid", Pins(1)),
        Subsignal("tx_ready", Pins(1)),
        Subsignal("rx_data",  Pins(8)),
        Subsignal("rx_valid", Pins(1)),
        Subsignal("rx_ready", Pins(1))),
]


class Platform(GenericPlatform):
    """Plain Verilog for any FPGA, no vendor tool."""
    def __init__(self):
        GenericPlatform.__init__(self, "any", PORTS, name="misteward")

    def build(self, soc, build_dir="build", build_name="misteward", **kwargs):
        import os
        os.makedirs(build_dir, exist_ok=True)
        here = os.getcwd()
        os.chdir(build_dir)
        try:
            soc.finalize()
            self.get_verilog(soc, name=build_name).write(build_name + ".v")
        finally:
            os.chdir(here)


class Clock(LiteXModule):
    def __init__(self, platform):
        self.cd_sys = ClockDomain()
        self.comb += self.cd_sys.clk.eq(platform.request("clk")), self.cd_sys.rst.eq(platform.request("rst"))


class MiSTeward(SoCCore):
    def __init__(self, clk_freq, firmware=None, cpu_variant="minimal", rom_size=32*1024, ram_size=8*1024):
        platform = Platform()
        self.crg = Clock(platform)
        SoCCore.__init__(self, platform, clk_freq, cpu_type="vexriscv", cpu_variant=cpu_variant,
                         integrated_rom_size=rom_size, integrated_rom_init=firmware or [],
                         integrated_sram_size=ram_size, with_uart=False, with_timer=True,
                         ident="MiSTeward", ident_version=False)

        self.mister = Bus(platform.request("hps"))
        self.drive = Drive(platform.request("msc"), self.mister.wide, self.bus.address_width)
        self.comb += self.drive.mover.source.connect(self.mister.sink)
        self.bus.add_master(name="drive", master=self.drive.bus)
        self.input = Input(*(platform.request(name) for name in ("usbclk", "dev", "kbd", "mouse", "pad")))

        console = platform.request("console")
        self.uart = UART(tx_fifo_depth=16, rx_fifo_depth=16)
        if self.irq.enabled:
            self.irq.add("uart", use_loc_if_exists=True)
        self.comb += [
            console.tx_data.eq(self.uart.source.data),
            console.tx_valid.eq(self.uart.source.valid),
            self.uart.source.ready.eq(console.tx_ready),
            self.uart.sink.data.eq(console.rx_data),
            self.uart.sink.valid.eq(console.rx_valid),
            console.rx_ready.eq(self.uart.sink.ready),
        ]
