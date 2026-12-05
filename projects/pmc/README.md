# PMC qualification project — Pano Logic G2 Rev B

**Status:** owner-approved R5 implementation and R6 resource/performance
disposition; R7 preliminary engineering acceptance completed by ChatGPT under
the owner-authorized PMC fallback. The frozen implementation passes functional
regression and routed steady-state timing against established G2 board-reference
constraints. R6 changed only tests and documentation. R7 changes only documentation.
Independent Codex audit and separately authorized physical qualification remain
pending. This is not a deployable hardware release or final engineering acceptance.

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
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py build --output /repo/build/pmc-build --icap-fixture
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
remains pending; do not merge into
development or promote main without review and approval.

## R6 resource and performance qualification

**Disposition:** accepted and closed by the owner on 2026-12-03. Preserve the
existing R5 production implementation and conclude optimization. No production
gateware changes, upstream patches, vendor reruns or physical programming.
The baseline is `9dcdf169f76de570dda21f84c092bc482c4e7bc8`.

### Routed resource consumption and incremental fixture cost

Both retained ISE 14.7 jobs were retrieved again; MAP/PAR utilization agrees,
PAR reports zero unrouted connections, and original TRACE and bitstream
hashes match the R5 record above. The application-enabled build includes the
separately owned loopback consumer; the delta is a measured fixture difference,
not a standalone hierarchical resource attribution.

| Resource | Management only | Application enabled | Delta |
| --- | ---: | ---: | ---: |
| Slice LUTs (92,152) | 5,226 (5.67%) | 5,612 (6.09%) | 386 |
| Slice registers (184,304) | 4,311 (2.34%) | 4,514 (2.45%) | 203 |
| RAMB16BWER | 3 | 5 | 2 |
| RAMB8BWER | 9 | 11 | 2 |
| BRAM capacity equivalents (268 x 18 Kibit) | 7.5 (2.80%) | 10.5 (3.92%) | 3 |
| DSP48A1 (180) | 0 | 0 | 0 |
| BUFG/BUFGMUX (16) | 5 | 5 | 0 |
| BUFIO2 (32) | 1 | 1 | 0 |
| DCM/DCM_CLKGEN (12) | 0 | 0 | 0 |
| Bonded IOB (338) | 30 | 30 | 0 |
| ICAP (1) | 1 | 1 | 0 |

BRAM equivalents express storage capacity, not physical site occupancy.
The BSP instantiates one S6PLL; the sanitized vendor resource result does not
separately expose routed PLL utilization. The source-declared PLL count is
not presented as an independently retrieved MAP count. Interface margins
remain those in the R5 table; original TRACE has zero errors, while the
published same-route alternate MII and historical-duty results retain their
documented scope. Physical AC margins and native clock switching are not
established by static timing.

### Resource justification and bounded optimization review

The original 1,843 LUT/3,686 FF/5 BRAM18 targets are exceeded. Relative to the
5,000 LUT engineering reference, the two fixtures are 226 and 612 LUTs
higher. The target is an objective, not a release threshold. The retained
vendor summary gives total mapped resources, not exact per-subsystem LUT
counts. The following attribution is source/elaboration-based, qualitative,
and is not an independently measured hierarchy partition.

