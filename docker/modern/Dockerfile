# PanoLab Direct: ONE unified modern FPGA development tools image.
# Specialized legacy/licensed Xilinx ISE 14.7 remains docker/ise14/.
# This file is the single Docker recipe for all open-source FPGA tools.
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive

# [01] Base OS, languages, tooling, Git and Python
# [02] Modern RTL simulation/synthesis: Icarus, Verilator, Yosys
# [03] Embedded RISC-V firmware compiler and simulation C dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates git make gcc g++ curl python3 python3-pip python3-venv \
    yosys iverilog verilator ripgrep \
    gcc-riscv64-unknown-elf binutils-riscv64-unknown-elf \
    libevent-dev libjson-c-dev zlib1g-dev pkg-config \
    && rm -rf /var/lib/apt/lists/*
# [04] Agentic development: Codex CLI (versioned and verified upstream)
# OpenAI Codex CLI: official standalone Linux binary, pinned by version and SHA-256.
# Credentials are deliberately NOT baked into images. CODEX_HOME is a private,
# dedicated host bind mount and never the shared workspace.
ARG CODEX_VERSION=0.171.0
ARG CODEX_ARCHIVE_SHA256=01baa2e47809f8597be5b2f8abd4e4dfe3fb5bcb6e504c2fbaaad97056c15e8d
ARG CODEX_CODE_MODE_HOST_SHA256=d78619030c1b8d0a4d9c9c67667c1bfa23ad9d9edc63d87ffeaa86796f3d868c
RUN set -eux; \
    curl -fLsS --retry 3 \
      "https://github.com/openai/codex/releases/download/rust-v${CODEX_VERSION}/codex-x86_64-unknown-linux-musl.tar.gz" \
      -o /tmp/codex.tar.gz; \
    echo "${CODEX_ARCHIVE_SHA256}  /tmp/codex.tar.gz" | sha256sum -c -; \
    tar -xzf /tmp/codex.tar.gz -C /usr/local/bin codex-x86_64-unknown-linux-musl; \
    mv /usr/local/bin/codex-x86_64-unknown-linux-musl /usr/local/bin/codex; \
    chmod 0755 /usr/local/bin/codex; \
    rm /tmp/codex.tar.gz; \
    curl -fLsS --retry 3 \
      "https://github.com/openai/codex/releases/download/rust-v${CODEX_VERSION}/codex-code-mode-host-x86_64-unknown-linux-musl.tar.gz" \
      -o /tmp/codex-code-mode-host.tar.gz; \
    echo "${CODEX_CODE_MODE_HOST_SHA256}  /tmp/codex-code-mode-host.tar.gz" | sha256sum -c -; \
    tar -xzf /tmp/codex-code-mode-host.tar.gz -C /usr/local/bin codex-code-mode-host-x86_64-unknown-linux-musl; \
    mv /usr/local/bin/codex-code-mode-host-x86_64-unknown-linux-musl /usr/local/bin/codex-code-mode-host; \
    chmod 0755 /usr/local/bin/codex-code-mode-host; \
    rm /tmp/codex-code-mode-host.tar.gz; \
    test -x /usr/local/bin/codex-code-mode-host; \
    codex --version
# [05] LiteX ecosystem: pinned Migen, LiteX BIOS, VexRiscv, LiteEth,
#      LiteSPI, LiteX-Boards and isolated Python virtualenv.
# PanoLab Rescue: immutable source-pinned LiteX development toolchain.
# No old G2 FPGA framework, host package installer, vendor license or TAP sudo.
COPY litex-bootstrap.py litex-upstream.lock.json litex-requirements.txt /opt/panolab/recipes/
RUN python3 /opt/panolab/recipes/litex-bootstrap.py \
      --prefix /opt/panolab/litex \
      --lock /opt/panolab/recipes/litex-upstream.lock.json \
      --requirements /opt/panolab/recipes/litex-requirements.txt && \
    python3 /opt/panolab/recipes/litex-bootstrap.py \
      --prefix /opt/panolab/litex \
      --lock /opt/panolab/recipes/litex-upstream.lock.json \
      --requirements /opt/panolab/recipes/litex-requirements.txt \
      --verify-only
ENV PANOLAB_RESCUE_UPSTREAM=/opt/panolab/litex/upstream \
    PANOLAB_RESCUE_PYDEPS=/opt/panolab/litex/venv/lib/python3.12/site-packages \
    PANOLAB_RESCUE_BIN=/opt/panolab/litex/venv/bin \
    VIRTUAL_ENV=/opt/panolab/litex/venv
ENV PATH="/opt/panolab/litex/venv/bin:${PATH}"
ENV PYTHONPATH="/opt/panolab/litex/upstream/pythondata-software-picolibc:/opt/panolab/litex/upstream/migen:/opt/panolab/litex/upstream/litex:/opt/panolab/litex/upstream/litex-boards:/opt/panolab/litex/upstream/liteeth:/opt/panolab/litex/upstream/litespi:/opt/panolab/litex/venv/lib/python3.12/site-packages"
# [06] Native reconciled openFPGALoader and direct USB JTAG toolchain.
# The owner-local builder passes only the canonical snapshot, its maintained
# board build helpers, and the exact private qualified bridge artifact.
# No repository build/ directory, private flash image or temporary binary
# is included in the Docker build context.
RUN apt-get update && apt-get install -y --no-install-recommends \
    cmake libusb-1.0-0-dev fxload \
    && rm -rf /var/lib/apt/lists/*
ARG OFL_BRIDGE_SHA256=24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41
RUN --mount=type=bind,from=ofl_snapshot,target=/repo/third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76 \
    --mount=type=bind,from=ofl_support,target=/repo/boards/pano_g2_rev_b/spi_bridge \
    --mount=type=bind,from=ofl_bridge,target=/mnt/ofl-bridge <<'SH'
set -eu
revision=ea44bb1beab9057da40815ef34df3e5b05938e76
snapshot=/repo/third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76
src="$snapshot/src"
helper=/repo/boards/pano_g2_rev_b/spi_bridge/build-native.sh
bridge=spiOverJtag_pano_g2_rev_b.bit.gz
bridge_sha="$OFL_BRIDGE_SHA256"
doc=/usr/local/share/doc/openfpgaloader
data=/usr/local/share/openFPGALoader
work="$(mktemp -d)"
mkdir -p "$doc" "$data" "$work/debs"

# Verify the exact repository-managed source closure again inside BuildKit.
python3 -B - "$snapshot" "$revision" <<'PY'
import hashlib, sys, tomllib
from pathlib import Path
root = Path(sys.argv[1])
meta = tomllib.loads((root/"upstream.toml").read_text())
assert meta["revision"] == sys.argv[2]
assert meta["origin"] == "https://github.com/trabucayre/openFPGALoader.git"
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
assert digest(root/"files.sha256") == meta["file_manifest_sha256"]
assert digest(root/"LICENSE") == meta["license_sha256"]
expected = {}
for line in (root/"files.sha256").read_text().splitlines():
    sha, name = line.split("  ", 1)
    p = Path(name)
    assert not p.is_absolute() and ".." not in p.parts and name not in expected
    expected[name] = sha
actual = {}
for p in (root/"src").rglob("*"):
    assert not p.is_symlink()
    if p.is_file():
        actual[p.relative_to(root/"src").as_posix()] = digest(p)
assert actual == expected and len(actual) == meta["file_count"]
print("OFL_IMAGE_SOURCE_CLOSURE=PASS", len(actual))
PY

# Reuse the exact dependency archive lock of the qualified development build.
# Install normal Ubuntu packages, not copied libraries or a build-tree RPATH.
bash "$helper" package-lock > "$doc/dependency-archives.lock"
test "$(wc -l < "$doc/dependency-archives.lock")" -eq 9
while read -r hash path; do
    file="$work/debs/${path##*/}"
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
        --connect-timeout 15 --max-time 90 \
        "https://snapshot.ubuntu.com/ubuntu/20261213T000000Z/$path" -o "$file"
    printf '%s  %s\n' "$hash" "$file" | sha256sum -c -
