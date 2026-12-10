#!/usr/bin/env bash
# Install or inspect the owner-user rootless PanoLab Docker stack.
# Host Docker provisioning and private inputs are preconditions, not installer actions.
# No sudo, host packages, global Docker cleanup, CI execution or FPGA programming.
set -Eeuo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
root="$(cd "$(dirname "$0")/.." && pwd -P)"
mode="${1:---install}"
usage() { echo "Usage: bash ./panolab-install.sh [--fresh-host-check|--check|--status|--upgrade-dev|--activate-dev-usb|--activate-single-tree|--activate-native-ise|--refresh-native-ise|--refresh-ise-export|--refresh-repo-gateway|--finalize-maintenance|--enable-github-push|--help]"; }
case "$mode" in --install|--check|--status|--fresh-host-check|--upgrade-dev|--activate-dev-usb|--activate-single-tree|--activate-native-ise|--refresh-native-ise|--refresh-ise-export|--refresh-repo-gateway|--finalize-maintenance|--enable-github-push|--help) ;; *) usage >&2; exit 2;; esac
if [[ "$mode" == --fresh-host-check ]]; then
  # Read-only prerequisite inventory, BEFORE requiring Docker or private inputs.
  if ! command -v python3 >/dev/null 2>&1; then
    echo "FRESH_HOST_PREREQUISITES=BLOCKED missing=python3" >&2
    exit 10
  fi
  exec python3 "$root/host/fresh-host-audit.py" "$root"
fi
if [[ "$mode" == --help ]]; then usage; exit 0; fi
fail() { echo "PANOLAB ROOTLESS BLOCKED: $*" >&2; exit 9; }
say() { echo "PanoLab rootless: $*"; }
[[ "$(id -u)" != 0 ]] || fail "Run as ordinary laptop user, never sudo."
[[ "$(uname -s)" == Linux && "$(uname -m)" == x86_64 ]] || fail "Requires Linux x86_64."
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
project=panolab-direct-external
prefix=panolab-direct-connect
dev=panolab-direct-dev-1
tunnel="$prefix-tunnel-1"
rootless_ok() {
  [[ -S "$sock" ]] || return 1
  [[ "$(r info --format '{{json .SecurityOptions}}' 2>/dev/null)" == *'"name=rootless"'* ]] || return 1
  [[ "$(r info --format '{{.CgroupDriver}}' 2>/dev/null)" == systemd ]] || return 1
  [[ "$(r info --format '{{.CgroupVersion}}' 2>/dev/null)" == 2 ]]
}
new_exists() { r container inspect "$1" >/dev/null 2>&1; }
new_valid() {
  [[ "$(r inspect -f '{{index .Config.Labels "com.docker.compose.project"}}' "$1" 2>/dev/null)" == "$project" ]]
}
dev_valid() {
  [[ "$(docker -H "$1" inspect -f '{{index .Config.Labels "panolab.managed"}}' "$dev" 2>/dev/null)" == true ]]
}
running_new() { [[ "$(r inspect -f '{{.State.Running}}' "$1" 2>/dev/null)" == true ]]; }
status() {
  if rootless_ok; then
    say "Rootless Engine: PASS, systemd cgroups v2"
    r ps -a --filter name=panolab-direct --format '{{.Names}} {{.Status}}'
  else say "Rootless Engine not reachable."; fi
}
if [[ "$mode" == --status ]]; then status; exit 0; fi
storage="$(python3 -B "$root/host/storage_paths.py" "$root")" || fail "External storage admission failed."
PANOLAB_CONFIG_DIR="${storage%%$'\n'*}"
PANOLAB_DATA_DIR="${storage#*$'\n'}"
export PANOLAB_CONFIG_DIR PANOLAB_DATA_DIR
envfile="$PANOLAB_CONFIG_DIR/.env"
private="$PANOLAB_CONFIG_DIR"
data="$PANOLAB_DATA_DIR"
# The private Compose env file is the persistent owner selection.
unset PANOLAB_DEV_USB_PROFILE
compose=(docker -H "$rootless" compose --project-name "$project" --env-file "$envfile"
  -f "$root/docker/compose.setup.yaml" -f "$root/docker/compose.manage.yaml"
  -f "$root/host/compose.rootless-laptop.yaml")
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
# The only persistent development output is the ignored repository build/.
if [[ "$mode" == --install || "$mode" == --upgrade-dev || "$mode" == --activate-single-tree ]]; then
  [[ ! -L "$root/build" && ! -L "$root/build/ise-staging" ]] ||
    fail "Build output directory must not be a symlink."
  git -C "$root" check-ignore -q build/ || fail "Root build/ must be Git ignored."
  mkdir -p "$root/build/ise-staging"
fi
export PANOLAB_ISE_TARBALL="$(realpath "${media[0]}")"
# Start only the known owner-user rootless service when the socket is unavailable.
if [[ "$mode" == --install ]] && ! rootless_ok; then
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
# The native ISE route is an installed service-to-service interface, not
# a remote maintenance feature. Before ISE provisioning, the base
# management stack remains installable. Once the worker exists, require
# its exact private network and owner-only token before selecting the
# permanent overlay. No credential contents are printed.
ise_network=panolab-direct-ise14-license-internal
ise_worker=panolab-direct-ise14-worker-1
ise_token="$data/ise-work/worker/worker-token"
if [[ -e "$ise_token" || -L "$ise_token" ]] || new_exists "$ise_worker"; then
  [[ -f "$ise_token" && ! -L "$ise_token" && -O "$ise_token" && -G "$ise_token" && "$(stat -c %a "$ise_token")" == 600 ]] ||
    fail "Native ISE credential missing or unsafe."
  [[ "$(r network inspect --format '{{.Internal}}|{{.Driver}}|{{index .Labels "panolab.managed"}}' "$ise_network" 2>/dev/null)" == "true|bridge|true" ]] ||
    fail "Native ISE internal network missing or unsafe."
  r network inspect --format '{{json .Containers}}' "$ise_network" | python3 -c '
