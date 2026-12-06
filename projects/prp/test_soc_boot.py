# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent native processor boot fixture, not a product bus exposure."""
from pathlib import Path
import json
import os
import subprocess
from shared.source_registry import ROOT,digest,build_output

def simulate_boot(cfg,paths,out,build,firmware,create_native_soc,*,csr_local=False):
    from migen import ClockDomain
    from litex.build.generic_platform import GenericPlatform,Pins
    from litex.soc.interconnect import wishbone
    from litex.soc.integration import export
    out=build_output(out)
    build=build_output(build)
    out.mkdir(exist_ok=False)
    # The same actual processor and BIOS are exercised with idealized
    # simulation clocks. No emulation of the vendor PLL or physical timing.
    platform=GenericPlatform("sim",[
        ("sim_clk",0,Pins(1)),("sim_rst",0,Pins(1)),("sim_cpu_hold",0,Pins(1)),
        ("host_adr",0,Pins(30)),("host_wdata",0,Pins(32)),
        ("host_rdata",0,Pins(32)),("host_cyc",0,Pins(1)),
        ("host_we",0,Pins(1)),("host_ack",0,Pins(1)),("host_err",0,Pins(1)),
        ("host_rx_available",0,Pins(1))])
    binary=build/"software/bios/bios.bin"
    assert digest(binary)==firmware["sha256"]
    raw=binary.read_bytes()
    rom=raw+bytes(0x10000-len(raw))
    words=[int.from_bytes(rom[i:i+4],"little") for i in range(0,len(rom),4)]
    assert words==[int(l,16) for l in (build/"gateware/soc_reference_rom.init").read_text().splitlines()]
    soc=create_native_soc(platform,125_000_000,integrated_rom_init=words)
    soc.clock_domains.cd_sys=ClockDomain("sys")
    soc.comb += [soc.cd_sys.clk.eq(platform.request("sim_clk")),
                 soc.cd_sys.rst.eq(platform.request("sim_rst"))]
    # Test-only hold augments native controller CPU reset, allowing a
    # bounded bus memory check before CPU release. No product reset change.
    soc.comb += soc.cpu.reset.eq(soc.ctrl.soc_rst | soc.ctrl.cpu_rst |
                                 platform.request("sim_cpu_hold"))
    host=wishbone.Interface(data_width=32,adr_width=30,addressing="word")
    if csr_local:
        from projects.prp.uart_window import attach_uart_window,verify_final_uart_map,APP_BASE,APP_SIZE
        from shared.pmc.registers import PMCRegisters
        from shared.pmc.management import ManagementBus
        window=attach_uart_window(soc)
        soc.fixture_common=common=PMCRegisters(0x020000000001,0,2,2,(0,1,2))
        soc.fixture_router=ManagementBus(host,common.bus,app_bus=window.bus,
            app_base=APP_BASE,app_size=APP_SIZE)
    else:
        soc.bus.add_master(name="simulation_host",master=host)
    soc.comb += [host.adr.eq(platform.request("host_adr")),
                 host.dat_w.eq(platform.request("host_wdata")),
                 platform.request("host_rdata").eq(host.dat_r),
                 host.cyc.eq(platform.request("host_cyc")),
                 host.stb.eq(host.cyc),host.sel.eq(15),
                 host.we.eq(platform.request("host_we")),
                 platform.request("host_ack").eq(host.ack),
                 platform.request("host_err").eq(host.err)]
    # Observe FIFO availability without contending with CPU for empty reads.
    # Actual byte access remains through native Wishbone/CSR.
    soc.comb += platform.request("host_rx_available").eq(soc.uart.xover.rx_fifo.source.valid)
    soc.finalize()
    mapping=json.loads(export.get_csr_json(soc=soc,csr_regions=soc.csr_regions,
                                        constants=soc.constants,mem_regions=soc.mem_regions))
    retained=json.loads((build/"csr.json").read_text())
    assert mapping["csr_registers"]==retained["csr_registers"]
    assert mapping["memories"]==retained["memories"]
    for name in ("uart_xover_rxtx","uart_xover_rxempty"):
        assert name in mapping["csr_registers"]
    if csr_local:
        verify_final_uart_map(soc,window)
        assert set(soc.bus.masters)=={"cpu_bus0","cpu_bus1"}
        rxempty=window.remote_map["uart_xover_rxempty"]["addr"]//4
        rxtx=window.remote_map["uart_xover_rxtx"]["addr"]//4
    else:
        rxempty=mapping["csr_registers"]["uart_xover_rxempty"]["addr"]//4
        rxtx=mapping["csr_registers"]["uart_xover_rxtx"]["addr"]//4
    f=soc.get_fragment()
    platform.finalize(f)
    cwd=Path.cwd()
    try:
        os.chdir(out)
        platform.get_verilog(f,name="soc_boot_sim").write("soc_boot_sim.v")
    finally:
        os.chdir(cwd)
    cpu=paths["pythondata-cpu-vexriscv"]/"pythondata_cpu_vexriscv/verilog/VexRiscv.v"
    assert [Path(x[0]).resolve() for x in platform.sources]==[cpu.resolve()]
    # Bounded host-side CSR reads exercise the native crossover, not a
    # test-only UART datapath. The additional Wishbone master exists only
    # in this independent simulation fixture.
    memory_checks=" expect_word(30'h00000000,32'h%08x);\n expect_word(30'h00003fff,32'h00000000);\n write_word(30'h04000000,32'h01234567);\n write_word(30'h04000fff,32'h89abcdef);\n write_word(30'h10000000,32'h76543210);\n write_word(30'h10007fff,32'hfedcba98);\n expect_word(30'h04000000,32'h01234567);\n expect_word(30'h04000fff,32'h89abcdef);\n expect_word(30'h10000000,32'h76543210);\n expect_word(30'h10007fff,32'hfedcba98);\n write_word(30'h04000000,0);\n write_word(30'h04000fff,0);\n write_word(30'h10000000,0);\n write_word(30'h10007fff,0);\n $display(\"NATIVE_MEMORY_BOUNDARY_PASS\");\n"%words[0]
    tb="""\x60timescale 1ns/1ps
module tb;
reg sim_clk=0, sim_rst=1, sim_cpu_hold=1;
always #4 sim_clk=~sim_clk;
reg [29:0] host_adr=0;
reg [31:0] host_wdata=0;
wire [31:0] host_rdata;
reg host_cyc=0,host_we=0;
wire host_ack,host_err,host_rx_available;
soc_boot_sim dut(.sim_clk(sim_clk),.sim_rst(sim_rst),.sim_cpu_hold(sim_cpu_hold),.host_adr(host_adr),
.host_wdata(host_wdata),.host_rdata(host_rdata),.host_cyc(host_cyc),
.host_we(host_we),.host_ack(host_ack),.host_err(host_err),.host_rx_available(host_rx_available));
reg [31:0] value;
integer i, bytes=0, cycles=0;
integer progress;
initial progress=$fopen("progress.log","w");
always @(posedge sim_clk) begin
 cycles=cycles+1;
 if(cycles%%100000==0) begin
  $fdisplay(progress,"cycles=%%0d bytes=%%0d",cycles,bytes);
  $fflush(progress);
 end
end
reg [8*32-1:0] history=0;
task read_word(input [29:0] addr, output [31:0] result);
integer k;
begin
 @(negedge sim_clk);host_adr=addr;host_cyc=1;host_we=0;
 k=0;
 @(posedge sim_clk);
 while(!host_ack && !host_err && k<200) begin
  @(posedge sim_clk); k=k+1;
 end
 if(host_ack !== 1 || host_err !== 0) $fatal(1,"host read failed");
 result=host_rdata;
 @(negedge sim_clk);host_cyc=0;
 @(posedge sim_clk);
end
endtask
task write_word(input [29:0] addr,input [31:0] data);
integer k;
begin
 @(negedge sim_clk);host_adr=addr;host_wdata=data;host_cyc=1;host_we=1;
 k=0;
 @(posedge sim_clk);
 while(!host_ack && !host_err && k<200) begin
  @(posedge sim_clk); k=k+1;
 end
 if(host_ack !== 1 || host_err !== 0) $fatal(1,"host write failed");
 @(negedge sim_clk);host_cyc=0;host_we=0;
 @(posedge sim_clk);
end
endtask
task expect_word(input [29:0] addr,input [31:0] expected);
reg [31:0] actual;
begin
 read_word(addr,actual);
 if(actual !== expected) $fatal(1,"memory mismatch addr=%%h expected=%%h actual=%%h",addr,expected,actual);
end
endtask
initial begin
 repeat(20) @(negedge sim_clk);
 sim_rst=0;
 repeat(4) @(posedge sim_clk);
%s
 @(negedge sim_clk); sim_cpu_hold=0;
 for(i=0;i<5000000;i=i+1) begin
  if(host_rx_available === 1) begin
   read_word(30'h%08x,value);
   if(value[0] !== 0) $fatal(1,"FIFO availability inconsistent");
   read_word(30'h%08x,value);
   $write("%%c",value[7:0]);bytes=bytes+1;
   history={history[8*31-1:0],value[7:0]};
   if(history[8*10-1:0]=="Memtest KO") $fatal(1,"native BIOS memory test failed");
   if(history[8*10-1:0]=="Memtest OK") begin
    $display("\\nBIOS_STARTUP_MEMTEST_PASS bytes=%%0d",bytes);
    $finish;
   end
  end
  repeat(4) @(posedge sim_clk);
 end
 $fatal(1,"bounded BIOS startup timeout bytes=%%0d",bytes);
end
initial begin
 #160000000;
 $fatal(1,"simulation deadline");
end
endmodule
"""%((" expect_word(30'h00000000,32'h00010000);\n"
       " expect_word(30'h10000000,32'hffffffff);\n"
       ' $display("BOUNDED_CSR_ONLY_PASS");') if csr_local else memory_checks,rxempty,rxtx)
    (out/"tb.v").write_text(tb)
    # Compiled native RTL simulation is deliberately used for the long
    # firmware run: Icarus 12.0 demonstrated correct startup/CRC and
    # memory accesses but cannot finish this full marker within 45 s.
    # Keep all diagnostics; no warning is hidden or product HDL edited.
    with (out/"compile.log").open("w") as log:
        subprocess.run(["verilator","--binary","--timing","--top-module","tb",
                        "-j","2","-Wno-fatal","--Mdir","obj_dir",
                        "soc_boot_sim.v",str(cpu),"tb.v"],cwd=out,
                       stdout=log,stderr=log,check=True,timeout=90)
    with (out/"boot.log").open("w") as log:
        subprocess.run(["./obj_dir/Vtb"],cwd=out,stdout=log,stderr=log,
                       check=True,timeout=45)
    result=(out/"boot.log").read_text()
    assert all(x in result for x in (("BOUNDED_CSR_ONLY_PASS" if csr_local else "NATIVE_MEMORY_BOUNDARY_PASS"),"BIOS_STARTUP_MEMTEST_PASS","Build your hardware, easily!","BIOS CRC passed","LiteX git sha1:","MAIN RAM","128.0KiB","Memtest at 0x40000000","Memtest OK")),result
    evidence={"status":"CSR_LOCAL_NATIVE_BIOS_MEMTEST_PASS" if csr_local else "INDEPENDENT_NATIVE_BIOS_STARTUP_MEMTEST_PASS",
              "bios_sha256":firmware["sha256"],"cpu_sha256":digest(cpu),
              "log_sha256":digest(out/"boot.log"),
              "simulation_rtl_sha256":digest(out/"soc_boot_sim.v"),
              "testbench_sha256":digest(out/"tb.v"),"compile_log_sha256":digest(out/"compile.log"),
              "progress_sha256":digest(out/"progress.log"),"simulator":"Verilator compiled RTL (two-state)",
              "limitations":["Idealized sys clock/reset; fixture PMC register/router only; no physical Ethernet, video or timing" if csr_local else "Idealized sys clock/reset; no PMC, physical video, or physical timing",
              "Actual CPU startup and native main-RAM self-test observed through bounded CSR-only router, no fixture memory master; console prompt and software loading remain open" if csr_local else "Native ROM and SRAM/main RAM boundary read/write tested via fixture master; CPU startup banner observed. Native main-RAM self-test must pass; console prompt and software loading remain open"]}
    (out/"evidence.json").write_text(json.dumps(evidence,indent=2,sort_keys=True)+"\n")
    print(result)

