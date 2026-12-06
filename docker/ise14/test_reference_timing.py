# SPDX-License-Identifier: GPL-3.0-or-later
"""Native timing-job core regression: synthetic data, no vendor execution."""
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] /
                       "boards" / "pano_g2_rev_b"))
import timing_check as checker
from test_timing_check import pcf, report
import reference_timing as rt


class NativeTiming(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.old = self.root / "1000000001"
        self.job = self.root / "1000000002"
        self.old.mkdir()
        self.job.mkdir()
        self.write_record(self.old, "succeeded", 0, "ise14-implementation")
        for name, data in (("design.ncd", b"fixture route"),
                           ("design.bit", b"fixture bitstream"),
                           ("design.pcf", pcf().encode("ascii")),
                           ("design.twr", report("design").encode("ascii"))):
            (self.old / name).write_bytes(data)
        self.expected = rt.identities(str(self.old))
        self.write_record(self.job, "running", -1, rt.PROFILES["reference"])
        self.calls = []

    def write_record(self, folder, state, exit_code, profile):
        (folder / "job.json").write_text(json.dumps({
            "job_id": folder.name, "state": state, "exit_code": exit_code,
            "profile": profile, "project": (rt.project_selector(self.old.name, "000", self.expected)
                                             if folder == self.job else "fixture")}), encoding="utf-8")

    def trace(self, args, cwd, stdout, stderr):
        self.calls.append(args)
        view = pathlib.Path(args[5]).stem
        (pathlib.Path(cwd) / args[5]).write_text(report(view), encoding="ascii")
        return 0

    def run_job(self, mode="reference", flags="000", expected=None, runner=None):
        return rt.run(str(self.root), mode, self.old.name, self.job.name,
                      flags, self.expected if expected is None else expected,
                      runner or self.trace)

    def test_reference_executes_exact_three_views_and_preserves_source(self):
        data = self.run_job()
        self.assertEqual(data["status"], "REFERENCE_CHECK_PASS")
        self.assertEqual([a[5] for a in self.calls], list(checker.ALT))
        self.assertTrue(all(a[1:3] == ["-v", "5"] for a in self.calls))
        self.assertEqual(rt.identities(str(self.old)), self.expected)
        self.assertEqual(json.loads((self.job / "timing-evidence.json").read_text()), data)
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.run_job()
        self.assertEqual(len(self.calls), 3)

    def test_original_failure_does_not_execute_trace(self):
        (self.old / "design.twr").write_text(report("design").replace(
            "Timing errors: 0 Score: 0 (Setup/Max: 0, Hold: 0)",
            "Timing errors: 2 Score: 100 (Setup/Max: 100, Hold: 0)"))
        self.expected = rt.identities(str(self.old))
        self.write_record(self.job, "running", -1, rt.PROFILES["reference"])
        result = self.run_job()
        self.assertEqual(result["status"], "REVIEW_REQUIRED")
        self.assertEqual(result["alternate_collection"], "SKIPPED_ORIGINAL_FINDING")
        self.assertFalse(self.calls)
        self.assertFalse((self.job / "analysis").exists())

    def test_diagnostic_is_not_acceptance_and_uses_unmodified_constraints(self):
        self.write_record(self.job, "running", -1, rt.PROFILES["diagnostic"])
        data = self.run_job("diagnostic")
        self.assertEqual(data["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(self.calls, [["trce", "-v", "16", "design.ncd",
                                       "-o", "design.twr", "design.pcf"]])
        self.assertEqual((self.job / "analysis/design.pcf").read_bytes(),
                         (self.old / "design.pcf").read_bytes())
        self.assertEqual(rt.identities(str(self.old)), self.expected)

    def test_diagnostic_changed_summary_rejected(self):
        self.write_record(self.job, "running", -1, rt.PROFILES["diagnostic"])
        def altered(args, cwd, stdout, stderr):
            self.trace(args, cwd, stdout, stderr)
            path = pathlib.Path(cwd) / args[5]
            path.write_text(path.read_text().replace(
                "Timing errors: 0 Score: 0 (Setup/Max: 0, Hold: 0)",
                "Timing errors: 2 Score: 100 (Setup/Max: 100, Hold: 0)"))
            return 0
        with self.assertRaisesRegex(ValueError, "summary or constraint set changed"):
            self.run_job("diagnostic", runner=altered)
        self.assertFalse((self.job / "timing-evidence.json").exists())

    def test_invalid_admission_and_changed_artifact_never_launch(self):
        for bad in ("001", "xyz", "0000"):
            with self.assertRaises(ValueError):
                self.run_job(flags=bad)
        with self.assertRaises(ValueError):
            self.run_job(expected={})
        with self.assertRaises(ValueError):
            self.run_job("diagnostic")
        (self.old / "design.ncd").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            self.run_job()
        self.assertFalse(self.calls)

    def test_request_must_match_native_admission(self):
        with self.assertRaisesRegex(ValueError, "differs from admitted job"):
            self.run_job(flags="010")
        with self.assertRaisesRegex(ValueError, "differs from admitted job"):
            self.run_job(expected=dict(self.expected, **{"design.ncd": "a" * 64}))
        self.assertFalse(self.calls)

    def test_symlink_and_hardlink_rejected(self):
        path = self.old / "design.ncd"
        saved = self.root / "other"
        path.rename(saved)
        path.symlink_to(saved)
        with self.assertRaises(OSError):
            self.run_job()
        path.unlink()
        path.hardlink_to(saved)
        with self.assertRaisesRegex(ValueError, "invalid artifact"):
            self.run_job()
        self.assertFalse(self.calls)

    def test_native_job_identity_and_state_required(self):
        self.write_record(self.job, "succeeded", 0, rt.PROFILES["reference"])
        with self.assertRaisesRegex(ValueError, "not admitted"):
            self.run_job()
        self.write_record(self.job, "running", -1, rt.PROFILES["reference"])
        self.write_record(self.old, "failed", 1, "ise14-implementation")
        with self.assertRaisesRegex(ValueError, "not a successful"):
            self.run_job()
        self.assertFalse(self.calls)

    def test_oversize_report_and_failed_trace_rejected(self):
        def oversized(args, cwd, stdout, stderr):
            (pathlib.Path(cwd) / args[5]).write_bytes(b"x" * (rt.REPORT_LIMIT + 1))
            return 0
        with self.assertRaisesRegex(ValueError, "invalid artifact"):
            self.run_job(runner=oversized)
        self.assertFalse((self.job / "timing-evidence.json").exists())

    def test_failed_trace_not_published(self):
        with self.assertRaisesRegex(ValueError, "TRACE execution failed"):
            self.run_job(runner=lambda *a, **k: 1)
        self.assertFalse((self.job / "timing-evidence.json").exists())

    def test_changed_original_during_trace_rejected(self):
        def changed(args, cwd, stdout, stderr):
            rc = self.trace(args, cwd, stdout, stderr)
            (self.old / "design.bit").write_bytes(b"changed")
            return rc
        with self.assertRaisesRegex(ValueError, "original digest mismatch"):
            self.run_job(runner=changed)
        self.assertFalse((self.job / "timing-evidence.json").exists())


if __name__ == "__main__":
    unittest.main()
