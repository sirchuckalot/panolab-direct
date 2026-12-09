#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Native openFPGALoader development build, not a hardware or installation command.
set -euo pipefail
umask 077
# Ubuntu Noble amd64 archives and SHA-256 values from authenticated APT metadata.
# Acquisition is explicit and separate from the offline source build.
package_lock() {
    cat <<'PACKAGES'
e29ff4596879ee6e9a35151bde97e51d1da673a1323ac58358242836d42e1044 pool/main/libf/libftdi1/libftdi1-2_1.5-6build5_amd64.deb
d4c7fc24f7e45e0fb95b3a535f7935106d1d9ca4ecbd7ffa82e56530d02cbd20 pool/main/libf/libftdi1/libftdi1-dev_1.5-6build5_amd64.deb
48f197a9fd092c7d467da3f78542a4fe085e68790c471d6cef8cbdf43df4bd51 pool/universe/libg/libgpiod/libgpiod-dev_1.6.3-1.1build1_amd64.deb
2f983a0e18b595ea191ea8f295c7f925df17b010b8538a2a66653cfb2c0b4282 pool/universe/libg/libgpiod/libgpiod2t64_1.6.3-1.1build1_amd64.deb
2de3aa9fed03b67abcab972b761472665ef71b7c813b514c947c078e74bff548 pool/universe/h/hidapi/libhidapi-dev_0.14.0-1build1_amd64.deb
940d2f097676c795fb94d61070a7e63547c76d9ba6ea81b87b5cf43f7458032c pool/universe/h/hidapi/libhidapi-hidraw0_0.14.0-1build1_amd64.deb
f2cf6453e7c1c0ddba9f5ce05f9d01181d625c4ae9e26767c966ee8cee4dfa38 pool/universe/h/hidapi/libhidapi-libusb0_0.14.0-1build1_amd64.deb
9155ae00b85dd29ae9844bd7645e42cf7d47d8bfc49c8c25a401853b6b4e6b9f pool/main/s/systemd/libudev-dev_255.4-1ubuntu8.19_amd64.deb
bab9dc308d71f6a5d7b91a50503ff3de70d49bcdad5e3aacfcbf951c88bb9260 pool/main/s/systemd/libudev1_255.4-1ubuntu8.19_amd64.deb
PACKAGES
}

