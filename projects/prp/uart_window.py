# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded PRP host UART access using the native UARTCrossover CSR bank.

Only these explicitly designated registers are mapped. The application bus
never forwards an arbitrary host address, and the shared PMC is unchanged.
"""
import json
from migen import If, Case, Signal, Mux, FSM, NextState, NextValue
from litex.gen import LiteXModule
from litex.soc.interconnect import wishbone
from litex.soc.integration.soc import SoCCSRRegion
from litex.soc.integration import export
from shared.pmc.registers import CSR_BASE, CSR_PAGE_BYTES

APP_BASE=CSR_BASE+CSR_PAGE_BYTES
NAMES=("uart_xover_rxtx","uart_xover_txfull","uart_xover_rxempty",
       "uart_xover_txempty","uart_xover_rxfull")
CONSTANTS={"CONFIG_CSR_ALIGNMENT":32,"CONFIG_CSR_DATA_WIDTH":32,
           "CONFIG_BUS_ADDRESS_WIDTH":32}
APP_SIZE=4*len(NAMES)

def native_uart_maps(uart, native_base):
    """Generate native and bounded host maps from the actual CSR objects."""
    all_csrs=uart.get_csrs(sort=True)
    selected=[c for c in all_csrs if "uart_"+c.name in NAMES]
    if len(selected)!=len(NAMES) or any(c.size>32 for c in selected):
        raise ValueError("unexpected native UARTCrossover register selection")
    def regions(base,csrs):
        return {"uart":SoCCSRRegion(base,32,csrs)}
    native=json.loads(export.get_csr_json(csr_regions=regions(native_base,all_csrs),constants=CONSTANTS))["csr_registers"]
    remote_regions=regions(APP_BASE,selected)
    remote=json.loads(export.get_csr_json(csr_regions=remote_regions,constants=CONSTANTS))["csr_registers"]
    if set(remote)!=set(NAMES) or sorted(v["addr"] for v in remote.values())!=list(range(APP_BASE,APP_BASE+APP_SIZE,4)):
        raise ValueError("unexpected host CSR map")
    for name in NAMES:
        mode="rw" if name==NAMES[0] else "ro"
        if native[name]["size"]!=1 or remote[name]["size"]!=1 or native[name]["type"]!=mode or remote[name]["type"]!=mode:
            raise ValueError("unexpected native CSR size/type")
    return native,remote,export.get_csr_csv(csr_regions=remote_regions,constants=CONSTANTS)

class UARTWindow(LiteXModule):
    """Fixed-address adapter into one native application SoC Wishbone master."""
    def __init__(self,uart,native_base):
        native,remote,csv=native_uart_maps(uart,native_base)
        self.native_map={n:native[n] for n in NAMES}
        self.remote_map=remote
        self.remote_csv=csv
        self.bus=bus=wishbone.Interface(data_width=32,adr_width=30,addressing="word")
        self.master=master=wishbone.Interface.like(bus)
        selected=Signal()
        address=Signal.like(master.adr)
        saved_adr=Signal.like(master.adr)
        saved_data=Signal(32)
        saved_we=Signal()
        cases={}
        for name in NAMES:
            permitted=(bus.sel==15)
            if name==NAMES[0]:
                permitted=permitted & Mux(bus.we, (bus.dat_w[8:]==0) & ~uart.xover._txfull.status, ~uart.xover._rxempty.status)
            else:
                permitted=permitted & ~bus.we
            cases[(remote[name]["addr"]-APP_BASE)//4]=[
                selected.eq(permitted),address.eq(native[name]["addr"]//4)]
        self.comb += [
            selected.eq(0),address.eq(0),Case(bus.adr,cases),
            master.adr.eq(saved_adr),master.dat_w.eq(saved_data),
            master.we.eq(saved_we),master.sel.eq(15),
            master.cti.eq(0),master.bte.eq(0)]
        # Admission is latched once. A successful read of the last byte or
        # write filling a FIFO changes its status before native WB ACK.
        # Do not withdraw the admitted transaction on that status change.
        self.fsm=f=FSM(reset_state="IDLE")
        f.act("IDLE",
            If(bus.cyc & bus.stb,
                If(selected,NextValue(saved_adr,address),
                   NextValue(saved_data,bus.dat_w),NextValue(saved_we,bus.we),
                   NextState("FORWARD"))
                .Else(NextState("DENY"))))
        f.act("FORWARD",
            master.cyc.eq(bus.cyc & bus.stb),
            master.stb.eq(bus.cyc & bus.stb),
            bus.ack.eq(master.ack & bus.cyc & bus.stb),
            bus.err.eq(master.err & bus.cyc & bus.stb),
            bus.dat_r.eq(master.dat_r),
            If(~bus.cyc | ~bus.stb | master.ack | master.err,NextState("IDLE")))
        f.act("DENY",
            bus.ack.eq(bus.cyc & bus.stb),bus.dat_r.eq(0xffffffff),
            NextState("IDLE"))

from litex.soc.integration.soc_core import SoCCore

class PRPDevelopmentSoC(SoCCore):
    """Native SoC with a CSR-local arbitration point for the host window.

    Remote access must not participate in the CPU memory interconnect.
    Attach it only at the native CSR bridge's Wishbone slave, using
    native arbitration. CPU address map and CSR objects remain unchanged.
    """
    def add_csr_bridge(self,name="csr",origin=None,with_register=False):
        window=getattr(self,"uart_window",None)
        super().add_csr_bridge(name=name,origin=origin,
                               with_register=with_register or window is not None)
        if window is None:
            return
        if name!="csr" or self.bus.standard!="wishbone":
            raise ValueError("unexpected native CSR bridge")
        target=self.bus.slaves[name]
        if target is not self.csr_bridge.wishbone:
            raise ValueError("unexpected native CSR slave")
        cpu_csr=wishbone.Interface.like(target)
        self.bus.slaves[name]=cpu_csr
        self.csr_local_arbiter=wishbone.Arbiter([cpu_csr,window.master],target)
        self.csr_cpu_access=cpu_csr

def attach_uart_window(soc):
    # Preserve the native UART bank location established by the verified
    # BIOS fixture; the native exporter derives every actual register offset.
    if soc.csr.locs.get("uart") is None:
        soc.csr.add("uart",3)
    if soc.csr.locs["uart"]!=3:
        raise ValueError("unexpected application UART bank location")
    base=soc.mem_map["csr"]+soc.csr.address_map("uart",origin=True)
    soc.uart_window=window=UARTWindow(soc.uart,base)
    if not isinstance(soc,PRPDevelopmentSoC):
        raise ValueError("expected PRP CSR-local SoC")
    return window

def verify_final_uart_map(soc,window):
    actual=json.loads(export.get_csr_json(soc=soc,csr_regions=soc.csr_regions,
                      constants=soc.constants,mem_regions=soc.mem_regions))["csr_registers"]
    if any(actual.get(n)!=v for n,v in window.native_map.items()):
        raise ValueError("native final CSR map differs from bounded window")
