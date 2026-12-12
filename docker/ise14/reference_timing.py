# SPDX-License-Identifier: GPL-3.0-or-later
"""Private native ISE timing-analysis job implementation (Python 2.6+).

The embedded MCP worker must own admission, the job record, the process
group, its deadline and result publication. This program is an installed
worker input, never a caller-provided script or a Manager execution path.
It is not itself a remote interface. The board checker remains the
authority for reference timing; diagnostic reports are not acceptance.
"""
from __future__ import print_function
import hashlib
import json
import os
import re
import resource
import stat
import subprocess
import sys
from decimal import Decimal

import timing_check as checker

ROOT = "/results/jobs"
TRACE = "/opt/Xilinx/14.7/ISE_DS/ISE/bin/lin64/trce"
NAMES = ("design.ncd", "design.pcf", "design.twr", "design.bit")
ARTIFACT_LIMIT = 128 * 1024 * 1024
REPORT_LIMIT = 1024 * 1024  # Original and reference acceptance reports.
DIAGNOSTIC_REPORT_LIMIT = 8 * 1024 * 1024
TRACE_FILE_LIMIT = 32 * 1024 * 1024
# Fixed exit codes consumed by the native worker; no exception text crosses MCP.
TRACE_FILE_LIMIT_EXCEEDED = 20
REPORT_LIMIT_EXCEEDED = 21
TRACE_EXECUTION_FAILED = 22
REPORT_PARSE_FAILED = 23
ARTIFACT_IDENTITY_MISMATCH = 24
EVIDENCE_LIMIT_EXCEEDED = 25
UNCLASSIFIED_TIMING_FAILURE = 28


class TimingFailure(ValueError):
    def __init__(self, code, message):
        ValueError.__init__(self, message)
        self.code = code


def checked(condition, code, message):
    if not condition:
        raise TimingFailure(code, message)
