#!/usr/bin/env python3
"""No-Docker regression tests for the scoped ISE worker broker."""
import ast
import base64
from contextlib import redirect_stdout
import hashlib
import io
import importlib.util
import json
import os
import select
import subprocess
import tempfile
import signal
import time
from pathlib import Path
import sys
import types
from unittest import mock
import unittest
import ise_proxy

JOB = "1795652101955866441"

REPORT_HEAD = b"""Release 14.7 Trace  (lin64)
Copyright (c) Xilinx.
Timing constraint: TS_clk = PERIOD TIMEGRP "private_clk" 10 ns HIGH 50%;
  186 paths analyzed, 92 endpoints analyzed, 3 failing endpoints
  4 timing errors detected. (3 setup errors, 1 hold error, 0 component switching limit errors)
  Minimum period is 10.375ns.
Slack (setup path): -0.375ns (requirement - (data path - clock skew + uncertainty))
Slack (setup path): 0.100ns (requirement - (data path - clock skew + uncertainty))
Slack (hold path): -25ps (requirement - data path)
  Source: /private/customer/SUPER_SECRET
Timing constraint: TS_io = OFFSET IN 8 ns BEFORE "private_clk";
  2 paths analyzed, 1 endpoint analyzed, 0 failing endpoints
  0 timing errors detected. (0 setup errors, 0 hold errors, 0 component switching limit errors)
"""
REPORT_TAIL = b"""Summary:
  4 timing errors detected. (3 setup errors, 1 hold error, 0 component switching limit errors)
Timing summary:
---------------
Timing errors: 4  Score: 400 (Setup/Max: 375, Hold: 25)
Constraints cover 188 paths, 120 nets, and 220 connections
Not all constraints were met.
Design statistics:
  Minimum period: 10.375ns{1} (Maximum frequency: 96.386MHz)
"""
REPORT = REPORT_HEAD + b" " * (71041 - len(REPORT_HEAD) - len(REPORT_TAIL)) + b"\n" + REPORT_TAIL

class ISEProxyContracts(unittest.TestCase):
    def command(self,argv,timeout):
        if argv[:3] == ["docker","inspect","--format"]:
            template=argv[3]
            if ".HostConfig.CapDrop" in template:
                return {"ok":True,"stdout":json.dumps(["ALL"])+"|"+json.dumps(["no-new-privileges:true"])}
            if ".Mounts" in template:
                mounts=[
                    {"Destination":dest,"Type":"bind","RW":write}
                    for dest,write in (("/opt/Xilinx",False),("/licenses/Xilinx.lic",False),
                                       ("/projects",False),("/results",True),
                                       ("/run/secrets/ise-worker-token",False))
                ]
                return {"ok":True,"stdout":json.dumps(mounts)}
            return {"ok":True,"stdout":"/panolab-direct-ise14-worker-1|true|true|none|false|true|0:0"}
        if argv[:3] == ["docker","exec","--user"]:
            if "project_manifest_readable" in argv[-1] and "WORKER_PROBE" not in argv[-1]:
                return {"ok":True,"stdout":json.dumps({
                    "project_directory":True,"project_manifest_readable":True,
                    "project_verilog_readable":True,"project_constraints_readable":True,
                    "results_directory":True,"results_writable":True,
                    "ise_settings_readable":True,"license_file_readable":True
                })}
            if argv[-2] == "toolchain_info":
                return {"ok":True,"stdout":json.dumps({"ok":True,"data":{
                    "ise_available":True,"license_available":True,"vendor":"Xilinx"}})}
            return {"ok":True,"stdout":json.dumps({"ok":False,"category":"MISSING_FILE"})}
        raise AssertionError("unexpected invocation")

    def test_toolchain(self):
        result=ise_proxy.call_worker({"tool":"toolchain_info"},self.command)
        self.assertTrue(result["ok"])
        self.assertTrue(result["ise_available"])

    def test_read_only_worker_diagnostics(self):
        result=ise_proxy.call_worker({"tool":"diagnose"},self.command)
        self.assertTrue(result["ok"],result)
        self.assertTrue(result["results_writable"],result)
        self.assertTrue(result["project_manifest_readable"],result)

    def test_build_rejection_carries_only_category(self):
        result=ise_proxy.call_worker({"tool":"build_start","arguments":{
            "Profile":"ise14-implementation","Project":"panolab_ise_smoke"}},self.command)
        self.assertEqual(result,{"ok":False,"error":"MISSING_FILE"})

    def test_reject_unscoped_docker_operation_and_bad_identifiers(self):
        for request in (
            {"tool":"shell"},
            {"tool":"build_start","arguments":{"Profile":"ise14-implementation","Project":"../../private"}},
            {"tool":"build_result","arguments":{"ID":"../../etc"}},
            {"tool":"build_result","arguments":{"ID":"1234567890123456789","Artifact":"Xilinx.lic"}},
        ):
            with self.subTest(request=request):
                self.assertFalse(ise_proxy.call_worker(request,self.command)["ok"])

    def test_isolated_license_network_is_allowed(self):
        def isolated(argv,timeout):
            if argv[:3]==["docker","network","inspect"]:
                return {"ok":True,"stdout":"true|true"}
            if argv[:3]==["docker","inspect","--format"]:
                if ".NetworkSettings.Networks" in argv[3]:
                    return {"ok":True,"stdout":json.dumps({
                        ise_proxy.LICENSE_NETWORK:{"MacAddress":"02:42:11:22:33:44"}})}
                result=self.command(argv,timeout)
                if ".HostConfig.NetworkMode" in argv[3]:
                    result["stdout"]=result["stdout"].replace(
                        "|none|","|"+ise_proxy.LICENSE_NETWORK+"|")
                return result
            return self.command(argv,timeout)
        answer=ise_proxy.call_worker({"tool":"toolchain_info"},isolated)
        self.assertTrue(answer["ok"],answer)

    def test_external_license_network_rejected(self):
        def not_internal(argv,timeout):
            if argv[:3]==["docker","network","inspect"]:
                return {"ok":True,"stdout":"false|true"}
            if argv[:3]==["docker","inspect","--format"] and ".HostConfig.NetworkMode" in argv[3]:
                result=self.command(argv,timeout)
                result["stdout"]=result["stdout"].replace(
                    "|none|","|"+ise_proxy.LICENSE_NETWORK+"|")
                return result
            return self.command(argv,timeout)
        answer=ise_proxy.call_worker({"tool":"toolchain_info"},not_internal)
        self.assertEqual(answer["error"],"ISE_LICENSE_NETWORK_NOT_INTERNAL")

    def test_networked_worker_is_rejected(self):
        def bad(argv,timeout):
            result=self.command(argv,timeout)
            if argv[:3]==["docker","inspect","--format"] and ".Name" in argv[3]:
                result["stdout"]=result["stdout"].replace("|none|","|bridge|")
            return result
        self.assertEqual(ise_proxy.call_worker({"tool":"toolchain_info"},bad)["error"],
                         "ISE_WORKER_SECURITY_CONTRACT_FAILED")

    def test_raw_vendor_logs_are_never_returned(self):
        result=ise_proxy.filtered_result("build_result",{
            "job_id":"1234567890123456789","state":"failed","exit_code":1,
            "log_tail":"ERROR: could not read /private/customer/license token=SECRET-123",
            "artifacts":[{"name":"xst.log","bytes":100,"sha256":"a"*64}]})
        self.assertTrue(result["ok"])
        self.assertNotIn("log_tail",result)
        self.assertNotIn("SECRET-123",json.dumps(result))
        self.assertIn("ERROR",result["log_categories"])

