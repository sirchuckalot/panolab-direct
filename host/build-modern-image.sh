#!/usr/bin/env bash
# Owner-local only: build the existing unified modern image from canonical
# source and an exact, private, content-addressed qualified bridge input.
# Never replace a container, touch hardware or include build/ in a context.
set -Eeuo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
(( $# == 2 )) || { echo "Usage: build-modern-image.sh ROOT ROOTLESS_SOCKET" >&2; exit 2; }
root="$(realpath -e "$1")"
socket="$2"
r() { docker -H "unix://$socket" "$@"; }
die() { echo "PANOLAB_MODERN_BUILD_BLOCKED: $*" >&2; exit 9; }
[[ "$(id -u)" != 0 && -S "$socket" ]] || die "Ordinary owner and rootless socket required."
[[ "$(r info --format '{{json .SecurityOptions}}')" == *'"name=rootless"'* ]] ||
    die "Not the owner rootless Docker daemon."
r buildx inspect default | grep -Eq '^Driver:[[:space:]]+docker$' ||
    die "Existing embedded Docker builder required."
cd "$root"
[[ "$(git rev-parse --show-toplevel)" == "$root" ]] || die "Canonical checkout required."
[[ -z "$(git status --porcelain --untracked-files=all)" ]] || die "Use a reviewed clean source revision."
revision="$(git rev-parse HEAD)"
upstream=ea44bb1beab9057da40815ef34df3e5b05938e76
bridge_sha=24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41
snapshot="$root/third_party/openfpgaloader/$upstream"
support="$root/boards/pano_g2_rev_b/spi_bridge"
storage="$(python3 -B "$root/host/storage_paths.py" "$root")" ||
    die "Private artifact storage unavailable."
data="${storage#*$'\n'}"

# Validate the single canonical source registry, plus exact context closure.
python3 -B - "$upstream" "$snapshot" "$support" <<'PY'
import subprocess, sys
from pathlib import Path
from shared.source_registry import resolve
rev, snapshot, support = sys.argv[1:]
snapshot, support = Path(snapshot), Path(support)
result = resolve({"name":"openfpgaloader-native-build","dependencies":[{"name":"openfpgaloader","revision":rev}]})
assert result["openfpgaloader"] == snapshot/"src"
assert {p.name for p in snapshot.iterdir()} == {"LICENSE","files.sha256","upstream.toml","src"}
root = Path.cwd()
for context in (snapshot, support):
    assert context.resolve() == context and context.is_dir()
    tracked = subprocess.check_output(["git","ls-files","-z","--",str(context.relative_to(root))])
    expected = {root/Path(n.decode()) for n in tracked.split(b"\0") if n}
    actual = set()
    for path in context.rglob("*"):
        assert not path.is_symlink(), "unsafe build context"
        if path.is_file():
            actual.add(path)
        else:
            assert path.is_dir(), "unsafe build context"
    assert actual == expected, "unexpected/missing build context files"
print("OFL_CANONICAL_CONTEXTS=PASS")
PY

# First admission preserves the exact existing qualified artifact in the
# owner-private data root. Subsequent builds need no ignored build outputs.
# Never overwrite an existing artifact or create a context containing logs,
# credentials, flash backups, or unrelated device-specific files.
bridge_dir="$(python3 -B - "$root" "$data" "$bridge_sha" <<'PY'
import hashlib, os, stat, sys, tempfile
from pathlib import Path
root, data = map(Path, sys.argv[1:3])
sha = sys.argv[3]
name = "spiOverJtag_pano_g2_rev_b.bit.gz"
def check_dir(path):
    info = path.lstat()
    assert path.resolve() == path and stat.S_ISDIR(info.st_mode)
    assert info.st_uid == os.getuid() and info.st_gid == os.getgid()
    assert stat.S_IMODE(info.st_mode) == 0o700
def check_file(path):
    info = path.lstat()
    assert path.resolve() == path and stat.S_ISREG(info.st_mode)
    assert info.st_uid == os.getuid()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == sha, "qualified bridge identity mismatch"
check_dir(data)
parent = data
for part in ("qualified-artifacts", "openfpgaloader", sha):
    parent = parent/part
    parent.mkdir(mode=0o700, exist_ok=True)
    check_dir(parent)
dst = parent/name
if not dst.exists():
    src = root/"build/pano-openfpgaloader"/name
    check_file(src)
    fd, tmpname = tempfile.mkstemp(prefix=".bridge-", dir=parent)
    tmp = Path(tmpname)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(src.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        check_file(tmp)
        os.link(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)
check_file(dst)
assert stat.S_IMODE(dst.stat().st_mode) == 0o600
assert set(parent.iterdir()) == {dst}, "artifact context contains unexpected files"
print(parent)
PY
)" || die "Exact qualified bridge unavailable or unsafe; preserve recovery material."
printf 'MODERN_BUILD_SOURCE=%s\n' "$revision"
printf 'OFL_QUALIFIED_BRIDGE_SHA256=%s\n' "$bridge_sha"
r buildx build --builder default --platform linux/amd64 --load \
    --build-context "ofl_snapshot=$snapshot" \
    --build-context "ofl_support=$support" \
    --build-context "ofl_bridge=$bridge_dir" \
    -t panolab-direct-modern:local "$root/docker/modern"
echo "MODERN_IMAGE_BUILD=PASS (running development container unchanged)"
