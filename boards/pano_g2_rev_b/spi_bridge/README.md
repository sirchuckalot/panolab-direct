# Pano G2 Rev B native openFPGALoader board support

Status: **Gates A–G preliminarily accepted; Gate H source and toolchain integration in progress.** The exact native bridge, readback, bounded single-sector erase/program/verify and original flash restoration were physically demonstrated on the authorized Rev B unit at 750 kHz. The mutation campaign is complete; no further physical operation is inferred. The platform image has since integrated the reconciled native loader (see the [engineering ledger](../../../docs/EVIDENCE.md)); the expanded-range correction below is a source milestone, not a verified replacement installed binary. Independent Codex audit remains required.


## Current operating baseline and capability matrix

The current qualified **development** executable is built from the tracked
openFPGALoader snapshot (pinned upstream ea44bb1beab9057da40815ef34df3e5b05938e76,
with reviewed local changes). Gate G acceptance: 29c2ca5ab77956ea642e1a2e3c404bbe7ea8568f.
The platform modern image integrates the earlier reconciled native loader;
the expanded-range source correction is not yet verified as an installed
binary. Do not identify the executable by its v1.2.0 version string alone.
All entries below remain preliminary pending independent Codex audit.

| Capability / revision | Source, software or licensed vendor evidence | Actual physical evidence and limits |
| --- | --- | --- |
| Board and device (C1–C3) | Native profile and part-table regression | Rev B XC6SLX150-FGG484, raw IDCODE 0x3401d093, normalized 0x0401d093, one device, IR6 from table |
| Cable (C3, G1) | Native driver, framing and fault tests | Platform Cable USB II at 750 kHz; separate stock cold initialization and fresh-process warm access; same-process cold reopen unqualified |
| Application SRAM (G2) | Known compatible .bit, input rejection, TAP regression | Both implicit and explicit SRAM loads; owner-observed playback; not arbitrary part-matching images |
| Bridge (D1–D5, E2) | Native USER1/USER4 v2 RTL, 13 simulation observations; ISE 14.7 exact constrained routed artifact, reproducibility and BitGen evidence below | Four-pin LVCMOS33, qualified volatile bridge load, version 2.00; no auxiliary WP/HOLD drive |
| Flash geometry/status (C4–C5, E3) | Actual SPIFlash sanitizer/stateful NOR tests, M25P128 descriptor | JEDEC 0x202018, 16 MiB, 64 x 256 KiB sectors, 256-byte pages, RDSR read |
| Read/offset (E3–E4) | Native framing, bounds and failure tests | Bounded and full 16 MiB native acquisition matched both legacy originals |
| Erase/program/verify/restore (F1–F5) | Scope predicates, page/sector and negative tests | Selected 0x3c0000–0x3fffff erase unit only; readback, complete original restoration verified; adjacent FF content cannot exclude redundant erase of already-FF sectors |
| Protection/error handling (F5) | Reversible BP/SRWD preservation and failure injection modeled | Status observed; protection bits not physically changed; no irreversible setting operation |
| Reset/boot/recovery (G3–G4) | Native INIT/DONE/STAT and failure checks | Successful normal boot from bridge/application; recurrent configuration CRC and failed JTAG-only recovery deferred; power cycle is workaround |
| Other diagnostics (G4) | Native DNA and other register operations rejected; later-family XADC not applicable | STAT and identification physically verified; no claim of physical DNA/other-register capability |
| XVC (G5–G6) | Actual native client/server tests and mixed-vector model | Temporary loopback only, exclusive cable ownership, reconnect, remote application/bridge and 74240 read-only bytes matched, restored boot; remote persistent write not performed |
| Build and distribution (B2, D5, G7, H) | Native source closure 56 TUs/32 features, exact reproducible executable and qualified bridge; source manifests and original license notices retained | Development binary qualified for this unit; installed image, independent audit, broader hardware, contribution licensing and upstream submission still pending |

### Qualified development commands

