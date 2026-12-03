# PMC qualification project — Pano Logic G2 Rev B

**Status:** owner-approved R5 engineering checkpoint. The frozen implementation
passes functional regression and routed steady-state timing against established
G2 board-reference constraints. The owner stopped R5 development and approved
consolidation/publication on the PMC branch. This is not a hardware release,
unconditional external electrical qualification, R6 resource/performance
acceptance, or independent Codex acceptance.

The project is the independent CPU-less management-only build/qualification
owner for [shared/pmc](../../shared/pmc/README.md). It includes an optional
synthetic ICAP fixture. The application-enabled implementation was qualified
using a simple L2 loopback consumer; concrete application source is separately
owned. PMC functional tests exercise its optional interface without needing
the concrete application. No experimental workspace source is required.

## One command functional qualification

From the repository root in the provisioned PanoLab modern development
container, run:

```sh
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py test
```

This resolves the declared exact snapshots, verifies every selected source
file and license, launches the pinned library imports, runs every component
and project-admission regression, verifies actual module origins, and
returns nonzero for failures. Do not run scattered experimental tests or
manually construct PYTHONPATH. The single test entry point is
`qualification.py test`; the component suite remains modular.

| Regression module | Tests | Coverage |
| --- | ---: | --- |
| test_admission.py | 4 | MAC/IP admission, lanes, lease turnover, frame drop and recovery |
| test_dhcp.py | 5 | Actual native DHCP exchange, invalid replies, expiry, reacquisition |
| test_management.py | 5 | Etherbone over UDP, protected registers, bounded bus and lease gate |
| test_migen_write_only_memory.py | 1 | Native memory write modes |
| test_network.py | 15 | Complete network, full duplex, malformed frames, congestion, independent reset, application isolation and CRC |
| test_registers.py | 8 | Immutable identity, native CSV, logical-slot ICAP sequence, phase and clock guard |
| test_source_admission.py | 9 | Rev B elaboration, physical RX error handling, native speed modes and digital receive transitions, queue inventory |
| Project admission in qualification.py | 3 | Dependency closure, unauthorized revision and entry-point rejection |
| **Total** | **50** | **50 passed** |

The final frozen-candidate regression passed 50/50 in 35.140 s. The first
consolidated source regression passed 50/50 in 35.644 s in the same provisioned
laptop container. Final isolated PMC regression, with Rescue, Anchor and the
loopback project absent, passed 50/50 in 35.210 s. The separate loopback
entry point passed 50/50 in 35.188 s. Digital speed-change tests establish correct detector modes
and subsequent clean-frame recovery; they do not establish physical clock
mux glitchlessness.

## Build the management-only qualification fixture

```sh
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py build --output /workspace/pmc-build --icap-fixture
```

Use a fresh output directory outside the source tree. Omit `--icap-fixture`
for a source-only design with reconfiguration disabled. The ICAP fixture has
synthetic logical-slot addresses and simulation MACs, never approved device
addresses. It is **not deployable**. The builder emits gateware/pmc.v,
pmc.ucf, project and XST build inputs, csr.csv and source-evidence.json
with input hashes, snapshot manifests and artifact hashes. Generated HDL and
bitstreams are build artifacts, not maintained source.

## Consolidation equivalence

The production Python modules and Rev B BSP are byte-identical to the
frozen R5 candidate. Both independently generated source builds match
the frozen Verilog line for line after excluding its two generated
timestamp comments. Both UCF files match byte for byte (SHA-256
`7bba2ff0edea96501992fe8550b3a964b61e8cd9d77e412cb3594e6cfb9dd66e`).
The native CSR maps match after excluding comments (SHA-256
`918cc139cd4265a91d16e660237a2d186ee03c3378970e20286821f2e82336d7`).
No new synthesis or placement iteration was necessary for the packaging
change. All nine legacy Rescue dependency selections and source manifests
resolve exactly as before; no frozen project source was changed.

## Dependency baseline

The [central registry](../../third_party/registry.toml) selects these exact
snapshots (980 source files and four licenses, byte-identical to the
verified pristine upstream selection).