def test_registered_memory_access():
    """Native SRAM adapter: byte enables, successive beats, and abort drain."""
    from types import SimpleNamespace
    from litex.gen import LiteXModule
    from litex.soc.interconnect import wishbone
    from migen.sim import run_simulation
    from projects.prp.qualification import register_integrated_memory

    class Harness(LiteXModule):
        def __init__(self):
            self.bus=SimpleNamespace(slaves={})
            for name in ("rom","sram"):
                init = [0xFEDCBA98] + [0]*15 if name == "rom" else [0]*16
                ram=wishbone.SRAM(64, read_only=(name=="rom"), init=init)
                setattr(self,name,ram)
                self.bus.slaves[name]=ram.bus
            register_integrated_memory(self)
    d=Harness()
    bus=d.bus.slaves["sram"]
    target=d.sram.bus
    count=[0]
    def access(addr,data=None,sel=15):
        yield bus.adr.eq(addr)
        yield bus.dat_w.eq(0 if data is None else data)
        yield bus.sel.eq(sel)
        yield bus.we.eq(data is not None)
        yield bus.stb.eq(1)
        yield
        for _ in range(12):
            if (yield bus.err):
                raise AssertionError("unexpected native RAM error")
            if (yield bus.ack):
                return (yield bus.dat_r)
            yield
        raise AssertionError("missing registered response")

    def proc():
        nonlocal bus
        yield bus.cyc.eq(1)
        yield from access(0,0x11223344)
        # CYC and STB stay asserted across these distinct beats.
        yield from access(0,0xAABBCCDD,5)
        assert (yield from access(0))==0x11BB33DD
        yield from access(1,0x76543210)
        assert (yield from access(1))==0x76543210
        yield bus.cyc.eq(0)
        yield bus.stb.eq(0)
        for _ in range(4):yield
        assert count[0]==5,count
        # Withdraw an already admitted read during its downstream issue.
        yield bus.adr.eq(1)
        yield bus.we.eq(0)
        yield bus.cyc.eq(1)
        yield bus.stb.eq(1)
        for _ in range(5):
            yield
            if (yield target.cyc):break
        else:raise AssertionError("request never reached native RAM")
        yield bus.cyc.eq(0)
        yield bus.stb.eq(0)
        for _ in range(5):
            yield
            assert not (yield bus.ack) and not (yield bus.err)
        assert count[0]==6,count
        yield bus.cyc.eq(1)
        assert (yield from access(0))==0x11BB33DD
        yield bus.cyc.eq(0)
        yield bus.stb.eq(0)
        for _ in range(4):yield
        assert count[0]==7,count

        bus = d.bus.slaves["rom"]
        yield bus.cyc.eq(1)
        assert (yield from access(0)) == 0xFEDCBA98
        yield from access(0, 0)
        assert (yield from access(0)) == 0xFEDCBA98
        yield bus.cyc.eq(0)
        yield bus.stb.eq(0)
        yield

    from migen.sim import passive
    @passive
    def observe():
        while True:
            if (yield target.cyc) and (yield target.stb):count[0]+=1
            yield
    run_simulation(d,[proc(),observe()])
    print("REGISTERED_NATIVE_MEMORY_ACCESS=PASS ROM read-only; seven single-beat SRAM issues")


    from projects.prp.qualification import banked_main_ram, registered_memory_access

    bank_words = 8192
    initial = [0x12000000 + address for address in range(4 * bank_words)]
    ram = banked_main_ram(wishbone.Interface, initial)
    assert all(bank.mem.depth == bank_words for bank in ram.banks)
    assert [bank.mem.init[0] for bank in ram.banks] == initial[::bank_words]
    ram.init_contents([])
    assert all(bank.mem.init == [] for bank in ram.banks)
    ram.init_contents(initial)

    bus = ram.bus
    issues = []
    phases = {phase: ram.access.fsm.ongoing(phase)
              for phase in ("ISSUE", "CAPTURE", "RESPONSE")}

    @passive
    def observe_banks():
        while True:
            selected = []
            for index, bank in enumerate(ram.banks):
                if (yield bank.bus.cyc):
                    assert (yield bank.bus.stb)
                    selected.append(index)
            assert len(selected) <= 1
            issues.extend(selected)
            assert not ((yield bus.ack) and (yield bus.err))
            if (yield bus.ack) or (yield bus.err):
                assert (yield phases["RESPONSE"])
                assert (yield bus.cyc) and (yield bus.stb)
            yield

    def request(address, data=None, sel=15):
        yield bus.adr.eq(address)
        yield bus.dat_w.eq(0 if data is None else data)
        yield bus.sel.eq(sel)
        yield bus.we.eq(data is not None)
        yield bus.cyc.eq(1)
        yield bus.stb.eq(1)
        yield

    def transfer(address, data=None, sel=15):
        before = len(issues)
        yield from request(address, data, sel)
        for _ in range(4):
            assert not (yield bus.err)
            if (yield bus.ack):
                assert issues[before:] == [address // bank_words]
                return (yield bus.dat_r)
            yield
        raise AssertionError("missing banked RAM response")

    def idle():
        yield bus.cyc.eq(0)
        yield bus.stb.eq(0)
        for _ in range(4):
            yield
            assert not (yield bus.ack) and not (yield bus.err)

    def exercise_banks():
        edges = [0, 4 * bank_words - 1]
        for boundary in range(bank_words, 4 * bank_words, bank_words):
            edges.extend((boundary - 1, boundary))
        edges.sort()
        for address in edges + edges[::-1]:
            assert (yield from transfer(address)) == initial[address]

        for index in range(4):
            yield from transfer(index * bank_words, 0x11223344 + index)
        yield from transfer(2 * bank_words, 0xAABBCCDD, 5)
        yield from transfer(2 * bank_words, 0xFFFFFFFF, 0)
        for index in range(4):
            expected = 0x11BB33DD if index == 2 else 0x11223344 + index
            assert (yield from transfer(index * bank_words)) == expected
        yield from idle()

        for index, phase in enumerate(phases):
            before = len(issues)
            yield from request(index * bank_words + 1, 0x12345678)
            for _ in range(4):
                if (yield phases[phase]):
                    break
                yield
            else:
                raise AssertionError(f"request did not reach {phase}")
            yield from idle()
            assert issues[before:] == [index]
            assert (yield from transfer(3 * bank_words)) == 0x11223347
            assert (yield from transfer(index * bank_words + 1)) == 0x12345678
            yield from idle()

    run_simulation(ram, [exercise_banks(), observe_banks()])

    # Inject each native termination combination without changing SRAM behavior.
    targets = [wishbone.Interface() for _ in range(4)]
    adapter = registered_memory_access(*targets, bank_word_bits=13)
    bus = adapter.bus

    def exercise_termination():
        for index, (ack, err) in enumerate(((1, 0), (0, 0), (0, 1), (1, 1))):
            target = targets[index]
            yield from request(index * bank_words)
            for _ in range(4):
                if (yield target.cyc):
                    break
                yield
            else:
                raise AssertionError(f"request never reached bank {index}")
            assert not (yield bus.ack) and not (yield bus.err)
            yield target.ack.eq(ack)
            yield target.err.eq(err)
            yield target.dat_r.eq(0xABCD0000 + index)
            yield
            assert not (yield target.cyc)
            assert not (yield bus.ack) and not (yield bus.err)
            yield
            assert (yield bus.ack) == (ack and not err)
            assert (yield bus.err) == (err or not ack)
            assert (yield bus.dat_r) == 0xABCD0000 + index
            yield from idle()

    run_simulation(adapter, exercise_termination())
    print("BANKED_NATIVE_MAIN_RAM=PASS boundaries, init, byte writes, isolation, aborts, ACK/ERR")