import json,sys
peers=json.load(sys.stdin) or {}
assert all(v.get("Name") in ("panolab-direct-ise14-worker-1","panolab-direct-connect-manager-1") for v in peers.values()), "unexpected ISE network member"
' || fail "Unexpected peer on native ISE network."
  if new_exists "$ise_worker"; then
    [[ "$(r inspect -f '{{index .Config.Labels "panolab.managed"}}|{{.HostConfig.NetworkMode}}|{{.HostConfig.Privileged}}' "$ise_worker")" == "true|$ise_network|false" ]] ||
      fail "Unexpected native ISE worker identity."
    [[ "$(r inspect -f '{{range .Mounts}}{{if eq .Destination "/run/secrets/ise-worker-token"}}{{.Source}}|{{.RW}}{{end}}{{end}}' "$ise_worker")" == "$ise_token|false" ]] ||
      fail "Native ISE worker credential mount differs from approved file."
  fi
  compose+=(-f "$root/host/compose.ise-native.yaml")
fi
# Existing staging roots are required before the broker is provisioned.
for dir in "$root/build/ise-staging" "$data/ise-work/worker/projects"; do
  [[ -d "$dir" && ! -L "$dir" && -O "$dir" ]] ||
    fail "Required staging directory missing or unsafe: $dir"
done
# Evaluate the optional setup service for preflight validation, but do
# not automatically activate the setup profile during ordinary startup.
"${compose[@]}" --profile ise-setup config --format json | python3 -c '
import json,sys
d=json.load(sys.stdin)["services"]; s=sys.argv[1]
v=[x for x in d["docker-broker"]["volumes"] if x.get("target")=="/var/run/docker.sock"]
assert len(v)==1 and v[0]["source"]==s and v[0]["type"]=="bind", "wrong Docker broker socket"
assert d["docker-broker"]["environment"]["PANOLAB_ROOTLESS_MODE"]=="1"
for n in ("setup","tunnel","repo-git","manager"):
    assert d[n]["user"]=="0:0", "rootless host-owner mapping missing"
for n,svc in d.items():
    assert not svc.get("privileged"), "privileged container rejected"
    assert not any(x.get("source")=="/var/run/docker.sock" for x in svc.get("volumes",[]))
' "$sock" || fail "Merged Compose violates rootless isolation policy."
PANOLAB_DEV_USB_PROFILE="$("${compose[@]}" config --format json | python3 -c '
import json, sys
print(json.load(sys.stdin)["services"]["docker-broker"]["environment"]["PANOLAB_DEV_USB_PROFILE"])
')" || fail "Cannot resolve configured dev USB profile."
export PANOLAB_DEV_USB_PROFILE
python3 -B "$root/docker/control/dev_source.py" --usb-preflight "$PANOLAB_DEV_USB_PROFILE" "$private" ||
  fail "Dev USB profile prerequisites failed. Check USB directory and private firmware."
say "PASS: rootless Engine, private credentials, owner data, merged Compose."
if [[ "$mode" == --check ]]; then say "Read-only preflight completed; no changes."; exit 0; fi
# Opt-in: give only the repo-git service a private single-repository push
# credential. Never bind the token into dev, manager, broker or ISE.
if [[ "$mode" == --enable-github-push ]]; then
  bash "$root/host/enable-github-push.sh" "$root" "$sock"
  exit $?
fi
# Explicit final owner maintenance, not part of the generic installer. Verify
# rootless Engine, image and all services before removing exact old rollback.
if [[ "$mode" == --finalize-maintenance ]]; then
  bash "$root/host/finalize-dev-maintenance.sh" "$root" "$sock" "$root/build"
  exit $?
fi
# Explicitly requested dev-only image upgrade. Management services are not
# restarted, and the previous dev is retained as a stopped rollback container.
if [[ "$mode" == --upgrade-dev ]]; then
  bash "$root/host/upgrade-dev-image.sh" "$root" "$sock" "$PANOLAB_WORKSPACE_HOST" "$PANOLAB_CODEX_AUTH_HOST"
  exit $?
fi
# Owner-local broker-only refresh for ordinary ISE artifact retrieval.
# Reuse the existing isolated worker, Manager, dev and rootless Compose.
# Owner-local activation of the existing repository gateway only.
if [[ "$mode" == --refresh-repo-gateway ]]; then
  [[ "$#" == 1 ]] || fail "Unexpected refresh arguments."
  gateway="$prefix-repo-git-1"
  gateway_tag=panolab-direct-repo-git:local
  new_valid "$gateway" && running_new "$gateway" || fail "Existing repository gateway unavailable."
  [[ "$(git -C "$root" branch --show-current)" == platform ]] || fail "Expected platform branch."
  old_gateway="$(r inspect -f '{{.Image}}' "$gateway")"
  [[ "$old_gateway" =~ ^sha256:[a-f0-9]{64}$ ]] || fail "Previous image identity unavailable."
  auth_mount="$(r inspect -f '{{range .Mounts}}{{if eq .Destination "/run/panolab-git-auth"}}{{.Source}}|{{.RW}}{{end}}{{end}}' "$gateway")"
  case "$auth_mount" in
    "") ;;
    "$private/github-git-auth|false") compose+=(-f "$root/docker/compose.git-push.yaml") ;;
    *) fail "Unexpected gateway credential mount." ;;
  esac
  (cd "$root/docker/control"; python3 -B -m unittest test_repo_gateway -q)
  DOCKER_BUILDKIT=1 "${compose[@]}" build repo-git || fail "Gateway build failed; existing service unchanged."
  new_gateway="$(r image inspect -f '{{.Id}}' "$gateway_tag")"
  recreate_gateway() {
    "${compose[@]}" up -d --no-build --no-deps --force-recreate repo-git &&
      new_valid "$gateway" && running_new "$gateway" &&
      [[ "$(r inspect -f '{{.Image}}' "$gateway")" == "$1" ]] &&
      [[ "$(r inspect -f '{{range .Mounts}}{{if eq .Destination "/run/panolab-git-auth"}}{{.Source}}|{{.RW}}{{end}}{{end}}' "$gateway")" == "$auth_mount" ]]
  }
  if recreate_gateway "$new_gateway" && r exec "$gateway" python3 -c '