| Component | Snapshot | Full upstream revision | Files |
| --- | --- | --- | ---: |
| Migen | 22514969 | 22514969d921d4d9fc22ff9fb1497ca2a11eda37 | 137 |
| LiteX | afed6623-pristine | afed66238638fac1d1e13c3edd6568cdccea5356 | 727 |
| LiteEth | a54c730c-pristine | a54c730c323f271e5b5a33d48df54f6ce2d58c0a | 111 |
| LiteX-Boards | 2ccda127 | 2ccda1274d9a00088af3407bc93f0c7dd4892981 | 5 |

Older locally modified snapshots remain registered only to preserve existing
project manifests and frozen Rescue history; PMC resolves the pristine
selections explicitly. No upstream source overlays, CPU/BIOS dependency,
handwritten PMC HDL, or Rescue-project source dependency.

## R5 engineering evidence — frozen implementation

Venue: provisioned owner laptop, modern source generator and licensed Xilinx
ISE 14.7 isolated worker, XC6SLX150-2-FGG484, Rev B. Both implementations
completed XST, NGDBuild, MAP, PAR, TRACE and BitGen, fully routed, nonempty
bitstreams. The application column describes the separately owned loopback
fixture used for qualification, not a production application.

| Measured result | Management only | Application enabled |
| --- | ---: | ---: |
| System clock | 125 MHz | 125 MHz |
| System worst data-path slack | +0.324 ns | +0.201 ns |
| RX domain slack | +0.443 ns | +0.485 ns |
| TX domain slack | +0.895 ns | +0.900 ns |
| RX input setup margin (10 paths) | +0.007 ns | +0.004 ns |
| RX input hold margin | +0.494 ns | +0.069 ns |
| MII max clock-to-output (5 paths; 25 ns target) | 19.502 ns | 19.257 ns |
| MII timing slack | +5.498 ns | +5.743 ns |
| GMII GTX-relative maximum skew (10 paths; report only) | 0.084 ns | 0.085 ns |
| ICAP max route delay (17 nets; 2 ns target) | 1.926 ns | 1.981 ns |
| Timing violations, each analyzed view | 0 | 0 |
| Slice LUTs | 5,226 | 5,612 |
| Slice registers | 4,311 | 4,514 |
| RAMB16BWER | 3 | 5 |
| RAMB8BWER | 9 | 11 |
| DSP48A1 | 0 | 0 |
| BUFG/BUFGMUX | 5 | 5 |

The 125 MHz system clock is related to the PHY reference PLL input. The
native RX and generated TX domains are constrained at 8 ns, MII input
at 40 ns; the ICAP clock is 7.8125 MHz with a 12 MHz conservative device
limit. Its 17 exact launch-to-ICAP nets have the Xilinx 2 ns routing target.
The G2 receive window (OFFSET IN 2 ns VALID 2 ns) and MII 25 ns output
target are inherited from the established board reference, not a PHY
manufacturer's guaranteed AC table. The final board integration captures
all ten RX pins consistently, localizes the ICAP launch registers and
packs existing transmit registers into output I/O logic. The native 8-bit
PHY-clocked MAC CRC/formatting and native 32-bit system interface remain.
No blanket timing waiver or clock-rate reduction was applied.

The overlapping MII and GMII OFFSET statements cause ISE to report zero
MII paths when both are active. To verify both modes against the **same
routed design**, the owner authorized alternate TRACE on a copied NCD
and PCF: omit only the report-only GMII OFFSET statement from the MII
analysis copy, keeping the original routed NCD and all numeric constraints
unchanged. The original GMII view covers GTX, eight data pins and enable;
the MII view covers four data pins and enable, tracing the input MII
clock through the existing mux to the output registers. All five pass.
Additional same-NCD analyses use historical Ethernet high-duty percentages
RX 33%, MII input 35%, generated TX 33% in both views. All four report
zero violations. No original artifacts were changed. Do not infer from
the zero MII path count of the original view that it is qualified.