| Subsystem | Justification |
| --- | --- |
| Physical PHY/clock/CDC | One native GMII/MII PHY, board PLL, RX pin capture/error alignment, TX output packing and required clock/reset handshakes. |
| MAC | One native MAC with byte-wide PHY-domain CRC/formatting, native conversion to the 32-bit system interface, full-frame buffering and boundary timing pipelines. |
| ARP/IPv4/UDP | One management stack; one ARP entry; broadcast admission for DHCP, required checksums, length/port/address filtering and native crossbar pipeline. ICMP/IGMP/routing absent. |
| DHCP | Native TX/RX, bounded transaction validation, lease ownership, expiry/reacquisition and reset coordination; no second protocol engine. |
| Etherbone | One native master, buffer_depth=4, whole-record address guard, native CSR/Wishbone transport and lease gate. |
| Packet storage | Management admission and native store/forward/CDC buffering retain packet boundaries, error rejection and forward progress. Management inventory includes two 42x512 memories and one 12x2048 memory; not the complete memory list. |
| Optional application Ethernet | Two additional 42x512 memories, each with 2,048 payload bytes capacity, and frame selection/arbitration/skid buffering. Both queues omitted in management-only elaboration. The added memories provide 43,008 bits of raw modeled storage, excluding ancillary state. |
| Management isolation | Fixed two-endpoint routing; whole-frame admission and drop, management priority at frame boundaries, independently bounded designated Wishbone access. Optional app-bus timeout logic absent from the base fixture. |
| Identity/ICAP | One private common CSR bank, immutable constants and one board-specific logical-slot reconfiguration controller; no flash controller, CPU, BIOS, inventory or watchdog. |

Review of unused functionality, component duplication, buffering,
conversions, clock domains and glue found no demonstrated worthwhile,
low-risk optional production change. Removing the retained packet storage
or R5 timing stages would risk full-frame integrity or the measured timing
margin. No optimization or new placement/routing iteration is proposed.
Keep R5 gateware unchanged.

### Simulation performance

The reusable network tests report cycle counts. The PHY model transfers
bytes through a native 8-bit MAC interface; the equal-clock case uses one
simulated PHY byte cycle per system cycle, normalized to 8 ns at 125 MHz.
DHCP timers are deliberately accelerated in this test fixture, and these
numbers exclude physical PHY/PCB behavior, switch/host latency and actual
network software. Read latency is test stimulus start through observation
of the complete response. Write latency is stimulus start to observation of
the synthetic reconfiguration request, not a host acknowledgement or proof
of physical reconfiguration.

| Measurement | Observed cycles | Normalized value |
| --- | ---: | ---: |
| Warm ARP, sequential four-word management read (16 samples) | 384–385 each | 3.072–3.080 us |
| 16 serial four-word reads / 64 words | 6,144–6,160 | 324.7–325.5k transactions/s; 1.299–1.302M words/s |
| Valid synthetic logical-slot write to request observation | 147 | 1.176 us |
| Management read with stalled app RX/incomplete TX, cold ARP | 859–861 | 6.872–6.888 us |
| Management read with continuous application TX, warm ARP | 2,931–2,932 | 23.448–23.456 us |
| Equal clock full-duplex app TX | 8,783–8,784 | 716.76–716.84 Mbit/s |
| Equal clock full-duplex app RX | 9,184 | 685.54 Mbit/s |
| Distinct 10/12/14 sys/RX/TX periods, app TX | 12,146 | 518.36 Mbit/s |
| Distinct 10/12/14 sys/RX/TX periods, app RX | 10,912 | 576.98 Mbit/s |

Ranges report the observed spread across two complete candidate runs;
small cycle-count variations are not physical performance bounds.
Application rates count 6,296 delivered complete L2 bytes (excluding
preamble/FCS) in each direction across eight frames of 60, 61, 62, 63,
1511, 1512, 1513 and 1514 bytes. Time runs from source stimulus start to
last received frame in that direction; includes finite-workload startup
and pacing, deliberate foreign/corrupt RX traffic and app RX backpressure.
All eight expected frames in each direction matched byte for byte, without
wire TX underrun or CRC errors. Rates are not peak or physical line-rate
claims. The 32-bit stream has a theoretical raw beat capacity of 4 Gbit/s
at 125 MHz, not an end-to-end throughput guarantee.

The stalled-RX test retained one of three large frames and the following
valid application command frame, discarded two large frames under congestion,
and received a subsequent recovery frame. Common management responded despite
stalled application RX/TX; a later read also completed during ongoing app TX.
The bounded Wishbone regression tests an eight-cycle timeout with completion
within ten observed cycles, quarantine of the stalled slave and immunity to
late ACK, followed by successful common access. Production default timeout
is 1,024 cycles, not a measured end-to-end response time.

