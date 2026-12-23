"""Exercise the CLI against a gated synthetic Codex executable."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
FAKE_CODEX = r"""
import json
import os
from pathlib import Path
import signal
import sys
import time

resume = os.getenv("FAKE_RESUME")
session = os.getenv("FAKE_SESSION", resume or "12345678-1234-4234-8234-123456789abc")
expected = ["exec", *(["resume"] if resume else []),
            "--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox",
            "--json", "--output-last-message"]
assert sys.argv[1:1+len(expected)] == expected
report = Path(sys.argv[1+len(expected)])
images = json.loads(os.getenv("FAKE_IMAGES", "[]"))
if images:
    assert sys.argv[2+len(expected):] == [*[f"--image={path}" for path in images], "--", "-"]
    assert all(Path(path).read_bytes() == b"fixture" for path in images)
else:
    assert sys.argv[2+len(expected):] == ([resume, "-"] if resume else ["-"])
Path("received").write_bytes(sys.stdin.buffer.read())
if session:
    print(json.dumps({"type":"thread.started","thread_id":session}), flush=True)
print(json.dumps({"type":"turn.started"}), flush=True)
print("native stderr", file=sys.stderr, flush=True)
Path("ready.tmp").write_text(str(os.getppid()))
Path("ready.tmp").rename("ready")
deadline = time.monotonic() + 15
while not Path("release").exists():
    if time.monotonic() >= deadline:
        sys.exit(99)
    time.sleep(0.01)
if os.environ["FAKE_MESSAGE"]:
    report.write_text(os.environ["FAKE_MESSAGE"] + "\n")
completion = os.getenv("FAKE_COMPLETION", "completed" if os.environ["FAKE_EXIT"] == "0" else "failed")
if completion == "malformed":
    print('{"type":"turn.completed"', flush=True)
if completion in ("completed", "malformed"):
    print(json.dumps({"type":"turn.completed","usage":{"input_tokens":42,
                     "cached_input_tokens":12,"output_tokens":9}}), flush=True)
elif completion == "failed":
    print(json.dumps({"type":"turn.failed","error":{"message":"synthetic failure"}}), flush=True)
Path("done").touch()
if os.environ["FAKE_EXIT"] == "signal":
    os.kill(os.getpid(), signal.SIGTERM)
