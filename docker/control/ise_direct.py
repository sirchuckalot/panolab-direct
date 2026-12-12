"""Manager-side projections over the fixed native worker and development MCP endpoints."""
import base64
from functools import partial
import http.client
import json
import os
import re
import socket
import stat
import sys
import time

# The installed helpers share this trusted directory. Python runs with -I.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ise_proxy
import ise_staging

ISE_SOCKET = "/run/panolab-ise-mcp/ise.sock"
DEV_SOCKET = "/run/panolab-dev-mcp/dev.sock"
ISE_HOST = "panolab-direct-ise14-worker-1"


class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path, timeout):
        super().__init__("localhost", timeout=timeout)
        self.path = path

    def connect(self):
        directory = os.lstat(os.path.dirname(self.path))
        entry = os.lstat(self.path)
        if (directory.st_uid != os.geteuid() or entry.st_uid != os.geteuid()
                or directory.st_mode != stat.S_IFDIR | 0o700
                or entry.st_mode != stat.S_IFSOCK | 0o600):
            raise ValueError("UNSAFE_NATIVE_SOCKET")
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def call(connection, tool, args, limit, token=""):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "MCP-Protocol-Version": "2025-06-18"}
    if token:
        headers["Authorization"] = "Bearer " + token
    try:
        connection.request("POST", "/mcp", json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        }), headers)
        response = connection.getresponse()
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            return ise_proxy.fail("NATIVE_MCP_UNAVAILABLE")
        raw = response.read(limit + 1)
        if len(raw) > limit:
            return ise_proxy.fail("ISE_RPC_RESPONSE_TOO_LARGE")
        reply = json.loads(raw, object_pairs_hook=ise_proxy.unique_keys)
        if reply.get("jsonrpc") != "2.0" or type(reply.get("id")) != int or reply["id"] != 1:
            return ise_proxy.fail("MALFORMED_RESPONSE")
        result = reply.get("result", {})
        if reply.get("error") or result.get("isError"):
            return ise_proxy.fail(ise_proxy.rejection_category(reply))
        data = result.get("structuredContent")
        if data is None:
            texts = result.get("content", [])
            if len(texts) != 1 or texts[0].get("type") != "text":
                return ise_proxy.fail("MALFORMED_RESPONSE")
            data = json.loads(texts[0]["text"], object_pairs_hook=ise_proxy.unique_keys)
        if not isinstance(data, dict) or result.get("inputRequests") is not None:
            return ise_proxy.fail("MALFORMED_RESPONSE")
        if token and token in raw.decode("utf-8"):
            return ise_proxy.fail("MALFORMED_RESPONSE")
        return {"ok": True, "data": data}
    except TimeoutError:
        return ise_proxy.fail("ISE_RPC_TIMEOUT")
    except (OSError, http.client.HTTPException):
        return ise_proxy.fail("NATIVE_MCP_UNAVAILABLE")
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        return ise_proxy.fail("MALFORMED_RESPONSE")
    finally:
        connection.close()


def worker_rpc(transport, token, name, args, deadline):
    timeout = min(20, deadline - time.monotonic())
    if timeout <= 0:
        return ise_proxy.fail("ISE_RPC_DEADLINE")
    if transport == "unix" and not token:
        connection = UnixHTTP(ISE_SOCKET, timeout)
    elif transport == "http" and token:
        connection = http.client.HTTPConnection(ISE_HOST, 8765, timeout=timeout)
    else:
        return ise_proxy.fail("NATIVE_ISE_NOT_CONFIGURED")
    large = ise_proxy.is_large_page(name, args)
    reply = call(connection, name, args, 147456 if large else 524288, token)
    if not reply["ok"]:
        return reply
    data = reply["data"]
    if name in ("build_status", "build_cancel") and (
            not ise_proxy.valid_job_result(data) or data["job_id"] != args["job_id"]):
        return ise_proxy.fail("INVALID_WORKER_RESULT")
    if name == "build_start" and data.get("state") != "running":
        return ise_proxy.fail("INVALID_WORKER_RESULT")
    if name == "toolchain_info" and (data.get("vendor") != "Xilinx" or
            data.get("toolchain_version") != "ISE 14.7" or data.get("programming_supported") is not False):
        return ise_proxy.fail("INVALID_WORKER_RESULT")
    if name == "build_result":
        tail = data.pop("log_tail", "")
        if not isinstance(tail, str) or (large and tail):
            return ise_proxy.fail("MALFORMED_RESPONSE")
        data["log_categories"] = [category for word, category in ise_proxy.LOG_MARKERS
                                  if word in tail.lower()]
    limit = ise_proxy.MAX_LOG_RPC_OUTPUT if large else ise_proxy.MAX_RPC_OUTPUT
    if len(json.dumps(reply)) + 1 >= limit:
        return ise_proxy.fail("ISE_RPC_RESPONSE_TOO_LARGE")
    return reply


def export(job, artifact, data, deadline):
    timeout = min(30, deadline - time.monotonic())
    if timeout <= 0:
        return ise_proxy.fail("ISE_RPC_DEADLINE")
    reply = call(UnixHTTP(DEV_SOCKET, timeout), "dev_receive_bitstream",
                 {"job_id": job, "sha256": artifact["sha256"], "bytes": artifact["bytes"],
                  "data": base64.b64encode(data).decode("ascii")}, 4096)
    result = reply.get("data", {})
    if not reply["ok"] or type(result.get("already_present")) != bool:
        return ise_proxy.fail("ISE_EXPORT_DESTINATION_REJECTED")
    return {"ok": True, "tool": "build_result", "job_id": job, "state": "succeeded",
            "exit_code": 0, "artifact": artifact, "path": "build/ise-artifacts/" + job + ".bit",
            "already_present": result["already_present"]}


def dispatch(request):
    if request.get("action") == "ise_stage":
        project = request.get("project")
        if not isinstance(project, str) or not ise_staging.PROJECT.fullmatch(project):
            return ise_proxy.fail("INVALID_PROJECT_ID")
        return ise_staging.publish("/repo/build", "/ise-projects", project)
    if request.get("action") == "ise_e2e_read":
        import ise_history
        try:
            return ise_history.read_result(request.get("operation"), request.get("id"))
        except ise_history.AcceptanceError:
            return ise_proxy.fail("CORRUPT_RUN_RECORD")
    if request.get("action") != "ise_rpc":
        return ise_proxy.fail("INVALID_ISE_ACTION")
    rpc = partial(worker_rpc, request["transport"], request["token"])
    name, args = ise_proxy.validate_tool(request)
    deadline = time.monotonic() + ise_proxy.REQUEST_SECONDS
    if name == "diagnose":
        reply = rpc("toolchain_info", {}, deadline)
        if not reply["ok"]:
            return reply
        return ise_proxy.diagnostic_result(reply["data"].get("worker_diagnostics"))
    return ise_proxy.project_result(name, args, rpc, deadline, export)


if __name__ == "__main__":
    try:
        reply = dispatch(json.loads(sys.stdin.buffer.read(65537)))
    except ValueError as exc:
        message = str(exc)
        reply = ise_proxy.fail(message if re.fullmatch("[A-Z_0-9]{1,64}", message)
                               else "ISE_NATIVE_REQUEST_INVALID")
    except (OSError, TypeError, KeyError):
        reply = ise_proxy.fail("ISE_NATIVE_OPERATION_FAILED")
    print(json.dumps(reply, allow_nan=False))
