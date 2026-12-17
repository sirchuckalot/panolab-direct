"""Detached Codex jobs for the rootless development container."""

import argparse
import datetime
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import uuid

import artifact

REPO = Path("/repo")
BUILD_ROOT = REPO / "build"
POLICY = REPO / "AGENTS.md"
MAX_INPUT = 1024 * 1024
SCRIPT = Path(__file__).resolve()
JOB_ROOT = BUILD_ROOT / "codex-jobs"
CODEX = ("codex", "exec", "--skip-git-repo-check",
         "--dangerously-bypass-approvals-and-sandbox", "-")
MAX_TAIL_BYTES = 1024 * 1024


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def scoped(path):
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(BUILD_ROOT):
        raise ValueError(f"path must resolve inside {BUILD_ROOT}")
    return resolved


class Blocked(ValueError):
    def __init__(self, resource, error, step):
        self.details = dict(resource=str(resource), error=str(error),
                            last_step=step, stopped_work="dependent work")
        super().__init__(str(error))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def input_path(path):
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("expected an absolute path without parent traversal")
    if not any(path.is_relative_to(root) for root in (REPO, BUILD_ROOT)):
        raise ValueError("expected a path inside the approved source or build root")
    for part in path.parts:
        if part.startswith(".") or re.search(
            r"secret|credential|private|token|password|\.(?:pem|key|p12)$", part, re.I
        ):
            raise ValueError("private or credential path is outside admission scope")
    if path.resolve(strict=True) != path:
        raise ValueError("symlinked inputs are outside admission scope")
    return path


def file_read(path, limit=None, *, atomic_snapshot=False):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not before.st_mode & 0o444:
            raise ValueError("expected a readable regular file")
        if limit is None:
            checksum = hashlib.sha256()
            for chunk in iter(lambda: stream.read(65536), b""):
                checksum.update(chunk)
            result = checksum.hexdigest()
        else:
            result = stream.read(limit + 1)
            if len(result) > limit:
                raise ValueError(f"input exceeds {limit} bytes")
        if not atomic_snapshot:
            if fingerprint(before) != fingerprint(os.fstat(stream.fileno())):
                raise ValueError("file changed during verification")
            if fingerprint(before) != fingerprint(path.stat()):
                raise ValueError("file was replaced during verification")
    return result


def fingerprint(info):
    return [info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns]


def read_text_input(path, limit=MAX_INPUT):
    data = file_read(input_path(path), limit)
    decoded = data.decode("utf-8")
    if not decoded.strip() or "\x00" in decoded:
        raise ValueError("expected nonempty UTF-8 text without NUL bytes")
    return data


def directory(path):
    path = input_path(path)
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not info.st_mode & 0o444 or not info.st_mode & 0o111 or not os.access(
            path, os.R_OK | os.X_OK, effective_ids=True
        ):
            raise ValueError("directory requires read and search permission")
        return [info.st_dev, info.st_ino, info.st_mode]
    finally:
        os.close(fd)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def declaration(data):
    values = json.loads(data, object_pairs_hook=unique_object)
    if not isinstance(values, dict) or set(values) != {"files", "directories", "executables"}:
        raise ValueError("manifest requires files, directories and executables arrays")
    if any(not isinstance(items, list) or len(items) > 128 for items in values.values()):
        raise ValueError("each prerequisite array permits at most 128 entries")
    for item in values["files"]:
        if (not isinstance(item, dict) or set(item) - {"path", "sha256"}
                or not isinstance(item.get("path"), str) or not item["path"]):
            raise ValueError("file entries require a path and optional sha256")
        if "sha256" in item and (not isinstance(item["sha256"], str)
                                or not re.fullmatch("[a-f0-9]{64}", item["sha256"])):
            raise ValueError("sha256 must contain 64 lowercase hexadecimal digits")
    if any(not isinstance(item, str) or not item for item in values["directories"]):
        raise ValueError("directory entries require path strings")
    if any(not isinstance(item, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]{0,127}", item)
           for item in values["executables"]):
        raise ValueError("executable entries require bare names")
    for entries in ([item["path"] for item in values["files"]],
                    values["directories"], values["executables"]):
        if len(set(entries)) != len(entries):
            raise ValueError("duplicate prerequisite")
    return values


