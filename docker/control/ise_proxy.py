#!/usr/bin/env python3
"""Bounded ISE worker requests, evidence projection and bitstream receipt."""
import base64
from decimal import Decimal
import hashlib
import json
import re
import time

TOOLS={"toolchain_info", "build_start", "build_status", "build_result", "build_cancel", "diagnose"}
NAME=re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
JOB=re.compile(r"^[0-9]{10,25}$")
ARTIFACTS={"xst.log","ngdbuild.log","map.log","par.log","trce.log","bitgen.log","design.bit","design.twr"}
IMPLEMENTATION_PROFILES = (
    "ise14-implementation",
    "ise14-implementation-litex",
    "ise14-implementation-litex-t2",
    "ise14-implementation-litex-t3",
    "ise14-implementation-litex-t4",
)
TIMING_ARTIFACT = "design.twr"
EXPORT_SELECTOR = "design.bit:export"
MAX_BITSTREAM = 8 * 1024 * 1024
PATH_SELECTOR = re.compile(r"design\.twr:paths:(0|[1-9][0-9]{0,3})")
PATH_PAGE_SIZE = 16
CHUNK_BYTES = 8192
LOG_PAGE_BYTES = 49152
MAX_REPORT = 1024 * 1024
STAGES = ("xst", "ngdbuild", "map", "par", "trce", "bitgen")
LOG_ARTIFACTS = {stage + ".log" for stage in STAGES}
MAX_REPORT_BYTES = 4 * MAX_REPORT
MAX_REPORT_PAGES = 192
MAX_EVIDENCE = 24000
MAX_RPC_OUTPUT = 24000
MAX_LOG_RPC_OUTPUT = 73728
REQUEST_SECONDS = 110
STATES = {"running", "succeeded", "failed", "cancelled", "interrupted"}
DIGEST = re.compile(r"[a-f0-9]{64}")
LOG_MARKERS = (
    ("error:", "ERROR"), ("warning:", "WARNING"), ("license", "LICENSE_MENTION"),
    ("permission denied", "FILE_PERMISSION"), ("not found", "FILE_NOT_FOUND"),
    ("constraint", "CONSTRAINT"), ("timing", "TIMING"),
    ("placed", "PLACEMENT"), ("route", "ROUTING"),
)


def is_log_page(name, args):
    return (name == "build_result" and isinstance(args, dict) and
            set(args) == {"job_id", "artifact", "offset"} and
            isinstance(args["job_id"], str) and JOB.fullmatch(args["job_id"]) is not None and
            isinstance(args["artifact"], str) and args["artifact"] in LOG_ARTIFACTS and
            type(args["offset"]) == int and 0 <= args["offset"] < MAX_REPORT and
            args["offset"] % LOG_PAGE_BYTES == 0)


def is_binary_page(name, args):
    return (name == "build_result" and isinstance(args, dict) and
            set(args) == {"job_id", "artifact", "offset"} and
            isinstance(args["job_id"], str) and JOB.fullmatch(args["job_id"]) is not None and
            args["artifact"] == "design.bit" and type(args["offset"]) == int and
            0 <= args["offset"] < MAX_BITSTREAM and args["offset"] % LOG_PAGE_BYTES == 0)


def is_large_page(name, args):
    return is_log_page(name, args) or is_binary_page(name, args)


def rejection_category(res):
  details=[]
  error=res.get("error",{})
  if isinstance(error,dict): details.append(str(error.get("message","")))
  result=res.get("result",{})
  if isinstance(result,dict):
   for item in result.get("content",[]):
    if isinstance(item,dict) and item.get("type")=="text":
     details.append(str(item.get("text","")))
  msg=" ".join(details).lower()
  categories=(("permission denied","FILE_PERMISSION"),("operation not permitted","CAPABILITY_DENIED"),
   ("read-only file system","READ_ONLY_PATH"),("no such file or directory","MISSING_FILE"),
   ("missing project manifest","MISSING_MANIFEST"),("project path must be a real directory","PROJECT_DIR"),
   ("invalid project","INVALID_PROJECT"),("invalid top, part or source count","INVALID_MANIFEST"),
   ("invalid verilog source filename","INVALID_SOURCE"),("project file must be regular","INVALID_SOURCE"),
   ("worker busy","BUSY"),("unsupported build profile","BAD_PROFILE"),
   ("license unavailable","LICENSE_UNAVAILABLE"),("license path unset","LICENSE_UNAVAILABLE"),
   ("failed to persist job","PERSIST_FAILED"),("invalid arguments","BAD_ARGS"),
   ("unmarshal","BAD_ARGS"),("unknown tool","UNSUPPORTED_TOOL"),
   ("mkdir","MKDIR_FAILED"),("open ","FILE_OPEN_FAILED"))
  category="WORKER_REJECTED"
  for marker,code in categories:
   if marker in msg: category=code;break
  return category

BITSTREAM_RECEIVER = r"""
import hashlib, os, re, stat, sys, secrets
job, digest, size_text = sys.argv[1:]
if not re.fullmatch(r"[0-9]{10,25}", job) or not re.fullmatch(r"[a-f0-9]{64}", digest):
    raise ValueError("invalid artifact identity")
size = int(size_text)
if not 0 < size <= 8 * 1024 * 1024:
    raise ValueError("invalid artifact size")
data = sys.stdin.buffer.read(size+1)
if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
    raise ValueError("artifact integrity failed")
directory = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
root = os.open("/repo", directory)
try:
    build = os.open("build", directory, dir_fd=root)
    try:
        try:
            os.mkdir("ise-artifacts", 0o700, dir_fd=build)
        except FileExistsError:
            pass
        dest = os.open("ise-artifacts", directory, dir_fd=build)
        try:
            name = job + ".bit"
            try:
                fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=dest)
            except FileNotFoundError:
                fd = None
            if fd is not None:
                with os.fdopen(fd, "rb") as f:
                    info = os.fstat(f.fileno())
                    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                            info.st_size != size or info.st_mode & 0o077 or
                            hashlib.sha256(f.read(size+1)).hexdigest() != digest):
                        raise ValueError("existing artifact differs")
                print("ALREADY_PRESENT")
            else:
                tmp = ".export-" + secrets.token_hex(12)
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                             os.O_NOFOLLOW, 0o600, dir_fd=dest)
                try:
                    with os.fdopen(fd, "wb") as f:
                        f.write(data)
                        f.flush()
                        os.fsync(f.fileno())
                    # Atomic publication without replacing an existing file.
                    os.link(tmp, name, src_dir_fd=dest, dst_dir_fd=dest,
                            follow_symlinks=False)
                finally:
                    os.unlink(tmp, dir_fd=dest)
                os.fsync(dest)
                print("EXPORTED")
        finally:
            os.close(dest)
    finally:
        os.close(build)
finally:
    os.close(root)
"""


