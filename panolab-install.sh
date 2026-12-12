#!/usr/bin/env bash
# Owner-local rootless checks and provisioning. Runtime recipes live in host/.
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd -P)"
exec bash "$root/host/rootless-install.sh" "$@"
