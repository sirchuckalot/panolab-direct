# Documentation consolidation

Plan ID — `documentation-cleanup`  
Status — Planning / Draft R3

## Objective and authority

Consolidate the current documentation, preserve applicable requirements and unique engineering evidence, and make ownership and verification visible. This draft proposes documentation migration only. The owner authorized Codex to draft R3 in this plan only, with independent ChatGPT review followed by commit and publication by ChatGPT. Owner approval of an exact published plan and explicit execution direction are required for cleanup. Slot 0 flash programming and its qualification belong to the separate [Slot 0 flash initiative](../slot0-flash/PLAN.md).

Use the canonical checkout and the [engineering policy](../../../AGENTS.md). Scope excludes functional code changes, hardware access and programming, synthesis and deployment, infrastructure and access-control changes, new tools or dependencies, branch creation or promotion, and execution push until specifically authorized. Preserve `third_party/`, frozen `projects/rescue/` and `research/pano-stock/` in full, including licenses, provenance and the historical SVG. Preserve root and bridge licenses and machine-consumed text byte-for-byte. Review embedded documentation only for affected references and contracts.

## Inputs and provenance

The December read-only audit job `10ca36f4dcbd46c898cb3138d5ca5df2` reported clean published `platform` at `ea1affb36373d24b30f95f129be65ccf356beccd`. Reuse `build/documentation-audit/report.md`, `spec-consolidation-review.md`, `inventory.tsv`, `link-audit.tsv` and `reference-audit.tsv`. The later spec review supersedes the earlier conservative retention and zero-rename proposal. The R2 planning baseline was clean published `platform` at `588ff79ad9f3551ac99fee5eafc56536d89c3c82`. The published comparison shows one intervening commit, limited to AGENTS and the five plan registry and initiative records. ChatGPT verified the clean, published R3 planning baseline as `platform` at `27e7f661e6e8a665891c07affab2415b33e84455`. Execution baseline and approval remain pending.

The audit screened 202 first-party text files and inventoried 126 entries (50 standalone and 76 embedded). Its initial dispositions were 17 keep, 103 preserve, five retire and one merge. Protected inventory counts were 5,913 upstream files across 13 component directories plus the registry, with 16 provenance manifests, 452 frozen Rescue files, and 22 stock research files. The link table has 624 data rows, including 368 OK, four unchecked anchors, ten stale anchors, and 242 unverified external targets (24 pinned and one branch target among them). No missing local paths were reported. The reference table has 743 data rows and includes ambiguous literals. Check affected references, globs, manifests and external consumers individually.

Pin original clauses to `https://github.com/sirchuckalot/panolab-direct/blob/ea1affb36373d24b30f95f129be65ccf356beccd/<original-path>` with original line ranges or headings after verifying their bytes. The review matched five PMC contract input fingerprints. The current and audit-pinned concise Direct v1.0 bytes both hash to `912c31cdbda2c0c8aece80ef80f4ba81d2e23d6270782047b3fc2351f0bd5df5`. The PMC contract cites `b142a02538b924079b7dc6887b75e53f6520ff04335f552ba5d60d78491e9e5b`. The audit-pinned blob ID is `0f4295079e10f9c21b82724e3469bbbdba61d9ce`. Trace the cited input before modifying attribution. Preserve distinct historical digests with their verified revisions and bytes.

## Architecture foundation

Draft R3 defines the boundaries that the documentation must explain. Existing contracts, source and historical evidence establish the baseline. Proposed interfaces and policies below require separate approval and qualification before implementation. The R2 destination inventory follows this foundation and is provisional.

### Device management and application attachment

The stable, reusable PMC is CPU-less and uses one shared physical MAC/PHY path. It owns the hardware ARP/IPv4/UDP and DHCP management path, bounded native Etherbone, immutable build-time management MAC and board/image/slot identity, the interface-version ABI and the logical reconfiguration command. The common CSR bank stays private. Management is mandatory in every compatible configuration; there is no CPU, firmware, general network stack, reset controller or flash manager in the PMC. Host tools use the generated map, check compatibility and verify the physical unit before mutation and after reconnect. Bound rediscovery and verify destination identity and application behavior separately. Invalidate stale maps and sessions after reconfiguration and reconcile ambiguous commands before any deliberate retry.

Each image may independently include either, both or neither of the two native 32-bit application attachments (DOCS-03).

- A designated 32-bit Wishbone slave window gives the host bounded, image-specific read/write access through Etherbone, not an application-master path into the common PMC bank. The application owns slave decode, native adaptation and the resources behind the window. Keep bounds, finite completion, timeout and isolation at the management boundary. Whole-SoC bus access, unrestricted raw flash access and a common debug controller are outside this contract.
- A secondary L2 stream uses a distinct build-time assigned unicast MAC address and native 32-bit RX/TX frame endpoints through the shared physical MAC. The application owns its network adapter, MAC usage, IP/DHCP, protocols and any driver or width/clock adaptation; the PMC does not enforce the application TX source MAC. Preserve frame admission, byte lanes, discard and backpressure semantics from the joint amendment. Management has priority at frame boundaries; no lossless application service or symmetric fairness is promised. Shared MAC restart on management lease turnover can interrupt application traffic.
- Omit unused attachment resources at build time. Preserve management when either path is absent, congested or under application reset. Verify each selected composition and preserve open isolation and physical acceptance gaps.

Application reset, native LiteX CPU hold/release, bounded SRAM/DDR access, UARTCrossover, native BIOS Serial Flash Loader (SFL), LiteScope, video/input and other virtual I/O are application-owned uses. App-only reset leaves PMC and FPGA configuration running. Direct Etherbone/Wishbone transfers to an explicitly mapped memory slave do not require a running CPU; memory initialization, execution handoff and reset remain application responsibilities. Alternatively, a running CPU can load RAM via native BIOS/SFL through remote UART. A Linux application owns its CPU, RAM, boot firmware, network adapter and stack; no Linux-specific PMC feature is required. These are optional capabilities, not claims of implementation or qualification. The retained PRP demonstrates three configurations: Slot 0 PMC-only, Slot 1 CPU-less color bars, Slot 2 native LiteX CPU/BIOS, RAM, video terminal and a five-register UARTCrossover window. Neither reference application uses the optional L2 attachment or a direct memory/reset aperture. Historical Slot 2 hybrid UART loading and RAM execution demonstrated a 331-byte payload and five successful challenges with concurrent PMC access, but two of four RAM banks failed and full native SFL remains open. PRP is a reference example, not the limit of the architecture; retain independent PMC qualification of both optional interfaces, and distinguish outstanding existing PRP acceptance obligations from any new proposal to extend examples.