Use only the specifically owner-authorized operation on the identified unit.
Verify the exact candidate executable, bridge, compatible application and
both private recovery backups against the recorded hashes before physical
operations. Keep one controller. Use the existing stock cold-cable procedure
in [operations](../../../docs/GETTING_STARTED.md#modern-container-jtag-source-and-owner-local-qualification);
the warm cable must enumerate 03fd:0008. Never reload an already warm cable.

From the existing dev container (Bash):

```sh
cd /repo
ofl=/repo/build/pano-openfpgaloader/native-build/openFPGALoader
export OPENFPGALOADER_SOJ_DIR=/repo/build/pano-openfpgaloader
common=(-b pano_g2_rev_b --cable xilinxPlatformCableUsb --pid 0x000d
        --probe-firmware /run/panolab-usb/xusb_emb.hex --freq 750000)
"$ofl" "${common[@]}" --detect
"$ofl" "${common[@]}" --read-register STAT
```

The expected healthy settled STAT is 0x373c (required startup flags
asserted and error flags clear; evaluate flags rather than insisting on
unrelated bits). A DONE-only 0x2000 is not full startup verification.
An explicitly authorized volatile application load uses the normal
positional compatible .bit or --write-sram path:

```sh
"$ofl" "${common[@]}" --write-sram "$VERIFIED_APPLICATION_BIT"
```

For authorized flash identification and read-only access, automatic bridge
selection uses spiOverJtag_pano_g2_rev_b.bit.gz from OPENFPGALOADER_SOJ_DIR.
Check IR INIT/DONE, bridge 2.00, JEDEC 0x202018 and RDSR 0x00 before reuse.
The following is the qualified readback syntax (new private output path):

```sh
"$ofl" "${common[@]}" --detect -f --skip-reset
"$ofl" "${common[@]}" --dump-flash --offset 0x0 --file-size 65536 \
  --skip-load-bridge --skip-reset "$PRIVATE_READBACK"
"$ofl" "${common[@]}" --reset
"$ofl" "${common[@]}" --detect
"$ofl" "${common[@]}" --read-register STAT
```

Only use --skip-load-bridge after verified bridge load; every new client
checks version and flash identity. Full readback uses length 16777216.
Compare output with both original backups and do not overwrite either.
Preserve unique logs privately. On CRC error, missing DONE or uncertain
transfer, stop dependent flash operations; do not blindly retry.
For the documented intermittent CRC fault, the owner-approved recovery
workaround is a Pano power cycle, followed by warm detection and settled
status; JTAG-only recovery is not qualified.

Historical F qualification used the native --write-flash --offset
--verify --skip-reset raw .bin path, with the preloaded verified bridge
and the exact authorized sector. The platform source correction
[`9562e8d0`](https://github.com/sirchuckalot/panolab-direct/commit/9562e8d0ce09cc38d6dc755367d89d9862ebb906)
removes the campaign-specific fixed-sector limit: the programmer now
admits the full physical 16 MiB address space, including identity-region
addresses, subject to valid nonempty extent, physical sector/page geometry
and the erase extent of the explicitly requested contiguous write. It
retains verification, target/bridge checks and rejection of unsupported
mutation modes. The offline range/opcode predicate tests passed for this
revision; native integration and physical qualification of the expanded
range remain open. The earlier single-sector physical results do not
qualify arbitrary-address writes. The caller is responsible for approving
and preserving every affected erase unit, including neighboring data and
factory identity. Programmer capability is not authorization to modify a
specific region. No new write is authorized by this documentation.

For authorized temporary XVC, start the same executable with common cable
arguments, --xvc --ip 127.0.0.1 --port <temporary-port>. Keep stdin open;
one physical controller only. Use a fresh client with -b pano_g2_rev_b
--cable xvc-client --ip 127.0.0.1 --port <same-port> --freq 750000 and
the applicable operations above. Confirm restoration, terminate server by
newline, verify exit/listener closure and direct detection/settled status.
No public listener or persistent service is authorized.

### Build, installation and recovery ownership

Use the existing build-native.sh fetch-deps/build/stage-bridge commands
and licensed D4/D5 bridge generation below; the tracked source and
registry, not an ignored checkout or patch queue, are authoritative.
This is a reproducible development build, not an installed utility.
The platform H4 recipe reuses the same `package-lock` and `check-build`
entry points for the unified Docker installation and invokes the maintained
native regression suite against the installed executable and its exact
compiled objects. It preserves the exact D5 licensed bridge through the
owner-local content-addressed input described in
[operations](../../../docs/GETTING_STARTED.md#modern-container-jtag-source-and-owner-local-qualification).
The deployment candidate uses normal system libraries and native bridge
discovery; it does not copy the reference development executable or its
workspace RPATH. H4/H5 acceptance requires actual image build and installed
environment evidence, including applicable renewed physical tests. The
existing running image remains stock until controlled deployment through the
[controlled development image upgrade](../../../docs/GETTING_STARTED.md#controlled-development-image-upgrade).
Do not manually install from private build outputs or replace the running
dev container. Keep legacy xc3sprog and the original private acquisitions
as independent recovery references until approved migration and acceptance.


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

- Canonical [board table](../../../third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/src/board.hpp) and [device table](../../../third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/src/part.hpp): native `pano_g2_rev_b`, XC6SLX150-FGG484, normalized IDCODE 0x0401d093, IR6, automatic board-specific bridge. The preliminary two-entry patch is retired; Git history preserves it.
- [Canonical upstream wrapper](../../../third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/spiOverJtag/xilinx_spiOverJtag.v), [constraints](pano_g2_spi_bridge.ucf),
  [required BitGen options](bitgen-options.txt): four-pin, single-wire SPI
  board wrapper; build target `xc6slx150-fgg484-2`.
- [Simulation model](bscan_model.v) and [test](test_bridge.v):
  simulation-only controlled BSCAN signals, not a full TAP model.

## Canonical native source and build (OFL-B-R1/R2)

The [pristine import](https://github.com/sirchuckalot/panolab-direct/commit/70ec1d1abc3ba87b331f122833a86b5e2e01212c)
preserves the original upstream identity; the current tracked snapshot and its manifest select the locally qualified implementation. The two selected snapshots and their original licenses,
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
boards. The pristine baseline lacked both the Pano profile and non-T XC6SLX150.
Subsequent OFL-C revisions develop those features in the same source.

The maintained bridge simulation uses the canonical upstream wrapper
and unchanged protocol core:

```sh
cd /repo
base=boards/pano_g2_rev_b/spi_bridge
upstream=third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src
printf '%s  %s\n' 3844577787dd70f8de317c3f28542f81d50ea8855de93837d3e6c53d464ee230 "$upstream/spiOverJtag/spiOverJtag_core.v" | sha256sum -c -
iverilog -g2012 -Dspartan6 -Dspartan6_no_aux_spi -s test_bridge -o /repo/build/pano-openfpgaloader/bridge-sim "$base/bscan_model.v" "$upstream/spiOverJtag/spiOverJtag_core.v" "$upstream/spiOverJtag/xilinx_spiOverJtag.v" "$base/test_bridge.v"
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

## Native integration architecture and acceptance coverage (OFL-B-R4)

The pinned upstream source is the implementation owner. Representative
Spartan-6 JTAG profiles (alinx_ax516, anvyl, dragonL, hseda-xc6slx16,
minispartan6, pipistrello, spec45 and spec150) reuse the same CLI and JTAG
framework; arty, tangnano and icebreaker-bitsy illustrate other native
board/family/transport selection. In particular spec150 is LX150T, not
the Pano's LX150. Board profiles are not proof of electrical compatibility.

| Native function | Existing upstream owner | Pano integration / acceptance |
| --- | --- | --- |
| Board and cable selection | main.cpp, board.hpp, cable.hpp | C2: ordinary JTAG profile and package, explicit cable override; no unsafe generic bridge fallback |
| FPGA detection and IR length | jtag.cpp, part.hpp, jtagInterface.hpp | C1/C3: exact ID lookup then version-nibble masked lookup; add 0x0401d093 IR6; synthetic and separately authorized physical detection |
| SRAM programming, reset and status | device.cpp, xilinx.cpp/.hpp | G2–G4: reuse Spartan-6 flow, known compatible images, verify boot/reset/status; DNA and XADC upstream restrictions are not Pano feature promises |
| Flash transport and bridge | flashInterface.cpp, xilinx.cpp, spiOverJtag/xilinx_spiOverJtag.v, spiOverJtag_core.v | D/E: reuse USER1 + USER4 v2 protocol, four SPI pins and electrical settings, verified licensed build, native readback |
| Flash geometry and commands | spiFlash.cpp/.hpp, spiFlashdb.hpp | C4/C5/F: generic geometry and M25P128, mocked range/erase/protection tests then authorized physical erase/program/restore |
| Physical cable lifecycle | xilinxPlatformCableUSB.cpp, fx2_ll.cpp, jtag.cpp | C3/G1: existing XPCU backend, cold reopen finding; no speculative driver redesign |
| XVC transport | xvc_client.cpp, xvc_server.cpp | G5/G6: local protocol and backend qualification, restricted bind and exclusive cable access, compare physical results |
| Source build and bridge distribution | CMakeLists.txt, spiOverJtag/build.py, spiOverJtag/Makefile | D/H/I: native build conventions, exact generated artifact, applicable runtime files, unified installation and upstream package |

Specific findings in the pristine implementation reviewed at B4:

* The part table has no non-T LX150. JTAG detection first tries the full
  IDCODE and then masks bits 31:28; retain that behavior and existing
  full-ID entries.
* Xilinx::load_bridge uses the explicit bridge override first, otherwise
  OPENFPGALOADER_SOJ_DIR (or installed data directory) plus the device/package
  filename. Introduce a board-specific selection only as necessary and
  fail closed for missing Pano bridge; never disguise the device package.
  The current import has no Pano-specific generated bridge, and no board
  profile may be represented as flash-qualified until D/E/F.
* The existing flash database has no 0x202018 entry; nr_sector and
  hardcoded 64-KiB capacity, erase alignment/steps, address-width,
  reporting and protection calculations need a coherent generic review.
  Do not confuse a 4-KiB subsector with the M25P128's 256-KiB physical erase
  unit; capacity and protection geometry are distinct concerns.
* The generic Spartan-6 wrapper exposes WP/HOLD; Pano adaptation must
  not drive unverified signals. The build tables contain LX150T variants
  but not this LX150 board. Preserve native protocol and exact board
  pin/BitGen requirements; no generic bridge may be physically loaded.
* XVC client uses the existing JtagInterface transport. The current
  server constructor admits FTDI MPSSE and conditional libgpiod only;
  MODE_XPCU is not implemented there, and its IP argument is ignored
  (bind uses INADDR_ANY). Gate G must explicitly resolve the backend
  and bounded network binding before any physical server qualification.
  Compiled XVC roles are not evidence of XPCU-backed server operation.

All board-specific physical capabilities remain unqualified for this
native implementation. No new JTAG/flash action, installed tool change,
vendor build or upstream submission was performed for this review.
The canonical native build and prior simulation are the software-only
foundation. Detailed acceptance remains governed by the owner-adopted
OFL-A through OFL-J execution plan.

## Native XC6SLX150 device identification (OFL-C-R1)

The canonical part table now contains the non-transceiver XC6SLX150
entry (normalized IDCODE `0x0401d093`, manufacturer Xilinx, family
Spartan-6, IR length 6). The measured raw IDCODE was `0x3401d093`.
The existing exact-first, then version-nibble-masked lookup remains
unchanged, including the existing distinct LX150T entry.

After building with the maintained native build entry point, run:

```sh
python3 -B boards/pano_g2_rev_b/spi_bridge/test_native_detect.py
```

The [native detection regression](test_native_detect.py) exercises the
actual compiled loader and JTAG scan over a bounded loopback XVC TAP
fixture. Seven checks cover listing, raw and normalized LX150 IDs,
another version nibble, existing LX100 and full-ID LX150T, and unknown
device rejection. This is synthetic IDCODE/TAP verification, not
qualification of a physical cable, FPGA or upstream XVC server.
The initial pristine loader correctly reproduced the missing-device
finding. The local source manifest identifies the pristine Git import
and current verified source; no change to generic ID matching or cable
drivers is required.

## Native Pano board profile (OFL-C-R2)

The native board table now includes `pano_g2_rev_b`, with exact package
`xc6slx150fgg484`, JTAG mode, SPI flash type, and the ordinary upstream
default clock. No particular cable is mandated; select the available
qualified cable explicitly. The distinct LX150T-based spec150 profile
and existing boards remain unchanged. At C2, the board-specific bridge selection and actual generated native
bridge remained outstanding. D3 adds the selection described below.

At C2, a temporary PanoLab qualification guard in the development CLI
rejected non-detect operations under this named profile before cable/protocol
initialization. The Gate E admission below supersedes that detect-only scope. It is not a general hardware access-control boundary
and does not restrict other board profiles or direct cable invocation.
Do not use alternate arguments to circumvent it. The guard is to be
reconciled with the actual physical operation qualifications in later
gates, not submitted upstream as permanent board-support behavior.

The C2 detection regression included 13 test methods:
seven device-identification checks, six board-profile checks including
11 negative CLI subcases (no physical I/O). It verifies the exact
package listing, ordinary native profile and explicit XVC cable parsing,
package override, unaffected pipistrello cable override, invalid board
rejection and fail-closed behavior for unqualified programming, flash,
bridge and alternate-protocol requests. A successful mock detect is
not physical identity or programming evidence. C3 requires the
specific physical detection authorization and attached programmer/target.

## Generic SPI NOR geometry (OFL-C-R4)

The native `flash_t` descriptor now records the capacity/D8 erase
unit and the independent block-protection unit. Existing entries retain
their 64 KiB defaults and existing 4 KiB subsector capability flags.
No M25P128 production entry is added at this revision. The generic
planner calculates the real aligned erase extent before write-enable
or protection changes, rejects invalid/overflowing/unsupported ranges,
and selects D8/DC or 20/21 using the actual block size and address
width. For sparse sections it merges touched erase units without
erasing untouched whole units in gaps. Bytes outside a requested write
but within a touched erase unit are still erased, not automatically
preserved; that is the existing erase/program contract. Unaligned writes
are split at actual 256-byte page boundaries, and a read crossing 16 MiB
uses separate 3- and 4-byte transactions. Protection calculations use
their own unit and capacity, check the rounded erase range, and reject
unrepresentable lengths rather than wrapping the BP code. Transport
and busy-wait errors on the tested operations propagate as failures.

Run the regression against the actual imported C++ implementation,
without opening any hardware:

```sh
cd /repo
src=third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/src
out=build/pano-openfpgaloader
c++ -std=gnu++17 -O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer \
  -I"$src" boards/pano_g2_rev_b/spi_bridge/test_flash_geometry.cpp \
  "$src/spiFlash.cpp" "$src/flashInterface.cpp" "$src/progressBar.cpp" \
  "$src/display.cpp" -o "$out/test-flash-geometry"
ASAN_OPTIONS=detect_leaks=1 "$out/test-flash-geometry"
```

The [mock-transport regression](test_flash_geometry.cpp) covers legacy
64 KiB-only, mixed 4/64 KiB and 4 KiB-only entries, a synthetic 16 MiB
256 KiB-only geometry, first/final/unaligned/overflow bounds, page
splits, sparse erase ranges, full erase, protection overlap, verify,
read/erase/program failure injection and a legacy Micron 4-byte-mode
transition. Existing database capacities/defaults are checked.
The canonical full-feature native build and all 13 CLI/TAP regressions
also pass. This is software-only evidence. Existing flash database
entries have not been requalified individually against their datasheets
or physical hardware; unused alternate erase opcodes and vendor-specific
protection encodings remain outside this correction. Do not use the
development binary to perform flash operations before the respective
physical gates. Actual M25P128 identification and timing are OFL-C-R5
and OFL-E/F requirements.

## M25P128 native device support (OFL-C-R5)

The production database now recognizes JEDEC ID `0x202018` as Numonyx
M25P128. The [manufacturer datasheet, Rev 3](https://e2e.ti.com/cfs-file/__key/telligent-evolution-components-attachments/00-667-01-00-00-13-25-54/M25P128.pdf)
documents 16 MiB, 64 uniform 256 KiB erase sectors, 256-byte pages,
24-bit addresses and top-only block protection (BP2:BP0). The
descriptor selects D8 sector erase, C7 bulk erase, 02 page program,
03 read and three-byte 9F identification. It rejects explicit 4 KiB,
32 KiB, quad and four-byte-address operations. A successful read-only
initial RDID selects the no-reset/no-deep-power-down policy for this
device; unidentified devices still use the legacy initialization path.
The ordinary legacy device policy otherwise retains its previous defaults.

The WIP and WEL bits must both clear after a mutation. The native
driver uses elapsed monotonic deadlines for this device (50 ms status,
25 ms page program, 7 s sector erase, 260 s bulk erase), with margin
over datasheet maxima of 15 ms, 7 ms, 6 s and 250 s respectively.
BP updates preserve SRWD; protected writes require explicit unprotect.
A failed mutation does not trigger another automatic mutation; failure
to restore protection after a successful write is reported as failure.
Actual transport latency and device completion must be qualified at
the physical gates. The generic driver is not a recovery transaction
or a guarantee of protection restoration following interrupted writes.

The same sanitizer regression now exercises the production M25P128
entry, documented opcode allowlist, exact RDID length, page/sector
crossing, final byte, all protection codes, status preservation,
write-enable and busy-state handling, bulk erase and injected
deadline failures. These are mock transactions only; no real flash
commands have been issued for this revision.

## Native Spartan-6 wrapper reuse (OFL-D-R1)

The canonical upstream Xilinx wrapper uses BSCAN_SPARTAN6 USER1 and
USER4 and the unchanged protocol core. The narrowly scoped
`spartan6_no_aux_spi` build define (together with `spartan6`) removes
the auxiliary WP/HOLD top-level ports and leaves the corresponding
core outputs unconnected. The default Spartan-6 build retains both
outputs. The preliminary separate Pano wrapper was retired only
after identical expanded test results with both implementations.
No second protocol implementation remains.

Icarus verifies version 02.00, 1/4/31/32/33/65/260/8191-byte
transactions including every MOSI payload bit, MISO return, short
and extended header boundaries, extra clocks after CS termination,
UPDATE abort, infinite mode and successive transactions. Yosys
elaboration and check confirm exactly four Pano ports and unchanged
six-port ordinary Spartan-6 interface. The BSCAN model is a simulation
fixture, not a vendor primitive timing model or actual JTAG link.
No hardware or ISE placement/BitGen evidence is implied. Core CS
initialization is capture/update driven; power-up electrical behavior
requires vendor and physical qualification. D2-D5 establish electrical
constraints, automatic selection and reproducible vendor artifact.

## Pano electrical constraints (OFL-D-R2)

The board-specific interface is the established four-wire SPI connection,
not a newly reverse-engineered schematic. The pinned LiteX Pano platform
and historical xc3sprog constraints agree on CS# T5, SCK Y21, MOSI AB20,
MISO AA20. The Pano BSP and Tom Verbeure's Pano constraints specify
LVCMOS33 for SPI and 2.5 V VCCAUX; the generic xc3sprog FGG484 UCF's
3.3 V VCCAUX is not a Pano-specific authority. Target is
xc6slx150-fgg484-2.

The operational WP/HOLD configuration is verified by the existing
working hardware interface, not by assuming the exact PCB net topology:

- [Tom's Rev B programming target](https://github.com/tomverbeure/panologic-g2/blob/master/spinal/xc3sprog/Makefile)
  uses his Pano LX150 xc3sprog bridge for flash programming.
- [Skip Hansen's Linux installation evidence](https://github.com/skiphansen/panog2_linux)
  records actual sector erase, page programming and successful verify for
  gateware, kernel and root filesystem on XC6SLX150 raw ID 0x3401d093,
  M25P128 JEDEC 202018, 16 MiB, then successful Linux boot. The recorded
  bridge header is top.ncd, 6slx150fgg484, 2019-11-09 17:21:29.
- The owner-supplied Tom, pano_blocks and litex-buildenv-pano archives
  contain byte-identical LX150 bridge binaries at
  spinal/xc3sprog/pano_g2_lx150.bit, cores/xc3sprog/xc6slx150.bit and
  targets/pano_logic_g2/flash_proxies/bscan_spi_xc6slx150_pano.bit,
  respectively. Their SHA-256 equals the preserved locally proven
  readback bridge: af66b86bd1cf0aece5efe423ace7d6e4520141b29692c8eb91f30e702fe012c4.
  The public log identifies the matching bridge by name/header, not by
  its own independently recorded hash.
- The pinned xc3sprog Spartan-6 ancestor exposes only MOSI, CSB, DRCK1
  and MISO. Its host erase/program implementation uses ordinary SPI
  commands (WREN, D8, PP, RDSR, READ). Independently,
  [pano_blocks firmware](https://github.com/skiphansen/pano_blocks/blob/master/fw/common/spi_drv.c)
  explicitly identifies the Rev B M25P128 and implements write/erase
  using those same ordinary SPI signals and commands. No auxiliary
  GPIO sequence is required by these established implementations.
- [Skip's direct report on Tom's issue 7](https://github.com/tomverbeure/panologic-g2/issues/7#issuecomment-559855807)
  confirms successful xc3sprog programming on both revisions after
  leaving unused outputs floating.

This verifies that the existing board configuration permits normal
four-wire programming without FPGA control of WP# or HOLD#. It does
not establish their exact pull resistors, net names or measured voltages
on this unit. The M25P128 datasheet distinguishes HOLD# (pause serial
communication) from W#/VPP (status-register hardware protection in
combination with SRWD). Preserve the existing physical configuration:
no auxiliary FPGA outputs, no inferred tie-offs or board modifications,
no attempt to defeat status protection. Existing driver fail-closed
protection checks and the later actual status/read/program/restore
acceptance remain mandatory.

D1 simulation and structural verification establish the four logical
ports; D2 checks the existing UCF mapping/standards and exact target
against the above sources and prior target observation. Keep explicit
`-g UnusedPin:Pullnone` and `-g StartUpClk:JtagClk`; the latter matches
the upstream JSTART/TCK startup flow. This is preliminary source and
historical functional electrical acceptance; actual implemented pin,
configuration, timing and bitstream reports are required at D5 before
any hardware-loadable artifact is admitted, and the native bridge
requires separate physical authorization and verification at E/F.
No new physical operation was performed. Independent Codex audit remains.

## Native board-specific bridge selection (OFL-D-R3)

The ordinary board descriptor now has an optional SPI bridge suffix;
`pano_g2_rev_b` selects `spiOverJtag_pano_g2_rev_b.bit.gz` rather than
`spiOverJtag_xc6slx150fgg484.bit.gz`. The FPGA part remains
`xc6slx150fgg484`. The actual Xilinx load path uses the existing
`--bridge` explicit override first, then the board suffix, then the
existing device/package naming when no board suffix is defined.
The default directory and `OPENFPGALOADER_SOJ_DIR` override retain
their existing meanings. The normal BitParser same-name uncompressed
`.bit` fallback remains; there is no alternate generic-package fallback
for the named Pano. Missing files give the selected filename in the
error. Parse failures or empty bitstreams are rejected before
configuration, instead of ignoring the parser's return value.

Run the offline resolver and actual bitstream-reader regression:

```sh
cd /repo
src=third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/src
out=build/pano-openfpgaloader
mkdir -p "$out/d3-fixtures"
c++ -std=gnu++17 -O2 -DHAS_ZLIB -I"$src" \
  boards/pano_g2_rev_b/spi_bridge/test_bridge_selection.cpp \
  "$src/common.cpp" "$src/bitparser.cpp" "$src/configBitstreamParser.cpp" \
  "$src/display.cpp" -lz -o "$out/test-bridge-selection"
"$out/test-bridge-selection" "$out/d3-fixtures"
rmdir "$out/d3-fixtures"
```

Every existing board descriptor retains its original selection behavior;
tests cover directory override, explicit override, missing package, missing
and corrupt board artifact with a generic-package file present, and
same-name uncompressed fallback. The fixture files contain only tiny
parser samples, never FPGA configurations. The actual CLI is rebuilt
and its detect-only guard and prior identification regression retained.
This proves filename selection and parser behavior, not physical
compatibility or authentication of arbitrary user-selected bitstreams.
The final D5 build will emit the board-named artifact in the native
SPI bridge build/package convention; D4/D5 must establish the trusted
artifact before E admission. No bridge is installed or loaded yet.

## Native licensed bridge build and repeatability (OFL-D-R4/R5)

Use the existing pinned upstream wrapper and protocol core, with the BSP
UCF and two Spartan-6 defines. Do not use a generic package bridge or
a second RTL implementation. The existing build entry point verifies the
source registry and constructs the declared ISE source closure:

```sh
cd /repo
bash boards/pano_g2_rev_b/spi_bridge/build-native.sh stage-bridge
```

Stage project `ofl-spi-bridge` through the normal
`ise_project_stage` interface, verify its full returned digest against
the script's printed digest, and run the fixed
`ise14-implementation-spi-bridge` profile. Use the existing
[bounded result contract](../../../docs/TOOLCHAIN_MCP_CONTRACT.md#bounded-spi-bridge-build-and-artifact-export)
to retrieve and verify bitstream and vendor reports; failed builds use
the typed d1 diagnostic selector. Reconstruct all four staged files from
authoritative sources, repeat licensed implementation, compare source
digests and exact payloads (not just filenames), and verify every
required report. The BSP entry point is the PanoLab adapter to the
upstream bridge RTL and standard artifact naming; do not run a separate
unlicensed or remote-maintenance build. The upstream standalone
Edalize/Makefile distribution integration and release remain later
upstream/integration work.

The constrained implementation has two independent 100 ns BSCAN
period constraints, 13 nonempty net-delay constraints and a 20 ns
registered SPI output path constraint. The 10 MHz internal period
target is not a qualified external clock rate. The initial arbitrary
10 ns net limits produced actual violations on DRCK, TDI and MISO.
The reviewed 20 ns budget for those paths is based on the normal
6 MHz host default (83.33 ns half-cycle), not simply the observed
slack. DRCK distribution, registered output and MISO return have
20 ns allocations each, leaving nominal half-cycle margin for
device, primitive and board effects; remaining control nets and SCK
output routing use 10 ns limits. This is a conservative internal
routing allocation, not a complete external setup/hold proof.
Use the actual retained IBUF name through the input port constraint,
and the actual SCK OBUF net rather than an empty pad-side constraint.
The MISO return is directly wired through BSCAN and covered by its
input net constraint. The version return is a direct register-bit
alias; there is no separately accepted external TDO setup/hold
measurement or standalone version-output net constraint. Do not
claim that internal PERIOD analysis proves JTAG primitive timing,
asynchronous control recovery/removal, external PCB delays, or the
maximum operational rate. Initial physical qualification remains
at 750 kHz; validate additional operating frequencies separately.

The two exact-source licensed jobs 1796631076459600016 and
1796631198268967329 (stage digest
028818c34f140d0498fdcf3abee7c8bc15ba5780552cc9a3ad24634f4eb8d7f0)
produced identical 4,220,212-byte configuration payloads, SHA-256
c129dd5571312478dd092a422420bec607c9b627cdf4ae342329212b40109e34.
The complete .bit files differ in their build-time metadata.
Both TRACE and BitGen reports differ only in timestamp.
TRACE: 1028 paths, 13 nets, 556 connections, all constraints met,
zero setup/hold/component switching limit errors; worst output-path
slack 2.934 ns. Both BSCAN clock domains have nonzero coverage.
Actual pin report confirms T5/Y21/AB20/AA20 LVCMOS33, four bonded
IOBs, 2.5 V VCCAUX, and actual BitGen report confirms Pullnone,
JtagClk, zero DRC errors/warnings. No assertion is made about
unmeasured physical WP/HOLD wiring or external setup/hold.
MAP: 82 registers, 116 LUTs, 36 slices, 2 BSCANs. PAR fully routed.
The retained license-subscription notices do not change the actual
successful licensed build verdict.

After verified retrieval into ignored build storage, use the
native package naming convention, without installing anything:

```sh
out=build/pano-openfpgaloader
cp "$out/ise-1796631076459600016/design.bit.gz" \
  "$out/spiOverJtag_pano_g2_rev_b.bit.gz"
sha256sum "$out/spiOverJtag_pano_g2_rev_b.bit.gz"
```

For this exact artifact, the compressed SHA-256 is
24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41;
decompressed 4,220,305-byte file SHA-256 is
526eb75aae7a9db88affc7dae296572f3a82aa8aead1f293c98bc796c9d10460.
The maintained offline resolver/BitParser regression above accepts
an optional second directory argument containing this board-named
artifact (use a separate empty fixture directory for the first
argument). It verifies the actual target header, payload length
and native resolver without constructing a JTAG transport.
Do not commit generated bitstreams or use unverified alternate artifacts.

## Host frame-boundary correction before Gate E

Native v2 uses a 13-bit total byte count, including the opcode. The
short header represents 1–31 bytes; 32–8191 require two header bytes.
The actual Xilinx encoder now calls the tested production header
generator, rejects payloads over 8190 bytes before JTAG, and resets
version state on each bridge check. The named Pano board fails
preparation if its reported bridge version is not 2.0. The generic
SPI read path uses the transport's reported maximum payload and
subtracts the three- or four-byte address before chunking; the
default for other transports is unchanged. V2 maxima are 8187 and
8186 read-data bytes respectively. Native Xilinx's existing default
dump burst remains 256 bytes. Dump file write/close errors now
return failure rather than false success. The header regression
exhaustively checks every representable frame count, rejects
overflow and verifies the actual vendor artifact; the ASan/UBSan
mock flash suite verifies multi-frame read data and addresses,
16 MiB crossing, insufficient transport limits and transfer
failure. No physical transport is exercised by those tests. The
published RTL and qualified bridge payload are unchanged.

## Gate E physical admission and startup correction

The owner authorized Gate E volatile configuration, bridge version,
JEDEC/status and flash readback, with normal boot restoration. Persistent
erase/program/protection writes are explicitly outside this scope.
The named development profile permits only FPGA detection, flash
identification (`--detect -f --skip-reset`), bounded primary flash
dump with `--skip-reset`, and separate normal boot reset. All
non-detect operations require 750 kHz, one XC6SLX150 target, and
the specified package; arbitrary bridge overrides, alternate protocol
modes and invalid ranges are rejected. During E the Xilinx Pano
transport admits only RDID 9F, RDSR 05 and READ 03. This temporary
engineering boundary is not security enforcement for arbitrary tools.
The exact artifact directory is set through the existing
OPENFPGALOADER_SOJ_DIR convention; verify its hash before loading.
Only use `--skip-load-bridge` after a verified volatile load;
USER4 is rechecked on every flash operation. No automatic reset
is allowed on read failure; review evidence before restoration.

INIT_B polling uses a monotonic five-second deadline, the final
configuration burst exits SHIFT_DR explicitly, and Pano SRAM load
requires INIT, DONE, and the expected IR capture bits. USER4 must
return exact ASCII 02.00, and the bridge header must identify
6slx150fgg484. The Pano flash probe rejects an unexpected JEDEC before
generic reset/wake commands and refuses unexpected WIP/WEL status.
JTAG transport errors now propagate; the Xilinx USB backend discards
and latches uncertain transfers rather than replaying them during
cleanup. CLI identification/dump/reset errors return nonzero.
The normal boot restoration checks INIT/DONE/IR within ten seconds
after the existing JPROGRAM startup sequence; this is configuration
evidence, not proof of application/network health.

The existing loopback XVC fixture now exercises synthetic
configuration startup and read-only transactions, including wrong
target, missing INIT/DONE, wrong USER4, wrong JEDEC, WIP/WEL, truncated
transport reply, range/mutation rejection and restoration. The
synthetic parser payload is never used on hardware. XVC client
binary-reply bounds/short-read propagation were corrected to make
the fixture trustworthy; this is not Gate G server or lifecycle
qualification. Run the maintained CLI, flash geometry and source
registry tests as above. The new native bitstream identity is
unchanged.

For physical qualification use the same private, exclusively attached
test unit, verify both original 16 MiB backup hashes and the historical
xc3sprog bridge and recovery runtime. Keep exact commands and logs in
ignored build storage. First detect at 750 kHz, then perform the
approved volatile-load identification and repeated JTAG/USER4 checks.
Verify bounded reads at initial, nonzero, page/sector crossing and
final addresses; compare every byte against both acquisitions.
Acquire the entire 16 MiB independently, compare both originals,
and restore normal boot only when safe. Stop on mismatch, uncertain
transfer, or unexpected physical behavior. No persistent mutation,
deployment, release or upstream submission is authorized.
Independent Codex revalidation remains mandatory.

### Gate E2 configuration diagnostics

Spartan-6 USER4 is instruction 0x1b (UG380 Table 10-2), not the
generic 0x23. The family-specific STAT reader uses the 16-bit
configuration packet format (UG380 Table 6-5) and permits only STAT
under the temporary Gate E read-only guard. It does not authorize
configuration register writes. The XPCU A6 framing correction uses a
direct wire count and an inert pad at multiples of four, based on
the external-transfer protocol description in xc3sprog ioxpc.cpp.
The new fake FX2 regression compiles the actual backend without
linking a USB transport; 38 read/write boundary cases and failure
no-replay are checked:

```sh
p=third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/src
b=boards/pano_g2_rev_b/spi_bridge
out=build/pano-openfpgaloader
mkdir -p "$out/gate-e"
g++ -std=c++17 -O2 -Wall -Wextra -I"$p" $(pkg-config --cflags libusb-1.0) \
    -DISE_DIR='""' -DVIVADO_DIR='""' "$b/test_xpcu_framing.cpp" \
    "$p/xilinxPlatformCableUSB.cpp" "$p/display.cpp" -o "$out/gate-e/test-xpcu-framing"
"$out/gate-e/test-xpcu-framing"
```

These are source-level corrections, not evidence of configuration
success. Both native load attempts ended INIT=1, DONE=0, followed by
STAT 0x0305 (CRC_ERROR). The same exact bitstream also failed under
the previously used xc3sprog, followed by STAT 0x0301 (CRC_ERROR).
The historical bridge then also failed to configure through xc3sprog;
the normal-boot JTAG restoration timed out. JTAG remained responsive
and identified the LX150. No persistent flash commands were issued.
Both preserved 16 MiB backup files and the historical bridge retain
their original hashes. The owner power-cycled the Pano; the fresh baseline then reported
DONE=1 and CRC_ERROR=0. The historical recovery procedure read 64 KiB
identically to both original backups. Two native loads of the same
qualified artifact at 750 kHz subsequently succeeded (IR 0x35,
USER4 02.00, JEDEC 202018, RDSR 00), including an intervening fresh
process reopen. E2 is preliminarily accepted for this unit; the
original CRC failure cause remains unisolated. No persistent writes.
E3 and E4 subsequently passed: seven bounded reads and the full
16 MiB acquisition (sixteen 1 MiB chunks) matched both preserved
legacy images byte-for-byte, including all 64 sectors. Native normal
boot restoration passed; fresh STAT 0x2000 confirmed DONE and no CRC
error. Gate E is preliminarily accepted at 750 kHz on this unit.
Persistent mutation requires separate Gate F authority and a verified
sector map. See the chronological engineering evidence ledger.


## Gate F mutation admission — exact current unit

The three separately acquired 16 MiB images (two legacy, one native) are byte-identical
(SHA-256 1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4).
Do not use the historical stock reference layout for this unit.

The exact boot payload identifies the installed application as
[panog2_opl3](https://github.com/skiphansen/panog2_opl3/tree/0d1f7bdf714206662dae2c859c07416f34899ac6).
The public `prebuilt/pano-g2.bit` blob
8a078b87f3d9a5ceea05dfc7e84a7065d1198135 has the same
2,753,486-byte payload as flash offset zero (SHA-256
3cd48638222a2ab27a76e1fcb8210c4633fce4f30fab9c9ddc73ed74f99ac5cd).
Header target 6slx150fgg484, 2020/01/26 14:49:07. Offline
Spartan-6 configuration packet walk (UG380, Tables 5-24–30;
Type-2 FDRI auto-CRC words included) found the sync at 0x10,
GENERAL1–4 initialized to zero, DESYNC ending at exclusive
0x2a03b2 and final non-FF byte at 0x2a03cd. The complete
configuration, including its embedded firmware, matches the
published image rather than a guessed allocation.

The matched application revision's
[`fpga/Makefile`](https://github.com/skiphansen/panog2_opl3/blob/0d1f7bdf714206662dae2c859c07416f34899ac6/fpga/Makefile),
[`fw/imfplay_port/Makefile`](https://github.com/skiphansen/panog2_opl3/blob/0d1f7bdf714206662dae2c859c07416f34899ac6/fw/imfplay_port/Makefile)
and [Rev B singleton SPIFFS configuration](https://github.com/skiphansen/panog2_opl3/blob/0d1f7bdf714206662dae2c859c07416f34899ac6/fw/include/spiffs_config_g2.h)
agree on filesystem base 0x8a0000 and length 0x760000.
The entire installed filesystem has the exact Git blob identity
eaec16467456fa0651d316a444245e4b62cf6ed1 of
`prebuilt/dro_test_spiffs.img`. Its firmware reads JEDEC and
plays files from that mounted filesystem. The pinned pano_blocks
submodule 4beb16150ef3e2096a16db72c8f9425dbe3cf55c
[`spiffs_drv.c`](https://github.com/skiphansen/pano_blocks/blob/4beb16150ef3e2096a16db72c8f9425dbe3cf55c/fw/common/spiffs_drv.c)
implements read access; write and erase callbacks refuse mutation.
The application's 128 KiB logical filesystem block size is NOT
the physical M25P128 erase geometry.

| Current-unit region (inclusive) | Evidence / disposition |
| --- | --- |
| 0x000000–0x2a03cd | Exact compressed boot payload, preserve |
| 0x2a03ce–0x2bffff | Erased remainder of final boot sector, preserve |
| 0x2c0000–0x4bffff | Eight all-FF 256 KiB sectors, proposed test extent below only |
| 0x4c0000–0x89ffff | Other preserved nonempty data, no inferred ownership or permission |
| 0x8a0000–0xffffff | Exact OPL3 filesystem, preserve |

The middle nonempty region contains repeated data (15 complete
sectors starting 0x4c0000 are byte-identical to those starting
0x880000); do not delete it or infer its purpose. The historical
stock factory region is within the current application's filesystem;
do not assume factory identity is absent or reconstruct identity
from a different device. Preserve all bytes outside the selected
test sector, including any unknown metadata and old identity data.

**Owner-approved single erase unit: 0x3c0000–0x3fffff
inclusive (262144 bytes).** The matching boot image and fixed
filesystem allocation exclude this sector; all bytes are FF.
Its two immediate neighboring sectors 0x380000–0x3bffff and
0x400000–0x43ffff are also entirely FF. Original sector and both
guard-sector files have been saved privately from the three
verified images, SHA-256
3b874d3ba46c638fc3094f8e92fb744ca974893873f8885f54e23760f9b6311b.
The eight erased sectors are not blanket write authority. The
historical recovery executable and bridge have been rehashed;
Gate E demonstrated their actual independent read access, native
full acquisition and normal configuration restoration. Persistent
restoration remains to be demonstrated.

The owner explicitly approved this single-sector physical campaign.
At the time of that campaign, the temporary CLI guard checks raw .bin file extent and mandatory
--verify/--skip-reset, with 750 kHz and prior target/bridge/JEDEC
checks. The actual parsed binary length is rechecked in program_spi.
Only while that contiguous write executes, the transport permits
WREN, D8 at exactly 0x3c0000, and bounded 24-bit PP within one page
and the authorized sector. All other mutation commands, sparse/MCS,
chip erase, protection writes, and alternate input modes are refused.
The native erase_bounds rounds within the one 256 KiB unit. Each
admitted D8 address is logged before submission, not claimed as a
physical signal capture. The scope is reset even on exception.
The guard is temporary engineering admission, not security enforcement.

Use normal raw binary write + verify, which invokes
FlashInterface::write, SPIFlash::erase_and_prog and verify.
The M25P128 production descriptor selects D8, one 256 KiB erase
unit and 256-byte page boundaries; status polling checks WEL/WIP.
Do not use an MCS record path (that path may request bulk erase).
To make the erase test observable on this already-erased sector,
first seed a known marker in every page, including the sector
ends, within the same specifically approved extent. Read the
whole sector and compare guards before proceeding. Then use
the same native write path with an FF payload: page program
cannot turn a previously cleared bit back to one, so clearing
all markers to FF requires an erase. Verify the entire sector
and guards, not only the one-byte payload. F2 uses the existing
combined erase/program operation, not a claim of an isolated
erase-only CLI. F3 exercises partial, full, multiple and crossing
pages at nonzero offsets and the final sector byte; each
ordinary native write erases the sector first, so compare the
complete expected sector each time. F4 restores the original
all-FF contents and repeats the full independent acquisition,
requiring exact equality with all originals and normal boot
restoration. Read-only checks can establish preservation of
neighbor contents; erasing a previously all-FF neighbor would
not change its bytes. Do not claim detection of such a redundant
erase from FF readback alone; record actual emitted erase address
and the hardware-extent limitation, and seek separate authority
if additional non-FF guard tests are required. Stop on unexpected
identity/status, failure, or any discrepancy outside the authorized
extent. No broad recovery writes without further authority.

The maintained sanitizer-backed flash regression now exercises
the exact native contiguous write/verify path against a stateful
M25P128 NOR model with a full synthetic 16 MiB array, selected
sector seed/erase/program/restore, non-FF simulated guard data,
page boundary and final-byte checks, and a device that clears
status but ignores programming. Native verify rejects the latter.
This models the specified NOR behavior and validates host command
generation, not physical erase geometry, signal integrity or the
temporary qualification guard. The production predicate regression
checks all 256 opcodes and boundary conditions; loopback TAP tests
exercise actual native scoped write, page split, verify failure and
invalid file/extent rejection. The full native build and 27 CLI/TAP
methods passed. The fresh physical preflight loaded the exact D5
bridge, USER4 02.00, JEDEC 202018, RDSR 00; live boot prefix, all
three sectors, filesystem prefix and last 64 KiB matched originals.
F1 admission is satisfied. F2–F4 physical results are separate.
Independent Codex revalidation remains mandatory.


### Gate F verified results and closure

The owner-approved campaign completed seven native contiguous writes,
each using the same 750 kHz cable/bridge and exactly one logged D8 at
0x3c0000. F2 seeded 1025 non-FF bytes across all 1024 pages and then
restored every byte to FF. F3 qualified 29 bytes at 0x3c0011, 256 at
0x3c0100, 513 crossing pages at 0x3c01f0, and one at 0x3fffff.
Before and after every operation, a separate 768 KiB acquisition of
the selected sector and both guards matched expected data, and
USER4/JEDEC/status remained 02.00/202018/00.
F4 restored the selected sector, then independently acquired and
compared all 16 MiB and all 64 sectors with all three original
acquisitions. The four full images share SHA-256
1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4.
Normal native boot reset and a separate STAT 0x2000 check passed.
No claim of application audio/network health or detection of
redundant erase of already-FF neighboring sectors is made.

F5 uses the maintained offline fixtures rather than risking a physical
disconnect during erase/program. The 30 CLI/TAP methods include
short-reply faults after D8, first PP and verification READ, nonzero
exit and independent read-only reopening of the modeled persistent
state (no replay), actual production page-program deadline and
full-device protection rejection before WREN. The fake FX2 backend
tests five control/negative/short bulk transfer faults, verifies that
uncertain sessions remain latched and never replay, and demonstrates
a fresh synthetic backend instance can transfer successfully.
The ASan/UBSan geometry/stateful NOR regression covers unsupported
erase operations, invalid ranges, injected status/read/erase/program
failures, busy/ignored commands, verify mismatch, reversible modeled
BP changes and SRWD preservation. Physical protection bits were not
changed; actual pre/post status was always zero. This is offline
failure/protection qualification, not physical disconnect or
power-loss testing. The physically qualified binary and bridge are
unchanged by the F5 test-only changes.

Gate F preliminary acceptance is limited to the exact unit,
authorized sector and 750 kHz. The campaign is complete; the target
is restored and no further physical mutation is inferred.
The temporary sector guard remains until a subsequent explicitly
reviewed integration/qualification change. Independent Codex review
is required, with the observable erase-extent limitation retained.


## Gate G1 supported cable lifecycle — unchanged working implementation

Use the existing stock cable firmware initialization procedure in
[operations](../../../docs/GETTING_STARTED.md#modern-container-jtag-source-and-owner-local-qualification).
The owner expressly directs preservation of the working cold-start mechanism.
Cold cable identity is 03fd:000d; stock fxload with the original privately
provided ISE 14.7 xusb_emb.hex initializes FX2 RAM, after which the same
cable reenumerates as 03fd:0008. Resolve the current device node and
identity before initialization; do not reload an already warm cable or
automatically replay firmware writes. Existing owner-local evidence and
USB forwarding qualification establish cold enumeration, firmware
transfer, same-port reenumeration and disconnect/reconnect at the USB
transport layer. A fresh loader process, not a same-process reopen, is
the supported operating workflow. For previously authorized detect-only
use on the warm cable, the established command is:

```sh
cd /repo
build/pano-openfpgaloader/native-build/openFPGALoader \
  -b pano_g2_rev_b --cable xilinxPlatformCableUsb --pid 0x000d \
  --probe-firmware /run/panolab-usb/xusb_emb.hex --freq 750000 --detect -v
```

The cold PID selector is intentional even when the cable is warm. The
native board listing and repeated fresh-process physical scans are
already established by C3 and E/F; C3 logs are byte-identical
(`765d59fe6fef70397586930547640a5b204479ca0a4b38bd2c9919c8b26d5aaf`).
The original preliminary cold invocation logged completed firmware
transfer followed by `FX2: fail to open device` and
`JTAG init failed with: lowlevel init failed`; the next fresh process
reported the connected cable, 750 kHz and the LX150. This is a
known same-process limitation, not a failure of the separate
initialization workflow. Section 6.2 of the parent objective explicitly
permits a documented reliable stock initialization procedure rather
than blocking otherwise valid board support on this unrelated issue.

Owner-directed G1 restoration: all speculative unpublished cable changes
were withdrawn, and the restored exact Gate F native executable was
rebuilt and reverified at SHA-256
`9e9168e7923184bd7cdb2ddcc3f5c2cfefd490bd10365f4ca6163303409b7ff0`.
The bridge gzip remains
`24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41`.
Both original 16 MiB acquisitions still match the recorded full-chip
hash. The maintained native CLI/TAP regression was rerun against the
restored binary: 30/30 passed, including error reporting, failed
transport, startup checks and negative input handling. A passive USB
identity check observed 03fd:0008. No new hardware transaction, cold
start experiment, cable driver change, physical reconnection or
persistent mutation was performed in this review.

G1 evidence is composite: physical cold and hotplug observations
predate the current native binary, native repeated fresh-process
communication is physically established, and offline failure handling
is separately verified. A fresh end-to-end physical disconnect/reconnect
test with this exact executable was not performed. Same-process automatic
firmware reopen is not qualified and is not a required feature of the
supported separate-initialization workflow. The owner has frozen the
working cold-start path; do not reopen it merely for convenience.
G1 preliminary operational acceptance is limited to this documented
workflow, subject to independent Codex audit. No acceptance of other
cable types or unsupported same-process operation is inferred. G2
requires a separately authorized known board-compatible application
SRAM qualification. At G1 closure, the Gate F guard rejected SRAM
application inputs; the scoped G2 admission and verification are recorded
below. Physical programming still requires specific admission.


## Gate G2 native application SRAM configuration

Owner authorization covers the exact known existing OPL3 application,
repeated volatile configuration, associated JTAG verification and normal
flash boot restoration only. No persistent flash modification or cold-start
change is authorized. The public artifact
[prebuilt/pano-g2.bit at the pinned application revision](https://github.com/skiphansen/panog2_opl3/blob/0d1f7bdf714206662dae2c859c07416f34899ac6/prebuilt/pano-g2.bit)
has Git blob 8a078b87f3d9a5ceea05dfc7e84a7065d1198135, size 2753584,
SHA-256 `876d04317c63280b4b8e90ef2e56bd610370a12c909297ef392121ace940e8db`.
Its 2753486-byte configuration payload (SHA-256
`3cd48638222a2ab27a76e1fcb8210c4633fce4f30fab9c9ddc73ed74f99ac5cd`)
matches both original backup prefixes byte-for-byte. Header target
6slx150fgg484, date 2020/01/26 14:49:07. See Gate F for the matched
read-only application filesystem implementation. The public .bit file
was acquired into ignored build storage and independently checked; no
private flash bytes or generated artifact are committed.

The temporary native development admission now accepts normal positional
.bit and explicit --write-sram operations at 750 kHz, with a bounded
nonempty regular file, no flash offset or flash-specific options, and
existing profile/target checks. The parsed application .bit target
header and positive payload length are checked before the configuration
sequence. The existing native SRAM path is reused unchanged, including
its INIT/DONE/IR completion checks. The engineering guard is not a
security boundary or proof of electrical compatibility; exact artifact
verification and separately scoped physical authority remain mandatory.
The Gate F SPI guard, cable backend, bridge and reset path are unchanged.

Using the normal board profile and the existing warm Xilinx cable
procedure above, verify the exact candidate binary and application hash
before issuing the authorized command (substitute only the verified
private artifact path):

```sh
build/pano-openfpgaloader/native-build/openFPGALoader -b pano_g2_rev_b \
  --cable xilinxPlatformCableUsb --pid 0x000d \
  --probe-firmware /run/panolab-usb/xusb_emb.hex --freq 750000 -v \
  build/pano-openfpgaloader/gate-g/pano-g2-opl3-known.bit
```

Repeat with --write-sram, and independently run --detect and
--read-register STAT after each load. Restore the original flash boot
using the established --reset path, then check identity and settled
STAT. Do not retry an uncertain physical configuration or change the
cable firmware lifecycle.

**Actual qualification, 2026-12-07 UTC:** the candidate native binary
SHA-256 is
`01c2fa8703dc88ebbb23abfebed5942488899030ff6fe0b17070b3fd919e0fff`.
The native build passed (56 translation units, 32 feature definitions);
32/32 CLI/TAP regression methods passed, including new implicit and
explicit synthetic application loads with exact emitted configuration
bits and no SPI commands, and malformed/empty/wrong-part input rejected
without entering configuration. Registry 9/9, snapshot integrity 7/7
and documentation 8/8 passed.

On the authorized test unit, both fresh-process physical SRAM loads
exited zero (45.46 s and 45.36 s), IR 0x35 (INIT=1, DONE=1).
Each independent fresh-process detect returned the LX150 and each
STAT was 0x373c (DONE, INIT_B, GWE, GTS_CFG_B, GHIGH_B set; ID_ERROR,
CRC_ERROR and DEC_ERROR clear). The authorized normal boot reset
exited zero and reported its INIT/DONE/IR check passed, with continued
JTAG access. Immediate STAT 0x2000 transitioned to the same healthy
settled 0x373c; the initial preflight had expected the earlier immediate
0x2000 value, but the actual settled baseline was already healthy
0x373c. These are time-dependent configuration status observations,
not a requirement for one exact immediate raw status value. Both
original backup hashes remained unchanged; no persistent flash command
was issued in the campaign. A new complete physical flash readback
was not performed, and backup hash verification is not a live
readback claim.

The physical native SRAM programming, repeated configuration and
FPGA startup checks passed; the target was returned to its original
flash boot. The pinned application README identifies audible music
and serial playback output as the application-level observables.
The existing development container exposes neither a serial interface
nor a sound-device interface; actual playback was not directly observable by the agent. The owner
subsequently confirmed firsthand on 2026-12-07 that music was playing,
stopped during the reload, and resumed after configuration. This is the
physical application-level startup observation, distinct from the measured
FPGA configuration status. G2 is preliminarily accepted under the approved
fallback; no repeat programming or serial capture is required. Preserve the verified programming milestone
and private logs under build/pano-openfpgaloader/gate-g/. No Codex
job was invoked per owner direction; the existing eventual independent
audit obligation remains.


## Gate G3 flash boot, reset and recovery

G3 uses the already completed physical E2–E4, F4 and G2 evidence,
rather than repeat invasive operations on the same qualified unit.
E2 demonstrated application-independent cable access during failed
configuration, owner power-cycle recovery, independent historical
xc3sprog readback, and subsequent successful native bridge loads.
E4 demonstrated full native readback and return from bridge to
normal flash boot. F4 restored the modified sector and verified the
complete original 16 MiB against all preserved acquisitions.
G2 demonstrated return from the exact known application SRAM image
to flash boot, continued JTAG and healthy settled configuration status.
The owner also directly observed successful application playback
during the G2 campaign. The G2 native binary retained the established
reset, bridge, cable and flash paths, and the native TAP regression
including normal boot restoration and transport-fault recovery passed
32/32. The original CRC failure cause remains unisolated; owner-local
power-cycle recovery is retained if native reset cannot complete.
No additional physical mutation or redundant full read is required:
the authorized G2 campaign issued no persistent flash commands.
This is composite qualification, not a claim of a new full-chip
readback after G2 or physical recovery from every possible fault.
G3 is preliminarily accepted, subject to eventual independent audit.


## Gate G4 applicable FPGA diagnostics

Capability classification for the actual XC6SLX150 native Pano profile,
based on published physical results, maintained loopback TAP regression
and source review of main.cpp and xilinx.cpp:

| Operation | Classification | Evidence and limit |
| --- | --- | --- |
| FPGA IDCODE and chain enumeration | Physically verified; simulated | Single LX150, normalized 0x0401d093, six-bit IR; other chain/version cases covered offline. |
| Configuration completion | Physically verified; simulated | Native bridge and application IR capture INIT/DONE; startup deadlines and missing-DONE rejection. |
| Configuration status | Physically verified; simulated | Spartan-6 16-bit STAT path, actual healthy settled 0x373c, previous CRC-error observation; exact packet and flag decoding tested offline. |
| Boot status | Physically verified; simulated | Reset INIT/DONE check, settled STAT and owner-observed application playback. |
| Device DNA via --read-dna | Unsupported by the current native interface; source-reviewed | The existing fuse-DNA path admits selected 7-series-style families, not Spartan-6. This does not assert that Spartan-6 lacks Device DNA. |
| XADC via --read-xadc | Not applicable to this native Spartan-6 profile; source-reviewed | The upstream implementation uses later-family XADC instructions, not a Spartan-6 monitor interface. |
| Other configuration registers, including BOOTSTS/COR0 | Unsupported by this native Spartan-6 implementation; source-reviewed | The family-specific register reader admits STAT only. Do not substitute later-family packet encodings. |

Offline CLI negative checks rejected --read-dna, --read-xadc,
--read-register BOOTSTS and --read-register COR0 before cable creation;
all four exited nonzero. Existing physical and synthetic evidence is
reused without further device transactions or speculative diagnostic
features. This is complete capability classification for the current
profile, not a claim of support for every silicon feature.
G4 is preliminarily accepted subject to the eventual independent audit.


## Gate G5 native XVC client/server

The existing upstream XVC server lacked the XPCU backend and the XPCU
backend lacked the simultaneous TMS/TDI/TDO vector primitive. The
implementation now connects those existing owners, using the established
A6 packing, inert padding and TDO decoding, without modifying cable
initialization, direct shift routines, bridge, or flash programming.
Native XVC vector negotiation follows the
[XVC 1.0 protocol](https://github.com/Xilinx/XilinxVirtualCable/blob/master/README.md):
the advertised maximum is a bit count; the client bounds its byte
buffers accordingly, handles fragmented getinfo replies and reads the
returned clock period. The XPCU server admits 8192-bit vectors and
750 kHz, accepts only loopback binding for this qualification, permits
one client at a time, forwards each requested XPCU clock, rejects
malformed/oversized frames and terminates on backend failure without
replaying a transfer. Client disconnect and incomplete-frame timeout
allow a new connection; backend failure requires a fresh server.
The XVC server reports bind failure and joins its worker on shutdown.
The raw XVC service is not an authorization boundary: keep it temporary,
exclusive and local. No public listener or permanent service is approved.

After the normal native build, the maintained test_native_detect.py
suite links a temporary test-only executable using the same compiled
native objects except the FX2 object, which is replaced by the
maintained test_xpcu_framing.cpp synthetic fixture. The production
executable is not replaced; the test build uses ignored output storage
and is removed on fixture teardown. The fixture provides independent
mixed-vector and IDCODE-only models; it does not model physical USB,
FPGA configuration, or persistent flash. Six native server tests
cover actual client/server negotiation, vector transfers, synthetic
IDCODE detection twice, exclusive client access, reconnect, truncated
and timed-out input, invalid clocks/lengths, bind errors, loopback
restriction, shutdown, and terminal backend failure. Existing native
CLI/TAP regression continues to cover the direct programming protocol
and flash protections. The separate maintained XPCU framing test
checks 38 direct cases, seven mixed-vector cases and ten injected
fault/no-replay cases. The latter tests real driver packing/decoding
with synthetic USB responses, not a physical cable.

**Verified software checkpoint, 2026-12-07 UTC:** native build and
source closure passed (56 translation units, 32 feature definitions),
native binary SHA-256
`470c84167c0daf55606513a2a4c4109d60e18b1c1130f0413a052fd451607edd`.
38/38 native CLI/TAP/server methods, all 55 framing/fault cases,
registry 9/9, snapshot integrity 7/7, documentation 8/8 passed.
The verified original bridge, OPL3 bitstream and both original full
flash backup hashes were rechecked. The source remains in the
canonical tracked snapshot and BSP; generated artifacts are ignored.
No physical operation was performed during this software qualification.

Physical G5 was subsequently authorized for temporary loopback XVC
operation on the existing warm cable and test unit.
The normal server command uses the verified binary, board profile,
explicit xilinxPlatformCableUsb cable, existing probe-firmware/PID
arguments, 750000 Hz, --xvc --ip 127.0.0.1 and a bounded temporary port.
Keep stdin open for the session and stop by newline; verify termination
and the released cable. Use fresh native xvc-client processes with
the board profile, 750000 Hz, matching loopback address and port.
Verify identity and reconnect, and exclusive USB interface ownership
before dependent physical G6 programming; never issue simultaneous
physical JTAG operations. G6 requires separately admitted exact
application/bridge artifacts, read-only flash verification and normal
boot restoration. No persistent flash write or cold-start change
is needed. The software milestone alone did not establish physical ownership or
remote programming; the subsequent physical results follow.

**Physical G5 qualification, 2026-12-07 UTC:** owner-authorized temporary loopback server, exact published candidate SHA-256 above, existing warm XPCU cable. getinfo v1.0/8192 bits and settck 1333 ns request/1334 ns response verified; second TCP client rejected, competing direct cable open rejected by exclusive USB interface claim before JTAG initialization. Two successive fresh native XVC client processes detected XC6SLX150, raw IDCODE 0x3401d093, normalized 0x0401d093, six-bit IR; separate XVC STAT 0x373c matched the direct baseline. Server exited zero on stdin newline, listener closed, direct detection recovered. No persistent operation or cold-start change. G5 preliminarily accepted; independent audit remains pending. G6 authorized for exact OPL3/bridge volatile loads, read-only flash verification and normal boot restoration only.


## Gate G6 native remote programming — partial physical verification, bridge recovery required

The owner explicitly authorized G5–G7 temporary loopback XVC,
exclusive ownership checks, exact OPL3 SRAM and bridge loading,
read-only flash verification, connection recovery and normal boot
restoration. No persistent flash change, cold-start change or public
listener is permitted. No Codex invocation is permitted at present.

On the unchanged candidate binary (SHA-256
`470c84167c0daf55606513a2a4c4109d60e18b1c1130f0413a052fd451607edd`),
the exact previously verified OPL3 bitstream was loaded via the native
XVC client/server at physical 750 kHz. It completed in 60.04 s,
IR 0x35 (INIT=1, DONE=1), fresh XVC detect and STAT 0x373c passed.
XVC normal boot reset passed; immediate post-reset STAT 0x2000
had DONE=1 and no ID/CRC/DEC errors. The server exited zero and
released the listener. This verifies remote volatile configuration,
not a new audible playback observation.

The initial bridge harness invocation used a write-only log descriptor
with pread and stopped before the first client command. Its server
exited zero; no configuration or SPI command was sent. The corrected
harness verified the preflight STAT 0x373c, then used the normal
automatic board-specific bridge selection and exact qualified D5
artifact. The physical bridge load failed after 92.19 s: IR 0x11,
INIT=1, DONE=0. The server exited zero. No USER4/JEDEC/read or
persistent flash command was reached. Independent direct detection
and normal boot restoration succeeded. A single controlled direct
load of the same bridge, after verifying settled STAT 0x373c,
reproduced the same IR 0x11 failure in 69.36 s, and the immediate
STAT was 0x0305 (CRC_ERROR=1). Normal direct reset subsequently
passed. Final settled STAT 0x373c confirms configured startup flags
and no ID/CRC/DEC errors; no loader/server remains active.

The current binary's entire 4220212-byte bridge payload was also
checked through a synthetic loopback receiver using the maintained
independent TAP fixture: all 4201 XVC configuration vectors matched
the exact expected bit-reversed payload, SHA-256
`568f32fac3afe9a34de62104d81dbef0bbc391d1e7ce07adc5d08be7f2f3e53e`,
with modeled USER4/JEDEC/status completion. This is offline client
vector evidence, not proof of physical bridge operation. Both
original 16 MiB backup files retain the exact recorded hashes.

The same IR/CRC failure occurred in Gate E on both native and legacy
direct-cable paths, and cleared after owner power-cycled the Pano;
the exact bridge then loaded and read successfully. The present
failure reproduces without XVC, so a remote-transport-specific cause
is not established. Root cause remains unisolated. Do not blindly
repeat configuration, change working cold-start handling, regenerate
the verified bridge or waive the physical readback requirement.
The smallest evidence-based recovery is one owner-local Pano power
cycle (leave the USB cable connected), then confirm settled direct
identity/status and make one bounded native XVC bridge attempt.
If it passes, complete authorized read-only comparison against the
original backups and restore flash boot; if it fails, stop dependent
qualification and isolate the actual cause. No new flash mutation.

G6 remains open for physical bridge and readback evidence; G7 and
dependent integration remain open. Preserve private G5/G6 logs and
existing recovery artifacts under ignored build storage. The G5
physical qualification and G6 remote SRAM milestone are verified;
eventual independent review remains pending.


### G6 owner-directed raw JTAG recovery investigation (2026-12-07 UTC)

The owner supersedes the proposed routine manual power-cycle recovery:
investigate a nonpersistent raw JTAG sequence on the existing cable and
FPGA before changing any production programming/reset routine. Previous
successful reset/boot evidence remains historical, not current status.
No new flash program/erase, CRC bypass, cold-start change, public listener
or Codex invocation is authorized.

Physical TAP access remains functional even when configuration fails.
At 750 kHz a raw BYPASS test transferred 8,388,608 pseudorandom bits in
22.97 s with zero comparison errors. This verifies that specific
physical shift path, not every configuration transfer. The original
4,220,212-byte bridge and 2,753,486-byte OPL3 payloads and production
binary remained unchanged. All raw experiments used the existing local,
exclusive XVC server, bypassing the native configuration routine.

| Raw experiment | Observed result |
| --- | --- |
| JSHUTDOWN, 256 RTI clocks | IR 0x35 -> 0x15; DONE drops, internal INIT remains high. Subsequent normal bridge load failed. |
| JPROGRAM held, then CFG_IN without BYPASS | Exact bridge failed, IR 0x11 and STAT 0x0301. |
| CFG_IN RCRC and DESYNC | STAT 0x0305 remained; clearing the CRC accumulator alone did not recover configuration. |
| JSHUTDOWN, 256 clocks, CFG_IN, exact bridge, JSTART | IR 0x11; no verified startup. |
| Same sequence with exact previously successful OPL3 | Failed too; STAT 0x8305 (SWWD strikeout and CRC_ERROR). |
| ISC_ENABLE, JPROGRAM, ISC_NOOP polling, ISC_DISABLE | IR 0x11, 0x19, 0x09, 0x19 captured internal INIT low/high transition; subsequent STAT 0x0305, strikeout indication no longer set, CRC_ERROR remains. |
| Historical Spartan-6 IPROG command sequence | Pre/post STAT 0x0305, no verified normal boot. |
| Full ISC flow with verified INIT low/high, exact bridge, JSTART, ISC_DISABLE | IR 0x19, no DONE; later STAT samples 0x0301, 0x2000, 0x0000, not stable healthy 0x373c. |
| Exact bridge header through byte 157 (before WCFG/frame data) following measured INIT transition | COR1 read returned 0xBEEF rather than 0x3d02; COR2 0xBEEF rather than 0x09ee; STAT 0x1304. No configuration frames sent in this test. Native XVC reset timed out. |

The physical IDCODE remained correct (0x3401d093). BOOTSTS and several
other experimental configuration-register reads returned 0xBEEF; this
value is not validated and is not evidence of a specific strike count.
One raw diagnostic connection was closed after idle timeout, so its
post-reset sample was not obtained. A preflight check was corrected to
evaluate required flags rather than exact unrelated STAT bits. These
are diagnostic limitations, not successful recovery results.

UG380 v2.10 tables 5-30, 5-35, 6-5 and 10-4 distinguish configuration
packets, status and JTAG state transitions. Its MultiBoot discussion
states that IPROG does not clear the dedicated reconfiguration state
or strike count, and identifies PROGRAM_B or power cycling for that
hard reset. The accessible six-pin JTAG connector does not expose an
independent PROGRAM_B line. This documents a possible hardware boundary,
not proof that strikeout is the root cause or JTAG recovery is impossible.

**Current state:** G6 recovery is blocked by configuration not reaching
verified DONE/startup; G7 remains open. The prior normal boot restoration
is superseded by the latest failed reset. TAP still responds; normal boot
is NOT verified. All temporary servers terminated; no persistent SPI
commands were sent. Original backup files retain their recorded hashes;
this does not substitute for a new live readback. No production source
change is justified by these experiments. Further work should discriminate
the configuration-packet path and compare a vendor-reference sequence
(e.g. iMPACT-generated SVF) before a new routine is adopted. Do not
repeat full unchanged bitstreams blindly or request routine owner power
cycling as the correction. Private logs remain in ignored gate-g output.


### Deferred configuration-recovery defect (owner decision, 2026-12-07 UTC)

Owner power-cycled the Pano G2 and explicitly deferred further root-cause
investigation. The unchanged native binary independently detected the
XC6SLX150 over the existing warm 03fd:0008 cable at 750 kHz. Initial
STAT 0x2000 was followed by settled STAT 0x373c (INIT/DONE/GWE asserted,
CRC/ID/DEC errors clear). Both original backup file hashes and the
qualified bridge and executable hashes were reverified. No flash write
or further configuration was performed for this confirmation.

Keep the recurring CRC/configuration recovery failure open as a known
defect; power cycling is a demonstrated recovery workaround, not a fix.
Preserve the raw diagnostic evidence and upstream comparison, including
the independent legacy programmer failure before the earlier power cycle.
Do not pursue speculative reset changes, raw diagnostic experiments or
core rollback in this qualification campaign. Resume ordinary authorized
G6 bridge/read-only verification and boot restoration from the restored
baseline; G6/G7 remain open until their actual acceptance criteria pass.
Do not infer successful JTAG-only recovery or waive any required test.


### G6 physical remote programming qualification — PASS (2026-12-07 UTC)

From owner-restored baseline 171fb608364ba6adfd7d1e5425cd162ef6da5d85,
the unchanged native binary 470c84167c0daf55606513a2a4c4109d60e18b1c1130f0413a052fd451607edd
and D5 bridge gzip 24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41
were reverified, as were both original full SPI backup hashes.
Warm USB 03fd:0008, direct LX150 detection and healthy STAT 0x373c passed.
Temporary loopback XVC at 750 kHz, fresh remote detection, automatic
board-specific bridge load (94.77 s, exit 0, IR 0x35 INIT/DONE asserted),
USER4 2.00, JEDEC 0x202018, M25P128 64 x 262144 bytes, RDSR 0x00 passed.
Four fresh native clients reused the loaded bridge, each rechecking
USER4 and JEDEC; read-only data matched both original backups exactly:

| Offset | Length (bytes) | Result |
| --- | ---: | --- |
| 0x000000 | 65536 | Exact |
| 0x3bff80 | 512 | Exact, crosses page and sector boundary |
| 0x8a0000 | 4096 | Exact |
| 0xfff000 | 4096 | Exact, ends at final flash byte |

74240 bytes total; this is bounded remote readback, not a new full-chip
acquisition. Direct E4/F4 already verified the complete 16 MiB.
Native XVC reset passed in 1.12 s. Server exited zero and listener closed;
fresh direct detection passed. Initial direct STAT 0x2000 subsequently
settled to healthy 0x373c, all startup flags asserted, CRC/ID/DEC/SWWD
clear. Both backup hashes remained unchanged. No new audible observation,
persistent command, cold-start change, public service or Codex invocation.
G6 preliminarily accepted using this result and the prior physical remote
OPL3 SRAM result. No additional destructive transport test is necessary.
The owner-deferred recurrent configuration CRC/JTAG-only recovery defect
remains open; no fix or guaranteed arbitrary-state recovery is claimed.
Private logs and sampled readbacks are in ignored gate-g output.


## Gate G7 complete applicable native regression — PASS (2026-12-07 UTC)

Reviewed the existing G1–G6 physical evidence and repeated the maintained
software regression from the clean published G6 checkpoint
9fe5453826198a95528e2e6eca15803c03929437. Normal build verified source
closure (56 translation units, 32 feature definitions); executable
SHA-256 470c84167c0daf55606513a2a4c4109d60e18b1c1130f0413a052fd451607edd
was identical to the exact G5/G6 physically exercised candidate.

| Maintained test | Result |
| --- | --- |
| Native CLI/TAP/XVC | 38/38 |
| Physical-cable driver framing model | 38 direct, 7 mixed, 10 fault/no-replay |
| Native bridge RTL simulation | 13 PASS observations |
| Bridge selection / actual BitParser / v2 framing / F1 scope | PASS |
| Flash geometry / stateful NOR model with ASan/UBSan | PASS |
| Source registry / snapshot integrity / documentation | 9/9, 7/7, 8/8 |

The deliberately injected errors in the framing, parser and NOR tests
were expected negative test cases. No physical mutation was performed by
this regression. The D5 licensed implementation and timing evidence
remain applicable to the unchanged exact bridge gzip
24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41.
The exact known OPL3 bitstream hash was also unchanged. Both original
16 MiB backups and the native E4/F4 full-chip readback files were
independently rehashed: all four have length 16777216 and SHA-256
1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4.
This verifies retained evidence, not a new live complete acquisition.

Integrated physical acceptance uses C3/E/F/G1–G6: named board and target
identification, warm cable and documented stock initialization,
application SRAM and bridge configuration, automatic bridge selection,
USER4 v2, flash identification/geometry, complete readback, authorized
single-sector erase/page programming/verify and complete restoration,
normal boot and recovery, applicable status and XVC detection,
exclusive ownership, remote volatile and bounded read-only operation.
Normal flash boot was verified by settled direct STAT 0x373c after G6;
all temporary servers and loaders are stopped. Do not repeat destructive
qualification solely to exercise another transport.

Known limitations: owner-frozen separate stock firmware initialization,
unresolved same-process cold reopen; intermittent configuration CRC
and unsuccessful JTAG-only recovery from that failure state, explicitly
deferred by owner (manual power cycle is a verified workaround, not a
fix); unsupported diagnostics per G4; no physical qualification of other
cables or board revisions; no remote persistent write authorized; no
new audible observation. G7 and Gate G are preliminarily accepted
under the owner-authorized fallback, with these known limitations and
the independent Codex audit still required. No final release,
installation, public contribution or PRP integration is implied.


## OFL-H-R1 final source reconciliation (2026-12-07 UTC)

From accepted G7 baseline 8d0dfaea2e759e17cd656150ea79f114b71e153f,
the historical two-entry pano-g2-profile.patch has been retired. Both
entries are present in canonical board.hpp and part.hpp; the native board
descriptor additionally selects the verified board-specific bridge.
The patch was not a build dependency. Its original bytes remain in Git
history. The only active implementation is the tracked openFPGALoader
snapshot; the original import and subsequent distinct modifications
remain reviewable in Git. The BSP owns the UCF, BitGen settings, vendor
staging, regression and operating evidence, not a duplicate wrapper.
The original Apache-2.0 license and separately licensed legacy
reference remain preserved. The BSP license copy is retained as the
local attribution notice, not another implementation. Legacy xc3sprog
is not linked into the native build. Historical ignored checkouts are
retained only as evidence/reference until unique recovery and provenance
material is inventoried; neither is an input to native compilation or
bridge staging. Do not infer permission to remove recovery artifacts.
No programming, reset, driver, flash or XVC source is changed.
The existing board-scoped qualification restrictions remain in place
pending installation/operational review and owner-approved mutation
scope; they are not upstream contribution requirements or a security
boundary. Independent audit and licensing for contribution remain open.
