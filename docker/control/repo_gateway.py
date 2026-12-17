#!/usr/bin/env python3
"""Source-control gateway for one approved mounted laptop checkout.

Only allowlisted source files are reachable. Private media, auth data,
Docker socket and host shell operations are outside this gateway.
Its container user is owner-mapped by the rootless Compose overlay.
"""
import hashlib
import json
import re
import tomllib
import os
import pathlib
import socket
import stat
import subprocess
import tempfile
import threading

ROOT = pathlib.Path("/repo")
SOCKET = "/repo-rpc/panolab-git.sock"
ALLOWED = ("agent", "boards", "docker/control", "docker/ise14", "docker/modern",
           "docs", "host", "specs", "tests", "projects", "shared", "third_party", "research", "LICENSES")
ROOT_FILES = ("AGENTS.md", "README.md", "panolab-install.sh", "LICENSE", "Makefile")
CONFIG_FILES = ("host/compose.consolidated-access.yaml",
                "host/compose.consolidated-development.yaml", "host/compose.consolidated-ise.yaml")
LEGACY_DELETE_ONLY = ("docker/compose.git-push.yaml", "docker/compose.manage.yaml")
ROOT_SOURCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.(?:md|rst|txt|sh)")
DOCKER_RECIPE = re.compile(r"docker/(?:compose(?:\.[A-Za-z0-9_-]+)*\.ya?ml|Dockerfile(?:\.[A-Za-z0-9_-]+)*)")
PRIVATE_ROOTS = ("docker/private", "docker/ise14/installed")
SENSITIVE_SUFFIXES = (".key", ".pem", ".p12", ".pfx", ".lic")
MAX_FILE = 1024 * 1024
MAX_MESSAGE = 160
WORK_BRANCHES = ("development", "pmc", "applications", "anchor", "prp",
                 "openfpgaloader-pano-g2-rev-b", "platform")
APPROVED_BRANCHES = ("main",) + WORK_BRANCHES
OFL_BRANCH = "openfpgaloader-pano-g2-rev-b"
OFL_SNAPSHOT = "third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76"
OFL_MUTABLE_METADATA = (OFL_SNAPSHOT + "/files.sha256", OFL_SNAPSHOT + "/upstream.toml")
PROTECTED_SOURCE_ROOTS = ("third_party", "projects/rescue", "research", "build")
mutex = threading.Lock()

def git(*args, timeout=30, push_auth=False):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_GLOBAL="/dev/null",
               GIT_CONFIG_NOSYSTEM="1", GIT_LFS_SKIP_SMUDGE="1")
    # Only the explicitly approved push operation may request credentials.
    # The token file is mounted read-only only in the repo-git service.
    # Never pass it via Git arguments, remote URL, environment variables,
    # Git configs, stdout, logs, or source-control data.
    env["GIT_ASKPASS"] = ("/usr/local/bin/panolab-git-askpass"
                          if push_auth else "/bin/false")
    proc = subprocess.run(
        ["git", "-C", str(ROOT), "-c", "core.hooksPath=/dev/null",
         "-c", "core.fsmonitor=false", "-c", "protocol.file.allow=never",
         "-c", "credential.helper=", *args],
        capture_output=True, text=True, timeout=timeout, env=env)
    return {"ok": proc.returncode == 0, "exit_code": proc.returncode,
            "stdout": proc.stdout[-20000:], "stderr": proc.stderr[-2000:]}

def branch_ok():
    b = git("symbolic-ref", "--quiet", "--short", "HEAD")
    branch = b["stdout"].strip() if b["ok"] else ""
    if branch not in APPROVED_BRANCHES:
        raise ValueError("current branch is not approved")
    return branch

def origin_ok():
    r = git("remote", "get-url", "origin")
    allowed = ("https://github.com/sirchuckalot/panolab-direct",
               "https://github.com/sirchuckalot/panolab-direct.git",
               "git@github.com:sirchuckalot/panolab-direct.git")
    if not r["ok"] or r["stdout"].strip() not in allowed:
        raise ValueError("unexpected Git origin; refusing remote operation")

def work_branch():
    branch = branch_ok()
    if branch not in WORK_BRANCHES:
        raise ValueError("main is protected from direct source mutation")
    return branch

