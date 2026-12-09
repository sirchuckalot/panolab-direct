"""Offline tests of broker RPC handlers and the rootless upgrade script."""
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


class BrokerOwnerLocalTests(unittest.TestCase):
    def test_selected_usb_profiles_use_normal_serialized_admission(self):
        from types import SimpleNamespace
        names = {"engineering_idle", "single_tree_admission", "dispatch"}
        tree = ast.parse((ROOT / "docker/control/broker.py").read_text())
        functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
        for profile in ("disabled", "usb", "xilinx"):
            state = {"mount": True, "source": True, "dev": "idle", "vendor": "idle"}
            calls = []
            def command(argv, timeout):
                calls.append(argv)
                if argv[-1] == "DEV_PROBE":
                    return {"ok": True, "stdout": state["dev"]}
                if argv[-1] == "ISE_PROBE":
                    return {"ok": True, "stdout": json.dumps({"job_id": "", "state": state["vendor"]})}
                self.assertEqual(argv, ["docker", "exec", "--user", "0:0", DEV, "/bin/true"])
                return {"ok": True, "stdout": ""}
            proxy = SimpleNamespace(WORKER="ise", validate_worker=lambda command: None,
                                    call_worker=lambda request, command: {"ok": True})
            ns = dict(USB_PROFILE=profile, SINGLE_TREE=True, DEV=DEV,
                      CONTAINER_DEV_USER="0:0", DEV_BUSY_PROBE="DEV_PROBE",
                      ISE_BUSY_PROBE="ISE_PROBE", command=command, ise_proxy=proxy,
                      json=json, repo_configured=lambda name: state["mount"],
                      checked=lambda name: name, verify_dev_sources=lambda name: state["source"],
                      managed_read=lambda argv: False)
            exec(compile(ast.Module(body=functions, type_ignores=[]), "broker", "exec"), ns)
            run = ns["dispatch"]
            req = {"action": "exec", "argv": ["/bin/true"], "user": "dev"}
            with self.subTest(profile=profile):
                self.assertTrue(run(req)["ok"])
                self.assertTrue(run({"action": "ise_rpc", "tool": "build_start"})["ok"])
                self.assertEqual(run({"action": "build"})["error"], "OWNER_LOCAL_INFRASTRUCTURE_REQUIRED")
                self.assertEqual(run({"action": "exec", "argv": ["@maintenance"]})["error"],
                                 "OWNER_LOCAL_INFRASTRUCTURE_REQUIRED")
                state["dev"] = "busy"
                self.assertEqual(run(req)["error"], "ENGINEERING_BUSY")
                state["dev"] = "idle"
                state["mount"] = False
                self.assertEqual(run(req)["error"], "DEVELOPMENT_MOUNT_POLICY_FAILED")
                state["mount"] = True
                state["source"] = False
                with self.assertRaisesRegex(ValueError, "source mount admission"):
                    run(req)
                self.assertEqual(sum(a[-1] == "/bin/true" for a in calls), 1)

    def test_normal_creation_and_replacement_denied_without_docker(self):
        tree=ast.parse((ROOT/"docker/control/broker.py").read_text())
        dispatch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="dispatch")
        def forbidden(*args,**kwargs):
            self.fail("ordinary request reached Docker")
        ns={"command":forbidden}
        exec(compile(ast.Module(body=[dispatch],type_ignores=[]),"broker","exec"),ns)
        for request in (
            {"action":"build"}, {"action":"pull","image":"ubuntu:24.04"},
            {"action":"create"}, {"action":"attach_checkout"},
            {"action":"ise_e2e","operation":"start"},
            {"action":"ise_e2e","operation":"preflight"},
            {"action":"exec","argv":["@ise-e2e","start"]},
            {"action":"exec","argv":["@ise-e2e","preflight"]},
        ):
            with self.subTest(request=request):
                self.assertEqual(ns["dispatch"](request),{"ok":False,"error":"OWNER_LOCAL_INFRASTRUCTURE_REQUIRED"})

    def test_broker_uses_installed_code_and_bounded_stage_mounts(self):
        import yaml
        broker=yaml.safe_load((ROOT/"docker/compose.manage.yaml").read_text())["services"]["docker-broker"]
        self.assertEqual(broker["entrypoint"],["python3","-u","/usr/local/bin/panolab-broker.py"])
        self.assertTrue(broker["read_only"])
        mounts={v["target"]:v for v in broker["volumes"] if isinstance(v,dict)}
        self.assertTrue(mounts["/repo/build/ise-staging"]["read_only"])
        self.assertFalse(mounts["/ise-projects"].get("read_only",False))
        self.assertNotIn("/usr/local/lib/panolab-control",mounts)
        self.assertNotIn("importlib.reload",(ROOT/"docker/control/broker.py").read_text())