class TimingResultContracts(unittest.TestCase):
    def setUp(self):
        self.report = REPORT
        self.artifact = {"name": "design.twr", "bytes": len(self.report),
                         "sha256": hashlib.sha256(self.report).hexdigest()}
        self.identity = {"job_id": JOB, "state": "succeeded", "exit_code": 0,
                         "project": "fixture", "profile": "ise14-implementation"}
        self.metadata = dict(self.identity, artifacts=[self.artifact],
                             log_tail="ERROR: license /private/SUPER_SECRET " + "\x01" * 24576)
        self.implementation_reports = {}
        self.requests = []
        self.page = lambda page: page
        self.corrupt_stdout = lambda stdout: stdout
        self.corrupt_http = lambda body: body

    def command(self, argv, timeout, *, ise_log_page=False):
        if argv[1] != "exec":
            return ISEProxyContracts.command(self, argv, timeout)
        self.assertEqual(argv[:7], ["docker", "exec", "--user", "0:0",
                                   ise_proxy.WORKER, "python", "-c"])
        self.assertEqual(argv[-2], "build_result")
        args = json.loads(argv[-1])
        self.requests.append(args)
        offset = args.get("offset")
        self.assertEqual(ise_log_page, offset is not None and args["artifact"] != "design.twr")
        if offset is None:
            data = self.metadata
        else:
            artifact = args["artifact"]
            report = self.report if artifact == "design.twr" else self.implementation_reports[artifact]
            expected = {"artifact": artifact, "job_id": JOB, "offset": offset}
            self.assertEqual(args, expected)
            page_size = 49152 if ise_log_page else 8192
            fragment = report[offset:offset + page_size]
            end = offset + len(fragment)
            data = dict(self.identity, artifacts=[], next_offset=end,
                        chunk_base64=base64.b64encode(fragment).decode())
            if offset:
                data["chunk_offset"] = offset
            if end == len(report):
                data["chunk_eof"] = True
            data = self.page(data)
        text = json.dumps(data)
        result = {"content": [{"type": "text", "text": text}]}
        if not offset or ise_log_page:
            result["structuredContent"] = data
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "result": result}).encode()
        def urlopen(request, timeout):
            _, fields = request
            message = json.loads(fields["data"])
            self.assertEqual(message["params"], {"name": "build_result", "arguments": args})
            return io.BytesIO(self.corrupt_http(body))
        urllib2 = types.SimpleNamespace(Request=lambda *a, **kw: (a, kw),
                                       urlopen=urlopen, HTTPError=type("HTTPError", (Exception,), {}))
        out = io.StringIO()
        with mock.patch.dict(sys.modules, {"urllib2": urllib2}), mock.patch.object(
                sys, "argv", ["-c", *argv[-2:]]), redirect_stdout(out):
            try:
                exec(argv[-3], {"basestring": str, "open": lambda *_: io.BytesIO(b"test bearer")})
            except SystemExit as exc:
                self.assertEqual(exc.code, 4)
        stdout = self.corrupt_stdout(out.getvalue())
        if ise_log_page:
            if len(stdout) >= 73728:
                return {"ok": False, "error": "ISE_RPC_RESPONSE_TOO_LARGE"}
            return {"ok": True, "stdout": stdout}
        return {"ok": True, "stdout": stdout[-24000:]}

    def result(self, artifact="design.twr"):
        return ise_proxy.call_worker({"tool": "build_result",
                                     "arguments": {"ID": JOB, "Artifact": artifact}}, self.command)

    def test_verified_failing_path_projection(self):
        detail = b"""Slack (setup path): -0.375ns (requirement - (data path - clock skew + uncertainty))
Source: soc/cpu/execute_reg (FF)
Destination: soc/ram/data_reg (FF)
Source Clock: sys_clk rising at 0.000ns
Destination Clock: sys_clk rising at 8.000ns
Data Path Delay: 8.375ns (Levels of Logic = 4)
Slack: -0.176ns (requirement - (data path - clock path skew + uncertainty))
Source: pmc/eth/tx_reg (SUPER_SECRET)
Destination: pmc/eth/phy_reg
Slack (hold path): -25ps (requirement - data path)
Source: /private/customer/SUPER_SECRET
Destination: soc/secret_token
"""
        self.report = REPORT_HEAD
        start = self.report.index(b"Slack (setup path)")
        end = self.report.index(b"Timing constraint: TS_io")
        self.report = self.report[:start] + detail + self.report[end:] + REPORT_TAIL
        self.artifact.update(bytes=len(self.report), sha256=hashlib.sha256(self.report).hexdigest())
        result = self.result("design.twr:paths:0")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["coverage"], "reported_samples_only")
        self.assertEqual(result["reported_timing_errors"], 4)
        self.assertEqual(result["reported_path_samples"], 3)
        self.assertEqual(result["incomplete_path_samples"], 1)
        self.assertEqual(result["paths"][0], {
            "constraint_index": 1, "slack_ns": "-0.375", "kind": "setup",
            "source": "soc/cpu/execute_reg", "source_type": "FF",
            "destination": "soc/ram/data_reg", "destination_type": "FF",
            "source_clock": "sys_clk", "destination_clock": "sys_clk",
            "data_path_delay_ns": "8.375", "logic_levels": 4})
        self.assertEqual(result["paths"][1]["kind"], "data_path")
        self.assertIsNone(result["paths"][2]["source"])
        self.assertIsNone(result["paths"][2]["destination"])
        self.assertNotIn("SUPER_SECRET", json.dumps(result))
        self.assertNotIn("secret_token", json.dumps(result))
        self.assertIsNone(result["next_page"])
        self.assertEqual(self.result("design.twr:paths:1")["error"],
                         "ISE_TIMING_PATH_PAGE_OUT_OF_RANGE")

    def test_negative_untyped_slack_requires_paired_endpoints_in_failing_group(self):
        self.report = REPORT_HEAD.replace(
            b"  Source: /private/customer/SUPER_SECRET\n",
            b"Slack: -0.025ns (offset-specific vendor expression)\n"
            b"Source: eth_rx_er (PAD)\nDestination: capture_rx_er (FF)\n"
            b"Slack: -0.300ns (unclassified expression)\n"
            b"Source: /private/SUPER_SECRET\n"
            b"Slack: -0.400ns (period - min period limit)\n"
            b"Source: x\nDestination: y\n") + REPORT_TAIL
        self.artifact.update(bytes=len(self.report), sha256=hashlib.sha256(self.report).hexdigest())
        result = self.result("design.twr:paths:0")
        self.assertTrue(result["ok"], result)
        self.assertEqual([p for p in result["paths"] if p["kind"] == "untyped"], [{
            "constraint_index": 1, "slack_ns": "-0.025", "kind": "untyped",
            "source": "eth_rx_er", "source_type": "PAD",
            "destination": "capture_rx_er", "destination_type": "FF"}])
        self.assertNotIn("SUPER_SECRET", json.dumps(result))
        self.assertNotIn("offset-specific", json.dumps(result))

    def test_failing_path_pages_are_bounded_and_digest_verified(self):
        detail = b"Slack (setup path): -0.375ns (requirement - data path)\nSource: cpu/reg_a\nDestination: cpu/reg_b\n"
        self.report = REPORT_HEAD.replace(b"  Source: /private/customer/SUPER_SECRET\n", detail * 20) + REPORT_TAIL
        self.artifact.update(bytes=len(self.report), sha256=hashlib.sha256(self.report).hexdigest())
        first = self.result("design.twr:paths:0")
        self.assertTrue(first["ok"], first)
        self.assertEqual(len(first["paths"]), ise_proxy.PATH_PAGE_SIZE)
        self.assertEqual(first["next_page"], 1)
        second = self.result("design.twr:paths:1")
        self.assertTrue(second["ok"], second)
        self.assertIsNone(second["next_page"])
        self.assertEqual(len(first["paths"]) + len(second["paths"]), first["reported_path_samples"])
        for selector in ("design.twr:paths:-1", "design.twr:paths:000", "design.twr:paths:10000", "design.twr:paths:../../etc"):
            self.assertEqual(self.result(selector)["error"], "INVALID_RESULT_ARGUMENTS")
        self.artifact["sha256"] = "0" * 64
        self.assertEqual(self.result("design.twr:paths:0")["error"],
                         "ISE_TIMING_ARTIFACT_INTEGRITY_FAILED")

    def test_metadata_only(self):
        response = self.result("")
        self.assertEqual(response, {"ok": True, "tool": "build_result", "job_id": JOB,
                                   "state": "succeeded", "exit_code": 0, "artifacts": [self.artifact],
                                   "logs_truncated": False, "log_categories": ["ERROR", "LICENSE_MENTION"]})
        self.assertEqual(self.requests, [{"job_id": JOB}])

    def test_both_broker_routes_verify_complete_report(self):
        source = Path(__file__).with_name("broker.py")
        if not source.is_file():
            source = Path("/usr/local/bin/panolab-broker.py")
        function = next(node for node in ast.parse(source.read_text()).body
                        if isinstance(node, ast.FunctionDef) and node.name == "dispatch")
        env = {"TRUSTED_MAINTENANCE": False, "ise_proxy": ise_proxy, "command": self.command}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(source), "exec"), env)
        report = b"WARNING:Xst:1293 - /private/SUPER_SECRET\n" + b" " * 49152 + b"\n"
        self.implementation_reports["xst.log"] = report
        self.metadata["artifacts"].append({"name": "xst.log", "bytes": len(report),
                                           "sha256": hashlib.sha256(report).hexdigest()})
        for request in ({"action": "ise_rpc", "tool": "build_result",
                         "arguments": {"ID": JOB, "Artifact": "design.twr"}},
                        {"action": "exec", "argv": ["@ise14", "build_result", JOB, "design.twr"]}):
            with self.subTest(route=request["action"]):
                self.requests.clear()
                denied = (dict(request, arguments={"ID": JOB, "Artifact": "xst.log"})
                          if request["action"] == "ise_rpc" else
                          dict(request, argv=[*request["argv"][:-1], "xst.log"]))
                self.assertEqual(env["dispatch"](denied)["error"], "INVALID_RESULT_ARGUMENTS")
                self.assertEqual(self.requests, [])
                response = env["dispatch"](request)
                self.assertTrue(response["ok"], response)
                self.assertEqual([r.get("offset") for r in self.requests],
                                 [None, *range(0, 71042, 8192), 0, 49152])
                self.assertEqual(response["implementation_stages"]["xst"]["observed_counts"]["warning"], 1)
                timing = response["timing"]
                self.assertEqual(timing["artifact"], self.artifact)
                self.assertEqual(timing["constraint_status"], "constrained")
                self.assertEqual(timing["overall"]["setup_errors"], 3)
                self.assertEqual(timing["overall"]["hold_errors"], 1)
                self.assertEqual(timing["overall"]["covered_paths"], 188)
                self.assertFalse(timing["overall"]["all_constraints_met"])
                clock, offset = timing["constraints"]
                self.assertEqual(clock["requested_period_ns"], "10")
                self.assertEqual(clock["worst_reported_setup_slack_ns"], "-0.375")
                self.assertEqual(clock["worst_reported_hold_slack_ns"], "-0.025")
                self.assertEqual(offset["requested_offset_ns"], "8")
                serialized = json.dumps(response)
                for secret in ("SUPER_SECRET", "/private", "private_clk", "chunk_base64", "log_tail"):
                    self.assertNotIn(secret, serialized)
                self.assertLess(len(serialized), 65536)

    def test_verified_implementation_reports_disclose_only_bounded_fields(self):
        report = (
            b"  Number of Slice Registers: 2,900 out of 184,304 1%\n"
            b"  Number of LUT Flip Flop pairs used: 5,857\n"
            b"  Number of RAMB16BWERs: 54 out of 268 20%\n"
            b"  Number of RAMB8BWERs: 12 out of 536 2%\n"
            b"  Number of private blocks: 5\n"
            b"WARNING:Map:123 - /private/SUPER_SECRET\n"
        )
        report += b" " * (54000 - len(report)) + b"\n"
        report += (b"Phase  1  : 35810 unrouted; REAL time: 6 secs\n"
                   b"Updating file: design.ncd with current fully routed design.\n"
                   b"Phase 10  : 0 unrouted; (Setup:0, Hold:0) REAL time: 27 secs\n"
                   b"Number of errors   :    0 (   0 filtered)\n"
                   b"Number of warnings :  579 (   0 filtered)\n")
        for name in ("map.log", "par.log"):
            self.implementation_reports[name] = report
            self.metadata["artifacts"].append({"name": name, "bytes": len(report),
                                               "sha256": hashlib.sha256(report).hexdigest()})
        result = self.result()
        self.assertTrue(result["ok"], result)
        for stage in ("map", "par"):
            evidence = result["implementation_resources"][stage]
            self.assertEqual(evidence["utilization"], {
                "slice_registers": {"used": 2900, "available": 184304, "percent": 1},
                "lut_flip_flop_pairs": {"used": 5857},
                "ramb16bwer": {"used": 54, "available": 268, "percent": 20},
                "ramb8bwer": {"used": 12, "available": 536, "percent": 2},
            })
            self.assertEqual(evidence["warning_count"], 1)
            facts = result["implementation_stages"][stage]
            self.assertEqual(facts["reported_counts"]["warning"], {"total": 579, "filtered": 0})
            self.assertEqual(facts["diagnostic_ids"], [
                {"severity": "warning", "category": "Map", "id": 123, "count": 1},
            ])
            self.assertEqual([r["offset"] for r in self.requests if r.get("artifact") == stage + ".log"],
                             list(range(0, len(report), 49152)))
        self.assertEqual(result["implementation_stages"]["par"]["routing"], {
            "status": "fully_routed", "last_reported_phase": 10, "last_reported_unrouted": 0,
        })
        self.assertIsNone(result["implementation_stages"]["xst"])
        self.assertEqual(result["implementation_evidence_status"], "incomplete")
        self.assertNotIn("SUPER_SECRET", json.dumps(result))
        self.assertEqual(self.result("map.log")["error"], "INVALID_RESULT_ARGUMENTS")
        for body, error in (
            (report[:-1], "ISE_UTILIZATION_REPORT_UNRECOGNIZED"),
            (report.replace(b"2,900", b"2,900 /private"), "ISE_UTILIZATION_REPORT_UNRECOGNIZED"),
            (report.replace(b"2,900", b"3,900"), "ISE_TIMING_ARTIFACT_INTEGRITY_FAILED"),
        ):
            self.implementation_reports["map.log"] = body
            digest = hashlib.sha256(report if "INTEGRITY" in error else body).hexdigest()
            self.metadata["artifacts"][1].update(bytes=len(body), sha256=digest)
            self.assertEqual(self.result(), {"ok": False, "error": error})

    def test_all_stage_reports_and_empty_stage(self):
        resource = b"Number of RAMB16BWERs: 54 out of 268 20%\n"
        xst = (b"WARNING:HDLCompiler:1127 - /private\n" * 215 +
               b"WARNING:Xst:1293 - /private\n" * 96 +
               b" " * 290000 + b"\n")
        for stage in ise_proxy.STAGES:
            name = stage + ".log"
            report = (xst if stage == "xst" else resource if stage in ("map", "par")
                      else b"Report complete\n")
            self.implementation_reports[name] = report
            self.metadata["artifacts"].append({
                "name": name, "bytes": len(report), "sha256": hashlib.sha256(report).hexdigest(),
            })
        response = self.result()
        self.assertTrue(response["ok"], response)
        self.assertEqual(response["implementation_evidence_status"], "complete")
        self.assertEqual(response["implementation_stages"]["xst"]["observed_counts"]["warning"], 311)
        self.assertEqual(response["implementation_stages"]["par"]["routing"]["status"], "unknown")
        self.assertNotIn("/private", json.dumps(response))

        self.implementation_reports["bitgen.log"] = b""
        self.metadata["artifacts"][-1].update(bytes=0, sha256=hashlib.sha256(b"").hexdigest())
        response = self.result()
        self.assertTrue(response["ok"], response)
        self.assertEqual(response["implementation_evidence_status"], "incomplete")
        self.assertIsNone(response["implementation_stages"]["bitgen"]["observed_counts"]["warning"])

    def test_stage_diagnostic_cap_preserves_counts(self):
        limit = ise_proxy.MAX_DIAGNOSTIC_IDS
        lines = [f"WARNING:Xst:{i} - /private\n" for i in range(limit + 1)]
        lines += ["WARNING:Xst:0\n", "ERROR:SecretCategory:7 - /private\n"]
        facts = ise_proxy.parse_implementation_report("".join(lines).encode(), "xst")
        self.assertEqual(facts["observed_counts"], {"warning": limit + 2, "error": 1})
        self.assertEqual(facts["unidentified_counts"], {"warning": 0, "error": 1})
        self.assertEqual(facts["reported_counts"], {"warning": None, "error": None})
        self.assertTrue(facts["diagnostic_ids_truncated"])
        self.assertEqual(facts["diagnostic_ids"][0]["count"], 2)
        self.assertEqual(len(facts["diagnostic_ids"]), limit)
        self.assertEqual(facts["diagnostic_categories"], [
            {"severity": "warning", "category": "Xst", "count": limit + 2},
        ])
        self.assertNotIn("/private", json.dumps(facts))

    def test_report_budgets_and_deadline(self):
        for limit, error in (
            ("MAX_REPORT_BYTES", "ISE_REPORT_BUDGET_EXCEEDED"),
            ("MAX_REPORT_PAGES", "ISE_REPORT_BUDGET_EXCEEDED"),
            ("MAX_EVIDENCE", "ISE_TIMING_EVIDENCE_TOO_LARGE"),
        ):
            with self.subTest(limit=limit), mock.patch.object(ise_proxy, limit, 1):
                self.requests.clear()
                self.assertEqual(self.result(), {"ok": False, "error": error})
                if limit != "MAX_EVIDENCE":
                    self.assertEqual(self.requests, [{"job_id": JOB}])
        with mock.patch.object(ise_proxy, "REQUEST_SECONDS", 0):
            self.assertEqual(self.result(), {"ok": False, "error": "ISE_RPC_DEADLINE"})

    def test_legacy_worker_json_decoder_still_rejects_duplicate_keys(self):
        prefix = ise_proxy.RPC_CLIENT.split("try:\n name=sys.argv[1]", 1)[0]
        env = {}
        with mock.patch.dict(sys.modules, {"urllib2": types.SimpleNamespace()}):
            exec(prefix, env)
        old_json = types.SimpleNamespace(loads=lambda raw: json.loads(raw))
        env["json"] = old_json
        self.assertEqual(env["strict_loads"](b'{"a": [{"a": 1}, {"a": 2}]}'),
                         {"a": [{"a": 1}, {"a": 2}]})
        with self.assertRaises(ValueError):
            env["strict_loads"](br'{"a": 1, "\u0061": 2}')

    def test_named_derived_and_path_tig_constraints(self):
        report = REPORT.replace(
            b'TS_clk = PERIOD TIMEGRP "private_clk" 10 ns HIGH 50%;',
            b'TSclk125 = PERIOD TIMEGRP "PRDclk125" 8 ns HIGH 50%;',
        ).replace(
            b'Timing constraint: TS_io = OFFSET IN 8 ns BEFORE "private_clk";',
            b'Timing constraint: PATH "TSsys_clkTOeth_rx_clk_path" TIG;\n'
            b'Timing constraint: PATH "TS/private/SUPER_SECRET_path" TIG;\n'
            b'Timing constraint: TS_crg_clkout = PERIOD TIMEGRP "crg_clkout" TSclk125 / 0.4',
        )
        clock, tig, hostile, derived = ise_proxy.parse_timing_report(report)["constraints"]
        self.assertEqual(clock["timespec"], "TSclk125")
        self.assertEqual(clock["clock_group"], "PRDclk125")
        self.assertEqual(clock["worst_reported_setup_slack_ns"], "-0.375")
        self.assertEqual(tig["path_group"], "TSsys_clkTOeth_rx_clk_path")
        self.assertEqual(tig["type"], "tig")
        self.assertNotIn("SUPER_SECRET", json.dumps(hostile))
        self.assertEqual(derived["reference_timespec"], "TSclk125")
        self.assertEqual(derived["frequency_ratio"], "0.4")
        self.assertEqual(derived["requested_period_ns"], "20")
        with self.assertRaises(ValueError):
            ise_proxy.parse_timing_report(report.replace(b"/ 0.4", b"/ 0"))

    def test_reject_bad_metadata_and_nonterminal_job(self):
        for changes, category in (
            ({"artifacts": []}, "ISE_TIMING_ARTIFACT_MISSING"),
            ({"artifacts": [dict(self.artifact, bytes=ise_proxy.MAX_REPORT+1)]},
             "ISE_TIMING_ARTIFACT_SIZE_INVALID"),
            ({"artifacts": [dict(self.artifact, sha256="abc")]}, "ISE_RESULT_INVALID"),
            ({"artifacts": [self.artifact, self.artifact]}, "ISE_RESULT_INVALID"),
            ({"job_id": "12345678901234"}, "ISE_RESULT_JOB_MISMATCH"),
            ({"state": "running", "exit_code": -1}, "ISE_TIMING_JOB_NOT_COMPLETE"),
        ):
            with self.subTest(changes=changes), mock.patch.dict(self.metadata, changes):
                self.assertEqual(self.result(), {"ok": False, "error": category})
        self.assertTrue(all("artifact" not in req for req in self.requests))
        self.assertEqual(self.result("design.bit")["error"], "INVALID_RESULT_ARGUMENTS")

    def test_bad_pages_and_corrupt_digest(self):
        cases = (
            (lambda p: dict(p, chunk_offset=0) if p.get("chunk_offset") else p, "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, chunk_offset=True), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, next_offset=2), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, chunk_eof=True), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, chunk_eof=False), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, chunk_base64="!" * 10924), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, chunk_base64=p["chunk_base64"][:-4]), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, project="other"), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: {}, "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, private_path="/private"), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, chunk_base64="A"+p["chunk_base64"][1:]),
             "ISE_TIMING_ARTIFACT_INTEGRITY_FAILED"),
        )
        for page, error in cases:
            with self.subTest(error=error, page=page):
                self.page = page
                self.assertEqual(self.result(), {"ok": False, "error": error})

    def test_reject_truncated_oversized_or_duplicate_rpc_frames(self):
        for transform, error in (
            (lambda wire: wire[:-5], "ISE_RPC_UNREADABLE"),
            (lambda wire: "x"*24000 + wire, "ISE_RPC_RESPONSE_TOO_LARGE"),
            (lambda wire: '{"ok":true,' + wire[1:], "ISE_RPC_UNREADABLE"),
        ):
            with self.subTest(error=error):
                self.corrupt_stdout = transform
                self.assertEqual(self.result(), {"ok":False, "error":error})

    def test_legacy_log_transfer_fails_closed(self):
        content = b"WARNING:Xst:1293 - /private\n" + b" " * 49152 + b"\n"
        self.implementation_reports["xst.log"] = content
        self.metadata["artifacts"].append({"name": "xst.log", "bytes": len(content),
                                           "sha256": hashlib.sha256(content).hexdigest()})
        for mutate, error in (
            (lambda body: body[:-1], "MALFORMED_RESPONSE"),
            (lambda body: body + b" " * 147456, "ISE_RPC_RESPONSE_TOO_LARGE"),
        ):
            self.corrupt_http = lambda body: mutate(body) if len(body) > 100000 else body
            self.assertEqual(self.result(), {"ok": False, "error": error})
        self.corrupt_http = lambda body: body
        cases = (
            (lambda p: dict(p, chunk_eof=True), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, chunk_base64="!" + p["chunk_base64"][1:]), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, job_id="1234567890"), "ISE_TIMING_CHUNK_INVALID"),
            (lambda p: dict(p, chunk_base64="A" + p["chunk_base64"][1:]),
             "ISE_TIMING_ARTIFACT_INTEGRITY_FAILED"),
        )
        for mutate, error in cases:
            self.page = lambda page: mutate(page) if len(page["chunk_base64"]) == 65536 else page
            self.assertEqual(self.result(), {"ok": False, "error": error})


    def test_unknown_unconstrained_and_incomplete_timing_never_pass(self):
        head = b"Release 14.7 Trace (lin64)\nTiming summary:\n"
        score = b"Timing errors: 0 Score: 0 (Setup/Max: 0, Hold: 0)\n"
        for report, status in (
            (head + score + b"All constraints were met.\n", "unknown"),
            (head + score + b"Constraints cover 0 paths, 0 nets, and 0 connections\n", "unconstrained"),
            (REPORT.split(b"Not all constraints")[0], "incomplete"),
        ):
            with self.subTest(status=status):
                evidence = ise_proxy.parse_timing_report(report)
                self.assertEqual(evidence["constraint_status"], status)
                self.assertNotIn("all_constraints_met", evidence["overall"])
        for report in (REPORT_HEAD, REPORT[:-1], REPORT.replace(b"Timing errors: 4", b"Timing errors: 0")):
            with self.subTest(length=len(report)), self.assertRaises(ValueError):
                ise_proxy.parse_timing_report(report)

    def test_exact_page_boundary_and_clean_constrained_result(self):
        body = (
            b"Release 14.7 Trace (lin64)\n"
            b'Timing constraint: TS_clk = PERIOD TIMEGRP "test_clk" 8 ns HIGH 50%;\n'
            b"10 paths analyzed, 5 endpoints analyzed, 0 failing endpoints\n"
            b"0 timing errors detected. (0 setup errors, 0 hold errors)\n"
            b"Slack (setup path): 0.250ns\n"
            b"Slack (hold path): 0.125ns\n"
            b"Timing summary:\n"
            b"Timing errors: 0 Score: 0 (Setup/Max: 0, Hold: 0)\n"
            b"Constraints cover 10 paths, 5 nets, and 6 connections\n"
            b"All constraints were met.\n"
        )
        self.report = body + b" " * (ise_proxy.CHUNK_BYTES - len(body) - 1) + b"\n"
        self.artifact.update(bytes=len(self.report), sha256=hashlib.sha256(self.report).hexdigest())
        result = self.result()
        self.assertTrue(result["ok"], result)
        self.assertTrue(result["timing"]["overall"]["all_constraints_met"])
        self.assertEqual(len(self.requests), 2)
        with self.assertRaises(ValueError):
            ise_proxy.parse_timing_report(body.replace(b"0.125ns", b"-0.125ns"))

    def test_verified_trace_forms_keep_zero_coverage_and_untyped_slack(self):
        self.report = (
            b"Release 14.7 Trace (lin64)\n"
            b'Timing constraint: TSclk125 = PERIOD TIMEGRP "PRDclk125" 8 ns HIGH 50%;\n'
            b"50 paths analyzed, 30 endpoints analyzed, 0 failing endpoints\n"
            b"Slack: 3.551ns (requirement - (data path - clock path skew + uncertainty))\n"
            b"Slack: 5.030ns (requirement - (data path - clock path skew + uncertainty))\n"
            b"Slack: 4.666ns (period - (min low pulse limit / (low pulse / period)))\n"
            b"Slack: 4.667ns (period - (min high pulse limit / (high pulse / period)))\n"
            b"Slack: -99ns (/private/SUPER_SECRET)\n"
            b'Timing constraint: TSsys_clk = PERIOD TIMEGRP "PRDsys_clk" 20 ns HIGH 50%;\n'
            b"0 paths analyzed, 0 endpoints analyzed, 0 failing endpoints\n"
            b"0 timing errors detected. (0 component switching limit errors)\n"
            b"Slack: 16.430ns (period - min period limit)\n"
            b"All constraints were met.\nData Sheet report:\n"
            b"Timing summary:\nTiming errors: 0  Score: 0  (Setup/Max: 0, Hold: 0)\n"
            b"Minimum period:  16.631ns{1}   (Maximum frequency:  60.129MHz)\n"
        )
        self.artifact.update(bytes=len(self.report), sha256=hashlib.sha256(self.report).hexdigest())
        result = self.result()
        self.assertTrue(result["ok"], result)
        timing = result["timing"]
        clock, zero = timing["constraints"]
        self.assertEqual(clock["worst_reported_data_path_slack_ns"], "3.551")
        self.assertEqual(clock["worst_reported_component_low_pulse_slack_ns"], "4.666")
        self.assertEqual(clock["worst_reported_component_high_pulse_slack_ns"], "4.667")
        self.assertNotIn("worst_reported_setup_slack_ns", clock)
        self.assertNotIn("worst_reported_hold_slack_ns", clock)
        self.assertEqual(zero["worst_reported_component_period_slack_ns"], "16.430")
        self.assertEqual(zero["paths_analyzed"], 0)
        self.assertEqual(zero["endpoints_analyzed"], 0)
        self.assertEqual(zero["component_switching_limit_errors"], 0)
        self.assertNotIn("setup_errors", zero)
        self.assertEqual(timing["constraint_status"], "incomplete")
        overall = timing["overall"]
        self.assertTrue(overall["vendor_reported_all_constraints_met"])
        self.assertNotIn("all_constraints_met", overall)
        self.assertIsNone(overall["setup_errors"])
        self.assertEqual(overall["setup_score"], 0)
        self.assertEqual(overall["hold_score"], 0)
        self.assertEqual(overall["minimum_period_ns"], "16.631")
        self.assertEqual(overall["maximum_frequency_mhz"], "60.129")
        self.assertNotIn("SUPER_SECRET", json.dumps(result))

    def test_verified_diagnostic_forms_are_static_and_counted(self):
        property_notice = (
            b'WARNING:Xst - Value "/private/SUPER_SECRET" of property "SECRET_PROPERTY" '
            b'is not applicable. List of valid values is "SECRET_VALUES" \n'
        )
        xst = ise_proxy.parse_implementation_report(
            property_notice * 2 + b"   /private/continuation\nWARNING:Xst - Value unknown\n", "xst")
        self.assertEqual(xst["diagnostic_context"], {
            "status": "incomplete",
            "form_counts": {"xst_property_value_not_applicable": 2},
            "missing_counts": {"warning": 1, "error": 0},
            "detail_missing_counts": {"warning": 2, "error": 0},
            "samples": {},
            "sample_truncated_count": 0,
        })
        self.assertEqual(xst["unidentified_counts"]["warning"], 3)
        par = ise_proxy.parse_implementation_report(
            b"WARNING:Security:42 - Your software subscription period has lapsed. /private/HIDDEN\n"
            b"WARNING:Security:43 - No license file was found in the standard Xilinx license\n"
            b"WARNING:Security:44 - Since no license file was found,\n"
            b"WARNING:Security:44 - /private/HIDDEN\n"
            b"WARNING:Security:45 - /private/HIDDEN\n"
            b"ERROR:Security:42 - /private/HIDDEN\n", "par")
        self.assertEqual(par["diagnostic_context"], {
            "status": "incomplete",
            "form_counts": {"security_notice_42": 1, "security_notice_43": 1, "security_notice_44": 1},
            "missing_counts": {"warning": 2, "error": 1},
            "detail_missing_counts": {"warning": 3, "error": 0},
            "samples": {},
            "sample_truncated_count": 0,
        })
        self.assertEqual(par["diagnostic_ids"], [
            {"severity": "warning", "category": "Security", "id": code, "count": 1}
            for code in (42, 43, 44)
        ])
        for private in ("SECRET", "HIDDEN", "private", "continuation"):
            self.assertNotIn(private, json.dumps([xst, par]))

    def test_context_reconciles_verified_unsupported_and_withheld_occurrences(self):
        widths = (
            'WARNING:HDLCompiler:413 - "/private/SUPER_SECRET.v" Line 57: '
            'Result of {}-bit expression is truncated to fit in {}-bit target.\n'
        )
        report = "".join(widths.format(a, b) for a, b in [(12, 11), (8, 1), (34, 32), (12, 11)])
        report += (
            widths.format(2, 1).rstrip() + " /private/forged\n"
            + widths.format(2, 1).replace("WARNING", "ERROR")
            + 'WARNING:Xst:653 - Signal SECRET_TOKEN is used but never assigned. '
              'This sourceless signal will be automatically connected to value GND.\n'
        )
        facts = ise_proxy.parse_implementation_report(report.encode(), "xst")
        self.assertEqual(facts["observed_counts"], {"warning": 6, "error": 1})
        context = facts["diagnostic_context"]
        self.assertEqual(context, {
            "status": "incomplete",
            "form_counts": {"hdl_width_truncation": 4, "xst_undriven_signal_tied_to_ground": 1},
            "missing_counts": {"warning": 1, "error": 1},
            "detail_missing_counts": {"warning": 5, "error": 0},
            "samples": {"hdl_width_truncation": [
                {"expression_bits": 12, "target_bits": 11, "count": 2},
                {"expression_bits": 8, "target_bits": 1, "count": 1},
            ]},
            "sample_truncated_count": 1,
        })
        for private in ("/private", "SECRET", "source_line"):
            self.assertNotIn(private, json.dumps(facts))

    def test_response_budget_removes_samples_and_retains_counts(self):
        report = (
            b"WARNING:Par:283 - There are 13 loadless signals in this design. "
            b"This design will cause Bitgen to issue DRC warnings.\n"
        ) * 2
        self.implementation_reports["par.log"] = report
        self.metadata["artifacts"].append({
            "name": "par.log", "bytes": len(report), "sha256": hashlib.sha256(report).hexdigest(),
        })
        expected = self.result()
        self.assertTrue(expected["ok"], expected)
        context = expected["implementation_stages"]["par"]["diagnostic_context"]
        self.assertEqual(context["samples"], {
            "par_loadless_signal_summary": [{"loadless_signals": 13, "count": 2}],
        })
        budget = len(json.dumps(expected)) - 1
        with mock.patch.object(ise_proxy, "MAX_EVIDENCE", budget):
            result = self.result()
        self.assertTrue(result["ok"], result)
        context = result["implementation_stages"]["par"]["diagnostic_context"]
        self.assertEqual(context["form_counts"], {"par_loadless_signal_summary": 2})
        self.assertEqual(context["samples"], {})
        self.assertEqual(context["sample_truncated_count"], 2)
        self.assertEqual(context["status"], "incomplete")
        self.assertLessEqual(len(json.dumps(result)), budget)

    def test_trace_conclusion_before_timing_summary(self):
        details = (
            b"Release 14.7 Trace (lin64)\n"
            b'Timing constraint: TS_clk = PERIOD TIMEGRP "test_clk" 20 ns HIGH 50%;\n'
            b"12 paths analyzed, 4 endpoints analyzed, 0 failing endpoints\n"
            b"0 timing errors detected.\n"
            b"Minimum period is 3.125ns.\n\n"
        )
        conclusion = b"All constraints were met.\n"
        summary = (
            b"\nTiming summary:\n"
            b"---------------\n"
            b"Timing errors: 0 Score: 0 (Setup/Max: 0, Hold: 0)\n"
        )
        coverage = b"Constraints cover 12 paths, 4 nets, and 8 connections\n"
        report = details + conclusion + summary + coverage
        evidence = ise_proxy.parse_timing_report(report)
        self.assertEqual(evidence["constraint_status"], "constrained")
        self.assertTrue(evidence["overall"]["all_constraints_met"])
        self.assertEqual(evidence["constraints"][0]["requested_period_ns"], "20")
        self.assertEqual(evidence["constraints"][0]["minimum_period_ns"], "3.125")

        for incomplete in (
            details + summary + coverage,
            details + b"Source: " + conclusion + summary + coverage,
            details + conclusion + b"Destination: test_endpoint\n" + summary + coverage,
            details + conclusion + summary,
            report.replace(b"PERIOD", b"UNKNOWN"),
        ):
            with self.subTest(report=incomplete):
                evidence = ise_proxy.parse_timing_report(incomplete)
                self.assertEqual(evidence["constraint_status"], "incomplete")
                self.assertNotIn("all_constraints_met", evidence["overall"])

        negative = b"Not all constraints were met.\n"
        for contradictory in (
            report + negative,
            details + negative + conclusion + summary + coverage,
            details + negative + summary + coverage,
            report.replace(b"Timing errors: 0", b"Timing errors: 1"),
        ):
            with self.subTest(report=contradictory), self.assertRaises(ValueError):
                ise_proxy.parse_timing_report(contradictory)

        data_sheet = (
            b"\nData Sheet report:\n"
            b"-----------------\n"
            b"All values displayed in nanoseconds (ns)\n\n"
            b"Clock to Setup on destination clock synthetic_clk\n"
            b"---------------+---------+---------+---------+---------+\n"
            b"| Src:Rise| Src:Fall| Src:Rise| Src:Fall|\n"
            b"Source Clock   |Dest:Rise|Dest:Rise|Dest:Fall|Dest:Fall|\n"
            b"---------------+---------+---------+---------+---------+\n"
            b"synthetic_clk   |    2.108|         |         |         |\n"
            b"---------------+---------+---------+---------+---------+\n"
        )
        report_with_sheet = details + conclusion + data_sheet + summary + coverage
        evidence = ise_proxy.parse_timing_report(report)
        self.assertEqual(ise_proxy.parse_timing_report(report_with_sheet), evidence)
        self.assertTrue(evidence["overall"]["all_constraints_met"])
        self.report = report_with_sheet
        self.artifact.update(bytes=len(self.report), sha256=hashlib.sha256(self.report).hexdigest())
        result = self.result()
        self.assertTrue(result["ok"], result)
        self.assertTrue(result["timing"]["overall"]["all_constraints_met"])

        for intervening in (
            data_sheet.replace(b"Data Sheet report:", b"Other report:"),
            data_sheet.replace(b"-----------------\n", b"\n", 1),
            data_sheet.replace(b"All values displayed in nanoseconds (ns)\n", b""),
            data_sheet.replace(b"synthetic_clk   |", b"Destination: synthetic_clk|"),
            data_sheet.replace(b"Src:Rise", b"Src:Other", 1),
            data_sheet.replace(b"Dest:Fall", b"Dest:Other", 1),
            data_sheet + b"Timing constraint: TIG test_group;\n",
            data_sheet + b"Path report:\n",
            data_sheet + b"Data Sheet report:\n" + conclusion,
            data_sheet + b"-------------+-----------+\n",
            data_sheet + conclusion,
        ):
            with self.subTest(intervening=intervening):
                result = ise_proxy.parse_timing_report(details + conclusion + intervening + summary + coverage)
                self.assertEqual(result["constraint_status"], "incomplete")
                self.assertNotIn("all_constraints_met", result["overall"])

        for incomplete in (
            report_with_sheet.removesuffix(coverage),
            details + b"Summary:\n" + conclusion + data_sheet + b"Path report:\n" + summary + coverage,
        ):
            with self.subTest(report=incomplete):
                result = ise_proxy.parse_timing_report(incomplete)
                self.assertEqual(result["constraint_status"], "incomplete")
                self.assertNotIn("all_constraints_met", result["overall"])

        for contradictory in (
            report_with_sheet + negative,
            details + conclusion + data_sheet + negative + summary + coverage,
            details + negative + conclusion + data_sheet + summary + coverage,
            report_with_sheet.replace(b"Timing errors: 0", b"Timing errors: 1"),
            report_with_sheet.replace(b"0 failing endpoints", b"1 failing endpoint"),
        ):
            with self.subTest(report=contradictory), self.assertRaises(ValueError):
                ise_proxy.parse_timing_report(contradictory)

    def test_license_proof_is_bounded_and_coherent(self):
        data = {"vendor": "Xilinx", "toolchain_version": "ISE 14.7",
                "ise_available": True, "license_available": True, "license_validated": True,
                "license_validation_status": "validated", "license_validation_job_id": JOB,
                "private_identity": "SUPER_SECRET"}
        result = ise_proxy.filtered_result("toolchain_info", data)
        self.assertTrue(result["license_validated"])
        self.assertEqual(result["license_validation_job_id"], JOB)
        self.assertNotIn("SUPER_SECRET", json.dumps(result))
        for changes, status in (({"license_available": False}, "unavailable"),
                                ({"license_validation_job_id": "/private"}, "not_yet_validated")):
            result = ise_proxy.filtered_result("toolchain_info", dict(data, **changes))
            self.assertFalse(result["license_validated"])
            self.assertEqual(result["license_validation_status"], status)
            self.assertNotIn("license_validation_job_id", result)