import runpy
m=runpy.run_path("/usr/local/bin/panolab-repo-gateway.py")
path=m["OFL_SNAPSHOT"]+"/src/src/xilinx.hpp"
m["authorize_source_mutation"](path,"platform")
for p in ("third_party/registry.toml","projects/rescue/README.md"):
    try: m["authorize_source_mutation"](p,"platform")
    except ValueError: pass
    else: raise AssertionError("unexpected source permission")
assert m["status"]()["branch"]=="platform"
print("PLATFORM_OFL_SOURCE_ACCESS=PASS")
'; then
    say "Repository gateway refresh passed. Prior image: $old_gateway"
    exit 0
  fi
  if r image tag "$old_gateway" "$gateway_tag" && recreate_gateway "$old_gateway"; then
    fail "Gateway activation failed; prior gateway restored."
  fi
  fail "Gateway activation and rollback failed; recover recorded prior image $old_gateway locally."
fi
if [[ "$mode" == --refresh-ise-export ]]; then
  [[ "$#" == 3 && "$2" =~ ^[0-9]{10,25}$ && "$3" =~ ^[a-f0-9]{64}$ ]] ||
    fail "Provide the exact completed ISE job ID and independently verified bitstream SHA-256."
  export_job="$2"; export_digest="$3"
  broker="$prefix-docker-broker-1"
  broker_tag=panolab-direct-broker:local
  rollback_tag=panolab-direct-broker:ise-export-rollback
  new_valid "$broker" && running_new "$broker" || fail "Existing managed broker unavailable."
  dev_valid "$rootless" && running_new "$dev" || fail "Existing managed dev unavailable."
  new_exists "$ise_worker" && running_new "$ise_worker" || fail "Existing ISE worker unavailable."
  broker_rpc() {
    r exec "$broker" python3 -c '
import json,socket,sys,time
request=json.loads(sys.argv[1])
for attempt in range(10):
    with socket.socket(socket.AF_UNIX) as c:
        c.settimeout(180)
        try:
            c.connect("/rpc/panolab.sock")
        except (FileNotFoundError,ConnectionRefusedError):
            time.sleep(0.3)
            continue
        c.sendall(json.dumps(request).encode()+b"\n")
        with c.makefile("rb") as f:
            data=json.loads(f.readline(65536))
        if not data.get("ok"):
            print(data.get("error","BROKER_RPC_REJECTED"))
            sys.exit(1)
        if request["action"]=="ise_rpc":
            expected=sys.argv[2]
            job=request["arguments"]["ID"]
            assert data["job_id"]==job and data["state"]=="succeeded"
            assert data["artifact"]["name"]=="design.bit"
            assert data["artifact"]["sha256"]==expected
            assert data["path"]=="build/ise-artifacts/"+job+".bit"
            print("ISE_ARTIFACT_EXPORT=PASS",data["path"],expected)
        break
else:
    raise SystemExit("Broker RPC unavailable")
' "$1" "${2:-}"
  }
  broker_rpc '{"action":"engineering_idle"}' || fail "Engineering is not idle."
  old_broker="$(r inspect -f '{{.Image}}' "$broker")"
  [[ "$old_broker" =~ ^sha256:[a-f0-9]{64}$ ]] || fail "Invalid previous broker image."
  if r image inspect "$rollback_tag" >/dev/null 2>&1; then
    [[ "$(r image inspect -f '{{.Id}}' "$rollback_tag")" == "$old_broker" ]] ||
      fail "Prior export rollback tag requires explicit reconciliation."
  else
    r image tag "$old_broker" "$rollback_tag"
  fi
  DOCKER_BUILDKIT=1 "${compose[@]}" build docker-broker
  new_broker="$(r image inspect -f '{{.Id}}' "$broker_tag")"
  [[ "$new_broker" =~ ^sha256:[a-f0-9]{64}$ && "$new_broker" != "$old_broker" ]] ||
    fail "Expected a changed, tested broker candidate image."
  broker_rpc '{"action":"engineering_idle"}' || fail "Engineering became busy during image build; no service replaced."
  recreate_export_broker() {
    "${compose[@]}" up -d --no-build --no-deps --force-recreate docker-broker &&
      new_valid "$broker" && running_new "$broker" &&
      [[ "$(r inspect -f '{{.Image}}' "$broker")" == "$1" ]] &&
      broker_rpc '{"action":"status"}'
  }
  export_request="$(printf '{"action":"ise_rpc","tool":"build_result","arguments":{"ID":"%s","Artifact":"design.bit:export"}}' "$export_job")"
  if recreate_export_broker "$new_broker" &&
     broker_rpc "$export_request" "$export_digest" &&
     r exec "$dev" python3 -c '
import hashlib,pathlib,sys
p=pathlib.Path("/repo/build/ise-artifacts")/(sys.argv[1]+".bit")
assert p.is_file() and not p.is_symlink()
assert hashlib.sha256(p.read_bytes()).hexdigest()==sys.argv[2]
print("DEVELOPMENT_ARTIFACT_INTEGRITY=PASS")
' "$export_job" "$export_digest"; then
    say "ISE artifact export broker refresh passed. Image: $new_broker."
    say "Prior broker rollback image: $old_broker. Preserve until live authenticated MCP acceptance."
    exit 0
  fi
  if r image tag "$old_broker" "$broker_tag" && recreate_export_broker "$old_broker"; then
    fail "Artifact export activation failed; previous broker restored."
  fi
  fail "Artifact export activation and rollback failed; recover the recorded prior broker locally."
