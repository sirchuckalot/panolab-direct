# SPDX-License-Identifier: GPL-3.0-or-later
"""Functional test of native crossover through the unchanged PMC router."""
import unittest
from migen import Module
from migen.sim import run_simulation
from litex.soc.cores.uart import UARTCrossover
from litex.soc.interconnect import wishbone, csr_bus
from shared.pmc.registers import PMCRegisters
from shared.pmc.management import ManagementBus
from projects.prp.uart_window import UARTWindow, APP_BASE, APP_SIZE, native_uart_maps

class Harness(Module):
    def __init__(self):
        self.submodules.uart=UARTCrossover(tx_fifo_depth=16,rx_fifo_depth=16)
        self.submodules.window=UARTWindow(self.uart,0xf0001800)
        self.remote=wishbone.Interface(data_width=32,adr_width=30)
        self.cpu=wishbone.Interface.like(self.remote)
        target=wishbone.Interface.like(self.remote)
        self.submodules.common=PMCRegisters(0x020000000001,0,2,2,(0,1,2))
        self.submodules.router=ManagementBus(self.remote,self.common.bus,
            app_bus=self.window.bus,app_base=APP_BASE,app_size=APP_SIZE,timeout_cycles=128)
        self.submodules.arbiter=wishbone.Arbiter([self.cpu,self.window.master],target)
        csr=csr_bus.Interface(data_width=32,address_width=14)
        self.submodules.bridge=wishbone.Wishbone2CSR(target,csr)
        self.submodules.bank=csr_bus.CSRBank(self.uart.get_csrs(sort=True),address=3,bus=csr,paging=0x800,ordering="big")
        self.native=native_uart_maps(self.uart,0xf0001800)[0]

