#!/usr/bin/env bash
# PanoLab installer: one file, one command. PanoLab runs in its own Docker without administrator rights.
#   bash panolab-install.sh             install, or continue after a stop or a correction
#   bash panolab-install.sh connect     later: store the OpenAI tunnel ID and key, turn the tunnel on
#   bash panolab-install.sh codex       later: sign Codex in
#   bash panolab-install.sh github      later: store a GitHub token, so git push works from this folder
#   bash panolab-install.sh uninstall   remove everything this installer made
# Put the ISE tar and Xilinx.lic in ~/panolab-files first, or give the folder: --files DIR
# This file only drives. The Dockerfiles in docker/ say what is in each container. The Compose files
# say how it runs. host/install-containers.py follows both, host/install-system.sh sets up the tunnel
# service and the USB cable rule. Installs no packages: INSTALL.md has the preparation for each Linux.
set -Eeuo pipefail
stop() { echo "STOP: $*"; exit 1; }
umask 077
export PYTHONDONTWRITEBYTECODE=1 PATH="$PATH:/usr/sbin:/sbin"
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DOCKER_HOST="unix://$XDG_RUNTIME_DIR/docker.sock"  # PanoLab's own Docker, never the laptop's
unset DOCKER_CONTEXT
root="$(cd "$(dirname "$0")" && pwd -P)"
record="$HOME/panolab-install"
log="$record/install.log"
steps="$root/host/install-containers.py"
service=panolab-rootless-docker.service
unit="$HOME/.config/systemd/user/$service"
images="$HOME/.local/share/docker"
tar_name=Xilinx_ISE_DS_Lin_14.7_1015_1.tar

folders() {
  config="${PANOLAB_CONFIG_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/panolab}"
  data="${PANOLAB_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/panolab}"
}