fi
if [[ "$mode" == --activate-dev-usb ]]; then
  broker="$prefix-docker-broker-1"
  broker_tag=panolab-direct-broker:local
  new_valid "$broker" && running_new "$broker" || fail "Existing broker unavailable."
  dev_valid "$rootless" && running_new "$dev" || fail "Existing managed dev unavailable."
  bash "$root/host/upgrade-dev-image.sh" "$root" "$sock" "$PANOLAB_WORKSPACE_HOST" "$PANOLAB_CODEX_AUTH_HOST" --preflight ||
    fail "Existing dev or selected profile failed preflight."
  r exec "$dev" python3 -B -c 'import os; assert all(not n.isdigit() or int(n) in (1,os.getpid()) or open("/proc/"+n+"/stat").read().rsplit(")",1)[1].split()[0]=="Z" for n in os.listdir("/proc"))' ||
    fail "Development is not idle."
  r exec panolab-direct-ise14-worker-1 python -c 'import os,json; p="/results/jobs"; ids=[n for n in os.listdir(p) if n.isdigit()]; assert not ids or json.load(open(os.path.join(p,max(ids,key=int),"job.json")))["state"] in ("succeeded","failed","cancelled","interrupted")' ||
    fail "Vendor worker is not confirmed idle."
  old_broker="$(r inspect -f '{{.Image}}' "$broker")"
  old_profile="$(r inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$broker" |
    sed -n 's/^PANOLAB_DEV_USB_PROFILE=//p')"
  case "$old_profile" in ""|disabled|usb|xilinx) ;; *) fail "Unrecognized installed broker profile.";; esac
  say "Prior broker image: $old_broker. Prior profile: ${old_profile:-disabled}."
  DOCKER_BUILDKIT=1 "${compose[@]}" build docker-broker
  new_broker="$(r image inspect -f '{{.Id}}' "$broker_tag")"
  recreate_broker() {
    "${compose[@]}" up -d --no-build --no-deps --force-recreate docker-broker &&
      running_new "$broker" &&
      [[ "$(r inspect -f '{{.Image}}' "$broker")" == "$1" ]] &&
      [[ "$(r exec "$broker" docker info --format '{{json .SecurityOptions}}')" == *'"name=rootless"'* ]] &&
      r exec "$broker" python3 -c '
import json, socket, time
for attempt in range(10):
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(25)
        try:
            connection.connect("/rpc/panolab.sock")
        except (FileNotFoundError, ConnectionRefusedError):
            time.sleep(0.2)
            continue
        connection.sendall(json.dumps({"action":"status"}).encode() + b"\n")
        with connection.makefile("rb") as reply:
            assert json.loads(reply.readline(65536))["ok"]
        break
else:
    raise SystemExit("Broker RPC did not become ready")
'
  }
  if recreate_broker "$new_broker"; then
    # Keep errexit active inside the separate guarded replacement script.
    if bash "$root/host/upgrade-dev-image.sh" "$root" "$sock" "$PANOLAB_WORKSPACE_HOST" "$PANOLAB_CODEX_AUTH_HOST"; then
      say "Selected dev USB profile active. Broker image: $new_broker."
      exit 0
    fi
  fi
  if r image tag "$old_broker" "$broker_tag" &&
    PANOLAB_DEV_USB_PROFILE="${old_profile:-disabled}" recreate_broker "$old_broker"; then
    fail "Activation failed. Previous broker restored. Restore its profile in the private .env before retrying."
  fi
  fail "Activation and broker recovery failed. Recover the recorded prior broker and dev locally before resuming."
fi
# Coordinated owner-local ISE/Manager upgrade. Candidate images must already
# have passed their normal image build/tests. Do not rebuild other services.
if [[ "$mode" == --activate-native-ise || "$mode" == --refresh-native-ise ]]; then
  refresh_native=0
  if [[ "$mode" == --refresh-native-ise ]]; then refresh_native=1; fi
  [[ "$#" == 3 && "$2" =~ ^sha256:[a-f0-9]{64}$ && "$3" =~ ^sha256:[a-f0-9]{64}$ ]] ||
    fail "Provide exact tested ISE and Manager candidate image IDs."
  candidate_worker="$2"; candidate_manager="$3"
  worker_tag=panolab-direct-ise14-worker:local
  manager_tag=panolab-direct-manager:local
  worker_candidate_tag=panolab-direct-ise14-worker:timing-candidate
  manager_candidate_tag=panolab-direct-manager:timing-candidate
  worker_rollback_tag=panolab-direct-ise14-worker:timing-rollback
  manager_rollback_tag=panolab-direct-manager:timing-rollback
  manager="$prefix-manager-1"
  rollback_worker="$ise_worker-timing-rollback"
  [[ "$(r image inspect -f '{{.Id}}' "$worker_candidate_tag")" == "$candidate_worker" &&
     "$(r image inspect -f '{{.Id}}' "$manager_candidate_tag")" == "$candidate_manager" ]] ||
    fail "Candidate tag differs from the tested image ID."
  for n in "$manager" "$prefix-docker-broker-1" "$prefix-repo-git-1" "$tunnel"; do
    new_exists "$n" && new_valid "$n" && running_new "$n" ||
      fail "Existing managed service unavailable: $n"
  done
  new_exists "$ise_worker" && running_new "$ise_worker" || fail "Existing ISE worker unavailable."
  # A refresh updates the already-native services without another first
  # cutover. Preserve the initial rollback pair and rotate only the
  # immediately preceding, unused refresh image references.
  if [[ "$refresh_native" == 1 ]]; then
    if new_exists "$rollback_worker"; then
      ! running_new "$rollback_worker" &&
        [[ "$(r inspect -f '{{index .Config.Labels "panolab.managed"}}' "$rollback_worker")" == true &&
           "$(r inspect -f '{{.Image}}' "$rollback_worker")" == "$(r image inspect -f '{{.Id}}' "$worker_rollback_tag")" ]] ||
        fail "Unexpected initial worker rollback state."
    fi
    refresh_rollback_tag=panolab-direct-ise14-worker:timing-refresh-rollback
    refresh_manager_rollback_tag=panolab-direct-manager:timing-refresh-rollback
    # Exact prior tags may be rotated by this explicit owner-local update.
    # Do not delete an image or any unrelated container. The original
    # cutover rollback pair remains intact until final acceptance.
    for tag in "$refresh_rollback_tag" "$refresh_manager_rollback_tag"; do
      if r image inspect "$tag" >/dev/null 2>&1; then
        prior="$(r image inspect -f '{{.Id}}' "$tag")"
        [[ "$prior" =~ ^sha256:[a-f0-9]{64}$ && -z "$(r ps -aq --filter "ancestor=$prior")" ]] ||
          fail "Prior refresh image still in use: $tag"
      fi
    done
  else
    ! new_exists "$rollback_worker" || fail "Prior ISE transition still present."
    for tag in "$worker_rollback_tag" "$manager_rollback_tag"; do
      if r image inspect "$tag" >/dev/null 2>&1; then fail "Prior transition image still present: $tag"; fi
    done
  fi
  [[ -f "$ise_token" && ! -L "$ise_token" ]] || fail "Native ISE overlay not admitted."
  # The existing worker must have exactly the expected private binds and
  # no published ports or privileged access. Never print inspect JSON.
  r inspect "$ise_worker" | python3 -c '