JOB = re.compile(r"^[0-9]{10,25}\Z")
DIGEST = re.compile(r"^[a-f0-9]{64}\Z")
IMPLEMENTATION_PROFILES = (
    "ise14-implementation",
    "ise14-implementation-litex",
    "ise14-implementation-litex-t2",
    "ise14-implementation-litex-t3",
    "ise14-implementation-litex-t4",
)
PROFILES = {"reference": "ise14-reference-timing",
            "diagnostic": "ise14-diagnostic-timing"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def directory(path):
    require(os.path.realpath(path) == path and
            stat.S_ISDIR(os.lstat(path).st_mode), "invalid job directory")


def open_regular(path, limit, limit_code=ARTIFACT_IDENTITY_MISMATCH):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        checked(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                info.st_size > 0, ARTIFACT_IDENTITY_MISMATCH, "invalid artifact file")
        checked(info.st_size <= limit, limit_code, "invalid artifact file: size limit")
        stream = os.fdopen(fd, "rb")
    except Exception:
        os.close(fd)
        raise
    return stream, info


def artifact(path, limit, capture=False, limit_code=ARTIFACT_IDENTITY_MISMATCH):
    stream, before = open_regular(path, limit, limit_code)
    h = hashlib.sha256()
    size = 0
    chunks = []
    try:
        while True:
            data = stream.read(min(65536, limit + 1 - size))
            if not data:
                break
            size += len(data)
            checked(size <= limit, limit_code, "artifact size limit")
            h.update(data)
            if capture:
                chunks.append(data)
        after = os.fstat(stream.fileno())
        named = os.lstat(path)
        for info in (after, named):
            checked((info.st_dev, info.st_ino, info.st_size, info.st_mtime,
                     info.st_ctime, info.st_nlink) ==
                    (before.st_dev, before.st_ino, before.st_size,
                     before.st_mtime, before.st_ctime, before.st_nlink),
                    ARTIFACT_IDENTITY_MISMATCH, "artifact identity changed")
        checked(size == before.st_size, ARTIFACT_IDENTITY_MISMATCH, "artifact size changed")
        return h.hexdigest(), b"".join(chunks) if capture else None
    finally:
        stream.close()


def identities(folder):
    directory(folder)
    return dict((name, artifact(os.path.join(folder, name),
                               REPORT_LIMIT if name.endswith(".twr") else ARTIFACT_LIMIT)[0])
                for name in NAMES)


def record(folder):
    value = json.loads(artifact(os.path.join(folder, "job.json"),
                                8192, True)[1].decode("utf-8"))
    require(isinstance(value, dict), "invalid native job record")
    return value


def write_new(path, data):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def validate_request(mode, original_id, job_id, flags, expected):
    require(mode in PROFILES, "unknown timing job profile")
    require(JOB.match(original_id) is not None and JOB.match(job_id) is not None and
            original_id != job_id, "invalid timing job identity")
    require(re.match(r"^[01]{3}\Z", flags) is not None and
            (flags[2] == "0" or flags[1] == "1"), "invalid timing flags")
    require(isinstance(expected, dict) and set(expected) == set(NAMES) and
            all(DIGEST.match(expected[n]) is not None for n in NAMES),
            "invalid original digests")


def project_selector(original_id, flags, expected, query=""):
    # Fixed syntax for the native job record and future typed MCP admission.
    return ":".join([original_id, flags] + [expected[n] for n in NAMES] + ([query] if query else []))


def trace_file_limit():
    # The native supervisor must terminate the whole inherited process group
    # on deadline/cancel. No child starts a detached group.
    resource.setrlimit(resource.RLIMIT_FSIZE, (TRACE_FILE_LIMIT, TRACE_FILE_LIMIT))


def trace_cap_reached(cwd, report_name):
    # TRACE may fail parsing a truncated intermediate XML rather than return
    # SIGXFSZ. Inspect only known generated names; never expose their contents.
    names = (report_name, os.path.splitext(report_name)[0] + ".twx",
             "design.twx", "trace.log", os.path.splitext(report_name)[0] + ".log")
    for name in names:
        try:
            info = os.lstat(os.path.join(cwd, name))
        except OSError:
            continue
        if stat.S_ISREG(info.st_mode) and info.st_size >= TRACE_FILE_LIMIT:
            return True
    return False


def parse_diagnostic_report(data):
    try:
        return checker.parse_report(data.decode("ascii"), "design")
    except (ValueError, UnicodeError, TypeError, KeyError):
        raise TimingFailure(REPORT_PARSE_FAILED, "diagnostic report parse failed")


def native_trace(args, cwd, stdout, stderr):
    # Only known fixed views, never request-controlled flags or paths.
    permitted = [["trce", "-v", "5", "design.ncd", "-o", view + ".twr",
                  view + ".pcf"] for view in checker.VIEWS[1:]]
    # A numeric bounded verbosity is the only variable vendor argument.
    diagnostic = (len(args) == 7 and args[:2] == ["trce", "-v"] and
                  re.match(r"^[1-9][0-9]?\Z", args[2]) and int(args[2]) <= 64 and
                  args[3:] == ["design.ncd", "-o", "design.twr", "design.pcf"])
    require(args in permitted or diagnostic, "unsupported TRACE invocation")
    return subprocess.call([TRACE] + args[1:], cwd=cwd, stdout=stdout,
                           stderr=stderr, preexec_fn=trace_file_limit)


# Port the existing bounded path projection's report grammar into the native
# worker (Python 2.6). Never include free-form report lines or formulas.
TIME = r"([+-]?[0-9]{1,9}(?:\.[0-9]{1,9})?)\s*(ns|ps)"
TYPED_SLACK = re.compile(r"^Slack\s*\((setup|hold) path\)\s*:\s*" + TIME + r"(?=\s|$)", re.I)
PLAIN_SLACK = re.compile(r"^Slack:[ \t]*" + TIME + r"[ \t]+\((.*)\)\Z")
ENDPOINT = re.compile(r"^(Source|Destination):[ \t]+([^ \t]+)(?:[ \t]+\(([A-Za-z0-9_ -]{1,40})\))?\Z")
DELAY = re.compile(r"^Data Path Delay:[ \t]*" + TIME + r"(?:[ \t]+\(Levels of Logic = ([0-9]{1,4})\))?\Z", re.I)
CLOCK = re.compile(r"^(Source|Destination) Clock:[ \t]+([^ \t]+)(?:[ \t]+(?:rising|falling) at [+-]?[0-9]{1,9}(?:\.[0-9]{1,9})?ns)?\Z", re.I)
HDL = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$<>\[\].()-]{0,127}(?:/[A-Za-z0-9_$<>\[\].()-]{1,128}){0,15}\Z")
PRIVATE = re.compile(r"(?:^|/)(?:private|secrets?|credentials?|licenses?|tokens?|passwords?|home|etc|run|tmp|opt)(?:/|$)|(?:secret|credential|password|bearer|token|license)", re.I)
PRIMITIVES = ("FF", "RAM", "ROM", "PAD", "LATCH", "LUT", "DSP", "IOB")
DATA_FORM = "requirement - (data path - clock path skew + uncertainty)"
# Xilinx UG612 OFFSET IN uses a different equation from PERIOD paths.
# Accept only the documented forms, not arbitrary report text.
RX_SETUP_FORM = "requirement - (data path - clock path - clock arrival + uncertainty)"
RX_HOLD_FORM = "requirement - (clock path + clock arrival + uncertainty - data path)"
NUMERIC_SLACK = re.compile(r"^Slack(?:\s*\([^)]{1,40}\))?\s*:\s*" + TIME + r"(?=\s|$)", re.I)


