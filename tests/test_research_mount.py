"""Offline tests of canonical source and development mount admission."""
import ast
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import uuid
import importlib.util
import shutil

ROOT = Path(__file__).resolve().parents[1]
DEV = "panolab-direct-dev-1"
RELS = ("projects", "boards", "shared", "third_party", "research", "agent",
        "specs", "tests", "docs", "host", "docker/modern")

SOURCE = ROOT / "docker/control/dev_source.py"
SPEC = importlib.util.spec_from_file_location("dev_source", SOURCE)
dev_source = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dev_source)
TMPFS = {"/tmp": "", "/home": "", "/repo/.git": dev_source.MASK}


def masked(mounts):
    return TMPFS if any(m.get("Destination") == "/repo" for m in mounts) else {}



def layout(root, workspace, auth, case):
    if case in ("single_tree", "retired_alias"):
        mounts = [(root, "/repo", True), (auth, "/codex-auth", False)]
        if case == "retired_alias":
            mounts.append((f"{root}/build", "/workspace", True))
        return [dict(Type="bind", Source=str(src), Destination=dst, RW=rw)
                for src, dst, rw in mounts + [(f"{root}/{p}", f"/repo/{p}", False)
                    for p in dev_source.PROTECTED]]
    paths = [(workspace, "/workspace", True), (auth, "/codex-auth", True)]
    if case in ("legacy", "previous"):
        for rel in RELS:
            if rel == "research" or (case == "legacy" and rel in ("projects", "shared", "third_party")):
                continue
            paths.append((f"{root}/{rel}", f"/repo/{rel}", rel == "agent"))
        if case == "legacy":
            paths.append((f"{root}/gateware", "/repo/gateware", True))
    else:
        source = f"{root}/other" if case == "wrong_source" else str(root)
        paths.append((source, "/repo", case == "writable"))
    if case == "private":
        paths.append((f"{root}/docker/private", "/repo/docker/private", False))
    mounts = [dict(Type="bind", Source=src, Destination=dst, RW=rw)
              for src, dst, rw in paths]
    if case == "unexpected_type":
        mounts.append(dict(Type="volume", Destination="/repo/.git"))
    return mounts


class CanonicalSourceAdmissionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in dev_source.ROOT_DIRS:
            directory = self.root / name
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "fixture.py").touch()
        for name in dev_source.ROOT_FILES:
            (self.root / name).touch()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)

    def test_clean_checkout_and_associated_bytecode_cache(self):
        dev_source.checkout(self.root)
        cache = self.root / "agent/__pycache__"
        cache.mkdir()
        (cache / "fixture.cpython-312.pyc").touch()
        dev_source.checkout(self.root)
        (cache / "unrelated.pyc").touch()
        with self.assertRaisesRegex(ValueError, "Unapproved source entry"):
            dev_source.checkout(self.root)

    def test_legacy_private_paths_and_untracked_files_are_rejected(self):
        for name in ("docker/.env", "docker/private", "agent/extra"):
            with self.subTest(name=name):
                path = self.root / name
                path.touch()
                with self.assertRaises(ValueError):
                    dev_source.checkout(self.root)
                path.unlink()

    def test_tracked_source_replaced_with_symlink_is_rejected(self):
        source = self.root / "README.md"
        source.unlink()
        source.symlink_to(self.root / "LICENSE")
        with self.assertRaisesRegex(ValueError, "Unapproved source entry"):
            dev_source.checkout(self.root)

    def test_single_tree_requires_exact_mounts(self):
        mounts = layout("/canonical", "/work", "/auth", "single_tree")
        self.assertTrue(dev_source.single_tree_layout(mounts, TMPFS, "/canonical", "/auth"))
        old = layout("/canonical", "/work", "/auth", "retired_alias")
        self.assertFalse(dev_source.single_tree_layout(old, TMPFS, "/canonical", "/auth"))
        self.assertTrue(dev_source.single_tree_layout(old, TMPFS, "/canonical", "/auth", legacy_alias=True))
        self.assertNotIn("dst=/workspace", " ".join(dev_source.single_tree_run_args("/canonical", "/auth")))
        for index in range(len(mounts)):
            wrong = [dict(m) for m in mounts]
            wrong[index]["RW"] = not wrong[index]["RW"]
            self.assertFalse(dev_source.single_tree_layout(wrong, TMPFS, "/canonical", "/auth"))
        self.assertFalse(dev_source.single_tree_layout(mounts + [{"Type":"bind","Source":"/old","Destination":"/old","RW":True}], TMPFS, "/canonical", "/auth"))

    def test_usb_profiles_admit_only_exact_binds_and_security(self):
        base = [dict(m, Propagation="rprivate")
                for m in layout("/canonical", "/work", "/auth", "single_tree")]
        usb = dict(Type="bind", Source="/dev/bus/usb", Destination="/dev/bus/usb",
                   RW=False, Propagation="rprivate")
        firmware = dict(usb, Source="/private/xusb_emb.hex",
                        Destination="/run/panolab-usb/xusb_emb.hex")
        host = dict(Privileged=False, ReadonlyRootfs=True, NetworkMode="default",
                    CapDrop=["ALL"], SecurityOpt=["no-new-privileges:true"])

        def admitted(profile, mounts, configuration=host):
            return dev_source.single_tree_layout(
                mounts, TMPFS, "/canonical", "/auth",
                profile=profile, config="/private", host=configuration)

        enabled = base + [usb, firmware]
        self.assertTrue(admitted("disabled", base))
        self.assertTrue(admitted("usb", base + [usb]))
        self.assertTrue(admitted("xilinx", enabled))
        self.assertFalse(admitted("disabled", enabled))
        self.assertFalse(admitted("usb", enabled))
        self.assertFalse(admitted("xilinx", base + [usb]))
        self.assertFalse(admitted("xilinx", enabled + [usb]))
        self.assertFalse(admitted("xilinx", enabled + [dict(usb, Destination="/extra")]))
        for change in (dict(Source="/other/xusb_emb.hex"), dict(RW=True),
                       dict(Propagation="rshared")):
            with self.subTest(change=change):
                self.assertFalse(admitted("xilinx", base + [usb, dict(firmware, **change)]))
        for change in (dict(NetworkMode="host"), dict(Devices=[{}]),
                       dict(DeviceRequests=[{}]), dict(DeviceCgroupRules=["c 189:* rw"]),
                       dict(SecurityOpt=["no-new-privileges:true", "seccomp=unconfined"]),
                       dict(Privileged=True), dict(CapAdd=["SYS_ADMIN"]),
                       dict(ReadonlyRootfs=False)):
            with self.subTest(change=change):
                self.assertFalse(admitted("xilinx", enabled, dict(host, **change)))
        args = dev_source.single_tree_run_args("/canonical", "/auth", "xilinx", "/private")
        self.assertIn("type=bind,src=/dev/bus/usb,dst=/dev/bus/usb,readonly,bind-propagation=rprivate", args)
        self.assertIn("type=bind,src=/private/xusb_emb.hex,dst=/run/panolab-usb/xusb_emb.hex,readonly,bind-propagation=rprivate", args)
        self.assertNotIn("--device", args)
        self.assertNotIn("--device-cgroup-rule", args)
        with self.assertRaises(ValueError):
            dev_source.single_tree_run_args("/canonical", "/auth", "unknown", "/private")

    def test_incorrect_git_mask_is_rejected(self):
        mounts = layout("/canonical", "/work", "/auth", "current")
        self.assertTrue(dev_source.mount_layout(mounts, TMPFS, "/canonical", "/work", "/auth"))
        for mask in ("rw,nosuid,nodev,noexec,size=64k", "ro"):
            self.assertFalse(dev_source.mount_layout(
                mounts, dict(TMPFS, **{"/repo/.git": mask}), "/canonical", "/work", "/auth"))

    def test_firmware_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            nodes = root / "usb"
            nodes.mkdir()
            firmware = root / "xusb_emb.hex"
            with patch.object(dev_source, "USB_NODE_DIR", str(nodes)):
                dev_source.usb_preflight("usb", directory)
                with self.assertRaises(FileNotFoundError):
                    dev_source.usb_preflight("xilinx", directory)
                firmware.write_text("synthetic firmware fixture")
                firmware.chmod(0o640)
                with self.assertRaises(ValueError):
                    dev_source.usb_preflight("xilinx", directory)
                firmware.chmod(0o600)
                dev_source.usb_preflight("xilinx", directory)
                firmware.rename(root / "other.hex")
                firmware.symlink_to(root / "other.hex")
                with self.assertRaises(ValueError):
                    dev_source.usb_preflight("xilinx", directory)



if __name__ == "__main__":
    unittest.main()
