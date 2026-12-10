# PanoLab Reference Platform (PRP)

The [PRP v1.0 specification](../../specs/PANOLAB_REFERENCE_PLATFORM_V1_0.txt) and [gate/revision plan](../../specs/PANOLAB_PRP_GATE_AND_REVISION_EXECUTION_PLAN_V1_0.txt) govern this project. PRP inherits the PMC baseline at `c1216032cc4bbb9a7807cdfcb8cb871548cd61d6`.

The recovered source checkpoints below are cumulative; the published source baseline is the PRP-5/R5 registered-memory candidate. The offline reference timing results for the subsequent banked-memory and UDP receive integration are recorded below. Physical qualification remains open.

## PRP-2 — live laboratory access

The [platform USB integration](../../docs/ARCHITECTURE.md#transparent-development-usb-forwarding)
is operational: the existing modern dev container exposes the owner-selected
programmer and normal authenticated remote compilation and USB access work
together. Stock utilities remain unmodified. A powered target scan returned
raw IDCODE `0x3401d093` without a USB transfer error; stock openFPGALoader
does not recognize that IDCODE, so this is not complete chain qualification.
Use the [operations guide](../../docs/GETTING_STARTED.md#modern-container-jtag-source-and-owner-local-qualification)
for remote diagnostics and the PRP gate plan for identity, recovery,
flash geometry and same-unit backup acceptance. Do not treat USB connectivity
as completion of PRP-2/R1–R5 or authorize deployment of offline fixtures.
All routine investigation and builds occur inside dev with outputs in
`/repo/build`; no alternate source tree or driver fork is required.

## PRP-2/R3–R5 — physical JTAG and SPI acquisition evidence

An owner-authorized stock `xc3sprog` scan identified XC6SLX150, raw IDCODE
`0x3401d093`, IR length 6. The Pano-specific volatile bridge enabled direct
SPI JEDEC interrogation and two matching full 16 MiB reads. Flash JEDEC
`20 20 18` identifies M25P128 with 256-byte pages and 64 256-KiB erase
sectors (datasheet-derived, not tested by erasing). See the [BSP physical
access notes](../../boards/pano_g2_rev_b/README.md#physical-access-and-recovery-qualification)
and [readback procedure](../../docs/GETTING_STARTED.md#pano-g2-spi-readback).
The acquired address contents differ from the historical stock map; board
revision, factory identity, protected-region reconciliation, recovery
restoration, actual allocation envelope and independent audit remain open.
Do not treat this matching readback as authorization for persistent writes
or as complete PRP-2 gate acceptance.

## PRP-2/R2 — offline configuration source checkpoint

The build-time MAC allocation helper preserves the factory management address, validates 48-bit unicast arithmetic and explicit overrides, and checks supplied network inventory for conflicts. It has no hardware access and does not discover or authenticate a device. Run the standalone regression on the laptop:

```sh
cd projects/prp
python3 -B -m unittest -v test_device_config
```

Ten tests passed on the laptop before publication, covering normal allocation, carry, invalid and duplicate addresses, explicit overrides and conflict detection. Source SHA-256: `bc614a9f712e29ee65f1783c20637fafbfc53ea8a3bd6fc87633a989c13a74ea`; test SHA-256: `307297d22afcc2002aa3285647d2b912560a120c05c54274a177c55ae4c7c9dc`.

This owner-directed revision recovery checkpoint is authoritative for the offline helper only, not PRP-2 gate acceptance. Device identity reconciliation (R1), actual factory address and isolated LAN verification (R2), JTAG/recovery, flash geometry and backup (R3–R5) remain open. No device-specific data or programming authority is included. The product build manifest and native integration are PRP-3/R1 deliverables; no FPGA build is represented by this checkpoint. Independent Codex review remains required. Later private candidates are not authoritative until reconciled and published.

## Platform production-source consolidation (2026-12-10)

All three combined PMC-bearing reference images inherit the Rev B
[forwarded GMII clock correction](../../boards/pano_g2_rev_b/README.md#production-gmii-forwarded-clock-phase-correction-2026-12-10)
through the common BSP attachment. The normal project manifest and build
entry points contain no exploratory JTAG/LiteScope gateware or diagnostic
build modes. The standalone regression suite remains a host-side
verification asset.

For source generation using an actual board identity, `--device-config`
accepts the existing privately prepared, permission-restricted device
configuration under the ignored build root. It validates the target,
identity and MAC allocation, and must not be combined with the synthetic
ICAP fixture. Slot 0 and 1 use the normal `build --slot 0/1` entry point;
Slot 2 uses the normal `soc-management-build` or `soc-terminal-build`
entry point with its verified BIOS inputs. Actual-device output is still
an unqualified volatile candidate; ICAP is inhibited. Do not publish the
device configuration or generated artifacts containing private identity.
New routed-image timing checks and deployment admission remain separate.

## PRP-3/R1–R4 — recovered common integration and offline Slot 0

The canonical source tree owns the common management attachment in `boards/pano_g2_rev_b/bsp.py` and the PRP fixture generator and manifest here. Shared PMC production and all four inherited upstream snapshots remain unchanged. The rejected exact RX placement and later Slot 1/2 application modifications are excluded. The recovered BSP SHA-256 is `e1d95773d5c012ab04e9ad1946d3825f436ce011a073d73b9c0c1191a3e109cd`, identical to the historical common-integration record.

From the repository root in the normal modern laptop container:

```sh
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py test
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py build --output /repo/build/prp-slot0-build
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py build --output /repo/build/prp-slot0-icap-build --icap-fixture
```

Use fresh output directories; no generated files belong in the source tree. Four pinned dependencies verified and 50/50 functional/admission regressions passed on the laptop in 35.706 s. Both source builds passed, and their complete Verilog, UCF and CSR maps matched the earlier RX-region builds after excluding only exact LiteX timestamp lines (UCF byte-identical). The earlier routed fixtures are jobs `1796420010578787834` (ICAP disabled) and `1796419721011194879` (ICAP enabled). Their retained reference timing evidence passed the four-view checker, as recorded in the existing board documentation and ledger; no new vendor routing was performed and no bitstream equivalence is claimed for a new route.

This is an owner-authorized offline source checkpoint, not physical acceptance of PRP-2 or PRP-3. Both configurations are synthetic and non-deployable. Actual identity, physical programming/recovery, PHY behavior, complete routed qualification for an actual deployment image, and independent Codex review remain open. PRP-4 and later sources are not included in this checkpoint.

## PRP-4/R1–R3 — recovered offline video reference (Slot 1)

The board video adaptation is the exact earlier pre-terminal implementation (SHA-256 `3926101b128d77e69b4378637349f60b5ca13406b333ce9d9eb6736e52b36e28`), excluding Slot 2-only terminal CDC. Native LiteX timing generator and color bars remain unchanged. The 800x600@60 Hz mode uses 40 MHz video and 90-degree forwarded clock, with provisional transmitter identity and startup settings. From the repository root:

```sh
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py video-test
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py video-build --output /repo/build/prp-board-video
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py build --slot 1 --output /repo/build/prp-slot1-build
```

The laptop passed 8/8 video tests (2.510 s), 50/50 management and admission regressions (36.276 s), standalone video elaboration and combined Slot 1 source generation. Combined Verilog and CSR match the retained packaged Slot 1 source excluding exact generated timestamp lines; UCF is byte-identical. The standalone video build has generated hierarchy differences from the earlier standalone fixture; its historical routed evidence applies only to that earlier exact artifact. Retained original routed Slot 1 job `1796421782491892885` passed all four applicable PMC reference views; mapped DDR/reset scope evidence is retained. No newly routed or physical acceptance is inferred. Receiver falling-edge timing, electrical and physical display checks, device-specific identity, PRP-2/3 physical dependencies and independent Codex review remain open. No Slot 2 source included. All fixtures are non-deployable.

## PRP-5/R1–R2 — recovered independent native SoC and BIOS

The existing project entry point now admits eight already-approved immutable upstream snapshots, with no change to upstream or PMC production files. Native LiteX SoCCore/VexRiscv standard at 125 MHz, 64 KiB ROM, 16 KiB SRAM, 128 KiB main RAM, native UARTCrossover and two native CPU bus masters elaborate independently. No remote access adapter, terminal or timing experiment has entered this checkpoint. The guarded BIOS overlay is a build-output-only derivative of the previously reviewed six-input Rescue overlay, with no runtime dependency on frozen Rescue.

From the repository root on the laptop:

```sh
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py soc-build --output /repo/build/prp-native-soc
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py bios-build --output /repo/build/prp-native-bios
```

Use a fresh output path. The builder records the exact firmware artifact hash map in source-evidence.json (firmware.artifact_sha256). Supply that recorded JSON object to the same entry point's bios-sim mode with --bios-evidence pointing to the verified BIOS build and --output pointing to a fresh simulation directory; the simulation validates those hashes before running. No generated output is source.

On the laptop, SoC elaboration and fresh BIOS compilation passed without compiler warning/error lines. The 23,500-byte BIOS binary SHA-256 `2dcf65e6e16658a90e222c11032ba2d47c354ed7031b0d9406885a31d332fb82` exactly matches the earlier verified binary. ELF hash differs from the historical build, not a reproducible ELF claim; verified distinct RX and RW load segments, no RWX, entry point 0, exact 16,384-word initialized ROM and matching generated historical CSR/register/memory/core maps. Native compiled Verilator two-state simulation at ideal clock/reset passed ROM/SRAM/RAM boundary access, BIOS CRC and full 128 KiB memory self-test, 841 output bytes. All 50 inherited management/admission regressions passed (36.564 s). Retained evidence in /workspace/prp-recovered-bios-4890c32/source-evidence.json (SHA-256 `eb7132d15d41f1af726d1f4084354e721c5943034890cd46050990d3f5b947b7`) and /workspace/prp-recovered-bios-sim-4890c32/evidence.json (SHA-256 `92d99458dc8460a9e88830d7777f5838ade59c7b81d4b6833ebd3adb01bc1f99`).

This independent source and simulation checkpoint does not qualify the combined PMC/SoC design, timing, console access, terminal or physical operation. R3–R5 and earlier physical dependencies remain open; Codex independent review is pending.

## PRP-5/R3 — recovered bounded UARTCrossover source

The recovered native UART window maps five generated crossover CSRs at byte offsets 0x800–0x810 through the unchanged PMC application boundary. A native CSR-local Wishbone arbiter prevents the host window from becoming a CPU memory-bus master. CPU address map, firmware and upstream components are unchanged. The BSP optional application-bus connection is the exact historical version (SHA-256 `120bf95f7dfe722e6399189e73440511cb8688663b62c5151e849e23354d9476`); the UART window SHA-256 is `e747526bb799bff23e0790939ad0cbe62000896ac7f2048a07c13cdcbc2ad9f0`.

Use the declared entry point with uart-test, soc-management-build and bios-csr-sim modes. The latter two require fresh output directories, verified BIOS evidence and the recorded firmware artifact hash object as described above. Five UART regressions passed in 24.805 s: full byte range both directions, denied addresses/accesses, saturation/order, concurrent access, stalled application quarantine and actual native CSR map. The combined headless source build passed; actual VexRiscv BIOS simulation through the restricted PMC CSR/router fixture passed denial/isolation checks, CRC and full 128 KiB RAM test (841 bytes). All 50 inherited management/admission regressions passed (36.203 s). Both Slot 0 variants and Slot 1 were regenerated; all HDL/CSR maps match the recovered earlier builds except exact timestamp lines, UCFs byte-identical. Evidence: /workspace/prp-recovered-slot2-headless-4173937/source-evidence.json (SHA-256 `2301e5325cd83642076d361eb74d5818b3ff68c5d9ecf18ee9a289f1d75b0174`), /workspace/prp-recovered-slot2-csr-sim-4173937/evidence.json (SHA-256 `e9d1ea1288d5168a665e90909819bd220f663f23619a832576a3b90826816333`).

This is a source/functional checkpoint, not physical Ethernet, interactive console, combined timing, terminal or independent acceptance. No registered-memory or terminal timing trial is included in this revision.

## PRP-5/R4 — recovered native physical terminal integration

The native LiteX VideoTerminal and native UART byte-tap CDC mirror are recovered into the canonical project. The exact Terminus 4.49.1 font is a separately published immutable upstream snapshot (FreeBSD revision 8859960436f5727f163a7b3468e08710c5e6d874; original BDF Git blob ca0c45aba124750720dc9c36adc1fb68dc6d20a5, OFL-1.1 and AUTHORS preserved). The [registry](../../third_party/registry.toml) verifies all nine selected snapshots; no implicit font download or modified upstream source. The display is observational and never supplies backpressure to the remote UART.

Use the normal project entry point with terminal-test and soc-terminal-build (fresh output and verified BIOS evidence/hash map as for soc-management-build). Both terminal tests passed in 17.878 s: native terminal text storage and 512 bytes of binary UART delivery while display FIFO saturation was observed. The combined source build with actual native SoC, PMC, UART, terminal and shared video adapter passed with unchanged generated CSR map; 15 artifacts retained. All 50 management/admission regressions and eight video tests passed again (36.648 s and 2.550 s). Source-evidence.json in /workspace/prp-recovered-slot2-terminal-4e443c7 has SHA-256 `62bd1ae489422b2e39c1af6b79c49dfecadf15810b92b4fdf61a73df67bbb3e1`.

This R4 functional/source checkpoint excludes later timing-specific memory and Gray-pointer adaptations. It is not a routed or physical qualification of Slot 2; the earlier failing combined routes and their evidence remain preserved for R5 diagnosis. Physical terminal behavior, receiver margins, interactive software loading and independent Codex review remain open.


## PRP-5/R5 — recovered registered-memory timing candidate (timing open)

The owner-directed source recovery selects the earlier registered native-memory
response and terminal Gray-pointer adaptation, not the later readback experiment.
The complete generated Slot 2 Verilog matches retained job 1796431554275610893
after excluding only exact generated timestamp lines (normalized SHA-256
`a06da2e0953057b8c4db34c4077e71ab04213b6260d291d0c455e844f44063b0`).
UCF SHA-256 `9cc71ae6e4d225b001bc6ed7e5a9df5216205db62c1dc189b24dce15ceeda903`
and all six initialization files match byte-for-byte. The three CSR CSV maps
match except timestamps. This establishes regenerated source equivalence,
not identity of the reconstructed Python text or a new routed artifact.
The inherited PMC and upstream source snapshots remain unchanged.

The registered adapter captures the response only for an active transaction,
returns it in RESPONSE, and preserves byte enables and abort/drain behavior.
Terminal first-stage Gray-pointer crossings receive narrow 4 ns DATAPATHONLY
bounds on nine source and first-stage bits in each direction. The board
checker adds a terminal-specific profile; mapped connectivity/reset scope
and all applicable timing checks remain required.

The final canonical candidate passed all 50 management/admission, eight video,
five UART, ten device-configuration, two terminal and eleven timing-checker
regressions, and the registered-memory single-beat test (seven transactions).
Both native VexRiscv compiled simulations passed BIOS CRC and the 128 KiB
memory test (841 bytes each), with independent memory-boundary and restricted
CSR-only fixtures. Both Slot 0 variants and Slot 1 regenerated equivalent
HDL/CSR maps (timestamps only) and byte-identical UCFs. Nine pinned
dependencies verified.

Retained evidence (SHA-256):
- `/workspace/prp-recovered-slot2-registered-a90daaf/source-evidence.json`:
  `8680e0958d941dd2bfee33982fc168015b6412bcf35e8c0cfecfe1b891f01979`
- `/workspace/prp-recovered-registered-memory-sim-a90daaf/evidence.json`:
  `781178cb2825bcba3507377043722bb994ccf48bd24ac81609b98973d40ed3be`
- `/workspace/prp-recovered-registered-csr-sim-a90daaf/evidence.json`:
  `c6d258e7e811dbcecc168f87ec6aff3136c048a83212a32b96807e8b3da6cab9`

Use the existing declared entry point for memory-test, terminal-test,
soc-terminal-build, bios-sim and bios-csr-sim; the existing board checker
regression command is unchanged. Generated products belong outside the source
checkout and are not additional source trees.

Historical job 1796431554275610893 reported 134 timing errors (130 system,
two TX, two RX input), setup score 54430, hold score 0, system minimum
period 9.993 ns. Its original NCD, PCF, TWR and bitstream digests are:
`ca28cd8728108a8d4f1c615af9f04b829374e4b63004ab8c5ab8f37b98280d5b`,
`95389191e56619bdc314b10995dfd3a0590409617161c94d6d05b04eff185410`,
`5e3e776d4904bfb9991ecfa0e66030a993ce590decacb628e980b4aeb040f191`,
`334b269f29a73333c5bbe59e018e6e71627d95bd38fcd7b19173718b9bd929b7`.
The later readback trial (1796442060435764483, 315 errors) and rejected
62.5 MHz clock experiment are excluded. Both 125 MHz clocks are retained.
No new vendor route or physical operation was performed in source recovery.

The authoritative implementation is now the canonical published PRP branch;
the old private source tree and loose source backups have been deleted at the owner's direction. Historical generated artifacts and reports are evidence only, not build dependencies. All source changes now occur in the single canonical checkout under the owner-directed PRP single-source policy in AGENTS.md.
R5 timing diagnosis has identified all three failing groups, but not
every individual failing path. Live native diagnostic job
1796525898646202736 recovered the two missing RX setup violations:
eth_rx_data<6> -> capture_rx_data_6 and eth_rx_data<2> ->
capture_rx_data_2, each -0.001 ns. The total remains 134 errors
(130 system, two TX, two RX input). Worst observed system RAM response
slack is -1.993 ns; worst TX CRC slack is -0.176 ns. Twenty-two negative
samples were recognized, including both RX failures, with zero unparsed
negative RX headers. The four original hashes remain unchanged.

The [native timing-interface refinement](../../docs/TOOLCHAIN_MCP_CONTRACT.md#bounded-same-route-reference-timing)
is live verified for original identity, digest rejection, licensed
diagnostic execution, stable evidence reads, cancellation and restart
persistence. Fresh non-deployable Slot 0 implementation
1796526066408510953 and native reference analysis 1796527470597962618
passed all four reference views; exact artifact identities and
metrics are in the toolchain contract. That is a tooling qualification
fixture, not a physical product gate or acceptance of all vendor warnings.
The owner-directed generic q1 runtime diagnostic candidate passed source
tests, both updated image builds, coordinated refresh and live queries
1796528459059302543, 1796528480911360150, 1796528503457289399 and
1796528530053533039. Runtime endpoint, clock, constraint, depth, signed
slack and paging selections worked without intervening image or source
changes. Both original artifact identities and prior reference evidence
were preserved. Independent Codex revalidation remains pending.


### PRP-5/R5 offline reference timing closure

The candidate on PRP base `b4cf81259058ce22fab94c5098cede63b93b52ca`
retains Standard VexRiscv at 125 MHz and one 128 KiB main RAM region.
Four native 32 KiB SRAM banks capture their replies before the return mux.
A native LiteX UDP receive buffer registers the complete beat and backpressure
in the existing PMC domain, with the existing per-port buffers retained.
The integration adds no clock-domain crossing. Slot 2 uses
`ise14-implementation-litex-t4` (MAP `-t 4`), while the simpler fixtures
use `ise14-implementation`. The reference timing constraints are unchanged.

| Fixture (ICAP/video/terminal) | Immutable stage | Implementation job | Same-route reference job |
| --- | --- | --- | --- |
| Slot 0 (`000`) | `prp-native-timing-fixture-21dbd97aed79` | `1796579306428668342` | `1796579453635956412` |
| Slot 0 ICAP fixture (`100`) | `prp-native-timing-fixture-10285db9c6cf` | `1796579511623993443` | `1796579676048259069` |
| Slot 1 video (`010`) | `prp-native-timing-fixture-dd2d61d4ce3e` | `1796579726045653079` | `1796579906640284880` |
| Slot 2 video and terminal (`011`) | `prp-slot2-r5-091963e1d5bf` | `1796578789147639984` | `1796579201404682725` |


The four views for each route (original, design duty, MII and MII duty)
reported zero timing errors, zero setup and hold scores, and zero RX hold
errors. System and RX input setup slack stayed the same across the four
views of each route. Original-report path counts and slacks follow.

| Fixture | System paths / slack (ns) | RX input paths / setup slack (ns) | RX clock paths / slack (ns) | TX clock paths / slack (ns) | 125 MHz reference paths / slack (ns) |
| --- | --- | --- | --- | --- | --- |
| Slot 0 | 507,164 / 0.317 | 10 / 0.005 | 25,295 / 0.400 | 10,696 / 0.499 | 7 / 6.448 |
| Slot 0 ICAP fixture | 514,762 / 0.335 | 10 / 0.002 | 25,295 / 0.465 | 10,696 / 0.416 | 7 / 5.813 |
| Slot 1 video | 516,483 / 0.338 | 10 / 0.001 | 25,336 / 1.294 | 10,824 / 1.101 | 14 / 5.988 |
| Slot 2 video and terminal | 837,034 / 0.059 | 10 / 0.004 | 25,856 / 0.620 | 10,724 / 1.695 | 14 / 5.911 |


The ICAP fixture reported 17 ICAP nets with a 1.926 ns maximum route.
Slot 1 and Slot 2 reported 17 video C0 outputs each, with 2,938 and 35,434
video paths and 17.333 ns and 12.969 ns slack, respectively. Slot 2 checked
nine terminal Gray first-stage paths in each direction. The maximum delays
were 1.293 ns system to video and 1.587 ns video to system against a 4 ns
bound. Across the four fixtures the report-only GMII skew was 0.075–0.085 ns
over ten paths each. The MII input period grouping can report zero direct
paths. The reference checker verifies the actual MII outputs.

<details>
<summary>SHA-256 identities for the four exact routes</summary>

The [board checker](../../boards/pano_g2_rev_b/timing_check.py) digest was
`6085c367183fc0423133a3f9f5d91700a8126e743fd750486447d49b930be9a5`
for all four references.

**Slot 0**

- `design.ncd` `b06605b05a3881c929770bd4ed85b4cd4258dd2dda5248b041d39988fb698d42`
- `design.pcf` `1586953bd3803c1a36cb1f263fc1c9f24be33826720a36aaba8448aa82f6d0e6`
- `design.twr` `671749f57259c8e2816a8e40397846648774bfc81be0bc75e1cc6bc8e94703e1`
- `design.bit` `883df7666d6f3abc3cb58edf796d5bbefc7a39fa113fa3a7c5f8f4b807dc07d6`
- `design-duty.twr` `69ebf63f45e57f07b5c144afe07c03703220435f6d204c46c8daa72479db2e1e`
- `mii.twr` `1362bfbd907402752f965fdfb10871c85c4894d5a5f29f7555dacd829592b0ce`
- `mii-duty.twr` `fc3e5994753f33705ae141de08f88d0c3738747daef4b0d913cdeaba2ef1741f`

**Slot 0 ICAP fixture**

- `design.ncd` `8d96cfcb0fccf110540c614261f77178ad5d47064ecb8f4fb4d77a2c423bf83d`
- `design.pcf` `36ba84636bc4fb74bcf5512e06dd3e9fb075f9faea3a5f8a7045f44383fd058d`
- `design.twr` `27e4a5697e34fd8e35ca5b88bfd5d56574af0167732e973d0d17dbc4b49f8aae`
- `design.bit` `e24d940a5e6eab4c9eb2c1a527b95ad8fbc7586306ce7b4c51e076dd5daaf01b`
- `design-duty.twr` `b5a32ab375ca187861b63e0a418628c09fab988a8e476e74ef18452caee3fc05`
- `mii.twr` `4392b2a89127fc8d4827e882ef2a0f538c74305e47b1a7db8b25685ddbdb8072`
- `mii-duty.twr` `d54be1fe0460ceea3db1e89f90b32693c1a4c73442a6db9476fe2d330e7ee020`

**Slot 1 video**

- `design.ncd` `96fffaa8c33f82fb4d86b808cc3ce1afdbded5e8bcb9f7d8b700ae064eff4542`
- `design.pcf` `3e1e5b5f706186a291c7729012d315b7ead7a990148f5a9c2026d8b808c5dfe2`
- `design.twr` `26df7a54109ff719d8809e75149bd4407cce6757d52662b2895e8a43f1055d28`
- `design.bit` `18085847f4aec26cec1cc7f1931d9377d756dbb1078954ff0b65ea77e4e2ecb7`
- `design-duty.twr` `f35fa37d73659937f1542d76a0fac8a803e349b88e6f9213124ee20affa2397a`
- `mii.twr` `2d40a55ed987c7c823afcd3a92b6dbe35270793991ceda2b1db23264b825550e`
- `mii-duty.twr` `caf1dc89639ab229b035958793582d5597e20019af38620bc0019fdffd2714ef`

**Slot 2 video and terminal**

- `design.ncd` `6f3d4b3e6bc99ab2364b669196208487f06562bb1622bd1f3622bbb4f0f4aa9d`
- `design.pcf` `d119c75f0233fe4268d616fa54a29f25c65688a8d7b0837382849d3b3c9575e6`
- `design.twr` `396568e8f6b3950fac3221c5992f7b059afb949e1b15a62486be5c06956051c9`
- `design.bit` `c0a8589c80982d1f9895cdcfbfa0e8ea2b720a920726d248a202b6690e57c0ec`
- `design-duty.twr` `648802d34972efcaca0d2d87905cc388b0363a50e8d52bcb14cc11a8cf304e68`
- `mii.twr` `72ca9ba70676673ada2b639f6b506ad108eca0fd35853013a72f4c8e22ca1a54`
- `mii-duty.twr` `9c08582133ba019c6c51c3436b2553646f9fd4d393a320a4609abe0400fd1373`

</details>

The route identities and four-view results came from authenticated native
Manager/worker responses collected and cross-checked by ChatGPT after the
owner's guarded refresh. Codex reviewed the retained compact record
(SHA-256 `270a100c82c568c47a54d5b414ea9af8bd8e67fe0da273c89eb501b13cdef9a9`)
and independently matched the local checker and retained Slot 1 and Slot 2
stage inputs. The two Slot 0 immutable stages are identified by ChatGPT's
staging records. Use native identity and timing evidence for the Slot 2
profile. The deployed legacy broker needs a separate update to summarize it.

The PRP source registry verified all nine pinned components. The staged
Standard CPU matches the pinned source and both banked BIOS simulation
records. Slot 2 retained the banked UCF, CSR maps and nine initialization
files. Retained regression evidence records the banked Wishbone checks,
native and CSR-local BIOS startup and RAM self-test, 51 PMC tests,
two terminal tests, five UART tests and eight video tests. Placement-profile
tests are recorded in the prior Codex handoff. The successful worker and
Manager Go tests and authenticated refresh are owner-supplied results.

These passes cover static board reference timing on these exact routes
with synthetic fixture identities. RX input setup margins are 1–5 ps.
Video DDR falling-edge and receiver/PCB margins, mapped preset scope,
terminal Gray second-stage connectivity and reset/CDC behavior, and
resource utilization require separate evidence. Physical qualification
of the real images and full PRP-5 acceptance remain open.