HOST_MOCK = r"""
id() { echo 1000; }
docker() {
  shift 2  # Mock Docker's rootless socket option.
  printf '%s\n' "$*" >> "$MOCK_LOG"
  case "$1 $2" in
    'info --format') echo '["name=rootless"]';;
    'container inspect') [[ "$3" == "$DEV" && "$CASE" != absent ]];;
    "inspect $DEV")
      if [[ -f "$MOCK_LOG.created" ]]; then cat "$REPLACEMENT_LAYOUT"; else cat "$MOCK_INSPECT"; fi;;
    'inspect -f')
      case "$3" in
        *'State.Running'*) echo true;;
        *'State.Status'*) echo "$ROLLBACK_STATE|true";;
        *'.Image'*) echo sha256:current;;
        *'.HostConfig.Memory'*) echo '0:0:0';;
        *'.HostConfig.ReadonlyRootfs'*) [[ "$CASE" == single_tree || -f "$MOCK_LOG.created" ]] && echo true || echo false;;
        *'range .Config.Env'*) printf 'PANOLAB_DEV_USB_PROFILE=%s\n' "$BROKER_PROFILE";;
        *'.Config.Env'*) echo '["HOME=/tmp","XDG_CACHE_HOME=/tmp/.cache","PYTHONDONTWRITEBYTECODE=1"]';;
        *'/repo/research'*) echo "bind|$MOCK_ROOT/research|$REPLACEMENT_WRITABLE";;
        *) return 99;;
      esac;;
    'image inspect')
      case "$4" in
        *'.Id'*) echo sha256:current;;
        *) echo modern-unified-dev-20261209-native-ofl;;
      esac;;
    'ps -a')
      if [[ "$HAS_ROLLBACK" == yes ]]; then
        echo panolab-direct-dev-1-rollback-20261124T064116Z
      fi;;
    'exec panolab-direct-dev-1')
      case "${4:-}" in
        /sys/fs/cgroup/cpu.max) echo 'max 100000';;
        /sys/fs/cgroup/memory.max) echo max;;
        /sys/fs/cgroup/pids.max) echo 256;;
      esac;;
    'run -d') touch "$MOCK_LOG.created";;
    'run --rm'|'exec -e'|"stop -t"|"rename $DEV"|rm*|start*|rename*) :;;
    *) echo "Unexpected mock command: $*" >&2; return 99;;
  esac
}
export -f id docker
exec bash "$@"
"""


