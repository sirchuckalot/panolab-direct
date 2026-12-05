"""Bounded, metadata-only checks before exposing a canonical source checkout."""
import os
import re
from pathlib import Path
import stat
import subprocess
import sys

MASK = "ro,nosuid,nodev,noexec,size=64k"
ROOT_FILES = ("AGENTS.md", "README.md", "LICENSE")
ROOT_DIRS = ("agent", "boards", "docker/control", "docker/ise14", "docker/modern",
             "docs", "host", "projects", "research", "shared", "specs", "tests", "third_party")
PROBE = " && ".join(
    [f"test -r /repo/{p}" for p in ROOT_FILES] +
    [f"test -d /repo/{p}" for p in ROOT_DIRS] +
    ['test -d /repo/.git', 'test -z "$(ls -A /repo/.git)"',
     'test ! -e /repo/docker/.env', 'test ! -L /repo/docker/.env',
     'test ! -e /repo/docker/private', 'test ! -L /repo/docker/private',
     """awk '$5=="/repo" || $5=="/repo/.git" {if ($6 !~ /^ro(,|$)/) exit 1; if ($5=="/repo/.git" && $0 !~ / - tmpfs /) exit 1; n++} END {if (n != 2) exit 1}' /proc/self/mountinfo"""]
)


def checkout(root):
    root = Path(root)
    if not (root / ".git").is_dir() or (root / ".git").is_symlink():
        raise ValueError("Expected canonical Git directory")
    tracked = subprocess.check_output(
        ["git", "-c", f"safe.directory={root}", "-C", str(root), "ls-files", "-z"],
        stderr=subprocess.DEVNULL,
    )
    allowed = {os.fsdecode(p) for p in tracked.split(b"\0") if p}
    if not set(ROOT_FILES) <= allowed or not all(
        any(p.startswith(directory + "/") for p in allowed) for directory in ROOT_DIRS
    ):
        raise ValueError("Required canonical source missing from index")
    approved_dirs = {parent for p in allowed for parent in Path(p).parents}

    def allowed_cache(rel):
        if rel.parent.name != "__pycache__":
            return False
        match = re.fullmatch(r"(.+)\.cpython-[0-9]+(?:\.opt-[0-9]+)?\.pyc", rel.name)
        return bool(match and str(rel.parent.parent / (match[1] + ".py")) in allowed)

    def fail_walk(error):
        raise error

    for parent, dirs, files in os.walk(root, followlinks=False, onerror=fail_walk):
        if Path(parent) == root:
            dirs.remove(".git")
        # Only the ignored root build directory is generated output.
        if Path(parent) == root and "build" in dirs:
            build = root / "build"
            if build.is_symlink() or any(p == "build" or p.startswith("build/") for p in allowed):
                raise ValueError("Invalid build output directory")
            subprocess.run(["git", "-c", f"safe.directory={root}", "-C", str(root),
                            "check-ignore", "-q", "build/"], check=True)
            dirs.remove("build")
        for name in dirs + files:
            p = Path(parent) / name
            rel = p.relative_to(root)
            mode = p.lstat()
            if rel.parts[:2] in (("docker", "private"), ("docker", ".env")):
                raise ValueError("Legacy private state remains in checkout")
            if stat.S_ISDIR(mode.st_mode):
                if rel not in approved_dirs and not (name == "__pycache__" and rel.parent in approved_dirs):
                    raise ValueError("Unapproved source directory")
            elif (not stat.S_ISREG(mode.st_mode) or mode.st_nlink != 1 or
                  (str(rel) not in allowed and
                   not allowed_cache(rel))):
                raise ValueError("Unapproved source entry")
    if not all((root / p).is_file() for p in allowed):
        raise ValueError("Tracked canonical source missing")


def mount_layout(mounts, tmpfs, root, workspace, auth):
    expected = {"/repo": (root, False), "/workspace": (workspace, True),
                "/codex-auth": (auth, True)}
    local = {"/tmp", "/home", "/repo/.git"}
    binds = [m for m in mounts if m["Type"] == "bind"]
    actual = {m["Destination"]: (m["Source"], m["RW"]) for m in binds}
    return (len(binds) == len(actual) and actual == expected and
            all(m["Type"] == "bind" or
                (m["Type"] == "tmpfs" and m["Destination"] in local) for m in mounts) and
            set(tmpfs) == local and tmpfs["/repo/.git"] == MASK)