def fail(category):
    return {"ok":False,"error":str(category)[:80]}

def validate_tool(request):
    name=request.get("tool")
    if name not in TOOLS:
        raise ValueError("ISE_TOOL_OUTSIDE_ALLOWLIST")
    args=request.get("arguments",{})
    if not isinstance(args,dict):
        raise ValueError("INVALID_ARGUMENT_SHAPE")
    if name in ("toolchain_info","diagnose"):
        if args:
            raise ValueError("UNEXPECTED_INFO_ARGS")
        return name,{}
    if name=="build_start":
        profile=args.get("Profile",args.get("profile"))
        project=args.get("Project",args.get("project"))
        if set(args)-{"Profile","Project","profile","project"} or profile!="ise14-implementation" or not isinstance(project,str) or not NAME.fullmatch(project):
            raise ValueError("INVALID_BUILD_REQUEST")
        return name,{"profile":profile,"project":project}
    jobid=args.get("ID",args.get("job_id"))
    if not isinstance(jobid,str) or not JOB.fullmatch(jobid):
        raise ValueError("INVALID_JOB_ID")
    if name in ("build_status","build_cancel"):
        if set(args)-{"ID","job_id"}:
            raise ValueError("UNEXPECTED_JOB_ARGS")
        return name,{"job_id":jobid}
    if name=="build_result":
        if set(args)-{"ID","job_id","Artifact","artifact"}:
            raise ValueError("UNEXPECTED_RESULT_ARGS")
        if {"ID","job_id"} <= args.keys() or {"Artifact","artifact"} <= args.keys():
            raise ValueError("UNEXPECTED_RESULT_ARGS")
        artifact=args.get("Artifact",args.get("artifact",""))
        if not isinstance(artifact, str) or (artifact not in ("", TIMING_ARTIFACT, EXPORT_SELECTOR) and not PATH_SELECTOR.fullmatch(artifact)):
            raise ValueError("INVALID_RESULT_ARGUMENTS")
        return name,{"job_id":jobid,"artifact":artifact}
    raise ValueError("UNKNOWN_TOOL")

def filtered_result(name,data):
    if not isinstance(data,dict):
        return fail("INVALID_WORKER_RESULT")
    if name=="toolchain_info":
        proof = data.get("license_validation_job_id")
        validated = (data.get("license_available") is True and
                     data.get("license_validated") is True and
                     data.get("license_validation_status") == "validated" and
                     isinstance(proof, str) and JOB.fullmatch(proof) is not None)
        available = data.get("license_available") is True
        return {"ok":True,"tool":name,"vendor":str(data.get("vendor",""))[:40],
                "version":str(data.get("toolchain_version",""))[:80],
                "ise_available":data.get("ise_available") is True,
                "license_available":data.get("license_available") is True,
                "license_validated":validated,
                "license_validation_status":("validated" if validated else
                                             "not_yet_validated" if available else "unavailable"),
                **({"license_validation_job_id":proof} if validated else {}),
                "programming_supported":data.get("programming_supported") is True}
    if name=="build_start":
        job=data.get("job_id","")
        if not isinstance(job,str) or not JOB.fullmatch(job):
            return fail("INVALID_NEW_JOB_ID")
        return {"ok":True,"tool":name,"job_id":job,"state":str(data.get("state",""))[:24]}
    if name in ("build_status","build_cancel"):
        return {"ok":True,"tool":name,"job_id":str(data.get("job_id",""))[:32],
                "state":str(data.get("state",""))[:24],"exit_code":data.get("exit_code",-1)}
    # Return only bounded metadata; never return raw vendor logs or bitstream content.
    if not valid_job_result(data):
        return fail("ISE_RESULT_INVALID")
    artifacts = []
    seen = set()
    supplied = data.get("artifacts")
    if not isinstance(supplied, list) or len(supplied) > len(ARTIFACTS):
        return fail("ISE_RESULT_INVALID")
    for artifact in supplied:
        if not isinstance(artifact, dict):
            return fail("ISE_RESULT_INVALID")
        name_value, size, digest = (artifact.get(key) for key in ("name", "bytes", "sha256"))
        if (not isinstance(name_value, str) or name_value not in ARTIFACTS or
                name_value in seen or type(size) != int or size < 0 or
                not isinstance(digest, str) or not DIGEST.fullmatch(digest)):
            return fail("ISE_RESULT_INVALID")
        seen.add(name_value)
        artifacts.append({"name": name_value, "bytes": size, "sha256": digest})
    categories = data.get("log_categories")
    if categories is None:
        # Allow metadata from an older worker response during rolling updates.
        tail = str(data.get("log_tail", "")).lower()
        categories = [category for word, category in LOG_MARKERS if word in tail]
    if not isinstance(categories, list):
        return fail("ISE_RESULT_INVALID")
    return {"ok":True,"tool":name,"job_id":data["job_id"],"state":data["state"],
            "exit_code":data["exit_code"],"artifacts":artifacts,
            "logs_truncated":bool(data.get("logs_truncated",False)),
            "log_categories":[category for _, category in LOG_MARKERS if category in categories]}


def valid_job_result(data):
    return (isinstance(data.get("job_id"), str) and JOB.fullmatch(data["job_id"]) and
            isinstance(data.get("state"), str) and data["state"] in STATES and
            type(data.get("exit_code")) == int and -1 <= data["exit_code"] < 2**31 and
            (data["state"] != "succeeded" or data["exit_code"] == 0))


def report_page_size(artifact):
    return CHUNK_BYTES if artifact == TIMING_ARTIFACT else LOG_PAGE_BYTES


