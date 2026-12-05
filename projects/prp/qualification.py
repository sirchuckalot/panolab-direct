# SPDX-License-Identifier: GPL-3.0-or-later
"""PRP Slot 0/1 offline qualification candidate; NEVER deploy these fixtures.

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

from shared.source_registry import ROOT, resolve, load_project, digest, launch

MANIFEST = ROOT / "projects/prp/project.toml"

def audit_imports(paths, cfg):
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
        if prefix.startswith("pythondata_") or prefix == "litespi":
            raise ValueError(f"unexpected firmware/CPU/flash dependency: {name}")
        if prefix in ("shared","boards","projects") and p != ROOT/"shared/source_registry.py":
            if not any(p.is_relative_to(x) for x in allowed):
                raise ValueError(f"undeclared PanoLab source: {name}: {p}")

def build(cfg, paths, out, *, icap_fixture=False, slot=0):
    application_fixture = False
    from litex.gen import LiteXModule
    from litex_boards.platforms.pano_logic_g2 import Platform
    from boards.pano_g2_rev_b.bsp import attach_g2_management
    if cfg["board"] != "pano_g2_rev_b" or cfg["fpga"] != "xc6slx150-2-fgg484":
        raise ValueError("unsupported PRP target")
    out = out.resolve()
    if not out.is_relative_to(Path("/workspace")) or out == Path("/workspace") or out.is_relative_to(ROOT) or ROOT.is_relative_to(out):
        raise ValueError("use a fresh output directory under /workspace outside source")
    out.mkdir(parents=True, exist_ok=False)
    if cfg["name"] != "prp" or cfg["fixture"]["image_slot"] != 0 or cfg["fixture"]["qualified_slots"] != [0, 1, 2]:
        raise ValueError("expected PRP Slot 0 offline fixture")
    if type(slot) is not int or slot not in (0, 1):
        raise ValueError("unsupported offline slot")
    fixture = dict(cfg["fixture"])
    if fixture["management_mac"] != 0x020000000001 or fixture["board_id"] != 0 or fixture["image_id"] != 0:
        raise ValueError("offline candidate only: fixed synthetic identity required")
    fixture["image_slot"] = fixture["image_id"] = slot
    freq = fixture["sys_clk_freq"]
    platform = Platform(revision="b")
    if platform.device != cfg["fpga"] or freq != 125_000_000:
        raise ValueError("unexpected device/clock")
    top = LiteXModule()
    slots = ({int(k):v for k,v in fixture["icap_slot_addresses"].items()}
             if icap_fixture else None)
    attach_g2_management(top, platform, freq=freq,
        management_mac=fixture["management_mac"], board_id=fixture["board_id"],
        image_id=fixture["image_id"], image_slot=fixture["image_slot"],
        qualified_slots=tuple(fixture["qualified_slots"]),
        application_mac=None, slots=slots,
        spi_read_opcode=fixture["icap_spi_read_opcode"] if icap_fixture else None)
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
    if icap_fixture:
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
    evidence = {"status":"source-only-unqualified-never-deploy", "project":cfg["name"],
        "fpga":platform.device, "fixture":fixture, "icap_fixture":icap_fixture,
        "application_fixture":application_fixture, "video_fixture":slot == 1,
        "python":sys.version.split()[0], "inputs":inputs,
        "snapshots":{name:{"revision":tomllib.loads((p.parent/"upstream.toml").read_text())["revision"],
                          "manifest_sha256":digest(p.parent/"files.sha256")}
                      for name,p in paths.items()},
        "artifacts":artifacts}
    (out/"source-evidence.json").write_text(json.dumps(evidence,indent=2,sort_keys=True)+"\n")
    print(f"PRP_SLOT{slot}_OFFLINE_SOURCE_BUILD=PASS", out)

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
    out=out.resolve()
    if not out.is_relative_to(Path("/workspace")) or out==Path("/workspace") or out.is_relative_to(ROOT) or ROOT.is_relative_to(out):
        raise ValueError("use a fresh workspace output outside source")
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

def main(manifest=MANIFEST):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("build","test","video-test","video-build"))
    p.add_argument("--output",type=Path)
    p.add_argument("--slot",type=int,choices=(0,1),default=0,help="synthetic offline image only")
    p.add_argument("--icap-fixture",action="store_true",help="non-deployable synthetic ICAP slot map")
    args=p.parse_args()
    if os.environ.get("PANOLAB_SOURCE_VERIFIED")!="1":
        p.error("invoke via shared/source_registry.py")
    cfg=load_project(manifest)
    paths=resolve(cfg)
    if args.mode=="video-build":
        if args.output is None or args.icap_fixture or args.slot!=0:
            p.error("video-build requires output; no ICAP")
        build_video_reference(cfg,paths,args.output)
        return 0
    if args.mode=="build":
        if args.output is None:
            p.error("build requires --output")
        build(cfg,paths,args.output,icap_fixture=args.icap_fixture,slot=args.slot)
        return 0
    if args.output is not None or args.icap_fixture or args.slot!=0:
        p.error("test does not use build options")
    if args.mode=="video-test":
        from projects.prp import test_video_reference
        suite=unittest.defaultTestLoader.loadTestsFromModule(test_video_reference)
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        audit_imports(paths,cfg)
        return int(not result.wasSuccessful())
    class ProjectAdmissionTest(unittest.TestCase):
        def test_exact_dependency_set(self):
            self.assertEqual(set(paths), {"migen","litex","liteeth","litex-boards"})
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
