#!/usr/bin/env bash
set -Eeuo pipefail
set +x
umask 077
(( $# == 2 )) || exit 2
root="$(realpath -e "$1")"
sock="$2"
fail() { echo "PANOLAB GITHUB PUSH BLOCKED: $*" >&2; exit 9; }
[[ "$(id -u)" != 0 ]] || fail "Run as your laptop user, not sudo."
[[ -S "$sock" ]] || fail "Rootless Docker socket missing."
[[ "$(git -C "$root" branch --show-current)" == development ]] || fail "Use development branch."
[[ -z "$(git -C "$root" status --porcelain --untracked-files=all)" ]] || fail "Checkout has uncommitted changes."
case "$(git -C "$root" remote get-url origin)" in
  https://github.com/sirchuckalot/panolab-direct|https://github.com/sirchuckalot/panolab-direct.git) ;;
  *) fail "Unexpected GitHub origin." ;;
esac
r() { docker -H "unix://$sock" "$@"; }
[[ "$(r info --format '{{json .SecurityOptions}}')" == *'"name=rootless"'* ]] || fail "Use rootless Docker."
storage="$(python3 -B "$root/host/storage_paths.py" "$root")" || fail "External storage unavailable."
export PANOLAB_CONFIG_DIR="${storage%%$'\n'*}" PANOLAB_DATA_DIR="${storage#*$'\n'}"
: "${PANOLAB_REPO_HOST:?Invoke via the installer}" "${PANOLAB_ISE_TARBALL:?Invoke via the installer}"
python3 -B "$root/docker/control/dev_source.py" "$root" || fail "Canonical source admission failed."
dir="$PANOLAB_CONFIG_DIR/github-git-auth"
[[ ! -L "$dir" ]] || fail "Credential directory is a symlink."
mkdir -p -m 0700 "$dir"
[[ -O "$dir" && -G "$dir" && -d "$dir" ]] || fail "Credential directory ownership mismatch."
chmod 0700 "$dir"
secret="$dir/github-push-token"
[[ ! -L "$secret" ]] || fail "Token path is a symlink."
if [[ -e "$secret" ]]; then
  [[ -f "$secret" && -O "$secret" && -s "$secret" && "$(stat -c %a "$secret")" == 600 ]] || fail "Existing token has unsafe permissions."
  echo "PanoLab GitHub: Reusing owner-private token file."
else
  [[ -t 0 ]] || fail "Interactive terminal required."
  echo "Create a fine-grained PAT for only sirchuckalot/panolab-direct (Contents: read/write)."
  IFS= read -r -s -p "Paste PAT (hidden): " token
  printf '\n'
  [[ "$token" =~ ^github_pat_[A-Za-z0-9_]{20,}$ ]] || fail "Expected github_pat_ fine-grained token."
  tmp="$(mktemp "$dir/.github-token.XXXXXXXX")"
  trap 'rm -f "$tmp"' EXIT
  printf '%s\n' "$token" > "$tmp"
  unset token
  chmod 0600 "$tmp"
  mv -n "$tmp" "$secret"
  trap - EXIT
  [[ -s "$secret" && "$(stat -c %a "$secret")" == 600 ]] || fail "Token file creation failed."
  echo "PanoLab GitHub: Saved token in owner-private directory (0600)."
fi
echo "Credential provisioning complete. The consolidated access recipe mounts this directory read-only."