def require_clean():
    dirty = git("status", "--porcelain=v1", "--untracked-files=all")
    if not dirty["ok"] or dirty["stdout"]:
        raise ValueError("working tree must be clean; commit and publish selected work first")

def checked_git(*args, timeout=30):
    result = git(*args, timeout=timeout)
    if not result["ok"]:
        raise ValueError("Git operation failed: " + args[0])
    return result["stdout"].strip()

def approved_target(branch, writable=False):
    if branch not in (WORK_BRANCHES if writable else APPROVED_BRANCHES):
        raise ValueError("branch is not approved")
    return branch

def remote_head(branch):
    approved_target(branch)
    origin_ok()
    ref = "refs/heads/" + branch
    result = git("ls-remote", "--exit-code", "origin", ref, timeout=30)
    if result["exit_code"] == 2:
        return None
    if not result["ok"]:
        raise ValueError("cannot verify published branch")
    rows = result["stdout"].strip().splitlines()
    if len(rows) != 1:
        raise ValueError("unexpected remote branch response")
    sha, actual = rows[0].split("\t")
    if actual != ref or len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha):
        raise ValueError("unexpected remote revision")
    return sha

def local_head(branch):
    approved_target(branch)
    result = git("show-ref", "--verify", "--hash", "refs/heads/" + branch)
    if result["exit_code"] == 1:
        return None
    if not result["ok"]:
        # show-ref can return 128 for a missing ref on older Git.
        absent = git("show-ref", "--verify", "--quiet", "refs/heads/" + branch)
        if absent["exit_code"] == 1:
            return None
        raise ValueError("cannot verify local branch")
    return result["stdout"].strip()

def require_published():
    require_clean()
    branch = branch_ok()
    head = checked_git("rev-parse", "HEAD")
    if remote_head(branch) != head:
        raise ValueError("current branch is not synchronized with GitHub; publish or sync first")
    return branch, head

def branches():
    origin_ok()
    result = []
    # Read only the explicitly approved refs, never arbitrary refspecs.
    for name in APPROVED_BRANCHES:
        result.append({"branch": name, "local": local_head(name), "remote": remote_head(name),
                       "writable": name in WORK_BRANCHES})
    return {"current": branch_ok(), "branches": result}

def create_branch(branch):
    approved_target(branch, writable=True)
    if branch == "prp":
        raise ValueError("PRP must be established from the owner-approved PMC revision; use branch switch")
    if branch == "openfpgaloader-pano-g2-rev-b":
        raise ValueError("OFL must be established from the owner-approved PRP revision; use branch switch")
    if branch == "platform":
        raise ValueError("Platform must be established from the owner-approved OFL revision; use owner-local admission")
    current, head = require_published()
    if current != "development" or branch == "development":
        raise ValueError("new work branches must start at synchronized development")
    if local_head(branch) is not None or remote_head(branch) is not None:
        raise ValueError("branch already exists; use branch switch")
    checked_git("switch", "--no-overwrite-ignore", "--no-guess", "-c", branch, head)
    return {"ok": True, "branch": branch, "head": head, "published": False}

def switch_branch(branch):
    approved_target(branch)
    current, head = require_published()
    if branch == current:
        return {"ok": True, "branch": current, "head": head}
    remote = remote_head(branch)
    if remote is None:
        raise ValueError("target branch is not published; use branch create for a new branch")
    # Fetch only the selected approved ref. Check the exact fetched revision.
    checked_git("fetch", "--no-tags", "origin", "refs/heads/" + branch, timeout=90)
    if checked_git("rev-parse", "FETCH_HEAD") != remote:
        raise ValueError("target branch changed during fetch; no checkout changes")
    local = local_head(branch)
    if local is not None:
        if not git("merge-base", "--is-ancestor", local, remote)["ok"]:
            raise ValueError("target has unpublished or divergent history; no checkout changes")
        checked_git("switch", "--no-guess", "--no-overwrite-ignore", branch)
        if local != remote:
            checked_git("merge", "--ff-only", "--no-overwrite-ignore", remote, timeout=60)
    else:
        checked_git("switch", "--no-guess", "--no-overwrite-ignore", "-c", branch, remote)
    if checked_git("rev-parse", "HEAD") != remote:
        raise ValueError("checkout did not reach verified target")
    require_clean()
    return {"ok": True, "branch": branch, "head": remote}

