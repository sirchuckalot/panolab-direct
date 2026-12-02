# SPDX-License-Identifier: GPL-3.0-or-later
"""Source-only, non-deployable PMC qualification target for G2 Rev B."""
import argparse
import json
import os
from pathlib import Path
import sys
import tomllib
import unittest

from shared.source_registry import ROOT, resolve, load_project, digest, launch

MANIFEST = ROOT / "projects/pmc/project.toml"

def audit_imports(paths):
    packages = {"migen":"migen", "litex":"litex", "liteeth":"liteeth",
                "litex_boards":"litex-boards"}
    allowed = (ROOT/"shared/pmc", ROOT/"boards/pano_g2_rev_b")
    for name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if not file:
            continue
        p = Path(file).resolve()
        prefix = name.split(".")[0]
        if prefix in packages and not p.is_relative_to(paths[packages[prefix]]):
            raise ValueError(f"undeclared FPGA library import: {name}: {p}")
        if prefix.startswith("pythondata_") or prefix == "litespi":
            raise ValueError(f"unexpected firmware/CPU/flash dependency: {name}")
        if prefix in ("shared","boards","projects") and p != ROOT/"shared/source_registry.py":
            if not any(p.is_relative_to(x) for x in allowed):
                raise ValueError(f"undeclared PanoLab source: {name}: {p}")