class PrivateCaptureContracts(unittest.TestCase):
    def test_only_exact_log_rpc_can_use_bounded_capture(self):
        source = Path(__file__).with_name("broker.py")
        if not source.is_file():
            source = Path("/usr/local/bin/panolab-broker.py")
        tree = ast.parse(source.read_text())
        names = {"command", "capture_ise_log_page"}
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
        env = dict(ise_proxy=ise_proxy, json=json, os=os, select=select, subprocess=subprocess, time=time)
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(source), "exec"), env)
        command = env["command"]
        capture = env["capture_ise_log_page"]
        prefix = ["docker", "exec", "--user", "0:0", ise_proxy.WORKER, "python", "-c",
                  ise_proxy.RPC_CLIENT, "build_result"]
        request = {"job_id": JOB, "artifact": "map.log", "offset": 0}
        with mock.patch.dict(env, {"capture_ise_log_page": mock.Mock(return_value={"ok": True})}):
            args = prefix + [json.dumps(request)]
            self.assertTrue(command(args, 3, ise_log_page=True)["ok"])
            env["capture_ise_log_page"].assert_called_once_with(args, 3)
            for bad in (dict(request, artifact="design.bit"), dict(request, artifact="design.twr"),
                        dict(request, offset=True), dict(request, offset=1), dict(request, page_bytes=8192),
                        dict(request, job_id="../unsafe")):
                self.assertEqual(command(prefix + [json.dumps(bad)], 3, ise_log_page=True)["error"],
                                 "ISE_LOG_CAPTURE_REQUEST_INVALID")
            env["capture_ise_log_page"].assert_called_once()
        script = "import os,sys; os.write(1, b'A'*int(sys.argv[1])); os.write(2, b'private')"
        argv = [sys.executable, "-c", script, "66000"]
        self.assertEqual(len(capture(argv, 3)["stdout"]), 66000)
        self.assertEqual(len(command(argv, 3)["stdout"]), 24000)
        self.assertEqual(capture([*argv[:-1], "73729"], 3),
                         {"ok": False, "error": "ISE_RPC_RESPONSE_TOO_LARGE"})
        self.assertEqual(capture([sys.executable, "-c", "import time; time.sleep(10)"], 0.1),
                         {"ok": False, "error": "timeout"})