def safe_endpoint(name):
    if len(name) <= 256 and HDL.match(name) and not PRIVATE.search(name) and ".." not in name and "$(" not in name:
        return name
    return None


def ns(value, unit):
    return Decimal(value) / (1000 if unit.lower() == "ps" else 1)


def path_group(body, category, generic=False):
    records = []
    current = None
    for raw in body.splitlines():
        line = raw.strip()
        if line.startswith("Slack"):
            if current is not None:
                records.append(current)
            current = None
            typed = TYPED_SLACK.match(line)
            plain = PLAIN_SLACK.match(line) if len(line) <= 160 else None
            if typed:
                kind, value, unit = typed.groups()
            elif plain and checker.norm(plain.group(3)) == DATA_FORM:
                value, unit = plain.groups()[:2]
                kind = "data_path"
            elif plain and (generic or category == "rx_input") and checker.norm(plain.group(3)) in (RX_SETUP_FORM, RX_HOLD_FORM):
                value, unit = plain.groups()[:2]
                kind = "setup" if checker.norm(plain.group(3)) == RX_SETUP_FORM else "hold"
            elif generic and NUMERIC_SLACK.match(line):
                value, unit = NUMERIC_SLACK.match(line).groups()
                kind = "unknown"
            else:
                continue
            value = ns(value, unit)
            if generic or value < 0:
                current = {"constraint": category, "kind": kind.lower(),
                           "slack_ns": str(value)}
            continue
        if current is None:
            continue
        match = ENDPOINT.match(line)
        if match:
            key = match.group(1).lower()
            require(key not in current, "duplicate diagnostic endpoint")
            current[key] = safe_endpoint(match.group(2))
            if current[key] is not None and match.group(3) in PRIMITIVES:
                current[key + "_type"] = match.group(3)
            continue
        match = DELAY.match(line)
        if match:
            require("data_path_delay_ns" not in current, "duplicate diagnostic delay")
            current["data_path_delay_ns"] = str(ns(match.group(1), match.group(2)))
            if match.group(3) is not None:
                current["logic_levels"] = int(match.group(3))
            continue
        match = CLOCK.match(line)
        if match:
            key = match.group(1).lower() + "_clock"
            require(key not in current, "duplicate diagnostic clock")
            current[key] = safe_endpoint(match.group(2))
    if current is not None:
        records.append(current)
    return records


