# SPDX-License-Identifier: GPL-3.0-or-later
"""Non-deployable R1.3c offline Rev B source staging."""
import json
import sys
from pathlib import Path
from zipfile import ZipFile
from shutil import copyfile

from shared.usb_host.diagnostic import Diagnostic
from litex.gen import LiteXModule
from litex_boards.platforms.pano_logic_g2 import Platform
from boards.pano_g2_rev_b.bsp import attach_g2_management
from shared.pmc.registers import CSR_BASE, CSR_PAGE_BYTES
from shared.source_registry import ROOT, build_output, digest, load_project, resolve
from shared.usb_host.qualify import qualify


from boards.pano_g2_rev_b.usb import bind_usb
sys.path.insert(0, str(Path(__file__).resolve().parent))
from permit import HubPermit
from operational import Operational, ApplicationHost


def simulate(out, timeout, mode):
    """Emit the direct DUT or the management decoder with a common-bus stub."""
    from migen import ClockDomain
    from litex.soc.interconnect import wishbone
    from shared.pmc.management import ManagementBus

    if mode in ("board", "operational"):
        from migen import Signal
        platform = Platform(revision="b")
        top = LiteXModule()
        top.cd_sys = ClockDomain("sys")
        top.diagnostic = diag = Diagnostic(split_pads=True)
        top.hub = hub = HubPermit(diag)
        source_ok = Signal(name_override="source_ok")
        op = None
        bus = hub.bus
        if mode == "operational":
            top.op = op = Operational(diag, hub, us=2)
            bus = wishbone.Interface.like(hub.bus)
            common = wishbone.Interface.like(bus)
            top.router = ManagementBus(bus, common, app_bus=op.bus,
                app_base=CSR_BASE + CSR_PAGE_BYTES, app_size=op.SIZE)
            top.comb += [common.ack.eq(common.cyc & common.stb), common.dat_r.eq(0x12345678)]
        bind_usb(top, platform, diag, hub, top.cd_sys.clk, top.cd_sys.clk, source_ok, op)
        ios = platform.constraint_manager.get_io_signals() | {top.cd_sys.clk, top.cd_sys.rst, source_ok}
        for name in "adr dat_w dat_r sel cyc stb we ack err cti bte".split():
            sig = getattr(bus, name)
            sig.name_override = name
            ios.add(sig)
        platform.get_verilog(top, ios=ios, name="dut").write(str(out))
        return
    if mode not in ("direct", "router"):
        raise ValueError("unknown simulation mode")
    top = LiteXModule()
    top.cd_sys = ClockDomain("sys")
    top.diag = d = Diagnostic(timeout=timeout)
    bus = d.bus
    if mode == "router":
        bus = wishbone.Interface.like(d.bus)
        common = wishbone.Interface.like(bus)
        top.router = ManagementBus(bus, common, app_bus=d.bus, app_base=0x800, app_size=d.SIZE)
        top.comb += [common.ack.eq(common.cyc & common.stb), common.dat_r.eq(0x12345678)]
    ios = {top.cd_sys.clk, top.cd_sys.rst, d.cd_ulpi.clk}
    for obj, ports in [(d, "healthy guard_ready guard_fault peer_reset restart safe_reset ready busy fault"),
                       (d.slice, "data dir nxt stp valid rsp_valid rsp_ready"),
                       (bus, "adr dat_w dat_r sel cyc stb we ack err cti bte")]:
        for name in ports.split():
            sig = getattr(obj, name)
            sig.name_override = name
            ios.add(sig)
    Platform(revision="b").get_verilog(top, ios=ios, name="dut").write(str(out))


def main():
    cfg = load_project(Path(__file__).resolve().parents[1] / "project.toml")
    paths = resolve(cfg)
    if len(sys.argv) == 5 and sys.argv[2] == "--simulate":
        simulate(build_output(sys.argv[1]), int(sys.argv[3]), sys.argv[4])
        return
    out = build_output(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    archive = cfg["archive"]
    source = ROOT / "build/artifacts" / archive["id"] / "file-pano-g2-microcoded-usb-host-development.zip"
    if digest(source) != archive["sha256"]:
        raise ValueError("owner archive mismatch")
    with ZipFile(source) as z:
        for name in ("usb_subsystem.v", "ulpi_link.v", "ulpi_reg_access.v"):
            data = z.read("pano-g2-microcoded-usb-host-development/rtl/" + name)
            if name == "ulpi_reg_access.v":
                pad_rtl = qualify(data, board_pads=True)
                data = qualify(data)
            (out / name).write_bytes(data)

    platform = Platform(revision="b")
    top = LiteXModule()
    top.diagnostic = diag = Diagnostic(split_pads=True)
    top.hub = hub = HubPermit(diag)
    op = None
    target = hub
    if sys.argv[2:] == ["--operational"]:
        top.op = op = target = Operational(diag, hub)
    attach_g2_management(top, platform, freq=125_000_000, management_mac=0x020000000001,
        board_id=1, image_id=1, image_slot=2, qualified_slots=[0, 2, 7],
        app_bus=target.bus, app_base=CSR_BASE + CSR_PAGE_BYTES, app_size=target.SIZE)
    pll = top.crg.pll
    bind_usb(top, platform, diag, hub, top.crg.cd_sys.clk, pll.clkin,
             pll.locked & ~pll.reset & platform.lookup_request("eth").rst_n, op)
    fragment = top.get_fragment()
    platform.finalize(fragment)
    stage = out / "stage"
    stage.mkdir()
    rtl = platform.get_verilog(fragment, name="console")
    # Remove only the wall-clock banner from the generated source.
    rtl.main_source = "".join(line for line in rtl.main_source.splitlines(True)
                              if not line.startswith(("// Date       :", "//  Auto-Generated by LiteX on ")))
    rtl.write(str(stage / "console.v"))
    tc = platform.toolchain
    tc.named_sc, tc.named_pc = platform.resolve_signals(rtl.ns)
    tc._build_name = str(stage.resolve() / "console")
    tc.build_io_constraints()
    for name in ("usb.v", "usb_startup.v"):
        copyfile(ROOT / "boards/pano_g2_rev_b" / name, stage / name)
    if op is not None:
        copyfile(ROOT / "boards/pano_g2_rev_b/ulpi_host.v", stage / "ulpi_host.v")
        for name in ApplicationHost.SOURCES:
            copyfile(ROOT / "shared/usb_host" / name, stage / name)
    (stage / "ulpi_reg_access.v").write_bytes(pad_rtl)
    project = dict(top="console", part="xc6slx150-fgg484-2",
                   verilog=sorted(p.name for p in stage.glob("*.v")), ucf="console.ucf")
    (stage / "build.json").write_text(json.dumps(project) + "\n")
    origins = {}
    for name, module in list(sys.modules.items()):
        package = name.split(".")[0].replace("_", "-")
        if package in paths and getattr(module, "__file__", None):
            path = Path(module.__file__).resolve()
            if not path.is_relative_to(paths[package]):
                raise ValueError(f"unexpected import {path}")
            origins[package] = str(paths[package])
    if set(origins) != set(paths):
        raise ValueError("incomplete dependency binding")
    evidence = dict(archive=archive, origins=origins,
        manifests={k: digest(v.parent / "files.sha256") for k, v in paths.items()},
        stage={p.name: digest(p) for p in sorted(stage.iterdir())})
    (out / "source-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    main()
