#!/usr/bin/env bash
# Owner-local rootless host checks and provisioning for PanoLab.
# No sudo, host packages, global Docker cleanup, CI execution or FPGA programming.
set -Eeuo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
root="$(cd "$(dirname "$0")/.." && pwd -P)"
mode="${1:---install}"
usage() {
  echo "Usage: bash ./panolab-install.sh [--fresh-host-check [--native-tunnel]|--check|--status|--stage-native-tunnel|--start-rootless-engine|--finalize-maintenance|--enable-github-push|--help]"
}
fail() { echo "PANOLAB ROOTLESS BLOCKED: $*" >&2; exit 9; }
case "$mode" in
  --install|--upgrade-dev|--activate-dev-usb|--activate-single-tree|--activate-native-ise|--refresh-native-ise|--refresh-ise-export|--refresh-repo-gateway)
    fail "Legacy service lifecycle retired. See host/compose.consolidated-*.yaml and docs/GETTING_STARTED.md." ;;
  --check|--status|--fresh-host-check|--stage-native-tunnel|--start-rootless-engine|--finalize-maintenance|--enable-github-push|--help) ;;
  *) usage >&2; exit 2 ;;
esac
if [[ "$mode" == --fresh-host-check ]]; then
  # Read-only prerequisite inventory, BEFORE requiring Docker or private inputs.
  if ! command -v python3 >/dev/null 2>&1; then
    echo "FRESH_HOST_PREREQUISITES=BLOCKED missing=python3" >&2
    exit 10
  fi
  exec python3 "$root/host/fresh-host-audit.py" "$root" "${@:2}"
fi
if [[ "$mode" == --help ]]; then usage; exit 0; fi
say() { echo "PanoLab rootless: $*"; }
[[ "$(id -u)" != 0 ]] || fail "Run as ordinary laptop user, never sudo."
[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] || fail "Requires Linux x86_64."

stage_native_tunnel() (
  local archive=tunnel-client-runtime-v0.0.21-linux-amd64.zip
  local expected=fa53182b766aeaceb652d86aee291c48daf7b90b5d73586dba370f4c1801325e
  local stage="$root/build/native-tunnel-v0.0.21" actual scratch
  [[ ! -L "$root/build" && ! -L "$stage" ]] || fail "Unsafe native tunnel staging directory."
  mkdir -p -- "$stage"
  if [[ -e "$stage/$archive" || -L "$stage/$archive" ]]; then
    [[ -f "$stage/$archive" && ! -L "$stage/$archive" ]] || fail "Unsafe staged archive."
    actual="$(sha256sum < "$stage/$archive")"
    [[ "${actual%% *}" == "$expected" ]] || fail "Staged archive checksum mismatch."
  else
    scratch="$(mktemp -d -- "$stage/.download.XXXXXXXX")"
    trap 'rm -rf -- "$scratch"' EXIT
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
      --output "$scratch/$archive" "https://github.com/openai/tunnel-client/releases/download/v0.0.21/$archive"
    actual="$(sha256sum < "$scratch/$archive")"
    [[ "${actual%% *}" == "$expected" ]] || fail "Downloaded archive checksum mismatch."
    if ! ln -- "$scratch/$archive" "$stage/$archive"; then
      fail "Staged archive path changed. Rerun to verify it."
    fi
  fi
  say "Verified native tunnel archive in $stage."
  say "Review host/panolab-tunnel.service and the owner installation in docs/GETTING_STARTED.md."
)

if [[ "$mode" == --stage-native-tunnel ]]; then
  case "${2:-}" in
    --manager-build|--manager-check)
      fail "The isolated Manager proof recipe is retired. See host/compose.consolidated-access.yaml." ;;
    "") [[ "$#" == 1 ]] || fail "Unexpected native tunnel staging arguments." ;;
    *) fail "Unknown native tunnel staging action." ;;
  esac
  stage_native_tunnel
  exit
fi

command -v docker >/dev/null && docker compose version >/dev/null || fail "Docker CLI/Compose missing."
command -v python3 >/dev/null || fail "Python 3 missing."
[[ -d "$root/.git" ]] || fail "Run from the PanoLab Direct Git checkout."
runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
[[ -O "$runtime" ]] || fail "Session runtime directory absent."
sock="$runtime/docker.sock"
rootless="unix://$sock"
export PANOLAB_ROOTLESS_SOCKET="$sock"
unset DOCKER_CONTEXT DOCKER_HOST
r() { docker -H "$rootless" "$@"; }
rootless_ok() {
  [[ -S "$sock" ]] || return 1
  [[ "$(r info --format '{{json .SecurityOptions}}' 2>/dev/null)" == *'"name=rootless"'* ]] || return 1
  [[ "$(r info --format '{{.CgroupDriver}}' 2>/dev/null)" == systemd ]] || return 1
  [[ "$(r info --format '{{.CgroupVersion}}' 2>/dev/null)" == 2 ]]
}
status() {
  if rootless_ok; then
    say "Rootless Engine: PASS, systemd cgroups v2"
    r ps -a --filter name=panolab-direct --format '{{.Names}} {{.Status}}'
  else say "Rootless Engine not reachable."; fi
}
if [[ "$mode" == --status ]]; then status; exit 0; fi
if [[ "$mode" == --start-rootless-engine ]]; then
  # Start only the known owner-user rootless service when the socket is unavailable.
  if ! rootless_ok; then
    # Start the user-scoped rootless service from its pre-provisioned helper.
    unit="$HOME/.config/systemd/user/panolab-rootless-docker.service"
    launcher="$HOME/.local/libexec/panolab-rootless-29.1.3/dockerd-rootless.sh"
    [[ -x "$launcher" && ! -L "$launcher" ]] || fail "The configured rootless launcher is missing or a symlink."
    if [[ ! -e "$unit" && ! -L "$unit" ]]; then
      mkdir -p "$(dirname "$unit")"
      cat > "$unit" <<'UNIT'
