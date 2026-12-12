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


# The canonical checkout is the only persistent development mount.
PROTECTED = ("third_party", "projects/rescue", "research")
SINGLE_TREE_PROBE = " && ".join(
    [f"test -r /repo/{p}" for p in ROOT_FILES] +
    [f"test -d /repo/{p}" for p in ROOT_DIRS] +
    ['test -w /repo', 'test -w /repo/build', '! test -w /workspace',
     'test -d /repo/.git', 'test -z "$(ls -A /repo/.git)"',
     'test ! -e /repo/docker/.env', 'test ! -L /repo/docker/.env',
     'test ! -e /repo/docker/private', 'test ! -L /repo/docker/private',
     'test ! -w /codex-auth'] +
    [f"test ! -w /repo/{p}" for p in PROTECTED] +
    ["""awk '$5=="/repo/.git" {if ($6 !~ /^ro(,|$)/ || $0 !~ / - tmpfs /) exit 1; n++} END {if (n != 1) exit 1}' /proc/self/mountinfo"""]
)


USB_NODE_DIR = "/dev/bus/usb"
USB_FIRMWARE = "/run/panolab-usb/xusb_emb.hex"


def usb_binds(profile, config):
    if profile == "disabled":
        return {}
    if profile not in ("usb", "xilinx") or not os.path.isabs(config) or "," in config:
        raise ValueError("Invalid USB profile or config directory")
    binds = {USB_NODE_DIR: (USB_NODE_DIR, False)}
    if profile == "xilinx":
        binds[USB_FIRMWARE] = (os.path.join(config, "xusb_emb.hex"), False)
    return binds


def usb_preflight(profile, config):
    import stat

    for destination, (source, _) in usb_binds(profile, config).items():
        metadata = os.lstat(source)
        if destination == USB_NODE_DIR:
            if not stat.S_ISDIR(metadata.st_mode):
                raise ValueError("USB device directory required")
        elif (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid()
              or stat.S_IMODE(metadata.st_mode) != 0o600 or not metadata.st_size):
            raise ValueError("Expected private nonempty owner firmware with mode 0600")


def single_tree_layout(mounts, tmpfs, root, auth, *, legacy_alias=False,
                       profile="disabled", config="", host=None):
    expected = {"/repo": (root, True), "/codex-auth": (auth, False)}
    # Only the owner-local migration may recognize the retired layout.
    if legacy_alias:
        expected["/workspace"] = (root+"/build", True)
    expected.update({"/repo/"+p: (root+"/"+p, False) for p in PROTECTED})
    usb = usb_binds(profile, config)
    expected.update(usb)
    if host is not None and (host.get("NetworkMode") == "host" or host.get("Devices")
                             or host.get("DeviceRequests") or host.get("DeviceCgroupRules")):
        return False
    if usb:
        if (legacy_alias or host is None or host.get("Privileged") is not False
                or host.get("ReadonlyRootfs") is not True
                or host.get("NetworkMode") not in ("default", "bridge", "none")
                or set(host.get("CapDrop") or ()) != {"ALL"}
                or host.get("CapAdd") or host.get("PidMode") or host.get("UsernsMode")
                or host.get("UTSMode") or host.get("IpcMode") == "host"
                or host.get("SecurityOpt") != ["no-new-privileges:true"]):
            return False
        if any(m.get("Propagation") != "rprivate" for m in mounts
               if m["Type"] == "bind"):
            return False
    return exact_single_tree_mounts(mounts, tmpfs, expected)


def exact_single_tree_mounts(mounts, tmpfs, expected):
    local = {"/tmp", "/home", "/repo/.git"}
    binds = [m for m in mounts if m["Type"] == "bind"]
    actual = {m["Destination"]: (m["Source"], m["RW"]) for m in binds}
    return (len({m["Destination"] for m in mounts}) == len(mounts) and actual == expected and
            all(m["Type"] == "bind" or
                (m["Type"] == "tmpfs" and m["Destination"] in local) for m in mounts) and
            set(tmpfs) == local and tmpfs["/repo/.git"] == MASK)