def access(bus,addr,data=None,sel=15):
    yield bus.adr.eq(addr//4)
    yield bus.sel.eq(sel)
    yield bus.we.eq(data is not None)
    yield bus.dat_w.eq(0 if data is None else data)
    yield bus.cyc.eq(1)
    yield bus.stb.eq(1)
    yield
    for n in range(160):
        if (yield bus.ack):
            result=yield bus.dat_r
            break
        yield
    else: raise AssertionError("unbounded transaction")
    yield bus.cyc.eq(0)
    yield bus.stb.eq(0)
    yield
    yield
    return result

class UARTWindowTests(unittest.TestCase):
    def test_native_bidirectional_full_byte_range_and_denials(self):
        d=Harness()
        h=lambda n:d.window.remote_map["uart_xover_"+n]["addr"]
        c=lambda n:d.native["uart_"+n]["addr"]
        def proc():
            self.assertEqual((yield from access(d.remote,0)),0x10000)
            self.assertEqual((yield from access(d.remote,h("rxempty"))),1)
            self.assertEqual((yield from access(d.remote,h("rxtx"))),0xffffffff)
            for bad in (APP_BASE-4,APP_BASE+APP_SIZE,0xf0001800,0x40000000,0x10000000):
                self.assertEqual((yield from access(d.remote,bad)),0xffffffff)
            self.assertEqual((yield from access(d.remote,h("rxtx"),0x100)),0xffffffff)
            self.assertEqual((yield from access(d.remote,h("rxtx"),0xaa,sel=1)),0xffffffff)
            self.assertEqual((yield from access(d.remote,h("rxempty"),0)),0xffffffff)
            self.assertEqual((yield from access(d.cpu,c("rxempty"))),1)
            for byte in range(256):
                self.assertEqual((yield from access(d.remote,h("txfull"))),0)
                yield from access(d.remote,h("rxtx"),byte)
                self.assertEqual((yield from access(d.cpu,c("rxempty"))),0)
                self.assertEqual((yield from access(d.cpu,c("rxtx"))),byte)
                yield from access(d.cpu,c("ev_pending"),2)
                self.assertEqual((yield from access(d.cpu,c("rxempty"))),1)
                yield from access(d.cpu,c("rxtx"),255-byte)
                self.assertEqual((yield from access(d.remote,h("rxempty"))),0)
                self.assertEqual((yield from access(d.remote,h("rxtx"))),255-byte)
                self.assertEqual((yield from access(d.remote,h("rxempty"))),1)
            self.assertEqual((yield from access(d.remote,0)),0x10000)
        run_simulation(d,proc())

    def test_native_full_fifo_and_order(self):
        d=Harness()
        h=lambda n:d.window.remote_map["uart_xover_"+n]["addr"]
        c=lambda n:d.native["uart_"+n]["addr"]
        def proc():
            sent=[]
            for byte in range(40):
                if (yield from access(d.remote,h("txfull"))):
                    break
                yield from access(d.remote,h("rxtx"),byte)
                sent.append(byte)
            self.assertGreaterEqual(len(sent),16)
            self.assertLess(len(sent),40)
            self.assertEqual((yield from access(d.remote,h("rxtx"),0xff)),0xffffffff)
            for byte in sent:
                self.assertEqual((yield from access(d.cpu,c("rxempty"))),0)
                self.assertEqual((yield from access(d.cpu,c("rxtx"))),byte)
                yield from access(d.cpu,c("ev_pending"),2)
            self.assertEqual((yield from access(d.cpu,c("rxempty"))),1)
            self.assertEqual((yield from access(d.remote,h("txfull"))),0)
        run_simulation(d,proc())

    def test_stalled_native_master_quarantines_only_application(self):
        d=Module()
        d.submodules.uart=UARTCrossover()
        d.submodules.window=UARTWindow(d.uart,0xf0001800)
        d.remote=wishbone.Interface(data_width=32,adr_width=30)
        d.submodules.common=PMCRegisters(0x020000000001,0,2,2,(0,1,2))
        d.submodules.router=ManagementBus(d.remote,d.common.bus,
            app_bus=d.window.bus,app_base=APP_BASE,app_size=APP_SIZE,timeout_cycles=16)
        h=d.window.remote_map["uart_xover_rxempty"]["addr"]
        def proc():
            self.assertEqual((yield from access(d.remote,h)),0xffffffff)
            self.assertEqual((yield d.router.app_quarantined),1)
            self.assertEqual((yield d.window.master.cyc),0)
            # A late slave response cannot complete a subsequent app access.
            yield d.window.master.ack.eq(1)
            yield d.window.master.dat_r.eq(0x12345678)
            self.assertEqual((yield from access(d.remote,h)),0xffffffff)
            self.assertEqual((yield d.window.master.cyc),0)
            self.assertEqual((yield from access(d.remote,0)),0x10000)
        run_simulation(d,proc())

    def test_concurrent_csr_bridge_access(self):
        d=Harness()
        h=lambda n:d.window.remote_map["uart_xover_"+n]["addr"]
        c=lambda n:d.native["uart_"+n]["addr"]
        # Independent masters continuously access distinct CSR status
        # registers through the same native registered CSR bridge.
        def host():
            for _ in range(64):
                self.assertEqual((yield from access(d.remote,h("rxempty"))),1)
        def cpu():
            for _ in range(64):
                self.assertEqual((yield from access(d.cpu,c("txfull"))),0)
        run_simulation(d,[host(),cpu()])

    def test_actual_soc_final_map(self):
        from litex.build.generic_platform import GenericPlatform
        from projects.prp.qualification import create_native_soc
        from projects.prp.uart_window import attach_uart_window,verify_final_uart_map
        soc=create_native_soc(GenericPlatform("sim",[]),125_000_000)
        window=attach_uart_window(soc)
        soc.finalize()
        verify_final_uart_map(soc,window)
        self.assertEqual(set(soc.bus.masters),{"cpu_bus0","cpu_bus1"})
        self.assertIs(soc.bus.slaves["csr"],soc.csr_cpu_access)
        self.assertIsNot(soc.bus.slaves["csr"],soc.csr_bridge.wishbone)
        self.assertNotIn(window.master,soc.bus.masters.values())
        self.assertEqual(set(soc.bus.regions),{"rom","sram","main_ram","csr"})

if __name__=="__main__":
    unittest.main()