def timing_result(metadata, identity, rpc, deadline):
    if (not isinstance(identity.get("project"), str) or not NAME.fullmatch(identity["project"]) or
            identity.get("profile") not in IMPLEMENTATION_PROFILES):
        return fail("ISE_RESULT_INVALID")
    if metadata["state"] == "running":
        return fail("ISE_TIMING_JOB_NOT_COMPLETE")
    artifacts = {item["name"]: item for item in metadata["artifacts"]}
    artifact = artifacts.get(TIMING_ARTIFACT)
    if artifact is None:
        return fail("ISE_TIMING_ARTIFACT_MISSING")
    reports = [artifact] + [artifacts[stage + ".log"] for stage in STAGES
                            if stage + ".log" in artifacts]
    if not artifact["bytes"] or any(report["bytes"] > MAX_REPORT for report in reports):
        return fail("ISE_TIMING_ARTIFACT_SIZE_INVALID")
    if (sum(report["bytes"] for report in reports) > MAX_REPORT_BYTES or
            sum((report["bytes"] + report_page_size(report["name"]) - 1) //
                report_page_size(report["name"]) for report in reports) > MAX_REPORT_PAGES):
        return fail("ISE_REPORT_BUDGET_EXCEEDED")
    content = verified_report(artifact, metadata, identity, rpc, deadline)
    if isinstance(content, dict):
        return content
    try:
        evidence = parse_timing_report(content)
    except ValueError:
        return fail("ISE_TIMING_REPORT_UNRECOGNIZED")
    answer = dict(metadata, timing={"artifact": artifact, "schema_version": 1, **evidence})
    resources = {}
    stages = dict.fromkeys(STAGES)
    for stage in STAGES:
        report = artifacts.get(stage + ".log")
        if report is None:
            continue
        content = verified_report(report, metadata, identity, rpc, deadline)
        if isinstance(content, dict):
            return content
        try:
            facts = parse_implementation_report(content, stage)
        except ValueError:
            return fail("ISE_UTILIZATION_REPORT_UNRECOGNIZED")
        if stage in ("map", "par"):
            resources[stage] = {"artifact": report, "utilization": facts.pop("utilization"),
                                "warning_count": facts["observed_counts"]["warning"]}
        stages[stage] = {"artifact": report, **facts}
    answer["implementation_resources"] = resources
    answer["implementation_stages"] = stages
    answer["implementation_evidence_status"] = (
        "complete" if all(stage is not None and stage["artifact"]["bytes"] and
                          not stage["diagnostic_ids_truncated"] for stage in stages.values())
        and all(stage in resources and resources[stage]["utilization"] for stage in ("map", "par"))
        else "incomplete"
    )
    if time.monotonic() >= deadline:
        return fail("ISE_RPC_DEADLINE")
    if len(json.dumps(answer)) > MAX_EVIDENCE:
        for stage in stages.values():
            if stage is None:
                continue
            context = stage["diagnostic_context"]
            if context["samples"]:
                context["sample_truncated_count"] += sum(
                    sample["count"] for group in context["samples"].values() for sample in group
                )
                context["samples"] = {}
                context["status"] = "incomplete"
        if len(json.dumps(answer)) > MAX_EVIDENCE:
            return fail("ISE_TIMING_EVIDENCE_TOO_LARGE")
    return answer


# Only typed TRACE facts from the hash-verified report cross the boundary.
# Endpoint names are logical netlist identifiers, never host paths or raw lines.
HDL_ENDPOINT = re.compile(r"[A-Za-z_$][A-Za-z0-9_$<>\[\].()-]{0,127}(?:/[A-Za-z0-9_$<>\[\].()-]{1,128}){0,15}")
PRIVATE_ENDPOINT = re.compile(r"(?:^|/)(?:private|secrets?|credentials?|licenses?|tokens?|passwords?|home|etc|run|tmp|opt)(?:/|$)|(?:secret|credential|password|bearer|token|license)", re.I)
PATH_ENDPOINT = re.compile(r"(Source|Destination):[ \t]+([^ \t]+)(?:[ \t]+\(([A-Za-z0-9_ -]{1,40})\))?")
PATH_DELAY = re.compile(r"Data Path Delay:[ \t]*" + r"([0-9]{1,9}(?:\.[0-9]{1,9})?)\s*(ns|ps)(?:[ \t]+\(Levels of Logic = ([0-9]{1,4})\))?", re.I)
PATH_CLOCK = re.compile(r"(Source|Destination) Clock:[ \t]+([^ \t]+)(?:[ \t]+(?:rising|falling) at [+-]?[0-9]{1,9}(?:\.[0-9]{1,9})?ns)?", re.I)


def endpoint_name(value):
    if (len(value) <= 256 and HDL_ENDPOINT.fullmatch(value) and
            not PRIVATE_ENDPOINT.search(value) and ".." not in value):
        return value
    return None


