#!/usr/bin/env bash
# Scoped replacement of the existing PanoLab modern dev container.
# Preserves host-bound workspace, old container rollback, tunnel and ISE.
set -Eeuo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
(( $# == 4 )) || { echo "Usage (internal): upgrade-dev-image.sh ROOT SOCKET WORKSPACE CODEX_AUTH" >&2; exit 2; }
root="$(realpath -e "$1")"; socket="$2"
workspace="$(realpath -e "$3")"; auth="$(realpath -e "$4")"
dev=panolab-direct-dev-1
image=panolab-direct-modern:local
recipe=modern-unified-dev-20261123-v2
r() { docker -H "unix://$socket" "$@"; }
die() { echo "PANOLAB DEV UPGRADE BLOCKED: $*" >&2; exit 9; }
say() { printf 'PanoLab dev upgrade: %s\n' "$*"; }
[[ "$(id -u)" != 0 && -S "$socket" ]] || die "Expected ordinary user/rootless socket."
[[ "$(r info --format '{{json .SecurityOptions}}')" == *'"name=rootless"'* ]] || die "Rootless Engine required."
[[ -d "$root/.git" ]] || die "Expected PanoLab checkout missing."
storage="$(python3 -B "$root/host/storage_paths.py" "$root")" || die "External storage unavailable."
[[ "$workspace" == "${storage#*$'\n'}/agent-workspace" && "$auth" == "${storage%%$'\n'*}/codex-auth" ]] ||
  die "Unexpected private bind paths."
python3 -B "$root/docker/control/dev_source.py" "$root" || die "Canonical source admission failed."
source_probe="$(python3 -B "$root/docker/control/dev_source.py" --single-probe)"
old_present=0; old_running=false; old_layout=absent
if r container inspect "$dev" >/dev/null 2>&1; then
  old_present=1
  old_layout="$(r inspect "$dev" | python3 -c '
import json,sys
sys.path.insert(0,sys.argv[1]+"/docker/control")
from dev_source import mount_layout, single_tree_layout
c=json.load(sys.stdin)[0]; root,work,auth=sys.argv[1:]
assert c["Config"]["Labels"].get("panolab.managed")=="true"
assert c["Config"]["User"]=="0:0"
assert not c["HostConfig"]["Privileged"]
assert any("no-new-privileges" in s for s in c["HostConfig"].get("SecurityOpt",[]))
assert any(s.lower()=="all" for s in c["HostConfig"].get("CapDrop",[]))
if single_tree_layout(c["Mounts"],c["HostConfig"].get("Tmpfs") or {},root,auth):
    assert c["Config"]["WorkingDir"]=="/repo"
    assert "CODEX_HOME=/tmp/panolab-codex" in c["Config"]["Env"]
    print("single-tree"); sys.exit(0)
assert c["Config"]["WorkingDir"]=="/workspace"
assert "CODEX_HOME=/codex-auth" in c["Config"]["Env"]
expected={"/workspace":(work,False),"/codex-auth":(auth,False)}
legacy=(("gateware",False),("agent",False),("boards",True),
        ("specs",True),("tests",True),("docs",True),("host",True),
        ("docker/modern",True))
previous=(("projects",True),("boards",True),("shared",True),
         ("third_party",True),("agent",False),("specs",True),
         ("tests",True),("docs",True),("host",True),("docker/modern",True))
def layout(mounts):
    result=dict(expected)
    for name,ro in mounts:
        result["/repo/"+name]=(root+"/"+name,ro)
    return result
mounts=[x for x in c["Mounts"] if
        not (x["Type"]=="tmpfs" and x["Destination"] in ("/tmp","/home"))]
got={x["Destination"]:(x["Source"],not x["RW"]) for x in mounts if x["Type"]=="bind"}
assert len(got)==len(mounts), "Unexpected mount type or duplicate destination"
layouts={"legacy":layout(legacy),"previous":layout(previous),
         "current":layout(previous+(("research",True),))}
kind=next((name for name,expected in layouts.items() if got==expected),None)
if mount_layout(c["Mounts"],c["HostConfig"].get("Tmpfs") or {},root,work,auth):
    kind="canonical"
assert kind is not None, "Unexpected bind mount set"
print(kind)
' "$root" "$workspace" "$auth")" || die "Dev container differs from approved configuration; unchanged."
  old_running="$(r inspect -f '{{.State.Running}}' "$dev")"
fi
label="$(r image inspect -f '{{index .Config.Labels "org.panolab.litex.recipe"}}' "$image" 2>/dev/null || true)"
if [[ "$label" != "$recipe" || "${PANOLAB_REBUILD_DEV:-0}" == 1 ]]; then
  say "Building the SAME modern development image with the unified toolchain."
  r buildx version >/dev/null || die "Buildx CLI missing; run --finalize-maintenance first."
  r buildx inspect default | grep -Eq '^Driver:[[:space:]]+docker$' ||
    die "Default embedded Docker builder required."
  r buildx build --builder default --platform linux/amd64 --load -t "$image" "$root/docker/modern" || die "Build failed; old dev untouched."
fi
new_id="$(r image inspect -f '{{.Id}}' "$image")"
[[ "$(r image inspect -f '{{index .Config.Labels "org.panolab.litex.recipe"}}' "$image")" == "$recipe" ]] ||
  die "Missing unified image label."
say "Offline, read-only image smoke test."
r run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true --env PYTHONDONTWRITEBYTECODE=1 \
  --entrypoint /bin/sh "$image" -ec '
command -v python3; command -v yosys; command -v verilator; command -v iverilog
command -v riscv64-unknown-elf-gcc; command -v meson; command -v ninja; command -v codex
test -s /opt/panolab/litex/env.sh
python3 /opt/panolab/recipes/litex-bootstrap.py \
  --prefix /opt/panolab/litex --lock /opt/panolab/recipes/litex-upstream.lock.json \
  --requirements /opt/panolab/recipes/litex-requirements.txt --verify-only' ||
  die "Image smoke failed; old dev untouched."
same_image=false
if (( old_present )); then
  if [[ "$(r inspect -f '{{.Image}}' "$dev")" == "$new_id" ]]; then
    same_image=true
    if [[ "$old_layout" == single-tree ]] &&
       [[ "$(r inspect -f '{{.HostConfig.Memory}}:{{.HostConfig.NanoCpus}}:{{.HostConfig.MemorySwap}}' "$dev")" == "0:0:0" ]] &&
       [[ "$(r inspect -f '{{.HostConfig.ReadonlyRootfs}}' "$dev")" == true ]] &&
       [[ "$(r inspect -f '{{json .Config.Env}}' "$dev" | python3 -c 'import json,sys; print("yes" if {"HOME=/tmp","XDG_CACHE_HOME=/tmp/.cache","PYTHONDONTWRITEBYTECODE=1"} <= set(json.load(sys.stdin)) else "no")')" == yes ]]; then
      r exec "$dev" /bin/sh -ec "$source_probe"
      say "DEV_IMAGE_AND_SOURCE_MOUNTS_ALREADY_CURRENT=1; no container replacement."
      exit 0
    fi
    say "Current image uses previous source mounts; controlled source-mount replacement required."
  fi
fi
while IFS= read -r prior; do
  [[ -z "$prior" ]] && continue
  [[ "$(r inspect -f '{{.State.Status}}|{{index .Config.Labels "panolab.managed"}}' "$prior")" == 'exited|true' ]] ||
    die "Existing rollback is not a stopped managed dev container."
done <<< "$(r ps -a --format '{{.Names}}' --filter "name=^/?$dev-rollback-")"
backup="$dev-rollback-$(date -u +%Y%m%dT%H%M%SZ)-$(python3 -B -c 'import uuid;print(uuid.uuid4().hex)')"
r container inspect "$backup" >/dev/null 2>&1 && die "Backup container name already occupied."
renamed=0
rollback() {
  local rc=$?
  trap - ERR INT TERM
  set +e
  echo "DEV_UPGRADE_FAILED=$rc; restoring the previous dev if possible" >&2
  if (( renamed )); then
    if r container inspect "$dev" >/dev/null 2>&1; then
      r stop -t 10 "$dev" >/dev/null 2>&1
      r rm "$dev" >/dev/null 2>&1
    fi
    r rename "$backup" "$dev" || echo "RESTORE_MANUAL: rename $backup to $dev" >&2
    if [[ "$old_running" == true ]]; then r start "$dev" >/dev/null || :; fi
  elif (( ! old_present )); then
    if r container inspect "$dev" >/dev/null 2>&1; then
      r stop -t 10 "$dev" >/dev/null 2>&1
      r rm "$dev" >/dev/null 2>&1
    fi
  elif [[ "$old_running" == true ]]; then
    r start "$dev" >/dev/null 2>&1
  fi
  exit "$rc"
}
trap rollback ERR
trap 'false' INT TERM
if (( old_present )); then
  say "Stopping only old dev; preserving all workspace and private data."
  if [[ "$old_running" == true ]]; then r stop -t 20 "$dev" >/dev/null; fi
  r rename "$dev" "$backup"
  renamed=1
fi
mapfile -d '' -t dev_args < <(python3 -B "$root/docker/control/dev_source.py" --single-run-args "$root" "$auth")
[[ ${#dev_args[@]} -gt 0 ]] || die "Single-tree mount recipe unavailable."
dev_start="$(python3 -B "$root/docker/control/dev_source.py" --single-start)"
say "Starting replacement dev with the canonical writable checkout and ignored build root."
r run -d --name "$dev" --restart unless-stopped --label panolab.managed=true \
  "${dev_args[@]}" "$new_id" /bin/sh -ec "$dev_start" >/dev/null
[[ "$(r inspect -f '{{.State.Running}}' "$dev")" == true ]]
[[ "$(r inspect -f '{{.Image}}' "$dev")" == "$new_id" ]]
[[ "$(r inspect -f '{{.HostConfig.ReadonlyRootfs}}' "$dev")" == true ]]
r exec "$dev" /bin/sh -ec 'test "$HOME" = /tmp && test -w "$HOME" && test -w /repo/build && ! test -w /codex-auth && ! test -w /usr/local/bin'

r inspect --format '{{json .Mounts}} {{json .HostConfig.Tmpfs}}' "$dev" |
  python3 -B "$root/docker/control/dev_source.py" --single-mounts "$root" "$auth"
r exec "$dev" /bin/sh -ec "$source_probe"
say "Testing new dev tools, source, Codex credentials and firmware."
r exec -e PYTHONDONTWRITEBYTECODE=1 "$dev" /bin/sh -ec '
command -v yosys; command -v iverilog; command -v verilator
command -v riscv64-unknown-elf-gcc; command -v meson; command -v ninja
test -x /usr/local/bin/codex; test -s /opt/panolab/litex/env.sh'
r exec "$dev" /usr/local/bin/codex login status >/dev/null
for pair in 'cpu.max:max 100000' 'memory.max:max' 'pids.max:256'; do
  key="${pair%%:*}"; expect="${pair#*:}"
  [[ "$(r exec "$dev" cat "/sys/fs/cgroup/$key" | tr -d '\r')" == "$expect" ]]
done
r exec -e PYTHONDONTWRITEBYTECODE=1 "$dev" /bin/sh -ec \
  'cd /repo && python3 shared/source_registry.py verify --project projects/rescue/project.toml' >/dev/null
# No flashing or ISE invocation: source-only BIOS/HDL compilation.
out="/repo/build/upgrade-smoke"
r exec "$dev" /bin/sh -ec 'test ! -e /repo/build/upgrade-smoke'
r exec -e PANOLAB_LAB_MAC=02:00:00:00:00:fa \
  -e PANOLAB_RESCUE_OUT="$out" -e PYTHONDONTWRITEBYTECODE=1 \
  "$dev" bash /repo/projects/rescue/build.sh >/dev/null
r exec "$dev" /bin/sh -ec \
  "test -s '$out/software/bios/bios.bin' && test -s '$out/gateware/pano_logic_g2.v' && \
   iverilog -g2012 -i -tnull -s pano_logic_g2 '$out/gateware/pano_logic_g2.v'"
trap - ERR INT TERM
say "DEV_UPGRADE_RESULT=PASS; unified tools image accepted."
say "IMAGE_ID=$new_id"
say "BIOS_AND_HDL_ARTIFACTS=$out (temporary smoke build; not a source tree)"
if (( old_present )); then
  say "ROLLBACK_CONTAINER=$backup (stopped; preserved temporarily, not another service)."
fi
say "ISE, manager, broker, tunnel and FPGA untouched."