def diagnostic_paths(groups):
    # RX is evaluated first: the original v3 report omitted the input
    # endpoints. Report all observed counts and at most 16 bounded samples.
    # This is not exhaustive timing or a claim that unprinted endpoints pass.
    require(checker.RX in groups, "missing RX constraint")
    ordered = [checker.RX] + sorted(k for k in groups if k != checker.RX)
    samples = []
    total = incomplete = rx_total = rx_complete = 0
    for key in ordered:
        category = "rx_input" if key == checker.RX else (
            "tx_clock" if key.startswith("TSeth_tx_clk =") else
            "system" if "crg_clkout" in key else "other")
        paths = path_group(groups[key], category)
        total += len(paths)
        complete = [p for p in paths if p.get("source") and p.get("destination")]
        incomplete += len(paths) - len(complete)
        if key == checker.RX:
            rx_total, rx_complete = len(paths), len(complete)
        # Prefer complete endpoints, retaining incomplete counts explicitly.
        samples.extend(complete[:4][:max(0, 16-len(samples))])
    # Distinguish omitted detail from an unrecognized numeric header.
    # Counts are bounded numeric observations, never raw report text.
    rx_body = groups[checker.RX]
    headers = [NUMERIC_SLACK.match(line.strip()) for line in rx_body.splitlines()]
    numeric = [m for m in headers if m is not None]
    negative = sum(1 for m in numeric if ns(*m.groups()) < 0)
    declared = re.search(r"^\s*(\d+) timing errors detected\.\s*\((\d+) setup errors, (\d+) hold errors\)", rx_body, re.M)
    result = {"reported_path_samples": total, "incomplete_path_samples": incomplete,
              "rx_reported_samples": rx_total, "rx_complete_samples": rx_complete,
              "rx_numeric_slack_headers": len(numeric),
              "rx_negative_slack_headers": negative,
              "rx_unparsed_negative_headers": max(0, negative-rx_total),
              "paths": samples, "coverage": "reported_samples_only"}
    if declared is not None:
        result["rx_timing_errors"], result["rx_setup_errors"], result["rx_hold_errors"] = [int(n) for n in declared.groups()]
    return result


# Runtime request grammar, versioned independently of board profiles.
# Values are data only; never interpreted as commands, paths or regex.
QUERY_KINDS = ("all", "period", "offset_in", "offset_out", "from_to", "other")
QUERY_NAMES = ("clock", "source", "destination")
QUERY_DEFAULTS = {"depth": 16, "constraint": 0, "kind": "all",
                  "clock": "*", "source": "*", "destination": "*",
                  "slack_max_ps": 1000000000, "offset": 0, "limit": 12}


def parse_query(query):
    require(len(query) <= 1200 and query.startswith("q1;"), "invalid timing query")
    parts = query.split(";")[1:]
    require(0 < len(parts) <= len(QUERY_DEFAULTS), "invalid timing query options")
    values = dict(QUERY_DEFAULTS)
    seen = set()
    for part in parts:
        pair = part.split("=")
        require(len(pair) == 2 and pair[0] in values and pair[0] not in seen,
                "unknown or duplicate timing option")
        key, value = pair
        seen.add(key)
        if key in QUERY_NAMES:
            require(value == "*" or safe_endpoint(value[:-1] if value.endswith("*") else value),
                    "invalid endpoint filter")
        elif key == "kind":
            require(value in QUERY_KINDS, "invalid constraint kind")
        else:
            require(re.match(r"^-?(0|[1-9][0-9]{0,9})\Z", value), "invalid integer option")
            value = int(value)
            low, high = {"depth": (1, 64), "constraint": (0, 4096),
                         "slack_max_ps": (-1000000000, 1000000000),
                         "offset": (0, 4096), "limit": (1, 12)}[key]
            require(low <= value <= high, "timing option out of bounds")
        values[key] = value
    return values


def match_name(value, selector):
    if selector == "*":
        return True
    if not value:
        return False
    return value.startswith(selector[:-1]) if selector.endswith("*") else value == selector


def constraint_kind(key):
    if " OFFSET = IN " in key:
        return "offset_in"
    if " OFFSET = OUT " in key:
        return "offset_out"
    if re.search(r"\bPERIOD\b", key):
        return "period"
    if re.search(r"\bFROM\b.*\bTO\b", key):
        return "from_to"
    return "other"


def ordered_constraints(report):
    # Match the board checker's primary-constraint grammar, retaining
    # physical report order (Python 2.6 dict iteration is not ordered).
    return [checker.norm(x) for x in re.findall(r"^Timing constraint:\s*(.*?;)",
            report.split("Derived Constraint Report")[0], re.M | re.S)]