import json,sys
c=json.load(sys.stdin)[0]; data=sys.argv[1]
h=c["HostConfig"]
mounts={m["Destination"]:(m["Source"],m["RW"],m["Type"]) for m in c["Mounts"] if m["Type"]=="bind"}
assert all(m["Type"]=="bind" or (m["Type"]=="tmpfs" and m["Destination"] in ("/tmp","/home/ise")) for m in c["Mounts"])
assert set(h.get("Tmpfs") or {})=={"/tmp","/home/ise"}
expected={"/opt/Xilinx":(data+"/Xilinx",False,"bind"),
"/licenses/Xilinx.lic":(data+"/ise-work/worker/license/Xilinx.lic",False,"bind"),
"/projects":(data+"/ise-work/worker/projects",False,"bind"),
"/results":(data+"/ise-work/worker/results",True,"bind"),
"/run/secrets/ise-worker-token":(data+"/ise-work/worker/worker-token",False,"bind")}
assert mounts==expected and h["ReadonlyRootfs"] and not h["Privileged"]
assert not h.get("PortBindings") and not h.get("PublishAllPorts")
assert c["Config"]["Labels"]["panolab.managed"]=="true"
' "$data" || fail "Existing ISE worker differs from the approved rebind recipe."
  # The temporary rollback policy restores the old exact images if a
  # local activation command fails; retain the stopped old worker on success
  # only until live acceptance and explicit retirement.
  old_worker="$(r inspect -f '{{.Id}}' "$ise_worker")"
  old_worker_image="$(r inspect -f '{{.Image}}' "$ise_worker")"
  old_manager_image="$(r inspect -f '{{.Image}}' "$manager")"
  old_worker_restart="$(r inspect -f '{{.HostConfig.RestartPolicy.Name}}' "$ise_worker")"
  [[ "$old_worker_restart" == unless-stopped ]] || fail "Unexpected ISE restart policy."
  [[ "$old_worker_image" != "$candidate_worker" ]] ||
    fail "Candidate worker already active; verify instead of replacing again."
  native_mount="$(r inspect -f '{{range .Mounts}}{{if eq .Destination "/run/secrets/ise-worker-token"}}{{.Source}}|{{.RW}}{{end}}{{end}}' "$manager")"
  if [[ "$refresh_native" == 1 ]]; then
    [[ "$native_mount" == "$ise_token|false" ]] ||
      fail "Refresh requires the existing authenticated native Manager."
    [[ "$(r inspect -f '{{if index .NetworkSettings.Networks "panolab-direct-ise14-license-internal"}}true{{end}}' "$manager")" == true ]] ||
      fail "Existing native Manager network missing."
  else
    [[ "$old_manager_image" != "$candidate_manager" && -z "$native_mount" ]] ||
      fail "First cutover requires the existing non-native Manager."
  fi
  dev_valid "$rootless" && running_new "$dev" || fail "Existing managed dev unavailable."
  # Ensure no managed writer is present before interrupting the Manager.
  r exec "$dev" python3 -B -c 'import os; assert all(not n.isdigit() or int(n) in (1,os.getpid()) or open("/proc/"+n+"/stat").read().rsplit(")",1)[1].split()[0]=="Z" for n in os.listdir("/proc"))' || fail "Development is not idle."
  idle_worker() {
    r exec "$ise_worker" python -c 'import os,json; p="/results/jobs"; ids=[n for n in os.listdir(p) if n.isdigit()]; assert all(json.load(open(os.path.join(p,n,"job.json")))["state"] in ("succeeded","failed","cancelled","interrupted") for n in ids)'
  }
  idle_worker || fail "Vendor worker is not confirmed idle."
  # Retain rollback tags before any service change; no image deletion here.
  if [[ "$refresh_native" == 1 ]]; then
    r image tag "$old_worker_image" "$refresh_rollback_tag"
    if [[ "$old_manager_image" != "$candidate_manager" ]]; then
      r image tag "$old_manager_image" "$refresh_manager_rollback_tag"
    fi
  else
    r image tag "$old_worker_image" "$worker_rollback_tag"
    r image tag "$old_manager_image" "$manager_rollback_tag"
  fi
  base_compose=("${compose[@]:0:${#compose[@]}-2}")
  rollback_native_activation() {
    local rc="$?"
    trap - EXIT
    if [[ "$rc" == 0 ]]; then return; fi
    set +e
    say "Native ISE activation failed; restoring previous managed services."
    if new_exists "$ise_worker" && [[ "$(r inspect -f '{{.Id}}' "$ise_worker")" != "$old_worker" ]]; then
      if [[ "$(r inspect -f '{{.Image}}' "$ise_worker")" == "$candidate_worker" &&
            "$(r inspect -f '{{index .Config.Labels "panolab.managed"}}' "$ise_worker")" == true ]]; then
        r stop -t 20 "$ise_worker" >/dev/null
        r rm "$ise_worker" >/dev/null
      else
        say "Unexpected worker identity; manual recovery required."
        exit "$rc"
      fi
    fi
    if [[ "$refresh_native" == 0 ]] && new_exists "$rollback_worker" && [[ "$(r inspect -f '{{.Id}}' "$rollback_worker")" == "$old_worker" ]] && ! new_exists "$ise_worker"; then
      r rename "$rollback_worker" "$ise_worker"
    fi
    r image tag "$old_worker_image" "$worker_tag"
    r image tag "$old_manager_image" "$manager_tag"
    if new_exists "$ise_worker" && [[ "$(r inspect -f '{{.Id}}' "$ise_worker")" == "$old_worker" ]]; then
      r update --restart "$old_worker_restart" "$ise_worker" >/dev/null
      r start "$ise_worker" >/dev/null
    fi
    if [[ "$refresh_native" == 1 ]]; then
      if ! new_exists "$ise_worker"; then
        python3 -B "$root/host/ise14-bringup.py" rebind-worker --expected-worker-image "$old_worker_image" --worker-restart "$old_worker_restart"
      fi
      if new_exists "$manager" && [[ "$(r inspect -f '{{.Image}}' "$manager")" == "$old_manager_image" ]]; then
        r start "$manager" >/dev/null
      else
        "${compose[@]}" up -d --no-build --no-deps --force-recreate manager
      fi
    else
      "${base_compose[@]}" up -d --no-build --no-deps --force-recreate manager
    fi
    say "Rollback attempted. Verify service status before any further engineering."
    exit "$rc"
  }
  trap rollback_native_activation EXIT
  # Stop normal remote admission before moving the existing worker.
  r stop -t 20 "$manager" >/dev/null
  idle_worker || fail "Vendor worker became busy before cutover."
  r stop -t 20 "$ise_worker" >/dev/null
  r update --restart no "$ise_worker" >/dev/null
  if [[ "$refresh_native" == 1 ]]; then
    # The just-stopped candidate is reproducible from its exact preserved
    # image and unchanged private binds; retain the initial rollback
    # container and no additional stopped container for this refinement.
    [[ "$(r inspect -f '{{.Id}}' "$ise_worker")" == "$old_worker" ]] &&
      ! running_new "$ise_worker" || fail "Worker identity changed during refresh."
    r rm "$ise_worker" >/dev/null
  else
    r rename "$ise_worker" "$rollback_worker"
  fi
  r image tag "$candidate_worker" "$worker_tag"
  python3 -B "$root/host/ise14-bringup.py" rebind-worker --expected-worker-image "$candidate_worker" --worker-restart "$old_worker_restart"
  if [[ "$refresh_native" == 1 && "$old_manager_image" == "$candidate_manager" ]]; then
    r start "$manager" >/dev/null
  else
    r image tag "$candidate_manager" "$manager_tag"
    "${compose[@]}" up -d --no-build --no-deps --force-recreate manager
  fi
  running_new "$manager" && running_new "$ise_worker" || fail "Candidate services not running."
  [[ "$(r inspect -f '{{.Image}}' "$manager")" == "$candidate_manager" &&
     "$(r inspect -f '{{.Image}}' "$ise_worker")" == "$candidate_worker" ]] ||
    fail "Candidate service image identity mismatch."
  # Existing local authenticated Manager canary, extended with the native
  # profile check. The probe has no Docker socket and no ISE credential.
  probe="$(cat "$root/host/probe-management.py")"
  r run --rm --network "${project}_lab-backend" --read-only --cap-drop ALL \
    --security-opt no-new-privileges:true \
    --mount "type=bind,src=$private/mcp-bearer,dst=/run/secrets/mcp-bearer,readonly" \
    --entrypoint python3 panolab-direct-broker:local -c "$probe" --native-ise ||
    fail "Authenticated direct native ISE canary failed."
  trap - EXIT
  say "NATIVE_ISE_ACTIVATION=PASS (candidate services and authenticated capability probe)."
  if [[ "$refresh_native" == 1 ]]; then
    if [[ "$old_manager_image" == "$candidate_manager" ]]; then
      say "NATIVE_ISE_REFRESH=PASS (same Manager; only worker image replaced)."
    else
      say "NATIVE_ISE_REFRESH=PASS (native Manager and worker images replaced)."
    fi
    say "Immediately previous exact images and initial rollback resources retained pending live qualification."
  else
    say "Previous worker and exact rollback image tags retained pending live timing qualification."
  fi
  say "No broker, development container, tunnel, hardware or private data changed."
  exit 0