# /workspace is a compatibility name for the same physical ignored build
# directory, never a separate development filesystem.
PROTECTED = ("third_party", "projects/rescue", "research")
SINGLE_TREE_PROBE = " && ".join(
    [f"test -r /repo/{p}" for p in ROOT_FILES] +
    [f"test -d /repo/{p}" for p in ROOT_DIRS] +
    ['test -w /repo', 'test -w /repo/build', 'test /repo/build -ef /workspace',
     'test -d /repo/.git', 'test -z "$(ls -A /repo/.git)"',
     'test ! -e /repo/docker/.env', 'test ! -L /repo/docker/.env',
     'test ! -e /repo/docker/private', 'test ! -L /repo/docker/private',
     'test ! -w /codex-auth'] +
    [f"test ! -w /repo/{p}" for p in PROTECTED] +
    ["""awk '$5=="/repo/.git" {if ($6 !~ /^ro(,|$)/ || $0 !~ / - tmpfs /) exit 1; n++} END {if (n != 1) exit 1}' /proc/self/mountinfo"""]
)


def single_tree_layout(mounts, tmpfs, root, auth):
    expected = {"/repo": (root, True), "/workspace": (root+"/build", True),
                "/codex-auth": (auth, False)}
    expected.update({"/repo/"+p: (root+"/"+p, False) for p in PROTECTED})
    local = {"/tmp", "/home", "/repo/.git"}
    binds = [m for m in mounts if m["Type"] == "bind"]
    actual = {m["Destination"]: (m["Source"], m["RW"]) for m in binds}
    return (len(binds) == len(actual) and actual == expected and
            all(m["Type"] == "bind" or
                (m["Type"] == "tmpfs" and m["Destination"] in local) for m in mounts) and
            set(tmpfs) == local and tmpfs["/repo/.git"] == MASK)


# One owner-controlled mount recipe for both install and guarded migration.
SINGLE_TREE_START = """umask 077
mkdir -p "$CODEX_HOME"
for name in auth.json config.toml AGENTS.md installation_id; do
    if [ -f "/codex-auth/$name" ] && [ ! -L "/codex-auth/$name" ]; then
        cp "/codex-auth/$name" "$CODEX_HOME/$name"
    fi
done
exec sleep infinity
"""

def single_tree_run_args(root, auth):
    if any("," in p or not os.path.isabs(p) for p in (root, auth)):
        raise ValueError("Invalid mount path")
    args = ["--user","0:0","--workdir","/repo","--cap-drop","ALL",
            "--read-only","--security-opt","no-new-privileges:true",
            "--pids-limit","256","--tmpfs","/tmp:rw,nosuid,nodev,size=256m",
            "--tmpfs","/home:rw,nosuid,nodev,size=64m",
            "--mount",f"type=bind,src={root},dst=/repo",
            "--mount",f"type=bind,src={root}/build,dst=/workspace",
            "--mount",f"type=bind,src={auth},dst=/codex-auth,readonly",
            "--tmpfs","/repo/.git:"+MASK,
            "--env","CODEX_HOME=/tmp/panolab-codex",
            "--env","HOME=/tmp","--env","XDG_CACHE_HOME=/tmp/.cache",
            "--env","PYTHONDONTWRITEBYTECODE=1","--env","PANOLAB_SINGLE_TREE=1"]
    for p in PROTECTED:
        args.extend(["--mount",f"type=bind,src={root}/{p},dst=/repo/{p},readonly"])
    return args

if __name__ == "__main__":
    import json

    try:
        if sys.argv[1] == "--probe":
            print(PROBE)
        elif sys.argv[1] == "--single-run-args":
            sys.stdout.buffer.write(b"\x00".join(os.fsencode(a) for a in
                                    single_tree_run_args(*sys.argv[2:]))+b"\x00")
        elif sys.argv[1] == "--single-start":
            print(SINGLE_TREE_START)
        elif sys.argv[1] == "--single-probe":
            print(SINGLE_TREE_PROBE)
        elif sys.argv[1] == "--single-mounts":
            decoder = json.JSONDecoder()
            raw = sys.stdin.read()
            mounts, end = decoder.raw_decode(raw)
            if not single_tree_layout(mounts, json.loads(raw[end:]), *sys.argv[2:]):
                raise ValueError("Unexpected single-tree mounts")
        elif sys.argv[1] == "--mounts":
            decoder = json.JSONDecoder()
            raw = sys.stdin.read()
            mounts, end = decoder.raw_decode(raw)
            if not mount_layout(mounts, json.loads(raw[end:]), *sys.argv[2:]):
                raise ValueError("Unexpected source mounts")
        else:
            checkout(sys.argv[1])
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError):
        sys.exit("Canonical source admission failed")