def safe_path(raw, directory=False, allow_legacy_deletion=False):
    if not isinstance(raw, str) or not raw or len(raw) > 240:
        raise ValueError("invalid path")
    if any(ord(c) < 32 or ord(c) == 127 for c in raw) or "\\" in raw or raw.startswith("/"):
        raise ValueError("unsafe path")
    parts = raw.split("/")
    if any(p in ("", ".", "..") or p.startswith(".") for p in parts):
        raise ValueError("hidden/traversal path refused")
    if any(raw == p or raw.startswith(p + "/") for p in PRIVATE_ROOTS):
        raise ValueError("private path refused")
    legacy = raw in LEGACY_DELETE_ONLY
    permitted = (allow_legacy_deletion if legacy else
                 raw in ROOT_FILES or raw in CONFIG_FILES or ROOT_SOURCE.fullmatch(raw)
                 or DOCKER_RECIPE.fullmatch(raw)
                 or any(raw == p or raw.startswith(p + "/") for p in ALLOWED))
    if not permitted:
        raise ValueError("path not in approved source tree")
    if raw.lower().endswith(SENSITIVE_SUFFIXES) or pathlib.PurePosixPath(raw).name in ("auth.json", ".env"):
        raise ValueError("secret-looking source path refused")
    path = ROOT
    for component in parts:
        path /= component
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode):
            raise ValueError("symlinks are not accepted")
    if legacy and path.exists():
        raise ValueError("legacy path is eligible only as a tracked deletion")
    if not directory and raw in ALLOWED:
        raise ValueError("expected file rather than directory")
    return path

def list_files(path):
    if path in ("", "."):
        candidates = set(ROOT_FILES + CONFIG_FILES + ALLOWED)
        candidates.update(p.name for p in ROOT.iterdir() if ROOT_SOURCE.fullmatch(p.name))
        docker = ROOT / "docker"
        if not docker.is_symlink() and docker.is_dir():
            candidates.update("docker/" + p.name for p in docker.iterdir()
                              if DOCKER_RECIPE.fullmatch("docker/" + p.name))
        entries = []
        for name in sorted(candidates):
            try:
                candidate = safe_path(name, directory=True)
            except ValueError:
                continue
            directory = name in ALLOWED
            exists = candidate.is_dir() if directory else candidate.is_file()
            if exists:
                entries.append({"name": name, "directory": directory})
        return {"entries": entries}
    p = safe_path(path, directory=True)
    if not p.is_dir():
        raise ValueError("not an approved directory")
    out = []
    for e in sorted(p.iterdir(), key=lambda x: x.name):
        child = path + "/" + e.name
        try:
            safe_path(child, directory=True)
        except ValueError:
            continue
        out.append({"name": e.name, "directory": e.is_dir()})
        if len(out) == 150:
            break
    return {"entries": out}

def markdown_headings(lines):
    fence = None
    for index, raw in enumerate(lines):
        line = raw.rstrip("\r\n")
        if fence:
            if re.fullmatch(r" {0,3}" + fence + r"[ \t]*", line):
                fence = None
            continue
        opening = re.match(r" {0,3}(`{3,}(?!`)(?=[^`]*$)|~{3,})", line)
        if opening:
            marker = opening[1]
            fence = marker[0] + "{%d,}" % len(marker)
            continue
        match = re.fullmatch(r" {0,3}(#{1,6})(?:[ \t].*)?", line)
        if match:
            yield index, len(match[1]), line


