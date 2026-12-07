#!/usr/bin/env python3
"""Source-control gateway for one approved mounted laptop checkout.

Only allowlisted source files are reachable. Private media, auth data,
Docker socket and host shell operations are outside this gateway.
Its container user is owner-mapped by the rootless Compose overlay.
"""
import json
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
# These names are reviewed source roots; private Docker source remains denied.
ROOT_FILES = ("AGENTS.md", "README.md", "panolab-install.sh", "LICENSE")
# Explicit top-level Docker recipes are readable/editable without opening the
# entire docker/ directory. Keep denying legacy private paths during migration.
CONFIG_FILES = ("docker/compose.setup.yaml", "docker/compose.manage.yaml",
                "docker/compose.git-push.yaml")
SENSITIVE_SUFFIXES = (".key", ".pem", ".p12", ".pfx", ".lic")
MAX_FILE = 1024 * 1024
MAX_MESSAGE = 160
WORK_BRANCHES = ("development", "pmc", "applications", "anchor", "prp",
                 "openfpgaloader-pano-g2-rev-b")
APPROVED_BRANCHES = ("main",) + WORK_BRANCHES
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

def safe_path(raw, directory=False):
    if not isinstance(raw, str) or not raw or len(raw) > 240:
        raise ValueError("invalid path")
    if chr(0) in raw or "\\" in raw or raw.startswith("/"):
        raise ValueError("unsafe path")
    parts = raw.split("/")
    if any(p in ("", ".", "..") or p.startswith(".") for p in parts):
        raise ValueError("hidden/traversal path refused")
    permitted = raw in ROOT_FILES or raw in CONFIG_FILES or any(
        raw == p or raw.startswith(p + "/") for p in ALLOWED)
    if not permitted or raw.startswith("docker/private/"):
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
    if not directory and raw in ALLOWED:
        raise ValueError("expected file rather than directory")
    return path

def list_files(path):
    if path in ("", "."):
        return {"entries": [{"name": n, "directory": n in ALLOWED}
                            for n in ROOT_FILES + CONFIG_FILES + ALLOWED]}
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

def read_file(path):
    p = safe_path(path)
    st = p.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_FILE:
        raise ValueError("not a regular file or too large")
    data = p.read_bytes()
    if len(data) > MAX_FILE:
        raise ValueError("file too large")
    return {"path": path, "content": data.decode("utf-8")}

def write_file(path, content):
    work_branch()
    p = safe_path(path)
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
    work_branch()
    if not isinstance(paths, list) or not 1 <= len(paths) <= 20:
        raise ValueError("choose between 1 and 20 approved paths")
    checked = [str(safe_path(p)) for p in paths]
    if any(pathlib.Path(p).is_dir() for p in checked):
        raise ValueError("commit requires explicit files, not whole directories")
    if len(set(checked)) != len(checked):
        raise ValueError("duplicate path")
    if not isinstance(message, str) or not 3 <= len(message) <= MAX_MESSAGE or "\n" in message:
        raise ValueError("invalid commit message")
    staged = git("diff", "--cached", "--name-only")
    if not staged["ok"] or staged["stdout"]:
        raise ValueError("existing staged changes; refusing to mix unrelated work")
    added = git("add", "--", *paths)
    if not added["ok"]:
        return {"ok": False, "reason": "git add failed", "details": added["stderr"]}
    changed = git("diff", "--cached", "--name-only")
    if not changed["ok"] or not changed["stdout"]:
        return {"ok": False, "reason": "no changes to commit"}
    selected = set(paths)
    if not all(p in selected for p in changed["stdout"].splitlines()):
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
    if op == "read": return read_file(r.get("path"))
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