fi
# Explicit owner-local activation; never performed by routine engineering.
if [[ "$mode" == --activate-single-tree ]]; then
  for n in "$prefix-docker-broker-1" "$prefix-manager-1"; do
    new_exists "$n" && new_valid "$n" && running_new "$n" || fail "Existing management service unavailable: $n"
  done
  dev_valid "$rootless" && running_new "$dev" || fail "Existing managed dev unavailable."
  r exec "$dev" python3 -B -c 'import os; assert all(not n.isdigit() or int(n) in (1,os.getpid()) or open("/proc/"+n+"/stat").read().rsplit(")",1)[1].split()[0]=="Z" for n in os.listdir("/proc"))' || fail "Development is not idle."
  r exec panolab-direct-ise14-worker-1 python -c 'import os,json; p="/results/jobs"; ids=[n for n in os.listdir(p) if n.isdigit()]; assert not ids or json.load(open(os.path.join(p,max(ids,key=int),"job.json")))["state"] in ("succeeded","failed","cancelled","interrupted")' || fail "Vendor worker is not confirmed idle."
  r buildx inspect default | grep -Eq '^Driver:[[:space:]]+docker$' || fail "Default embedded Docker builder required."
  DOCKER_BUILDKIT=1 "${compose[@]}" build docker-broker manager
  bash "$root/host/upgrade-dev-image.sh" "$root" "$sock" "$PANOLAB_WORKSPACE_HOST" "$PANOLAB_CODEX_AUTH_HOST"
  "${compose[@]}" up -d --no-build --no-deps --force-recreate docker-broker manager
  for n in "$prefix-docker-broker-1" "$prefix-manager-1"; do
    running_new "$n" || fail "Restricted management service unavailable: $n"
  done
  # Retire only the known old maintenance sidecar, retaining its owner data.
  maintenance=panolab-direct-trusted-maintenance
  if new_exists "$maintenance"; then
    new_valid "$maintenance" || fail "Unexpected maintenance container; owner inspection required."
    if running_new "$maintenance"; then r stop -t 20 "$maintenance" >/dev/null; fi
    if running_new "$maintenance"; then fail "Old maintenance container still running."; fi
  fi
  say "Restricted services started without a workspace alias. Verify authenticated MCP admission and build access before engineering resumes."
  exit 0