def executable(name):
    # Relative PATH entries could resolve differently in the supervisor and worker.
    search = os.pathsep.join(entry for entry in os.get_exec_path() if os.path.isabs(entry))
    location = shutil.which(name, path=search) if search else None
    if not location:
        raise ValueError("required executable unavailable on absolute PATH")
    path = Path(location).resolve(strict=True)
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or not os.access(path, os.X_OK, effective_ids=True):
        raise ValueError("expected an executable regular file")
    return [str(path), fingerprint(info)]


def admit(workdir, prompt_path, manifest, expected=None):
    checks = {}
    last = "job request received"

    def verify(label, resource, operation):
        nonlocal last
        try:
            value = operation()
            identity = digest(value) if isinstance(value, bytes) else value
            if expected is not None and expected.get(label) != identity:
                raise ValueError("verified input changed since start")
            checks[label] = identity
        except (OSError, ValueError, RuntimeError) as error:
            raise Blocked(resource, error, last) from error
        last = f"verified {label}"
        return value

    verify("policy_sha256", POLICY, lambda: read_text_input(POLICY))
    values = {"files": [], "directories": [], "executables": []}
    if manifest is not None:
        manifest_data = verify("declaration_sha256", manifest, lambda: read_text_input(manifest, 65536))
        values = verify("declaration", manifest, lambda: declaration(manifest_data))
    prompt = verify("prompt_sha256", prompt_path, lambda: read_text_input(prompt_path))
    verify("workdir", workdir, lambda: directory(workdir))
    for item in values["files"]:
        path = Path(item["path"])

        def file_digest():
            actual = file_read(input_path(path))
            if "sha256" in item and actual != item["sha256"]:
                raise ValueError(f"expected SHA-256 {item['sha256']}, observed {actual}")
            return actual

        verify(f"file {path}", path, file_digest)
    for entry in values["directories"]:
        verify(f"directory {entry}", entry, lambda: directory(Path(entry)))
    for name in dict.fromkeys(["codex", *values["executables"]]):
        verify(f"executable {name}", name, lambda: executable(name))
    return checks, prompt


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save_status(job, status):
    with tempfile.NamedTemporaryFile(mode="w", dir=job, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(status, stream)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            temporary.replace(job / "status.json")
            sync_directory(job)
        finally:
            temporary.unlink(missing_ok=True)


def read_status(job):
    path = job / "status.json"
    try:
        status = json.loads(file_read(path, 8 * MAX_INPUT, atomic_snapshot=True))
        if (not isinstance(status, dict) or status.get("job_id") != job.name
                or status.get("state") not in
                ("running", "succeeded", "failed", "interrupted", "lost")):
            raise ValueError("invalid job status record")
        return status
    except (OSError, ValueError, RecursionError) as error:
        raise Blocked(path, error, "located job directory") from error


def terminal(job, status, state, exit_code=None, reason=None):
    save_status(job, dict(status, state=state, exit_code=exit_code,
                          finished_at=utc_now(), reason=reason))


def job_directory(job_id):
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise ValueError("invalid job ID")
    job = JOB_ROOT / job_id
    if scoped(job) != job or not job.is_dir():
        raise ValueError("invalid job directory")
    return job


def valid_session_id(value):
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def native_result(path):
    """Summarize native execution events, without inferring engineering acceptance."""
    result = dict(native_session_id=None, native_turn_state=None,
                  usage=None, event_parse_errors=0)
    if not path.exists():
        return result
    with path.open("rb") as events:
        for line in events:
            try:
                event = json.loads(line)
                if not isinstance(event, dict):
                    raise ValueError("expected event object")
            except (ValueError, UnicodeError, RecursionError):
                result["event_parse_errors"] += 1
                continue
            kind = event.get("type")
            if kind == "thread.started":
                session = event.get("thread_id")
                result["native_session_id"] = session if valid_session_id(session) else None
            elif kind in ("turn.completed", "turn.failed"):
                result["native_turn_state"] = kind.removeprefix("turn.")
                usage = event.get("usage")
                if isinstance(usage, dict):
                    result["usage"] = {k: v for k, v in usage.items()
                                       if type(v) is int and v >= 0}
    return result


def image_inputs(image_ids, expected=None):
    if len(image_ids) > artifact.BATCH_LIMIT or len(set(image_ids)) != len(image_ids):
        raise Blocked("images", "expected at most 32 distinct artifact IDs", "managed job admission")
    identities, paths = [], []
    for artifact_id in image_ids:
        try:
            identity, path = artifact.load(artifact_id, BUILD_ROOT)
            if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                raise ValueError("expected a supported image filename extension")
        except (OSError, ValueError, RecursionError) as error:
            raise Blocked(artifact_id, error, "verified managed job inputs") from error
        identities.append(identity)
        paths.append(path)
    if expected is not None and identities != expected:
        raise Blocked("images", "attachment identity changed", "verified managed job inputs")
    return identities, paths


def start(workdir, prompt_file, manifest=None, resume_session=None, image_ids=()):
    if workdir != REPO:
        raise Blocked(workdir, "workdir must be the canonical checkout", "managed job admission")
    if resume_session is not None and not valid_session_id(resume_session):
        raise Blocked("resume session", "expected canonical session UUID", "managed job admission")
    for path in (prompt_file, manifest):
        if path is not None and not path.is_relative_to(BUILD_ROOT):
            raise Blocked(path, "job inputs must be under the canonical build root", "managed job admission")
    if resume_session is not None and image_ids:
        raise Blocked("images", "attachments require a new session", "managed job admission")
    checks, prompt = admit(workdir, prompt_file, manifest)
    images, _ = image_inputs(image_ids)
    JOB_ROOT.mkdir(mode=0o700, exist_ok=True)
    if scoped(JOB_ROOT) != JOB_ROOT:
        raise ValueError("invalid job store")
    sync_directory(JOB_ROOT.parent)

    job_id = uuid.uuid4().hex
    job = JOB_ROOT / job_id
    job.mkdir(mode=0o700)
    sync_directory(JOB_ROOT)
    fd = os.open(job / "prompt.txt", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o400)
    with os.fdopen(fd, "wb") as stream:
        stream.write(prompt)
        stream.flush()
        os.fsync(stream.fileno())

    lock = os.open(job / "supervisor.lock", os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        status = dict(job_id=job_id, workdir=str(workdir), state="running",
                      created_at=utc_now(), started_at=None, finished_at=None,
                      exit_code=None, reason=None, engineering_outcome=None,
                      infrastructure_verdict=None, infrastructure_blocker=None,
                      policy_sha256=checks["policy_sha256"], admission=checks,
                      prompt_source=str(prompt_file),
                      prerequisite_manifest=str(manifest) if manifest is not None else None,
                      resume_session=resume_session)
        if images:
            status["attachments"] = images
        fd = os.open(job / "codex.log", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as log:
            save_status(job, status)
            try:
                subprocess.Popen(
                    [sys.executable, str(SCRIPT), "_supervise", job_id, str(lock)],
                    stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                    cwd=SCRIPT.parent, start_new_session=True, pass_fds=(lock,),
                )
            except OSError as error:
                blocker = Blocked(SCRIPT, error, "saved admission record")
                terminal(job, blocked_status(status, blocker.details), "interrupted",
                         reason="supervisor_start_failed")
                blocker.details["job_id"] = job_id
                raise blocker from error
    finally:
        # Closing preserves the lock on the supervisor's inherited descriptor.
        os.close(lock)
    return job_id


def blocked_status(status, details):
    return dict(status, infrastructure_verdict="INFRASTRUCTURE_BLOCKED",
                infrastructure_blocker=details)


def supervise(job_id, lock):
    job = job_directory(job_id)
    try:
        status = read_status(job)
        resource = job / "status.json"
        last = "read job status"
        report = job / "final-message.txt"
        try:
            if not isinstance(status["admission"], dict):
                raise ValueError("missing or malformed admission record")
            workdir = Path(status["workdir"])
            manifest = status["prerequisite_manifest"]
            checks, prompt = admit(
                workdir, Path(status["prompt_source"]), Path(manifest) if manifest else None,
                expected=status["admission"],
            )
            resource = job / "prompt.txt"
            with os.fdopen(os.open(resource, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW),
                           "rb") as snapshot:
                if not stat.S_ISREG(os.fstat(snapshot.fileno()).st_mode):
                    raise ValueError("stored instructions must be a regular file")
                if snapshot.read(len(prompt) + 1) != prompt:
                    raise ValueError("stored instructions differ from verified inputs")
                snapshot.seek(0)
                resource = checks["executable codex"][0]
                last = "reverified admission and stored instructions"
                resume = status.get("resume_session")
                attachments = status.get("attachments", [])
                if resume and attachments:
                    raise ValueError("attachments require a new session")
                _, images = image_inputs([item["id"] for item in attachments], attachments)
                status["started_at"] = utc_now()
                save_status(job, status)
                command = [resource, "exec", *(["resume"] if resume else []),
                           *CODEX[2:-1], "--json", "--output-last-message", str(report)]
                for image in images:
                    command.append(f"--image={image}")
                if images:
                    command.append("--")
                if resume:
                    command.append(resume)
                with (job / "events.jsonl").open("xb") as events:
                    process = subprocess.Popen(command + ["-"], stdin=snapshot,
                                               stdout=events, cwd=workdir)
        except (OSError, ValueError, KeyError, TypeError) as error:
            blocker = error if isinstance(error, Blocked) else Blocked(resource, error, last)
            terminal(job, blocked_status(status, blocker.details), "interrupted",
                     reason="codex_start_failed")
            return
        exit_code = process.wait()
        state = "succeeded" if exit_code == 0 else "failed"
        reason = "codex_exit_nonzero" if exit_code else None
        try:
            os.fsync(sys.stdout.fileno())
            with (job / "events.jsonl").open("rb") as events:
                os.fsync(events.fileno())
            status.update(native_result(job / "events.jsonl"))
        except OSError as error:
            status = blocked_status(status, Blocked(job / "codex.log", error,
                                                    "collected Codex exit code").details)
            terminal(job, status, state, exit_code, "log_sync_failed")
            return
        if exit_code == 0 and (not report.is_file() or report.stat().st_size == 0):
            status = blocked_status(status, Blocked(
                report, "native final message missing", "collected execution result").details)
            reason = "missing_final_message"
        elif exit_code == 0:
            error = None
            if status["event_parse_errors"]:
                reason, error = "native_completion_unverified", "malformed native events"
            elif status["native_turn_state"] != "completed":
                reason, error = "native_completion_unverified", "completed native turn missing"
            elif status["native_session_id"] is None:
                reason, error = "native_session_unverified", "valid native session ID missing"
            elif resume and status["native_session_id"] != resume:
                reason, error = "native_session_unverified", "native session ID differs from requested resume ID"
            if error:
                status = blocked_status(status, Blocked(
                    job / "events.jsonl", error, "collected execution result").details)
        terminal(job, status, state, exit_code, reason)
    finally:
        os.close(lock)


def status_for(job, *, include_events=True):
    lock_path = job / "supervisor.lock"
    try:
        lock = os.open(lock_path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError as error:
        raise Blocked(lock_path, error, "located job directory") from error
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno not in (errno.EACCES, errno.EAGAIN):
                raise Blocked(lock_path, error, "opened supervisor lock") from error
            return read_status(job)
        status = read_status(job)
        if status["state"] == "running":
            lost = dict(status, state="lost", reason="supervisor_exited_without_result")
            if include_events:
                lost.update(native_result(job / "events.jsonl"))
            return blocked_status(lost, Blocked(
                job / "supervisor.lock", "supervisor exited without recording a result",
                "read last stored job status",
            ).details)
        return status
    finally:
        os.close(lock)


MAX_WAIT = 170
MESSAGE_LIMIT = 4096


def wait_timeout(value):
    seconds = float(value)
    if not 0 <= seconds <= MAX_WAIT:
        raise argparse.ArgumentTypeError(f"timeout must be between 0 and {MAX_WAIT} seconds")
    return seconds


def final_message(job):
    path = job / "final-message.txt"
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    except FileNotFoundError:
        return "", False
    with os.fdopen(fd, "rb", buffering=0) as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("expected a regular final message file")
        data = stream.read(MESSAGE_LIMIT + 1)
    return data[:MESSAGE_LIMIT].decode("utf-8", errors="ignore"), len(data) > MESSAGE_LIMIT


def wait_for_job(job, timeout):
    start = time.monotonic()
    deadline = start + timeout
    while True:
        status = status_for(job, include_events=False)
        now = time.monotonic()
        if status["state"] != "running" or now >= deadline:
            break
        time.sleep(min(0.25, deadline - now))

    result = dict(job_id=job.name, state=status["state"], elapsed_seconds=round(now - start, 3))
    if status["state"] != "running":
        message, truncated = final_message(job)
        result.update(exit_code=status.get("exit_code"), final_message=message,
                      final_message_truncated=truncated)
    return result


def tail(job, byte_count):
    if not 1 <= byte_count <= MAX_TAIL_BYTES:
        raise ValueError("tail size must be between 1 and 1048576 bytes")
    source = job / "events.jsonl"
    if not source.is_file():
        source = job / "codex.log"
    with source.open("rb") as log:
        end = log.seek(0, os.SEEK_END)
        log.seek(max(0, end - byte_count))
        data = log.read(min(end, byte_count))
    return {"source": source.name, "tail": data.decode("utf-8", errors="replace"),
            "bytes": len(data)}


def image_list(value):
    try:
        if len(value) > 4096:
            raise ValueError
        ids = json.loads(value)
        if not isinstance(ids, list) or not 1 <= len(ids) <= artifact.BATCH_LIMIT:
            raise ValueError
        return [artifact.identifier(item) for item in ids]
    except (ValueError, RecursionError):
        raise argparse.ArgumentTypeError("expected a JSON list of 1 to 32 artifact IDs") from None


def main():
    # Internal supervisor entry point receives the inherited lock descriptor.
    if len(sys.argv) == 4 and sys.argv[1] == "_supervise":
        try:
            supervise(sys.argv[2], int(sys.argv[3]))
        except (OSError, ValueError) as error:
            blocker = error if isinstance(error, Blocked) else Blocked(
                "supervisor", error, "received supervisor request"
            )
            print("INFRASTRUCTURE_BLOCKED " + json.dumps(
                dict(blocker.details, job_id=sys.argv[2])
            ), file=sys.stderr)
            return 2
        return 0

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    launch = commands.add_parser("start")
    launch.add_argument("--workdir", type=Path)
    launch.add_argument("--prompt-file", type=Path)
    launch.add_argument("--prerequisites", type=Path)
    launch.add_argument("--resume", metavar="SESSION_UUID")
    image_args = launch.add_mutually_exclusive_group()
    image_args.add_argument("--image", action="append", default=[], metavar="ARTIFACT_ID")
    image_args.add_argument("--image-list", metavar="JSON_ARRAY", type=image_list)
    for name in ("status", "result", "tail", "wait"):
        command = commands.add_parser(name)
        command.add_argument("job_id")
        if name == "tail":
            command.add_argument("--bytes", type=int, default=8192)
        elif name == "wait":
            command.add_argument("--timeout", type=wait_timeout, default=MAX_WAIT, metavar="SECONDS")
    args = parser.parse_args()
    resource = JOB_ROOT
    last = "parsed launcher request"
    try:
        if args.command == "start":
            for name, value in (("--workdir", args.workdir), ("--prompt-file", args.prompt_file)):
                if value is None:
                    raise Blocked(name, "required start argument is missing", last)
            print(start(args.workdir, args.prompt_file, args.prerequisites, args.resume,
                        args.image if args.image_list is None else args.image_list))
        else:
            resource = JOB_ROOT / args.job_id
            job = job_directory(args.job_id)
            resource = job / ("codex.log" if args.command == "tail" else "status.json")
            if args.command == "wait":
                print(json.dumps(wait_for_job(job, args.timeout), separators=(",", ":")))
                return 0
            result = tail(job, args.bytes) if args.command == "tail" else status_for(job)
            if args.command == "tail":
                result["job_id"] = args.job_id
            else:
                result.pop("workdir", None)
                for key in ("admission", "prompt_source", "prerequisite_manifest"):
                    result.pop(key, None)
                if args.command == "result":
                    result["log_file"] = "codex.log"
                    for key, name in (("events_file", "events.jsonl"),
                                      ("final_message_file", "final-message.txt")):
                        if (job / name).is_file():
                            result[key] = name
            if result.get("infrastructure_verdict") == "INFRASTRUCTURE_BLOCKED":
                print("INFRASTRUCTURE_BLOCKED " + json.dumps(
                    dict(result["infrastructure_blocker"], job_id=args.job_id)
                ), file=sys.stderr)
                print(json.dumps(result))
                return 2
            print(json.dumps(result))
    except (OSError, ValueError) as error:
        blocker = error if isinstance(error, Blocked) else Blocked(resource, error, last)
        print("INFRASTRUCTURE_BLOCKED " + json.dumps(blocker.details), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