class RoutedReferenceContracts(unittest.TestCase):
    """Synthetic routes exercise the exact installed checker and fixed runner."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.original = self.root / JOB
        self.original.mkdir()
        self.analysis = self.root / (JOB + "-reference")
        checker = ise_proxy.REFERENCE_CHECKER
        fixtures = Path(__file__).with_name("test_g2_timing_check.py")
        if not checker.is_file():
            checker = Path(__file__).resolve().parents[2] / "boards/pano_g2_rev_b/timing_check.py"
            fixtures = checker.with_name("test_timing_check.py")
        self.checker = checker
        spec = importlib.util.spec_from_file_location("timing_check", checker)
        tc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tc)
        with mock.patch.dict(sys.modules, {"timing_check": tc}):
            spec = importlib.util.spec_from_file_location("reference_fixtures", fixtures)
            self.fixture = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.fixture)
        self.identity = {"job_id": JOB, "state": "succeeded", "exit_code": 0,
                         "project": "fixture", "profile": "ise14-implementation"}
        (self.original / "job.json").write_text(json.dumps(self.identity))
        for name, data in (("design.ncd", b"synthetic route"),
                           ("design.bit", b"synthetic bit"),
                           ("design.pcf", self.fixture.pcf().encode()),
                           ("design.twr", self.fixture.report("design").encode())):
            (self.original / name).write_bytes(data)
        self.calls = []
        self.refresh()

    def refresh(self):
        self.expected = {name: hashlib.sha256((self.original / name).read_bytes()).hexdigest()
                         for name in ise_proxy.ROUTED_NAMES}
        self.metadata = dict(self.identity, artifacts=[
            {"name": name, "sha256": self.expected[name], "bytes": (self.original / name).stat().st_size}
            for name in ("design.twr", "design.bit")])

    def selector(self, flags="000", hashes=None):
        return "design.twr:reference:" + flags + ":" + ":".join(
            (hashes or self.expected)[name] for name in ise_proxy.ROUTED_NAMES)

    def command(self, argv, timeout):
        self.assertEqual(argv[:7], ["docker", "exec", "--user", "0:0",
                                    ise_proxy.WORKER, "python", "-c"])
        request = json.loads(argv[-1])
        self.assertLessEqual(request["seconds"], 80)
        self.assertLessEqual(timeout, 85)
        # Only the test substitutes its synthetic result directory. The
        # production runner does not accept a root/path argument.
        program = argv[-2].replace('ROOT="/results/jobs"', "ROOT="+repr(str(self.root)), 1)
        def trace(command, *, cwd, stdout, stderr, preexec_fn):
            self.assertEqual(Path(cwd), self.analysis)
            self.assertEqual(command[:5], ["/bin/bash", "-c",
                '. /opt/Xilinx/14.7/ISE_DS/settings64.sh && exec "$@"',
                "panolab-reference", "/opt/Xilinx/14.7/ISE_DS/ISE/bin/lin64/trce"])
            self.assertEqual(command[5:9], ["-v", "5", "design.ncd", "-o"])
            view = command[9].removesuffix(".twr")
            self.assertIn(view, ("mii", "design-duty", "mii-duty"))
            self.assertEqual(command[10], view+".pcf")
            self.calls.append(view)
            (self.analysis / (view+".twr")).write_text(self.fixture.report(view))
            return mock.Mock(wait=mock.Mock(return_value=0), poll=mock.Mock(return_value=0))
        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["-c", argv[-1]]), \
             mock.patch.object(subprocess, "Popen", trace), \
             mock.patch.object(signal, "signal"), mock.patch.object(signal, "alarm"), \
             redirect_stdout(output):
            exec(compile(program, "routed-reference-fixture", "exec"), {})
        return {"ok": True, "stdout": output.getvalue()}

    def result(self, selector=None, command=None):
        with mock.patch.object(ise_proxy, "REFERENCE_CHECKER", self.checker):
            return ise_proxy.routed_result(self.metadata, self.identity,
                    selector or self.selector(), command or self.command, time.monotonic()+110)

    def test_exact_routed_identity_and_reference_collection_reuse(self):
        identity = self.result(ise_proxy.ROUTED_IDENTITY)
        self.assertEqual(identity["original_sha256"], self.expected)
        self.assertEqual(identity["status"], "ROUTED_IDENTITY")
        self.assertEqual(self.calls, [])
        first = self.result()
        self.assertEqual(first.get("status"), "REFERENCE_CHECK_PASS", first)
        self.assertEqual(self.calls, ["mii", "design-duty", "mii-duty"])
        self.assertEqual(set(first["views"]), {"design", "mii", "design-duty", "mii-duty"})
        self.assertEqual(first["views"]["mii"]["mii_paths"], 5)
        self.assertTrue((self.analysis/"reference.json").is_file())
        self.calls.clear()
        self.assertEqual(self.result(), first)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.result(ise_proxy.ROUTED_IDENTITY)["original_sha256"], self.expected)
        (self.analysis/"mii.twr").write_bytes(b"changed")
        self.assertEqual(self.result()["error"], "ISE_REFERENCE_EVIDENCE_INVALID")
        self.assertEqual(self.calls, [])

    def test_failing_original_never_executes_trace(self):
        report = self.fixture.report("design").replace(
            "Timing errors: 0 Score: 0 (Setup/Max: 0, Hold: 0)",
            "Timing errors: 134 Score: 54430 (Setup/Max: 54430, Hold: 0)")
        (self.original/"design.twr").write_text(report)
        self.refresh()
        result = self.result()
        self.assertEqual(result.get("status"), "REVIEW_REQUIRED", result)
        self.assertEqual(result["alternate_collection"], "SKIPPED_ORIGINAL_FINDING")
        self.assertEqual(result["findings"], [{
            "scope": "design", "category": "nonzero_timing_errors_or_score",
            "timing_errors": 134, "timing_score": 54430, "setup_score": 54430, "hold_score": 0}])
        self.assertFalse(self.analysis.exists())
        self.assertEqual(self.calls, [])

    def test_reference_rejects_wrong_artifacts_links_and_incomplete_analysis(self):
        self.assertEqual(self.result(self.selector(hashes=dict(self.expected,
            **{"design.twr": "0"*64})))["error"], "ISE_REFERENCE_METADATA_MISMATCH")
        self.assertEqual(self.result(self.selector(hashes=dict(self.expected,
            **{"design.ncd": "0"*64})))["error"], "ISE_REFERENCE_EVIDENCE_INVALID")
        route = self.original/"design.ncd"
        route.rename(self.root/"route")
        route.symlink_to(self.root/"route")
        self.assertEqual(self.result()["error"], "ISE_REFERENCE_EVIDENCE_INVALID")
        route.unlink()
        (self.root/"route").rename(route)
        self.analysis.mkdir()
        self.assertEqual(self.result()["error"], "ISE_REFERENCE_EVIDENCE_INVALID")
        self.assertEqual(self.calls, [])

    def test_selector_and_response_fail_closed(self):
        for selector in ("design.twr:reference:001:"+":".join(self.expected.values()),
                         "design.twr:reference:000:../../private", "design.ncd", "design.twr:identity:extra"):
            with self.subTest(selector=selector), self.assertRaises(ValueError):
                ise_proxy.validate_tool({"tool": "build_result", "arguments": {"ID": JOB, "Artifact": selector}})
        for selector in (ise_proxy.ROUTED_IDENTITY, self.selector()):
            self.assertEqual(ise_proxy.validate_tool({"tool":"build_result",
                "arguments":{"ID":JOB,"Artifact":selector}})[1]["artifact"], selector)
        malformed = lambda *_: {"ok": True, "stdout": json.dumps({
            "ok": True, "data": {"original_sha256": self.expected, "status": "REFERENCE_CHECK_PASS"}})}
        self.assertEqual(self.result(command=malformed)["error"], "ISE_REFERENCE_RESPONSE_INVALID")
        self.assertEqual(ise_proxy.reference_finding({"view":"design",
            "reason":"missing constraint: /private/SUPER_SECRET"}), {
            "scope":"design","category":"coverage_missing"})
        self.assertEqual(self.calls, [])


if __name__=="__main__":
    unittest.main()
