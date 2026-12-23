"""Bounded file exchange in the canonical development build directory."""

import argparse
import base64
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time

BUILD = Path(__file__).resolve().parents[1] / "build"
FILE_LIMIT = 16 << 20
MAX_FILE_LIMIT = 24 << 20
STORE_LIMIT = 256 << 20
ITEM_LIMIT = 128
BATCH_LIMIT = 32
UPLOAD = 2250
DOWNLOAD = 12000
EXPIRY = 24 * 3600
STREAM_BLOCK = 64 << 10
DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


class StoreQuota(ValueError):
    pass


def configured_bytes(key, default, minimum, maximum):
    value = os.getenv(key)
    if value is None:
        return default
    if not re.fullmatch(r"[1-9][0-9]{0,9}", value) or not minimum <= int(value) <= maximum:
        raise ValueError(f"invalid {key}")
    return int(value)


@contextmanager
def directory(path, parent=None):
    fd = os.open(path, DIR, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


@contextmanager
def regular(parent, name, flags=os.O_RDONLY, *, links=1):
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=parent)
    with os.fdopen(fd, "rb" if flags == os.O_RDONLY else "r+b") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != links:
            raise ValueError("unexpected file type or hard link count")
        yield stream


def read(parent, name, limit):
    with regular(parent, name) as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("file exceeds size limit")
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("expected 64 lowercase hexadecimal digits")
    return value


def basename(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}", value):
        raise ValueError("expected a simple basename of at most 96 characters")
    return value


def manifest(item):
    if not isinstance(item, dict) or set(item) != {"name", "size", "sha256"}:
        raise ValueError("expected name, size and sha256")
    basename(item["name"])
    identifier(item["sha256"])
    if type(item["size"]) is not int or not 0 <= item["size"] <= MAX_FILE_LIMIT:
        raise ValueError("invalid artifact size")
    return item


def encode(item):
    return json.dumps(item, sort_keys=True, separators=(",", ":")).encode()


def decode(data):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("duplicate JSON key")
        return result
    return json.loads(data, object_pairs_hook=unique)


def metadata(fd, artifact_id):
    item = manifest(decode(read(fd, "manifest.json", 512)))
    if sha(encode(item)) != artifact_id:
        raise ValueError("manifest does not match artifact ID")
    return item


def write_new(fd, name, data):
    with regular(fd, name, os.O_RDWR | os.O_CREAT | os.O_EXCL) as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def check(data, item):
    if len(data) != item["size"] or sha(data) != item["sha256"]:
        raise ValueError("artifact size or SHA-256 mismatch")
    return data