# Gate B filesystem candidate. Only the offline inspect command uses this
# allowlist. Keep product parents and all other repository paths read-only.
FILESYSTEM_CANDIDATE_WRITABLE = (
    "build", "projects/anchor", "projects/pmc", "projects/pmc_loopback", "projects/prp",
    "shared/pmc", "boards/pano_g2_rev_b",
)


def filesystem_candidate_layout(mounts, tmpfs, root, auth, *, profile, config):
    expected = {"/repo": (root, False), "/codex-auth": (auth, False)}
    expected.update({"/repo/" + p: (root + "/" + p, True)
                     for p in FILESYSTEM_CANDIDATE_WRITABLE})
    expected.update(usb_binds(profile, config))
    if any(m.get("Propagation") != "rprivate" or type(m.get("RW")) is not bool
           for m in mounts if m["Type"] == "bind"):
        return False
    if any(m["Destination"] == "/repo/.git" and m.get("RW") is not False
           for m in mounts if m["Type"] == "tmpfs"):
        return False
    return exact_single_tree_mounts(mounts, tmpfs, expected)


# One owner-controlled mount recipe for both install and guarded migration.
SINGLE_TREE_START = """umask 077
mkdir -p "$CODEX_HOME"
for name in auth.json config.toml installation_id; do
    if [ -f "/codex-auth/$name" ] && [ ! -L "/codex-auth/$name" ]; then
        cp "/codex-auth/$name" "$CODEX_HOME/$name"
    fi
done
exec sleep infinity
"""

def single_tree_run_args(root, auth, profile="disabled", config=""):
    if any("," in p or not os.path.isabs(p) for p in (root, auth)):
        raise ValueError("Invalid mount path")
    args = ["--user","0:0","--workdir","/repo","--cap-drop","ALL",
            "--read-only","--security-opt","no-new-privileges:true",
            "--pids-limit","256","--tmpfs","/tmp:rw,nosuid,nodev,size=256m",
            "--tmpfs","/home:rw,nosuid,nodev,size=64m",
            "--mount",f"type=bind,src={root},dst=/repo",
            "--mount",f"type=bind,src={auth},dst=/codex-auth,readonly",
            "--tmpfs","/repo/.git:"+MASK,
            "--env","CODEX_HOME=/tmp/panolab-codex",
            "--env","HOME=/tmp","--env","XDG_CACHE_HOME=/tmp/.cache",
            "--env","PYTHONDONTWRITEBYTECODE=1","--env","PANOLAB_SINGLE_TREE=1"]
    for p in PROTECTED:
        args.extend(["--mount",f"type=bind,src={root}/{p},dst=/repo/{p},readonly"])
    for destination, (source, _) in usb_binds(profile, config).items():
        args.extend(["--mount", f"type=bind,src={source},dst={destination},readonly,bind-propagation=rprivate"])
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
        elif sys.argv[1] == "--usb-preflight":
            usb_preflight(*sys.argv[2:])
        elif sys.argv[1] == "--filesystem-candidate-inspect":
            root, auth, profile, config = sys.argv[2:]
            container, = json.load(sys.stdin)
            if not filesystem_candidate_layout(
                container["Mounts"], container["HostConfig"].get("Tmpfs") or {},
                root, auth, profile=profile, config=config,
            ):
                raise ValueError("Unexpected filesystem candidate layout")
        elif sys.argv[1] == "--single-inspect":
            root, auth, profile, config = sys.argv[2:]
            container, = json.load(sys.stdin)
            host = container["HostConfig"]
            if not single_tree_layout(container["Mounts"], host.get("Tmpfs") or {},
                                      root, auth, profile=profile, config=config, host=host):
                raise ValueError("Unexpected single-tree layout")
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