fi
# Establish restart-on-login without sudo. A manually running Docker daemon
# cannot be adopted by systemd; never kill an unknown process to force a swap.
unit="$HOME/.config/systemd/user/panolab-rootless-docker.service"
if ! systemctl --user is-active --quiet panolab-rootless-docker.service; then
  [[ ! -e "$unit" && ! -L "$unit" ]] || fail "Existing inactive user service requires manual inspection: $unit"
  launcher="$HOME/.local/libexec/panolab-rootless-29.1.3/dockerd-rootless.sh"
  [[ -x "$launcher" ]] || fail "Docker 29.1.3 rootless launcher missing."
  mkdir -p "$(dirname "$unit")"
  cat > "$unit" <<'UNIT'
[Unit]
Description=PanoLab rootless Docker (ordinary laptop user)
After=network-online.target
[Service]
Type=simple
# Docker needs delegated cgroup controllers for enforceable per-container limits.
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
  say "Installed owner-user systemd service. The current rootless daemon is foreground/manual."
  say "If a rootless daemon is running manually, stop it in its own terminal and rerun this installer."
  say "No PanoLab containers were changed."
  exit 20
fi
rootless_ok || fail "Systemd-managed rootless Engine did not pass checks."
# Fail closed if anything foreign occupies an expected rootless name.
for n in "$prefix-setup-1" "$prefix-docker-broker-1" "$prefix-repo-git-1" "$prefix-manager-1" "$tunnel"; do
  if new_exists "$n"; then new_valid "$n" || fail "Foreign rootless container: $n"; fi
done
if new_exists "$dev"; then dev_valid "$rootless" || fail "Foreign rootless dev container."; fi
modern_recipe="modern-unified-dev-20261209-native-ofl"
installed_recipe="$(r image inspect -f '{{index .Config.Labels "org.panolab.litex.recipe"}}' panolab-direct-modern:local 2>/dev/null || true)"
if [[ "$installed_recipe" != "$modern_recipe" ]]; then
  r buildx version >/dev/null || fail "Buildx CLI missing; run bash ./panolab-install.sh --finalize-maintenance first."
  say "Building pinned LiteX/BIOS modern tools using BuildKit in rootless Docker."
  # Rebuild the IMAGE only. Never implicitly destroy a running development
  # container or its private workspace when the image recipe changes.
  bash "$root/host/build-modern-image.sh" "$root" "$sock" || fail "Modern image build failed; existing dev untouched."
fi
r run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges:true \
  --env PYTHONDONTWRITEBYTECODE=1 \
  --entrypoint /bin/sh panolab-direct-modern:local -ec \
  'command -v yosys; command -v iverilog; command -v verilator;
   command -v riscv64-unknown-elf-gcc; command -v meson; command -v ninja;
   test "$(openFPGALoader --version)" = "openFPGALoader v1.2.0";
   /usr/local/libexec/panolab/verify-openfpgaloader;
   test -x /usr/local/bin/codex; test -x /usr/local/bin/codex-code-mode-host;
   test -s /opt/panolab/litex/env.sh;
   python3 /opt/panolab/recipes/litex-bootstrap.py \
     --prefix /opt/panolab/litex \
     --lock /opt/panolab/recipes/litex-upstream.lock.json \
     --requirements /opt/panolab/recipes/litex-requirements.txt \
     --verify-only' >/dev/null
images=(panolab-direct-ise14-setup:local panolab-direct-broker:local
        panolab-direct-repo-git:local panolab-direct-manager:local)
need_build=0
for image in "${images[@]}"; do if ! r image inspect "$image" >/dev/null 2>&1; then need_build=1; fi; done
if [[ "$need_build" == 1 ]]; then
  say "Building management images on the laptop rootless Engine."
  DOCKER_BUILDKIT=1 "${compose[@]}" --profile ise-setup build setup docker-broker repo-git manager
fi
# Reuse the original volume to retain authenticated broker state/results.
r volume inspect panolab-direct-connect_management-rpc >/dev/null 2>&1 ||
  r volume create panolab-direct-connect_management-rpc >/dev/null ||
  fail "Could not provision management RPC volume."
say "Starting rootless core management; on-demand ISE setup stays offline."
"${compose[@]}" up -d --no-build --no-recreate docker-broker repo-git manager
for n in "$prefix-docker-broker-1" "$prefix-repo-git-1" "$prefix-manager-1"; do
  running_new "$n" || fail "Rootless $n not running."
