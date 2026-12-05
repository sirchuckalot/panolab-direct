"""Offline tests of broker RPC handlers and the rootless upgrade script."""
import ast
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest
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

    def test_incorrect_git_mask_is_rejected(self):
        mounts = layout("/canonical", "/work", "/auth", "current")
        self.assertTrue(dev_source.mount_layout(mounts, TMPFS, "/canonical", "/work", "/auth"))
        for mask in ("rw,nosuid,nodev,noexec,size=64k", "ro"):
            self.assertFalse(dev_source.mount_layout(
                mounts, dict(TMPFS, **{"/repo/.git": mask}), "/canonical", "/work", "/auth"))


class BrokerOwnerLocalTests(unittest.TestCase):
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
    "inspect $DEV") cat "$MOCK_INSPECT";;
    'inspect --format') cat "$REPLACEMENT_LAYOUT";;
    'inspect -f')
      case "$3" in
        *'State.Running'*) echo true;;
        *'State.Status'*) echo "$ROLLBACK_STATE|true";;
        *'.Image'*) echo sha256:current;;
        *'.HostConfig.Memory'*) echo '0:0:0';;
        *'.HostConfig.ReadonlyRootfs'*) [[ "$CASE" == single_tree || -f "$MOCK_LOG.created" ]] && echo true || echo false;;
        *'.Config.Env'*) echo '["HOME=/tmp","XDG_CACHE_HOME=/tmp/.cache","PYTHONDONTWRITEBYTECODE=1"]';;
        *'/repo/research'*) echo "bind|$MOCK_ROOT/research|$REPLACEMENT_WRITABLE";;
        *) return 99;;
      esac;;
    'image inspect')
      case "$4" in
        *'.Id'*) echo sha256:current;;
        *) echo modern-unified-dev-20261123-v2;;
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
                    replacement_writable=False):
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
            shutil.copy(SOURCE, repo / "docker/control/dev_source.py")
            shutil.copy(ROOT / "host/storage_paths.py", repo / "host/storage_paths.py")
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            inspect = base / "inspect.json"
            inspect.write_text(json.dumps([{
                "Config": {"Labels": {"panolab.managed": "true"}, "User": "0:0",
                           "WorkingDir": "/repo" if case in ("single_tree", "retired_alias") else "/workspace",
                           "Env": ["CODEX_HOME=/tmp/panolab-codex" if case in ("single_tree", "retired_alias") else "CODEX_HOME=/codex-auth"]},
                "HostConfig": {"Privileged": False, "SecurityOpt": ["no-new-privileges:true"],
                               "CapDrop": ["ALL"], "Tmpfs": TMPFS},
                "Mounts": layout(repo, str(work), str(auth), case),
            }]))
            replacement = base / "replacement"
            replacement.write_text(json.dumps(layout(repo, str(work), str(auth),
                                         "writable" if replacement_writable else "single_tree")) +
                                   " " + json.dumps(TMPFS))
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