| Physical mode | Existing evidence | Physical throughput |
| --- | --- | --- |
| 10 Mbit/s | 2.5 MHz native mode detector, digital receive recovery, 50:1 reset handshake tested | Not measured |
| 100 Mbit/s | 25 MHz native mode detector and digital receive transition tests | Not measured |
| 1000 Mbit/s | 125 MHz mode detector and digital frame tests; equal-clock synthetic MAC throughput above | Not measured |

Fresh native mode detector transition fixture observed 5,103 system cycles
to GMII-to-MII mode change and 3,065 to return to GMII after the stopped-clock
case; previous MII mode retained throughout the 4,096-cycle stopped RX
observation. These are digital observations, not evidence of physical
glitchless clock switching. No full-stack 10/100 Mbit/s throughput benchmark
is supported by the existing byte-stream PHY model.

### Test-only correction and preservation

The pinned Migen simulator's TimeManager uses integer period//2 for each
half-cycle. The old 11/13 period independent-clock test therefore actually
exercised 10/12 (RX equal to sys). The corrected test uses 12/14 with
sys=10 and passes byte-exact full duplex. No hardware or upstream code is
changed. The instrumentation reuses the existing benches, does not add
hardware counters or a new project, and preserves the ordinary complete
regression entry point. The pristine R5 source passed 50/50 in 35.762 s;
the test-only candidate passed 50/50 in 36.748 s, after four focused tests
passed in 11.837 s. The prepublication repeat passed 50/50 in 35.710 s;
all functional checks passed with small performance sample variations
reported above. Native dependency verification passed in all final runs.
The temporary selector used only during focused testing is not retained
in the candidate or intended for publication.

Only `shared/pmc/tests/test_network.py` differs in the candidate source
before adding this documentation. Production PMC modules, board support,
manifest, builder and selected upstream files remain unchanged. R5
implementation evidence is retained; R7 reproducibility is recorded below.
Independent Codex audit remains required. The R5 physical limitations remain unchanged,
including external electrical timing, clock switching on speed/link
changes, actual startup, ICAP/recovery and RAMB8BWER erratum behavior.
No FPGA was programmed.

## R7 preliminary engineering acceptance

