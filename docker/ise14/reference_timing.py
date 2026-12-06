# SPDX-License-Identifier: GPL-3.0-or-later
"""Private native ISE timing-analysis job implementation (Python 2.6+).

The embedded MCP worker must own admission, the job record, the process
group, its deadline and result publication. This program is an installed
worker input, never a caller-provided script or a broker execution path.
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

import timing_check as checker

ROOT = "/results/jobs"
TRACE = "/opt/Xilinx/14.7/ISE_DS/ISE/bin/lin64/trce"
NAMES = ("design.ncd", "design.pcf", "design.twr", "design.bit")
ARTIFACT_LIMIT = 128 * 1024 * 1024
REPORT_LIMIT = 1024 * 1024
JOB = re.compile(r"^[0-9]{10,25}\Z")
DIGEST = re.compile(r"^[a-f0-9]{64}\Z")
PROFILES = {"reference": "ise14-reference-timing",
            "diagnostic": "ise14-diagnostic-timing"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def directory(path):
    require(os.path.realpath(path) == path and
            stat.S_ISDIR(os.lstat(path).st_mode), "invalid job directory")


def open_regular(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                0 < info.st_size <= limit, "invalid artifact file")
        stream = os.fdopen(fd, "rb")
    except Exception:
        os.close(fd)
        raise
    return stream, info


def artifact(path, limit, capture=False):
    stream, before = open_regular(path, limit)
    h = hashlib.sha256()
    size = 0
    chunks = []
    try:
        while True:
            data = stream.read(min(65536, limit + 1 - size))
            if not data:
                break
            size += len(data)
            require(size <= limit, "artifact size limit")
            h.update(data)
            if capture:
                chunks.append(data)
        after = os.fstat(stream.fileno())
        named = os.lstat(path)
        for info in (after, named):
            require((info.st_dev, info.st_ino, info.st_size, info.st_mtime,
                     info.st_ctime, info.st_nlink) ==
                    (before.st_dev, before.st_ino, before.st_size,
                     before.st_mtime, before.st_ctime, before.st_nlink),
                    "artifact identity changed")
        require(size == before.st_size, "artifact size changed")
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


def project_selector(original_id, flags, expected):
    # Fixed syntax for the native job record and future typed MCP admission.
    return ":".join([original_id, flags] + [expected[n] for n in NAMES])


def trace_file_limit():
    # The native supervisor must terminate the whole inherited process group
    # on deadline/cancel. No child starts a detached group.
    resource.setrlimit(resource.RLIMIT_FSIZE, (REPORT_LIMIT, REPORT_LIMIT))


def native_trace(args, cwd, stdout, stderr):
    # Only known fixed views, never request-controlled flags or paths.
    permitted = [["trce", "-v", "5", "design.ncd", "-o", view + ".twr",
                  view + ".pcf"] for view in checker.VIEWS[1:]]
    permitted.append(["trce", "-v", "16", "design.ncd", "-o",
                      "design.twr", "design.pcf"])
    require(args in permitted, "unsupported TRACE invocation")
    return subprocess.call([TRACE] + args[1:], cwd=cwd, stdout=stdout,
                           stderr=stderr, preexec_fn=trace_file_limit)


def run(root, mode, original_id, job_id, flags, expected, run_trace=native_trace):
    """Run one admitted native job. root/run_trace are internal test seams."""
    validate_request(mode, original_id, job_id, flags, expected)
    directory(root)
    original = os.path.join(root, original_id)
    job = os.path.join(root, job_id)
    directory(original)
    directory(job)
    old = record(original)
    active = record(job)
    require(old.get("job_id") == original_id and old.get("state") == "succeeded"
            and old.get("exit_code") == 0 and old.get("profile") == "ise14-implementation",
            "original job is not a successful implementation")
    require(active.get("job_id") == job_id and active.get("state") == "running"
            and active.get("exit_code") == -1 and active.get("profile") == PROFILES[mode],
            "analysis job not admitted")
    require(active.get("project") == project_selector(original_id, flags, expected),
            "analysis request differs from admitted job")
    # The expected original hashes come from the native admission request,
    # not from newly observed evidence selected after the fact.
    require(identities(original) == expected, "original digest mismatch")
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
        rc = run_trace(args, cwd=cwd, stdout=stdout, stderr=stderr)
        require(rc == 0, "TRACE execution failed")
        artifact(os.path.join(cwd, args[5]), REPORT_LIMIT)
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
    else:
        # Retain original failing evidence and rerun only TRACE on exact
        # NCD/PCF copies. Increased verbosity is a diagnostic, not a waiver.
        original_report = artifact(os.path.join(original, "design.twr"),
                                   REPORT_LIMIT, True)[1].decode("ascii")
        original_summary, original_groups = checker.parse_report(original_report, "design")
        os.mkdir(analysis, 0o700)
        for name in ("design.ncd", "design.pcf"):
            observed, data = artifact(os.path.join(original, name), ARTIFACT_LIMIT, True)
            require(observed == expected[name], "diagnostic copy digest mismatch")
            write_new(os.path.join(analysis, name), data)
        with open(os.path.join(analysis, "trace.log"), "wb") as log:
            bounded_trace(["trce", "-v", "16", "design.ncd", "-o",
                           "design.twr", "design.pcf"], analysis, log, log)
        report_hash, report = artifact(os.path.join(analysis, "design.twr"), REPORT_LIMIT, True)
        summary, groups = checker.parse_report(report.decode("ascii"), "design")
        require(summary == original_summary and set(groups) == set(original_groups),
                "diagnostic timing summary or constraint set changed")
        result = {"schema": "panolab-ise-diagnostic-timing-v1",
                  "status": "DIAGNOSTIC_ONLY",
                  "checker_sha256": checker_hash,
                  "original_sha256": expected,
                  "report_sha256": report_hash,
                  "timing_errors": summary[0], "timing_score": summary[1],
                  "setup_score": summary[2], "hold_score": summary[3],
                  "coverage": "reported_samples_only"}
    require(identities(original) == expected, "original changed during analysis")
    if os.path.isdir(analysis):
        for name in ("design.ncd", "design.pcf"):
            require(artifact(os.path.join(analysis, name), ARTIFACT_LIMIT)[0] ==
                    expected[name], "analysis copy changed")
    result.update(job_id=job_id, original_job_id=original_id, flags=flags)
    encoded = json.dumps(result, sort_keys=True).encode("utf-8")
    require(len(encoded) <= 24000, "timing evidence limit")
    write_new(evidence_path, encoded)
    return result


def main(argv):
    # This command line is constructed exclusively by the embedded MCP
    # worker. It cannot specify a directory, executable or arbitrary flags.
    try:
        require(len(argv) == 8, "invalid timing job arguments")
        mode, original, job, flags = argv[:4]
        expected = dict(zip(NAMES, argv[4:]))
        run(ROOT, mode, original, job, flags, expected)
        return 0
    except (ValueError, IOError, OSError, TypeError, KeyError):
        # No private paths, raw vendor output or secrets cross this boundary.
        print("ISE_TIMING_EVIDENCE_INVALID", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