def exists(fd, name):
    try:
        os.stat(name, dir_fd=fd, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def published(item):
    return "file-" + item["name"]


def discard(root, artifact_id, fd):
    # Only remove helper-owned staging names. Unlinking never follows symlinks.
    for name in ("partial", "receive.tmp", "manifest.tmp", "manifest.json"):
        if exists(fd, name):
            os.unlink(name, dir_fd=fd)
    os.rmdir(artifact_id, dir_fd=root)


def inventory(root):
    count = total = 0
    for artifact_id in os.listdir(root):
        identifier(artifact_id)
        with directory(artifact_id, root) as fd:
            names = os.listdir(fd)
            finals = [name for name in names if name.startswith("file-")]
            newest = max([os.fstat(fd).st_mtime, *(
                os.stat(name, dir_fd=fd, follow_symlinks=False).st_mtime for name in names
            )])
            if not finals and time.time() - newest >= EXPIRY:
                discard(root, artifact_id, fd)
                continue
            count += 1
            if "manifest.json" in names:
                item = metadata(fd, artifact_id)
                total += item["size"]
                if published(item) in names:
                    recover_publication(fd, item, names)
                elif "receive.tmp" in names:
                    # The exclusive store lock rules out an active receiver.
                    with regular(fd, "receive.tmp"):
                        os.unlink("receive.tmp", dir_fd=fd)
                    os.fsync(fd)
    return count, total


@contextmanager
def store(build, *, create=False):
    with directory(build) as base:
        if create:
            try:
                os.mkdir("artifacts", 0o700, dir_fd=base)
            except FileExistsError:
                pass
        with directory("artifacts", base) as fd:
            fcntl.flock(fd, fcntl.LOCK_EX if create else fcntl.LOCK_SH)
            yield fd


def begin(root, item):
    file_limit = configured_bytes("PANOLAB_ARTIFACT_FILE_BYTES", FILE_LIMIT, 1, MAX_FILE_LIMIT)
    store_limit = configured_bytes("PANOLAB_ARTIFACT_STORE_BYTES", STORE_LIMIT, file_limit, 1 << 30)
    if item["size"] > file_limit:
        raise ValueError("artifact exceeds configured file size")
    artifact_id = sha(encode(item))
    count, total = inventory(root)
    if exists(root, artifact_id):
        with directory(artifact_id, root) as fd:
            if exists(fd, "manifest.json"):
                if metadata(fd, artifact_id) != item:
                    raise ValueError("artifact identity conflict")
                return artifact_id
            discard(root, artifact_id, fd)
            count -= 1
    if count >= ITEM_LIMIT or total + item["size"] > store_limit:
        raise StoreQuota("artifact store quota exceeded")
    os.mkdir(artifact_id, 0o700, dir_fd=root)
    with directory(artifact_id, root) as fd:
        try:
            write_new(fd, "partial", b"")
            write_new(fd, "manifest.tmp", encode(item))
            os.rename("manifest.tmp", "manifest.json", src_dir_fd=fd, dst_dir_fd=fd)
            os.fsync(fd)
        except OSError:
            discard(root, artifact_id, fd)
            raise
    os.fsync(root)
    return artifact_id


def chunk(fd, item, offset, encoded):
    if len(encoded) > 3000:
        raise ValueError("upload base64 exceeds 3000 characters")
    data = base64.b64decode(encoded, validate=True)
    if (base64.b64encode(data).decode() != encoded or offset < 0 or offset % UPLOAD
            or not data or len(data) != min(UPLOAD, item["size"] - offset)):
        raise ValueError("invalid upload chunk size, offset or encoding")
    final = published(item)
    complete = exists(fd, final)
    with regular(fd, final if complete else "partial",
                 os.O_RDONLY if complete else os.O_RDWR) as stream:
        end = stream.seek(0, os.SEEK_END)
        if offset > end or end > item["size"]:
            raise ValueError("upload chunk is out of sequence or staging size is invalid")
        stream.seek(offset)
        previous = stream.read(len(data))
        if not data.startswith(previous) or (complete and previous != data):
            raise ValueError("upload retry differs from stored bytes")
        if len(previous) < len(data):
            stream.write(data[len(previous):])
            stream.flush()
            os.fsync(stream.fileno())
        end = max(end, offset + len(data))
        return end if end == item["size"] else end - end % UPLOAD


def complete(root, artifact_id, fd, item):
    final = published(item)
    if exists(fd, final):
        if not recover_publication(fd, item, os.listdir(fd)):
            with regular(fd, final) as stream:
                verify_stream(stream, item)
        return
    data = read(fd, "partial", MAX_FILE_LIMIT)
    if len(data) < item["size"]:
        raise ValueError("upload incomplete")
    try:
        check(data, item)
    except ValueError:
        discard(root, artifact_id, fd)
        raise
    os.link("partial", final, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
    os.fsync(fd)
    os.unlink("partial", dir_fd=fd)
    os.fsync(fd)


def verified(artifact_id, fd):
    item = metadata(fd, artifact_id)
    return item, check(read(fd, published(item), item["size"]), item)


def load(artifact_id, build=BUILD):
    identifier(artifact_id)
    with store(build) as root, directory(artifact_id, root) as fd:
        item = metadata(fd, artifact_id)
        with regular(fd, published(item)) as stream:
            verify_stream(stream, item)
    return dict(item, id=artifact_id), build / "artifacts" / artifact_id / published(item)


def publish_bytes(root, item, data):
    artifact_id = begin(root, item)
    with directory(artifact_id, root) as fd:
        if not exists(fd, published(item)):
            with regular(fd, "partial", os.O_RDWR) as stream:
                stream.write(data)
                stream.truncate()
                stream.flush()
                os.fsync(stream.fileno())
        complete(root, artifact_id, fd, item)
    return dict(item, id=artifact_id)


def verify_input(source, item, output=None):
    digest = hashlib.sha256()
    remaining = item["size"]
    while remaining:
        block = source.read(min(STREAM_BLOCK, remaining))
        if not block:
            raise ValueError("incomplete artifact stream")
        digest.update(block)
        if output is not None:
            output.write(block)
        remaining -= len(block)
    if source.read(1) or digest.hexdigest() != item["sha256"]:
        raise ValueError("artifact size or SHA-256 mismatch")


def verify_stream(stream, item):
    if os.fstat(stream.fileno()).st_size != item["size"]:
        raise ValueError("artifact size or SHA-256 mismatch")
    verify_input(stream, item)


def verify_staging_prefix(fd, name, complete, size):
    with regular(fd, name) as staged:
        remaining = os.fstat(staged.fileno()).st_size
        if remaining > size:
            raise ValueError("staging exceeds published artifact size")
        complete.seek(0)
        while remaining:
            block_size = min(STREAM_BLOCK, remaining)
            block = staged.read(block_size)
            if len(block) != block_size or complete.read(block_size) != block:
                raise ValueError("staging differs from verified artifact bytes")
            remaining -= block_size


def recover_publication(fd, item, names):
    staging = [name for name in ("partial", "receive.tmp") if name in names]
    if not staging:
        return False
    final = published(item)
    shared_partial = "partial" in staging and os.path.samestat(
        os.stat("partial", dir_fd=fd, follow_symlinks=False),
        os.stat(final, dir_fd=fd, follow_symlinks=False),
    )
    with regular(fd, final, links=2 if shared_partial else 1) as stream:
        verify_stream(stream, item)
        for name in staging:
            if name != "partial" or not shared_partial:
                verify_staging_prefix(fd, name, stream, item["size"])
    # Preserve the published name across a power loss before dropping any
    # staging name. Every removed byte is already present in the final file.
    os.fsync(fd)
    for name in staging:
        os.unlink(name, dir_fd=fd)
    os.fsync(fd)
    return True


def receive_stream(root, item, source):
    artifact_id = sha(encode(item))
    existed = exists(root, artifact_id)
    begin(root, item)
    with directory(artifact_id, root) as fd:
        final = published(item)
        if exists(fd, final):
            verify_input(source, item)
            with regular(fd, final) as stream:
                verify_stream(stream, item)
        else:
            try:
                with regular(fd, "receive.tmp", os.O_RDWR | os.O_CREAT | os.O_EXCL) as output:
                    verify_input(source, item, output)
                    if exists(fd, "partial"):
                        verify_staging_prefix(fd, "partial", output, item["size"])
                    output.flush()
                    os.fsync(output.fileno())
                os.rename("receive.tmp", final, src_dir_fd=fd, dst_dir_fd=fd)
                os.fsync(fd)
                if exists(fd, "partial"):
                    os.unlink("partial", dir_fd=fd)
                    os.fsync(fd)
            finally:
                if exists(fd, "receive.tmp"):
                    os.unlink("receive.tmp", dir_fd=fd)
                if not existed and not exists(fd, final):
                    discard(root, artifact_id, fd)
                    os.fsync(root)
    return dict(item, id=artifact_id)


def list_artifacts(root, after):
    ids = sorted(identifier(name) for name in os.listdir(root))
    page = [artifact_id for artifact_id in ids if not after or artifact_id > after]
    entries = []
    for artifact_id in page[:16]:
        with directory(artifact_id, root) as fd:
            if not exists(fd, "manifest.json"):
                continue
            item = metadata(fd, artifact_id)
            state = "published" if exists(fd, published(item)) else "pending"
            entries.append(dict(item, id=artifact_id, state=state))
    return {"artifacts": entries, "next_after": page[15] if len(page) > 16 else None}


def import_batch(root, directory_name, manifest_name):
    with directory(BUILD) as base, directory("artifact-inbox", base) as inbox, \
            directory(directory_name, inbox) as source:
        batch = decode(read(source, manifest_name, 8192))
        if not isinstance(batch, list) or not 1 <= len(batch) <= BATCH_LIMIT:
            raise ValueError("expected a batch array of 1 to 32 manifest entries")
        items = [manifest(item) for item in batch]
        names = {item["name"] for item in items}
        if len(names) != len(items) or manifest_name in names:
            raise ValueError("duplicate source name or manifest selected as payload")
        results = []
        for item in items:
            data = check(read(source, item["name"], item["size"]), item)
            results.append(publish_bytes(root, item, data))
    return {"artifacts": results}


def exchange(args):
    op = args.operation
    if op == "begin":
        item = manifest(dict(name=args.name, size=args.size, sha256=args.sha256))
        with store(BUILD, create=True) as root:
            return {"id": begin(root, item)}
    if op in {"receive", "receive-stream"}:
        source = sys.stdin.buffer
        header = source.readline(513)
        if len(header) > 512 or not header.endswith(b"\n"):
            raise ValueError("invalid artifact receive header")
        item = manifest(decode(header))
        if op == "receive-stream":
            try:
                with store(BUILD, create=True) as root:
                    return receive_stream(root, item, source)
            except StoreQuota:
                return {"ok": False, "error": "ATTACHMENT_STORE_QUOTA"}
        data = check(source.read(item["size"] + 1), item)
        with store(BUILD, create=True) as root:
            return publish_bytes(root, item, data)
    if op == "import":
        with store(BUILD, create=True) as root:
            return import_batch(root, basename(args.directory), basename(args.manifest))
    if op == "gc":
        with store(BUILD, create=True) as root:
            count, size = inventory(root)
            return {"items": count, "reserved_bytes": size}
    if op == "list":
        try:
            with store(BUILD) as root:
                return list_artifacts(root, args.after)
        except FileNotFoundError:
            if not (BUILD / "artifacts").exists():
                return {"artifacts": [], "next_after": None}
            raise
    artifact_id = identifier(args.id)
    if op == "abort":
        with store(BUILD, create=True) as root:
            if exists(root, artifact_id):
                with directory(artifact_id, root) as fd:
                    if any(name.startswith("file-") for name in os.listdir(fd)):
                        raise ValueError("cannot abort a published artifact")
                    discard(root, artifact_id, fd)
        return {"id": artifact_id, "aborted": True}
    with store(BUILD, create=op in {"put", "finish"}) as root, \
            directory(artifact_id, root) as fd:
        item = metadata(fd, artifact_id)
        result = dict(item, id=artifact_id)
        if op == "put":
            return {"id": artifact_id, "next_offset": chunk(fd, item, args.offset, args.data)}
        if op == "finish":
            complete(root, artifact_id, fd, item)
        elif op == "get-range":
            with regular(fd, published(item)) as stream:
                if not 0 <= args.offset <= item["size"] or os.fstat(stream.fileno()).st_size != item["size"]:
                    raise ValueError("invalid download offset or file size")
                if args.offset == 0:
                    verify_stream(stream, item)
                stream.seek(args.offset)
                part = stream.read(min(DOWNLOAD, item["size"] - args.offset))
                if len(part) != min(DOWNLOAD, item["size"] - args.offset):
                    raise ValueError("incomplete artifact file")
                result.update(offset=args.offset, next_offset=args.offset + len(part),
                              data=base64.b64encode(part).decode())
        else:
            _, data = verified(artifact_id, fd)
            if op == "get":
                if not 0 <= args.offset <= len(data):
                    raise ValueError("invalid download offset")
                part = data[args.offset:args.offset + DOWNLOAD]
                result.update(offset=args.offset, next_offset=args.offset + len(part),
                              data=base64.b64encode(part).decode())
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    start = commands.add_parser("begin")
    start.add_argument("name", type=basename)
    start.add_argument("size", type=int)
    start.add_argument("sha256", type=identifier)
    for operation in ("put", "finish", "abort", "info", "get", "get-range"):
        command = commands.add_parser(operation)
        command.add_argument("id", type=identifier)
        if operation in ("put", "get", "get-range"):
            command.add_argument("offset", type=int)
        if operation == "put":
            command.add_argument("data")
    local = commands.add_parser("import")
    local.add_argument("directory", type=basename)
    local.add_argument("manifest", type=basename)
    commands.add_parser("receive")
    commands.add_parser("receive-stream")
    commands.add_parser("list").add_argument("--after", type=identifier)
    commands.add_parser("gc")
    try:
        print(json.dumps(exchange(parser.parse_args())))
    except (OSError, ValueError, RecursionError) as error:
        print(f"artifact: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
