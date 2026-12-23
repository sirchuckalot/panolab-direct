#!/usr/bin/env bash
# For the maintainer, after a deliberate change to a recipe or Compose file.
# Needs Docker Compose. Installing PanoLab does not.
#   host/render-recipes.sh          write host/containers.json
#   host/render-recipes.sh --check  only say whether it is up to date
# COMPOSE names another Compose program, for example COMPOSE=/path/to/docker-compose.
set -euo pipefail
cd "$(dirname "$0")/.."
read -ra compose <<< "${COMPOSE:-docker compose}"
lab=(host/compose.consolidated-access.yaml host/compose.consolidated-development.yaml host/compose.install.yaml)
setup=(docker/compose.setup.yaml docker/compose.setup.install.yaml)
work="$(mktemp -d)"
trap 'rm -r "$work"' EXIT

# Merge without filling in anything from this computer: variables and paths stay as written.
render() {
  local args=() name
  for name in "$@"; do args+=(-f "$name"); done
  "${compose[@]}" -p panolab --profile '*' "${args[@]}" config --format json --no-interpolate --no-path-resolution
}
render "${lab[@]}" > "$work/lab"
render "${setup[@]}" > "$work/setup"
python3 - "$work" "${lab[@]}" "${setup[@]}" > "$work/containers.json" <<'PY'
import hashlib, json, sys
from pathlib import Path
work, *sources = sys.argv[1:]
lab, setup = (json.loads(Path(work, name).read_text()) for name in ("lab", "setup"))
for folder, project in (("host", lab), ("docker", setup)):
    for service in project["services"].values():
        service["folder"] = folder  # relative paths start here
print(json.dumps({
    "about": "Made by host/render-recipes.sh from the Compose files below. Do not edit.",
    "sources": {name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in sources},
    "services": {**lab["services"], **setup["services"]},
    "networks": {**lab["networks"], **setup["networks"]},
}, indent=1, sort_keys=True))
PY

if [[ ${1:-} == --check ]]; then
  cmp "$work/containers.json" host/containers.json
  echo "RECIPES=UP_TO_DATE"
  exit
fi
cp "$work/containers.json" host/containers.json
echo "RECIPES=RENDERED"