def build(cfg, paths, out, *, icap_fixture=False, application_fixture=False):
    from litex.gen import LiteXModule
    from litex_boards.platforms.pano_logic_g2 import Platform
    from liteeth.phy import LiteEthPHY
    from boards.pano_g2_rev_b.bsp import RescueClock, Spartan6ICAP
    from shared.pmc.core import PanoLabManagementCore
    if cfg["board"] != "pano_g2_rev_b" or cfg["fpga"] != "xc6slx150-2-fgg484":
        raise ValueError("unsupported PMC qualification target")
    out = out.resolve()
    if not out.is_relative_to(Path("/workspace")) or out == Path("/workspace") or out.is_relative_to(ROOT) or ROOT.is_relative_to(out):
        raise ValueError("use a fresh output directory under /workspace outside source")
    out.mkdir(parents=True, exist_ok=False)
    fixture = cfg["fixture"]
    freq = fixture["sys_clk_freq"]
    platform = Platform(revision="b")
    if platform.device != cfg["fpga"] or freq != 125_000_000:
        raise ValueError("unexpected device/clock")
    top = LiteXModule()
    # PLL input and output are related clocks. Do not inherit Rescue's
    # legacy TIG on the synthesized-away clkin alias.
    top.crg = RescueClock(platform, freq, legacy_pll_false_path=False)
    platform.add_period_constraint(platform.lookup_request("clk125"), 8.0)
    clocks = platform.request("eth_clocks")
    top.phy = LiteEthPHY(clocks, platform.request("eth"), clk_freq=freq,
                         with_hw_init_reset=False)
    # Physical input clocks; full generated clock/CDC timing is Gate E.
    platform.add_period_constraint(clocks.rx, 8.0)
    platform.add_period_constraint(clocks.tx, 40.0)
    top.pmc = PanoLabManagementCore(top.phy, freq, fixture["management_mac"],
        fixture["board_id"], fixture["image_id"], fixture["image_slot"],
        tuple(fixture["qualified_slots"]),
        application_mac=fixture["application_mac"] if application_fixture else None)
    if application_fixture:
        # Source-only fixture keeps both frame paths live for implementation
        # measurement. It is NOT an application or deployable network device.
        top.comb += top.pmc.app_rx.connect(top.pmc.app_tx)
    if icap_fixture:
        slots = {int(k): v for k,v in fixture["icap_slot_addresses"].items()}
        if set(slots) != set(fixture["qualified_slots"]):
            raise ValueError("fixture slot map differs from PMC allowlist")
        top.icap = Spartan6ICAP(slots, fixture["icap_spi_read_opcode"], freq)
        top.icap.add_timing_constraints(platform, freq)
        top.comb += [
            top.icap.request.eq(top.pmc.reconfigure_request),
            top.icap.slot.eq(top.pmc.reconfigure_slot),
            top.pmc.reconfigure_ready.eq(top.icap.ready)]
    else:
        top.comb += top.pmc.reconfigure_ready.eq(0)
    (out/"csr.csv").write_text(top.pmc.csr_csv())
    platform.build(top, build_dir=str(out/"gateware"), build_name="pmc", run=False)
    audit_imports(paths)
    # Verify the intended reference/PHY clock targets actually reached UCF.
    ucf = (out/"gateware/pmc.ucf").read_text()
    for name,period in (("clk125",8.0),("eth_clocks_rx",8.0),("eth_clocks_tx",40.0)):
        if f'PERIOD "PRD{name}" {period} ns' not in ucf:
            raise ValueError(f"missing generated clock period: {name}")
    if "crg_clkin_signal" in ucf or 'TIGsys_clk' in ucf:
        raise ValueError("unexpected legacy PLL false-path constraint")
    rtl = (out/"gateware/pmc.v").read_text()
    if icap_fixture:
        if "ICAP_SPARTAN6" not in rtl or "ICAPE2" in rtl or "ICAPE3" in rtl:
            raise ValueError("incorrect Spartan-6 ICAP primitive")
        if 'PERIOD "PRDspartan6icap_pmc_icap_clk" 128.0 ns' not in ucf:
            raise ValueError("missing ICAP clock period")
    elif "ICAP_SPARTAN6" in rtl:
        raise ValueError("ICAP must be absent from ordinary source fixture")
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
    evidence = {"status":"source-only-unqualified", "project":cfg["name"],
        "fpga":platform.device, "fixture":fixture, "icap_fixture":icap_fixture,
        "application_fixture":application_fixture,
        "python":sys.version.split()[0], "inputs":inputs,
        "snapshots":{name:{"revision":tomllib.loads((p.parent/"upstream.toml").read_text())["revision"],
                          "manifest_sha256":digest(p.parent/"files.sha256")}
                      for name,p in paths.items()},
        "artifacts":artifacts}
    (out/"source-evidence.json").write_text(json.dumps(evidence,indent=2,sort_keys=True)+"\n")
    print("PMC_SOURCE_BUILD=PASS", out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("build","test"))
    p.add_argument("--output",type=Path)
    p.add_argument("--application-fixture",action="store_true",help="non-deployable L2 stream loopback fixture")
    p.add_argument("--icap-fixture",action="store_true",help="non-deployable synthetic ICAP slot map")
    args=p.parse_args()
    if os.environ.get("PANOLAB_SOURCE_VERIFIED")!="1":
        p.error("invoke via shared/source_registry.py")
    cfg=load_project(MANIFEST)
    paths=resolve(cfg)
    if args.mode=="build":
        if args.output is None:
            p.error("build requires --output")
        build(cfg,paths,args.output,icap_fixture=args.icap_fixture,
              application_fixture=args.application_fixture)
        return 0
    if args.output is not None or args.icap_fixture or args.application_fixture:
        p.error("test does not use build options")
    class ProjectAdmissionTest(unittest.TestCase):
        def test_exact_dependency_set(self):
            self.assertEqual(set(paths), {"migen","litex","liteeth","litex-boards"})
            incomplete = dict(cfg, dependencies=cfg["dependencies"][:-1])
            with self.assertRaisesRegex(ValueError, "PMC source closure"):
                resolve(incomplete)
        def test_unapproved_revision(self):
            deps = [dict(x) for x in cfg["dependencies"]]
            deps[0]["revision"] = "unapproved"
            with self.assertRaisesRegex(ValueError, "unapproved source revision"):
                resolve(dict(cfg, dependencies=deps))
        def test_reject_undeclared_entry(self):
            with self.assertRaisesRegex(ValueError, "declared PMC project entry"):
                launch(cfg, paths, ["python3","projects/rescue/unused.py"])
    suite=unittest.defaultTestLoader.discover(str(ROOT/"shared/pmc/tests"))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(ProjectAdmissionTest))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    audit_imports(paths)
    return int(not result.wasSuccessful())

if __name__=="__main__":
    raise SystemExit(main())