# Shared compile-feature/source-closure check for the development and image builds.
check_build() {
python3 -B - "$1" "$2" <<'PY'
import json,shlex,sys
from pathlib import Path
src,build=map(Path,sys.argv[1:])
commands=json.loads((build/"compile_commands.json").read_text())
assert commands and all(Path(c["file"]).resolve().is_relative_to(src.resolve()) for c in commands)
required=set("""
ENABLE_ALTERA_SUPPORT ENABLE_ANLOGIC_SUPPORT ENABLE_COLOGNECHIP_SUPPORT ENABLE_EFINIX_SUPPORT
ENABLE_GOWIN_SUPPORT ENABLE_ICE40_SUPPORT ENABLE_LATTICE_SUPPORT ENABLE_LATTICESSPI_SUPPORT ENABLE_XILINX_SUPPORT
ENABLE_ANLOGIC_CABLE ENABLE_CH347 ENABLE_CMSISDAP ENABLE_CMSISDAP_V1 ENABLE_CMSISDAP_V2
ENABLE_DFU ENABLE_DIGILENT_ADEPT ENABLE_DIRTYJTAG ENABLE_ESP_USB ENABLE_GOWIN_GWU2X ENABLE_JLINK
ENABLE_LIBGPIOD ENABLE_REMOTEBITBANG ENABLE_SVF_JTAG ENABLE_USB_BLASTERI ENABLE_USB_BLASTERII
ENABLE_USB_SCAN ENABLE_XILINX_PLATFORM_CABLE_USB ENABLE_XVC_CLIENT ENABLE_XVC_SERVER
USE_LIBFTDI USE_UDEV HAS_ZLIB
""".split())
for command in commands:
    defines={s[2:].split("=",1)[0] for s in shlex.split(command["command"]) if s.startswith("-D")}
    assert required <= defines, (command["file"],sorted(required-defines))
print("OFL_NATIVE_SOURCE_CLOSURE=PASS",len(commands),"translation units;",len(required),"feature definitions")
PY
}
# Read-only recipe inputs, also used by the unified Docker build.
case "${1:-}" in
    package-lock) [[ $# == 1 ]] || exit 2; package_lock; exit 0 ;;
    check-build) [[ $# == 3 ]] || exit 2; check_build "$2" "$3"; exit 0 ;;
esac
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
[[ "$root" == /repo ]] || { echo "Run in the canonical PanoLab dev container" >&2; exit 2; }
cd "$root"
[[ "$(dpkg --print-architecture)" == amd64 && "$( . /etc/os-release; echo "$VERSION_CODENAME")" == noble ]] ||
    { echo "Requires the current Ubuntu Noble amd64 development image" >&2; exit 2; }
rev=ea44bb1beab9057da40815ef34df3e5b05938e76
src="$root/third_party/openfpgaloader/$rev/src"
out="$root/build/pano-openfpgaloader"
deps="$out/native-deps"
packages="$deps/packages"
sysroot="$deps/root"
build="$out/native-build"
fail() { echo "OFL_NATIVE_BUILD_BLOCKED: $*" >&2; exit 2; }
# Reject symlinked output paths, including ancestors, rather than writing outside build/.
for p in "$root/build" "$out" "$deps" "$packages" "$sysroot" "$build"; do
    [[ ! -L "$p" ]] || fail "symlinked output path: $p"
done
verify_source() {
    python3 -B - "$rev" "$src" <<'PY'
import sys
from pathlib import Path
from shared.source_registry import resolve
result = resolve({"name":"openfpgaloader-native-build","dependencies":[{"name":"openfpgaloader","revision":sys.argv[1]}]})
if result["openfpgaloader"] != Path(sys.argv[2]):
    raise SystemExit("Unexpected approved source location")
print("OFL_SOURCE_VERIFY=PASS")
PY
}
check_package() {
    [[ -f "$2" && ! -L "$2" ]] &&
        printf '%s  %s\n' "$1" "$2" | sha256sum -c --status
}
case "${1:-build}" in
    stage-bridge)
        [[ $# == 1 ]] || fail "usage: $0 [fetch-deps|build|stage-bridge]"
        verify_source
        stage="$root/build/ise-staging/ofl-spi-bridge"
        bsp="$root/boards/pano_g2_rev_b/spi_bridge"
        [[ ! -L "$root/build/ise-staging" && ! -L "$stage" ]] || fail "symlinked staging directory"
        mkdir -p "$stage"
        python3 -B - "$src/spiOverJtag" "$bsp" "$stage" <<'PY'
import hashlib, json, sys
from pathlib import Path
rtl,bsp,stage=map(Path,sys.argv[1:])
expected={
    "xilinx_spiOverJtag.v": b"`define spartan6\n`define spartan6_no_aux_spi\n"+(rtl/"xilinx_spiOverJtag.v").read_bytes(),
    "spiOverJtag_core.v": (rtl/"spiOverJtag_core.v").read_bytes(),
    "bridge.ucf": (bsp/"pano_g2_spi_bridge.ucf").read_bytes(),
    "build.json": b'{"top":"spiOverJtag","part":"xc6slx150-fgg484-2","verilog":["xilinx_spiOverJtag.v","spiOverJtag_core.v"],"ucf":"bridge.ucf"}\n',
}
assert (bsp/"bitgen-options.txt").read_text().splitlines()==["-g UnusedPin:Pullnone","-g StartUpClk:JtagClk"]
assert all(p.name in expected and p.is_file() and not p.is_symlink() for p in stage.iterdir()), "unexpected staging entry"
h=hashlib.sha256()
for name,body in sorted(expected.items()):
    (stage/name).write_bytes(body)
    h.update(name.encode()+b"\0"+str(len(body)).encode()+b"\0"+body)
print("OFL_BRIDGE_STAGE_SHA256="+h.hexdigest())
PY
        exit 0
        ;;
    fetch-deps)
        [[ $# == 1 ]] || fail "usage: $0 [fetch-deps|build|stage-bridge]"
        mkdir -p "$packages"
        while read -r hash path; do
            file="$packages/${path##*/}"
            if [[ -e "$file" || -L "$file" ]]; then
                check_package "$hash" "$file" || fail "invalid existing archive $file"
                continue
            fi
            tmp=$(mktemp "$packages/.download.XXXXXXXX")
            if ! curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
                --connect-timeout 15 --max-time 90 "https://archive.ubuntu.com/ubuntu/$path" -o "$tmp" ||
                ! check_package "$hash" "$tmp"; then
                rm -f -- "$tmp"
                fail "pinned archive unavailable or checksum mismatch: $path"
            fi
            mv -- "$tmp" "$file"
        done < <(package_lock)
        echo "OFL_DEPENDENCY_ACQUISITION=PASS"
        exit 0
        ;;
    build) [[ $# -le 1 ]] || fail "usage: $0 [fetch-deps|build|stage-bridge]" ;;
    *) fail "usage: $0 [fetch-deps|build|stage-bridge]" ;;
esac
verify_source
while read -r hash path; do
    check_package "$hash" "$packages/${path##*/}" ||
        fail "missing or invalid pinned archive; run fetch-deps: ${path##*/}"
done < <(package_lock)
# This is only the generated extraction root owned by this entry point.
# No installation, maintainer scripts, or old source checkout are involved.
rm -rf -- "$sysroot"
mkdir -p "$sysroot"
while read -r hash path; do
    dpkg-deb -x "$packages/${path##*/}" "$sysroot"
done < <(package_lock)
lib="$sysroot/usr/lib/x86_64-linux-gnu"
inc="$sysroot/usr/include"
unset PKG_CONFIG_SYSROOT_DIR PKG_CONFIG_LIBDIR
export PKG_CONFIG_PATH="$lib/pkgconfig"
for package in libftdi1 libusb-1.0 hidapi-libusb zlib libudev libgpiod; do
    printf '%s %s\n' "$package" "$(pkg-config --modversion "$package")"
done
cmake --fresh -S "$src" -B "$build" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON \
    -DENABLE_CABLE_ALL=ON -DENABLE_VENDORS_ALL=ON \
    -DENABLE_XILINX_PLATFORM_CABLE_USB=ON \
    -DENABLE_XILINX_VIRTUAL_CABLE_CLIENT=ON -DENABLE_XILINX_VIRTUAL_CABLE_SERVER=ON \
    -DCMAKE_CXX_FLAGS="-I$inc -I$inc/libftdi1 -I$inc/hidapi" \
    -DCMAKE_EXE_LINKER_FLAGS="-L$lib -Wl,-rpath,$lib" >"$out/native-configure.log" 2>&1 ||
    { tail -60 "$out/native-configure.log"; exit 1; }
cmake --build "$build" --target openFPGALoader --clean-first --parallel 8 >"$out/native-compile.log" 2>&1 ||
    { tail -80 "$out/native-compile.log"; exit 1; }
bin="$build/openFPGALoader"
"$bin" --version
"$bin" --help >"$out/native-help.log" 2>&1
"$bin" --list-boards >"$out/native-boards.log"
"$bin" --list-fpga >"$out/native-fpga.log"
"$bin" --list-cables >"$out/native-cables.log"
grep -Fq alinx_ax516 "$out/native-boards.log"
grep -iq xc6slx16 "$out/native-fpga.log"
for cable in xilinxPlatformCableUsb dirtyJtag xvc-client ft2232 cmsisdap libgpiod; do
    grep -Fq "$cable" "$out/native-cables.log"
done
grep -Fq -- --xvc "$out/native-help.log"
ldd "$bin" >"$out/native-runtime.log"
if grep -q 'not found' "$out/native-runtime.log"; then fail "unresolved runtime libraries"; fi
check_build "$src" "$build"
verify_source
sha256sum "$bin"
echo "OFL_NATIVE_BUILD=PASS (software only; no hardware operation or installation)"
