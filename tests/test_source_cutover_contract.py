"""Offline contracts for the source migration and Gate B filesystem candidate."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"host/apply-source-migration.sh"

class GuardedMigrationContracts(unittest.TestCase):
    def test_retired_cutover_refuses_before_host_actions(self):
        result = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 9)
        self.assertIn("host/compose.consolidated-", result.stderr)


class FilesystemCandidateContracts(unittest.TestCase):
    def setUp(self):
        self.container = {
            "Mounts": [
                self.bind("/repo", "/canonical", False),
                self.bind("/codex-auth", "/login-fixture", False),
                *[self.bind("/repo/" + path, "/canonical/" + path, True)
                  for path in ("build", "projects/anchor", "projects/pmc",
                               "projects/pmc_loopback", "projects/prp",
                               "shared/pmc", "boards/pano_g2_rev_b")],
            ],
            "HostConfig": {"Tmpfs": {
                "/tmp": "rw,nosuid,nodev,size=256m", "/home": "rw,nosuid,nodev,size=64m",
                "/repo/.git": "ro,nosuid,nodev,noexec,size=64k",
            }},
        }

    @staticmethod
    def bind(destination, source, writable):
        return dict(Type="bind", Destination=destination, Source=source,
                    RW=writable, Propagation="rprivate")

    def inspect(self, container, command="--filesystem-candidate-inspect", *,
                profile_args=("disabled", "")):
        args = [sys.executable, "-B", str(ROOT / "docker/control/dev_source.py"),
                command, "/canonical", "/login-fixture", *profile_args]
        return subprocess.run(args, input=json.dumps([container]), text=True,
                              capture_output=True).returncode

    def test_candidate_and_legacy_admissions_are_disjoint(self):
        self.assertEqual(self.inspect(self.container), 0)
        with_mask_entry = copy.deepcopy(self.container)
        with_mask_entry["Mounts"].append(
            dict(Type="tmpfs", Destination="/repo/.git", RW=False))
        self.assertEqual(self.inspect(with_mask_entry), 0)
        self.assertNotEqual(self.inspect(self.container, "--single-inspect"), 0)
        legacy = copy.deepcopy(self.container)
        legacy["Mounts"] = [
            self.bind("/repo", "/canonical", True), self.container["Mounts"][1],
            *[self.bind("/repo/" + path, "/canonical/" + path, False)
              for path in ("third_party", "projects/rescue", "research")],
        ]
        self.assertEqual(self.inspect(legacy, "--single-inspect"), 0)
        self.assertNotEqual(self.inspect(legacy), 0)

    def test_candidate_requires_exact_owner_selected_usb_profile(self):
        profile_mounts = {
            "disabled": [],
            "usb": [self.bind("/dev/bus/usb", "/dev/bus/usb", False)],
            "xilinx": [self.bind("/dev/bus/usb", "/dev/bus/usb", False),
                       self.bind("/run/panolab-usb/xusb_emb.hex",
                                 "/config-fixture/xusb_emb.hex", False)],
        }
        for actual, binds in profile_mounts.items():
            container = copy.deepcopy(self.container)
            container["Mounts"].extend(binds)
            for selected in profile_mounts:
                with self.subTest(actual=actual, selected=selected):
                    status = self.inspect(container, profile_args=(selected, "/config-fixture"))
                    self.assertEqual(status == 0, selected == actual)
        for args in ((), ("unknown", "/config-fixture"), ("xilinx", "relative"),
                     ("xilinx", "/invalid,path")):
            with self.subTest(args=args):
                self.assertNotEqual(self.inspect(self.container, profile_args=args), 0)

    def test_candidate_rejects_altered_or_duplicate_usb_binds(self):
        container = copy.deepcopy(self.container)
        container["Mounts"].extend([
            self.bind("/dev/bus/usb", "/dev/bus/usb", False),
            self.bind("/run/panolab-usb/xusb_emb.hex", "/config-fixture/xusb_emb.hex", False),
        ])
        args = ("xilinx", "/config-fixture")
        for index in (-2, -1):
            for change in ({"Source": "/other"}, {"RW": True}, {"RW": 0},
                           {"Propagation": "rshared"}, {"Destination": "/extra"}, None):
                with self.subTest(index=index, change=change):
                    altered = copy.deepcopy(container)
                    if change is None:
                        altered["Mounts"].append(copy.copy(altered["Mounts"][index]))
                    else:
                        altered["Mounts"][index].update(change)
                    self.assertNotEqual(self.inspect(altered, profile_args=args), 0)

    def test_rejects_wrong_bind_source_mode_or_propagation_and_missing_binds(self):
        for index, bind in enumerate(self.container["Mounts"]):
            for change in ({"Source": "/other"}, {"RW": not bind["RW"]},
                           {"RW": int(bind["RW"])}, {"Propagation": "rshared"}, None):
                with self.subTest(destination=bind["Destination"], change=change):
                    container = copy.deepcopy(self.container)
                    if change is None:
                        del container["Mounts"][index]
                    else:
                        container["Mounts"][index].update(change)
                    self.assertNotEqual(self.inspect(container), 0)

    def test_rejects_overlays_aliases_and_git_exposure(self):
        for path in ("", "/projects", "/projects/rescue", "/third_party", "/research",
                     "/shared", "/shared/source_registry.py", "/shared/pmc_other",
                     "/boards", "/boards/pano_g2_other", "/tests",
                     "/AGENTS.md", "/host", "/docker", "/agent", "/build/nested", "/.git"):
            with self.subTest(path=path):
                container = copy.deepcopy(self.container)
                container["Mounts"].append(self.bind("/repo" + path, "/canonical" + path, True))
                self.assertNotEqual(self.inspect(container), 0)
        for extra in (self.bind("/workspace", "/canonical", True),
                      dict(Type="volume", Destination="/extra"),
                      dict(Type="tmpfs", Destination="/repo/.git", RW=True)):
            with self.subTest(extra=extra):
                container = copy.deepcopy(self.container)
                container["Mounts"].append(extra)
                self.assertNotEqual(self.inspect(container), 0)
        for mask in (None, "rw,nosuid,nodev,noexec,size=64k"):
            with self.subTest(mask=mask):
                container = copy.deepcopy(self.container)
                tmpfs = container["HostConfig"]["Tmpfs"]
                if mask is None:
                    del tmpfs["/repo/.git"]
                else:
                    tmpfs["/repo/.git"] = mask
                self.assertNotEqual(self.inspect(container), 0)


if __name__=="__main__":
    unittest.main()
