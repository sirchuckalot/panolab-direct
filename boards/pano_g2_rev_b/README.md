# Pano Logic G2 Rev B — Board Support

Hardware: Spartan-6 XC6SLX150-2-FGG484. The exact upstream
[platform](../../third_party/litex-boards/2ccda127/src/litex_boards/platforms/pano_logic_g2.py)
and [reference target](../../third_party/litex-boards/2ccda127/src/litex_boards/targets/pano_logic_g2.py)
retain their original BSD license and provenance.

`bsp.py` owns physical board adaptation: PHY-reference clock and reset
(`RescueClock` is the existing clock helper, not a Rescue project dependency),
synchronized recovery button, aligned ten-pin receive capture and RX_ER
propagation, historical Ethernet timing groups, existing transmit I/O
register packing, and Spartan-6 ICAP adaptation. The board owns the logical
slot lookup and approved physical mapping. The shared PMC contains no
Spartan-6-specific primitives.

The [PMC qualification project](../../projects/pmc/README.md) records the
verified routed reference baseline. Physical startup, link transitions,
external electrical margins, flash and recovery are not qualified. The
frozen [Rescue project](../../projects/rescue/README.md) remains unchanged.

**[How the pins were fixed](PINS.md)**: the timing problems of the Ethernet and USB pins, how they were found and what solved them.

## Reusable board engineering baseline

