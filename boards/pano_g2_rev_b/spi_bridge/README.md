# Pano G2 native openFPGALoader SPI bridge candidate

Status: **source candidate / simulation and live detect-only verification**.
Not a deployable SPI bridge or a qualified flash programmer. Do not load
the candidate into hardware until the bitstream and electrical requirements
below have been verified. Installed openFPGALoader remains stock.

## Provenance and design decision

The physically proven historical xc3sprog bridge is
[skiphansen/pano_blocks, xc6slx150.bit](https://github.com/skiphansen/pano_blocks/blob/master/cores/xc3sprog/xc6slx150.bit),
SHA-256 `af66b86bd1cf0aece5efe423ace7d6e4520141b29692c8eb91f30e702fe012c4`.
Its header identifies top.ncd, 6slx150fgg484, 2019-11-09.
The [xc3sprog reference](https://github.com/skiphansen/xc3sprog/tree/d2470e5c78bbc638d92ddfe7ff03010e39ce6d47/bscan_spi)
contains the ancestral `bscan_s6_spi_isf_ext.v`, `bscan_common.v` and
`xc6s_fg484.ucf`; the exact customized historical build project and
bitgen options have not been recovered. The source and binary are not
claimed to be reproducibly identical. The legacy RTL uses a magic
header and RAM-backed response; it is not protocol-compatible with
the native openFPGALoader SPI bridge. xc3sprog's GPLv2 source remains a
separate reference; no GPLv2 implementation is copied into the native port.

[Original community discussion](https://github.com/tomverbeure/panologic-g2/issues/7)
and [programming notes](https://github.com/tomverbeure/panologic-g2/wiki/xc3sprog)
identify the board's unused-pin termination problem: the bridge must leave
unused I/Os floating. The four SPI pins and VCCAUX follow the existing
LiteX-Boards Pano platform (not the generic FGG484 bridge UCF). Do not
drive unverified WP/HOLD pins. The new adapter uses the native
[openFPGALoader core](https://github.com/trabucayre/openFPGALoader/blob/ea44bb1beab9057da40815ef34df3e5b05938e76/spiOverJtag/spiOverJtag_core.v)
at commit `ea44bb1beab9057da40815ef34df3e5b05938e76`.
Core SHA-256: `3844577787dd70f8de317c3f28542f81d50ea8855de93837d3e6c53d464ee230`.
It uses USER1 for SPI and USER4 for version discovery. The upstream
code is Apache-2.0; see [upstream license](LICENSE.upstream).
The PanoLab-authored adapter and test sources are covered by the
repository license. Preserve provenance and review contribution licensing
before upstream submission.

## Files and verification

- [Profile patch](pano-g2-profile.patch): two additions to the upstream
  part and board tables, with normalized IDCODE 0x0401d093, IR length 6,
  board name `pano_g2_rev_b`, target XC6SLX150-FGG484. No cable-driver edits.
- [Adapter RTL](pano_g2_spi_bridge.v), [constraints](pano_g2_spi_bridge.ucf),
  [required BitGen options](bitgen-options.txt): four-pin, single-wire SPI
  board wrapper; build target `xc6slx150-fgg484-2`.
- [Simulation model](bscan_model.v) and [test](test_bridge.v):
  simulation-only controlled BSCAN signals, not a full TAP model.

## Canonical native source and build (OFL-B-R1/R2)

The [pristine import](https://github.com/sirchuckalot/panolab-direct/commit/70ec1d1abc3ba87b331f122833a86b5e2e01212c)
is authoritative. The two selected snapshots and their original licenses,
file manifests and registry entries are under the existing
[central source registry](../../../third_party/registry.toml):
`third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/`
and `third_party/xc3sprog/d2470e5c78bbc638d92ddfe7ff03010e39ce6d47/`.
All 136 selected openFPGALoader and 11 legacy reference source files were
compared byte-for-byte against their pinned upstream Git objects, including
executable modes and original license texts. The original import excludes
the preliminary board and device table changes. The legacy reference is
not linked into the native executable. The old ignored upstream/reference
checkouts are historical comparison evidence, not build dependencies.
The imported source is still protected against ordinary modification;
controlled source-development admission is OFL-B-R3.

From the existing Ubuntu Noble amd64 development container:

```sh
cd /repo
bash boards/pano_g2_rev_b/spi_bridge/build-native.sh fetch-deps
bash boards/pano_g2_rev_b/spi_bridge/build-native.sh build
```

The [maintained build entry point](build-native.sh) uses the imported
source directly, verifies its central registry manifest before and after
compilation, and checks all nine exact Ubuntu dependency archives against
SHA-256 pins originally verified against authenticated APT metadata.
Acquisition is explicit; ordinary build does not download anything.
The archives are extracted into the dedicated generated dependency root
under `/repo/build/pano-openfpgaloader/native-deps`, without installing
packages or running maintainer scripts. Missing or invalid archives
fail closed. The lock is specific to the current development image;
an unavailable archive requires reviewed dependency re-admission.
This is a development procedure, not an installation recipe. The
existing stock loader, container image and host remain unchanged.

Clean CMake compilation (3.28.3, GCC 13.3.0, C++17, Release)
uses the upstream default vendor and cable families, including Xilinx
Platform Cable USB, both XVC roles, FTDI, CMSIS-DAP v1/v2, udev,
libgpiod v1 and zlib. The maintained regression checks source location,
32 compile-time feature definitions, executable startup/help/version,
board/device/cable listings and runtime-library resolution. No temporary
upstream source checkout is referenced. The resulting binary is
`/repo/build/pano-openfpgaloader/native-build/openFPGALoader`; do not
install or use it for physical operations at this revision.
The selected import excludes unrelated prebuilt bridges and other
board-specific runtime assets; compiled support does not establish
physical support, firmware availability, or full packaging of other
boards. The pristine executable does not yet recognize the Pano
profile or the non-T XC6SLX150. Normal Pano-specific integration begins
at OFL-C.

The preliminary bridge simulation can now run against the same
canonical upstream snapshot:

```sh
cd /repo
base=boards/pano_g2_rev_b/spi_bridge
upstream=third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src
printf '%s  %s\n' 3844577787dd70f8de317c3f28542f81d50ea8855de93837d3e6c53d464ee230 "$upstream/spiOverJtag/spiOverJtag_core.v" | sha256sum -c -
iverilog -g2012 -s test_bridge -o /repo/build/pano-openfpgaloader/bridge-sim "$base/bscan_model.v" "$upstream/spiOverJtag/spiOverJtag_core.v" "$base/pano_g2_spi_bridge.v" "$base/test_bridge.v"
vvp /repo/build/pano-openfpgaloader/bridge-sim
```

Actual candidate results: host CMake build passed, list-boards and
list-fpga entries verified; fresh-process warm cable detection recognized
XC6SLX150 with normalized IDCODE 0x0401d093 and IR6. Cold same-process
firmware reload failed to reopen, as already known; no driver edits
are part of this candidate. All five Icarus checks passed: version
02.00, short JEDEC frame, extended read frame, UPDATE abort, MISO return.
These do not verify electrical behavior, placement, bitstream, or full
host-to-flash readback.

## Remaining vendor / physical qualification

The installed ISE worker only exposes fixed BitGen arguments
`-w design.ncd design.bit`. Spartan-6 defaults may pull unused pins down;
the Pano requires explicit `UnusedPin:Pullnone` and a reviewed JTAG
startup configuration. The ordinary remote interface also exposes
timing summaries, not arbitrary bitstream export. Do not load the output
of the default profile. Admit a bounded ISE bridge-build and verified
artifact retrieval procedure, confirm the actual BitGen option report
and exact artifact hash, then load only the authorized volatile image.
Until qualified, the board profile is detect-only in the operational
procedure; do not substitute a generic package bridge. The eventual
candidate should choose a board-specific bridge explicitly (using
`--bridge` initially) and avoid any unrelated cable changes. Verify
JEDEC, bounded read and independent full-chip read against the preserved
xc3sprog acquisition; report discrepancies rather than assume either
reader correct. No persistent writes, image deployment, or upstream PR
are authorized by source/simulation acceptance alone.