done < "$doc/dependency-archives.lock"
apt-get update
apt-get install -y --no-install-recommends "$work"/debs/*.deb
for file in "$work"/debs/*.deb; do
    dpkg-query -W -f='${Package} ${Version}\n' "$(dpkg-deb -f "$file" Package)"
done > "$doc/installed-dependencies"
dpkg-query -W -f='${Package} ${Version}\n' \
    gcc g++ cmake libusb-1.0-0-dev zlib1g-dev >> "$doc/installed-dependencies"
rm -rf /var/lib/apt/lists/* "$work/debs"

cmake -S "$src" -B "$work/build" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_INSTALL_PREFIX=/usr/local -DCMAKE_SKIP_RPATH=ON \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -DENABLE_CABLE_ALL=ON -DENABLE_VENDORS_ALL=ON \
    -DENABLE_XILINX_PLATFORM_CABLE_USB=ON -DENABLE_DIRTYJTAG=ON \
    -DENABLE_XILINX_VIRTUAL_CABLE_CLIENT=ON \
    -DENABLE_XILINX_VIRTUAL_CABLE_SERVER=ON
cmake --build "$work/build" --target openFPGALoader --parallel 8
bash "$helper" check-build "$src" "$work/build"
cmake --install "$work/build"

# The selected tracked source excludes unrelated upstream prebuilt bridges.
# Acquire only runtime data from the exact original Git object, never
# compile host source from this temporary bare data-acquisition repository.
git init --bare -q "$work/upstream-data"
git --git-dir="$work/upstream-data" fetch --depth=1 --no-tags \
    https://github.com/trabucayre/openFPGALoader.git "$revision"
test "$(git --git-dir="$work/upstream-data" rev-parse FETCH_HEAD)" = "$revision"
git --git-dir="$work/upstream-data" show "$revision:LICENSE" | cmp - "$snapshot/LICENSE"
python3 -B - "$work/upstream-data" "$revision" "$data" <<'PY'
import gzip, re, subprocess, sys
from pathlib import Path
repo, rev, target = sys.argv[1:]
target = Path(target)
git = ["git", "--git-dir="+repo]
entries = subprocess.check_output(git+["ls-tree", "-r", "-z", rev, "--",
                                      "spiOverJtag", "bpiOverJtag"])
seen = set()
for entry in entries.split(b"\0"):
    if not entry:
        continue
    meta, name = entry.decode().split("\t", 1)
    if not re.fullmatch(r"(?:spiOverJtag/spiOverJtag_|bpiOverJtag/bpiOverJtag_)[A-Za-z0-9_.+-]+\.(?:bit|rbf)(?:\.gz)?", name):
        continue
    mode, kind, object_id = meta.split()
    assert mode == "100644" and kind == "blob"
    payload = subprocess.check_output(git+["cat-file", "blob", object_id])
    output = Path(name).name
    if output.endswith(".gz"):
        assert gzip.decompress(payload)
    else:
        output += ".gz"
        payload = gzip.compress(payload, compresslevel=9, mtime=0)
    assert output not in seen and not (target/output).exists()
    (target/output).write_bytes(payload)
    (target/output).chmod(0o644)
    seen.add(output)
assert len(seen) == 117, len(seen)
print("OFL_UPSTREAM_RUNTIME_DATA=PASS", len(seen))
PY

# Exact physically qualified Pano bridge. The private artifact context
# contains only this file; never regenerate or select an alternative.
test "$(find /mnt/ofl-bridge -mindepth 1 -maxdepth 1 | wc -l)" -eq 1
printf '%s  %s\n' "$bridge_sha" "/mnt/ofl-bridge/$bridge" | sha256sum -c -
test ! -e "$data/$bridge"
install -m 0644 "/mnt/ofl-bridge/$bridge" "$data/$bridge"
install -m 0644 "$snapshot/LICENSE" "$doc/LICENSE"
install -m 0644 "$snapshot/upstream.toml" "$doc/upstream.toml"
install -m 0644 "$snapshot/files.sha256" "$doc/source-files.sha256"
sed '/^ \*\/$/q; /^\*\/$/q' "$src/src/cxxopts.hpp" > "$doc/cxxopts-notice"
install -m 0644 "$src/70-openfpgaloader.rules" "$src/99-openfpgaloader.rules" "$doc/"
(cd "$data"; sha256sum -- *.gz) > "$doc/runtime-assets.sha256"
sha256sum /usr/local/bin/openFPGALoader > "$doc/executable.sha256"
{
    printf 'upstream_revision=%s\n' "$revision"
    printf 'source_manifest_sha256=%s\n' "$(sha256sum "$snapshot/files.sha256" | cut -d' ' -f1)"
    printf 'qualified_bridge_sha256=%s\n' "$bridge_sha"
    printf 'qualified_development_reference_sha256=88f1da7b26d5dc09319ac7f6df6e77172d0b8ab5e4b1505c229b48df7c3ef4df\n'
    printf 'source=canonical reconciled PanoLab snapshot; installed system packages; no development RPATH\n'
    printf 'bridge_provenance=licensed ISE jobs 1796631076459600016 and 1796631198268967329; board BSP and upstream notices retained in repository\n'
    gcc --version | sed -n '1p'
    cmake --version | sed -n '1p'
} > "$doc/SOURCE"
# Run maintained native client, board, flash-model, legacy and XVC-server
# regressions against this installed binary and the exact same build objects.
# The test's synthetic transports never require a real cable or FPGA.
mkdir -p /repo/build/pano-openfpgaloader
OFL_NATIVE_BUILD="$work/build" \
    OFL_NATIVE_LOADER=/usr/local/bin/openFPGALoader \
    python3 -B "$(dirname "$helper")/test_native_detect.py"
rm -rf /repo/build "$work"
SH
RUN <<'SH'
set -eu
# Shared image/installed acceptance probe; strictly offline, no JTAG/USB
# detection or physical operations. The later H5 test uses actual hardware.
mkdir -p /usr/local/libexec/panolab
cat > /usr/local/libexec/panolab/verify-openfpgaloader <<'VERIFY'
#!/bin/sh
set -eu
bin=/usr/local/bin/openFPGALoader
doc=/usr/local/share/doc/openfpgaloader
data=/usr/local/share/openFPGALoader
test "$(command -v openFPGALoader)" = "$bin"
test "$(openFPGALoader --version)" = "openFPGALoader v1.2.0"
test -s "$doc/SOURCE"
sha256sum -c --status "$doc/executable.sha256"
test "$(wc -l < "$doc/runtime-assets.sha256")" -eq 118
test "$(find "$data" -maxdepth 1 -type f | wc -l)" -eq 118
(cd "$data"; sha256sum -c --status "$doc/runtime-assets.sha256")
printf '%s  %s\n' "$OFL_BRIDGE_SHA256" \
    "$data/spiOverJtag_pano_g2_rev_b.bit.gz" | sha256sum -c --status
boards="$(openFPGALoader --list-boards)"
printf '%s\n' "$boards" | grep -Eq '^pano_g2_rev_b[[:space:]].*xc6slx150fgg484'
printf '%s\n' "$boards" | grep -Eq '^alinx_ax516[[:space:]]'
openFPGALoader --list-fpga | grep -Ei '^0x0401d093[[:space:]].*xc6slx150[[:space:]]*$'
cables="$(openFPGALoader --list-cables)"
for cable in xilinxPlatformCableUsb dirtyJtag xvc-client ft2232 cmsisdap libgpiod; do
    printf '%s\n' "$cables" | grep -Eq "^$cable[[:space:]]"
done
help="$(openFPGALoader --help 2>&1)"
printf '%s\n' "$help" | grep -Fq -- --xvc
runtime="$(ldd "$bin")"
if printf '%s\n' "$runtime" | grep -Eq 'not found|/repo/|/workspace/|/tmp/'; then exit 1; fi
if readelf -d "$bin" | grep -Eq 'RPATH|RUNPATH'; then exit 1; fi
command -v fxload
echo "OFL_INSTALLED_OFFLINE=PASS"
VERIFY
chmod 0755 /usr/local/libexec/panolab/verify-openfpgaloader
/usr/local/libexec/panolab/verify-openfpgaloader
SH

# [07] Runtime user and mountpoints; no identity or license baked in.
# An optional UID 1000 account is retained in the tool image.
# The active rootless dev container runs as namespace UID 0, which maps
# to the ordinary laptop owner and can reach private owner-only binds.
RUN if ! getent group 1000 >/dev/null; then groupadd --gid 1000 dev; fi && \
    if ! getent passwd 1000 >/dev/null; then \
      useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash dev; \
    fi && \
    mkdir -p /workspace /codex-auth && \
    chown 1000:1000 /workspace /codex-auth


# BEGIN Mermaid CLI (removable, trusted local diagrams, linux/amd64)
COPY mermaid/package.json mermaid/package-lock.json mermaid/mermaid-ubuntu.lock \
     mermaid/mermaid-config.json mermaid/mermaid-puppeteer.json mermaid/panolab-mermaid \
     /opt/panolab/mermaid/
RUN <<'SH'
set -eu
test "$(dpkg --print-architecture)" = amd64
cd /opt/panolab/mermaid
export PATH="$PWD/node-v24.24.0-linux-x64/bin:$PATH"
browser="$PWD/chrome-linux64/chrome"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/debs"

download() {
    curl -fLsS --retry 3 --proto '=https' --proto-redir '=https' "$1" -o "$2"
    printf '%s  %s\n' "$3" "$2" | sha256sum -c -
}

# SHA-256 published in nodejs.org's v24.24.0 SHASUMS256.txt.
node_archive=node-v24.24.0-linux-x64.tar.xz
download "https://nodejs.org/dist/v24.24.0/$node_archive" "$work/$node_archive" \
    e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17
python3 -m tarfile --filter data -e "$work/$node_archive" .
test "$(node --version)" = v24.24.0
test "$(npm --version)" = 11.21.3

# Chrome version from Puppeteer 25.19.0. SHA-256 measured from the official
# Google archive by PanoLab for repeatability.
download https://storage.googleapis.com/chrome-for-testing-public/158.0.8127.88/linux64/chrome-linux64.zip \
    "$work/chrome.zip" 59e3b43f8b3aaa292238fbdcfb36a93127debd53e212510dcdc2cc8812b4b57e
python3 -m zipfile -e "$work/chrome.zip" .
chmod 0755 chrome-linux64/chrome chrome-linux64/chrome_crashpad_handler chrome-linux64/chrome_sandbox

# Ubuntu Noble amd64 package paths and hashes from signed archive indexes.
while read -r hash path package version; do
    download "https://snapshot.ubuntu.com/ubuntu/20261213T000000Z/$path" "$work/debs/${path##*/}" "$hash"
