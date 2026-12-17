import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("refresh_state", ROOT / "access-refresh-state.py")
state = importlib.util.module_from_spec(spec)
spec.loader.exec_module(state)
A = "sha256:" + "a" * 64
B = "sha256:" + "b" * 64
C = "sha256:" + "c" * 64
WORK = "git-autonomy-access-refresh.AbCd1234"


class RefreshJournal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.seed = ROOT / "access-refresh-baseline.json"
        self.journal = self.root / "state.json"
        self.initial = json.loads(self.seed.read_text())["deployments"][0]["image"]

    def write(self, data):
        self.journal.write_text(json.dumps(data))
        self.journal.chmod(0o600)

    def current(self):
        return state.read(self.journal, self.seed)[1]

    def test_bootstrap_reads_recorded_identity_without_mutation(self):
        self.assertEqual(self.current(), self.initial)
        self.assertFalse(self.journal.exists())

    def test_two_successive_refreshes_and_same_image(self):
        state.record(self.journal, self.seed, self.initial, A, WORK)
        self.assertEqual(self.current(), A)
        state.record(self.journal, self.seed, A, B, WORK)
        self.assertEqual(self.current(), B)
        state.record(self.journal, self.seed, B, B, WORK)
        history = json.loads(self.journal.read_text())["deployments"]
        self.assertEqual([r["image"] for r in history], [self.initial, A, B, B])
        self.assertEqual(self.journal.stat().st_mode & 0o777, 0o600)

    def test_unexpected_live_baseline_never_advances(self):
        state.record(self.journal, self.seed, self.initial, A, WORK)
        before = self.journal.read_bytes()
        with self.assertRaises(ValueError):
            state.record(self.journal, self.seed, self.initial, B, WORK)
        self.assertEqual(self.journal.read_bytes(), before)

    def test_malformed_journal_does_not_fall_back(self):
        self.journal.write_text("bad json")
        self.journal.chmod(0o600)
        with self.assertRaises(ValueError):
            self.current()

    def test_tampered_scope_or_chain_rejected(self):
        state.record(self.journal, self.seed, self.initial, A, WORK)
        good = json.loads(self.journal.read_text())
        for edit in ("scope", "seed", "chain", "image", "empty"):
            bad = copy.deepcopy(good)
            if edit == "scope":
                bad["project"] = "other"
            elif edit == "seed":
                bad["deployments"][0]["image"] = C
            elif edit == "chain":
                bad["deployments"][1]["previous_image"] = C
            elif edit == "image":
                bad["deployments"][1]["image"] = "latest"
            else:
                bad["deployments"] = []
            self.write(bad)
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.current()

    def test_symlink_rejected(self):
        self.journal.symlink_to(self.seed)
        with self.assertRaises(OSError):
            self.current()

    def test_nonprivate_journal_rejected(self):
        self.write(json.loads(self.seed.read_text()))
        self.journal.chmod(0o644)
        with self.assertRaises(ValueError):
            self.current()

    def test_failed_atomic_replace_preserves_previous_success(self):
        state.record(self.journal, self.seed, self.initial, A, WORK)
        before = self.journal.read_bytes()
        with patch.object(os, "replace", side_effect=OSError("injected")):
            with self.assertRaises(OSError):
                state.record(self.journal, self.seed, A, B, WORK)
        self.assertEqual(self.journal.read_bytes(), before)
        self.assertEqual(list(self.root.iterdir()), [self.journal])

    def test_invalid_transition_leaves_seed_unmodified(self):
        before = self.seed.read_bytes()
        for old, new, work in [(A, B, WORK), (self.initial, "latest", WORK),
                               (self.initial, B, "../escape")]:
            with self.assertRaises(ValueError):
                state.record(self.journal, self.seed, old, new, work)
        self.assertFalse(self.journal.exists())
        self.assertEqual(self.seed.read_bytes(), before)