The owner-directed [reusable BSP policy](../../AGENTS.md#owner-directed-reusable-board-engineering-baseline-2026-12-04)
applies before application elaboration. The BSP owns the physical integration
of the unchanged shared PMC, including clock/reset, Ethernet capture,
placement, ICAP and applicable timing checks. Image/slot identity, factory
management MAC, optional application MAC and verified physical slot mapping
are explicit build inputs, not hardcoded board data. Reuse the common
integration rather than duplicating it in applications. Each new routed image
still needs the applicable mandatory PMC timing and path coverage.

### PRP experimental knowledge (2026-12-04)

The following findings originated in the private, non-deployable PRP
candidate derived from the published PMC baseline. The reconciled source
is now in the canonical PRP tree; see the [project checkpoints](../../projects/prp/README.md).
Retain exact historical route evidence privately. Source recovery is not
physical acceptance or evidence of a new route.

* Target: Rev B, XC6SLX150-2-FGG484, ISE 14.7, 125 MHz reference/system
  clocks; preserve inherited 2 ns RX input setup/valid window, 8 ns fastest
  TX clock, GMII/MII output analyses and historical duty-cycle checks.
  The RX_ER capture region SLICE_X26Y20:SLICE_X27Y22 is the provisional
  reusable solution. A single fixed LOC at X27Y22 fixed RX but introduced
  three 125 MHz management setup violations; do not repeat that trial
  without new evidence.
* With the region applied from the outset, both Slot 0 fixtures
  (jobs 1796420010578787834 and 1796419721011194879) and the first combined
  Slot 1 fixture (1796421782491892885) passed all four reference timing
  views. RX setup margins were +0.003, +0.002 and +0.004 ns respectively;
  all ten RX inputs and five MII outputs were covered in the applicable
  views. These narrow margins are not measured physical operating margins.
  Slot 0 ICAP fixture also covered all 17 2 ns launch-route constraints
  (maximum 1.926 ns); the Slot 1 fixture had ICAP inhibited.
* The common management attachment is
  `attach_g2_management` in `bsp.py`; it applies the board-level
  constraints and instantiates the unchanged shared PMC. Its packaging
  refactor regenerated both Slot 0 fixtures equivalently apart from
  timestamps; Slot 1 also changed only the generated hierarchy prefix
  (verified by exact prefix normalization). That is source equivalence,
  not proof that a newly routed image has the same placement or slack.
* The video adaptation uses **G2 main DVI**, not SP605 physical pinout or
  the G2 micro-HDMI connector. Reference: owner-provided
  [Tom Verbeure G2 source archive](https://github.com/tomverbeure/panologic-g2),
  `spinal/Pano.ucf`, `spinal/src/main/scala/pano/ChrontelPads.scala`
  and `spinal/sw/dvi.c`. All 20 used pins match the reference:
  reset C15, clock E14/F15, V/H/DE C16/F12/F14, D[0:11]
  D17 A14 A15 A16 A17 A18 D14 B14 B16 B18 E16 D15,
  common I2C SCL/SDA E8/D9. Reference LVCMOS33, FAST and DRIVE=24
  apply to DVI outputs; I2C is open drain.
* Reuse native LiteX video streams, timing generator, color bars,
  PLL and DDR primitives. The SP605 target is a component-integration
  reference only. The G2-specific 12-bit DDR packing and quadrature
  forwarded clock follow the G2 reference. The candidate's single
  800x600@60Hz mode uses 40 MHz; the low-frequency CH7301 settings are
  adapted for native active-high sync. Historical software writes both
  0x75 and 0x76; the candidate's 0x75 is a synthetic qualification input,
  not verified actual main-DVI transmitter identity. Actual chip variant,
  address, reset/pull-up behavior, electrical timing including both DDR
  edges and receiver/PCB margins remain unqualified.
* The board-only video fixture (1796421447445875206) passed reported
  static timing with all 17 DDR cells verified in the routed netlist.
  The only new timing exception is the named asynchronous video PLL
  reset preset net feeding the two native reset synchronizer registers;
  do not exempt ordinary clocked paths. The rising-source view does
  not establish independent falling-edge pad timing.

Reuse exact evidence for unchanged artifacts, apply the established board
constraints to new designs and perform the relevant combined routed checks.
Do not rerun broad standalone PMC closure or board discovery without a
material change or actual failure. Maintain a compact repeatable verification
procedure and retain full reports privately. A source-identical design is
not necessarily a bit-identical or physically equivalent implementation.

### Production GMII forwarded-clock phase correction (2026-12-10)

The physical Rev B bring-up exposed a failure not covered by the digital
PMC regression: the native PHY forwarded GTX clock phase did not give
reliable external GMII transmit sampling. The FPGA could receive network
traffic, but Ethernet did not work end to end. Internal packet simulation
does not model the PHY input setup/hold relationship, PCB propagation, or
the phase of the forwarded pin clock.

The board attachment now swaps the two inputs of the native LiteEth
forwarded GTX `DDROutput` before Spartan-6 ODDR2 lowering. In GMII the
native 1/0 pattern becomes 0/1, moving the forwarded rising edge half of
the 8 ns clock period (nominally 4 ns) relative to transmit-data launch.
In MII both inputs are high and the inactive GTX behavior is unchanged.
The native PHY, internal clocks, reset, packet logic, and pinned upstream
sources are unchanged. The adapter requires exactly one matching GTX DDR
output and fails elaboration otherwise. All projects using
`attach_g2_management` inherit the fix automatically.

Diagnosis used temporary JTAG-accessible LiteScope observations at the
PHY/MAC boundary, PHY status/loopback and host ARP/Etherbone tests. The
successful SRAM-only diagnostic image (ISE job 1796875213070887942,
SHA-256 `39348bd5141ff973ec19aa353b5545bd0f98c537b87e3ae0587d82917bc5083c`)
used the native PHY with the GTX phase swap. Normal PHY configuration
was restored before end-to-end testing. DHCP acquired a valid address;
owner and agent observed actual ARP and Etherbone responses. Native
LiteX host access verified 200 transactions, repeated raw host accesses
150 transactions, and seeded randomized reads 1,000 transactions
(2,486 words, no retries). A further 100 randomized transactions
(248 words) passed, as did unmapped/partial access rejection, malformed
and oversized record rejection, and subsequent management recovery.
The existing 52-test simulation run also passed before diagnostic
consolidation. These are distinct physical and simulated observations,
not a claim that every simulation case ran on hardware.

The owner accepted this as the working PMC functional baseline. Remove
all exploratory LiteScope/JTAG gateware, alternative PHY experiments
and diagnostic build flags from production; keep the above correction
and standard regression coverage. The experiment established working
end-to-end management for the observed image/link, not electrical
margin, other speeds/transitions, ICAP operation, or timing closure
of newly routed clean images. New images still require applicable
routed timing checks. The original trace and packet evidence remain
private under the ignored build root; no device identifiers or private
flash contents are published.

## Physical access and recovery qualification

The reference board is accessed through the existing modern container's
[transparent USB profile](../../docs/ARCHITECTURE.md#transparent-development-usb-forwarding)
and the owner-controlled Ethernet LAN. Remote USB open-close and stock
JTAG communication have been demonstrated. The reported raw IDCODE
`0x3401d093` matches the earlier observed Spartan-6 family/part identity
with revision nibble 3; stock openFPGALoader reports it unknown. The IDCODE
alone cannot prove board revision, package, speed grade or same-unit factory
identity. Preserve the board-specific physical verification, flash geometry,
same-unit backup and independent recovery requirements in the PRP plan.
No routine FPGA/flash modification is implied by cable access.

The December 7 UTC owner-authorized acquisition used Ubuntu Noble stock
`xc3sprog` (`0+svn795+dfsg-4`) with the documented Pano-specific
XC6SLX150 JTAG-to-SPI bridge in volatile FPGA memory. The bridge bytes
matched three owner-supplied upstream archives. The independent chain
scan recognized XC6SLX150, raw IDCODE `0x3401d093`, IR length 6.
The flash returned JEDEC `20 20 18`: M25P128, 16 MiB, 256-byte pages,
64 sectors of 256 KiB per the manufacturer's datasheet. Two full
acquisitions using different chunk boundaries matched exactly. No flash
write/erase or restore was performed. The actual image layout differs
from the historical stock map; do not assume its factory region or the
previous unit's identity. The private acquisition record and both raw
images are retained under the ignored build root. See the [operations
procedure](../../docs/GETTING_STARTED.md#pano-g2-spi-readback).

## Native openFPGALoader SPI bridge development

See the [native board-support operating baseline and capability matrix](spi_bridge/README.md#current-operating-baseline-and-capability-matrix).
Gates A–G are preliminarily accepted: the development binary and exact
ISE bridge passed native application SRAM, full flash readback, scoped
single-sector erase/program/verify/restore, reset, and temporary loopback
XVC volatile configuration and read-only flash qualification. The known
intermittent CRC/JTAG-only recovery defect is deferred; separate stock
cold initialization remains required. Independent audit, installation,
upstream contribution and legacy migration are not complete. The
installed loader remains stock; no new physical operation is authorized.

## Automated reference timing evidence check

Use [timing_check.py](timing_check.py) for the G2 Rev B, XC6SLX150-2-FGG484,
ISE 14.7 / 125 MHz reference profile before undertaking manual timing
investigation. This standalone Python standard-library tool runs on the
existing legacy worker (Python 2.6) and modern development Python; it needs
no LiteX import, new dependency, container, or vendor implementation.
It applies the established reference checks to the **exact routed artifact**,
not to an application name or a previously passing source tree.

After the normal six-stage vendor job completes, preserve the original
NCD, PCF, TWR and bitstream hashes in the trusted job evidence. Supply that
record, the explicit ICAP/video configuration, and a separate analysis
directory. Do not reconstruct an expected digest from a suspect artifact.
The checker requires access to the original artifact and a private analysis
directory on the authorized ISE worker, with the checker digest verified.
Use the normal authenticated engineering interface under AGENTS.md.
The [native timing-job refinement](../../docs/TOOLCHAIN_MCP_CONTRACT.md#bounded-same-route-reference-timing)
defines the normal MCP interface and agent-facing request format.
Direct authenticated transport and native retained-route diagnostic
execution are live verified, including both missing RX endpoints,
failing-reference preflight, cancellation, and all four passing
reference views on the fresh non-deployable Slot 0 fixture.
Generic runtime diagnostic filtering belongs to the worker contract,
not the board acceptance policy. Its updated image builds and live
query tests passed; independent Codex revalidation remains pending.
The superseded broker-side execution
has been removed from the source baseline. Historical maintenance
collection is not an alternate normal execution path. The following command documents the checker contract,
not an alternate execution path or an authorization to alter the worker.

For a new routed image, with the existing ISE settings loaded:

```sh
python /path/to/timing_check.py ORIGINAL_JOB_DIR FRESH_ANALYSIS_DIR \
  --original-hashes "$ORIGINAL_HASHES_JSON" \
  --icap disabled --video enabled --terminal disabled --collect
```

The original-hashes JSON must map exactly `design.ncd`, `design.pcf`,
`design.twr`, and `design.bit` to independently recorded SHA-256 digests.
Choose enabled/disabled from the actual source configuration, not from
the desired verdict. Set --terminal enabled for the recovered combined Slot 2
terminal profile to check both nine-bit Gray-pointer first-stage path groups
against their 4 ns DATAPATHONLY bounds; mapped second-stage/reset scope and
applicable timing checks remain necessary. The collect operation checks the original report
first, skips further analysis if it fails, and otherwise creates a fresh
directory, copies the routed NCD/PCF and runs the three established
alternate TRACE views. It modifies only the authorized view-specific
PCF statements, not the original or its numeric timing requirements.
No synthesis, mapping, routing or programming is performed.

To reuse previously collected evidence, omit `--collect` and pass
`--alternate-hashes "$ALTERNATE_HASHES_JSON"` instead. That JSON maps
`mii.twr`, `design-duty.twr`, and `mii-duty.twr` to the previously
recorded digests. Preserve the emitted JSON, checker/source identity,
build/manifest provenance and full original/alternate reports in the
private evidence owner. The checker verifies original and copied
artifact identities and exact alternate PCF transformations.

Exit codes and machine-readable verdicts:

| Code | Verdict | Meaning |
| --- | --- | --- |
| 0 | REFERENCE_CHECK_PASS | The required reference groups, coverage and all four timing views checked by this profile passed. |
| 1 | REVIEW_REQUIRED | A timing failure, missing coverage, incompatible profile or unexpected timing exception requires targeted review. |
| 2 | EVIDENCE_INVALID | Required evidence, identity, collection or format validation failed; stop affected verification and resolve the cause under AGENTS.md. |

The known MII/GMII overlap is handled with the separate same-route views.
The tool checks actual five MII destination paths and the MII source clock,
ten RX input paths with explicit setup/hold result, ten GMII output paths,
system and native RX/TX clocks, applicable ICAP 17-net limits, and the
selected video clock and 17 C0 output endpoints. It emits relevant slack
and coverage metrics. GMII skew remains report-only. Unrecognized derived
clock naming or an unexpected timing exception requires review, not a
new assumed pass. A reference pass is not a general timing waiver,
complete application timing/CDC/diagnostic audit, independent review,
physical receiver margin, or deployment qualification. Retain the
existing video falling-edge and mapped reset-scope verification limitations.
Do not use it to suppress an application-only timing failure.

Run the maintained fast regression locally in the normal modern dev environment:

```sh
python3 -B boards/pano_g2_rev_b/test_timing_check.py -v
```

The 2026-12-04 experimental tooling milestone exercised the checker on
the three previously passing PRP retained routes and the actual failing
ICAP route 1796418034076603668. All expected verdicts matched, nine
deterministic regression tests passed, a controlled collection on the
retained Slot 1 route succeeded, and the failing-route collection
preflight was verified to skip all new TRACE execution. No FPGA
recompilation was necessary. At the subsequent source recovery checkpoint,
all eleven maintained regression tests (including the terminal profile) passed
in the normal development environment. No fresh routed worker check occurred.
Independent Codex review is still required.
