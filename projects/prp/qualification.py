# SPDX-License-Identifier: GPL-3.0-or-later
"""PRP offline and real-device source qualification; never deploy fixtures.

Integration derived from projects/pmc/qualification.py at inherited PMC
c1216032cc4bbb9a7807cdfcb8cb871548cd61d6; uses the unchanged shared PMC
and board-owned clock, PHY and ICAP adapters. No dependency on projects/pmc.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tomllib
import unittest

from shared.source_registry import ROOT, resolve, load_project, digest, launch, build_output

MANIFEST = ROOT / "projects/prp/project.toml"

def audit_imports(paths, cfg, allow_cpu=False, firmware_overlay=None):
    packages = {"migen":"migen", "litex":"litex", "liteeth":"liteeth",
                "litex_boards":"litex-boards"}
    allowed = tuple(ROOT / root for root in cfg["source_roots"])
    for name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if not file:
            continue
        p = Path(file).resolve()
        prefix = name.split(".")[0]
        if prefix in packages and not p.is_relative_to(paths[packages[prefix]]):
            raise ValueError(f"undeclared FPGA library import: {name}: {p}")
        if allow_cpu and prefix=="pythondata_cpu_vexriscv" and p.is_relative_to(paths["pythondata-cpu-vexriscv"]):
            continue
        if firmware_overlay is not None:
            if prefix=="pythondata_software_compiler_rt" and p.is_relative_to(paths["pythondata-software-compiler-rt"]):
                continue
            if prefix=="pythondata_software_picolibc" and p==firmware_overlay/"pythondata_software_picolibc/__init__.py":
                continue
        if prefix.startswith("pythondata_") or prefix == "litespi":
            raise ValueError(f"unexpected firmware/CPU/flash dependency: {name}")
        if prefix in ("shared","boards","projects") and p != ROOT/"shared/source_registry.py":
            if not any(p.is_relative_to(x) for x in allowed):
                raise ValueError(f"undeclared PanoLab source: {name}: {p}")

def volatile_device_identity(path):
    """Read a private owner-identified device input; never admit ICAP or flash writes."""
    import re
    from projects.prp.device_config import allocate_macs
    path = build_output(path)
    if not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError("device configuration must be a private build input")
    device = json.loads(path.read_text())
    if device.get("schema") != 1 or device.get("target") != "pano_g2_rev_b":
        raise ValueError("incorrect device configuration target")
    if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", device["serial"]):
        raise ValueError("invalid physical label serial")
    def mac(name):
        value = device[name]
        if not re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", value):
            raise ValueError("invalid MAC encoding")
        return int(value.replace(":", ""), 16)
    allocated = allocate_macs(mac("factory_mac"))
    if allocated != tuple(mac(n) for n in ("management_mac", "application_a_mac", "application_b_mac")):
        raise ValueError("incorrect device MAC allocation")
    if device["label_derived_stock_register_fields"]["board_id_from_rev_b_mapping"] != "0x08010000":
        raise ValueError("incorrect Rev B board identifier")
    if device["physical_observation"]["fpga_normalized_idcode"] != "0x0401d093":
        raise ValueError("incorrect target FPGA")
    return {"management_mac": allocated[0], "board_id": 0x08010000}


def device_icap_layout(path, device_config):
    """Explicit real-device layout candidate, not flash programming admission."""
    path = build_output(path)
    if not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError("ICAP layout must be a private build input")
    identity = volatile_device_identity(device_config)
    device = json.loads(build_output(device_config).read_text())
    layout = json.loads(path.read_text())
    if (layout.get("schema"), layout.get("target"), layout.get("status")) != (
            1, "pano_g2_rev_b", "offline-layout-candidate-not-programming-admission"):
        raise ValueError("expected explicit real-device layout candidate")
    if (layout.get("flash_bytes"), layout.get("erase_bytes"), layout.get("page_bytes"),
            layout.get("jedec"), layout.get("primary_slot")) != (0x1000000, 0x40000, 256, "202018", 0):
        raise ValueError("incorrect Rev B flash geometry or primary slot")
    if layout.get("original_backup_sha256") != device.get("flash_backup_sha256"):
        raise ValueError("layout is not bound to this device backup")
    protected = layout["protected_identity"]
    if (protected["start"], protected["end_exclusive"]) != (0x8c0000, 0x900000):
        raise ValueError("incorrect protected identity region")
    if layout.get("boot_evidence", {}).get("previous_slot0_readback_verified") is not True:
        raise ValueError("missing prior same-unit primary programming evidence")
    if not isinstance(layout.get("slots"), list) or len(layout["slots"]) != 3:
        raise ValueError("exactly three slots required")
    slots = {}
    extents = []
    for region in layout["slots"]:
        slot, start, end = (region[k] for k in ("slot", "start", "end_exclusive"))
        if (any(type(x) is not int for x in (slot, start, end)) or slot not in (0, 1, 2)
                or slot in slots or not 0 <= start < end <= 0x1000000
                or start % 0x40000 or end % 0x40000
                or (start < 0x900000 and end > 0x8c0000)
                or any(start < b and end > a for a,b in extents)
                or any(start < b and end > a for a,b in layout["untouched_extents"])
                or end-start < layout["intermediate_payload_bytes"][slot]):
            raise ValueError("invalid or overlapping ICAP image extent")
        slots[slot] = start
        extents.append((start,end))
    if slots[0] != layout["boot_evidence"]["previous_slot0_start"]:
        raise ValueError("primary location differs from same-unit boot evidence")
    # M25P128 24-bit FAST_READ; the BSP emits GENERAL1/2 destination and
    # GENERAL3/4 primary fallback. No startup command is added.
    return slots, 0x0b, digest(path)


def build(cfg, paths, out, *, icap_fixture=False, slot=0, device_config=None, icap_layout=None):
    application_fixture = False
    from litex.gen import LiteXModule
    from litex_boards.platforms.pano_logic_g2 import Platform
    from boards.pano_g2_rev_b.bsp import attach_g2_management
    if cfg["board"] != "pano_g2_rev_b" or cfg["fpga"] != "xc6slx150-2-fgg484":
        raise ValueError("unsupported PRP target")
    out = build_output(out)
    out.mkdir(parents=True, exist_ok=False)
    if cfg["name"] != "prp" or cfg["fixture"]["image_slot"] != 0 or cfg["fixture"]["qualified_slots"] != [0, 1, 2]:
        raise ValueError("expected PRP Slot 0 offline fixture")
    if type(slot) is not int or slot not in (0, 1):
        raise ValueError("unsupported offline slot")
    fixture = dict(cfg["fixture"])
    if fixture["management_mac"] != 0x020000000001 or fixture["board_id"] != 0 or fixture["image_id"] != 0:
        raise ValueError("offline candidate only: fixed synthetic identity required")
    if device_config is not None:
        if icap_fixture:
            raise ValueError("never combine real identity with synthetic ICAP addresses")
        fixture.update(volatile_device_identity(device_config))
        fixture.pop("icap_slot_addresses", None)
        fixture.pop("icap_spi_read_opcode", None)
    fixture["image_slot"] = fixture["image_id"] = slot
    freq = fixture["sys_clk_freq"]
    platform = Platform(revision="b")
    if platform.device != cfg["fpga"] or freq != 125_000_000:
        raise ValueError("unexpected device/clock")
    top = LiteXModule()
    slots = ({int(k):v for k,v in fixture["icap_slot_addresses"].items()}
             if icap_fixture else None)
    opcode = fixture["icap_spi_read_opcode"] if icap_fixture else None
    layout_hash = None
    if icap_layout is not None:
        if device_config is None or icap_fixture:
            raise ValueError("real-device ICAP requires private identity and no synthetic fixture")
        slots, opcode, layout_hash = device_icap_layout(icap_layout, device_config)
    attach_g2_management(top, platform, freq=freq,
        management_mac=fixture["management_mac"], board_id=fixture["board_id"],
        image_id=fixture["image_id"], image_slot=fixture["image_slot"],
        qualified_slots=tuple(fixture["qualified_slots"]),
        application_mac=None, slots=slots,
        spi_read_opcode=opcode)
    if slot == 1:
        attach_colorbars(top, platform, freq)
    (out/"csr.csv").write_text(top.pmc.csr_csv())
    platform.build(top, build_dir=str(out/"gateware"), build_name="pmc", run=False)
    audit_imports(paths, cfg)
    # Verify the intended reference/PHY clock targets actually reached UCF.
    ucf = (out/"gateware/pmc.ucf").read_text()
    for name,period in (("clk125",8.0),("eth_clocks_rx",8.0),("eth_clocks_tx",40.0),("eth_tx_clk",8.0)):
        if f'PERIOD "PRD{name}" {period} ns' not in ucf:
            raise ValueError(f"missing generated clock period: {name}")
    if ucf.count('TNM = "pmc_g2_rx_inputs";') != 10 or 'OFFSET = IN 2 ns VALID 2 ns BEFORE "eth_clocks_rx" RISING;' not in ucf:
        raise ValueError("missing G2 reference receive timing constraint")
    for group, count in (("pmc_g2_mii_outputs",5),("pmc_g2_gmii_upper",4),("pmc_g2_gtx_ref",1)):
        if ucf.count(f'TNM = "{group}";') != count:
            raise ValueError("missing G2 transmit pin group")
    for constraint in (
            'TIMEGRP "pmc_g2_gmii_outputs" = "pmc_g2_mii_outputs" "pmc_g2_gmii_upper" "pmc_g2_gtx_ref";',
            'TIMEGRP "pmc_g2_mii_outputs" OFFSET = OUT 25 ns AFTER "eth_clocks_tx" RISING;',
            'TIMEGRP "pmc_g2_gmii_outputs" OFFSET = OUT AFTER "eth_clocks_rx" REFERENCE_PIN "eth_clocks_gtx" RISING;'):
        if constraint not in ucf:
            raise ValueError("missing G2 reference transmit timing statement")
    if "crg_clkin_signal" in ucf or 'TIGsys_clk' in ucf:
        raise ValueError("unexpected legacy PLL false-path constraint")
    import re
    rx_targets = re.findall(r'^INST "([A-Za-z0-9_]*capture_rx_er)" AREA_GROUP = "prp_rx_er_capture";$', ucf, re.M)
    if len(rx_targets) != 1 or ucf.count('AREA_GROUP "prp_rx_er_capture" RANGE = SLICE_X26Y20:SLICE_X27Y22;') != 1:
        raise ValueError("missing RX_ER placement trial constraint")
    rtl = (out/"gateware/pmc.v").read_text()
    if not re.search(r'\breg\s+' + re.escape(rx_targets[0]) + r'\b', rtl) or not re.search(r'\b' + re.escape(rx_targets[0]) + r'\s*<=\s*eth_rx_er\s*;', rtl):
        raise ValueError("RX_ER placement does not target the capture register")
    check_icap_source(ucf, rtl, slots is not None)
    if slot == 1:
        check_video_source(ucf, rtl)
    # Only local source generation; never invoke ISE or a programmer here.
    artifacts = {}
    for rel in cfg["artifacts"]:
        if rel == "source-evidence.json":
            continue
        file = out/rel
        if not file.is_file() or not file.stat().st_size:
            raise ValueError(f"missing output {rel}")
        artifacts[rel] = {"bytes":file.stat().st_size,"sha256":digest(file)}
    inputs = {}
    for rel in cfg["source_roots"] + cfg["platform_inputs"] + cfg["license_files"]:
        p = ROOT/rel
        if not p.exists():
            raise ValueError(f"missing declared input: {rel}")
        files = sorted(p.rglob("*")) if p.is_dir() else [p]
        for f in files:
            if f.is_symlink():
                raise ValueError(f"unexpected source symlink: {f}")
            if f.is_file() and "__pycache__" not in f.parts:
                inputs[f.relative_to(ROOT).as_posix()] = digest(f)
    evidence = {"status":("device-specific-icap-source-only-unqualified" if icap_layout else
                          "device-specific-volatile-source-only-unqualified" if device_config else
                          "source-only-unqualified-never-deploy"), "project":cfg["name"],
        "fpga":platform.device, "fixture":fixture, "icap_fixture":icap_fixture,
        "application_fixture":application_fixture, "video_fixture":slot == 1,
        "icap_enabled":slots is not None, "icap_layout_sha256":layout_hash,
        "icap_slot_addresses":slots, "icap_spi_read_opcode":opcode,
        "python":sys.version.split()[0], "inputs":inputs,
        "snapshots":{name:{"revision":tomllib.loads((p.parent/"upstream.toml").read_text())["revision"],
                          "manifest_sha256":digest(p.parent/"files.sha256")}
                      for name,p in paths.items()},
        "artifacts":artifacts}
    (out/"source-evidence.json").write_text(json.dumps(evidence,indent=2,sort_keys=True)+"\n")
    print(f"PRP_SLOT{slot}_OFFLINE_SOURCE_BUILD=PASS", out)

def check_icap_source(ucf, rtl, enabled):
    if enabled:
        if "ICAP_SPARTAN6" not in rtl or "ICAPE2" in rtl or "ICAPE3" in rtl:
            raise ValueError("incorrect Spartan-6 ICAP primitive")
        if 'PERIOD "PRDspartan6icap_pmc_icap_clk" 128.0 ns' not in ucf:
            raise ValueError("missing ICAP clock period")
        for i in range(16):
            if f'NET "spartan6icap_word({i})" MAXDELAY = 2 ns;' not in ucf:
                raise ValueError("missing ICAP data route constraint")
        if 'NET "spartan6icap_ce" MAXDELAY = 2 ns;' not in ucf:
            raise ValueError("missing ICAP CE route constraint")
        for constraint in (
                'INST "spartan6icap_word*" AREA_GROUP = "pmc_icap_launch";',
                'INST "spartan6icap_ce*" AREA_GROUP = "pmc_icap_launch";',
                'AREA_GROUP "pmc_icap_launch" RANGE = SLICE_X120Y2:SLICE_X127Y15;'):
            if constraint not in ucf:
                raise ValueError("missing ICAP launch placement constraint")


    elif "ICAP_SPARTAN6" in rtl:
        raise ValueError("ICAP must be absent from ordinary source fixture")


def attach_colorbars(top, platform, freq):
    """Identical native colorbar/board integration for isolated and combined fixtures."""
    from migen import ClockDomainsRenamer
    from litex.soc.cores.video import VideoTimingGenerator, ColorBarsPattern
    from boards.pano_g2_rev_b.video import G2DVI, MODE
    ref=platform.lookup_request("clk125")
    rst_n=platform.lookup_request("rst_n")
    # Address is an explicit synthetic qualification input; not measured.
    top.dvi=G2DVI(platform,ref,~rst_n,0x75)
    top.vtg=ClockDomainsRenamer("video")(VideoTimingGenerator(MODE))
    top.bars=ClockDomainsRenamer("video")(ColorBarsPattern())
    top.comb += [top.vtg.source.connect(top.bars.vtg_sink),
                 top.bars.source.connect(top.dvi.sink)]

def check_video_source(ucf, rtl):
    if ucf.count('TNM = "prp_dvi_ddr_outputs";')!=17:
        raise ValueError("missing video output group")
    if 'TIMEGRP "prp_dvi_ddr_outputs" OFFSET = OUT AFTER "clk125" REFERENCE_PIN "prp_dvi_clk_p" RISING;' not in ucf:
        raise ValueError("missing video source-synchronous report view")
    import re
    matches=re.findall(r'^NET "([A-Za-z0-9_]*g2_video_async_reset)" TIG;$',ucf,re.M)
    if len(matches)!=1:
        raise ValueError("missing exact asynchronous reset preset constraint")
    net=matches[0]
    if rtl.count(f".PRE ({net})")!=2 or len(re.findall(r"\b"+re.escape(net)+r"\b",rtl))!=4:
        raise ValueError("async reset net must drive only two preset inputs")
    video_ddr = [block for block in re.findall(r'ODDR2 #\(.*?\n\);', rtl, re.S) if re.search(r'\.Q\s*\(prp_dvi_', block)]
    if len(video_ddr)!=17 or any('.DDR_ALIGNMENT ("C0")' not in block for block in video_ddr):
        raise ValueError("missing native video DDR outputs")
    for name in ("video_clk","video90_clk"):
        if f'PERIOD "PRD{name}" 25.0 ns' not in ucf:
            raise ValueError("missing video clock constraint")

def build_video_reference(cfg, paths, out):
    """Independent board-only source fixture, not a combined PRP image."""
    from migen import ClockDomainsRenamer
    from litex.gen import LiteXModule
    from litex_boards.platforms.pano_logic_g2 import Platform
    from litex.soc.cores.video import VideoTimingGenerator, ColorBarsPattern
    from boards.pano_g2_rev_b.bsp import RescueClock
    from boards.pano_g2_rev_b.video import G2DVI, MODE
    out = build_output(out)
    out.mkdir(parents=True,exist_ok=False)
    platform=Platform(revision="b")
    top=LiteXModule()
    top.crg=RescueClock(platform,125_000_000,legacy_pll_false_path=False)
    ref=platform.lookup_request("clk125")
    rst_n=platform.lookup_request("rst_n")
    platform.add_period_constraint(ref,8.0)
    attach_colorbars(top, platform,125_000_000)
    platform.build(top,build_dir=str(out),build_name="video_reference",run=False)
    audit_imports(paths,cfg)
    ucf=(out/"video_reference.ucf").read_text()
    check_video_source(ucf,(out/"video_reference.v").read_text())
    evidence={"status":"source-only-unqualified-never-deploy","board":cfg["board"],
              "fpga":platform.device,"mode":MODE,"candidate_address":0x75,
              "artifacts":{n:{"bytes":(out/n).stat().st_size,"sha256":digest(out/n)}
                           for n in ("video_reference.v","video_reference.ucf")},
              "inputs":{f:digest(ROOT/f) for f in ("boards/pano_g2_rev_b/bsp.py","boards/pano_g2_rev_b/video.py","projects/prp/qualification.py","projects/prp/project.toml","shared/source_registry.py")},
              "snapshots":{name:{"revision":tomllib.loads((p.parent/"upstream.toml").read_text())["revision"],"manifest_sha256":digest(p.parent/"files.sha256")} for name,p in paths.items()}}
    (out/"source-evidence.json").write_text(json.dumps(evidence,indent=2,sort_keys=True)+"\n")
    print("PRP_BOARD_VIDEO_REFERENCE_SOURCE=PASS",out)

def verify_bios_artifacts(paths,out,expected_hashes=None):
    """Check existing native firmware/ROM evidence without invoking make."""
    import subprocess
    out = build_output(out)
    names=("software/bios/bios.bin","software/bios/bios.elf",
           "gateware/soc_reference.v","gateware/soc_reference.ucf",
           "gateware/soc_reference_rom.init","csr.json","csr.csv")
    hashes={n:digest(out/n) for n in names}
    if expected_hashes is not None and hashes!=expected_hashes:
        raise ValueError("retained BIOS artifact identity mismatch")
    binary=(out/names[0]).read_bytes()
    elf=out/names[1]
    size=len(binary)
    assert 0<size<=0x10000,size
    report=subprocess.check_output(["riscv64-unknown-elf-readelf","-lW",str(elf)],text=True)
    loads=[line.split() for line in report.splitlines() if line.strip().startswith("LOAD ")]
    assert len(loads)==2 and "Entry point 0x0" in report,report
    assert not any("W" in "".join(row[6:-1]) and "E" in "".join(row[6:-1]) for row in loads),report
    for row in loads:
        va,pa,filesz,memsz=(int(x,16) for x in row[2:6])
        flags="".join(row[6:-1])
        assert pa+filesz<=0x10000
        assert (va+memsz<=0x10000 and flags=="RE") or (0x10000000<=va and va+memsz<=0x10004000 and flags=="RW")
    words=[int(line,16) for line in (out/names[4]).read_text().splitlines()]
    rom=b"".join(n.to_bytes(4,"little") for n in words)
    assert len(rom)==0x10000 and rom[:size]==binary and rom[size:]==bytes(0x10000-size)
    csr=json.loads((out/"csr.json").read_text())
    assert {n:(v["base"],v["size"]) for n,v in csr["memories"].items()}=={
        "rom":(0,0x10000),"sram":(0x10000000,0x4000),
        "main_ram":(0x40000000,0x20000),"csr":(0xf0000000,0x10000)}
    assert set(csr["csr_bases"])=={"ctrl","identifier_mem","timer0","uart"}
    assert csr["cores"]["uart"]=="UARTCrossover"
    # Verify the actual generated native Builder source list.
    cpu=paths["pythondata-cpu-vexriscv"]/"pythondata_cpu_vexriscv/verilog/VexRiscv.v"
    entries=(out/"gateware/soc_reference.prj").read_text().splitlines()
    assert entries==["verilog work "+str(cpu),"verilog work "+str(out/"gateware/soc_reference.v")],entries
    # All makefile inputs must resolve to the selected source roots or
    # the known guarded build-output copies; no Rescue or installed package.
    allowed=(paths["litex"].resolve(),paths["picolibc"].resolve(),
             (out/"source_overlays").resolve(),(out/"software/include").resolve())
    variables=(out/"software/include/generated/variables.mak").read_text().splitlines()
    for line in variables:
        key,sep,v=line.partition("=")
        if sep and (key.endswith("_DIRECTORY") or key=="PACKAGE_DIRS"):
            for name in v.split():
                assert any(Path(name).resolve().is_relative_to(root) for root in allowed),(key,name)
    return {"bytes":size,"sha256":hashes[names[0]],"elf_sha256":hashes[names[1]],
            "load_segments":loads,"rom_words":len(words),"artifact_sha256":hashes,
            "rom_binary_equivalent":True,"entry_point":0,
            "limits":"Native compiled BIOS and ROM evidence only; startup simulation and combined/physical qualification remain open."}

def registered_memory_access(*targets, bank_word_bits=None):
    """Register native classic Wishbone SRAM accesses, not memory internals.

    Each admitted beat has one downstream issue cycle. The native SRAM
    returns ACK/data on the following cycle; capture the response before
    returning ACK/ERR upstream. A withdrawn request drains without a stale
    response; already issued RAM writes are not reversible. No bursts are
    enabled in this SoC. No change to address map, capacities or firmware.
    """
    from migen import Signal, If, FSM, NextValue, NextState
    from litex.gen import LiteXModule
    from litex.soc.interconnect import wishbone

    class RegisteredMemoryAccess(LiteXModule):
        def __init__(self):
            if any(not isinstance(target, wishbone.Interface) or target.bursting for target in targets):
                raise ValueError("expected native non-bursting Wishbone SRAM")
            self.bus = bus = wishbone.Interface.like(targets[0])
            adr = Signal.like(bus.adr)
            data = Signal.like(bus.dat_w)
            sel = Signal.like(bus.sel)
            we = Signal()
            failed = Signal()
            active = bus.cyc & bus.stb
            admit = [NextValue(adr, bus.adr), NextValue(data, bus.dat_w),
                     NextValue(sel, bus.sel), NextValue(we, bus.we)]
            if bank_word_bits is not None:
                bank = Signal(max=len(targets))
                admit.append(NextValue(bank, bus.adr[bank_word_bits:bank_word_bits + len(bank)]))

            issue = []
            capture = []
            response = []
            for index, target in enumerate(targets):
                self.comb += [target.adr.eq(adr), target.dat_w.eq(data),
                              target.sel.eq(sel), target.we.eq(we), target.cti.eq(0), target.bte.eq(0)]
                reply = Signal.like(bus.dat_r, reset_less=True,
                                    name="reply" if bank_word_bits is None else f"bank{index}_reply")
                issue_bank = [target.cyc.eq(1), target.stb.eq(1)]
                capture_bank = [NextValue(reply, target.dat_r), NextValue(failed, target.err | ~target.ack)]
                response_bank = bus.dat_r.eq(reply)
                if bank_word_bits is None:
                    issue.extend(issue_bank)
                    capture.extend(capture_bank)
                    response.append(response_bank)
                else:
                    issue.append(If(bank == index, *issue_bank))
                    capture.append(If(bank == index, *capture_bank))
                    response.append(If(bank == index, response_bank))

            self.fsm = f = FSM(reset_state="IDLE")
            f.act("IDLE", If(active, *admit, NextState("ISSUE")))
            f.act("ISSUE", *issue, If(active, NextState("CAPTURE")).Else(NextState("DRAIN")))
            f.act("CAPTURE", If(active, *capture, NextState("RESPONSE")).Else(NextState("IDLE")))
            f.act("DRAIN", NextState("IDLE"))
            f.act("RESPONSE", *response, bus.ack.eq(active & ~failed), bus.err.eq(active & failed),
                  NextState("IDLE"))

    return RegisteredMemoryAccess()


MAIN_RAM_BANK_BYTES = 0x8000
MAIN_RAM_BANK_COUNT = 4


def banked_main_ram(make_bus, contents, *, read_only=False):
    from litex.gen import LiteXModule
    from litex.soc.interconnect import wishbone

    class BankedMainRAM(LiteXModule):
        def __init__(self):
            self.banks = []
            for index in range(MAIN_RAM_BANK_COUNT):
                name = f"main_ram_bank{index}"
                bank = wishbone.SRAM(MAIN_RAM_BANK_BYTES, bus=make_bus(), read_only=read_only, name=name)
                setattr(self, name, bank)
                self.banks.append(bank)
            self.autocsr_exclude = {f"main_ram_bank{index}" for index in range(MAIN_RAM_BANK_COUNT)}
            self.access = registered_memory_access(*(bank.bus for bank in self.banks), bank_word_bits=13)
            self.bus = self.access.bus
            self.init_contents(contents)

        def init_contents(self, words):
            words = [] if words is None else words
            bank_words = MAIN_RAM_BANK_BYTES // 4
            if len(words) > MAIN_RAM_BANK_COUNT * bank_words:
                raise ValueError("main RAM initialization exceeds 128 KiB")
            for index, bank in enumerate(self.banks):
                start = index * bank_words
                bank.mem.init = words[start:start + bank_words]

    return BankedMainRAM()


def register_integrated_memory(soc):
    from litex.soc.interconnect import wishbone

    for name in ("rom","sram"):
        ram=getattr(soc,name)
        if not isinstance(ram,wishbone.SRAM) or soc.bus.slaves[name] is not ram.bus:
            raise ValueError("unexpected integrated native memory port")
        adapter=registered_memory_access(ram.bus)
        setattr(soc,name+"_registered_access",adapter)
        soc.bus.slaves[name]=adapter.bus

def create_native_soc(platform, freq, **kwargs):
    from projects.prp.uart_window import PRPDevelopmentSoC
    from litex.soc.integration.soc import SoCRegion
    from litex.soc.interconnect import wishbone

    class BankedPRPDevelopmentSoC(PRPDevelopmentSoC):
        def add_ram(self, name, origin, size, contents=None, mode="rwx"):
            if name != "main_ram":
                return super().add_ram(name, origin, size, contents, mode)
            if (size != MAIN_RAM_BANK_BYTES * MAIN_RAM_BANK_COUNT or self.bus.standard != "wishbone"
                    or self.bus.data_width != 32 or self.bus.bursting):
                raise ValueError("expected 128 KiB main RAM on classic 32-bit Wishbone")
            self.check_if_exists(name)
            ram = banked_main_ram(lambda: wishbone.Interface(
                data_width=self.bus.data_width, address_width=self.bus.address_width),
                contents, read_only="w" not in mode)
            self.bus.add_slave(name=name, slave=ram.bus, region=SoCRegion(origin=origin, size=size, mode=mode))
            self.add_module(name=name, module=ram)
            if contents:
                self.add_config(f"{name}_INIT", 1)

        def init_ram(self, name, contents=None, auto_size=False):
            if name != "main_ram":
                return super().init_ram(name, contents, auto_size)
            self.main_ram.init_contents(contents)

    soc=BankedPRPDevelopmentSoC(platform,freq,cpu_type="vexriscv",cpu_variant="standard",
        integrated_rom_size=0x10000, integrated_sram_size=0x4000,
        integrated_main_ram_size=0x20000,uart_name="crossover",
        uart_fifo_depth=16,ident="PanoLab PRP development SoC",**kwargs)
    register_integrated_memory(soc)
    return soc

def build_soc_reference(cfg, paths, out, *, bios=False):
    """Independent R1/R2 native SoC source/BIOS fixture; never deploy."""
    from litex.soc.integration.soc_core import SoCCore
    from litex.soc.integration import export
    from litex.soc.cores.uart import UARTCrossover
    from litex_boards.platforms.pano_logic_g2 import Platform
    from boards.pano_g2_rev_b.bsp import RescueClock
    import pythondata_cpu_vexriscv as cpu_data
    if not Path(cpu_data.__file__).resolve().is_relative_to(paths["pythondata-cpu-vexriscv"]):
        raise ValueError("undeclared VexRiscv data import")
    out = build_output(out)
    out.mkdir(parents=True,exist_ok=False)
    overlay=None
    if bios:
        # Same package/data adapter as the established source registry.
        # Only a build-output copy of the pinned package shim is made.
        import shutil
        overlay=out/".panolab-source-overlays"
        pkg=overlay/"pythondata_software_picolibc"
        pkg.mkdir(parents=True)
        original=paths["pythondata-software-picolibc"]/"pythondata_software_picolibc/__init__.py"
        shutil.copy2(original,pkg/"__init__.py")
        (pkg/"data").symlink_to(paths["picolibc"].resolve(),target_is_directory=True)
        sys.path.insert(0,str(overlay))
        from litex import get_data_mod
        picolibc=get_data_mod("software","picolibc")
        runtime=get_data_mod("software","compiler_rt")
        assert Path(picolibc.data_location).resolve()==paths["picolibc"].resolve()
        assert Path(runtime.data_location).resolve()==(paths["pythondata-software-compiler-rt"]/"pythondata_software_compiler_rt/data").resolve()
        assert digest(pkg/"__init__.py")==digest(original)
    platform=Platform(revision="b")
    freq=125_000_000
    # Native, deliberately bounded capacities; confirm BIOS and payload fit
    # in R2/R6. No DDR controller, external flash, network or CPU debug bus.
    soc=create_native_soc(platform,freq)
    soc.crg=RescueClock(platform,freq,legacy_pll_false_path=False)
    platform.add_period_constraint(platform.lookup_request("clk125"),8.0)
    if bios:
        from projects.prp.bios_source_overlay import PRPBIOSBuilder
        builder=PRPBIOSBuilder(soc,output_dir=str(out),csr_json=str(out/"csr.json"),
            csr_csv=str(out/"csr.csv"),compile_gateware=False,integrated_rom_auto_size=False)
        builder.prepare_clean_bios()
        builder.build(run=False,build_name="soc_reference")
    else:
        soc.finalize()
    assert isinstance(soc.uart, UARTCrossover)
    expected={"rom":0x10000,"sram":0x4000,"main_ram":0x20000}
    regions={n:(v.origin,v.size) for n,v in soc.bus.regions.items()}
    # CPU-specific native map is authoritative; assert expected memory
    # capacities and non-overlap, record actual origins, not a custom map.
    for n,size in expected.items():
        assert regions[n][1]==size
    assert set(regions)=={"rom","sram","main_ram","csr"},regions
    assert soc.cpu.reset_address==regions["rom"][0]
    assert set(soc.bus.masters)=={"cpu_bus0","cpu_bus1"},list(soc.bus.masters)
    cpu_src=paths["pythondata-cpu-vexriscv"]/"pythondata_cpu_vexriscv/verilog/VexRiscv.v"
    sources=[Path(x[0]).resolve() for x in platform.sources]
    expected_sources=[cpu_src.resolve()]
    if bios:
        expected_sources.append((out/"gateware/soc_reference.v").resolve())
    assert sources==expected_sources,sources
    firmware=None
    if bios:
        firmware=verify_bios_artifacts(paths,out)
    else:
        # R1 elaboration only: generate native map, not a fake BIOS image.
        (out/"csr.json").write_text(export.get_csr_json(soc=soc,csr_regions=soc.csr_regions,constants=soc.constants,mem_regions=soc.mem_regions))
        (out/"csr.csv").write_text(export.get_csr_csv(soc=soc,csr_regions=soc.csr_regions,constants=soc.constants,mem_regions=soc.mem_regions))
        platform.build(soc,build_dir=str(out/"gateware"),build_name="soc_reference",run=False)
    audit_imports(paths,cfg,allow_cpu=True,firmware_overlay=overlay)
    artifacts={}
    for f in sorted(out.rglob("*")):
        if f.is_file():
            artifacts[f.relative_to(out).as_posix()]={"bytes":f.stat().st_size,"sha256":digest(f)}
    evidence={"status":"independent-soc-source-only-never-deploy","cpu":"vexriscv-standard",
        "regions":regions,"masters":list(soc.bus.masters),"native_cpu_sha256":digest(cpu_src),
        "artifacts":artifacts,"source_sha256":digest(Path(__file__)),
        "snapshots":{name:digest(p.parent/"files.sha256") for name,p in paths.items()},
        "firmware":firmware,
        "limitations":["BIOS startup not yet simulated" if bios else "No BIOS initialized","No PMC or video attachment in independent fixture",
                       "UARTCrossover instantiated but not attached to PMC","No vendor or physical acceptance"]}
    (out/"source-evidence.json").write_text(json.dumps(evidence,indent=2,sort_keys=True)+"\n")
    print("PRP_NATIVE_SOC_REFERENCE=PASS",regions)

def build_soc_management_reference(cfg,paths,out,build,firmware,*,terminal=False,device_config=None,icap_layout=None):
    """Independent offline Slot 2 CPU+PMC+UART, optional native terminal."""
    from litex.gen import LiteXModule
    from litex.soc.integration import export
    from litex_boards.platforms.pano_logic_g2 import Platform
    from boards.pano_g2_rev_b.bsp import attach_g2_management
    from projects.prp.uart_window import attach_uart_window,verify_final_uart_map,APP_BASE,APP_SIZE
    out = build_output(out)
    out.mkdir(exist_ok=False)
    build=build_output(build)
    words=[int(l,16) for l in (build/"gateware/soc_reference_rom.init").read_text().splitlines()]
    assert len(words)==0x4000
    assert digest(build/"software/bios/bios.bin")==firmware["sha256"]
    platform=Platform(revision="b")
    top=LiteXModule()
    top.soc=soc=create_native_soc(platform,125_000_000,integrated_rom_init=words)
    window=attach_uart_window(soc)
    fixture=dict(cfg["fixture"])
    if device_config is not None:
        fixture.update(volatile_device_identity(device_config))
    slots, opcode, layout_hash = (None, None, None)
    if icap_layout is not None:
        if device_config is None:
            raise ValueError("real-device ICAP requires private identity")
        slots, opcode, layout_hash = device_icap_layout(icap_layout, device_config)
    attach_g2_management(top,platform,freq=125_000_000,
        management_mac=fixture["management_mac"],board_id=fixture["board_id"],
        image_id=2,image_slot=2,qualified_slots=tuple(fixture["qualified_slots"]),
        app_bus=window.bus,app_base=APP_BASE,app_size=APP_SIZE,
        slots=slots,spi_read_opcode=opcode)
    if terminal:
        from boards.pano_g2_rev_b.video import G2DVI
        from projects.prp.video_terminal import NativeTerminalMirror,load_terminal_font
        ref=platform.lookup_request("clk125")
        rst_n=platform.lookup_request("rst_n")
        top.dvi=G2DVI(platform,ref,~rst_n,0x75)
        top.video_terminal=NativeTerminalMirror(soc.uart,top.dvi.sink,load_terminal_font(paths))
        from boards.pano_g2_rev_b.video import constrain_terminal_gray_cdc
        constrain_terminal_gray_cdc(platform,top.video_terminal.uart_cdc)
    soc.finalize()
    verify_final_uart_map(soc,window)
    assert set(soc.bus.masters)=={"cpu_bus0","cpu_bus1"}
    assert set(soc.bus.regions)=={"rom","sram","main_ram","csr"}
    native_json=export.get_csr_json(soc=soc,csr_regions=soc.csr_regions,
                                  constants=soc.constants,mem_regions=soc.mem_regions)
    native=json.loads(native_json)
    prior=json.loads((build/"csr.json").read_text())
    for key in ("csr_bases","csr_registers","memories","cores"):
        assert native[key]==prior[key],key
    (out/"application-native.json").write_text(native_json)
    (out/"application-native.csv").write_text(export.get_csr_csv(soc=soc,
        csr_regions=soc.csr_regions,constants=soc.constants,mem_regions=soc.mem_regions))
    (out/"application-remote.csv").write_text(window.remote_csv)
    (out/"pmc.csv").write_text(top.pmc.csr_csv())
    platform.build(top,build_dir=str(out/"gateware"),build_name="slot2_reference",run=False)
    check_icap_source((out/"gateware/slot2_reference.ucf").read_text(),
                      (out/"gateware/slot2_reference.v").read_text(), slots is not None)
    if terminal:
        check_video_source((out/"gateware/slot2_reference.ucf").read_text(),
                           (out/"gateware/slot2_reference.v").read_text())
    audit_imports(paths,cfg,allow_cpu=True)
    artifacts={}
    for p in out.rglob("*"):
        if p.is_file():
            artifacts[p.relative_to(out).as_posix()]={"bytes":p.stat().st_size,"sha256":digest(p)}
    evidence={"status":("device-specific-icap-source-only-unqualified" if icap_layout else
                        "device-specific-volatile-source-only-unqualified" if device_config else
                        "independent-combined-source-only-never-deploy"),
        "slot":2,"management_mac":fixture["management_mac"],"board_id":fixture["board_id"],
        "device_specific":device_config is not None,
        "icap_enabled":slots is not None,"icap_layout_sha256":layout_hash,
        "icap_slot_addresses":slots,"icap_spi_read_opcode":opcode,
        "bios_sha256":firmware["sha256"],"terminal":terminal,"app_base":APP_BASE,"app_size":APP_SIZE,
        "host_registers":window.remote_map,"native_registers":window.native_map,
        "source_sha256":{name:digest(ROOT/name) for name in (
            "projects/prp/qualification.py","projects/prp/uart_window.py",
            "boards/pano_g2_rev_b/bsp.py","shared/pmc/core.py")},
        "artifacts":artifacts,
        "terminal_source":digest(ROOT/"projects/prp/video_terminal.py") if terminal else None,
        "font_manifest_sha256":digest(paths["terminus-font"].parent/"files.sha256") if terminal else None,
        "limitations":["Native terminal with provisional transmitter address; no application Ethernet" if terminal else "No video terminal or application Ethernet",
                       ("ICAP enabled, explicit layout candidate; not programming admission" if icap_layout else
                        "ICAP inhibited, device-specific volatile candidate only" if device_config else "ICAP inhibited, synthetic identity, never deploy"),
                       "No combined routed timing or physical acceptance"]}
    (out/"source-evidence.json").write_text(json.dumps(evidence,indent=2,sort_keys=True)+"\n")
    print("PRP_SLOT2_TERMINAL_SOURCE=PASS" if terminal else "PRP_SLOT2_HEADLESS_SOURCE=PASS",window.remote_map)

def main(manifest=MANIFEST):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("build","test","video-test","video-build","soc-build","bios-build","bios-check","bios-sim","bios-csr-sim","uart-test","soc-management-build","terminal-test","soc-terminal-build","memory-test"))
    p.add_argument("--output",type=Path)
    p.add_argument("--uart-case",help="select one focused UART regression")
    p.add_argument("--expected-hashes",help="recorded artifact JSON for retained BIOS check")
    p.add_argument("--bios-evidence",type=Path,help="retained BIOS build directory for simulation")
    p.add_argument("--slot",type=int,choices=(0,1),default=0,help="synthetic offline image only")
    p.add_argument("--icap-fixture",action="store_true",help="non-deployable synthetic ICAP slot map")
    p.add_argument("--device-config", type=Path, help="private real-device qualification input")
    p.add_argument("--icap-layout", type=Path, help="private explicit real-device ICAP layout candidate; no flash admission")
    args=p.parse_args()
    if args.icap_layout is not None and (args.device_config is None or args.icap_fixture or args.mode not in ("build","soc-terminal-build")):
        p.error("ICAP layout requires real device identity and Slot 0/1 or terminal build")
    if args.device_config is not None and (args.mode not in ("build","soc-management-build","soc-terminal-build") or args.icap_fixture):
        p.error("device configuration is allowed only for real-device candidate generation without synthetic ICAP")
    if os.environ.get("PANOLAB_SOURCE_VERIFIED")!="1":
        p.error("invoke via shared/source_registry.py")
    cfg=load_project(manifest)
    paths=resolve(cfg)
    if args.mode in ("soc-management-build","soc-terminal-build"):
        if args.output is None or args.bios_evidence is None or not args.expected_hashes or args.slot!=0 or args.icap_fixture:
            p.error("soc-management-build requires output, BIOS evidence and hashes")
        firmware=verify_bios_artifacts(paths,args.bios_evidence,json.loads(args.expected_hashes))
        build_soc_management_reference(cfg,paths,args.output,args.bios_evidence,firmware,terminal=args.mode=="soc-terminal-build",device_config=args.device_config,icap_layout=args.icap_layout)
        return 0
    if args.mode in ("bios-sim","bios-csr-sim"):
        if args.output is None or args.bios_evidence is None or not args.expected_hashes or args.slot!=0 or args.icap_fixture:
            p.error("bios-sim requires output, BIOS evidence and hashes")
        firmware=verify_bios_artifacts(paths,args.bios_evidence,json.loads(args.expected_hashes))
        from projects.prp.test_soc_boot import simulate_boot
        simulate_boot(cfg,paths,args.output,args.bios_evidence,firmware,create_native_soc,csr_local=args.mode=="bios-csr-sim")
        return 0
    if args.bios_evidence is not None:
        p.error("BIOS evidence path applies only to bios-sim")
    if args.mode=="bios-check":
        if args.output is None or args.icap_fixture or args.slot!=0 or not args.expected_hashes:
            p.error("bios-check requires output and recorded expected hashes; no ICAP")
        print(json.dumps(verify_bios_artifacts(paths,args.output,json.loads(args.expected_hashes)),sort_keys=True))
        return 0
    if args.expected_hashes:
        p.error("expected hashes apply only to bios-check")
    if args.mode in ("soc-build","bios-build"):
        if args.output is None or args.icap_fixture or args.slot!=0:
            p.error("soc-build requires output; no ICAP")
        build_soc_reference(cfg,paths,args.output,bios=args.mode=="bios-build")
        return 0
    if args.mode=="video-build":
        if args.output is None or args.icap_fixture or args.slot!=0:
            p.error("video-build requires output; no ICAP")
        build_video_reference(cfg,paths,args.output)
        return 0
    if args.mode=="build":
        if args.output is None:
            p.error("build requires --output")
        build(cfg,paths,args.output,icap_fixture=args.icap_fixture,slot=args.slot,device_config=args.device_config,icap_layout=args.icap_layout)
        return 0
    if args.output is not None or args.icap_fixture or args.slot!=0:
        p.error("test does not use build options")
    if args.uart_case and args.mode!="uart-test":
        p.error("uart-case only applies to uart-test")
    if args.mode=="memory-test":
        from projects.prp.test_soc_boot import test_registered_memory_access
        test_registered_memory_access()
        audit_imports(paths,cfg,allow_cpu=True)
        return 0
    if args.mode=="terminal-test":
        from projects.prp import test_video_terminal
        suite=test_video_terminal.suite(paths)
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        audit_imports(paths,cfg)
        return int(not result.wasSuccessful())
    if args.mode=="uart-test":
        from projects.prp import test_uart_window
        suite=(unittest.defaultTestLoader.loadTestsFromName(args.uart_case,test_uart_window)
               if args.uart_case else unittest.defaultTestLoader.loadTestsFromModule(test_uart_window))
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        audit_imports(paths,cfg,allow_cpu=True)
        return int(not result.wasSuccessful())
    if args.mode=="video-test":
        from projects.prp import test_video_reference
        suite=unittest.defaultTestLoader.loadTestsFromModule(test_video_reference)
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        audit_imports(paths,cfg)
        return int(not result.wasSuccessful())
    class ProjectAdmissionTest(unittest.TestCase):
        def test_exact_dependency_set(self):
            self.assertEqual(set(paths), {"migen","litex","liteeth","litex-boards","pythondata-cpu-vexriscv","picolibc","pythondata-software-picolibc","pythondata-software-compiler-rt","terminus-font"})
            incomplete = dict(cfg, dependencies=cfg["dependencies"][:-1])
            with self.assertRaisesRegex(ValueError, "PRP source closure"):
                resolve(incomplete)
        def test_unapproved_revision(self):
            deps = [dict(x) for x in cfg["dependencies"]]
            deps[0]["revision"] = "unapproved"
            with self.assertRaisesRegex(ValueError, "unapproved source revision"):
                resolve(dict(cfg, dependencies=deps))
        def test_reject_undeclared_entry(self):
            with self.assertRaisesRegex(ValueError, "declared project entry"):
                launch(cfg, paths, ["python3","projects/rescue/unused.py"])
    suite=unittest.defaultTestLoader.discover(str(ROOT/"shared/pmc/tests"))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(ProjectAdmissionTest))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    audit_imports(paths, cfg)
    return int(not result.wasSuccessful())

if __name__=="__main__":
    raise SystemExit(main())
