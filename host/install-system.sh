#!/usr/bin/env bash
# The only part of panolab-install.sh that runs as administrator. It starts it through sudo.
set -Eeuo pipefail
stop() { echo "STOP: $*"; exit 1; }
[[ $(id -u) == 0 ]] || stop "panolab-install.sh runs this through sudo"
root="$(cd "$(dirname "$0")/.." && pwd -P)"
tunnel_zip=build/native-tunnel-v0.0.21/tunnel-client-runtime-v0.0.21-linux-amd64.zip

system() {
  local account=panolab-tunnel private=/etc/panolab-tunnel ingress=/var/lib/panolab-mcp
  local programs=/usr/local/libexec/panolab made=/var/lib/panolab-made-by-install
  local unit=/etc/systemd/system/panolab-tunnel.service rule=/etc/udev/rules.d/99-panolab-usb.rules
  local place=/etc/tmpfiles.d/panolab-tunnel.conf path work tunnel key product state action=$1
  umask 022
  case "$action" in
    install)
      if [[ ! -e $made ]]; then
        for path in "$private" "$ingress" "$programs" "$unit" "$rule" "$place"; do
          [[ ! -e $path ]] || stop "$path already exists and this installer did not make it"
        done
        ! getent passwd "$account" >/dev/null || stop "the account $account already exists"
        touch "$made"
      fi
      # Lets the user's own Docker start with the laptop, before anyone logs in.
      if [[ ! -e /var/lib/systemd/linger/$2 ]]; then
        loginctl enable-linger "$2"
        echo "$2" > "$made"
      fi
      getent passwd "$account" >/dev/null ||
        useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin "$account"
      work="$(mktemp -d)"
      cp -- "$root/$tunnel_zip" "$work/tunnel.zip"
      echo "fa53182b766aeaceb652d86aee291c48daf7b90b5d73586dba370f4c1801325e  $work/tunnel.zip" |
        sha256sum --check --quiet || stop "the tunnel program download is damaged"
      python3 -I -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extract("tunnel-client-runtime", sys.argv[2])' \
        "$work/tunnel.zip" "$work"
      install -d -m 0755 "$programs"
      install -m 0755 "$work/tunnel-client-runtime" "$programs/tunnel-client-runtime-v0.0.21"
      rm -rf -- "$work"
      install -d -m 0700 "$private"
      install -d -m 0711 "$ingress"
      install -d -m 2750 -o "$2" -g "$account" "$ingress/ingress"
      # The place where only the tunnel service sees its key. It stays empty for everyone else.
      printf '%s\n' 'd /run/panolab-tunnel-credentials 0755 root root' \
        'f /run/panolab-tunnel-credentials/tunnel-api-key 0000 root root' > "$place"
      systemd-tmpfiles --create "$place"
      install -m 0644 "$root/host/panolab-tunnel.service" "$unit"
      for product in 000d 0008; do
        echo "SUBSYSTEM==\"usb\", ENV{DEVTYPE}==\"usb_device\", ATTR{idVendor}==\"03fd\", ATTR{idProduct}==\"$product\", OWNER=\"$2\", MODE=\"0600\""
      done > "$rule"
      systemctl daemon-reload
      { udevadm control --reload && udevadm trigger --subsystem-match=usb --attr-match=idVendor=03fd; } ||
        echo "The USB cable rule takes effect after the next restart." ;;
    connect)
      [[ -e $made ]] || stop "run the install first"
      IFS= read -r tunnel
      IFS= read -r key
      [[ $tunnel =~ ^tunnel_([a-z0-9]{4}_)?[a-z0-9]{32}$ ]] ||
        stop "a tunnel ID is tunnel_ and then 32 small letters or digits"
      [[ $key =~ ^[A-Za-z0-9_-]{20,}$ ]] || stop "that does not look like an API key"
      install -m 0600 /dev/null "$private/identity.env"
      echo "CONTROL_PLANE_TUNNEL_ID=$tunnel" > "$private/identity.env"
      install -m 0440 -g "$account" /dev/null "$private/tunnel-api-key"
      echo "$key" > "$private/tunnel-api-key"
      systemctl enable --quiet panolab-tunnel.service
      systemctl restart panolab-tunnel.service
      # Only a successful poll proves that OpenAI accepted the ID and key. An idle poll takes 30 seconds.
      for _ in $(seq 40); do
        state="$(curl -s --max-time 2 --unix-socket /run/panolab-tunnel/health.sock \
          'http://localhost/health?details=true' | python3 -I -c '
import json, sys
try:
    health = json.load(sys.stdin)
    link = health["components"]["control-plane"]
    good = health["ready"] and link["status"] == "ok" and link["details"].get("last_success")
    print("yes" if good else link.get("reason_code", link["state"]), link["details"].get("http_status", ""))
except (ValueError, KeyError):
    print("the service is not running")')" || true
        [[ $state != yes* ]] || { echo "TUNNEL OK: OpenAI accepted this laptop."; return; }
        sleep 2
      done
      stop "the tunnel is not connected ($state). Check the ID and key, then run connect again." ;;
    remove)
      [[ -e $made ]] || return 0
      systemctl disable --now panolab-tunnel.service 2>/dev/null || true
      rm -rf -- "$unit" "$rule" "$place" "$programs" "$private" "$ingress" /run/panolab-tunnel-credentials
      systemctl daemon-reload
      udevadm control --reload || true
      ! getent passwd "$account" >/dev/null || userdel "$account"
      [[ ! -s $made ]] || loginctl disable-linger "$(cat "$made")"
      rm -f -- "$made" ;;
  esac
}
system "$@"; exit
