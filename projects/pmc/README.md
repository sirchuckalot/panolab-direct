# PMC standalone qualification project — Pano G2 Rev B

This CPU-less source-only target instantiates the reusable
[PanoLab Management Core](../../shared/pmc/README.md) with the existing
Rev B clock/PHY support. The target is not an application framework,
Anchor, a BIOS SoC, or a deployable release.

[project.toml](project.toml) selects the exact four upstream snapshots,
board/part, owned sources, shared/BSP inputs, test/build entry point,
fixture identity and artifact set. The central source registry verifies
all snapshot file bytes and licenses before launching the project.
The fixture MAC, board/image IDs and logical slot are development
values only, not allocated production identities. Physical reconfiguration
is deliberately disabled in the ordinary source build (ready held low). Application
Ethernet is absent by default; the optional application bus remains absent.

From the repository root in the existing modern development container:

```sh
python3 -B shared/source_registry.py verify --project projects/pmc/project.toml
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py test
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py build --output /workspace/panolab-projects/pmc-g2b
```

Use a fresh output directory under /workspace, outside the source tree.
The native platform build runs with run=False: it generates Verilog,
UCF, native ISE project/XST/build inputs and the common CSR CSV, not
a bitstream. Do not invoke the generated vendor script in the modern
container; later vendor execution uses the approved persistent worker.
The generated PRJ refers to the local generation directory. Transfer
into the worker and validation of the immutable worker staging contract
are later qualification work. The source evidence JSON contains the
fixture, source file digests, pinned upstream manifest hashes, and
generated artifact hashes. Match it to the exact reviewed Git revision
for qualification; no bit-for-bit reproducibility claim is made
(the native exporter includes a generation timestamp).

The isolated source tree test contains only this project, shared PMC,
Rev B BSP, registry, four snapshots and applicable license files.
Rescue, Anchor, firmware, CPU data and other source snapshots are absent.
All 28 tests passed (25 component tests, 3 project admission checks).
Native source generation succeeded; explicit reference and PHY input
clock periods are checked in the generated UCF. The reference/GMII RX
targets are 8 ns, MII TX 40 ns. Full generated clock and CDC constraints,
vendor synthesis/resource/timing and physical recovery remain unqualified.

This is the provisional Gate B3 source-level checkpoint under
the [PMC implementation contract](../../specs/PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md).
Gate C source-level ICAP adaptation is described below; Gate D optional Ethernet source qualification is described below;
Gate E licensed implementation and worker staging, Gate F physical tests
and independent Codex review remain required. No hardware programming
or vendor implementation is part of this project entry point.

## Gate C — Spartan-6 ICAP source qualification