done < mermaid-ubuntu.lock
apt-get update
apt-get install -y --no-install-recommends "$work"/debs/*.deb
while read -r hash path package version; do
    test "$(dpkg-query -W -f='${Version}' "$package")" = "$version"
done < mermaid-ubuntu.lock
rm -rf /var/lib/apt/lists/*
browser_version=$("$browser" --version)
test "${browser_version% }" = 'Google Chrome for Testing 158.0.8127.88'

PUPPETEER_SKIP_DOWNLOAD=true npm ci --ignore-scripts --no-audit --no-fund --cache "$work/npm-cache"
test "$(node_modules/.bin/mmdc --version)" = 12.2.0
test "$(node -p 'require("puppeteer/package.json").version')" = 25.19.0
test "$(node -p 'require("puppeteer-core/package.json").version')" = 25.19.0
runtime=$(ldd "$browser")
if printf '%s\n' "$runtime" | grep -Fq 'not found'; then
    printf '%s\n' "$runtime" >&2
    exit 1
fi
test "$(fc-match -f '%{family}' 'DejaVu Sans')" = 'DejaVu Sans'
test -s node_modules/@mermaid-js/mermaid-cli/dist/index.html
sh -n panolab-mermaid
chmod 0755 panolab-mermaid
ln -s /opt/panolab/mermaid/panolab-mermaid /usr/local/bin/panolab-mermaid
SH
# END Mermaid CLI

# [07b] Pictures from a simulation (SDL2, for LiteX's video window), and VHDL and
#       SystemVerilog to Verilog (GHDL, sv2v). Late on purpose: the steps above stay cached.
ARG SV2V_VERSION=0.0.13
ARG SV2V_ARCHIVE_SHA256=552799a1d76cd177b9b4cc63a3e77823a3d2a6eb4ec006569288abeff28e1ff8
RUN set -eux; \
    apt-get update; apt-get install -y --no-install-recommends libsdl2-dev ghdl-mcode; \
    rm -rf /var/lib/apt/lists/*; \
    curl -fLsS --retry 3 -o /tmp/sv2v.zip \
      "https://github.com/zachjs/sv2v/releases/download/v${SV2V_VERSION}/sv2v-Linux.zip"; \
    echo "${SV2V_ARCHIVE_SHA256}  /tmp/sv2v.zip" | sha256sum -c -; \
    python3 -m zipfile -e /tmp/sv2v.zip /tmp/sv2v; \
    install -m 0755 /tmp/sv2v/sv2v-Linux/sv2v /usr/local/bin/sv2v; \
    rm -r /tmp/sv2v /tmp/sv2v.zip; \
    sv2v --version; ghdl --version | head -1


# [08] Versioned single-image acceptance contract. Update on tool recipe changes.
LABEL org.panolab.litex.recipe="modern-unified-dev-20261231-sdl-ghdl-sv2v"
# A deterministic CLI environment is at /opt/panolab/litex/env.sh.
# Codex credentials are passed as an owner-private mount, never COPY-ed.
WORKDIR /workspace
CMD ["bash"]