def query_paths(groups, order, options):
    require(len(order) == len(groups) and set(order) == set(groups),
            "ambiguous constraint order")
    require(options["constraint"] <= len(order), "unknown constraint index")
    observed = matched = incomplete = unknown = 0
    paths = []
    for index, key in enumerate(order, 1):
        kind = constraint_kind(key)
        if options["constraint"] not in (0, index) or options["kind"] not in ("all", kind):
            continue
        for path in path_group(groups[key], kind, generic=True):
            observed += 1
            complete = bool(path.get("source") and path.get("destination"))
            incomplete += int(not complete)
            unknown += int(path["kind"] == "unknown")
            if (not complete or
                not match_name(path.get("source"), options["source"]) or
                not match_name(path.get("destination"), options["destination"]) or
                not (match_name(path.get("source_clock"), options["clock"]) or
                     match_name(path.get("destination_clock"), options["clock"])) or
                Decimal(path["slack_ns"]) * 1000 > options["slack_max_ps"]):
                continue
            matched += 1
            if matched <= options["offset"] or len(paths) >= options["limit"]:
                continue
            path["constraint_index"] = index
            paths.append(path)
    next_offset = options["offset"] + len(paths)
    return {"reported_path_samples": observed, "incomplete_path_samples": incomplete,
            "unknown_slack_kind_samples": unknown, "matched_samples": matched,
            "returned_samples": len(paths), "offset": options["offset"],
            "next_offset": next_offset if next_offset < matched else None,
            "paths": paths, "coverage": "reported_samples_only",
            "query_options": options, "constraint_count": len(order)}


def sanitized_reference(result):
    # Board-checker error text may embed arbitrary constraint/endpoint names
    # or a private path. Keep the underlying artifact private and return only
    # fixed finding categories and view identifiers.
    findings = []
    for item in result.get("findings", []):
        if "profile" in item:
            category = {"reusable RX placement missing": "rx_placement_missing",
                        "ICAP configuration mismatch": "icap_profile_mismatch",
                        "unexpected video interface": "unexpected_video_interface",
                        "unexpected timing exception; review required": "unexpected_timing_exception"}.get(
                            item["profile"], "profile_check_failed")
            findings.append({"category": category})
        else:
            require(item.get("view") in checker.VIEWS, "invalid finding view")
            reason = item.get("reason", "")
            category = "nonzero_timing" if reason.startswith("nonzero timing errors/score:") else "view_check_failed"
            findings.append({"view": item["view"], "category": category})
    result["findings"] = findings
    return result