Requirements and source · [PMC contract and joint amendment](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md), [application integration §§5–20](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt), [original Direct owner input §5](../../PANOLAB_DIRECT_owner_input_v1_0.txt), [host interface §§10–19](../../PANOLAB_HOST_INTERFACE_MINIMAL_SOFTWARE_ARCHITECTURE_V1_0_FINAL.txt), [management bounds](../../../shared/pmc/management.py), [Slot 2 composition](../../../projects/prp/qualification.py). Evidence · [PRP](../../../projects/prp/README.md) and [PMC engineering acceptance](../../../projects/pmc/README.md#r7-preliminary-engineering-acceptance).

### Logical reconfiguration and physical ownership

The BSP owns PHY timing, physical clock/reset adaptation and sampled button semantics. Rev B uses PHY-derived 125 MHz for PMC and an 8-bit physical interface. Preserve a vendor-neutral logical FPGA configuration/reconfiguration boundary; ICAP is the Xilinx implementation, not the common architectural name. Other families may provide native remote-update mechanisms and require their own BSP qualification. The Rev B backend maps logical slots through the validated board layout to the existing single Spartan-6 ICAP sequencer. The current slot requests full reload and Slot 0 is the recovery target, not necessarily physical flash address zero. Unknown targets or an absent qualified map inhibit launch. IPROG triggers a native configuration-engine read and full fabric replacement, including PMC. The host CSR request supplies no completion or health acknowledgment. Same-image reload needs independent restart evidence.

Propose an optional trusted local logical-slot request with a grant on backend capture, independent of DHCP. Use one admission point and the existing backend for host and local requests, with deterministic arbitration and reset-safe request/target handling. A shared interlock must exclude launches during flash ownership, erase/program, verification, metadata commit or an unsafe bus state. Reset or uncertainty must leave launch inhibited until safety is established. Keep the existing host wire ABI, including CSR semantics and remote lease admission. The local request and interlock are open design work. The proposal uses the single existing reconfiguration controller and preserves the common interface.

The grant records capture of the request and slot together. Destination identity and application checks establish completion. Clear unaccepted requests on reset or inhibit and require a fresh request before another attempt. Arbitration priority and the exact handshake remain for design review.

Distinguish a physical configuration reset from a PLL or fabric reset and from the sampled maintenance input. Qualify those effects on Rev B. Other BSPs must establish their own reset, configuration timing and recovery behavior against the logical contract.

Requirements and source · [PMC contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md), [common registers](../../../shared/pmc/registers.py), [PMC composition](../../../shared/pmc/core.py), [Rev B BSP](../../../boards/pano_g2_rev_b/bsp.py). Evidence · DOCS-04 and the ledger section “Platform production source consolidation.”

### Flash access and retained deployment

**DOCS-06 · Flash paths.** Source-backed external programming and native configuration, with proposed bounded in-system ownership.

```mermaid
flowchart TD
    H["External openFPGALoader"] -->|"JTAG loads temporary fabric"| J["SRAM SPI bridge replaces PMC and app"]
    J <-->|"Provision, recover or read back"| F["Board configuration NOR"]
    P["Power-on or qualified configuration reset"] --> C["Native FPGA configuration engine"]
    R["PMC logical-slot request"] --> B["BSP vendor reconfiguration backend"]
    B --> C
    F -->|"Native SPI configuration read"| C
    C -->|"Load complete image"| I["PMC and application"]
    H2["Host via existing PMC attachment"] -.-> A["Proposed Slot 0 application"]
    A <-->|"Bounded access under flash and launch interlock"| F
    A -.->|"Proposed local request and shared admission"| R
```

The temporary JTAG-to-SPI bridge supports blank-board provisioning and independent recovery. Loading it into configuration SRAM replaces the entire running design and requires no functioning PMC or application. Native startup is performed by the configuration engine before any PMC or application exists; warm logical-slot commands reach the same engine through the BSP. The configuration engine reads the selected SPI image; it is not a general PMC flash data path. A future Slot 0 image may program via its own bounded flash controller and selected application attachment. These are separate paths with exclusive flash ownership where they share the device.

Requirements and source · [native loader acceptance](../../PANOLAB_OPENFPGALOADER_EXECUTION_PLAN_V1_0.txt), [bridge operating profile](../../../boards/pano_g2_rev_b/spi_bridge/README.md), [BSP](../../../boards/pano_g2_rev_b/bsp.py), and the [separate Slot 0 planning initiative](../slot0-flash/PLAN.md).
Evidence · On the retained PRP deployment, external programming targeted 51 of 64 erase sectors across three slots, 17 sectors each. The confirming full 16 MiB readback matched the expected image and verified protected extents after an initial discrepancy whose cause remains open. Cold Slot 0 entry and all six directed transitions were observed on that deployment (DOCS-04). Those results leave fresh routed-artifact closure, forced fallback, same-image reload, in-system programming and final application qualification open. The retained layout has 64 erase sectors of 256 KiB and 256-byte pages. Slot 0 starts at physical byte zero on this retained direct-start deployment; this is a BSP/layout decision, not a universal rule. A vendor-native startup header may select another initial image on a qualified target, but no new header or layout is proposed here. In-slot padding and untouched sectors retain their existing ownership. The observed map grants no new allocation. [Evidence ledger](../../../docs/EVIDENCE.md#platform-production-source-consolidation--2026-12-10-utc)

### Single golden Slot 0 application

The architecture calls for one golden Slot 0 boot and flash application, with Anchor as an undecided name for that role. Earlier descriptions of a separate flashing concept give way to this single role. CPU firmware versus a hardware state machine driven by host software remains unselected, superseding the legacy CPU assumption for this draft. Keep policy with the Slot 0 application, reusing appropriate native LiteX/LiteSPI and qualified historical components where applicable; do not require a CPU, a particular update protocol or another common hardware framework. Keep the whole identity erase unit protected and separate from mutable boot state. Protect golden and last-known-good extents from routine app writes. Expose only bounded, authorized application operations through the selected existing attachment. No unrestricted raw flash command/address window or new common PMC programming ABI.

**DOCS-07 · Golden-first boot lifecycle.** Intended ownership and proposed phased behavior. Applies to Slot 0 policy, the BSP recovery boundary and writable-slot launch admission.

```mermaid
flowchart TD
    C["Cold start"] --> G["Golden Slot 0 maintenance"]
    R["Intentional return, native fallback or ambiguous entry"] --> G
    G -->|"Explicit request after applicable checks"| V["Validate target and grant safe launch"]
    G -.->|"Proposed auto: qualified cold entry, enabled, button released, timer expires"| V
    G -->|"Held physical button, unsafe state or no eligible target"| M["Stay in maintenance"]
    V -->|"Verified target and flash safe"| A["Selected image via single BSP backend"]
    V -->|"Rejected or uncertain"| M
    A -->|"Intentional return to 0"| G
```

On startup, golden Slot 0 offers maintenance and explicit launch. The proposed final boot model supports both indefinite manual maintenance and configurable automatic launch of a selected valid image on positively qualified cold entry, independent of host/network availability or DHCP. A held physical button suppresses autoboot; five seconds is the historical unqualified timeout candidate, not a fixed requirement. The application may read a separate integrity-protected persistent boot record (mode, preferred logical slot, timeout, version and generation/validity) after configuration. Format, storage allocation and power-loss guarantees remain to be qualified. Intentional return, native fallback and ambiguous entry stay manual to avoid relaunch loops. Qualify BSP button timing, reset behavior and entry discrimination before enabling automatic launch. Failed configuration and a valid image that later hangs require separate qualification. No automatic runtime watchdog is established. DOCS-04 separately records direct cross-slot capability.

Proposed phases, subject to separate approval and legacy-clause disposition.

1. Explicit maintenance and verified launch. Establish target compatibility and image verification, safe admission, reconnect and independent JTAG recovery on the exact installed images.
2. Bounded inactive-target programming. Establish geometry and erase bounds, invalidate before erase, verify actual flash bytes before re-admission and restore configuration-safe bus state. An interruption leaves the target ineligible until verified again.
3. Configurable automatic selection and mutable state. Qualify entry and button handling and define storage protection and interrupted-state recovery before enabling the policy. Trial, confirmation and rollback semantics require explicit disposition with the applicable trust requirements.

Before enabling writable slots, resolve how every permitted requester can establish current slot validity across images and honor the shared interlock across reset or interruption. Preserve all six direct edges as existing capability. A mandatory route through Slot 0 is unapproved. Writable deployment remains open pending a validity and interlock design and explicit disposition of any affected eligibility.

Qualify cold entry, intentional return, native fallback, configuration reset and interruption as distinct cases; evaluate Spartan-6 configuration history and retained scratch state (BOOTSTS/GENERAL5) against actual bitstream settings, not assumed retention. Confirm app-only reset maintains management. If entry cannot be reliably classified, retain explicit launch. Test configuration failure independently from a successfully loaded image that loses runtime responsiveness.

This draft authorizes no application implementation.

Requirements and evidence · [current PRP cold-entry and transition criteria](../../PANOLAB_PRP_GATE_AND_REVISION_EXECUTION_PLAN_V1_0.txt), [Rescue §§3, 5 and 7–8](../../PANOLAB_RESCUE_V1.md), [Anchor Gate A and evidence record](../../../projects/anchor/README.md), [Slot 0 progress](../slot0-flash/PROGRESS.md). The retained PRP Slot 0 is a PMC-only image. Historical Rescue and Anchor experiments supply bounded precedent, with integrated programming, entry discrimination and boot policy still to be qualified.

### Legacy clauses and open disposition

| Legacy clause or reading | R3 treatment |
| --- | --- |
| Fixed 8-bit app endpoint or mandatory 8-bit internal datapath in the original PMC, application and virtual I/O specifications | The joint amendment and component rebaseline supersede these legacy width constraints. Retain the actual Rev B PHY width and test the amended interface. |
| Broad native host register/memory language and debug examples | Read against the private common bank and bounded designated slave. Carry compatibility, failure handling, lifecycle and test obligations. The original host text and application specifications remain inputs to clause mapping. |
| PRP-8/R3 “Verify Slot 0 remains active until instructed otherwise” and PRP-6/R4–R5 app Ethernet | Retain as PRP criteria. Candidate auto-launch is a later Slot 0 policy, and the PRP UART example does not close the app Ethernet requirement. |
| Rescue/Anchor CPU-based product realization and Slot 0 flash planning | Current owner direction selects one Slot 0 role and leaves implementation technology open. Map historical A/B, trials, rollback, confirmation, security/trust and qualification clauses for explicit later disposition. Neither the phased proposal nor the existing observations settle those obligations. |
| PRP README branch-era timing and inhibited or synthetic ICAP passages | Preserve their source and fixture context. Use the dated physical ledger for the retained configuration and keep physical qualification gaps visible. |
| Historical no-flash-write baseline and prior protected-region language | Preserve as scoped to the historic operation and carry forward continuing protection and authorization requirements. A separately authorized external campaign supplies evidence for its own bounded operation. |

Distinguish source inspection, fixture simulation, routed timing, installed readback, physical behavior and independent acceptance. Keep existing test infrastructure, provenance and unresolved qualification gaps. The readiness section below retains the PRP and laboratory checks. No final filenames, allocations or clause dispositions follow from this foundation.

## Permanent documentation

Root README provides navigation. Architecture owns structure and trust boundaries. Getting Started owns supported operations, checks and owner-local recovery. The MCP contract owns API and worker behavior. Component pages own implementation details. ChatGPT owns the milestone ledger, with current qualification status up front and unique dated records in chronological context. Preserve approvals, decisions, exact source/job/artifact references and hashes, limitations, and evidence with no reproducible original. Keep stable inbound anchors or redirect their mutable consumers, using pinned history for superseded narrative.

The R2 working inventory proposed seven normative specifications (Platform, PMC Implementation Contract, Application Integration, Host Interface, PRP, Rescue V1, and Source and Project Architecture). The count, filenames, destination tables and dispositions below are provisional and subordinate to the R3 architecture foundation. Final allocations and dispositions await owner decision. `specs/README.md` indexes effective normative text, applicability, amendments, owning module or manifest, verification, evidence and status. Initiative plans remain separate under `specs/plans/`. Distinguish source, simulation, routed timing, physical observation and independent acceptance throughout.

### All 21 original specification paths and provisional R2 destinations

Paths in this table are relative to `specs/` except the explicit `docs/` destinations. A rename uses the exact source and destination shown, with the fragment installed in the follow-up content commit. Merge and retire rows require an approved clause map and a verified pinned original before deletion.

| Current file| Proposed disposition and clause destination |
| --- | --- |
| `README.md` | Keep and rewrite as the final index. Add `#requirements-and-provenance` and `#superseded-execution-directives` for effective clauses, amendments and pinned originals. |
| `LAB_MILESTONE_1.md` | Merge into `docs/EVIDENCE.md#laboratory-milestone-1`. Keep accepted laptop scope, engineering decisions, lessons, timing gaps and LM2 limits. Retarget architecture and operations references. |
| `PANOLAB_ANCHOR_PRODUCT_FINALIZATION_DIRECTIVE.txt` | Merge into `PANOLAB_RESCUE_V1.md#anchor-product-requirements` and `#anchor-qualification-gates`. Carry §§4–10 and 13–14 product/BSP, prior work and reuse boundaries, ROM target/reserve and resource measurement, A–G gate criteria, stop conditions and release definition. Put Gate A design selection and predecessor measurements in evidence. Pin §§11–12 and 15 workflow and launch after mapping surviving authority. |
| `PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt` | Rename to `PANOLAB_APPLICATION_INTEGRATION.md#application-integration`. Preserve §§5–20 attachment, parameters, management and optional L2, clocks/reset, external RTL, board resources, reconfiguration, exclusions and qualification. Refer to PMC for the amended endpoint, and carry §§21–22 integration/acceptance discipline. |
| `PANOLAB_DIRECT_ZERO_TRUST_NATIVE_MCP_ARCHITECTURE_V1_0_FINAL_DRAFT.txt` | Merge into `PANOLAB_PLATFORM.md#laboratory-trust-and-control` and `#platform-acceptance`. Map §§2–15 and 22–25 with the owner corrections in Readiness decisions and evidence boundaries, retain residual security and acceptance clauses, reference AGENTS for §§16–18 and the live architecture for implementation ownership, and pin migration-era §§19–21 after extracting continuing retirement and migration constraints. |
| `PANOLAB_DIRECT_owner_input_v1_0.txt` | Merge into `PANOLAB_PLATFORM.md#mission-and-scope`; carry low-cost direct Ethernet, Rev B/ISE, reuse, host-controlled CPU-less baseline and exclusions. Map §§6–8, 12–13 video access modes, audio, flash and instrumentation to explicit future/conditional scope under platform or `PANOLAB_APPLICATION_INTEGRATION.md#virtual-io`. Pin initial milestones and PanoLab Node comparison. Resolve any unclassified mandate before retirement. |
| `PANOLAB_DIRECT_v1_0.txt` | Rename to `PANOLAB_PLATFORM.md#mission-and-scope`. Preserve board identity/recovery, CPU-less mission, trusted-LAN Etherbone, actual-laptop acceptance, persistent five-tool worker, authorization and flash protection. Reconcile historical untouched-factory-flash baseline with operation-specific owner authorization. Pin M0–M5 sequence. Move required-path test and historical citations as described below. |
| `PANOLAB_HOST_INTERFACE_MINIMAL_SOFTWARE_ARCHITECTURE_V1_0_FINAL.txt` | Rename to `PANOLAB_HOST_INTERFACE.md#host-interface`. Carry §§5–21 native LiteX/Python, transport, discovery/identity/compatibility, bounded common vs application access, logical slots, reconnect and ambiguous-command behavior, runtime organization. Carry §§22–29 network, dependencies, exclusions and test obligations. |
| `PANOLAB_OPENFPGALOADER_EXECUTION_PLAN_V1_0.txt` | Merge surviving OFL-A–J requirements and §16 matrix into `PANOLAB_PLATFORM.md#programming-and-qualification`. Preserve board/bridge/backend compatibility, protection, recovery and independent admission/acceptance for affected operations. Route ownership, source and publication rules to AGENTS/source standard, runtime contract to its existing owner and checkpoint outcomes to evidence. Pin old revision sequencing and immediate resumption point after disposition. |
| `PANOLAB_OPENFPGALOADER_SOURCE_RECONCILIATION_V1_0.txt` | Retire completed H-R3 execution plan. Pin exact file dispositions and review evidence. Carry continuing additive upstream boundary and differential checks (§§2–5, 7–8, 12) to `PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md#loader-source-provenance`, with hardware/capability acceptance under platform programming. |
| `PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md` | Keep and expand. Preserve `#joint-pmc--application-ethernet-interface-amendment` and common register ABI, including 32-bit native first/last/valid/ready/error and low-lane byte enable, abandoned TX prefix handling, independent application reset and 8-bit physical PHY. Keep upstream hashes and original owner text provenance with the reconciliation below. Move dated measurements to evidence. |
| `PANOLAB_PMC_MINIMAL_HARDWARE_ARCHITECTURE_V1_0_FINAL.txt` | Merge into `PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md#pmc-requirements`. Carry §§4–16 and 19–25 resource bounds and stopping rule, reuse, instantiation, MAC/identity, DHCP/Etherbone, bounded Wishbone, reset/clock, logical ICAP and qualification. Fold §§17–18 into the joint amended interface without carrying the superseded fixed internal width. |
| `PANOLAB_PMC_TRUSTED_COMPONENT_REBASELINE_DIRECTIVE.txt` | Merge operative rules 1–12 into `PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md#trusted-component-rebaseline`. Preserve pristine upstream integration scope, width change, real ISE timing, practical performance and stopping discipline. Pin executed milestone instructions and record open work in evidence. |
| `PANOLAB_PRP_GATE_AND_REVISION_EXECUTION_PLAN_V1_0.txt` | Merge into `PANOLAB_PRP.md#prp-acceptance-gates` and `#six-directed-transitions`. Carry §0 applicable safeguards, PRP-1–9 technical dependencies, deliverables and criteria, and §§10–12 ownership, exclusions and stop rules. Pin revision choreography and launch-era branch instructions after owner disposition. |
| `PANOLAB_REFERENCE_PLATFORM_V1_0.txt` | Rename to `PANOLAB_PRP.md#reference-platform`. Carry §§5–29 and 31–33 slot functions, factory/application MAC rules, console/display/loading, physical flash/layout, timing and mandatory PMC preservation, host/recovery, reproducibility and exclusions. Pin §0 temporary launch and §§30, 34 execution framing after mapping continuing obligations. |
| `PANOLAB_RESCUE_UPSTREAM_ADOPTION_REVIEW.md` | Retire historical review. Pin upstream evidence register and G2 artifact observation from ledger and historical implementation notes. Carry §§ architecture/adaptations/adoption gates with unique continuing conditions into `PANOLAB_RESCUE_V1.md#upstream-adoption-conditions`, including validation of fallback and protected flash assumptions. |
| `PANOLAB_RESCUE_V1.md` | Keep path and existing section anchors. Preserve §§2–11 partition/identity, packaging, power-fail-safe update, rollback, discovery, BSP, provisioning, trust and acceptance. Map §12 unresolved decisions to explicit gates and retain §13 provenance. Add Anchor clauses above. |
| `PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md` | Keep path and anchors. Preserve selected upstream imports, ownership, manifests, dependency isolation, frozen scope, provenance and licensing. Absorb reusable loader source rules and retarget mutable navigation. |
| `PANOLAB_TOOLCHAIN_INTEGRATION_DIRECTIVE_V1_0.txt` | Retire v1.0 superseded by v1.1. Compare corresponding sections and map any unique continuing test/protection detail to `PANOLAB_PLATFORM.md#programming-and-qualification`; pin superseded branch and execution text. |
| `PANOLAB_TOOLCHAIN_INTEGRATION_DIRECTIVE_V1_1.txt` | Merge into `PANOLAB_PLATFORM.md#programming-and-qualification` and `#platform-acceptance`. Carry H-R4–6 native installation and integration, §6 physical matrix including restore/final-state checks, restart/reconnect and independent Gate H acceptance. Pin branch checkpoint and disposition its admission with owner. Map individual evidence and gaps without claiming Gate H completion. |
| `PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt` | Merge §§4–40 into `PANOLAB_APPLICATION_INTEGRATION.md#virtual-io`: optional ownership and peripheral APIs, separated management/application traffic, UART/video and other conditional peripherals, timing/flow control, simulation, host access, lifecycle/state invalidation, authorization/resource limits and qualification. Link PMC's 32-bit port and host connection rules. Preserve intended scope separately from Slot 2 UART evidence. |

### Other 29 standalone audit paths and provisional R2 destinations

| Disposition | Exact paths and destination |
| --- | --- |
| Keep and update navigation | `README.md` |
| Keep and reconcile roles and claims | `docs/ARCHITECTURE.md`, `docs/GETTING_STARTED.md`, `docs/TOOLCHAIN_MCP_CONTRACT.md`, `docs/EVIDENCE.md` |
| Keep owning component pages | `host/README.md`, `boards/pano_g2_rev_b/README.md`, `boards/pano_g2_rev_b/spi_bridge/README.md`, `projects/anchor/README.md`, `projects/pmc/README.md`, `projects/pmc_loopback/README.md`, `projects/prp/README.md`, `shared/README.md`, `shared/pmc/README.md` |
| Retire after redirecting consumers | `docs/DEVELOPMENT.md` → Getting Started development and verification. `docs/EXTERNAL_STORAGE_CUTOVER.md` → Getting Started owner-local storage recovery. `docs/REMOTE_ITERATION_ARCHITECTURE.md` → Architecture remote staging and control-plane updates. `docs/SECURITY.md` → Architecture security and trust boundaries. `docs/TEMPORARY_COMPONENTS.md` → host README and Architecture retirement guidance. Preserve any unique history by full-SHA pin. |
| Keep frozen-link stubs | `docs/RESCUE_ENVIRONMENT_RECIPE.md` and `docs/DEV_TOOLCHAIN_WARNING_CLEANUP.md`. Preserve onward operations anchors `#verify-the-pinned-litex-environment` and `#toolchain-warning-cleanup`. |
| Preserve historical Rescue documentation | `docs/RESCUE_BUILD_EVIDENCE.md`, `docs/RESCUE_IMPLEMENTATION.md`. Any future retirement requires mapped content, frozen-link resolution and explicit approval. |
| Preserve policy, licenses and machine inputs | `AGENTS.md`, `LICENSE`, `LICENSES/README.md`, `boards/pano_g2_rev_b/spi_bridge/LICENSE.upstream`, `boards/pano_g2_rev_b/spi_bridge/bitgen-options.txt`, `docker/modern/litex-requirements.txt`. |

Keep the existing Rescue V1 and source-standard paths and anchors. Frozen Rescue links to those specifications as well as the two stubs and both historical Rescue pages. Track the one known stock research stale policy fragment as an exact baseline exception. Resolve the nine first-party stale anchor occurrences (six policy, two storage and one on the retiring temporary-components page). Check updated live fragments and pinned historical targets independently of the path-only test loops.

## Readiness decisions and evidence boundaries

- Carry forward the December 11 owner correction preserving working authentication, networking, JTAG and licensed tools and the December 12 decision allowing writable ordinary source, including recipes and policy source, with deployed controls and private material protected. Preserve rootless isolation, vendor identity, canonical checkout, explicit-file and non-force Git rules. Resolve remaining draft differences in credential placement, transport and network scope through owner disposition or retain them as open requirements. ISE currently uses authenticated internal HTTP. The Unix ISE route is optional code and isolated proof. Owner-local isolation, restart/reboot, obsolete-image cleanup, fresh-host readiness and full security acceptance remain open.
- Document the December 12 hard cutover, external MCP checks, verified publication and subsequent physical communication separately. Preserve bounded stage/build/result, busy denial, cancel and follow-on evidence. Generic ISE fixture completion does not establish board timing or a programming input. Native Codex uses task-only launch and explicit same-container resume. The global policy shim was retired. Cross-restart persistence and token savings remain unverified.
- Preserve the PRP-1–9 technical criteria and stops, including PRP-7 build, layout, programming and protected-region verification and PRP-8 cold boot, reload disposition and independent JTAG recovery. Each of the six final-artifact edges requires device, factory MAC, destination image and slot, reconnection and destination application checks. December 11 observed cold boot and all six transitions on the retained physical configuration. December 12 observed bounded LAN discovery and 80/80 requests, warm USB and installed native loader detection, and temporary loopback XVC detect/STAT. Preserve earlier SRAM/flash evidence with its original setup. Keep real-device source generation, opt-in ICAP and fixture timing scoped to their provenance. Fresh source-to-routed-artifact closure, repeatable installation, final application checks and independent acceptance remain open. Owner-directed Slot 0 flash programming remains pending and unqualified. Retain the recorded gaps: full Slot 1/2 application and display qualification, interactive software loading, two failing Slot 2 RAM banks, PRP application Ethernet, cold USB/hotplug, JTAGBone, failed broadcast discovery and untested unknown-subnet discovery. Preserve the observed STAT 0x2000 to 0x373c discrepancy as unexplained; do not infer additional functionality or complete end-to-end PMC qualification from the physical connectivity milestone.
- Owner decisions remain pending on legacy PRP and native-loader branch admission and sequencing, including v1.1's exact `e53e06f1d9c103161a22617fc37904a756b51688` checkpoint, Gate H, Anchor implementation pause, and old launch, resumption and gate-order mandates without explicit supersession. Preserve PRP and loader physical authorization boundaries. Document observed integration on `platform` and decide each affected mandate before treating it as historical. Preserve technical obligations in all cases unless the owner explicitly changes them.

## Diagram drafts and destination inventory

Use accessible labeled Mermaid, with captions and text equivalents. Preserve existing IDs where recovered. The following IDs are proposed for enduring views derived from the audited records. The listed anchors are provisional R2 destinations. DOCS-06 and DOCS-07 have no destination allocation yet. Reconcile labels and arrows with source/requirements before approval and record GitHub rendering separately.

### DOCS-01

**Intended documentation ownership.** Applies to the permanent suite and AGENTS documentation policy.

```mermaid
flowchart TD
    R["Root README"] --> A["Architecture: structure and trust"]
    R --> O["Getting Started: operations"]
    R --> M["MCP contract: API and worker"]
    R --> S["Specs index: applicability and provenance"]
    R --> E["Evidence ledger: status and results"]
    R --> C["Component READMEs: implementation"]
    S --> N["Normative requirements"]
    S --> P["Plan registry: separately governed initiatives"]
```

The root leads to maintained documentation owners. The specs index leads to normative requirements and separately to the plan registry. Evidence records demonstrated outcomes and outstanding qualification.

### DOCS-02

**As-is topology, source plus recorded cutover evidence.** Applies to Platform trust and acceptance and the MCP contract. Adapts the native source routing view in Architecture using the December 12 cutover record.

```mermaid
flowchart LR
    C["ChatGPT MCP client"] --> T["Laptop host systemd tunnel"]
    subgraph A["Access container"]
        M["Manager"]
        G["Git gateway"]
    end
    subgraph D["Modern Development container"]
        N["Native development MCP and Codex"]
    end
    subgraph W["ISE container"]
        I["Licensed ISE 14.7 MCP worker"]
    end
    T -->|"/var/lib/panolab-mcp/ingress/manager.sock"| M
    M -->|"/run/panolab-dev-mcp/dev.sock"| N
    M -->|"Bearer-authenticated HTTP on internal licensed network"| I
    M -->|"/repo-rpc/panolab-git.sock"| G
    G -->|"Approved Git operations"| R["Canonical checkout"]
    G -->|"Scoped non-force publication"| H["GitHub"]
    N -->|"Source and ignored build access; Git metadata masked"| R
```

The host tunnel enters Access through its fixed Unix socket. Manager reaches Dev by Unix socket, ISE by internal authenticated HTTP, and the colocated Git gateway by its private socket. GitHub egress for publication belongs to the gateway. Detailed views should show protected mounts, ISE input/result volumes, USB, Ethernet and setup outside the usual runtime path.

### DOCS-03

**Intended interface and source-backed component boundary.** Applies to the joint PMC amendment, common CSR ABI and architecture foundation.

```mermaid
flowchart LR
    L["Physical Ethernet PHY"] <-->|"Rev B timing and 8-bit interface"| B["BSP PHY adaptation"]
    B <--> P["CPU-less PMC and single shared MAC"]
    P -->|"Management MAC stream: DHCP and bounded Etherbone"| C["Private common CSR ABI"]
    P <-->|"Distinct app MAC: optional native 32-bit L2 RX/TX"| A["Application: adaptation, protocols and reset"]
    P -->|"Optional designated 32-bit Wishbone master-to-slave access"| A
    C -->|"Logical slot request"| I["BSP: one logical launch backend via ICAP"]
```

The shared MAC serves management and, when enabled, the distinct application MAC. The two optional attachments can be omitted independently: neither, Wishbone only, L2 only or both. The optional local logical reconfiguration proposal is a narrow launch service, not a third general-purpose data attachment. L2 uses low-byte-first frames with valid, ready, first, last and error, with contiguous low-lane byte enable on the last beat and all lanes enabled on earlier beats. A fresh first discards an incomplete TX prefix. The designated slave gives bounded host access to application-owned resources without exposing the entire application bus. The L2 port carries native frames including Ethernet header and payload, excluding preamble and FCS. The BSP adapts the PHY and owns the launch backend. The application owns its payload and reset domain.

### DOCS-04

**Historical physical observation on the retained configuration.** Applies to PRP-7/8 and the six directed transitions. Edges summarize the December 11 ledger observations. DOCS-06 covers independent recovery and DOCS-07 covers proposed boot policy.

```mermaid
flowchart TD
    B["Cold boot"] --> S0["Slot 0: PMC only"]
    S0 -->|"0 to 1"| S1["Slot 1: CPU-less color bars"]
    S0 -->|"0 to 2"| S2["Slot 2: LiteX SoC and remote UART"]
    S1 -->|"1 to 0"| S0
    S1 -->|"1 to 2"| S2
    S2 -->|"2 to 0"| S0
    S2 -->|"2 to 1"| S1
```

Cold boot reached Slot 0 and ICAP traversed all six directed edges on the retained configuration. A common CSR request maps a logical slot through the BSP's validated same-unit private layout to IPROG. The retained Slot 0 was PMC-only. Preserve all six direct edges as existing capability and keep forced fallback, same-image reload, final source-to-bitstream, installed-artifact and application qualification open. [Evidence ledger](../../../docs/EVIDENCE.md#platform-production-source-consolidation--2026-12-10-utc)

### DOCS-05

**System context — source and recorded operational evidence.** Applies to the laboratory mission and the separation of engineering authority, source publication and physical access.

```mermaid
flowchart TD
    O["Owner: vision and approval"] --> C["ChatGPT: systems engineering and verification"]
    C -->|"Authenticated MCP"| L["PanoLab Direct: laptop laboratory"]
    L -->|"Scoped Codex assignment"| X["Codex: implementation"]
    X -->|"Results and evidence"| L
    L -->|"Authorized Git operations"| G["GitHub: published source and history"]
    L <-->|"Ethernet and USB/JTAG"| F["Physical Pano G2"]
```

The owner directs ChatGPT; the laboratory hosts the managed Codex implementation session and supplies evidence for independent review. GitHub preserves the published source baseline; physical hardware is accessed through the authorized laboratory interfaces. The deployment detail is DOCS-02.

| View | Proposed destination and source to reconcile |
| --- | --- |
| DOCS-01 hierarchy | `README.md#docs-01`, policy and specs index |
| DOCS-05 system context | `docs/ARCHITECTURE.md#docs-05`, owner authority, engineering workflow, published source and hardware boundary |
| DOCS-02 container/deployment | `docs/ARCHITECTURE.md#docs-02`, existing text view, host service and three Compose recipes, cutover record |
| Access/Dev component view | `docs/ARCHITECTURE.md#access-and-development-components`, Manager admission, Dev entrypoint, launcher, gateway and ISE proxy |
| DOCS-03 device component | `shared/pmc/README.md#docs-03`, link from Architecture, joint amendment, PMC and BSP |
| DOCS-04 retained PRP transitions | `projects/prp/README.md#docs-04`, link from PRP specification, historical gate and ledger |
| Slot 2 component/interaction | `projects/prp/README.md#slot-2-components-and-interaction`, PMC separation, SoC, remote UART, optional terminal and bounded host path |
| MCP/Codex and Git sequences | `docs/GETTING_STARTED.md#managed-codex-execution` and `#git-checkpoint-and-publication`, ingress, admission, job/result/resume and explicit-file commit/verified publication |
| ISE interaction | `docs/TOOLCHAIN_MCP_CONTRACT.md#ise-build-interaction`, stage, start, status, result/cancel and hash-verified retrieval |
| Physical interaction | `docs/GETTING_STARTED.md#physical-verification-and-recovery`, distinct authorized programming and read-only observation, identification and readback/reconnect |

Recover equivalent prior views from available design records and supported Git history. Record origin, verification level, stable ID and destination. Use one maintained copy of each distinct view. Validate source structure, behaviors against existing evidence, and rendered GitHub layout separately. Any additional normative view must be reconciled and approved with the governing prose before migration.

## Gates and bounded revisions

The R2 sequence below remains a proposal for later execution. Gate B pairs, downstream allowlists and the seven-spec acceptance count depend on the provisional R2 dispositions. Reconcile them with owner-approved architecture and final dispositions before execution. Proceed in order. Every revision ends with a local commit and independent ChatGPT verification of scope, diff and acceptance before the next revision. Use the initiative ID in commit subjects. Except for each pure rename commit, the progress and roadmap files below are permitted for checkpoint records. Record the rename in its paired follow-up so its commit remains a two-path change. Identify the governing published commit, repository path and SHA-256 before each revision. Record authorization, original execution baseline, last assessed HEAD, intervening changes, findings, evidence, holds and next action in progress. Leave the approved plan intact.

| Gate and revision | Inputs and exact mutation boundary | Deliverable and acceptance |
| --- | --- | --- |
| A1 · Mapping and readiness | Audit, pinned originals, baseline and gateway evidence, owner decisions and diagram sources. Only `specs/plans/documentation-cleanup/PROGRESS.md` and `specs/plans/README.md` for tracked checkpoint records. Full working clause map under ignored `build/`, identified by SHA-256, with accepted dispositions incorporated into the final specs index at C. | A row for every operative clause, including old hard stops and approval requirements, with original SHA/path/section or lines, destination and stable anchor, exact supersession authority where applicable, verification, evidence level and status. Map retired paths, inbound references and evidence anchors. Confirm executable allowlist and paired batches, branch admission, source fingerprint, frozen exceptions, diagram provenance and supported Git evidence route. Commit readiness records and hold before B until the owner accepts the exact map and resolves applicable authority and security decisions or explicitly carries them as unresolved requirements with agreed treatment. |
| B1a/B1b · Platform | Pure pair from the Direct v1.0 rename row only. Follow-up limited to `specs/PANOLAB_PLATFORM.md`, `README.md`, `specs/README.md`, `docs/ARCHITECTURE.md`, `projects/anchor/README.md`, `specs/LAB_MILESTONE_1.md`, `tests/test_snapshot_integrity.py`. | Check byte/mode preservation and inferred R100. Install `#mission-and-scope`, map inherited clauses, repair links and replace only the Direct required-path entry in the snapshot test. |
| B2a/B2b · Application | Pure pair from the Application rename row only. Follow-up limited to `specs/PANOLAB_APPLICATION_INTEGRATION.md`, `README.md`, `specs/README.md`. | Check R100, install `#application-integration`, preserve inherited application boundaries and repair links. |
| B3a/B3b · Host | Pure pair from the Host rename row only. Follow-up limited to `specs/PANOLAB_HOST_INTERFACE.md`, `README.md`, `specs/README.md`. | Check R100, install `#host-interface`, preserve host behavior and acceptance and repair links. |
| B4a/B4b · PRP | Pure pair from the Reference Platform rename row only. Follow-up limited to `specs/PANOLAB_PRP.md`, `README.md`, `specs/README.md`, `docs/EVIDENCE.md`, `projects/prp/README.md`. | Check R100, install `#reference-platform`, preserve slot requirements and repair links or pin dated citations. |
| C1 · Specs and index | Approved clause map and B pairs. The seven permanent specs and `specs/README.md` only. | Install all mapped clauses and amend the applicability/provenance index. Preserve old files temporarily. Verify clause coverage, conflict decisions, pinned sources, acceptance checks and the PMC fingerprint account. |
| D1 · Architecture and navigation | Approved figures, source ownership, deployment record and C. `README.md`, `docs/ARCHITECTURE.md`. | Publish the ownership and context views in the local draft suite. Reconcile the host and container baseline, protected boundaries, residual qualification and navigation. Retarget retiring spec and milestone references. |
| E1 · Operations and MCP | Approved source and evidence from D. `docs/GETTING_STARTED.md`, `docs/TOOLCHAIN_MCP_CONTRACT.md`, `host/README.md`, `host/ise14-repair.py`, `host/reconcile-and-upgrade.sh`. | Supported workflows, owner-local recovery, compatibility anchors and accurate API interactions. Replace only the audited stub references in the two historical scripts, in comments or prose docstring, preserving DO NOT RERUN and all executable behavior. Verify contract against existing declarations and procedures against recorded checks. |
| E2 · Component documentation | C–E1 and component source/manifest evidence. `boards/pano_g2_rev_b/README.md`, `boards/pano_g2_rev_b/spi_bridge/README.md`, `projects/anchor/README.md`, `projects/pmc/README.md`, `projects/pmc_loopback/README.md`, `projects/prp/README.md`, `shared/README.md`, `shared/pmc/README.md`, `docs/RESCUE_IMPLEMENTATION.md`. | Verify component and Slot 2 boundaries, source provenance and historical qualification labels. In Rescue implementation change only the live adoption review link to a verified full-SHA historical pin. Preserve historical prose and all frozen bytes. |
| F1 · Evidence and retirement readiness | A–E and historical originals. `docs/EVIDENCE.md`, `specs/README.md`. | ChatGPT checks LM1 transfer, dated unique records, approvals, current status, limitations, original digests, destinations and forwarding anchors. Check protected inbound links and zero remaining required consumers of retirement paths before approval to delete under the controlling plan. |
| G1 · Retirement | Accepted F and owner-approved map. Delete only the 13 merge/retire source rows in the specification table and the five listed stubs. | Commit explicit tracked deletions after their content and consumers are verified. Confirm seven normative specs plus index, no live links to retired paths, and protected content unchanged. Verify pre-deletion and post-deletion checks. |
| H1 · Final acceptance and hold | All prior checkpoint evidence and final local diff. Progress and roadmap only. | Independently verify tests, clause and figure destinations, exact outgoing paths, commit pairs, retirements, untouched scope and clean tree. Commit the verification record and hold the clean unpublished range for owner publication direction. Record GitHub render status separately and verify rendered views at publication when accessible. |

The union of table paths, the 21 original spec paths as limited by their dispositions, and the four exact rename destinations is the proposed future allowlist. In B, the four old rename paths are deletion-only. The LM1 path is eligible for its B1b link fix before G1 retirement. In G, specify literal paths from the two disposition tables, never a directory or glob. `PLAN.md`, the Slot 0 records, frozen stubs, historical Rescue build evidence and policy are read-only during execution. The only test edit is the required-path replacement in `tests/test_snapshot_integrity.py`. A further affected consumer, conflicting required anchor, or necessary change outside this list is a preapproval open issue or an execution stop for change control. There is no implicit scope expansion. Later publication verification and eventual retirement of initiative records require their own authorization.

### Gateway and acceptance checks

- Use the supported gateway to check branch, clean tree and published parity. Confirm every old/new path and tracked deletion against the deployed gateway's selection rules, ignore checks, regular-file/mode and staging requirements. Source inspection establishes the 20-path ceiling including deletions and that a missing candidate must be a tracked regular file. It does not exercise commit admission. Before B, confirm an existing owner-authorized Git interface for read-only local commit and outgoing-range inspection. The public gateway operations expose status, branch heads and commit responses, with no general local diff operation. A commit summary or published comparison cannot prove the full unpublished diff. Stop if actual admission or evidence is unavailable. Use the established owner-controlled route when authorized and available. Leave masked Git metadata alone.
- In each pure move verify both blob IDs, equal bytes and mode, and `git diff -M100% --name-status` reporting R100 for that commit against its parent via that Git interface. Each pure move selects exactly its two paths. Treat temporary required-path and link failures as expected only within the named pair. Log the exact failures and close them with that pair's immediate follow-up before advancing or publishing. Git infers rename history, so preserve pinned originals and update branch links.
- Check local links, fragments, reference definitions, images, explicit anchors and duplicate slugs against the audit and affected edits. Verify pinned targets through supported access. Distinguish renderer checks from offline checks. Preserve the sole documented frozen research exception. Check literals, external consumers, globs, manifest license and source roots, required entries, and absence of unintended source changes. PRP hashes documentation inside declared roots, so record any affected provenance delta with its source revision and preserve historical digests. Keep generated evidence under ignored `build/`.
- Run `python -m unittest discover -s tests -p test_baseline_documentation.py` and `python -m unittest discover -s tests -p test_snapshot_integrity.py` at baseline, after each B pair, and before and after G. Expect 8 and 7 tests. At final acceptance also run applicable existing source cutover, registry, Git gateway/auth and LiteX recipe tests identified by affected references. Retain existing assertion coverage. No fresh infrastructure, hardware or licensed build checks are authorized.
- Stop affected work on an approval/hash mismatch, unmapped operative clause, unapproved security or architecture contradiction, unresolved pair failure, unsupported path or missing Git evidence, or missing source, evidence or required link. Record the last verified checkpoint, issue and next action. Independent review checks each checkpoint. Before any later authorized push, inspect the entire outgoing range, confirm authority covers all commits, then verify the published SHA and clean canonical checkout. Hold execution pushes for explicit owner authorization.
