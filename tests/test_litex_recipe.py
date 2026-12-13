#!/usr/bin/env python3
"""Offline/no-network contract tests for the rootless LiteX image recipe."""
import base64
import json
import tomllib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE = ROOT / "docker" / "modern"
PROJECT = ROOT / "projects" / "rescue"

class LiteXRecipeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((IMAGE / "litex-upstream.lock.json").read_text())
        cls.project = tomllib.loads((PROJECT / "project.toml").read_text())
        cls.registry = tomllib.loads((ROOT / "third_party/registry.toml").read_text())
        cls.dockerfile = (IMAGE / "Dockerfile").read_text()
        cls.installer = (ROOT / "host/rootless-install.sh").read_text()
        cls.requirements = (IMAGE / "litex-requirements.txt").read_text()

    def test_toolchain_and_project_sources_reconcile(self):
        pins = self.lock["repositories"]
        expected = {
            "litex":"litex", "litex-boards":"litex-boards",
            "liteeth":"liteeth", "litespi":"litespi", "migen":"migen",
            "picolibc_data":"picolibc",
            "picolibc_pythondata":"pythondata-software-picolibc",
        }
        project_deps = {d["name"]: d["revision"] for d in self.project["dependencies"]}
        for old, new in expected.items():
            snap = self.registry["snapshots"][new]
            self.assertEqual(project_deps[new],snap["revision"])
            record = tomllib.loads((ROOT/"third_party"/snap["path"]/"upstream.toml").read_text())
            self.assertEqual(record["revision"], pins[old]["commit"])
            self.assertEqual(record["origin"], pins[old]["url"])

    def test_complete_git_sha_pins(self):
        names = set(self.lock["repositories"])
        self.assertEqual(names, {"litex","litex-boards","liteeth","litespi",
                                 "migen","picolibc_data","picolibc_pythondata"})
        for name, info in self.lock["repositories"].items():
            with self.subTest(name=name):
                self.assertRegex(info["commit"], r"^[0-9a-f]{40}$")
                self.assertRegex(info["url"], r"^https://github\.com/")
        self.assertEqual(self.lock["schema"], "panolab-rescue-upstream-lock-v1")

    def test_requirements_exact_and_no_stale_picolibc_wheel(self):
        pins = []
        for line in self.requirements.splitlines():
            line = line.strip()
            if not line or line.startswith("#"): continue
            self.assertRegex(line, r"^[A-Za-z0-9_.-]+==[A-Za-z0-9_.+-]+$")
            pins.append(line.lower().split("==")[0].replace("_","-"))
        self.assertEqual(len(set(pins)),len(pins))
        self.assertNotIn("pythondata-software-picolibc",pins)
        for must in ("pythondata-cpu-vexriscv","pythondata-software-compiler-rt",
                     "pythondata-misc-tapcfg","meson","ninja"):
            self.assertIn(must,pins)

    def test_dockerfile_bakes_dependencies(self):
        for name in ("gcc-riscv64-unknown-elf","binutils-riscv64-unknown-elf",
                     "libevent-dev","libjson-c-dev","zlib1g-dev","python3-venv",
                     "iverilog","verilator","yosys",
                     "litex-bootstrap.py","litex-upstream.lock.json",
                     "litex-requirements.txt",
                     'org.panolab.litex.recipe="modern-unified-dev-20261213-native-ofl-mermaid"'):
            self.assertIn(name,self.dockerfile)

    def test_openfpgaloader_recipe_and_upgrade_probes(self):
        for contract in (
            "revision=ea44bb1beab9057da40815ef34df3e5b05938e76",
            "OFL_IMAGE_SOURCE_CLOSURE=PASS",
            'bash "$helper" package-lock',
            'bash "$helper" check-build "$src" "$work/build"',
            'cmake -S "$src" -B "$work/build"',
            'cmake --install "$work/build"',
            "-DCMAKE_SKIP_RPATH=ON",
            "-DENABLE_CABLE_ALL=ON -DENABLE_VENDORS_ALL=ON",
            "-DENABLE_XILINX_PLATFORM_CABLE_USB=ON",
            "-DENABLE_DIRTYJTAG=ON",
            "-DENABLE_XILINX_VIRTUAL_CABLE_CLIENT=ON",
            "-DENABLE_XILINX_VIRTUAL_CABLE_SERVER=ON",
            "OFL_UPSTREAM_RUNTIME_DATA=PASS",
            "24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41",
            "pano_g2_rev_b",
            "OFL_INSTALLED_OFFLINE=PASS",
            "fxload",
        ):
            with self.subTest(contract=contract):
                self.assertIn(contract, self.dockerfile)
        for forbidden in ("git apply", "src/part.hpp", "fx2-regression",
                          "openfpgaloader-fx2-reload.patch",
                          "befbab4f646207dbaf1daf8b144dd980ad283dd5"):
            self.assertNotIn(forbidden, self.dockerfile)

        version_check = 'test "$(openFPGALoader --version)" = "openFPGALoader v1.2.0"'
        self.assertIn(version_check, self.dockerfile)

    def test_mermaid_build_context_and_fixed_renderer(self):
        mermaid = IMAGE / "mermaid"
        inputs = {
            "package.json", "package-lock.json", "mermaid-ubuntu.lock",
            "mermaid-config.json", "mermaid-puppeteer.json", "panolab-mermaid",
        }
        ignore = (IMAGE / ".dockerignore").read_text().splitlines()
        self.assertEqual(
            {line for line in ignore if line.startswith("!mermaid")},
            {"!mermaid/", *(f"!mermaid/{name}" for name in inputs)},
        )
        outside, section = self.dockerfile.split("# BEGIN Mermaid CLI", 1)
        section, after = section.split("# END Mermaid CLI", 1)
        for name in inputs:
            self.assertIn(f"mermaid/{name}", section)
        self.assertNotIn("/opt/panolab/mermaid", outside + after)
        self.assertNotRegex(section, r"(?m)^ENV ")
        self.assertIn("npm ci --ignore-scripts", section)

        config = json.loads((mermaid / "mermaid-config.json").read_text())
        self.assertEqual(config["securityLevel"], "strict")
        self.assertIs(config["htmlLabels"], False)
        self.assertLessEqual({"securityLevel", "htmlLabels", "flowchart"}, set(config["secure"]))
        browser = json.loads((mermaid / "mermaid-puppeteer.json").read_text())
        self.assertEqual(browser, {
            "headless": True,
            "pipe": True,
            "timeout": 15000,
            "args": ["--no-sandbox"],
            "allowlist": [
                "file:///opt/panolab/mermaid/node_modules/@mermaid-js/mermaid-cli/dist/index.html",
                "https://mermaid-cli-intercept.invalid/*",
            ],
        })

    def test_mermaid_dependency_locks(self):
        mermaid = IMAGE / "mermaid"
        manifest = json.loads((mermaid / "package.json").read_text())
        lock = json.loads((mermaid / "package-lock.json").read_text())
        packages = lock["packages"]
        self.assertEqual(lock["lockfileVersion"], 3)
        self.assertEqual(packages[""]["dependencies"], manifest["dependencies"])
        pins = {
            "@mermaid-js/mermaid-cli": "12.2.0",
            "mermaid": "12.4.1",
            "puppeteer": "25.19.0",
            "puppeteer-core": "25.19.0",
        }
        for package, version in pins.items():
            self.assertEqual(packages[f"node_modules/{package}"]["version"], version)
        for name, package in packages.items():
            if name:
                self.assertTrue(package["resolved"].startswith("https://registry.npmjs.org/"), name)
                algorithm, digest = package["integrity"].split("-", 1)
                self.assertEqual(algorithm, "sha512", name)
                self.assertEqual(len(base64.b64decode(digest, validate=True)), 64, name)

        debs = {}
        for line in (mermaid / "mermaid-ubuntu.lock").read_text().splitlines():
            digest, path, package, version = line.split()
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
            self.assertRegex(path, r"^pool/main/.+_(amd64|all)\.deb$")
            archive_version = version.rsplit(":", 1)[-1]
            self.assertIn(f"/{package}_{archive_version}_", path)
            self.assertNotIn(package, debs)
            debs[package] = version
        self.assertEqual(len(debs), 66)

    def test_native_image_inputs_are_scoped_and_shared(self):
        helper = (ROOT/"host/build-modern-image.sh").read_text()
        for context, var in (("ofl_snapshot","snapshot"), ("ofl_support","support"), ("ofl_bridge","bridge_dir")):
            self.assertIn(f'--build-context "{context}=$'+var+'"', helper)
            self.assertIn(f"from={context},target=", self.dockerfile)
        self.assertIn("from shared.source_registry import resolve", helper)
        self.assertIn("actual == expected", helper)
        self.assertIn('"qualified-artifacts", "openfpgaloader", sha', helper)
        self.assertIn("set(parent.iterdir()) == {dst}", helper)
        self.assertIn("os.link(tmp, dst)", helper)
        self.assertIn('panolab-direct-modern:local "$root/docker/modern"', helper)
        self.assertNotIn("docker rm", helper)
        self.assertNotIn("docker run", helper)
        self.assertNotIn("docker system prune", helper)

    def test_docker_context_is_allowlist(self):
        ignored=(IMAGE/".dockerignore").read_text().splitlines()
        self.assertIn("*",ignored)
        for allowed in ("Dockerfile","litex-bootstrap.py","litex-upstream.lock.json","litex-requirements.txt"):
            self.assertIn("!"+allowed,ignored)
        for obsolete in ("openfpgaloader-fx2-reload.patch","test-fx2-reload.cpp"):
            self.assertNotIn("!"+obsolete,ignored)
            self.assertFalse((IMAGE/obsolete).exists())

    def test_build_helper_checks_pins_and_no_flash(self):
        helper = (PROJECT/"build_probe.sh").read_text()
        entry = (PROJECT/"build.sh").read_text()
        self.assertIn("PANOLAB_SOURCE_VERIFIED",helper)
        self.assertIn("shared/source_registry.py run",entry)
        self.assertIn("run=False",(PROJECT/"soc/rescue_soc.py").read_text())
        self.assertIn("does not fetch, install, flash",helper.lower())
        self.assertIn("not a production identity",helper.lower())
        self.assertIn("PANOLAB_LAB_MAC",entry)

    def test_single_image_eight_sections(self):
        self.assertEqual(len(re.findall(r"^FROM ", self.dockerfile, re.MULTILINE)), 1)
        for n in range(1,9):
            self.assertIn("# ["+str(n).zfill(2)+"]", self.dockerfile)
        self.assertNotIn("FROM xilinx", self.dockerfile.lower())

    def test_local_branch_reconciliation_fail_closed(self):
        bridge=(ROOT/"host/reconcile-and-upgrade.sh").read_text()
        self.assertIn('git diff --quiet --exit-code "$old" "$equivalent_remote"',bridge)
        self.assertIn('git merge --ff-only "$target"',bridge)
        self.assertIn('git branch "$backup" "$old"',bridge)
        self.assertIn('git reset --hard "$target"',bridge)
        self.assertIn('PANOLAB_EXPECTED_DEV_SHA',bridge)
        self.assertIn('git status --porcelain --untracked-files=all',bridge)
        self.assertIn('bash "$root/panolab-install.sh" --upgrade-dev',bridge)

    def test_verify_only_on_missing_environment_fails_without_fetch(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix=Path(tmp)/"unprovisioned"
            p=subprocess.run(
                [sys.executable,str(IMAGE/"litex-bootstrap.py"),
                 "--prefix",str(prefix),
                 "--lock",str(IMAGE/"litex-upstream.lock.json"),
                 "--requirements",str(IMAGE/"litex-requirements.txt"),
                 "--verify-only"],
                text=True,capture_output=True,timeout=10)
            self.assertNotEqual(p.returncode,0)
            self.assertFalse(prefix.exists())
            self.assertIn("LITEX_RECIPE_FAILURE",p.stderr)

if __name__ == "__main__":
    unittest.main()
