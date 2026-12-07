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
# [06] Direct USB JTAG toolchain. Device access is provisioned separately.
RUN apt-get update && apt-get install -y --no-install-recommends \
    cmake libusb-1.0-0-dev \
    && rm -rf /var/lib/apt/lists/*
COPY openfpgaloader-fx2-reload.patch test-fx2-reload.cpp /opt/panolab/recipes/
RUN <<'SH'
set -eu
revision=befbab4f646207dbaf1daf8b144dd980ad283dd5
src="$(mktemp -d)"
git -C "$src" init -q
git -C "$src" fetch --depth=1 https://github.com/trabucayre/openFPGALoader.git "$revision"
git -C "$src" checkout --detach FETCH_HEAD
test "$(git -C "$src" rev-parse HEAD)" = "$revision"
cd "$src"
# Exact pinned-source corrections, plus compiled synthetic USB/JTAG regression.
test "$(git hash-object src/fx2_ll.cpp)" = afd911e79b7ece4201d9f34fc783be7af0ccbf9b
test "$(git hash-object src/fx2_ll.hpp)" = 8040530335488115b41106a7ec3bde098e077f21
test "$(git hash-object src/jtag.cpp)" = 2b528c783670e2f9703750b2c32259df44e3b206
test "$(git hash-object src/xilinxPlatformCableUSB.cpp)" = 817369c20e82678a701ba5f4d596d63bc69c4472
test "$(git hash-object src/xilinxPlatformCableUSB.hpp)" = 0ad44a5c76aab43b0bbedbc47664d45a39a76ae6
git apply --check /opt/panolab/recipes/openfpgaloader-fx2-reload.patch
git apply /opt/panolab/recipes/openfpgaloader-fx2-reload.patch
test "$(git hash-object src/fx2_ll.cpp)" = 29c274dd7e94ecb645145d4daf0ef6e0a43acd24
test "$(git hash-object src/fx2_ll.hpp)" = 218804bc8464442715b2f4e811ecf0ba11c23cbb
test "$(git hash-object src/jtag.cpp)" = a9c3d71d5ff67d2d3ad52788c7eb82c72d55e54b
test "$(git hash-object src/xilinxPlatformCableUSB.cpp)" = 7346e0cab03350f53efcf735ac541997e1d2fea1
test "$(git hash-object src/xilinxPlatformCableUSB.hpp)" = d4404659caabf38d1f10af5524bd7e226ae40de2
python3 - <<'PY'
from hashlib import sha1
from pathlib import Path

def blob(data):
    return sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

path = Path("src/part.hpp")
original = path.read_bytes()
anchor = b"\t/* Xilinx Spartan7 */"
entry = b'\t{0x0401d093, {"xilinx", "spartan6", "xc6slx150", 6}},\n'
if not blob(original).startswith("6b28741") or original.count(anchor) != 1:
    raise SystemExit("unexpected upstream src/part.hpp")
patched = original.replace(anchor, entry + anchor, 1)
if not blob(patched).startswith("bdb6ad6"):
    raise SystemExit("unexpected patched src/part.hpp")
path.write_bytes(patched)
PY
printf ':01000000AA55\n:00000001FF\n' > fx2-fixture.hex
g++ -std=c++17 $(pkg-config --cflags libusb-1.0) -DENABLE_XILINX_PLATFORM_CABLE_USB '-DISE_DIR=""' '-DVIVADO_DIR=""' -Isrc \
    /opt/panolab/recipes/test-fx2-reload.cpp src/fx2_ll.cpp src/xilinxPlatformCableUSB.cpp src/jtag.cpp src/ihexParser.cpp \
    src/configBitstreamParser.cpp src/display.cpp src/progressBar.cpp \
    -o fx2-regression
./fx2-regression fx2-fixture.hex
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release \
    -DENABLE_CABLE_ALL=OFF -DENABLE_VENDORS_ALL=OFF -DENABLE_UDEV=OFF \
    -DENABLE_XILINX_PLATFORM_CABLE_USB=ON -DENABLE_DIRTYJTAG=ON \
    -DENABLE_XILINX_SUPPORT=ON
cmake --build build --target openFPGALoader --parallel 2
install -m 0755 build/openFPGALoader /usr/local/bin/openFPGALoader
doc=/usr/local/share/doc/openfpgaloader
install -D -m 0644 LICENSE "$doc/LICENSE"
if test -f NOTICE; then install -m 0644 NOTICE "$doc/NOTICE"; fi
sed '/^ \*\/$/q; /^\*\/$/q' src/cxxopts.hpp > "$doc/cxxopts-notice"
printf '%s\n' "$revision" 'PanoLab adds the XC6SLX150 IDCODE entry in src/part.hpp.' 'PanoLab applies openfpgaloader-fx2-reload.patch (fresh contexts, port correlation, cleanup, exact packet-aligned replies, fail-closed JTAG transfers and XPCU A6 count/padding correction).' > "$doc/SOURCE"
test "$(openFPGALoader --version)" = "openFPGALoader v1.2.0"
cables="$(openFPGALoader --list-cables)"
printf '%s\n' "$cables" | grep -Eq '^xilinxPlatformCableUsb[[:space:]]'
printf '%s\n' "$cables" | grep -Eq '^dirtyJtag[[:space:]]'
parts="$(openFPGALoader --list-fpga)"
printf '%s\n' "$parts" | grep -Eq '^0x0401d093[[:space:]]+xilinx[[:space:]]+spartan6[[:space:]]+xc6slx150[[:space:]]*$'
cd /
rm -rf "$src"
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


# [08] Versioned single-image acceptance contract. Update on tool recipe changes.
LABEL org.panolab.litex.recipe="modern-unified-dev-20261207-v6"
# A deterministic CLI environment is at /opt/panolab/litex/env.sh.
# Codex credentials are passed as an owner-private mount, never COPY-ed.
WORKDIR /workspace
CMD ["bash"]
