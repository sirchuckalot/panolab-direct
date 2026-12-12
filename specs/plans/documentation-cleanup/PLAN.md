# Documentation consolidation

Plan ID — `documentation-cleanup`  
Status — Planning / Draft R2

## Objective and authority

Consolidate the current documentation, preserve applicable requirements and unique engineering evidence, and make ownership and verification visible. This draft proposes documentation migration only. The owner authorized draft preparation and publication by ChatGPT after independent review. Owner approval of an exact published plan and explicit execution direction are required for cleanup. Slot 0 flash programming and its qualification belong to the separate [Slot 0 flash initiative](../slot0-flash/PLAN.md).

Use the canonical checkout and the [engineering policy](../../../AGENTS.md). Scope excludes functional code changes, hardware access and programming, synthesis and deployment, infrastructure and access-control changes, new tools or dependencies, branch creation or promotion, and execution push until specifically authorized. Preserve `third_party/`, frozen `projects/rescue/` and `research/pano-stock/` in full, including licenses, provenance and the historical SVG. Preserve root and bridge licenses and machine-consumed text byte-for-byte. Review embedded documentation only for affected references and contracts.

## Inputs and provenance

The December read-only audit job `10ca36f4dcbd46c898cb3138d5ca5df2` reported clean published `platform` at `ea1affb36373d24b30f95f129be65ccf356beccd`. Reuse `build/documentation-audit/report.md`, `spec-consolidation-review.md`, `inventory.tsv`, `link-audit.tsv` and `reference-audit.tsv`. The later spec review supersedes the earlier conservative retention and zero-rename proposal. The requested planning baseline is clean published `platform` at `588ff79ad9f3551ac99fee5eafc56536d89c3c82`. The published comparison shows one intervening commit, limited to AGENTS and the five plan registry and initiative records. Reassess any later changes against the approved execution baseline.

The audit screened 202 first-party text files and inventoried 126 entries (50 standalone and 76 embedded). Its initial dispositions were 17 keep, 103 preserve, five retire and one merge. Protected inventory counts were 5,913 upstream files across 13 component directories plus the registry, with 16 provenance manifests, 452 frozen Rescue files, and 22 stock research files. The link table has 624 data rows, including 368 OK, four unchecked anchors, ten stale anchors, and 242 unverified external targets (24 pinned and one branch target among them). No missing local paths were reported. The reference table has 743 data rows and includes ambiguous literals. Check affected references, globs, manifests and external consumers individually.

Pin original clauses to `https://github.com/sirchuckalot/panolab-direct/blob/ea1affb36373d24b30f95f129be65ccf356beccd/<original-path>` with original line ranges or headings after verifying their bytes. The review matched five PMC contract input fingerprints. The current and audit-pinned concise Direct v1.0 bytes both hash to `912c31cdbda2c0c8aece80ef80f4ba81d2e23d6270782047b3fc2351f0bd5df5`. The PMC contract cites `b142a02538b924079b7dc6887b75e53f6520ff04335f552ba5d60d78491e9e5b`. The audit-pinned blob ID is `0f4295079e10f9c21b82724e3469bbbdba61d9ce`. Trace the cited input before modifying attribution. Preserve distinct historical digests with their verified revisions and bytes.

## Permanent documentation

Root README provides navigation. Architecture owns structure and trust boundaries. Getting Started owns supported operations, checks and owner-local recovery. The MCP contract owns API and worker behavior. Component pages own implementation details. ChatGPT owns the milestone ledger, with current qualification status up front and unique dated records in chronological context. Preserve approvals, decisions, exact source/job/artifact references and hashes, limitations, and evidence with no reproducible original. Keep stable inbound anchors or redirect their mutable consumers, using pinned history for superseded narrative.

The seven permanent normative specifications are Platform, PMC Implementation Contract, Application Integration, Host Interface, PRP, Rescue V1, and Source and Project Architecture at the exact filenames below. `specs/README.md` indexes effective normative text, applicability, amendments, owning module or manifest, verification, evidence and status. Initiative plans remain separate under `specs/plans/`. Distinguish source, simulation, routed timing, physical observation and independent acceptance throughout.

### All 21 original specification paths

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

### Other 29 standalone audit paths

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

