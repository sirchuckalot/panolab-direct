#!/usr/bin/env bash
# Run once on Ubuntu 20.04, before panolab-install.sh. Adds what Ubuntu's own Docker needs to run
# without administrator rights. The Docker that is already there, and its containers, do not change.
#   sudo bash host/prepare/ubuntu-20.04.sh          add it
#   sudo bash host/prepare/ubuntu-20.04.sh remove   take away what this script added
set -euo pipefail
stop() { echo "STOP: $*"; exit 1; }
made=/var/lib/panolab-prepared programs=/usr/local/bin
files=(rootlesskit rootlesskit-docker-proxy dockerd-rootless.sh)
user="${SUDO_USER:-}"
[[ $(id -u) == 0 && -n $user && $user != root ]] || stop "run this with sudo, from your own account"

if [[ ${1:-} == remove ]]; then
  [[ -e $made ]] || stop "this script has not added anything"
  [[ ! -e /var/lib/panolab-made-by-install ]] || stop "uninstall PanoLab first: bash panolab-install.sh uninstall"
  mapfile -t packages < "$made"
  (( ${#packages[@]} == 0 )) || apt-get remove -y --purge "${packages[@]}"
  rm -f -- "${files[@]/#/$programs/}" "$made"
  echo "PREPARATION REMOVED"
  exit
fi

[[ $(. /etc/os-release; echo "$ID $VERSION_ID") == "ubuntu 20.04" ]] || stop "this step is for Ubuntu 20.04. See INSTALL.md."
command -v dockerd >/dev/null || stop "Docker is not installed. On Ubuntu 20.04 it is the package docker.io."
if [[ ! -e $made ]]; then
  for name in "${files[@]}"; do
    [[ ! -e $programs/$name ]] || stop "$programs/$name already exists and this script did not make it"
  done
  for name in uidmap slirp4netns; do
    [[ $(dpkg-query -W -f '${Status}' "$name" 2>/dev/null) == "install ok installed" ]] || echo "$name"
  done > "$made"
fi
apt-get update -q || echo "Some package lists did not update. Continuing."
apt-get install -y uidmap slirp4netns

# Ubuntu 20.04 has no package for these two: RootlessKit, and Docker's own start script.
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
cd "$work"
fetch() { curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --remote-name "$1"; }
fetch https://github.com/rootless-containers/rootlesskit/releases/download/v0.14.6/rootlesskit-x86_64.tar.gz
fetch https://raw.githubusercontent.com/moby/moby/v20.10.21/contrib/dockerd-rootless.sh
sha256sum --check --quiet <<'SUMS' || stop "a download is damaged"
cb44480e8e669f2ae5c2a27495b6cbf195fd1e3debde9c783e727c565fc40abc  rootlesskit-x86_64.tar.gz
07fd43a5adad652bb9d15d5cec851c0f563fe1cf8c5f0d5123b45b0e118404dd  dockerd-rootless.sh
SUMS
tar -xzf rootlesskit-x86_64.tar.gz
install -m 0755 "${files[@]}" "$programs/"

# The range of IDs the user's containers live in. Ubuntu normally sets it when it creates the account.
grep -q "^$user:" /etc/subuid || usermod --add-subuids 100000-165535 "$user"
grep -q "^$user:" /etc/subgid || usermod --add-subgids 100000-165535 "$user"
echo "PREPARATION OK. Next: bash panolab-install.sh"