# Find out by trying, not by the name of the distribution, whether Docker can run without root here.
check_rootless() {
  local tool missing=() file said
  local help="Prepare this laptop once, as INSTALL.md says. On Ubuntu 20.04: sudo bash host/prepare/ubuntu-20.04.sh"
  for tool in dockerd containerd iptables newuidmap newgidmap slirp4netns rootlesskit dockerd-rootless.sh; do
    command -v "$tool" >/dev/null || missing+=("$tool")
  done
  (( ${#missing[@]} == 0 )) || stop "not on this computer: ${missing[*]}. $help"
  for file in /etc/subuid /etc/subgid; do
    grep -qE "^($(id -un)|$(id -u)):[0-9]+:[0-9]{5,}$" "$file" || stop "$file has no range for $(id -un). $help"
  done
  [[ -d $XDG_RUNTIME_DIR ]] || stop "$XDG_RUNTIME_DIR is missing. Log in as $(id -un) directly, not through su."
  said="$(rootlesskit --net=slirp4netns --mtu=65520 --disable-host-loopback --copy-up=/etc true 2>&1)" ||
    stop "this computer does not let your user run containers: ${said##*$'\n'} $help"
}

# PanoLab's own Docker: a service of this user, with its own images. The laptop's Docker is not involved.
start_docker() {
  local left
  if ! cmp -s "host/$service" "$unit"; then
    mkdir -p "$(dirname "$unit")"
    install -m 0644 "host/$service" "$unit"
    systemctl --user daemon-reload
    systemctl --user enable "$service"
    systemctl --user restart "$service"
  fi
  systemctl --user start "$service"
  for left in $(seq 60); do
    docker info >/dev/null 2>&1 && break
    sleep 1
  done
  docker info || { systemctl --user status --no-pager "$service"; return 1; }
  [[ $(docker info -f '{{.SecurityOptions}}') == *name=rootless* ]] || { echo "this Docker is not rootless"; return 1; }
  if [[ $(docker info -f '{{.Driver}}') == vfs ]]; then
    echo "Docker cannot layer images on this disk or kernel, so they would fill the disk"
    return 1
  fi
}

# The archive is checked again, as administrator, before it is used.
stage_native_tunnel() {
  local name=tunnel-client-runtime-v0.0.21-linux-amd64.zip stage="$root/build/native-tunnel-v0.0.21"
  [[ ! -s $stage/$name ]] || return 0
  mkdir -p "$stage"
  curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' --output "$stage/part" \
    "https://github.com/openai/tunnel-client/releases/download/v0.0.21/$name"
  echo "fa53182b766aeaceb652d86aee291c48daf7b90b5d73586dba370f4c1801325e  $stage/part" | sha256sum --check
  mv -- "$stage/part" "$stage/$name"
}

prepare() {
  local path
  # Never touch an install this script did not make, like the one on the current laptop.
  if [[ ! -e $record/started ]]; then
    for path in "$config" "$data" "$unit" "$images" "$XDG_RUNTIME_DIR/docker.sock"; do
      [[ ! -e $path ]] || stop "$path already exists: this computer has PanoLab or rootless Docker. Nothing was changed."
    done
  fi
  mkdir -p "$record"
  touch "$record/started"
  mkdir -p "$data"/{Xilinx,ise-work/worker/projects,dev-mcp} "$config"/{codex-auth,github-git-auth} build/ise-staging
  chmod 700 "$config" "$data" "$data"/{Xilinx,ise-work,ise-work/worker,dev-mcp}
  chmod 755 "$data/ise-work/worker/projects"
  # Passwords the containers use among themselves. The first must have no line end.
  [[ -s $config/mcp-bearer ]] ||
    python3 -c 'import secrets; print("Bearer " + secrets.token_urlsafe(40), end="")' > "$config/mcp-bearer"
  [[ -s $data/ise-work/worker/worker-token ]] ||
    python3 -c 'import secrets; print(secrets.token_urlsafe(40))' > "$data/ise-work/worker/worker-token"
}

# find_input NAME KEPT prints where the file is: from an earlier run, or in the files folder.
find_input() {
  local found=$2
  [[ -f $found ]] || found="$(find -L "$files" -maxdepth 2 -type f -name "$1" 2>/dev/null | sort | head -n 1)"
  [[ -n $found ]] && { realpath -- "$found"; return; }
  echo "MISSING: $1 (looked in $files)" >&2
  return 1
}

step() {
  local title=$1 began=$SECONDS notice=600 child
  shift
  echo "[$(date +%H:%M)] $title"
  printf '\n=== %s %s\n' "$(date '+%F %T')" "$title" >> "$log"
  "$@" >> "$log" 2>&1 &
  child=$!
  while kill -0 "$child" 2>/dev/null; do
    sleep 2
    if (( SECONDS - began >= notice )); then
      echo "        still working, $(( (SECONDS - began) / 60 )) minutes"
      notice=$(( notice + 600 ))
    fi
  done
  wait "$child" && return
  echo
  echo "INSTALL STOPPED at: $title"
  echo "Copy everything between the two lines and paste it in the chat."
  echo "----------------------------------------------------------------"
  echo "$title | $(. /etc/os-release; echo "$PRETTY_NAME") | Docker $(docker version -f '{{.Server.Version}}') | PanoLab $(git -C "$root" rev-parse --short HEAD)"
  tail -n 40 "$log" | cut -c1-300
  echo "----------------------------------------------------------------"
  echo "Full log: $log"
  exit 1
}

work() {
  exec 9> "$record/lock"
  flock -n 9 || exit 0
  trap 'echo "$?" > "$record/status"' EXIT
  step "3/8 Access container (the MCP side)" python3 "$steps" access
  step "4/8 ISE 14.7: container, installation, small test build" python3 "$steps" ise
  step "5/8 SPI bridge, built with ISE" python3 "$steps" bridge
  step "6/8 Development container" python3 "$steps" development
  step "7/8 PMC with a test identity, compiled with ISE" python3 "$steps" pmc
  cat "$record/pmc-result"
  echo "[$(date +%H:%M)] 8/8 Containers"
  docker ps --filter label=panolab.managed=true --format '{{.Names}}: {{.Status}}'
  echo "PANOLAB INSTALL OK. The tunnel is installed but off, and nothing is signed in."
}

install_all() {
  local files="$HOME/panolab-files" recipe=docker/ise14/ise-system-edition.batch ise_tar license batch changed
  local tool missing=0 free state
  if (( $# )); then
    [[ $1 == --files && $# == 2 ]] || stop "use: bash panolab-install.sh [--files DIR | connect | codex | github | uninstall]"
    files="$(cd "$OLDPWD" && realpath -- "$2")"
  fi
  [[ $(uname -s)/$(uname -m) == Linux/x86_64 ]] || stop "PanoLab needs 64-bit Intel or AMD Linux"
  for tool in docker git python3 curl sudo systemctl flock setsid; do
    command -v "$tool" >/dev/null || stop "$tool is not on this computer. PanoLab needs it and does not install it."
  done
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' || stop "Python 3.8 or newer is needed"
  if (( $(docker version -f '{{.Client.Version}}' 2>/dev/null | cut -d. -f1) >= 23 )) && ! docker buildx version >/dev/null 2>&1; then
    stop "this newer Docker builds images only with its buildx plugin, which is not installed"
  fi
  changed="$(git status --porcelain -- panolab-install.sh docker host boards projects shared third_party)"
  if [[ -n $changed ]]; then
    echo "$changed"
    stop "the files above differ from this version of PanoLab. Nothing was changed. If you meant to change them, commit them first."
  fi
  check_rootless
  [[ -d /dev/bus/usb ]] || stop "this computer has no /dev/bus/usb"
  mkdir -p "$record"
  exec 8> "$record/lock"
  if ! flock -n 8; then
    echo "The install is already running. Showing its progress."
    follow
    return
  fi
  ise_tar="$(find_input "$tar_name" "$data/$tar_name")" || missing=1
  license="$(find_input Xilinx.lic "$config/Xilinx.lic")" || missing=1
  if (( missing )); then
    if [[ -f $HOME/Downloads/panolab-files.tar ]]; then
      echo "Unpack your bundle with these two commands, then run the install again:"
      echo "  mkdir -p ~/panolab-files"
      echo "  tar -xf ~/Downloads/panolab-files.tar -C ~/panolab-files"
    fi
    stop "put the missing files in $files. Nothing was installed."
  fi
  batch="$(find_input "${recipe##*/}" "$config/${recipe##*/}" 2>/dev/null)" || batch=$recipe
  cmp -s -- "$batch" "$recipe" || echo "Using your $batch. It differs from the one that comes with PanoLab."
  free=$(( $(df --output=avail -k "$HOME" | tail -n 1) / 1048576 ))
  [[ -e $record/ise-done ]] || (( free >= 60 )) || stop "only $free GB free. The first install needs 60 GB."
  prepare
  printf '\n##### %s %s\n' "$(date '+%F %T')" "$(git log -1 --format='PanoLab %h, %s')" >> "$log"
  # The originals stay where they are. On the same disk the big one is linked, not copied.
  [[ -e $data/$tar_name ]] || ln -- "$ise_tar" "$data/$tar_name" 2>/dev/null ||
    { cp -- "$ise_tar" "$data/part" && mv -- "$data/part" "$data/$tar_name"; }
  [[ -e $config/Xilinx.lic ]] || install -m 600 -- "$license" "$config/Xilinx.lic"
  [[ -e $config/${recipe##*/} ]] || install -m 600 -- "$batch" "$config/${recipe##*/}"
  [[ -s $record/files ]] || dirname -- "$ise_tar" > "$record/files"
  # Files must be readable inside the images whatever the owner's umask is.
  chmod -R a+rX docker boards/pano_g2_rev_b third_party/openfpgaloader
  if [[ ! -e $record/system-done ]]; then
    step "1/8 Tunnel program (stays off)" stage_native_tunnel
    echo "Your password is needed once: for the tunnel service and its account, the USB cable rule, and"
    echo "to let PanoLab's Docker start with the laptop."
    sudo /bin/bash "$root/host/install-system.sh" install "$(id -un)" || stop "the system part failed"
    touch "$record/system-done"
  fi
  step "2/8 PanoLab's own Docker, without administrator rights" start_docker
  # A half-finished ISE installation cannot be continued. Start that part again.
  state="$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["State"])' "$data/ise-work/install-state.json" 2>/dev/null || true)"
  if [[ $state == running && $(docker inspect -f '{{.State.Running}}' panolab-direct-connect-setup-1 2>/dev/null) != true ]]; then
    state=interrupted
  fi
  if [[ $state == failed || $state == interrupted || $state == corrupt ]]; then
    docker rm -f panolab-direct-connect-setup-1 >/dev/null 2>&1 || true
    cp -- "$data/ise-work/ise-install.log" "$record/ise-install-$(date +%s).log" 2>/dev/null || true
    rootlesskit rm -rf -- "${data:?}"/Xilinx "${data:?}"/ise-work/{ise-media,install-state.json,ise-install.log}
    mkdir "$data/Xilinx"
  fi
  rm -f -- "$record/status"
  : > "$record/progress"
  exec 8>&-
  setsid nohup bash "$root/panolab-install.sh" --work >> "$record/progress" 2>&1 < /dev/null &
  echo $! > "$record/pid"
  echo "The rest runs on its own and takes a long time. You can close this window."
  echo "To see it again: bash $root/panolab-install.sh"
  follow
}

follow() {
  tail -n +1 -f --pid="$(cat "$record/pid")" "$record/progress"
  [[ $(cat "$record/status" 2>/dev/null) == 0 ]]
}

connect() {
  local tunnel key
  [[ -e $record/system-done ]] || stop "run the install first"
  echo "This connects ChatGPT to this laptop. It needs its own tunnel ID and a runtime API key."
  read -r -p "Tunnel ID (starts with tunnel_): " tunnel
  read -r -s -p "API key (starts with sk-, nothing shows while you paste): " key
  echo
  sudo -v
  printf '%s\n%s\n' "$tunnel" "$key" | sudo /bin/bash "$root/host/install-system.sh" connect
}

# The container signs in and keeps the sign-in in memory only. The saved copy is read at each start.
codex() {
  local name=panolab-direct-dev-1 keep="$config/codex-auth"
  [[ $(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null) == true ]] || stop "the development container is not running"
  docker exec -it "$name" codex login --device-auth || stop "the sign-in did not finish. Nothing was saved."
  docker exec "$name" cat /tmp/panolab-codex/auth.json > "$keep/.new" && [[ -s $keep/.new ]] ||
    stop "the sign-in could not be saved"
  mv -- "$keep/.new" "$keep/auth.json"
  docker exec "$name" codex login status
  echo "CODEX OK: signed in and saved."
}

# The token stays outside the repo and outside every folder the containers see.
github() {
  local token owner place="${XDG_CONFIG_HOME:-$HOME/.config}/panolab-github"
  owner="$(git remote get-url origin)"
  [[ $owner == https://github.com/*/* ]] || stop "this folder was not cloned from https://github.com"
  owner=${owner#https://github.com/}
  read -r -s -p "GitHub token (starts with github_pat_, nothing shows while you paste): " token
  echo
  [[ $token =~ ^github_pat_[A-Za-z0-9_]{20,}$ ]] || stop "that is not a fine-grained GitHub token. Nothing was saved."
  mkdir -p "$place"
  printf 'https://%s:%s@github.com\n' "${owner%%/*}" "$token" > "$place/new"
  # Asks GitHub whether this token may push, without pushing anything.
  if ! GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c credential.https://github.com.helper= \
      -c credential.https://github.com.helper="store --file=$place/new" \
      push --quiet --dry-run origin HEAD:refs/heads/panolab-token-check; then
    rm -f -- "$place/new"
    stop "GitHub does not let this token push to this repository. Nothing was saved."
  fi
  mv -- "$place/new" "$place/token"
  printf '[credential "https://github.com"]\n\thelper =\n\thelper = store --file=%s\n' "$place/token" > "$place/gitconfig"
  git config --global "includeIf.gitdir:${root/#$HOME/\~}/.path" "$place/gitconfig"
  echo "GITHUB OK: git push works from this folder."
}

uninstall() {
  local answer kept name path
  [[ -e $record/started ]] || stop "no install made by this script was found. Nothing was changed."
  ( flock -n 9 ) 9> "$record/lock" || stop "the install is still running"
  echo "This removes PanoLab's own Docker with its containers and images, the tunnel service, the installed"
  echo "ISE and every ISE build, in"
  echo "  $images, $data and $config"
  echo "The laptop's own Docker with its containers and images, and this repo folder, stay."
  read -r -p "Type UNINSTALL to continue: " answer
  [[ $answer == UNINSTALL ]] || stop "nothing was changed"
  # Never remove the last copy of your own files.
  for kept in "$data/$tar_name" "$config/Xilinx.lic"; do
    name=${kept##*/}
    [[ -f $kept ]] || continue
    if ! cmp -s -- "$kept" "$(cat "$record/files")/$name"; then
      mkdir -p "$HOME/panolab-files"
      [[ ! -e $HOME/panolab-files/$name ]] || stop "a different $HOME/panolab-files/$name exists. Move it first."
      cp -l -- "$kept" "$HOME/panolab-files/$name" 2>/dev/null || cp -- "$kept" "$HOME/panolab-files/$name"
      echo "Your copy of $name is now in $HOME/panolab-files"
    fi
  done
  sudo /bin/bash "$root/host/install-system.sh" remove
  systemctl --user disable --now "$service" 2>/dev/null || true
  rm -f -- "$unit" "$HOME/.config/docker/key.json"
  systemctl --user daemon-reload
  # Containers own some of these files under IDs that only exist inside rootless Docker.
  rootlesskit rm -rf -- "${images:?}" "${data:?}"
  rm -rf -- "${config:?}" "$XDG_RUNTIME_DIR"/docker{,.sock,.pid} build/ise-staging build/install-pmc build/native-tunnel-v0.0.21
  # Folders that Docker and systemd made for it, unless something else is in them.
  for path in "$unit.d" "${unit%/*}/default.target.wants" "${unit%/*}" "$HOME/.config/systemd" "$HOME/.config/docker" build; do
    rmdir "$path" 2>/dev/null || true
  done
  mv -- "$log" "$HOME/panolab-uninstalled.log"
  rm -rf -- "${record:?}"
  echo "PANOLAB UNINSTALL OK. The old log is $HOME/panolab-uninstalled.log"
  [[ ! -e /var/lib/panolab-prepared ]] || for path in host/prepare/*.sh; do
    echo "The preparation packages stay. To remove them too: sudo bash $path remove"
  done
}

main() {
  [[ $(id -u) != 0 ]] || stop "run this as your own user, not with sudo"
  cd "$root"
  [[ -f host/ise14-bringup.py && -f host/containers.json ]] || stop "run this from the panolab-direct folder"
  folders
  case "${1:-}" in
    --work) work ;;
    connect) connect ;;
    codex) codex ;;
    github) github ;;
    uninstall) uninstall ;;
    *) install_all "$@" ;;
  esac
}
main "$@"; exit