The board-specific `Spartan6ICAP` adapter in `boards/pano_g2_rev_b/bsp.py`
uses the architectural template of
[upstream LiteX ICAP](https://github.com/enjoy-digital/litex/blob/afed66238638fac1d1e13c3edd6568cdccea5356/litex/soc/cores/icap.py)
and Xilinx [UG380](https://docs.amd.com/v/u/en-US/ug380), v2.5 tables 4-2
and 7-1. At the owner's direction this adaptation does not use the earlier
Rescue ICAP implementation. No upstream source changes. The target is
XC6SLX150-2-FGG484. Native ICAP_SPARTAN6 is 16-bit; the sequencer writes
GENERAL1/2, GENERAL3/4 and CMD/IPROG, with LiteX-style per-byte bit reversal.
A 125 MHz sys clock divided by 16 produces 7.8125 MHz (128 ns). The
single sys-domain FSM registers CE and data at the falling phase of the
divided clock, avoiding asynchronous command crossing. No TIG is added
to exempt ICAP command paths from timing. A one-shot command latches the
qualified destination, uses slot 0 as fallback, and never auto-retries.
The terminal done state means words were emitted, not that reboot succeeded.
Only the existing PMC logical command is exposed.

The actual board flash slot allocation and read opcode remain unqualified.
The explicit source-only test flag uses synthetic fixture addresses and
must never be treated as a deployable image:

```sh
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py build --icap-fixture --output /workspace/panolab-projects/pmc-icap-fixture
```

The ordinary source build still holds reconfiguration ready low and
does not instantiate ICAP. No physical address zero assumption is made.
The adapter accepts only a compile-time map of distinct 24-bit destinations
including recovery, and an explicitly supplied SPI read opcode. Slot 0,
current slot and another slot were simulated through the real CSR bank;
tests verify exact wire words, bit reversal, invalid and partial writes,
one-shot behavior, direct adapter validation and divider phase. An isolated
source tree containing only declared project/shared/BSP/registry/snapshots
passed all 31 tests in 19.051 s. The source fixture generated ICAP_SPARTAN6
and its explicit 128 ns UCF constraint. The initial check expected an
unprefixed signal name and was corrected to match the generated net.
No ISE execution or FPGA programming. Reset interruption of a command,
primitive startup behavior, implementation timing and real recovery need
vendor/physical qualification. Independent Codex audit remains mandatory.


## Gate D — Application Ethernet source qualification

The default source build retains management-only behavior. To keep both
application paths live for source and later vendor resource measurement,
use the explicit source-only fixture with the ICAP fixture:

```sh
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py build --application-fixture --icap-fixture --output /workspace/panolab-projects/pmc-app-fixture
```

The synthetic fixture simply connects the native application RX stream to
TX. It is not a functional application or safe deployable network image;
it exists to prevent optimizing away the optional frame paths. Do not
program it. The shared PMC contains no loopback when used by a real
application. Source evidence records the selected fixture options.
Independent declared-source build succeeded and 36/36 tests passed.
See [PMC component evidence](../../shared/pmc/README.md) for traffic
isolation tests and memory inventory. Gate E must measure and optimize
both variants with ISE before acceptance; no timing or resource acceptance
is implied by this source-only result.


## Gate E — First licensed implementation baseline (not qualified)

The baseline was generated from clean `030253491796343e9633290d97e7285326b7cb4c`.
Both configurations included the synthetic ICAP fixture; application mode
also included the stream loopback fixture. The approved existing broker
stages only native generated Verilog, UCF and a four-field build.json
(top pmc, part xc6slx150-fgg484-2, verilog ["pmc.v"], ucf "pmc.ucf").
Input and output hashes were checked against source-evidence.json, and
the staged content digest independently matched the broker response.
No container changes, vendor script in dev, or hardware operation.

Initial management job 1796176593575042473 failed NGDBuild (exit 2):
the inherited RescueClock TIG targeted an optimized-away PLL input alias
`crg_clkin_signal`. Verified ngdbuild.log SHA-256
`6e22d2350695ae10df34d78aafa4322abdd694452ca2b3c82b9bf90bdc7e5c16`.
The PMC qualification target now disables that legacy exception; other
BSP consumers retain the existing default. The related PLL input/output
clock paths are not excluded. The physical reference and PHY input periods
and ICAP period are preserved. Both corrected private-candidate designs
completed all six ISE stages and fully routed, with zero unrouted connections.
Candidate and canonical declared build inputs and four snapshot manifests
were verified byte-for-byte before publication. Isolated regression 36/36
(27.614 s), canonical 36/36 (27.432 s). No protocol-engine changes.

| Fixture | Management | Application enabled |
| --- | ---: | ---: |
| ISE job | 1796176706746333051 | 1796176866925699646 |
| Slice LUTs (target 1843) | 5156 | 5596 |
| Slice registers (target 3686) | 3386 | 3551 |
| RAMB16BWER | 2 | 5 |
| RAMB8BWER | 3 | 5 |
| BRAM18 equivalents (target 5) | 3.5 | 7.5 |
| DSP48A1 (target 0) | 0 | 0 |
| BUFG/BUFGMUX | 5 | 5 |
| BUFIO2 | 1 | 1 |
| ICAP | 1 | 1 |
| System period target | 8 ns | 8 ns |
| Worst system slack | -1.258 ns | -1.197 ns |
| Setup errors | 477 | 354 |
| System minimum period | 9.258 ns | 9.197 ns |
| RX worst slack (8 ns) | +0.431 ns | +0.342 ns |
| MII TX input constraint (40 ns) slack | +26.177 ns | +26.736 ns |

MAP and PAR utilization agree. Management staged project
`pmc-management-clockfix-b08be3b47bc2`, content SHA-256
`b08be3b47bc25382fbd02e74bc01228029ca40264bc302e3af72f90756ea3f18`;
application staged project `pmc-application-clockfix-444f049ab11b`,
content SHA-256 `444f049ab11b1e7d5b74b50ffafb8fd139cec3840c3fedca0a3db685b570a743`.
TRACE digests respectively
`eaf2ae17ef5d553fae437533af02f06768b403408f552aa8b8119620a7ade19c`
and `df6f5aed4d8a765417bda81911e70d9b87566acb2388bcff40c67c7205983e19`.
Bitstreams respectively 4,221,137 and 4,221,689 bytes, SHA-256
`30cbc2621d8aa89529efdae2c06d27541aec982f04a21528d9f5c1c92fbc19b4`
and `0f4493f6c0fd5dab3e6bdf94cae00d42a48ef696906fdad61da9072811c10560`.
These are NON-DEPLOYABLE, failed timing/resource qualification fixtures.

Gate E remains open. Both variants exceed LUT target, enabled also exceeds
BRAM. Worst management system path is Etherbone response length arithmetic
through UDP/IP transmit packetization; enabled worst path is Etherbone
probe state to IP RX buffer ready/valid. TRACE's ICAP 128 ns period shows
component switching compliance but zero analyzed register paths; derived
clock relationships, GMII TX and CDC coverage still require qualification.
No interpretation of the report's 83.333 ns ICAP switching limit as the
system minimum period. XST warnings include width truncation and an array
index-range simulation mismatch (Xst:3035); BitGen reports RAMB8BWER
initialization caution (PhysDesignRules:2410). Those require review, not
suppression. No timing exceptions added to conceal failures. Follow PMC
specification sections 4 and 24: optimize unnecessary features, buffers,
redundant datapaths/storage and CDC before considering any replacement.
Resource targets remain unchanged. Independent Codex audit and physical
qualification remain outstanding.


## Gate E2 — Compact IPv4 checksum (measured optimization, not qualified)

PMC selects the opt-in compact one-word-per-cycle checksum in the pinned
LiteEth IPv4 component. The original default remains unchanged. The narrow
datapath holds the header stable through completion; a shared one's-complement
accumulator replaces the redundant arithmetic pipeline without changing the
completion cycle count. Clock enable and reset are preserved. Regression
compares 262 TX/RX cases against both the original implementation and software,
including stalls, reset interruption and completion stability. Full-stack
tests check transmitted IPv4 checksums and reject a corrupted IPv4 header
with valid Ethernet FCS. Isolated regression 37/37 (27.735 s); canonical
37/37 (27.625 s). Both fixture source inputs and snapshot manifests match
the reviewed canonical files before this documentation update.

| Measurement | Management | Application enabled |
| --- | ---: | ---: |
| ISE job | 1796177660479378876 | 1796180071481414849 |
| LUTs before/after | 5156 / 4870 | 5596 / 5006 |
| Registers before/after | 3386 / 3140 | 3551 / 3295 |
| BRAM18 equivalents | 3.5 | 7.5 |
| DSP | 0 | 0 |
| System worst slack (8 ns) | -1.056 ns | -1.218 ns |
| System setup errors | 280 | 177 |
| RX worst slack (8 ns) | -0.165 ns | +0.714 ns |
| MII TX input constraint (40 ns) slack | +28.040 ns | +27.911 ns |

Both fully routed, all six vendor stages completed. Management synthesis
arithmetic macros fell from 103 to 75 (17-bit adders 35 to 5).
Management system timing improved, but RX now has one failing endpoint.
Enabled system worst slack worsened 0.021 ns despite fewer failing endpoints.
Management worst system path: Etherbone probe state to IP RX buffer
ready/valid; RX failing path: CRC register to packet RAM. Enabled worst
system path: MultiReg output to storage_11_dat1_1; identify exact CDC/stream
relationship before correction. Warnings Xst:3035 and PhysDesignRules:2410
remain. Clock/CDC coverage remains incomplete. No timing exceptions added,
no clock changes, no buffer reduction, no changed CSR ABI. This is a
provisional resource improvement, not a closed timing or resource gate.

Staged content SHA-256 (management/application):
`fca31d5a2e23d2bdb099a853a742727bc38f23368a886828c0f90313ff86d7e2` /
`ea31c2401a96f0d62195df62661b175699df206f7075515fef8346b53a9eda74`.
TRACE SHA-256:
`efc142bb180b97e1ddb9578408e73cb5d73dc5aaee929e999899900f9c3b06fe` /
`7b7c9a40d6bf2c76dcb66ced572644d054a573a518d028b6ebc5b45af80e421c`.
Bitstream SHA-256 (NON-DEPLOYABLE):
`e9635d97435d7e0b357dce818b2a8da17d2983c771df30f23de13945e930962b` /
`4b4169bf137e7ffa43ef7f2754c19e0f1f64a9a38bc8f68ff490d502be54ad33`.
Next optimization: investigate redundant per-byte packet-buffer metadata
and whole-frame storage using native packet FIFOs, preserving loss and
isolation semantics. Further timing closure and Codex audit required.
No programming or infrastructure modification.


## Gate E2 — Compact committed-byte packet storage (measured optimization)

The PMC selects opt-in nine-bit packet storage in native LiteEth
PacketDropFIFO: eight data bits plus last. Valid byte enables and zero
error are reconstructed only after whole-packet validation; first is
reconstructed from accepted packet boundaries. Per-packet parameters,
commit/rollback, full-depth storage, RX drop behavior and TX congestion
backpressure are retained. The formatted TX path uses the same FIFO in
backpressure mode instead of the generic twelve-bit PacketFIFO. The TX
producer must bound each complete packet to its configured capacity.
Other LiteEth consumers retain the original defaults. No CDC or clock
constraint changes.

The private candidate was derived from `ebe8b7ee77b60905630d82adcf68d4d26f2d5dce`.
The isolated regression passed 39/39 (27.421 s); canonical regression
passed 39/39 (27.384 s). Tests include full-depth admission, congestion,
invalid byte/error/discard positions, packet-boundary reconstruction,
wraparound, and existing connected networking/isolation tests. Both
source fixtures built and their declared inputs and snapshot manifests
were verified against the canonical source before this documentation
update. Logical memory shrank from 57225 to 43401 bits (management)
and 124833 to 94113 bits (application enabled).

| Measurement | Management | Application enabled |
| --- | ---: | ---: |
| ISE job | 1796181083697581890 | 1796181989802589141 |
| LUTs before/after | 4870 / 4882 | 5006 / 5009 |
| Registers before/after | 3140 / 3138 | 3295 / 3289 |
| RAMB16BWER | 2 | 5 |
| RAMB8BWER | 1 | 0 |
| BRAM18 equivalents before/after | 3.5 / 2.5 | 7.5 / 5 |
| DSP | 0 | 0 |
| System worst slack (8 ns) | -1.978 ns | -1.067 ns |
| System setup errors | 553 | 65 |
| RX worst slack (8 ns) | -0.046 ns | +0.355 ns |
| MII TX input constraint (40 ns) slack | +26.246 ns | +22.827 ns |

Both ISE jobs completed all six stages and fully routed. The application
fixture meets the BRAM target exactly; management uses 2.5 equivalents.
The small LUT increase is accepted provisionally for the measured BRAM
benefit, not as final qualification. Both remain above the LUT target
and fail 125 MHz system timing; management also has four RX setup
violations. Management worst system path is DHCP option_word_8 to type;
enabled worst system path is storage_10_dat1_6 to IP TX data register.
Management RX worst path is the CRC input buffer to RX FIFO commit
pointer. The management TX minimum period is 13.754 ns and enabled TX
17.173 ns under the current 40 ns constraint; GMII TX clock coverage
and all remaining CDC/derived-clock coverage still need qualification.
Do not interpret these reports as 125 MHz GMII TX closure.
Xst:3035, Xst:1896 and PhysDesignRules:2410 diagnostic review remains open.

Staged content SHA-256 (management/application):
`8efd18ba6724bb0fc68e883ac6353be58ff8f9e9ac6b79101afb9b092dd031b9` /
`59216809184d295b87763f7f90441f22a6304574d67340e1bbc8d4798ea0a639`.
TRACE SHA-256:
`61bd0642067cb2cc2fbb78be51a0be4b9dafd99c471d962dcbf114edf244a2d3` /
`c49c893ef741fbd501b9f49804e1faeba202af3c6afade5765c277e6756becf6`.
Bitstream SHA-256 (NON-DEPLOYABLE):
`7a86c6b0b06032e897f97895980d71c0d2d689e2619bd1e3af7a971c171eee62` /
`b7eedbd153e3e2878a6e4661f73fd8a6fa06c0111299218a56c6b6e958b1a530`.

Gate E remains open. Next focus is the DHCP option decode and common
network datapath resource/timing cost, followed by full clock/CDC
constraint and diagnostic qualification. No resource target change,
physical programming, or integration into development. Independent
Codex review remains mandatory.