class HostResearchUpgradeTests(unittest.TestCase):
    def run_upgrade(self, case, has_rollback=False, rollback_state="exited",
                    replacement_writable=False, old_profile="disabled",
                    profile="disabled", broker_profile=None, provision_firmware=True):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            repo, config, data = (base / name for name in ("repo", "config", "data"))
            for root in (config, data):
                root.mkdir(mode=0o700)
            work, auth = data / "agent-workspace", config / "codex-auth"
            for path in (work, auth, repo / ".git", *(repo / rel for rel in RELS)):
                path.mkdir(parents=True)
            for rel in dev_source.ROOT_DIRS:
                directory = repo / rel
                directory.mkdir(exist_ok=True, parents=True)
                (directory / "fixture").touch()
            for rel in dev_source.ROOT_FILES:
                (repo / rel).touch()
            # Stub the USB-directory stat in the subprocess while retaining the
            # exact bind recipe and real local firmware checks.
            (repo / "docker/control/dev_source.py").write_text(SOURCE.read_text().replace(
                "metadata = os.lstat(source)",
                "metadata = os.lstat(config if destination == USB_NODE_DIR else source)"))
            shutil.copy(ROOT / "host/storage_paths.py", repo / "host/storage_paths.py")
            if provision_firmware:
                firmware = config / "xusb_emb.hex"
                firmware.write_text("synthetic fixture")
                firmware.chmod(0o600)
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            def mounts_for(layout_name, usb_profile):
                mounts = layout(repo, str(work), str(auth), layout_name)
                mounts.extend(dict(Type="bind", Source=source, Destination=target, RW=writable)
                              for target, (source, writable) in
                              dev_source.usb_binds(usb_profile, str(config)).items())
                return [dict(m, Propagation="rprivate") for m in mounts]

            host = dict(Privileged=False, ReadonlyRootfs=True, NetworkMode="default",
                        SecurityOpt=["no-new-privileges:true"], CapDrop=["ALL"], Tmpfs=TMPFS)
            inspect = base / "inspect.json"
            inspect.write_text(json.dumps([{
                "Config": {"Labels": {"panolab.managed": "true"}, "User": "0:0",
                           "WorkingDir": "/repo" if case in ("single_tree", "retired_alias") else "/workspace",
                           "Env": ["CODEX_HOME=/tmp/panolab-codex" if case in ("single_tree", "retired_alias") else "CODEX_HOME=/codex-auth"]},
                "HostConfig": host,
                "Mounts": mounts_for(case, old_profile),
            }]))
            replacement = base / "replacement"
            replacement.write_text(json.dumps([{
                "Mounts": mounts_for("writable" if replacement_writable else "single_tree", profile),
                "HostConfig": host,
            }]))
            log = base / "calls"
            sock = str(base / "fake.sock")
            with socket.socket(socket.AF_UNIX) as fixture:
                fixture.bind(sock)
                result = subprocess.run(
                    ["bash", "-c", HOST_MOCK, "mock",
                     str(ROOT / "host/upgrade-dev-image.sh"),
                     str(repo), sock, str(work), str(auth)],
                    env={**os.environ, "DEV": DEV, "CASE": case,
                         "ROLLBACK_STATE": rollback_state,
                         "REPLACEMENT_WRITABLE": str(replacement_writable).lower(),
                         "HAS_ROLLBACK": "yes" if has_rollback else "no",
                         "MOCK_LOG": str(log), "MOCK_INSPECT": str(inspect),
                         "MOCK_ROOT": str(repo), "REPLACEMENT_LAYOUT": str(replacement),
                         "PANOLAB_DEV_USB_PROFILE": profile,
                         "BROKER_PROFILE": profile if broker_profile is None else broker_profile,
                         "PANOLAB_CONFIG_DIR": str(config), "PANOLAB_DATA_DIR": str(data)},
                    text=True, capture_output=True, check=False,
                )
            return result, log.read_text()

    def test_create_or_migrate_supported_layouts(self):
        for case, prior in (("absent", False), ("legacy", False), ("previous", True), ("retired_alias", True)):
            with self.subTest(case=case):
                result, calls = self.run_upgrade(case, prior)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("DEV_UPGRADE_RESULT=PASS", result.stdout)
                run = next(line for line in calls.splitlines() if line.startswith("run -d"))
                self.assertIn("dst=/repo ", run)
                self.assertNotIn("dst=/workspace", run)
                self.assertIn("dst=/codex-auth,readonly", run)
                self.assertIn("--tmpfs /repo/.git:" + dev_source.MASK, run)
                self.assertIn("--restart unless-stopped", run)
                self.assertIn("--read-only",run)
                self.assertIn("--env HOME=/tmp",run)
                self.assertIn("sha256:current", run)
                for path in ("/repo/docker/private", "/repo/docker/.env"):
                    self.assertNotIn(path, run)
                    self.assertIn("test ! -e " + path, calls)
                self.assertNotIn("\nrm ", calls)
                self.assertNotIn("\nrename panolab-direct-dev-1-rollback-", calls)
                if case != "absent":
                    self.assertIn("ROLLBACK_CONTAINER=", result.stdout)

    def test_current_layout_returns_without_replacement(self):
        result, calls = self.run_upgrade("single_tree", True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("DEV_IMAGE_AND_SOURCE_MOUNTS_ALREADY_CURRENT=1", result.stdout)
        self.assertNotIn("\nstop ", calls)
        self.assertNotIn("\nrun -d", calls)

    def test_same_image_usb_activation_and_revocation_replace_dev(self):
        for previous, requested in (("disabled", "xilinx"), ("xilinx", "disabled")):
            with self.subTest(previous=previous, requested=requested):
                result, calls = self.run_upgrade("single_tree", old_profile=previous, profile=requested)
                self.assertEqual(result.returncode, 0, result.stderr)
                run = next(line for line in calls.splitlines() if line.startswith("run -d"))
                self.assertEqual("dst=/dev/bus/usb," in run, requested == "xilinx")
                self.assertEqual("dst=/run/panolab-usb/xusb_emb.hex," in run, requested == "xilinx")

    def test_usb_prerequisites_fail_before_container_replacement(self):
        for options, error in (({"broker_profile": "disabled"}, "Refresh and verify the broker"),
                               ({"provision_firmware": False}, "USB profile prerequisites failed")):
            with self.subTest(options=options):
                result, calls = self.run_upgrade("single_tree", profile="xilinx", **options)
                self.assertEqual(result.returncode, 9)
                self.assertIn(error, result.stderr)
                self.assertNotIn("\nstop ", calls)
                self.assertNotIn("\nrun -d", calls)

    def test_failed_usb_replacement_restores_disabled_dev(self):
        result, calls = self.run_upgrade("single_tree", profile="xilinx",
                                         replacement_writable=True)
        self.assertNotEqual(result.returncode, 0)
        saved = next(line.split()[-1] for line in calls.splitlines()
                     if line.startswith(f"rename {DEV} "))
        self.assertIn(f"rename {saved} {DEV}", calls)
        self.assertIn(f"start {DEV}", calls)

    def test_canonical_writable_root_is_replaced(self):
        result,calls=self.run_upgrade("current_writable_root")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn("DEV_UPGRADE_RESULT=PASS",result.stdout)
        run=next(line for line in calls.splitlines() if line.startswith("run -d"))
        self.assertIn("--read-only",run)

    def test_unexpected_layout_is_rejected_before_mutation(self):
        for case in ("writable", "wrong_source", "private", "unexpected_type"):
            with self.subTest(case=case):
                result, calls = self.run_upgrade(case)
                self.assertEqual(result.returncode, 9, result.stderr)
                self.assertIn("differs from approved configuration", result.stderr)
                self.assertNotIn("\nrun ", calls)
                self.assertNotIn("\nstop ", calls)

    def test_running_rollback_blocks_migration(self):
        result, calls = self.run_upgrade("previous", True, "running")
        self.assertEqual(result.returncode, 9, result.stderr)
        self.assertIn("not a stopped managed dev container", result.stderr)
        self.assertNotIn("\nstop ", calls)

    def test_failed_replacement_restores_previous_dev_and_retains_prior_rollback(self):
        result, calls = self.run_upgrade("previous", True, replacement_writable=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("restoring the previous dev", result.stderr)
        saved = next(line.split()[-1] for line in calls.splitlines()
                     if line.startswith(f"rename {DEV} "))
        self.assertIn(f"rename {saved} {DEV}", calls)
        self.assertIn(f"start {DEV}", calls)
        self.assertNotIn("rm panolab-direct-dev-1-rollback-", calls)