The normal vendor worker uses the existing six-stage
`ise14-implementation` profile. Stage only the generated Verilog and UCF
with the declared target (top pmc, part xc6slx150-fgg484-2) via the
[canonical toolchain contract](../../docs/TOOLCHAIN_MCP_CONTRACT.md).
Retrieve terminal result and verify actual constraints and endpoints.
For alternate TRACE, the owner-local or separately owner-authorized
analysis uses the pinned ISE environment and
`trce -v 5 design.ncd -o mii.twr mii.pcf` in an isolated directory;
verify copied NCD and original PCF hashes before and after. For MII,
remove exactly the PCF statement beginning
`TIMEGRP "pmc_g2_gmii_outputs" OFFSET = OUT AFTER COMP "eth_clocks_rx"`
through its semicolon (including the GTX reference). The full GMII
view must remain separately intact. For historical duty verification,
change only the three named HIGH values in the PCF copy. The worker's
regular interface does not provide alternate TRACE on a retained NCD;
the prior authorization was scoped to these exact analyses.

### Immutable evidence identities

| Artifact | Management | Application |
| --- | --- | --- |
| ISE job | 1796263269792753027 | 1796263465352326069 |
| Original TRACE SHA-256 | e78f6b37bbeda3050ba248220afb288e92d7e7e410fab12b5274801fd6d74cae | 097b179231c3e90395c530f517120070d44c9ef3116c501abe18222f669eb315 |
| Routed NCD SHA-256 | e36e79f3fbd0219e0b9a740e5779706d9d338b7eb498409a2cd064043624190b | 7ca2b79956cc64ca64753601fe806e86cd5e54d3979988acb31f184ed27c2149 |
| Original PCF SHA-256 | c0db099d6cb4f2cc91bf26230954019f2b89b65185108259a2693020313aedfb | eb8121d976a85ee2a798fd05a142055d021a5563babe442fcc507185c3b35cc9 |
| Same-route MII TRACE SHA-256 | 3178c7bb8f4d476efaa8335bdb553fcc829ac1a292c1a4b601a1b12b80c3f27d | 650af924d8d2eb1dc785e4959d8b5adcb99df6ab54a3ed6854427bbd12727871 |
| Historical-duty GMII TRACE SHA-256 | e6bbc2bef71577730817c3702dd73ba163dc3b4c1166e25ded74045c3282c7e9 | 5b9add6ffbcdc1aa8bedc73ed62e15fdbffe026d3a1f1057f60234a64a23cc80 |
| Historical-duty MII TRACE SHA-256 | 1938349e56693cd732a758df120a389ec39e4f6321b99ab77478bdc854e09f31 | e7663a87f19983f145bd1a80dc14d34734e9b77eaaf19929293a3c8cda93b4d3 |
| Bitstream SHA-256 (not deployable) | c4f42050ff3476a28877733fca7c627703a13b02195c8199b717e3d24c15ccbf | 6d40185432dc19befe75796cc0781b759302a0be02a7d073f25121b8448d4cfc |

The bitstreams contain synthetic fixture identities and flash destinations.
The owner retained the private reports and implementation records. Do not
publish generated binaries, raw logs or intermediate trials. A new build may
have different placement or routing; repeat the applicable verification
rather than assume identical vendor output.

### Warning and qualification disposition

Both designs fully routed; TRACE reported no diagnostic warnings in the
original views. Synthesis warnings were reviewed against the native source:
eight expression-width reductions (guarded CSR/Etherbone addressing,
byte-enable narrowing, MII nibble and packet header widths), primary-port
keep attributes ignored, a five-entry native CRC FIFO index warning
(pointer wraps at four), constant unused upper MII nibble and the
application RX skid valid flag (always-ready sink). Retained 9K BRAM
design-rule warning requires physical erratum qualification; simulation
covers nonzero initial packet RAM but is not hardware proof. No warning
suppression was introduced.

### Limits of the stopping point

R5 static timing is verified under the board-reference envelope, including
both mode-specific output views and historical duty assumptions. Actual
PHY/PCB guaranteed setup/hold and clock phase, asynchronous native PHY
clock selection during link loss/speed changes, physical startup, ICAP
operation and recovery remain unqualified. The native mode detector
retains its previous mode when RX clock stops. Lease/reset handshakes,
stable speeds and digital receive recovery were tested, not physical
switching safety. No FPGA was programmed. This is a bounded
owner-approved preliminary baseline, not an unconditional claim that
all R5.2/R5.8 physical questions are settled. Independent Codex review
and R6 resource/performance work remain pending; do not merge into
development or promote main without review and approval.
