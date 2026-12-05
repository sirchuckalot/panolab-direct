# SPDX-License-Identifier: GPL-3.0-or-later
"""Native LiteX terminal functionality and non-blocking UART mirror tests."""
import unittest
from migen import Module, ClockDomain
from migen.sim import run_simulation
from litex.soc.cores.uart import UARTCrossover
from litex.soc.cores.video import video_data_layout
from litex.soc.interconnect import stream
from projects.prp.video_terminal import NativeTerminalMirror,load_terminal_font

class Harness(Module):
    def __init__(self,font):
        self.clock_domains.cd_sys=ClockDomain("sys")
        self.clock_domains.cd_video=ClockDomain("video")
        self.submodules.uart=UARTCrossover()
        self.pixels=stream.Endpoint(video_data_layout)
        self.submodules.mirror=NativeTerminalMirror(self.uart,self.pixels,font)
        # Exercise the exact board-owned pointer synchronizer adaptation.
        from litex.build.generic_platform import GenericPlatform
        from boards.pano_g2_rev_b.video import constrain_terminal_gray_cdc
        platform=GenericPlatform("sim",[])
        constrain_terminal_gray_cdc(platform,self.mirror.uart_cdc)
        # Simulation-only read port, never included in implementation.
        self.observe=self.mirror.terminal.term_mem.get_port(async_read=True,clock_domain="video")
        self.specials += self.observe

def transfer(d,byte):
    uart=d.uart
    for _ in range(64):
        if not (yield uart._txfull.status):break
        yield
    else:raise AssertionError("CPU UART TX blocked")
    yield uart._rxtx.wr_data.eq(byte)
    yield uart._rxtx.wr_stb.eq(1)
    yield
    yield uart._rxtx.wr_stb.eq(0)
    for _ in range(64):
        if not (yield uart.xover._rxempty.status):break
        yield
    else:raise AssertionError("remote UART RX blocked")
    actual=yield uart.xover._rxtx.rd_data
    yield uart.xover._rxtx.rd_stb.eq(1)
    yield
    yield uart.xover._rxtx.rd_stb.eq(0)
    yield
    return actual

class NativeTerminalTests(unittest.TestCase):
    def __init__(self,name,paths):
        super().__init__(name)
        self.font=load_terminal_font(paths)

    def test_text_written_by_native_terminal(self):
        d=Harness(self.font)
        self.assertEqual(d.mirror.terminal.visible_cols,100)
        def proc():
            yield d.pixels.ready.eq(1)
            # The startup clear takes 128*37 video cycles.
            for b in b"ABC":
                self.assertEqual((yield from transfer(d,b)),b)
            for _ in range(15500):yield
            for index,b in enumerate(b"ABC"):
                yield d.observe.adr.eq(index)
                yield
                self.assertEqual((yield d.observe.dat_r)&255,b)
        run_simulation(d,proc(),clocks={"sys":8,"video":25})

    def test_display_congestion_does_not_corrupt_binary_uart(self):
        d=Harness(self.font)
        def proc():
            yield d.pixels.ready.eq(0)
            saturated=False
            for b in list(range(256))*2:
                self.assertEqual((yield from transfer(d,b)),b)
                saturated |= not (yield d.mirror.uart_cdc.sink.ready)
            self.assertTrue(saturated,"test did not reach display FIFO congestion")
            self.assertEqual((yield d.uart.xover._rxempty.status),1)
        # Deliberately very slow video clock and no display consumption:
        # observe actual async FIFO congestion, not an assumed stall.
        run_simulation(d,proc(),clocks={"sys":8,"video":10000})

def suite(paths):
    return unittest.TestSuite(NativeTerminalTests(n,paths) for n in
        ("test_text_written_by_native_terminal",
         "test_display_congestion_does_not_corrupt_binary_uart"))