class MockRefreshFlow(unittest.TestCase):
    """Run the shell workflow with disposable paths and mocked host commands.

    Only host admission/path fixtures and the private model digest are
    substituted in the test copy. Production guards are unchanged.
    """
    def setUp(self):
        import hashlib
        import shutil
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        (self.root / "build/final-native-cutover.vdLW2w1Q").mkdir(parents=True)
        (self.root / "host").mkdir()
        (self.root / "docker/control").mkdir(parents=True)
        (self.root / "docker/control/test_repo_gateway.py").touch()
        for name in ("access-refresh-state.py", "access-refresh-baseline.json"):
            shutil.copyfile(ROOT / name, self.root / "host" / name)
        self.seed = json.loads((ROOT / "access-refresh-baseline.json").read_text())
        self.initial = self.seed["deployments"][0]["image"]
        self.live = self.root / "live"
        self.live.write_text(self.initial)
        self.trace = self.root / "trace"
        self.journal = self.root / "build/access-refresh-state.json"
        model = self.root / "build/final-native-cutover.vdLW2w1Q/final-model.json"
        model.write_text(json.dumps({"services": {"manager-consolidated": {
            "build": {}, "image": self.initial,
            "volumes": [{"type": "bind", "source": str(self.root), "target": "/repo",
                         "bind": {"create_host_path": True}}]}}}))
        self.script = self.root / "refresh.sh"
        text = (ROOT / "access-refresh.sh").read_text()
        text = text.replace('(( EUID != 0 )) && [[ -t 0 && -t 1 ]] || die \'Use the owner-local terminal.\'', ': # fixture: owner terminal')
        text = text.replace('[[ $repo == "$HOME/Projects/repos/panolab-direct-main" ]] || die \'Use the canonical laptop checkout.\'', ': # fixture: disposable checkout')
        text = text.replace('[[ -S $socket && -O $socket && ! -L $socket ]] || die \'Rootless Docker socket unavailable.\'', ': # fixture: mocked Docker socket')
        text = text.replace(self.seed["model_sha256"], hashlib.sha256(model.read_bytes()).hexdigest())
        # Invoke mock interpreters explicitly; /tmp may be mounted noexec.
        text = text.replace("unset DOCKER_HOST DOCKER_CONTEXT",
            'unset DOCKER_HOST DOCKER_CONTEXT\n'
            'docker() { python3 "$MOCK_ROOT/bin/docker" "$@"; }\n'
            'curl() { sh "$MOCK_ROOT/bin/curl" "$@"; }\n'
            'sleep() { :; }')
        self.script.write_text(text)
        self.env = dict(os.environ, PATH=str(self.bin)+os.pathsep+os.environ["PATH"],
                        MOCK_ROOT=str(self.root), MOCK_NEW=A, MOCK_FAIL="")
        self.command("docker", r"""#!/usr/bin/env python3
import os,sys,pathlib
root=pathlib.Path(os.environ["MOCK_ROOT"])
a=sys.argv[3:]
live=root/"live"
new=os.environ["MOCK_NEW"]
fail=os.environ["MOCK_FAIL"]
with (root/"trace").open("a") as f: f.write(" ".join(a)+"\n")
if a[0]=="info": print('["name=rootless"]')
elif a[:2]==["buildx","inspect"]: print("Driver: docker\nEndpoint: default")
elif a[:2]==["buildx","build"]:
    if fail=="build": sys.exit(1)
elif a[:2]==["container","inspect"]:
    if "panolab-direct-dev-1" in a: print("dev unchanged true\nise unchanged true")
    else:
        print(live.read_text()+" true"+(" panolab-native manager-consolidated" if "Labels" in a[3] else ""))
elif a[:2]==["image","inspect"]:
    print("sha256:89094557a961ff6a339ab9b66c1f8fdaadd38c04f4c966e2b247ddd7801eb8d3 linux/amd64" if a[-1]=="panolab-direct-repo-git:local" else new)
elif a[0]=="run":
    if fail=="test": sys.exit(1)
elif a[0]=="compose":
    if "up" in a: live.write_text(new)
else: sys.exit("unexpected Docker invocation")
""")
        self.command("curl", """#!/bin/sh
[ "$MOCK_FAIL" != init ] || exit 1
printf '%s\\n' '{"id":1,"result":{"protocolVersion":"2025-06-18"}}'
""")
        self.command("sleep", "#!/bin/sh\nexit 0\n")

    def command(self, name, text):
        path = self.bin / name
        path.write_text(text)
        path.chmod(0o700)

    def run_refresh(self, new=A, fail=""):
        import subprocess
        return subprocess.run(["bash", str(self.script)], cwd=self.root,
                              env=dict(self.env, MOCK_NEW=new, MOCK_FAIL=fail),
                              capture_output=True, text=True, timeout=60)

    def test_refresh_twice_uses_last_success(self):
        for new in (A, B):
            result = self.run_refresh(new)
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            self.assertEqual(state.read(self.journal, ROOT / "access-refresh-baseline.json")[1], new)

    def test_unexpected_live_image_stops_before_build(self):
        self.live.write_text(C)
        result = self.run_refresh()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("differs from the last recorded", result.stderr)
        self.assertNotIn("buildx build", self.trace.read_text())
        self.assertFalse(self.journal.exists())

    def test_gateway_failure_does_not_recreate_or_record(self):
        result = self.run_refresh(fail="test")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.live.read_text(), self.initial)
        self.assertFalse(self.journal.exists())

    def test_failed_initialization_does_not_record_and_next_run_refuses(self):
        result = self.run_refresh(fail="init")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Local MCP initialization failed", result.stderr)
        self.assertEqual(self.live.read_text(), A)
        self.assertFalse(self.journal.exists())
        self.assertNotEqual(self.run_refresh(B).returncode, 0)


if __name__ == "__main__":
    unittest.main()