def read_file(path, heading=None):
    p = safe_path(path)
    st = p.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_FILE:
        raise ValueError("not a regular file or too large")
    data = p.read_bytes()
    if len(data) > MAX_FILE:
        raise ValueError("file too large")
    content = data.decode("utf-8")
    if heading is None:
        return {"path": path, "content": content}
    if not isinstance(heading, str) or not path.lower().endswith(".md"):
        raise ValueError("expected a Markdown heading")
    commit = checked_git("rev-parse", "--verify", "HEAD")
    blob = checked_git("rev-parse", "--verify", commit + ":" + path)
    # Compare the bytes being returned, independent of index state and Git filters.
    header = b"blob %d\0" % len(data)
    digest = hashlib.sha256 if len(blob) == 64 else hashlib.sha1
    if digest(header + data).hexdigest() != blob:
        raise ValueError("file differs from committed bytes")
    lines = re.findall(r"[^\r\n]*(?:\r\n?|\n)|[^\r\n]+$", content)
    headings = list(markdown_headings(lines))
    matches = [(i, depth) for i, depth, title in headings if title == heading]
    if len(matches) != 1:
        raise ValueError("missing or ambiguous Markdown heading")
    start, depth = matches[0]
    end = next((i for i, level, _ in headings if i > start and level <= depth), len(lines))
    section = "".join(lines[start:end])
    if len(section.encode("utf-8")) > 65536:
        raise ValueError("section too large")
    return {"path": path, "commit": commit, "sha256": hashlib.sha256(data).hexdigest(),
            "heading": heading, "start_line": start + 1, "end_line": end, "content": section}

def ofl_mutable_path(path):
    """Only the selected upstream source and its current integrity record."""
    if not isinstance(path, str) or re.fullmatch(r"[A-Za-z0-9_.+/-]+", path) is None:
        return False
    if path in OFL_MUTABLE_METADATA:
        return True
    if not path.startswith(OFL_SNAPSHOT + "/src/"):
        return False
    name = pathlib.PurePosixPath(path)
    return name.name == "Makefile" or name.suffix in {
        ".c", ".cpp", ".h", ".hpp", ".v", ".vh", ".ucf", ".py",
        ".cmake", ".rules", ".md", ".txt", ".in", ".rst", ".sh",
    }

def authorize_source_mutation(path, branch):
    if any(path == p or path.startswith(p + "/") for p in PROTECTED_SOURCE_ROOTS):
        if branch not in (OFL_BRANCH, "platform") or not ofl_mutable_path(path):
            raise ValueError("PROTECTED_OR_GENERATED_PATH")
    ignored = git("check-ignore", "--no-index", "--quiet", "--", path)
    if ignored["exit_code"] == 0:
        raise ValueError("PROTECTED_OR_GENERATED_PATH")
    if ignored["exit_code"] != 1:
        raise ValueError("cannot verify Git ignore rules")

def verify_ofl_commit(paths):
    """Fail before staging an incomplete or misrepresented source revision.

    The gateway uses only its own trusted code and standard-library parsers,
    never imports executable code from the writable checkout.
    """
    root = ROOT / OFL_SNAPSHOT
    meta_path = OFL_MUTABLE_METADATA[1]
    before = tomllib.loads(checked_git("show", "HEAD:" + meta_path))
    current = tomllib.loads(safe_path(meta_path).read_text())
    mutable = {"file_count", "file_manifest_sha256",
               "local_modifications", "local_base_commit"}
    if ({k: v for k, v in before.items() if k not in mutable} !=
            {k: v for k, v in current.items() if k not in mutable}):
        raise ValueError("OFL pristine source identity and license are immutable")
    if (current.get("local_modifications") is not True or
            current.get("local_base_commit") != "70ec1d1abc3ba87b331f122833a86b5e2e01212c"):
        raise ValueError("OFL modified source must identify its pristine import")
    def digest(path):
        if path.is_symlink() or not path.is_file():
            raise ValueError("OFL source manifest contains an unsafe entry")
        return hashlib.sha256(path.read_bytes()).hexdigest()
    if current.get("license_file") != "LICENSE" or digest(root / "LICENSE") != current.get("license_sha256"):
        raise ValueError("OFL original license mismatch")
    manifest = safe_path(OFL_MUTABLE_METADATA[0])
    if digest(manifest) != current.get("file_manifest_sha256"):
        raise ValueError("OFL source manifest digest mismatch")
    expected = {}
    for line in manifest.read_text().splitlines():
        sha, sep, rel = line.partition("  ")
        if (not sep or not re.fullmatch(r"[0-9a-f]{64}", sha) or
                rel in expected or not ofl_mutable_path(OFL_SNAPSHOT + "/src/" + rel)):
            raise ValueError("OFL invalid source manifest")
        safe_path(OFL_SNAPSHOT + "/src/" + rel)
        expected[rel] = sha
    src = root / "src"
    actual = {}
    for item in src.rglob("*"):
        if item.is_symlink():
            raise ValueError("OFL source symlink is not permitted")
        if item.is_file():
            actual[item.relative_to(src).as_posix()] = digest(item)
        elif not item.is_dir():
            raise ValueError("OFL nonregular source is not permitted")
    if actual != expected or len(actual) != current.get("file_count"):
        raise ValueError("OFL source integrity mismatch; refresh manifest before commit")
    # A snapshot modification and its metadata must be published together.
    # Explicit-file commits retain the existing 20-file bound.
    def names(*args):
        result = git(*args)
        if not result["ok"] or len(result["stdout"]) >= 20000:
            raise ValueError("Cannot inspect complete OFL source changes")
        return set(filter(None, result["stdout"].split(chr(0))))
    changed = names("diff", "--name-only", "-z", "HEAD", "--", OFL_SNAPSHOT)
    changed |= names("ls-files", "--others", "--exclude-standard", "-z", "--", OFL_SNAPSHOT)
    selected = {p for p in paths if p.startswith(OFL_SNAPSHOT + "/")}
    if changed != selected or not set(OFL_MUTABLE_METADATA) <= selected:
        raise ValueError("Select all changed OFL source and metadata paths together")

