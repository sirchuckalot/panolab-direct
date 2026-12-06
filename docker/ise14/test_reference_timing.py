# SPDX-License-Identifier: GPL-3.0-or-later
"""Native timing-job core regression: synthetic data, no vendor execution."""
import json
import subprocess
from unittest import mock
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

    def test_litex_original_supports_both_analysis_modes(self):
        profiles = ("ise14-implementation-litex", "ise14-implementation-litex-t2",
                    "ise14-implementation-litex-t3", "ise14-implementation-litex-t4")
        for index, profile in enumerate(profiles):
            self.write_record(self.old, "succeeded", 0, profile)
            for offset, mode, status in ((0, "reference", "REFERENCE_CHECK_PASS"),
                                         (1, "diagnostic", "DIAGNOSTIC_ONLY")):
                with self.subTest(profile=profile, mode=mode):
                    self.job = self.root / str(1000000010 + 2 * index + offset)
                    self.job.mkdir()
                    self.write_record(self.job, "running", -1, rt.PROFILES[mode])
                    self.assertEqual(self.run_job(mode)["status"], status)
                    self.assertEqual(rt.identities(str(self.old)), self.expected)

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

    def test_diagnostic_prioritizes_rx_and_redacts_private_endpoints(self):
        body = ("Slack: -0.005ns (requirement - (data path - clock path skew + uncertainty))\n"
                "Source: eth_rx_er (PAD)\nDestination: capture_rx_er (FF)\n"
                "Data Path Delay: 2.005ns (Levels of Logic = 1)\n"
                "Slack (setup path): -0.001ns\nSource: /private/secret (PAD)\n"
                "Destination: capture_rx_dv (FF)\n")
        data = rt.diagnostic_paths({checker.RX: body})
        self.assertEqual(data["rx_reported_samples"], 2)
        self.assertEqual(data["rx_complete_samples"], 1)
        self.assertEqual(data["incomplete_path_samples"], 1)
        self.assertEqual(data["paths"][0]["source"], "eth_rx_er")
        self.assertEqual(data["paths"][0]["logic_levels"], 1)
        self.assertNotIn("secret", json.dumps(data))

    def test_rx_offset_equations_and_missing_detail_are_distinct(self):
        body = ("2 timing errors detected. (2 setup errors, 0 hold errors)\n"
                "Slack: -0.009ns (requirement - (data path - clock path - clock arrival + uncertainty))\n"
                "Source: eth_rx_data<3> (PAD)\nDestination: capture_rx_data3 (FF)\n"
                "Slack: -0.004ns (requirement - (data path - clock path - clock arrival + uncertainty))\n"
                "Source: eth_rx_er (PAD)\nDestination: capture_rx_er (FF)\n"
                "Slack: 0.005ns (requirement - (data path - clock path - clock arrival + uncertainty))\n"
                "Source: eth_rx_dv (PAD)\nDestination: capture_rx_dv (FF)\n")
        got = rt.diagnostic_paths({checker.RX: body})
        self.assertEqual(got["rx_timing_errors"], 2)
        self.assertEqual(got["rx_numeric_slack_headers"], 3)
        self.assertEqual(got["rx_negative_slack_headers"], 2)
        self.assertEqual(got["rx_complete_samples"], 2)
        self.assertEqual(got["paths"][0]["kind"], "setup")
        self.assertEqual(got["rx_unparsed_negative_headers"], 0)
        unknown = body.replace(rt.RX_SETUP_FORM, "private unsupported equation")
        got = rt.diagnostic_paths({checker.RX: unknown})
        self.assertEqual(got["rx_unparsed_negative_headers"], 2)
        self.assertEqual(got["rx_complete_samples"], 0)
        self.assertNotIn("private", json.dumps(got))
        omitted = rt.diagnostic_paths({checker.RX: body.split("Slack:")[0]})
        self.assertEqual(omitted["rx_timing_errors"], 2)
        self.assertEqual(omitted["rx_numeric_slack_headers"], 0)
        self.assertEqual(omitted["rx_complete_samples"], 0)

    def test_rx_hold_equation_is_distinct_from_setup(self):
        body = ("Slack: -4ps (requirement - (clock path + clock arrival + uncertainty - data path))\n"
                "Source: eth_rx_er (PAD)\nDestination: capture_rx_er (FF)\n")
        got = rt.diagnostic_paths({checker.RX: body})
        self.assertEqual(got["paths"][0]["kind"], "hold")
        self.assertEqual(got["paths"][0]["slack_ns"], "-0.004")

    def test_runtime_query_uses_arbitrary_design_names_and_positive_paths(self):
        groups = {
            "TSfoo = PERIOD TIMEGRP \"foo\" 10 ns;": (
                "Slack: -0.100ns (requirement - (data path - clock path skew + uncertainty))\n"
                "Source: arbitrary/ram_3 (RAM)\nDestination: compute/result_2 (FF)\n"
                "Source Clock: compute_clk rising at 0.000ns\n"
                "Destination Clock: compute_clk rising at 10.000ns\n"
                "Data Path Delay: 10.100ns (Levels of Logic = 3)\n"
                "Slack: 0.200ns (requirement - (data path - clock path skew + uncertainty))\n"
                "Source: arbitrary/ram_4 (RAM)\nDestination: compute/result_3 (FF)\n"
                "Destination Clock: compute_clk rising at 10.000ns\n"),
            'TIMEGRP "video" OFFSET = OUT 5 ns AFTER COMP "vclk" RISING;': (
                "Slack: -0.003ns (unrecognized vendor expression)\n"
                "Source: video_data<3> (FF)\nDestination: output<3> (PAD)\n"),
        }
        order = list(groups)
        opts = rt.parse_query("q1;kind=period;clock=compute_clk;source=arbitrary/ram_*;limit=1")
        first = rt.query_paths(groups, order, opts)
        self.assertEqual(first["matched_samples"], 2)
        self.assertEqual(first["paths"][0]["slack_ns"], "-0.100")
        self.assertEqual(first["next_offset"], 1)
        opts["offset"] = first["next_offset"]
        second = rt.query_paths(groups, order, opts)
        self.assertEqual(second["paths"][0]["slack_ns"], "0.200")
        self.assertIsNone(second["next_offset"])
        opts = rt.parse_query("q1;kind=offset_out;slack_max_ps=0;destination=output<3>")
        other = rt.query_paths(groups, order, opts)
        self.assertEqual(other["matched_samples"], 1)
        self.assertEqual(other["paths"][0]["kind"], "unknown")
        self.assertEqual(other["paths"][0]["constraint_index"], 2)
        self.assertNotIn("unrecognized vendor expression", json.dumps(other))
        opts = rt.parse_query("q1;source=no_such_endpoint")
        self.assertEqual(rt.query_paths(groups, order, opts)["matched_samples"], 0)
        self.assertEqual(rt.query_paths(groups, order, opts)["coverage"], "reported_samples_only")

    def test_runtime_query_admission_and_fixed_trace_depth(self):
        query = "q1;depth=24;kind=period;limit=2"
        self.write_record(self.job, "running", -1, rt.PROFILES["diagnostic"])
        rec = json.loads((self.job / "job.json").read_text())
        rec["project"] = rt.project_selector(self.old.name, "000", self.expected, query)
        (self.job / "job.json").write_text(json.dumps(rec))
        out = rt.run(str(self.root), "diagnostic", self.old.name, self.job.name,
                     "000", self.expected, self.trace, query=query)
        self.assertEqual(self.calls, [["trce", "-v", "24", "design.ncd",
                                       "-o", "design.twr", "design.pcf"]])
        self.assertEqual(out["query"], query)
        self.assertEqual(out["query_options"]["depth"], 24)
        self.assertEqual(rt.identities(str(self.old)), self.expected)

    def test_runtime_query_rejects_unsafe_or_unbounded_values(self):
        for query in ("q1;", "q1;depth=0", "q1;depth=65", "q1;limit=13",
                      "q1;depth=2;depth=3", "q1;file=/etc/passwd",
                      "q1;source=../private", "q1;clock=foo*bar",
                      "q1;source=secret", "q1;kind=anything",
                      "q1;offset=-1", "q1;source=foo;command=trce",
                      "q1;source=foo$(id)", "q1;depth=01"):
            with self.assertRaises(ValueError, msg=query):
                rt.parse_query(query)
        with self.assertRaises(ValueError):
            rt.run(str(self.root), "reference", self.old.name, self.job.name,
                   "000", self.expected, self.trace, query="q1;depth=8")
        self.assertFalse(self.calls)

    def test_known_profile_failure_has_fixed_category(self):
        result = rt.sanitized_reference({"findings": [{"profile": "reusable RX placement missing"}]})
        self.assertEqual(result["findings"], [{"category": "rx_placement_missing"}])

    def test_reference_findings_do_not_expose_raw_report_strings(self):
        raw = {"findings": [{"profile": "/private/license"},
                            {"view": "design", "reason": "missing private /home/owner"}]}
        got = rt.sanitized_reference(raw)
        self.assertEqual(got["findings"], [{"category": "profile_check_failed"},
            {"view": "design", "category": "view_check_failed"}])
        self.assertNotIn("private", json.dumps(got))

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

    def test_trace_child_file_limit_is_separate_from_report_limit(self):
        # Exercise the actual child RLIMIT, not just a fake TRACE return.
        target = self.job / "child-output"
        script = ("import sys; f=open(sys.argv[1], 'wb'); "
                  "f.write(b'x' * (2 * 1024 * 1024)); f.close()")
        subprocess.check_call([sys.executable, "-c", script, str(target)],
                              preexec_fn=rt.trace_file_limit)
        self.assertEqual(target.stat().st_size, 2 * 1024 * 1024)
        # A small patched ceiling exercises real enforcement without a 32 MiB write.
        with mock.patch.object(rt, "TRACE_FILE_LIMIT", 4096):
            rc = subprocess.call([sys.executable, "-c", script, str(target)],
                                 preexec_fn=rt.trace_file_limit,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.assertNotEqual(rc, 0)
            self.assertEqual(target.stat().st_size, 4096)
        self.assertEqual(rt.TRACE_FILE_LIMIT, 32 * 1024 * 1024)
        self.assertEqual(rt.DIAGNOSTIC_REPORT_LIMIT, 8 * 1024 * 1024)

    def test_depth64_intermediate_and_large_diagnostic_report(self):
        query = "q1;depth=64;kind=period;slack_max_ps=-1;limit=12"
        self.write_record(self.job, "running", -1, rt.PROFILES["diagnostic"])
        rec = json.loads((self.job / "job.json").read_text())
        rec["project"] = rt.project_selector(self.old.name, "000", self.expected, query)
        (self.job / "job.json").write_text(json.dumps(rec))
        def large_trace(args, cwd, stdout, stderr):
            self.trace(args, cwd, stdout, stderr)
            path = pathlib.Path(cwd)
            (path / "design.twx").write_bytes(b"x" * (2 * rt.REPORT_LIMIT))
            with (path / "design.twr").open("ab") as stream:
                stream.write(b"\nDerived Constraint Report\n" + b"x" * rt.REPORT_LIMIT)
            return 0
        out = rt.run(str(self.root), "diagnostic", self.old.name, self.job.name,
                     "000", self.expected, large_trace, query=query)
        self.assertEqual(out["status"], "DIAGNOSTIC_ONLY")
        self.assertEqual(out["query"], query)
        self.assertEqual(self.calls[0][2], "64")
        self.assertEqual(rt.identities(str(self.old)), self.expected)
        self.assertGreater((self.job / "analysis/design.twr").stat().st_size, rt.REPORT_LIMIT)

    def test_truncated_xml_classified_without_raw_log(self):
        self.write_record(self.job, "running", -1, rt.PROFILES["diagnostic"])
        def capped(args, cwd, stdout, stderr):
            (pathlib.Path(cwd) / "design.twx").touch()
            with (pathlib.Path(cwd) / "design.twx").open("r+b") as stream:
                stream.truncate(rt.TRACE_FILE_LIMIT)
            return 1
        with self.assertRaises(rt.TimingFailure) as caught:
            self.run_job("diagnostic", runner=capped)
        self.assertEqual(caught.exception.code, rt.TRACE_FILE_LIMIT_EXCEEDED)
        self.assertFalse((self.job / "timing-evidence.json").exists())

    def test_diagnostic_report_limit_remains_enforced(self):
        self.write_record(self.job, "running", -1, rt.PROFILES["diagnostic"])
        def oversized(args, cwd, stdout, stderr):
            with (pathlib.Path(cwd) / args[5]).open("wb") as stream:
                stream.truncate(rt.DIAGNOSTIC_REPORT_LIMIT + 1)
            return 0
        with self.assertRaises(rt.TimingFailure) as caught:
            self.run_job("diagnostic", runner=oversized)
        self.assertEqual(caught.exception.code, rt.REPORT_LIMIT_EXCEEDED)
        self.assertFalse((self.job / "timing-evidence.json").exists())

    def test_failure_protocol_does_not_publish_exception_text(self):
        for code in (rt.TRACE_FILE_LIMIT_EXCEEDED, rt.REPORT_LIMIT_EXCEEDED,
                     rt.TRACE_EXECUTION_FAILED, rt.REPORT_PARSE_FAILED,
                     rt.ARTIFACT_IDENTITY_MISMATCH, rt.EVIDENCE_LIMIT_EXCEEDED):
            with mock.patch.object(rt, "run", side_effect=rt.TimingFailure(code, "/private/secret")):
                self.assertEqual(rt.main(["diagnostic", self.old.name, self.job.name,
                                          "000"] + ["a" * 64] * 4), code)
        with mock.patch.object(rt, "run", side_effect=ValueError("/private/secret")):
            self.assertEqual(rt.main(["diagnostic", self.old.name, self.job.name,
                                      "000"] + ["a" * 64] * 4), rt.UNCLASSIFIED_TIMING_FAILURE)

    def test_evidence_limit_remains_enforced(self):
        self.write_record(self.job, "running", -1, rt.PROFILES["diagnostic"])
        with mock.patch.object(rt, "diagnostic_paths", return_value={"fixture": "x" * 22001}):
            with self.assertRaises(rt.TimingFailure) as caught:
                self.run_job("diagnostic")
        self.assertEqual(caught.exception.code, rt.EVIDENCE_LIMIT_EXCEEDED)
        self.assertFalse((self.job / "timing-evidence.json").exists())

    def test_invalid_diagnostic_report_classified(self):
        self.write_record(self.job, "running", -1, rt.PROFILES["diagnostic"])
        def malformed(args, cwd, stdout, stderr):
            (pathlib.Path(cwd) / args[5]).write_bytes(b"invalid private report")
            return 0
        with self.assertRaises(rt.TimingFailure) as caught:
            self.run_job("diagnostic", runner=malformed)
        self.assertEqual(caught.exception.code, rt.REPORT_PARSE_FAILED)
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