done
broker="$prefix-docker-broker-1"
mounted="$(r inspect -f '{{range .Mounts}}{{if eq .Destination "/var/run/docker.sock"}}{{.Source}}{{end}}{{end}}' "$broker")"
[[ "$mounted" == "$sock" ]] || fail "Broker is not bound to rootless Docker socket."
options="$(r exec "$broker" docker info --format '{{json .SecurityOptions}}' 2>/dev/null || true)"
[[ "$options" == *'"name=rootless"'* ]] || fail "Broker does not connect to rootless Engine."
if [[ "$PANOLAB_DEV_USB_PROFILE" != disabled ]]; then
  [[ "$(r inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$broker" |
    sed -n 's/^PANOLAB_DEV_USB_PROFILE=//p')" == "$PANOLAB_DEV_USB_PROFILE" ]] ||
    fail "Refresh the broker with the selected dev USB profile before starting dev."
fi
# In the rootless user namespace, UID 0 maps to the current ordinary
# laptop owner, allowing access to existing owner-only credentials.
# Do not change host permissions or treat namespace root as host root.
if ! new_exists "$dev"; then
  mapfile -d '' -t dev_args < <(python3 -B "$root/docker/control/dev_source.py" --single-run-args "$root" "$PANOLAB_CODEX_AUTH_HOST" "$PANOLAB_DEV_USB_PROFILE" "$private")
  [[ ${#dev_args[@]} -gt 0 ]] || fail "Single-tree mount recipe unavailable."
  dev_start="$(python3 -B "$root/docker/control/dev_source.py" --single-start)"
  r run -d --name "$dev" --restart unless-stopped --label panolab.managed=true \
    "${dev_args[@]}" panolab-direct-modern:local /bin/sh -ec "$dev_start" >/dev/null
else
  [[ "$(r inspect -f '{{.HostConfig.ReadonlyRootfs}}' "$dev")" == true ]] ||
    fail "Existing dev root filesystem is writable. Use the guarded upgrade."
fi
r inspect "$dev" |
  python3 -B "$root/docker/control/dev_source.py" --single-inspect "$root" "$PANOLAB_CODEX_AUTH_HOST" "$PANOLAB_DEV_USB_PROFILE" "$private" ||
  fail "Dev differs from the approved profile. Use the guarded upgrade."
# Repair pre-policy dev containers in place; never recreate or discard work.
restart_policy="$(r inspect -f '{{.HostConfig.RestartPolicy.Name}}' "$dev")"
if [[ "$restart_policy" != unless-stopped ]]; then
  r update --restart unless-stopped "$dev" >/dev/null ||
    fail "Cannot configure automatic restart for the managed dev container."
fi
if ! running_new "$dev"; then
  say "Starting verified existing dev container."
  r start "$dev" >/dev/null || fail "Could not restart the managed dev container."
fi
running_new "$dev" || fail "Rootless dev container failed."
current_modern_image="$(r image inspect -f '{{.Id}}' panolab-direct-modern:local)"
dev_image="$(r inspect -f '{{.Image}}' "$dev")"
if [[ "$dev_image" != "$current_modern_image" ]]; then
  say "NOTICE: the existing development container runs an older image. Preserving it and all mounts."
  say "Pinned LiteX tools are baked into the new image; explicit controlled dev-container migration is required."
else
  r exec "$dev" /bin/sh -ec \
    'test -s /opt/panolab/litex/env.sh && command -v riscv64-unknown-elf-gcc && command -v meson' >/dev/null ||
    fail "New development image lacks the pinned LiteX toolchain."
fi
probe="$(python3 -B "$root/docker/control/dev_source.py" --single-probe)"
r exec "$dev" /bin/sh -ec "$probe" >/dev/null ||
  fail "Rootless canonical source probe failed."
r exec "$dev" /bin/sh -ec 'command -v yosys && command -v iverilog && command -v verilator && test -x /usr/local/bin/codex' >/dev/null ||
  fail "Rootless development tools failed."
for pair in 'cpu.max:max 100000' 'memory.max:max' 'pids.max:256'; do
  key="${pair%%:*}"; expect="${pair#*:}"
  actual="$(r exec "$dev" cat "/sys/fs/cgroup/$key" | tr -d '\r')"
  [[ "$actual" == "$expect" ]] || fail "Kernel resource quota $key differs from expected."
done
r exec "$dev" /usr/local/bin/codex login status >/dev/null ||
  fail "Codex login unavailable; authenticate inside the rootless dev container and rerun."
say "PASS: tools, unrestricted CPU and memory, 256 PIDs, Codex credentials."
# Authenticated MCP test from an ephemeral container on the PRIVATE bridge.
# Never print credentials, publish MCP ports or use system Docker.
probe="$(cat "$root/host/probe-management.py")"
# Match Compose's project-scoped bridge and verify its labels before
# attaching the one-shot authenticated MCP probe.
mcp_network="${project}_lab-backend"
network_owner="$(r network inspect "$mcp_network" \
  --format '{{index .Labels "com.docker.compose.project"}}/{{index .Labels "com.docker.compose.network"}}' \
  2>/dev/null || true)"
[[ "$network_owner" == "$project/lab-backend" ]] ||
  fail "Expected project-owned rootless MCP bridge unavailable."
r run --rm --network "$mcp_network" --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount "type=bind,src=$private/mcp-bearer,dst=/run/secrets/mcp-bearer,readonly" \
  --entrypoint python3 panolab-direct-broker:local -c "$probe" ||
  fail "Authenticated MCP test failed; rootless services retained."
say "PASS: rootless manager and MCP broker; starting private tunnel."
# Standalone rootless deployment: never touch the system Docker Engine.
if ! "${compose[@]}" up -d --no-build --no-recreate tunnel; then
  fail "Rootless tunnel failed to start."
fi
sleep 5
running_new "$tunnel" || fail "Rootless tunnel is not running."
say "SUCCESS: rootless Docker PanoLab stack deployed on your laptop."
say "Confirm authenticated remote lab_status and repo_status separately."
say "No host package install, global Docker cleanup, ISE installation or FPGA programming."
