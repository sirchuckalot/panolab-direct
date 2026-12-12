"""Synthetic native MCP transport and retained ISE projections."""
import base64
from contextlib import contextmanager
from hashlib import sha256
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
from socketserver import UnixStreamServer
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import Mock, patch

import ise_direct
import ise_staging
from test_ise_proxy import JOB, REPORT


@contextmanager
def endpoint(respond):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            assert self.path == "/mcp" and "Authorization" not in self.headers
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert request["method"] == "tools/call"
            args = request["params"]
            raw = respond(args["name"], args["arguments"])
            if not isinstance(raw, bytes):
                raw = json.dumps({"jsonrpc": "2.0", "id": 1,
                                  "result": {"structuredContent": raw}}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, *_):
            pass

    with TemporaryDirectory() as directory:
        path = str(Path(directory) / "mcp.sock")
        with UnixStreamServer(path, Handler) as server:
            os.chmod(path, 0o600)
            thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
            thread.start()
            try:
                yield path
            finally:
                server.shutdown()
                thread.join()


class NativeISE(unittest.TestCase):
    def test_native_metadata_timing_log_pages_and_export(self):
        bit = b"synthetic bitstream" * 4096
        report = b"  Number of Slice Registers: 2,900 out of 184,304 1%\n" + (b" " * 99 + b"\n") * 550
        files = {"design.twr": REPORT, "design.bit": bit, "map.log": report}
        identity = {"job_id": JOB, "state": "succeeded", "exit_code": 0,
                    "project": "fixture", "profile": "ise14-implementation"}
        artifacts = [{"name": name, "bytes": len(data), "sha256": sha256(data).hexdigest()}
                     for name, data in files.items()]
        pages = []
        corrupt = False

        def respond(tool, args):
            self.assertEqual(tool, "build_result")
            self.assertEqual(args["job_id"], JOB)
            if not args.get("artifact"):
                return dict(identity, artifacts=artifacts, log_tail="ERROR: /synthetic/private-path")
            name, offset = args["artifact"], args["offset"]
            pages.append((name, offset))
            size = 8192 if name == "design.twr" else 49152
            fragment = files[name][offset:offset + size]
            end = offset + len(fragment)
            if corrupt and name == "design.bit":
                fragment = b"x" * len(fragment)
            return dict(identity, artifacts=[], chunk_offset=offset, next_offset=end,
                        chunk_eof=end == len(files[name]), chunk_base64=base64.b64encode(fragment).decode())

        received = []

        def receive(tool, args):
            self.assertEqual(tool, "dev_receive_bitstream")
            self.assertEqual(args["job_id"], JOB)
            self.assertEqual(args["sha256"], sha256(bit).hexdigest())
            self.assertEqual(args["bytes"], len(bit))
            self.assertEqual(base64.b64decode(args["data"], validate=True), bit)
            received.append(args["job_id"])
            return {"ok": True, "already_present": False}

        with endpoint(respond) as ise, endpoint(receive) as dev, patch.multiple(
                ise_direct, ISE_SOCKET=ise, DEV_SOCKET=dev):
            def result(selector):
                return ise_direct.dispatch({"action": "ise_rpc", "transport": "unix", "token": "",
                                            "tool": "build_result",
                                            "arguments": {"ID": JOB, "Artifact": selector}})

            metadata = result("")
            self.assertEqual(metadata["artifacts"], artifacts)
            self.assertNotIn("private-path", json.dumps(metadata))
            timing = result("design.twr")
            self.assertTrue(timing["ok"], timing)
            self.assertIn(("map.log", 49152), pages)
            paths = result("design.twr:paths:0")
            self.assertTrue(paths["ok"], paths)
            exported = result("design.bit:export")
            self.assertEqual(exported["path"], "build/ise-artifacts/" + JOB + ".bit")
            self.assertNotIn("chunk_base64", exported)
            corrupt = True
            self.assertEqual(result("design.bit:export")["error"], "ISE_TIMING_ARTIFACT_INTEGRITY_FAILED")
        self.assertEqual(received, [JOB])

    def test_diagnose_and_unsafe_or_oversized_mcp(self):
        mapping = {"project_directory": True, "project_manifest_readable": True,
                   "project_verilog_readable": True, "project_constraints_readable": True,
                   "results_directory": True, "results_writable": True,
                   "ise_settings_readable": False, "license_file_readable": False}
        raw = None

        def respond(tool, args):
            self.assertEqual((tool, args), ("toolchain_info", {}))
            if raw is not None:
                return raw
            return {"vendor": "Xilinx", "toolchain_version": "ISE 14.7",
                    "programming_supported": False, "worker_diagnostics": mapping}

        request = {"action": "ise_rpc", "transport": "unix", "token": "", "tool": "diagnose"}
        with endpoint(respond) as path, patch.object(ise_direct, "ISE_SOCKET", path):
            self.assertEqual(ise_direct.dispatch(request), dict(mapping, ok=True, tool="diagnose"))
            raw = b"x" * 524289
            self.assertEqual(ise_direct.dispatch(request)["error"], "ISE_RPC_RESPONSE_TOO_LARGE")
            raw = b'{"jsonrpc":"2.0","id":1,"id":1}'
            self.assertEqual(ise_direct.dispatch(request)["error"], "MALFORMED_RESPONSE")
            os.chmod(path, 0o666)
            self.assertFalse(ise_direct.dispatch(request)["ok"])

    def test_native_compatibility_rejects_unsafe_requests_and_filters_worker_errors(self):
        request = {"action": "ise_rpc", "transport": "unix", "token": "",
                   "tool": "build_start",
                   "arguments": {"Profile": "ise14-implementation", "Project": "fixture"}}
        with patch.object(ise_direct, "worker_rpc") as dial:
            for bad in (dict(request, tool="exec"),
                        dict(request, arguments=dict(request["arguments"], Project="../fixture"))):
                with self.assertRaises(ValueError):
                    ise_direct.dispatch(bad)
            dial.assert_not_called()

        def reject(tool, args):
            self.assertEqual(tool, "build_start")
            self.assertEqual(args["project"], "fixture")
            return json.dumps({"jsonrpc": "2.0", "id": 1, "result": {
                "isError": True, "content": [{"type": "text", "text": "permission denied: /private/file"}],
            }}).encode()

        with endpoint(reject) as path, patch.object(ise_direct, "ISE_SOCKET", path):
            self.assertEqual(ise_direct.dispatch(request), {"ok": False, "error": "FILE_PERMISSION"})

    def test_tcp_uses_fixed_worker_and_existing_mcp_headers(self):
        token = "synthetic-test-token"
        response = Mock(status=200)
        response.headers.get_content_type.return_value = "application/json"
        data = {"job_id": JOB, "state": "succeeded", "exit_code": 0}
        response.read.return_value = json.dumps({
            "jsonrpc": "2.0", "id": 1, "result": {"structuredContent": data},
        }).encode()
        connection = Mock()
        connection.getresponse.return_value = response
        with patch.object(ise_direct.http.client, "HTTPConnection", return_value=connection) as dial:
            result = ise_direct.dispatch({"action": "ise_rpc", "transport": "http", "token": token,
                                          "tool": "build_status", "arguments": {"ID": JOB}})
        self.assertEqual(result, dict(data, ok=True, tool="build_status"))
        self.assertEqual(dial.call_args.args, ("panolab-direct-ise14-worker-1", 8765))
        method, path, payload, headers = connection.request.call_args.args
        self.assertEqual((method, path), ("POST", "/mcp"))
        self.assertEqual(json.loads(payload)["params"],
                         {"name": "build_status", "arguments": {"job_id": JOB}})
        self.assertEqual(headers["Authorization"], "Bearer " + token)
        self.assertEqual(headers["MCP-Protocol-Version"], "2025-06-18")
        connection.close.assert_called_once()

    def test_native_staging_uses_fixed_binds_and_immutable_publication(self):
        publish = ise_staging.publish
        with TemporaryDirectory() as temp:
            workspace = Path(temp) / "build"
            target = Path(temp) / "projects"
            target.mkdir()
            project = workspace / "ise-staging" / "fixture"
            project.mkdir(parents=True)
            (project / "build.json").write_text(json.dumps({
                "top": "demo", "part": "xc6slx150-fgg484-2", "verilog": ["design.v"], "ucf": "design.ucf"}))
            (project / "design.v").write_text("module demo(); endmodule\n")
            (project / "design.ucf").write_text('NET "clk" LOC = "Y13";\n')
            request = {"action": "ise_stage", "project": "fixture"}
            with patch.object(ise_staging, "publish", side_effect=lambda _, __, name: publish(
                    workspace, target, name)) as staging:
                first = ise_direct.dispatch(request)
                staging.assert_called_once_with("/repo/build", "/ise-projects", "fixture")
                self.assertTrue(first["ok"])
                self.assertEqual(first["project"], "fixture-" + first["sha256"][:12])
                self.assertTrue(ise_direct.dispatch(request)["already_staged"])
                self.assertEqual(ise_direct.dispatch(dict(request, project="../fixture"))["error"],
                                 "INVALID_PROJECT_ID")
                (project / "design.v").write_bytes(b"x" * (8 * 1024 * 1024 + 1))
                with self.assertRaises(ValueError):
                    ise_direct.dispatch(request)
