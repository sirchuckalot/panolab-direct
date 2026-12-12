#!/usr/bin/env bash
# Scoped replacement of the existing PanoLab modern dev container.
# Preserves host-bound workspace, old container rollback, tunnel and ISE.
set -Eeuo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
if ! { (( $# == 4 )) || { (( $# == 5 )) && [[ "$5" == --preflight ]]; }; }; then
  echo "Usage (internal): upgrade-dev-image.sh ROOT SOCKET WORKSPACE CODEX_AUTH [--preflight]" >&2
  exit 2
fi
if [[ "${5:-}" != --preflight ]]; then
  echo "Legacy development replacement is retired. See host/compose.consolidated-development.yaml." >&2
  exit 9
fi
root="$(realpath -e "$1")"; socket="$2"
workspace="$(realpath -e "$3")"; auth="$(realpath -e "$4")"
dev=panolab-direct-dev-1
image=panolab-direct-modern:local
recipe=modern-unified-dev-20261209-native-ofl
r() { docker -H "unix://$socket" "$@"; }
die() { echo "PANOLAB DEV UPGRADE BLOCKED: $*" >&2; exit 9; }
say() { printf 'PanoLab dev upgrade: %s\n' "$*"; }
[[ "$(id -u)" != 0 && -S "$socket" ]] || die "Expected ordinary user/rootless socket."
[[ "$(r info --format '{{json .SecurityOptions}}')" == *'"name=rootless"'* ]] || die "Rootless Engine required."
[[ -d "$root/.git" ]] || die "Expected PanoLab checkout missing."
storage="$(python3 -B "$root/host/storage_paths.py" "$root")" || die "External storage unavailable."
config="${storage%%$'\n'*}"
profile="${PANOLAB_DEV_USB_PROFILE-disabled}"
python3 -B "$root/docker/control/dev_source.py" --usb-preflight "$profile" "$config" ||
  die "Dev USB profile prerequisites failed. Check USB directory and private firmware."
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
c=json.load(sys.stdin)[0]; root,work,auth,config=sys.argv[1:]
assert c["Config"]["Labels"].get("panolab.managed")=="true"
assert c["Config"]["User"]=="0:0"
assert not c["HostConfig"]["Privileged"]
assert c["HostConfig"].get("NetworkMode") != "host"
assert not any(c["HostConfig"].get(k) for k in ("Devices","DeviceRequests","DeviceCgroupRules"))
assert any("no-new-privileges" in s for s in c["HostConfig"].get("SecurityOpt",[]))
assert any(s.lower()=="all" for s in c["HostConfig"].get("CapDrop",[]))
host=c["HostConfig"]
for profile in ("disabled", "usb", "xilinx"):
    if single_tree_layout(c["Mounts"],host.get("Tmpfs") or {},root,auth,
                          profile=profile,config=config,host=host):
        assert c["Config"]["WorkingDir"]=="/repo"
        assert "CODEX_HOME=/tmp/panolab-codex" in c["Config"]["Env"]
        print("single-tree:"+profile); sys.exit(0)
if single_tree_layout(c["Mounts"],c["HostConfig"].get("Tmpfs") or {},root,auth,legacy_alias=True):
    assert c["Config"]["WorkingDir"]=="/repo"
    assert "CODEX_HOME=/tmp/panolab-codex" in c["Config"]["Env"]
    print("retired-alias"); sys.exit(0)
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
' "$root" "$workspace" "$auth" "$config")" || die "Dev container differs from approved configuration; unchanged."
  old_running="$(r inspect -f '{{.State.Running}}' "$dev")"
fi
mapfile -d '' -t dev_args < <(python3 -B "$root/docker/control/dev_source.py" --single-run-args "$root" "$auth" "$profile" "$config")
[[ ${#dev_args[@]} -gt 0 ]] || die "Single-tree mount recipe unavailable."
dev_start="$(python3 -B "$root/docker/control/dev_source.py" --single-start)"
say "Current dev layout and selected profile preflight passed."