def write_file(path, content):
    branch = work_branch()
    p = safe_path(path)
    authorize_source_mutation(path, branch)
    if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_FILE:
        raise ValueError("text exceeds 1 MiB")
    if not p.parent.is_dir():
        raise ValueError("create parent directory through reviewed source change first")
    if p.exists() and (not stat.S_ISREG(p.lstat().st_mode) or p.stat().st_size > MAX_FILE):
        raise ValueError("existing file is unsafe or too large")
    fd, tmp = tempfile.mkstemp(prefix=".panolab-", dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content.encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, (p.stat().st_mode & 0o777) if p.exists() else 0o644)
        os.replace(tmp, p)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return {"written": path, "bytes": len(content.encode("utf-8"))}

def status():
    current = git("symbolic-ref", "--quiet", "--short", "HEAD")
    head = git("rev-parse", "--verify", "HEAD")
    dirty = git("status", "--porcelain=v1", "--untracked-files=normal")
    return {"branch": current["stdout"].strip() if current["ok"] else "(detached)",
            "head": head["stdout"].strip() if head["ok"] else None,
            "clean": dirty["ok"] and dirty["stdout"] == "",
            "changes": dirty["stdout"][:12000],
            "git_error": dirty["stderr"] if not dirty["ok"] else "",
            "root": "existing laptop clone"}

def sync():
    branch_ok()
    origin_ok()
    dirty = git("status", "--porcelain=v1", "--untracked-files=normal")
    if not dirty["ok"]:
        return {"ok": False, "reason": "git status failed", "details": dirty["stderr"]}
    if dirty["stdout"]:
        return {"ok": False, "reason": "local checkout contains changes; refusing pull",
                "changes": dirty["stdout"][:8000]}
    # Only fetch the exact current approved branch; never reset local work.
    fetched = git("fetch", "--no-tags", "origin", branch_ok(), timeout=120)
    if not fetched["ok"]:
        return {"ok": False, "reason": "fetch failed; no local changes made",
                "details": fetched["stderr"]}
    fast_forward = git("merge-base", "--is-ancestor", "HEAD", "FETCH_HEAD")
    if not fast_forward["ok"]:
        return {"ok": False, "reason": "branches diverged; refusing merge"}
    merged = git("merge", "--ff-only", "FETCH_HEAD", timeout=90)
    return {"ok": merged["ok"], "result": merged["stdout"][-8000:],
            "error": merged["stderr"] if not merged["ok"] else "",
            "head": git("rev-parse", "HEAD")["stdout"].strip()}