def parse_failing_paths(content):
    """Return reported negative data-path samples, not all failing endpoints.

    TRACE verbosity may omit paths. Missing or withheld details remain explicit.
    """
    summary = parse_timing_report(content)
    index = 0
    current = None
    records = []
    incomplete = 0

    def finish():
        nonlocal current, incomplete
        if current is not None:
            if not current.get("source") or not current.get("destination"):
                incomplete += 1
            records.append(current)
        current = None

    for raw in content.decode("utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line.lower().startswith("timing constraint:"):
            finish()
            index += 1
            continue
        if re.fullmatch(r"(?:Timing\s+)?Summary(?:\s+of\s+Timing\s+Analysis)?\s*[:.]*", line, re.I) or line.lower() == "data sheet report:":
            finish()
            index = 0
            continue
        if line.startswith("Slack"):
            finish()
            if not index:
                continue
            typed = SLACK.match(line)
            plain = UNTYPED_SLACK.fullmatch(line) if len(line) <= 160 else None
            if typed:
                value, kind = ns(*typed.groups()[1:]), typed[1].lower()
            elif plain and SLACK_FORM_KEYS.get(plain[3]) == "worst_reported_data_path_slack_ns":
                value, kind = ns(plain[1], plain[2]), "data_path"
            else:
                continue
            if value < 0:
                current = {"constraint_index": index, "slack_ns": format(value, "f"),
                           "kind": kind}
            continue
        if current is None:
            continue
        match = PATH_ENDPOINT.fullmatch(line)
        if match:
            name = endpoint_name(match[2])
            key = match[1].lower()
            if key in current:
                raise ValueError("duplicate path endpoint")
            current[key] = name
            # Primitive labels are a fixed enumeration, not free-form report text.
            if name is not None and match[3] in ("FF", "RAM", "ROM", "PAD", "LATCH", "LUT", "DSP", "IOB"):
                current[key + "_type"] = match[3]
        elif match := PATH_DELAY.fullmatch(line):
            record_fact(current, "data_path_delay_ns", format(ns(match[1], match[2]), "f"))
            if match[3] is not None:
                record_fact(current, "logic_levels", int(match[3]))
        elif match := PATH_CLOCK.fullmatch(line):
            record_fact(current, match[1].lower() + "_clock", endpoint_name(match[2]))
    finish()
    return summary, records, incomplete


def timing_paths_result(metadata, identity, rpc, deadline, page):
    if (not isinstance(identity.get("project"), str) or not NAME.fullmatch(identity["project"]) or
            identity.get("profile") not in IMPLEMENTATION_PROFILES):
        return fail("ISE_RESULT_INVALID")
    if metadata["state"] == "running":
        return fail("ISE_TIMING_JOB_NOT_COMPLETE")
    artifact = next((a for a in metadata["artifacts"] if a["name"] == TIMING_ARTIFACT), None)
    if artifact is None:
        return fail("ISE_TIMING_ARTIFACT_MISSING")
    if not 0 < artifact["bytes"] <= MAX_REPORT:
        return fail("ISE_TIMING_ARTIFACT_SIZE_INVALID")
    content = verified_report(artifact, metadata, identity, rpc, deadline)
    if isinstance(content, dict):
        return content
    try:
        summary, records, incomplete = parse_failing_paths(content)
    except ValueError:
        return fail("ISE_TIMING_REPORT_UNRECOGNIZED")
    start = page * PATH_PAGE_SIZE
    if page and start >= len(records):
        return fail("ISE_TIMING_PATH_PAGE_OUT_OF_RANGE")
    answer = {"ok": True, "tool": "build_result", "job_id": metadata["job_id"],
              "state": metadata["state"], "artifact": artifact, "schema_version": 1,
              "reported_timing_errors": summary["overall"]["timing_errors"],
              "reported_path_samples": len(records), "incomplete_path_samples": incomplete,
              "coverage": "reported_samples_only",
              "page": page, "next_page": page + 1 if start + PATH_PAGE_SIZE < len(records) else None,
              "paths": records[start:start + PATH_PAGE_SIZE]}
    if time.monotonic() >= deadline:
        return fail("ISE_RPC_DEADLINE")
    if len(json.dumps(answer)) > MAX_EVIDENCE:
        return fail("ISE_TIMING_EVIDENCE_TOO_LARGE")
    return answer


PAGE_FIELDS = {
    "job_id", "state", "exit_code", "project", "profile", "artifacts",
    "chunk_offset", "next_offset", "chunk_eof", "chunk_base64",
    "logs_truncated", "log_categories",
}


def verified_report(artifact, metadata, identity, rpc, deadline):
    size = artifact["bytes"]
    content = bytearray()
    args = {"job_id": metadata["job_id"], "artifact": artifact["name"]}
    page_size = report_page_size(artifact["name"])
    for offset in range(0, size, page_size):
        reply = rpc("build_result", dict(args, offset=offset), deadline)
        if not reply["ok"]:
            return reply
        page = reply["data"]
        end = min(offset + page_size, size)
        # Go omits the first zero offset and false EOF. The worker does not
        # echo the name. Each correlated request pins it, and the final digest
        # binds all returned bytes to that exact named metadata entry.
        start = page.get("chunk_offset", 0)
        next_offset = page.get("next_offset")
        eof = page.get("chunk_eof", False)
        encoded = page.get("chunk_base64")
        if (page.keys() - PAGE_FIELDS or page.get("logs_truncated", False) is not False or
                page.get("log_categories") != [] or not valid_job_result(page) or
                any(page.get(key) != identity.get(key)
                    for key in ("job_id", "state", "exit_code", "project", "profile")) or
                page.get("artifacts") != [] or
                type(start) != int or start != offset or
                type(next_offset) != int or next_offset != end or
                type(eof) != bool or eof != (end == size) or
                not isinstance(encoded, str) or len(encoded) != 4 * ((end - offset + 2) // 3)):
            return fail("ISE_TIMING_CHUNK_INVALID")
        try:
            decoded = base64.b64decode(encoded, validate=True)
        except ValueError:
            return fail("ISE_TIMING_CHUNK_INVALID")
        if len(decoded) != end - offset or base64.b64encode(decoded).decode("ascii") != encoded:
            return fail("ISE_TIMING_CHUNK_INVALID")
        content.extend(decoded)
    if len(content) != size or hashlib.sha256(content).hexdigest() != artifact["sha256"]:
        return fail("ISE_TIMING_ARTIFACT_INTEGRITY_FAILED")
    return content


def export_bitstream(metadata, identity, rpc, deadline, publish):
    """Use the same authenticated worker MCP paging as report retrieval."""
    if (metadata["state"] != "succeeded" or metadata["exit_code"] != 0 or
            identity.get("profile") not in IMPLEMENTATION_PROFILES or
            not isinstance(identity.get("project"), str) or
            not NAME.fullmatch(identity["project"])):
        return fail("ISE_EXPORT_JOB_NOT_ADMITTED")
    artifact = next((a for a in metadata["artifacts"] if a["name"] == "design.bit"), None)
    if artifact is None or not 0 < artifact["bytes"] <= MAX_BITSTREAM:
        return fail("ISE_EXPORT_ARTIFACT_SIZE_INVALID")
    content = verified_report(artifact, metadata, identity, rpc, deadline)
    if isinstance(content, dict):
        return content
    if time.monotonic() >= deadline:
        return fail("ISE_RPC_DEADLINE")
    return publish(metadata["job_id"], artifact, bytes(content), deadline)


RESOURCE_NAMES = {
    "Slice Registers": "slice_registers",
    "Slice LUTs": "slice_luts",
    "LUT Flip Flop pairs used": "lut_flip_flop_pairs",
    "BUFG/BUFGMUXs": "bufg_bufgmux",
    "DSP48A1s": "dsp48a1",
    "RAMB16BWERs": "ramb16bwer",
    "RAMB8BWERs": "ramb8bwer",
    "Occupied Slices": "occupied_slices",
    "bonded IOBs": "bonded_iobs",
    "DCM/DCM_CLKGENs": "dcm_dcm_clkgen",
    "PLLs": "plls",
    "BUFIO2/BUFIO2_2CLKs": "bufio2",
    "BUFPLL/BUFPLL_MCBs": "bufpll",
    "BSCANs": "bscan",
    "ICAPs": "icap",
    "MCBs": "mcb",
    "IODELAY2s": "iodelay2",
    "OSERDES2s": "oserdes2",
    "ISERDES2s": "iserdes2",
}
RESOURCE_COUNT = r"(?:[0-9]{1,10}|[0-9]{1,3}(?:,[0-9]{3}){1,3})"
RESOURCE_ROW = re.compile(
    rf"({RESOURCE_COUNT})(?:[ 	]+out of[ 	]+({RESOURCE_COUNT})[ 	]+([0-9]{{1,3}})%)?"
)


DIAGNOSTIC = re.compile(
    r"^(WARNING|ERROR):[ \t]*(?:(HDLCompiler|Xst|NgdBuild|Map|Par|Route|Place|Timing|"
    r"PhysDesignRules|Bitgen|ConstraintSystem):([0-9]{1,6})(?=[ \t:-]|$))?"
)
DIAGNOSTIC_TOTAL = re.compile(
    r"Number of (errors|warnings)[ \t]*:[ \t]*([0-9]{1,10})[ \t]+"
    r"\([ \t]*([0-9]{1,10}) filtered\)"
)
SECURITY_NOTICE = re.compile(
    r"WARNING:Security:(?=([0-9]{2}))(?:42[ \t]+- Your software subscription period has lapsed\."
    r"|43[ \t]+- No license file was found in the standard Xilinx license\b"
    r"|44[ \t]+- Since no license file was found,)"
)
XST_PROPERTY_NOTICE = re.compile(
    r'WARNING:Xst - Value "[^"\r\n]*" of property "[^"\r\n]*" is not applicable\. '
    r'List of valid values is "[^"\r\n]*"'
)
ROUTING_PHASE = re.compile(r"Phase[ \t]+([0-9]{1,3})[ \t]*:[ \t]*([0-9]{1,10}) unrouted;.*")
MAX_DIAGNOSTIC_IDS = 32



# Match the verified first-line forms only. Captures other than the
# explicit numeric sample fields are never copied into the response.
OBJECT = r'[^ \t\r\n]{1,256}'
SOURCE_LINE = r'"[^"\r\n]{1,512}" Line [0-9]{1,7}: '
TIMING_PATH = r'Timing constraint PATH "[^"\r\n]{1,256}"'
FF_CONSTANT = r' has a constant value of [01] in block ' + OBJECT + r'\. This FF/Latch will be trimmed during the optimization process\.'
DIAGNOSTIC_FORMS = {
    "xst": {
        ("HDLCompiler", "1016"): ("hdl_port_unconnected", SOURCE_LINE + r'Port CLKFBDCM is not connected to this instance'),
        ("HDLCompiler", "1127"): ("hdl_unused_assignment", SOURCE_LINE + rf'Assignment to {OBJECT} ignored, since the identifier is never used'),
        ("HDLCompiler", "413"): ("hdl_width_truncation", SOURCE_LINE + r'Result of (?P<expression_bits>[0-9]{1,7})-bit expression is truncated to fit in (?P<target_bits>[0-9]{1,7})-bit target\.'),
        ("HDLCompiler", "634"): ("hdl_net_undriven", SOURCE_LINE + rf'Net {OBJECT} does not have a driver\.'),
        ("HDLCompiler", "872"): ("hdl_initial_value_used", SOURCE_LINE + rf'Using initial value of {OBJECT} since it is never assigned'),
        ("Xst", "1293"): ("xst_constant_trim", rf'FF/Latch {OBJECT}' + FF_CONSTANT),
        ("Xst", "1426"): ("xst_init_hinders_cleanup", rf'The value init of the FF/Latch {OBJECT} hinder the constant cleaning in the block {OBJECT}\.'),
        ("Xst", "1710"): ("xst_uninitialized_constant_trim", rf'FF/Latch {OBJECT} \(without init value\)' + FF_CONSTANT),
        ("Xst", "1895"): ("xst_dependent_constant_trim", rf'Due to other FF/Latch trimming, FF/Latch {OBJECT} \(without init value\)' + FF_CONSTANT),
        ("Xst", "2404"): ("xst_grouped_uninitialized_constant", rf'FFs/Latches {OBJECT} \(without init value\) have a constant value of 0 in block {OBJECT}\.'),
        ("Xst", "2677"): ("xst_unconnected_sequential_node", rf'Node {OBJECT} of sequential type is unconnected in block {OBJECT}\.'),
        ("Xst", "2848"): ("xst_property_ignored_on_primary_port", r'User-defined property "[^"\r\n]{1,256}"true"[^"\r\n]{1,256}" for signal' + OBJECT + rf' in unit {OBJECT} is ignored: not applicable to primary ports'),
        ("Xst", "2999"): ("xst_unconnected_signal_tied_to_init", r"Signal '[^'\r\n]{1,256}', unconnected in block '[^'\r\n]{1,256}', is tied to its initial value\."),
        ("Xst", "3035"): ("xst_index_range_mismatch", rf'Index value\(s\) does not match array range for signal {OBJECT}, simulation mismatch\.'),
        ("Xst", "647"): ("xst_unused_input", rf'Input {OBJECT} is never used\. This port will be preserved and left unconnected if it belongs to a top-level block or it belongs to a sub-block and the hierarchy of this sub-block is preserved\.'),
        ("Xst", "653"): ("xst_undriven_signal_tied_to_ground", rf'Signal {OBJECT} is used but never assigned\. This sourceless signal will be automatically connected to value GND\.'),
    },
    "map": {
        ("Timing", "3223"): ("timing_path_tig_ignored", TIMING_PATH + r' TIG ignored during timing analysis\.'),
    },
    "par": {
        ("Timing", "3223"): ("timing_path_tig_ignored", TIMING_PATH + r' TIG; ignored during timing analysis\.'),
        ("Par", "283"): ("par_loadless_signal_summary", r'There are (?P<loadless_signals>[0-9]{1,7}) loadless signals in this design\. This design will cause Bitgen to issue DRC warnings\.'),
        ("Par", "288"): ("par_signal_without_load", rf'The signal {OBJECT} has no load\.  PAR will not attempt to route this signal\.'),
    },
    "trce": {
        ("Timing", "3223"): ("timing_path_diagnostic_header", TIMING_PATH),
    },
    "bitgen": {
        ("PhysDesignRules", "1441"): ("drc_pin_configuration_header", r'Issue with pin connections and/or configuration'),
        ("PhysDesignRules", "2410"): ("drc_bram_9k_header", r'This design is using one or more 9K Block RAMs'),
        ("PhysDesignRules", "367"): ("drc_signal_header", rf'The signal {OBJECT} is'),
    },
}
DIAGNOSTIC_FORMS = {
    stage: {key: (name, re.compile(r'[ \t]+-[ \t]+' + pattern))
            for key, (name, pattern) in forms.items()}
    for stage, forms in DIAGNOSTIC_FORMS.items()
}
MAX_CONTEXT_SAMPLES_PER_FORM = 2
MAX_CONTEXT_LINE = 1024


def parse_implementation_report(content, stage):
    if (content and not content.endswith(b"\n")) or b"\0" in content:
        raise ValueError("incomplete stage report")
    utilization = {}
    totals = {}
    counts = dict.fromkeys(("warning", "error"), 0)
    unidentified = counts.copy()
    categories = {}
    identifiers = {}
    identifiers_truncated = False
    context = {}
    context_missing = counts.copy()
    detail_missing = counts.copy()
    samples = {}
    samples_truncated = 0
    verified_forms = DIAGNOSTIC_FORMS.get(stage, {})
    phases = {}
    fully_routed = False
    for line in content.decode("utf-8", errors="replace").split("\n"):
        line = line.strip()
        if match := DIAGNOSTIC.match(line):
            severity, category, code = match.groups()
            severity = severity.lower()
            counts[severity] += 1
            form = None
            if stage in ("map", "par", "bitgen") and (notice := SECURITY_NOTICE.match(line)):
                category, code = "Security", notice[1]
                form = "security_notice_" + code
                detail_missing[severity] += 1
            elif stage == "xst" and XST_PROPERTY_NOTICE.fullmatch(line):
                form = "xst_property_value_not_applicable"
                detail_missing[severity] += 1
            elif (severity == "warning" and len(line) <= MAX_CONTEXT_LINE and
                  (rule := verified_forms.get((category, code))) and
                  (details := rule[1].fullmatch(line, match.end()))):
                form = rule[0]
                if form != "par_loadless_signal_summary":
                    detail_missing[severity] += 1
                if fields := details.groupdict():
                    values = tuple(int(value) for value in fields.values())
                    group = samples.setdefault(form, {})
                    if values in group:
                        group[values]["count"] += 1
                    elif len(group) < MAX_CONTEXT_SAMPLES_PER_FORM:
                        group[values] = {**dict(zip(fields, values)), "count": 1}
                    else:
                        samples_truncated += 1
            if form is None:
                context_missing[severity] += 1
            else:
                context[form] = context.get(form, 0) + 1
            if category is None:
                unidentified[severity] += 1
            else:
                category_key = (severity, category)
                categories[category_key] = categories.get(category_key, 0) + 1
                key = (severity, category, int(code))
                if key in identifiers or len(identifiers) < MAX_DIAGNOSTIC_IDS:
                    identifiers[key] = identifiers.get(key, 0) + 1
                else:
                    identifiers_truncated = True
        if match := DIAGNOSTIC_TOTAL.fullmatch(line):
            severity, total, filtered = match.groups()
            record_fact(totals, severity[:-1], {"total": int(total), "filtered": int(filtered)})
        if stage == "par":
            if match := ROUTING_PHASE.fullmatch(line):
                phase, unrouted = map(int, match.groups())
                record_fact(phases, phase, unrouted)
            if line == "Updating file: design.ncd with current fully routed design.":
                fully_routed = True
        if stage not in ("map", "par"):
            continue
        label, _, value = line.partition(":")
        key = RESOURCE_NAMES.get(label.removeprefix("Number of "))
        if key is None or not label.startswith("Number of "):
            continue
        match = RESOURCE_ROW.fullmatch(value.strip())
        if match is None:
            raise ValueError("invalid utilization row")
        used, total, percent = (int(field.replace(",", "")) if field is not None else None
                                for field in match.groups())
        row = {"used": used}
        if total is not None:
            if not total or used > total or percent > 100:
                raise ValueError("inconsistent utilization row")
            row.update(available=total, percent=percent)
        record_fact(utilization, key, row)
    context_incomplete = (not content or any(context_missing.values()) or
                          any(detail_missing.values()) or samples_truncated or
                          any(totals[key]["total"] != counts[key] for key in totals))
    facts = {
        "observed_counts": counts if content else dict.fromkeys(counts),
        "unidentified_counts": unidentified if content else dict.fromkeys(counts),
        "reported_counts": {severity: totals.get(severity) for severity in counts},
        "diagnostic_categories": [{"severity": severity, "category": category, "count": count}
                                  for (severity, category), count in sorted(categories.items())],
        "diagnostic_ids": [{"severity": severity, "category": category, "id": code, "count": count}
                           for (severity, category, code), count in sorted(identifiers.items())],
        "diagnostic_ids_truncated": identifiers_truncated,
        "diagnostic_context": {
            "status": "incomplete" if context_incomplete else "complete",
            "form_counts": context,
            "missing_counts": context_missing if content else dict.fromkeys(counts),
            "detail_missing_counts": detail_missing if content else dict.fromkeys(counts),
            "samples": {form: list(group.values()) for form, group in samples.items()},
            "sample_truncated_count": samples_truncated if content else None,
        },
    }
    if stage in ("map", "par"):
        facts["utilization"] = utilization
    if stage == "par":
        last_phase = max(phases, default=None)
        unrouted = phases.get(last_phase)
        # The message can describe an intermediate saved design. Require
        # corroborating final-phase evidence before reporting full routing.
        status = ("unrouted" if unrouted else
                  "fully_routed" if unrouted == 0 and fully_routed else "unknown")
        facts["routing"] = {"status": status, "last_reported_phase": last_phase,
                            "last_reported_unrouted": unrouted}
    return facts


# TRACE -v reports contain per-constraint details followed by an overall summary.
COUNT = r"([0-9]{1,10})"
TIME = r"([+-]?[0-9]{1,9}(?:\.[0-9]{1,9})?)\s*(ns|ps)"
ERRORS = re.compile(
    rf"{COUNT} timing errors? detected\.?(?:\s*\(\s*{COUNT} setup errors?\s*,"
    rf"\s*{COUNT} hold errors?(?:\s*,\s*{COUNT} component switching limit errors?)?\s*\))?\.?$", re.I)
COMPONENT_ERRORS = re.compile(
    rf"{COUNT} timing errors? detected\. \({COUNT} component switching limit errors?\)", re.I)
ANALYZED = re.compile(
    rf"{COUNT} paths? analyzed,\s*{COUNT} endpoints? analyzed,\s*{COUNT} failing endpoints?\.?", re.I)
CONSTRAINT = re.compile(
    r"Timing constraint:\s*(?:[^=]{1,256}=\s*)?"
    r"(PERIOD|OFFSET|FROM|MAXDELAY|TIG)\b(.*)", re.I)
TIMESPEC = r"TS[A-Za-z0-9_]{1,62}"
CLOCK_GROUP = r"(?:PRD[A-Za-z0-9_]{1,61}|crg_clkout)"
NAMED_PERIOD = re.compile(
    rf'Timing constraint:[ \t]+({TIMESPEC})[ \t]*=[ \t]*PERIOD[ \t]+TIMEGRP[ \t]+"({CLOCK_GROUP})"[ \t]+(.{{1,100}})'
)
DERIVED_PERIOD = re.compile(rf"({TIMESPEC})[ \t]*/[ \t]*([0-9]{{1,9}}(?:\.[0-9]{{1,9}})?);?")
PATH_TIG = re.compile(rf'Timing constraint:[ \t]+PATH[ \t]+"({TIMESPEC}_path)"[ \t]+TIG;')
CONSTRAINT_TIME = re.compile(rf"(?<![\w.]){TIME}(?=[\s;]|$)", re.I)
SLACK = re.compile(rf"Slack\s*\((setup|hold) path\)\s*:\s*{TIME}(?=\s|$)", re.I)
UNTYPED_SLACK = re.compile(rf"Slack:[ \t]*{TIME}[ \t]+\((.*)\)")
SLACK_FORM_KEYS = {
    "requirement - (data path - clock path skew + uncertainty)": "worst_reported_data_path_slack_ns",
    "period - (min low pulse limit / (low pulse / period))": "worst_reported_component_low_pulse_slack_ns",
    "period - (min high pulse limit / (high pulse / period))": "worst_reported_component_high_pulse_slack_ns",
    "period - min period limit": "worst_reported_component_period_slack_ns",
}
MAXIMUM_FREQUENCY = re.compile(
    r"\(Maximum frequency:\s*([0-9]{1,9}(?:\.[0-9]{1,9})?)\s*MHz\)", re.I)
MINIMUM_PERIOD = re.compile(rf"Minimum period(?:\s+is\s+|\s*:\s*){TIME}(?=\s|[.(\x7b]|$)", re.I)
COVERAGE = re.compile(
    rf"Constraints cover\s+{COUNT} paths?,\s+{COUNT} nets?,?\s+and\s+{COUNT} connections?\.?", re.I)
TIMING_SCORE = re.compile(rf"Timing (?:errors\s*:\s*{COUNT}\s+)?(?:score\s*:\s*){COUNT}"
                          rf"(?:\s*\(\s*Setup/Max\s*:\s*{COUNT}\s*,\s*Hold\s*:\s*{COUNT}\s*\))?", re.I)
TIMING_CONCLUSIONS = {
    "all constraints were met.": True,
    "not all constraints were met.": False,
    "timing constraints are not met.": False,
}
DATA_SHEET_SEPARATOR = re.compile(r"-{3,256}")
DATA_SHEET_UNITS = "all values displayed in nanoseconds (ns)"
DATA_SHEET_BODY_LIMIT = 8
DATA_SHEET_NAME = r"[\w./<>\[\]$()-]{1,256}"
DATA_SHEET_DELAY = r"[+-]?[0-9]{1,9}\.[0-9]{1,9}(?:\([RFX]\))?"
DATA_SHEET_TABLE_LINE = re.compile(
    rf"(?:[-+|]{{3,256}}"
    rf"|(?:Clock to (?:Setup|Hold) on destination clock|Setup/Hold to clock) {DATA_SHEET_NAME}"
    rf"|Clock {DATA_SHEET_NAME} to Pad|Pad to Pad"
    rf"|\|\s*Src:Rise\|\s*Src:Fall\|\s*Src:Rise\|\s*Src:Fall\|"
    rf"|Source Clock\s*\|Dest:Rise\|Dest:Rise\|Dest:Fall\|Dest:Fall\|"
    rf"|\|?\s*(?:(?:Source (?:Clock|Pad)|Destination Pad|Setup to|Hold to|"
    rf"Src/Dest|(?:Rise|Fall)/(?:Rise|Fall)|clk \(edge\)|to PAD|Delay)?\s*\|\s*){{1,5}}"
    rf"|(?P<row>\|?\s*{DATA_SHEET_NAME}\s*\|(?:\s*{DATA_SHEET_NAME}\s*\|)?"
    rf"(?:\s*(?:N/A)?\s*\|){{0,3}}\s*{DATA_SHEET_DELAY}\s*\|"
    rf"(?:\s*(?:{DATA_SHEET_DELAY}|N/A)?\s*\|){{0,3}}))",
    re.I,
)


def ns(value, unit):
    return Decimal(value).scaleb(-3 if unit.lower() == "ps" else 0)


def record_fact(section, key, value):
    if key in section and section[key] != value:
        raise ValueError("conflicting timing facts")
    section[key] = value


def parse_timing_report(content):
    overall = {}
    constraints = []
    current = None
    in_summary = False
    saw_header = False
    saw_no_constraints = False
    preceding_conclusions = set()
    data_sheet_lines = None
    data_sheet_valid = False
    data_sheet_has_row = False
    for line in content.decode("utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        conclusion = TIMING_CONCLUSIONS.get(line.lower())
        if re.match(r"Release\s+14\.7\s+Trace\b", line, re.I):
            saw_header = True
        if re.fullmatch(r"(?:Timing\s+)?Summary(?:\s+of\s+Timing\s+Analysis)?\s*[:.]*", line, re.I):
            # TRACE can put a Data Sheet report between its conclusion and summary.
            if line.lower() == "timing summary:":
                for preceding_conclusion in preceding_conclusions:
                    record_fact(overall, "vendor_reported_all_constraints_met", preceding_conclusion)
            if in_summary or (re.fullmatch(r"Timing\s+summary:", line, re.I) and
                              (data_sheet_lines is None or (data_sheet_valid and data_sheet_has_row))):
                for preceding_conclusion in preceding_conclusions:
                    record_fact(overall, "all_constraints_met", preceding_conclusion)
            current = None
            in_summary = True
            preceding_conclusions.clear()
            data_sheet_lines = None
            continue
        if data_sheet_lines is not None:
            data_sheet_lines += 1
            if conclusion is not None and preceding_conclusions - {conclusion}:
                raise ValueError("conflicting timing facts")
            if data_sheet_lines == 1:
                valid_line = DATA_SHEET_SEPARATOR.fullmatch(line)
            elif data_sheet_lines == 2:
                valid_line = line.lower() == DATA_SHEET_UNITS
            else:
                valid_line = (data_sheet_lines <= DATA_SHEET_BODY_LIMIT + 1 and
                              len(line) <= 256 and DATA_SHEET_TABLE_LINE.fullmatch(line))
                if valid_line and valid_line["row"]:
                    data_sheet_has_row = True
            data_sheet_valid = data_sheet_valid and bool(valid_line)
        elif line.lower() == "data sheet report:":
            data_sheet_lines = 0
            data_sheet_valid = True
            data_sheet_has_row = False
            current = None
            in_summary = False
            continue
        elif conclusion is None:
            if in_summary:
                for preceding_conclusion in preceding_conclusions:
                    record_fact(overall, "all_constraints_met", preceding_conclusion)
            preceding_conclusions.clear()
        else:
            preceding_conclusions.add(conclusion)
        if line.lower().startswith("timing constraint:"):
            preceding_conclusions.clear()
            in_summary = False
            if len(constraints) == 64:
                raise ValueError()
            match = CONSTRAINT.fullmatch(line)
            kind = match[1].lower() if match else "other"
            if re.match(r"Timing constraint:\s*Default period analysis\b", line, re.I):
                kind = "default_period"
            path = PATH_TIG.fullmatch(line)
            if path:
                kind = "tig"
            current = {"index": len(constraints) + 1, "type": kind}
            constraints.append(current)
            if path:
                current["path_group"] = path[1]
            if period := NAMED_PERIOD.fullmatch(line):
                current.update(timespec=period[1], clock_group=period[2])
                if relation := DERIVED_PERIOD.fullmatch(period[3]):
                    divisor = Decimal(relation[2])
                    if divisor <= 0:
                        raise ValueError("invalid period divisor")
                    current.update(reference_timespec=relation[1], frequency_ratio=divisor)
            if kind in ("period", "offset"):
                # Ignore quoted clock/group names when finding the target.
                value = CONSTRAINT_TIME.search(re.sub(r'"[^"]*"', '""', match[2]))
                if value:
                    current["requested_" + kind + "_ns"] = ns(*value.groups())
            continue
        target = current if current is not None else overall
        if (match := ERRORS.fullmatch(line)) and (current is not None or in_summary):
            for key, value in zip(("timing_errors", "setup_errors", "hold_errors",
                                   "component_switching_limit_errors"), match.groups()):
                if value is None:
                    continue
                record_fact(target, key, int(value))
        if (match := COMPONENT_ERRORS.fullmatch(line)) and (current is not None or in_summary):
            record_fact(target, "timing_errors", int(match[1]))
            record_fact(target, "component_switching_limit_errors", int(match[2]))
        if (match := ANALYZED.fullmatch(line)) and (current is not None or in_summary):
            for key, value in zip(("paths_analyzed", "endpoints_analyzed", "failing_endpoints"), match.groups()):
                record_fact(target, key, int(value))
        if current is not None:
            key = None
            if match := SLACK.match(line):
                key = "worst_reported_" + match[1].lower() + "_slack_ns"
                value = ns(*match.groups()[1:])
            elif len(line) <= 160 and (match := UNTYPED_SLACK.fullmatch(line)):
                key = SLACK_FORM_KEYS.get(match[3])
                value = ns(match[1], match[2])
            if key is not None:
                current[key] = min(current.get(key, value), value)
        if (match := MINIMUM_PERIOD.match(line)) and (current is not None or in_summary):
            value = ns(*match.groups())
            previous = target.get("minimum_period_ns")
            if previous is None or value >= previous:
                if previous != value:
                    target.pop("maximum_frequency_mhz", None)
                target["minimum_period_ns"] = value
                if frequency := MAXIMUM_FREQUENCY.search(line):
                    target["maximum_frequency_mhz"] = frequency[1]
        if re.fullmatch(r"No timing constraints (?:were |are )?found\.?", line, re.I):
            saw_no_constraints = True
        if in_summary:
            if match := COVERAGE.fullmatch(line):
                for key, value in zip(("covered_paths", "covered_nets", "covered_connections"), match.groups()):
                    record_fact(overall, key, int(value))
            if match := TIMING_SCORE.fullmatch(line):
                errors, score, setup_score, hold_score = match.groups()
                if errors is not None:
                    record_fact(overall, "timing_errors", int(errors))
                record_fact(overall, "timing_score", int(score))
                if setup_score is not None:
                    record_fact(overall, "setup_score", int(setup_score))
                    record_fact(overall, "hold_score", int(hold_score))
    if in_summary:
        for preceding_conclusion in preceding_conclusions:
            record_fact(overall, "all_constraints_met", preceding_conclusion)
    if (not saw_header or "timing_errors" not in overall or
            not content.endswith(b"\n") or b"\0" in content):
        raise ValueError("incomplete TRACE report")
    named = {}
    for constraint in constraints:
        if "timespec" in constraint:
            name = constraint["timespec"]
            if name in named:
                raise ValueError("duplicate timespec")
            named[name] = constraint
    absolute_periods = {name: constraint["requested_period_ns"]
                        for name, constraint in named.items()
                        if "requested_period_ns" in constraint and "reference_timespec" not in constraint}
    for constraint in constraints:
        reference = absolute_periods.get(constraint.get("reference_timespec"))
        if reference is not None and reference > 0:
            constraint["requested_period_ns"] = reference / constraint["frequency_ratio"]
    explicit = [c for c in constraints if c["type"] not in ("default_period", "tig")]
    if not explicit:
        state = ("unconstrained" if saw_no_constraints or constraints or
                 overall.get("covered_paths") == 0 else "unknown")
    elif (not overall.get("covered_paths") or "timing_score" not in overall or
          "all_constraints_met" not in overall or
          any(not c.get("paths_analyzed") or c.get("timing_errors") is None or
              c["type"] == "other" or
              (c["type"] in ("period", "offset") and f'requested_{c["type"]}_ns' not in c)
              for c in explicit)):
        state = "incomplete"
    else:
        state = "constrained"
    conclusion = overall.pop("all_constraints_met", None)
    if conclusion is not None:
        record_fact(overall, "vendor_reported_all_constraints_met", conclusion)
    if state == "constrained":
        observed_violation = any(
            c["timing_errors"] > 0 or c.get("failing_endpoints", 0) > 0 or
            any(value < 0 for key, value in c.items() if key.endswith("_slack_ns"))
            for c in explicit
        )
        if conclusion != (overall["timing_errors"] == 0 and overall["timing_score"] == 0) or (
                conclusion and observed_violation):
            raise ValueError("contradictory timing conclusion")
        overall["all_constraints_met"] = conclusion
    # Missing counts are unknown. Timing scores are penalties in the report,
    # and are never used to infer a setup or hold error count.
    for key in ("setup_errors", "hold_errors", "component_switching_limit_errors"):
        overall.setdefault(key, None)
    for section in [overall, *constraints]:
        for key, value in section.items():
            if isinstance(value, Decimal):
                section[key] = format(value, "f")
    return {"constraint_status": state, "overall": overall, "constraints": constraints}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate response key")
        result[key] = value
    return result


def project_result(name, args, rpc, deadline, export=None):
    selector = args.pop("artifact") if name == "build_result" else ""
    if selector == EXPORT_SELECTOR and export is None:
        return fail("ISE_EXPORT_NOT_ADMITTED")
    timing = selector == TIMING_ARTIFACT
    paths = PATH_SELECTOR.fullmatch(selector)
    reply = rpc(name, args, deadline)
    if not reply["ok"]:
        return reply
    data = reply["data"]
    result = filtered_result(name, data)
    if name == "build_result" and result["ok"]:
        if result["job_id"] != args["job_id"]:
            return fail("ISE_RESULT_JOB_MISMATCH")
        if selector == EXPORT_SELECTOR:
            return export_bitstream(result, data, rpc, deadline, export)
        if paths:
            return timing_paths_result(result, data, rpc, deadline, int(paths[1]))
        if timing:
            return timing_result(result, data, rpc, deadline)
    return result


def diagnostic_result(signals):
    approved={"project_directory","project_manifest_readable","project_verilog_readable",
              "project_constraints_readable","results_directory","results_writable",
              "ise_settings_readable","license_file_readable"}
    if not isinstance(signals, dict) or set(signals)!=approved or any(type(x)!=bool for x in signals.values()):
        return fail("ISE_WORKER_DIAGNOSTIC_INVALID")
    return dict({"ok":True,"tool":"diagnose"},**signals)
