#!/usr/bin/env python3
"""Read and atomically advance the access-only refresh success journal.

The caller holds the refresh lock and must complete all deployment checks
before recording. Never infer a successful deployment from a live image.
"""
import datetime
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

IMAGE = re.compile(r"sha256:[0-9a-f]{64}\Z")
WORK = re.compile(r"git-autonomy-access-refresh\.[A-Za-z0-9]{8}\Z")
META = {"schema", "model_sha256", "project", "service", "container", "deployments"}


def load(path, private=False):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "r", encoding="utf-8") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("deployment record is not a regular file")
        if private and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ValueError("deployment journal must be owner-private")
        return json.load(stream)


def validate(seed, journal):
    if set(seed) != META or seed["schema"] != 1:
        raise ValueError("invalid baseline schema")
    if (seed["project"], seed["service"], seed["container"]) != (
        "panolab-native", "manager-consolidated", "panolab-direct-mcp-access"
    ) or not re.fullmatch(r"[0-9a-f]{64}", seed["model_sha256"]):
        raise ValueError("invalid baseline deployment scope")
    initial = seed["deployments"]
    if not isinstance(initial, list) or len(initial) != 1:
        raise ValueError("invalid initial deployment record")
    first = initial[0]
    if set(first) != {"image", "evidence"} or not IMAGE.fullmatch(first["image"]) or not first["evidence"]:
        raise ValueError("invalid initial deployment identity")
    if set(journal) != META or any(journal[key] != seed[key] for key in META - {"deployments"}):
        raise ValueError("deployment journal scope differs from baseline")
    history = journal["deployments"]
    if not isinstance(history, list) or history[:1] != initial:
        raise ValueError("deployment journal does not start at the recorded baseline")
    previous = first["image"]
    for entry in history[1:]:
        if (set(entry) != {"image", "previous_image", "work", "recorded_at"} or
            entry["previous_image"] != previous or not IMAGE.fullmatch(entry["image"]) or
            not WORK.fullmatch(entry["work"])):
            raise ValueError("invalid deployment journal chain")
        when = datetime.datetime.fromisoformat(entry["recorded_at"])
        if when.utcoffset() != datetime.timedelta(0):
            raise ValueError("deployment record timestamp must be UTC")
        previous = entry["image"]
    return previous


def read(journal_path, seed_path):
    seed = load(seed_path)
    try:
        journal = load(journal_path, private=True)
    except FileNotFoundError:
        journal = seed
    return journal, validate(seed, journal)


def record(journal_path, seed_path, old, new, work):
    journal, previous = read(journal_path, seed_path)
    if old != previous or not IMAGE.fullmatch(new) or not WORK.fullmatch(work):
        raise ValueError("invalid deployment transition")
    journal["deployments"].append({
        "previous_image": old, "image": new, "work": work,
        "recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    })
    path = Path(journal_path)
    fd, temporary = tempfile.mkstemp(prefix=".access-refresh-state.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(journal, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main(argv):
    if len(argv) == 3 and argv[2] == "read":
        print(read(argv[0], argv[1])[1])
    elif len(argv) == 6 and argv[2] == "record":
        record(argv[0], argv[1], *argv[3:])
    else:
        raise ValueError("expected JOURNAL BASELINE read | record OLD NEW WORK")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        sys.exit("Access refresh state rejected: " + str(exc))
