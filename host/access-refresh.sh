#!/usr/bin/env bash
# Run from the canonical laptop checkout after source review and job drain.
# The recorded successful deployment, never live inspection alone, admits refresh.
set -Eeuo pipefail
umask 077
unset DOCKER_HOST DOCKER_CONTEXT
die() { printf '%s\n' "$*" >&2; exit 1; }

(( EUID != 0 )) && [[ -t 0 && -t 1 ]] || die 'Use the owner-local terminal.'
repo=$(pwd -P)
[[ $repo == "$HOME/Projects/repos/panolab-direct-main" ]] || die 'Use the canonical laptop checkout.'
socket="/run/user/$(id -u)/docker.sock"
[[ -S $socket && -O $socket && ! -L $socket ]] || die 'Rootless Docker socket unavailable.'
engine() { docker -H "unix://$socket" "$@"; }
engine info --format '{{json .SecurityOptions}}' | grep -F '"name=rootless"' >/dev/null
builder=$(engine buildx inspect default)
awk -v socket="unix://$socket" '
  $1 == "Driver:" && $2 == "docker" { driver = 1 }
  $1 == "Endpoint:" { endpoints++; local_endpoint = ($2 == "default" || $2 == socket) }
  END { exit !(driver && endpoints == 1 && local_endpoint) }
' <<< "$builder"

model=build/final-native-cutover.vdLW2w1Q/final-model.json
printf '%s  %s\n' 6a5d20a637020e28767cd151cf28add1e2323100c2dc01f15c548ce8378885e7 "$model" |
  sha256sum --check --status
access=manager-consolidated
container=panolab-direct-mcp-access
project=panolab-native
base=panolab-direct-repo-git:local
base_id=sha256:89094557a961ff6a339ab9b66c1f8fdaadd38c04f4c966e2b247ddd7801eb8d3
# Serialize refreshes; keep private runtime journal in ignored build storage.
[[ -d build && ! -L build && -O build ]] || die 'Invalid build directory.'
journal=build/access-refresh-state.json
seed=host/access-refresh-baseline.json
[[ ! -L build/access-refresh.lock ]] || die 'Invalid refresh lock.'
exec 9>>build/access-refresh.lock
flock -n 9 || die 'Another access refresh is running.'
state() { python3 -B host/access-refresh-state.py "$journal" "$seed" "$@"; }
old_id=$(state read)
fingerprint() {
  engine container inspect --format '{{.Id}} {{.Image}} {{.State.StartedAt}} {{.State.Running}}' "$@"
}
workers=$(fingerprint panolab-direct-dev-1 panolab-direct-ise14-worker-1)
old=$(engine container inspect --format '{{.Image}} {{.State.Running}} {{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.service"}}' "$container")
[[ $old == "$old_id true $project $access" ]] || die 'Live access differs from the last recorded successful deployment.'
check_base() {
  [[ $(engine image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}}' "$base") == "$base_id linux/amd64" ]]
}
check_base

work=$(mktemp -d "$repo/build/git-autonomy-access-refresh.XXXXXXXX")
tag="panolab-direct-manager:${work##*/}"
engine buildx build --builder default --platform linux/amd64 --load --pull=false \
  --target access --build-arg "GIT_IMAGE=$base" --tag "$tag" \
  -f "$repo/docker/control/Native.Dockerfile" "$repo/docker"
check_base
image=$(engine image inspect --format '{{.Id}}' "$tag")
[[ $image =~ ^sha256:[0-9a-f]{64}$ ]] || die 'Invalid built image identity.'

# Exercise the packaged gateway with disposable Git fixtures. No lab mounts,
# credentials, live Git metadata or network are available to the test.
engine run --rm -i --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges --tmpfs /tmp:rw,nosuid,nodev,size=32m \
  --entrypoint python3 "$image" -I -B -c '
import importlib.util
import sys
spec = importlib.util.spec_from_file_location(
    "repo_gateway", "/usr/local/bin/panolab-repo-gateway.py")
gateway = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = gateway
spec.loader.exec_module(gateway)
exec(compile(sys.stdin.read(), "test_repo_gateway.py", "exec"))
' < docker/control/test_repo_gateway.py

# Reuse the effective cutover configuration with only the access service
# selected and its pretested image substituted.
python3 -B - "$model" "$work/access.json" "$repo" "$image" <<'PY'
import json
import sys
from pathlib import Path

saved, output, repo, image = sys.argv[1:]
model = json.loads(Path(saved).read_text())
name = "manager-consolidated"
access = model["services"][name]
access.pop("build")
access["image"] = image
for mount in access["volumes"]:
    if mount["type"] == "bind":
        if not Path(mount["source"]).exists():
            sys.exit("A saved access bind source is missing")
        mount["bind"]["create_host_path"] = False
if not any(mount.get("source") == repo and mount["target"] == "/repo"
           for mount in access["volumes"]):
    sys.exit("Saved access config does not match the canonical checkout")
model["services"] = {name: access}
Path(output).write_text(json.dumps(model, indent=2) + "\n")
PY

refresh() { engine compose -p "$project" -f "$work/access.json" "$@"; }
refresh config --quiet
[[ $(fingerprint panolab-direct-dev-1 panolab-direct-ise14-worker-1) == "$workers" ]] ||
  die 'A worker changed during the prebuild.'
[[ $(engine container inspect --format '{{.Image}} {{.State.Running}}' "$container") == "$old_id true" ]] ||
  die 'Live access changed during the prebuild.'
refresh up -d --no-deps --no-build --pull never --force-recreate "$access"
[[ $(engine container inspect --format '{{.Image}} {{.State.Running}}' "$container") == "$image true" ]]
[[ $(fingerprint panolab-direct-dev-1 panolab-direct-ise14-worker-1) == "$workers" ]]

ingress=/var/lib/panolab-mcp/ingress/manager.sock
init='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"owner-local-access-refresh","version":"1"}}}'
for ((attempt=0; attempt<30; attempt++)); do
  if curl -q -fsS --noproxy '*' --max-time 2 --unix-socket "$ingress" \
      -H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream' \
      --data-binary "$init" http://localhost/mcp 2>/dev/null |
    python3 -B -c 'import json,sys; body=sys.stdin.read(); rows=[s[5:].strip() for s in body.splitlines() if s.startswith("data:")] or [body]; sys.exit(not any(m.get("id")==1 and m.get("result",{}).get("protocolVersion")=="2025-06-18" for m in map(json.loads, rows)))' 2>/dev/null; then
    [[ $(engine container inspect --format '{{.Image}} {{.State.Running}} {{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.service"}}' "$container") == "$image true $project $access" ]] ||
      die 'Access identity changed before recording success.'
    [[ $(fingerprint panolab-direct-dev-1 panolab-direct-ise14-worker-1) == "$workers" ]] ||
      die 'A worker changed before recording success.'
    state record "$old_id" "$image" "${work##*/}"
    printf 'Access initialized locally with %s. Verify a fresh external MCP session.\n' "$image"
    exit 0
  fi
  sleep 1
done
die 'Local MCP initialization failed. Inspect the access service from the owner console.'