def commit(paths, message):
    branch = work_branch()
    if not isinstance(paths, list) or not 1 <= len(paths) <= 20:
        raise ValueError("choose between 1 and 20 approved paths")
    checked = [safe_path(p, allow_legacy_deletion=True) for p in paths]
    for path, candidate in zip(paths, checked):
        authorize_source_mutation(path, branch)
        if candidate.exists():
            if not stat.S_ISREG(candidate.lstat().st_mode):
                raise ValueError("commit requires explicit regular files")
        else:
            entry = checked_git("--literal-pathspecs", "ls-tree", "HEAD", "--", path)
            if not entry.startswith(("100644 blob ", "100755 blob ")):
                raise ValueError("missing path must be a tracked regular file")
    if len(set(checked)) != len(checked):
        raise ValueError("duplicate path")
    if not isinstance(message, str) or not 3 <= len(message) <= MAX_MESSAGE or "\n" in message:
        raise ValueError("invalid commit message")
    staged = git("diff", "--cached", "--name-only")
    if not staged["ok"] or staged["stdout"]:
        raise ValueError("existing staged changes; refusing to mix unrelated work")
    if any(ofl_mutable_path(path) for path in paths):
        verify_ofl_commit(paths)
    added = git("--literal-pathspecs", "add", "--", *paths)
    if not added["ok"]:
        return {"ok": False, "reason": "git add failed", "details": added["stderr"]}
    changed = git("diff", "--cached", "--name-only", "--no-renames", "-z")
    if not changed["ok"] or not changed["stdout"]:
        return {"ok": False, "reason": "no changes to commit"}
    selected = set(paths)
    if len(changed["stdout"]) >= 20000 or not set(changed["stdout"].split("\0")[:-1]) <= selected:
        raise ValueError("unexpected staged paths; refusing commit")
    result = git("-c", "user.name=PanoLab Direct", "-c",
                 "user.email=panolab-direct@users.noreply.github.com",
                 "commit", "-m", message, timeout=60)
    return {"ok": result["ok"], "message": result["stdout"][-4000:],
            "error": result["stderr"] if not result["ok"] else "",
            "head": git("rev-parse", "HEAD")["stdout"].strip()}

def push():
    # Only explicitly approved working branches; main remains protected.
    branch = work_branch()
    origin_ok()
    check = git("status", "--porcelain=v1", "--untracked-files=normal")
    if not check["ok"] or check["stdout"]:
        raise ValueError("checkout must be clean before push")
    # No force, no tags, no implicit refspec or detached HEAD.
    # GitHub rejects a non-fast-forward push. Askpass is enabled only for
    # this call and reads the single repository-scoped secret.
    return git("push", "origin", "HEAD:refs/heads/" + branch,
               timeout=120, push_auth=True)

def dispatch(r):
    op = r.get("action")
    if op == "status": return status()
    if op == "branches": return branches()
    if op == "branch_create": return create_branch(r.get("branch"))
    if op == "branch_switch": return switch_branch(r.get("branch"))
    if op == "list": return list_files(r.get("path", ""))
    if op == "read": return read_file(r.get("path"), r.get("heading"))
    if op == "write": return write_file(r.get("path"), r.get("content"))
    if op == "sync": return sync()
    if op == "commit": return commit(r.get("paths"), r.get("message"))
    if op == "push": return push()
    raise ValueError("operation not allowlisted")

def handle(c):
    with c:
        try:
            c.settimeout(180)
            data = b""
            while not data.endswith(b"\n"):
                part = c.recv(8192)
                if not part: return
                data += part
                if len(data) > MAX_FILE + 4096:
                    raise ValueError("request too large")
            with mutex:
                result = dispatch(json.loads(data))
        except Exception as exc:
            result = {"ok": False, "error": str(exc)[:300]}
        c.sendall((json.dumps(result) + "\n").encode())

def main():
    if not (ROOT / ".git").is_dir():
        raise SystemExit("expected existing local Git clone mounted at /repo")
    os.makedirs("/repo-rpc", exist_ok=True)
    if os.path.exists(SOCKET): os.unlink(SOCKET)
    s = socket.socket(socket.AF_UNIX)
    s.bind(SOCKET)
    os.chmod(SOCKET, 0o600)
    s.listen(8)
    while True:
        conn, _ = s.accept()
        threading.Thread(target=handle, args=(conn,), daemon=True).start()

if __name__ == "__main__":
    main()