[Unit]
Description=PanoLab rootless Docker (ordinary laptop user)
After=network-online.target
[Service]
Type=simple
Delegate=yes
Environment=PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=%h/.local/libexec/panolab-rootless-29.1.3/dockerd-rootless.sh
Restart=on-failure
RestartSec=3
[Install]
WantedBy=default.target
UNIT
      systemctl --user daemon-reload
      systemctl --user enable panolab-rootless-docker.service >/dev/null
      say "Created the missing user-level rootless Docker service (no sudo)."
    fi
    [[ -f "$unit" && ! -L "$unit" ]] || fail "Unexpected rootless user-service path."
    grep -Fxq 'ExecStart=%h/.local/libexec/panolab-rootless-29.1.3/dockerd-rootless.sh' "$unit" ||
      fail "Unexpected user unit contents, refusing to start."
    grep -Fxq 'Delegate=yes' "$unit" || fail "Rootless unit lacks cgroup delegation."
    systemctl --user start panolab-rootless-docker.service ||
      fail "Could not start the approved user-level rootless Docker service."
    for attempt in 1 2 3 4 5 6 7 8 9 10; do
      if rootless_ok; then break; fi
      sleep 1
    done
  fi
  rootless_ok || fail "The user rootless Engine (systemd cgroup v2) is not running."
  say "Rootless Engine ready."
  exit 0
fi
rootless_ok || fail "The user rootless Engine (systemd cgroup v2) is not running."
storage="$(python3 -B "$root/host/storage_paths.py" "$root")" || fail "External storage admission failed."
PANOLAB_CONFIG_DIR="${storage%%$'\n'*}"
PANOLAB_DATA_DIR="${storage#*$'\n'}"
export PANOLAB_CONFIG_DIR PANOLAB_DATA_DIR
envfile="$PANOLAB_CONFIG_DIR/.env"
private="$PANOLAB_CONFIG_DIR"
data="$PANOLAB_DATA_DIR"
python3 -B "$root/docker/control/dev_source.py" "$root" || fail "Canonical source admission failed."
# This recipe targets only the owner-user rootless Engine.
[[ -f "$envfile" && ! -L "$envfile" && -d "$private" && ! -L "$private" ]] || fail "Existing private configuration missing."
for name in tunnel-api-key mcp-bearer Xilinx.lic; do
  [[ -s "$private/$name" && ! -L "$private/$name" ]] || fail "Private $name missing."
done
for name in .env tunnel-api-key mcp-bearer Xilinx.lic; do
  [[ -O "$private/$name" && -G "$private/$name" && "$(stat -c %a "$private/$name")" == 600 ]] || fail "$name must be mode 0600."
done
python3 - "$envfile" "$private/mcp-bearer" <<'PY'
from pathlib import Path
import sys
pairs={}
for ln in Path(sys.argv[1]).read_text().splitlines():
    if '=' in ln and not ln.lstrip().startswith('#'):
        k,v=ln.split('=',1)
        if k in ('PANOLAB_MCP_TOKEN','PANOLAB_TUNNEL_ID'):
            if k in pairs: raise SystemExit('Duplicate credential key')
            pairs[k]=v
if len(pairs.get('PANOLAB_MCP_TOKEN',''))<32 or not pairs.get('PANOLAB_TUNNEL_ID','').startswith('tunnel_'):
    raise SystemExit('Existing authentication missing')
if Path(sys.argv[2]).read_text().strip() != 'Bearer '+pairs['PANOLAB_MCP_TOKEN']:
    raise SystemExit('Private MCP bearer does not match')
PY
shopt -s nullglob
media=("$data"/*.tar "$data"/*.tar.gz "$data"/*.tgz "$data"/*.tar.bz2)
shopt -u nullglob
[[ "${#media[@]}" == 1 && -s "${media[0]}" && -f "${media[0]}" && ! -L "${media[0]}" && -O "${media[0]}" && -G "${media[0]}" ]] || fail "Expected exactly one owner ISE archive (no toolchain install will occur)."
for dir in "$data"/{agent-workspace,repo-rpc,Xilinx,ise-work} "$private/codex-auth"; do
  [[ -d "$dir" && ! -L "$dir" && -O "$dir" && -G "$dir" && "$(stat -c %a "$dir")" == 700 ]] ||
    fail "Required owner-only data directory unavailable."
done
export PANOLAB_WORKSPACE_HOST="$(realpath "$data/agent-workspace")"
export PANOLAB_CODEX_AUTH_HOST="$(realpath "$private/codex-auth")"
export PANOLAB_REPO_HOST="$root"
export PANOLAB_ISE_TARBALL="$(realpath "${media[0]}")"

case "$mode" in
  --check)
    say "Read-only host input checks passed. Validate the consolidated Compose recipes separately." ;;
  --enable-github-push)
    exec bash "$root/host/enable-github-push.sh" "$root" "$sock" ;;
  --finalize-maintenance)
    exec bash "$root/host/finalize-dev-maintenance.sh" "$root" "$sock" "$root/build" ;;
esac
