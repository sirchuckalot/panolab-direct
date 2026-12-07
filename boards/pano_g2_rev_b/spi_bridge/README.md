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

The development-only pinned upstream checkout is currently at
`/repo/build/pano-openfpgaloader/upstream`; the historical reference
checkout is beside it. The source registry import is **not complete**:
routine repository writes to `third_party/` returned
`PROTECTED_OR_GENERATED_PATH`. Do not bypass this protection or treat
the temporary dependency checkout as canonical. An approved new immutable
snapshot import must preserve selected source and original licenses,
not copy the entire upstream tree. This board candidate is separate
from the active modern image recipe.

From the existing dev container, verify with:
```sh
cd /repo
base=boards/pano_g2_rev_b/spi_bridge
upstream=/repo/build/pano-openfpgaloader/upstream
test "$(git -C "$upstream" rev-parse HEAD)" = ea44bb1beab9057da40815ef34df3e5b05938e76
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