def run(root, mode, original_id, job_id, flags, expected, run_trace=native_trace, query=""):
    """Run one admitted native job. root/run_trace are internal test seams."""
    validate_request(mode, original_id, job_id, flags, expected)
    require(not query or mode == "diagnostic", "query only supported for diagnostics")
    options = parse_query(query) if query else None
    directory(root)
    original = os.path.join(root, original_id)
    job = os.path.join(root, job_id)
    directory(original)
    directory(job)
    old = record(original)
    active = record(job)
    require(old.get("job_id") == original_id and old.get("state") == "succeeded"
            and old.get("exit_code") == 0 and old.get("profile") in IMPLEMENTATION_PROFILES,
            "original job is not a successful implementation")
    require(active.get("job_id") == job_id and active.get("state") == "running"
            and active.get("exit_code") == -1 and active.get("profile") == PROFILES[mode],
            "analysis job not admitted")
    require(active.get("project") == project_selector(original_id, flags, expected, query),
            "analysis request differs from admitted job")
    # The expected original hashes come from the native admission request,
    # not from newly observed evidence selected after the fact.
    checked(identities(original) == expected, ARTIFACT_IDENTITY_MISMATCH,
            "original digest mismatch")
    analysis = os.path.join(job, "analysis")
    evidence_path = os.path.join(job, "timing-evidence.json")
    require(not os.path.lexists(analysis) and not os.path.lexists(evidence_path),
            "analysis already exists")
    checker_path = checker.__file__
    if checker_path.endswith((".pyc", ".pyo")):
        checker_path = checker_path[:-1]
    checker_hash = artifact(os.path.abspath(checker_path), 65536)[0]
    icap, video, terminal = [flag == "1" for flag in flags]

    def bounded_trace(args, cwd, stdout, stderr):
        require(cwd == analysis, "wrong analysis directory")
        directory(cwd)
        try:
            rc = run_trace(args, cwd=cwd, stdout=stdout, stderr=stderr)
        except OSError:
            raise TimingFailure(TRACE_EXECUTION_FAILED, "TRACE launch failed")
        checked(not trace_cap_reached(cwd, args[5]), TRACE_FILE_LIMIT_EXCEEDED,
                "TRACE file limit exceeded")
        checked(rc == 0, TRACE_EXECUTION_FAILED, "TRACE execution failed")
        limit = DIAGNOSTIC_REPORT_LIMIT if mode == "diagnostic" else REPORT_LIMIT
        artifact(os.path.join(cwd, args[5]), limit, limit_code=REPORT_LIMIT_EXCEEDED)
        return rc

    if mode == "reference":
        result = checker.verify(original, analysis, expected, None, icap, video,
                                True, terminal, run_trace=bounded_trace,
                                checker_sha256=checker_hash)
        if result.get("alternate_sha256") is not None:
            directory(analysis)
            for name in checker.ALT:
                require(artifact(os.path.join(analysis, name), REPORT_LIMIT)[0] ==
                        result["alternate_sha256"][name], "alternate report changed")
        result = sanitized_reference(result)
    else:
        # Retain original failing evidence and rerun only TRACE on exact
        # NCD/PCF copies. Increased verbosity is a diagnostic, not a waiver.
        original_bytes = artifact(os.path.join(original, "design.twr"),
                                  REPORT_LIMIT, True)[1]
        original_summary, original_groups = parse_diagnostic_report(original_bytes)
        original_report = original_bytes.decode("ascii")
        os.mkdir(analysis, 0o700)
        for name in ("design.ncd", "design.pcf"):
            observed, data = artifact(os.path.join(original, name), ARTIFACT_LIMIT, True)
            checked(observed == expected[name], ARTIFACT_IDENTITY_MISMATCH,
                    "diagnostic copy digest mismatch")
            write_new(os.path.join(analysis, name), data)
        with open(os.path.join(analysis, "trace.log"), "wb") as log:
            bounded_trace(["trce", "-v", str(options["depth"] if options else 16), "design.ncd", "-o",
                           "design.twr", "design.pcf"], analysis, log, log)
        report_hash, report = artifact(os.path.join(analysis, "design.twr"),
                                       DIAGNOSTIC_REPORT_LIMIT, True, REPORT_LIMIT_EXCEEDED)
        summary, groups = parse_diagnostic_report(report)
        checked(summary == original_summary and set(groups) == set(original_groups),
                ARTIFACT_IDENTITY_MISMATCH, "diagnostic timing summary or constraint set changed")
        result = {"schema": "panolab-ise-diagnostic-timing-v1",
                  "status": "DIAGNOSTIC_ONLY",
                  "checker_sha256": checker_hash,
                  "original_sha256": expected,
                  "report_sha256": report_hash,
                  "timing_errors": summary[0], "timing_score": summary[1],
                  "setup_score": summary[2], "hold_score": summary[3],
                  "coverage": "reported_samples_only"}
        if options is not None:
            checked(ordered_constraints(report.decode("ascii")) == ordered_constraints(original_report),
                    ARTIFACT_IDENTITY_MISMATCH, "constraint order changed")
            result.update(query_paths(groups, ordered_constraints(original_report), options))
            result["query"] = query
        else:
            result.update(diagnostic_paths(groups))
    checked(identities(original) == expected, ARTIFACT_IDENTITY_MISMATCH,
            "original changed during analysis")
    if os.path.isdir(analysis):
        for name in ("design.ncd", "design.pcf"):
            checked(artifact(os.path.join(analysis, name), ARTIFACT_LIMIT)[0] ==
                    expected[name], ARTIFACT_IDENTITY_MISMATCH, "analysis copy changed")
    result.update(job_id=job_id, original_job_id=original_id, flags=flags)
    encoded = json.dumps(result, sort_keys=True).encode("utf-8")
    checked(len(encoded) <= 22000, EVIDENCE_LIMIT_EXCEEDED, "timing evidence limit")
    write_new(evidence_path, encoded)
    return result


def main(argv):
    # This command line is constructed exclusively by the embedded MCP
    # worker. It cannot specify a directory, executable or arbitrary flags.
    try:
        require(len(argv) in (8, 9), "invalid timing job arguments")
        mode, original, job, flags = argv[:4]
        expected = dict(zip(NAMES, argv[4:8]))
        run(ROOT, mode, original, job, flags, expected, query=argv[8] if len(argv) == 9 else "")
        return 0
    except TimingFailure as exc:
        return exc.code
    except (ValueError, IOError, OSError, TypeError, KeyError):
        # No private paths, raw vendor output or secrets cross this boundary.
        return UNCLASSIFIED_TIMING_FAILURE


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