Owner decision, 2026-12-03: accept R6 resource/performance, preserve the
production implementation and proceed through R7. Audited source revision:
[`428833a80d7f9718170b01d3b0ac1608922f76d8`](https://github.com/sirchuckalot/panolab-direct/commit/428833a80d7f9718170b01d3b0ac1608922f76d8).
R7 is preliminary ChatGPT engineering acceptance under the PMC fallback,
not the subsequent independent Codex audit or a physical release.

| Review | Verified disposition |
| --- | --- |
| Requirements and boundaries (R7.1) | The shared Python/Migen core composes one native MAC, hardware ARP/IP/UDP, DHCP lease ownership, Etherbone, fixed identity and bounded logical-slot commands. Application L2 and designated Wishbone access remain optional and isolated; 32-bit native frame contract, no CPU/BIOS or flash controller. The [implementation contract](../../specs/PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) governs the reviewed interface. |
| Source integrity (R7.2) | All four exact pinned snapshot manifests match the retained R5 evidence. The normal resolver verifies 980 selected source files and four licenses; no upstream change since the verified pristine import. |
| Source ownership and reuse (R7.3) | One reusable shared PMC, one board BSP, separate management qualification target and loopback consumer. No reverse dependency on the loopback, Rescue or Anchor. Native protocol engines and existing stream, CSR and Wishbone infrastructure retained. |
| Functional and implementation verification (R7.4) | Fresh isolated regressions and repeated source builds pass as detailed below; retained licensed R5 job results independently retrieved again. No changed synthesis inputs or timing constraints. |
| Evidence consolidation (R7.5) | The owning README retains qualification, reproducibility, actual resources, limits and immutable vendor artifact identities. The existing ledger records the milestone; raw evidence remains private. |
| Obsolete source (R7.6) | No obsolete competing active PMC implementation identified. Redundant R6 candidate already removed; older snapshots and frozen unrelated source remain for their existing owners. R7 audit copies are disposable, never build dependencies. |
| Publication and audit handoff (R7.7–R7.8) | This record and corresponding ledger are published on pmc; the source-build recipe, regression suite, exact pins and known limits are the independent audit entry points. Do not integrate into development or main before review and approval. |

### Fresh isolated source qualification

Executed on the provisioned owner laptop in the existing development
container. Two independent, manifest-selected source trees contained only
the declared project/BSP/shared/platform inputs, the four exact snapshot
trees and license files, plus the canonical policy. Both excluded Rescue
and Anchor; the management-only tree also excluded the loopback project.
The supported registry launcher and project entry points were used.

| Verification | Management only | Application-enabled fixture |
| --- | ---: | ---: |
| Isolated source files (including policy) | 1,016 | 1,019 |
| Complete regression | 50/50 | 50/50 |
| Regression time | 35.472 s | 35.661 s |
| Isolated source builds | 2/2 | 2/2 |
| R5 input manifest differences | R6 README and network test only | Same |
| R5 generated Verilog SHA recovered | Yes | Yes |
| R5 native CSR CSV SHA recovered | Yes | Yes |
| R5 UCF, XST and build script SHA | Exact match | Exact match |
| Original licensed ISE result | Fully routed, zero original TRACE timing errors | Fully routed, zero original TRACE timing errors |

The second source build differed only in generated timestamp comments
and the absolute output path in the project file. The project file
references its own generated Verilog in both runs. Reproducibility was
tested without modifying production code or vendor output: the old CSR
timestamp was recovered by matching its retained SHA-256, then historical
Verilog header/footer comment timestamps were checked against the retained
Verilog SHA-256. The management CSR and Verilog were generated one second
apart; using the CSR timestamp for the Verilog initially did not match.
Restoring only the two historical comment timestamps recovered the exact
original generated Verilog hashes for both configurations. This verifies
content equivalence to the retained R5 consolidated source-build manifests,
not bit-for-bit reproduction of an independently rerouted vendor bitstream.

| SHA-256 of repeated source artifacts with generated timestamps replaced by a fixed marker | Management only | Application enabled |
| --- | --- | --- |
| Verilog | `fd038825f48bdfa0fb02e29a2c7830a44d2ce69c12846d0aa71ad8f0838b7d28` | `9be12ac00060ca69a96d53de7a0db0f76a60395630414382bf19a99af71b08f9` |
| Native CSR CSV | `81e27233952c8f1b5b7d18f1243f64e373fd1c728fd0c413d957dbf15dd91e72` | Same |
| Exact UCF (unmodified) | `7bba2ff0edea96501992fe8550b3a964b61e8cd9d77e412cb3594e6cfb9dd66e` | Same |

The two original ISE jobs and artifact hashes match the recorded R5
baseline. No additional vendor implementation was launched because the
functional generated hardware and constraints are unchanged. The original
TRACE results were independently retrieved; the previously accepted
alternate MII and historical-duty analyses remain historical evidence,
not fresh R7 reruns. R5's board-reference electrical envelope and physical
limitations are unchanged; the sanitized vendor result does not expose
all original warning details or exact hierarchical resource counts.

### Independent audit boundary

The next independent Codex audit must review the published implementation
against the owner-approved architecture and this evidence, reproduce the
supported tests and builds, and identify any demonstrated blocking defects.
The owner and both agents must review and resolve audit findings before final
engineering acceptance and integration. Do not retry Codex merely to test
capacity. Physical startup, external PHY/PCB AC margins, link-speed clock
switching, physical throughput, ICAP and recovery, and RAMB8BWER erratum
qualification remain separately unverified. Synthetic fixture images are
not deployable. No physical FPGA operation was performed.

The resource disposition is closed; further production changes require a
demonstrated defect, not speculative optimization. The existing manifest
version describes the R5 hardware baseline and is deliberately retained;
this milestone does not create a new hardware release or compatibility ABI.