Use accessible labeled Mermaid, with captions and text equivalents. Preserve existing IDs where recovered. The following IDs are proposed for enduring views derived from the audited records. Reuse approved views at the listed anchors. Reconcile labels and arrows with source/requirements before approval and record GitHub rendering separately.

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
    S --> N["Seven normative specifications"]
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

**Intended interface and source-backed component boundary.** Applies to the joint PMC amendment, common CSR ABI, and source ownership standard.

```mermaid
flowchart LR
    L["Ethernet PHY"] <-->|"Board clocking and 8-bit GMII"| B["Rev B BSP: PHY correction and timing"]
    B <-->|"Corrected PHY interface"| P["CPU-less PMC: MAC, ARP, IP, UDP, DHCP"]
    P -->|"Bounded Etherbone and Wishbone"| C["Common private CSR ABI"]
    P <-->|"Optional native 32-bit RX and TX frame endpoints"| A["Application: payload and independent reset"]
    P <-->|"Optional bounded application CSR window; independent of L2"| A
    C -->|"Logical slot request"| I["BSP: validated slot mapping and Spartan-6 ICAP"]
```

The BSP adapts the physical PHY and owns ICAP. The reusable PMC owns management and common CSRs. The application owns payload and independent reset. Optional low-byte-first frame streams use valid, ready, first, last and error, contiguous low-lane byte enable on the last beat and all lanes on earlier beats. A fresh first abandons an incomplete TX prefix. The 32-bit application port coexists with the 8-bit physical PHY. The Slot 2 CPU belongs to the application. The optional designated application Wishbone window is independent of the optional L2 frame interface and does not grant whole-SoC access.

### DOCS-04

**Historical physical observation on the retained configuration.** Applies to PRP-7/8 and the six directed transitions. Edges summarize the December 11 ledger observations, with the independent recovery path shown as intended.

```mermaid
flowchart TD
    B["Cold boot"] --> S0["Slot 0: PMC only"]
    S0 -->|"0 to 1"| S1["Slot 1: CPU-less color bars"]
    S0 -->|"0 to 2"| S2["Slot 2: LiteX SoC and remote UART"]
    S1 -->|"1 to 0"| S0
    S1 -->|"1 to 2"| S2
    S2 -->|"2 to 0"| S0
    S2 -->|"2 to 1"| S1
    J["Independent owner-authorized JTAG recovery"] -.-> S0
```

Cold boot reached Slot 0 and ICAP traversed all six directed edges on the retained configuration. A common CSR request maps a logical slot through the BSP's validated same-unit private layout to IPROG. Describe the Slot 0 fallback configuration without exposing addresses. Final source-to-bitstream, installed-artifact and application qualification still require the checks above.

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
| DOCS-04 lifecycle | `projects/prp/README.md#docs-04`, link from PRP specification, historical gate and ledger |
| Slot 2 component/interaction | `projects/prp/README.md#slot-2-components-and-interaction`, PMC separation, SoC, remote UART, optional terminal and bounded host path |
| MCP/Codex and Git sequences | `docs/GETTING_STARTED.md#managed-codex-execution` and `#git-checkpoint-and-publication`, ingress, admission, job/result/resume and explicit-file commit/verified publication |
| ISE interaction | `docs/TOOLCHAIN_MCP_CONTRACT.md#ise-build-interaction`, stage, start, status, result/cancel and hash-verified retrieval |
| Physical interaction | `docs/GETTING_STARTED.md#physical-verification-and-recovery`, distinct authorized programming and read-only observation, identification and readback/reconnect |

Recover equivalent prior views from available design records and supported Git history. Record origin, verification level, stable ID and destination. Use one maintained copy of each distinct view. Validate source structure, behaviors against existing evidence, and rendered GitHub layout separately. Any additional normative view must be reconciled and approved with the governing prose before migration.

## Gates and bounded revisions

This sequence is a proposal for later execution. Proceed in order. Every revision ends with a local commit and independent ChatGPT verification of scope, diff and acceptance before the next revision. Use the initiative ID in commit subjects. Except for each pure rename commit, the progress and roadmap files below are permitted for checkpoint records. Record the rename in its paired follow-up so its commit remains a two-path change. Identify the governing published commit, repository path and SHA-256 before each revision. Record authorization, original execution baseline, last assessed HEAD, intervening changes, findings, evidence, holds and next action in progress. Leave the approved plan intact.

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