sys.exit(int(os.environ["FAKE_EXIT"]))
"""


class LauncherTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=os.environ.get('PANOLAB_TEST_TMP', '/repo/build'))
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.launcher = self.root / "launcher.py"
        repo = self.root / "repo"
        repo.mkdir()
        self.build = repo / "build"
        self.build.mkdir()
        self.policy = repo / "AGENTS.md"
        self.policy.write_bytes(b"# Fixture policy\r\nExact canonical bytes.\n")
        source = (HERE / "launcher.py").read_text().replace(
            'REPO = Path("/repo")',
            f"REPO = Path({str(repo)!r})",
        )
        self.launcher.write_text(source)
        (self.root / "artifact.py").write_bytes((HERE / "artifact.py").read_bytes())
        self.manifest = self.build / "manifest.json"
        self.required = repo / "required.txt"
        self.required.write_text("required source")
        self.required_dir = repo / "required-dir"
        self.required_dir.mkdir()
        self.declaration = dict(
            files=[dict(path=str(self.required),
                        sha256=hashlib.sha256(self.required.read_bytes()).hexdigest())],
            directories=[str(self.required_dir)], executables=["codex"],
        )
        self.write_manifest()
        self.prompt = self.build / "source.txt"
        self.prompt.write_bytes(b"original prompt\n")
        self.workdir = repo
        fake = self.root / "codex"
        fake.write_text(f"#!{sys.executable}\n" + FAKE_CODEX)
        fake.chmod(0o700)
        self.env = dict(os.environ, PATH=str(self.root))
        self.assertTrue(os.access(fake, os.X_OK), 'synthetic executable is not runnable')
        self.assertEqual(__import__('shutil').which('codex', path=self.env['PATH']), str(fake))
        self.env["FAKE_MESSAGE"] = "Implementation findings, subject to independent review."
        self.job_id = None
        self.addCleanup(self.release_job)

    def wait_for(self, predicate):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if result := predicate():
                return result
            time.sleep(0.025)
        self.fail("condition did not become true")

    def release_job(self):
        (self.workdir / "release").touch()
        if self.job_id and (self.workdir / "ready").exists():
            self.wait_for(lambda: (self.workdir / "done").exists())
            self.wait_for(lambda: self.status()["state"] != "running")

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, str(self.launcher), *map(str, args)],
            env=self.env, capture_output=True, text=True, timeout=5,
        )

    def write_manifest(self):
        self.manifest.write_text(json.dumps(self.declaration))

    def start_job(self, workdir=None, prompt=None, resume=None, images=(), image_list=None):
        return self.cli("start", "--workdir", workdir or self.workdir,
                        "--prompt-file", prompt or self.prompt, "--prerequisites", self.manifest,
                        *(["--resume", resume] if resume else []),
                        *(["--image-list", image_list] if image_list is not None else []),
                        *(arg for image in images for arg in ("--image", image)))

    def launch(self, exit_code, resume=None, images=(), image_list=None):
        self.env["FAKE_EXIT"] = str(exit_code)
        result = self.start_job(resume=resume, images=images, image_list=image_list)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.job_id = result.stdout.strip()
        self.assertRegex(self.job_id, r"^[0-9a-f]{32}$")
        self.job = self.build / "codex-jobs" / self.job_id
        self.wait_for(lambda: (self.workdir / "ready").exists())
        self.assertFalse((self.workdir / "release").exists())

    def status(self, command="status"):
        result = self.cli(command, self.job_id)
        status = json.loads(result.stdout)
        blocked = status.get("infrastructure_verdict") == "INFRASTRUCTURE_BLOCKED"
        self.assertEqual(result.returncode, 2 if blocked else 0, result.stderr)
        if blocked:
            self.assertTrue(result.stderr.startswith("INFRASTRUCTURE_BLOCKED "))
        return status

    def finish(self):
        (self.workdir / "release").touch()
        def finished():
            result = self.status("result")
            return result if result["state"] != "running" else None
        return self.wait_for(finished)

    def wait_output(self, *args):
        result = self.cli("wait", self.job_id, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        self.assertEqual(result.stdout, json.dumps(payload, separators=(",", ":")) + "\n")
        self.assertEqual(payload.pop("job_id"), self.job_id)
        elapsed = payload.pop("elapsed_seconds")
        self.assertGreaterEqual(elapsed, 0)
        return payload, elapsed

    def test_wait_terminal(self):
        self.launch(7)
        self.finish()
        payload, _ = self.wait_output()
        self.assertEqual(payload, dict(state="failed", exit_code=7,
                                       final_message=self.env["FAKE_MESSAGE"] + "\n",
                                       final_message_truncated=False))

    def test_wait_running_timeout(self):
        self.launch(0)
        payload, elapsed = self.wait_output("--timeout", "0.05")
        self.assertEqual(payload, {"state": "running"})
        self.assertGreaterEqual(elapsed, 0.05)
        self.assertEqual(self.status()["state"], "running")

    def test_wait_unknown_id(self):
        unknown = "f" * 32
        result = self.cli("wait", unknown)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, self.cli("status", unknown).stderr)

    def test_wait_timeout_bounds(self):
        for value in ("170.1", "-1", "nan", "inf"):
            with self.subTest(value=value):
                result = self.cli("wait", "f" * 32, "--timeout", value)
                self.assertEqual(result.returncode, 2)
                self.assertIn("argument --timeout", result.stderr)

    def test_wait_utf8_truncation(self):
        self.env["FAKE_MESSAGE"] = "a" * 4095 + "€"
        self.launch(0)
        self.finish()
        payload, _ = self.wait_output("--timeout", "0")
        self.assertEqual(payload, dict(state="succeeded", exit_code=0,
                                       final_message="a" * 4095, final_message_truncated=True))

    def test_detached_running_and_success(self):
        self.launch(0)
        running = self.status()
        self.assertEqual(running["state"], "running")
        self.assertEqual(self.status("result")["state"], "running")
        self.assertIsNone(running["exit_code"])
        self.assertIsNone(running["finished_at"])
        self.prompt.write_text("edited prompt")
        received = (self.workdir / "received").read_bytes()
        self.assertEqual(received, b"original prompt\n")
        self.assertNotIn(self.policy.read_bytes(), received)
        self.assertEqual((self.job / "prompt.txt").read_bytes(), received)
        self.assertEqual(running["policy_sha256"], hashlib.sha256(self.policy.read_bytes()).hexdigest())
        self.assertEqual((self.job / "prompt.txt").stat().st_mode & 0o777, 0o400)
        self.assertEqual(json.loads((self.job / "status.json").read_text())["workdir"],
                         str(self.workdir))

        response = self.cli("tail", self.job_id, "--bytes", 256)
        self.assertEqual(response.returncode, 0, response.stderr)
        tail = json.loads(response.stdout)
        self.assertEqual(tail["source"], "events.jsonl")
        self.assertIn("thread.started", tail["tail"])
        self.assertFalse(list(self.job.glob("tail-*.log")))

        result = self.finish()
        self.assertEqual((result["state"], result["exit_code"]), ("succeeded", 0))
        self.assertIsNone(result["engineering_outcome"])
        self.assertIsNone(result["infrastructure_verdict"])
        self.assertEqual(result["native_turn_state"], "completed")
        self.assertEqual(result["native_session_id"], "12345678-1234-4234-8234-123456789abc")
        self.assertEqual(result["usage"], dict(input_tokens=42, cached_input_tokens=12,
                                               output_tokens=9))
        self.assertEqual(result["event_parse_errors"], 0)
        self.assertEqual((self.job / result["log_file"]).read_bytes(), b"native stderr\n")
        self.assertEqual((self.job / result["final_message_file"]).read_text(),
                         self.env["FAKE_MESSAGE"] + "\n")
        self.assertEqual(result["events_file"], "events.jsonl")
        self.assertLessEqual(result["created_at"], result["started_at"])
        self.assertLessEqual(result["started_at"], result["finished_at"])
        self.assertTrue(result["finished_at"].endswith("+00:00"))

    def test_failure_preserves_exit_code(self):
        self.launch(37)
        result = self.finish()
        self.assertEqual((result["state"], result["exit_code"]), ("failed", 37))

    def test_signal_preserves_process_return_code(self):
        self.launch("signal")
        result = self.finish()
        self.assertEqual((result["state"], result["exit_code"]),
                         ("failed", -signal.SIGTERM))

    def test_lost_supervisor(self):
        self.launch(0)
        supervisor = int((self.workdir / "ready").read_text())
        os.kill(supervisor, signal.SIGKILL)

        def lost():
            result = self.status("result")
            return result if result["state"] == "lost" else None

        result = self.wait_for(lost)
        self.assertEqual(result["infrastructure_verdict"], "INFRASTRUCTURE_BLOCKED")
        self.assertIsNone(result["exit_code"])
        self.assertIsNone(result["finished_at"])
        self.assertEqual(self.finish()["state"], "lost")

    def assert_admission_block(self, resource, result=None):
        result = self.start_job() if result is None else result
        self.assertEqual(result.returncode, 2, result.stderr)
        prefix = "INFRASTRUCTURE_BLOCKED "
        self.assertTrue(result.stderr.startswith(prefix), result.stderr)
        details = json.loads(result.stderr[len(prefix):])
        self.assertEqual(details["resource"], str(resource))
        self.assertTrue(details["last_step"])
        self.assertEqual(result.stdout, "")
        self.assertFalse((self.build / "codex-jobs").exists())
        self.assertFalse((self.workdir / "ready").exists())
        return details

    def test_missing_executable(self):
        self.declaration["executables"].append("no-such-panolab-tool")
        self.write_manifest()
        self.assert_admission_block("no-such-panolab-tool")

    def test_missing_codex(self):
        self.env["PATH"] = str(self.root / "missing")
        self.assert_admission_block("codex")

    def test_missing_file(self):
        self.required.unlink()
        self.assert_admission_block(self.required)

    def test_missing_directory(self):
        self.required_dir.rmdir()
        self.assert_admission_block(self.required_dir)

    def test_file_permissions(self):
        self.required.chmod(0)
        self.assert_admission_block(self.required)

    def test_directory_permissions(self):
        self.required_dir.chmod(0o600)
        self.assert_admission_block(self.required_dir)

    def test_bad_digest(self):
        self.required.write_text("changed")
        self.assertIn("expected SHA-256", self.assert_admission_block(self.required)["error"])

    def test_malformed_manifest(self):
        self.manifest.write_text('{"files":[],"files":[],"directories":[],"executables":[]}')
        self.assertIn("duplicate JSON key", self.assert_admission_block(self.manifest)["error"])

    def test_absent_manifest(self):
        self.manifest.unlink()
        self.assert_admission_block(self.manifest)

    def test_manifest_is_optional(self):
        self.env["FAKE_EXIT"] = "0"
        result = self.cli("start", "--workdir", self.workdir, "--prompt-file", self.prompt)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.job_id = result.stdout.strip()
        self.job = self.build / "codex-jobs" / self.job_id
        self.wait_for(lambda: (self.workdir / "ready").exists())
        self.assertEqual(self.finish()["native_turn_state"], "completed")

    def test_native_resume_command(self):
        self.env["FAKE_EXIT"] = "0"
        self.env["FAKE_RESUME"] = "87654321-4321-4321-8321-cba987654321"
        result = self.cli("start", "--workdir", self.workdir, "--prompt-file", self.prompt,
                          "--resume", self.env["FAKE_RESUME"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.job_id = result.stdout.strip()
        self.job = self.build / "codex-jobs" / self.job_id
        self.wait_for(lambda: (self.workdir / "ready").exists())
        terminal = self.finish()
        self.assertEqual(terminal["native_session_id"], self.env["FAKE_RESUME"])
        self.assertEqual(terminal["resume_session"], self.env["FAKE_RESUME"])

    def stage_image(self, name):
        import artifact
        from base64 import b64encode

        item = dict(name=name, size=7, sha256=artifact.sha(b"fixture"))
        with artifact.store(self.build, create=True) as root:
            artifact_id = artifact.begin(root, item)
            with artifact.directory(artifact_id, root) as fd:
                artifact.chunk(fd, item, 0, b64encode(b"fixture").decode())
                artifact.complete(root, artifact_id, fd, item)
        return artifact.load(artifact_id, self.build)

    def test_repeatable_image_arguments_and_status(self):
        items, paths = zip(self.stage_image("one.png"), self.stage_image("two.webp"))
        self.env["FAKE_IMAGES"] = json.dumps(list(map(str, paths)))
        self.launch(0, images=[item["id"] for item in items])
        self.assertEqual(self.finish()["attachments"], list(items))

    def test_ordered_image_list_accepts_19_and_32(self):
        items, paths = zip(*(self.stage_image(f"frame-{index}.png") for index in range(32)))
        self.env["FAKE_IMAGES"] = json.dumps(list(map(str, paths[:19])))
        ids = [item["id"] for item in items]
        self.launch(0, image_list=json.dumps(ids[:19]))
        self.assertEqual(self.finish()["attachments"], list(items[:19]))

        (self.workdir / "ready").unlink()
        (self.workdir / "release").unlink()
        self.env["FAKE_IMAGES"] = json.dumps(list(map(str, reversed(paths))))
        self.launch(0, image_list=json.dumps(ids[::-1]))
        self.assertEqual(self.finish()["attachments"], list(reversed(items)))

    def test_image_list_rejects_invalid_inputs_and_drift(self):
        item, path = self.stage_image("frame.png")
        artifact_id = item["id"]
        for raw in ("[]", "null", "[{}]", "[[]]", "{", json.dumps(["0" * 64] * 33),
                    json.dumps([artifact_id, artifact_id]), json.dumps(["0" * 64])):
            with self.subTest(raw_length=len(raw)):
                self.assertNotEqual(self.start_job(image_list=raw).returncode, 0)
        raw = json.dumps([artifact_id])
        self.assertEqual(self.start_job(images=[artifact_id], image_list=raw).returncode, 2)
        self.assertEqual(self.start_job(resume="12345678-1234-4234-8234-123456789abc",
                                        image_list=raw).returncode, 2)
        path.write_bytes(b"altered")
        self.assertEqual(self.start_job(image_list=raw).returncode, 2)

    def test_image_admission_rejects_missing_tampered_and_resume(self):
        item, path = self.stage_image("image.png")
        for images, resume in [
            (["0" * 64], None),
            ([item["id"], item["id"]], None),
            ([item["id"]], "12345678-1234-4234-8234-123456789abc"),
        ]:
            with self.subTest(images=images, resume=resume):
                self.assertEqual(self.start_job(images=images, resume=resume).returncode, 2)
        path.write_bytes(b"changed")
        self.assertEqual(self.start_job(images=[item["id"]]).returncode, 2)
        self.assertFalse((self.build / "codex-jobs").exists())

    def test_attachment_drift_blocks_supervisor(self):
        item, path = self.stage_image("image.png")
        spec = importlib.util.spec_from_file_location("fixture_launcher", self.launcher)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.dict(os.environ, self.env), patch.object(module.subprocess, "Popen") as spawn:
            self.job_id = module.start(self.workdir, self.prompt, image_ids=[item["id"]])
            spawn.reset_mock()
            path.write_bytes(b"changed")
            job = module.job_directory(self.job_id)
            lock = os.open(job / "supervisor.lock", os.O_RDWR)
            module.supervise(self.job_id, lock)
            spawn.assert_not_called()
        result = self.status()
        self.assertEqual(result["state"], "interrupted")
        self.assertEqual(result["attachments"], [item])
        self.assertIn("SHA-256 mismatch", result["infrastructure_blocker"]["error"])

    def test_invalid_resume_id(self):
        result = self.cli("start", "--workdir", self.workdir, "--prompt-file", self.prompt,
                          "--resume", "not-a-session")
        self.assert_admission_block("resume session", result)

    def test_absent_prompt(self):
        self.prompt.unlink()
        self.assert_admission_block(self.prompt)

    def test_absent_root_policy_blocks(self):
        self.policy.unlink()
        self.assert_admission_block(self.policy)

    def test_native_failure_retains_event_evidence(self):
        self.launch(37)
        result = self.finish()
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["native_turn_state"], "failed")
        self.assertEqual(result["reason"], "codex_exit_nonzero")
        self.assertIn("synthetic failure", (self.job / result["events_file"]).read_text())
        self.assertIsNone(result["engineering_outcome"])

    def test_missing_native_final_message(self):
        self.env["FAKE_MESSAGE"] = ""
        self.launch(0)
        result = self.finish()
        self.assertEqual(result["state"], "succeeded")
        self.assertEqual(result["reason"], "missing_final_message")
        self.assertEqual(result["infrastructure_verdict"], "INFRASTRUCTURE_BLOCKED")
        self.assertIsNone(result["engineering_outcome"])

    def assert_unverified_result(self, reason, diagnostic):
        result = self.finish()
        self.assertEqual((result["state"], result["exit_code"]), ("succeeded", 0))
        self.assertIsNone(result["engineering_outcome"])
        self.assertEqual(result["reason"], reason)
        self.assertEqual(result["infrastructure_verdict"], "INFRASTRUCTURE_BLOCKED")
        self.assertEqual(result["infrastructure_blocker"]["error"], diagnostic)
        self.assertEqual(self.status()["reason"], reason)
        return result

    def test_malformed_native_completion(self):
        self.env["FAKE_COMPLETION"] = "malformed"
        self.launch(0)
        result = self.assert_unverified_result("native_completion_unverified", "malformed native events")
        self.assertEqual(result["native_turn_state"], "completed")
        self.assertEqual(result["event_parse_errors"], 1)

    def test_missing_native_completion(self):
        self.env["FAKE_COMPLETION"] = "missing"
        self.launch(0)
        result = self.assert_unverified_result("native_completion_unverified", "completed native turn missing")
        self.assertIsNone(result["native_turn_state"])

    def test_failed_native_completion_with_zero_exit(self):
        self.env["FAKE_COMPLETION"] = "failed"
        self.launch(0)
        result = self.assert_unverified_result("native_completion_unverified", "completed native turn missing")
        self.assertEqual(result["native_turn_state"], "failed")

    def test_missing_native_session(self):
        self.env["FAKE_SESSION"] = ""
        self.launch(0)
        self.assert_unverified_result("native_session_unverified", "valid native session ID missing")

    def test_invalid_native_session(self):
        self.env["FAKE_SESSION"] = "invalid-session"
        self.launch(0)
        self.assert_unverified_result("native_session_unverified", "valid native session ID missing")

    def test_mismatched_native_resume_session(self):
        resume = "87654321-4321-4321-8321-cba987654321"
        self.env["FAKE_RESUME"] = resume
        self.env["FAKE_SESSION"] = "12345678-1234-4234-8234-123456789abc"
        self.launch(0, resume=resume)
        result = self.assert_unverified_result("native_session_unverified",
                                               "native session ID differs from requested resume ID")
        self.assertEqual(result["native_session_id"], self.env["FAKE_SESSION"])
        self.assertEqual(result["resume_session"], resume)

    def test_historical_terminal_status_is_preserved(self):
        self.job_id = "a" * 32
        job = self.build / "codex-jobs" / self.job_id
        job.mkdir(parents=True)
        (job / "supervisor.lock").touch()
        old_status = dict(job_id=self.job_id, state="succeeded", exit_code=0, reason=None)
        (job / "status.json").write_text(json.dumps(old_status))
        (job / "codex.log").write_text("historical log")
        self.assertEqual(self.status(), old_status)
        self.assertEqual(json.loads((job / "status.json").read_text()), old_status)
        self.assertEqual((job / "codex.log").read_text(), "historical log")

    def test_policy_drift_prevents_codex_spawn(self):
        spec = importlib.util.spec_from_file_location("fixture_launcher", self.launcher)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with patch.dict(os.environ, self.env), patch.object(module.subprocess, "Popen") as spawn:
            self.job_id = module.start(self.workdir, self.prompt, self.manifest)
            spawn.assert_called_once()
            job = module.job_directory(self.job_id)
            self.policy.write_text("policy changed after initial admission")
            spawn.reset_mock()
            module.supervise(self.job_id, os.open(job / "supervisor.lock", os.O_RDONLY))
            spawn.assert_not_called()
        result = self.status()
        self.assertEqual(result["state"], "interrupted")
        self.assertEqual(result["infrastructure_blocker"]["resource"], str(self.policy))
        self.assertIn("changed", result["infrastructure_blocker"]["error"])

    def test_rejects_paths_outside_checkout_and_invalid_job_id(self):
        outside = self.root / "outside"
        outside.symlink_to("/")
        self.assert_admission_block(outside, self.start_job(workdir=outside))
        self.assert_admission_block(outside, self.start_job(prompt=outside))
        self.assertEqual(self.cli("result", "../bootstrap-001").returncode, 2)


if __name__ == "__main__":
    unittest.main()
