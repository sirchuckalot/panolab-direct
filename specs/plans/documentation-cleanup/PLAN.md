# Documentation consolidation

Plan ID — `documentation-cleanup`  
Status — Planning / Draft R7

## Objective and authority

Consolidate the current documentation, preserve applicable requirements and unique engineering evidence, and make ownership and verification visible. This draft proposes documentation migration only. The owner authorized the R4 draft, the R5 visual reconstruction and the R6 reconstruction from 19 original attachments. ChatGPT independently compares the draft and renders before any publication. Owner approval of an exact published plan and explicit execution direction are required for cleanup. Slot 0 flash programming and its qualification belong to the separate [Slot 0 flash initiative](../slot0-flash/PLAN.md).

Use the canonical checkout and the [engineering policy](../../../AGENTS.md). Scope excludes functional code changes, hardware access and programming, synthesis and deployment, infrastructure and access-control changes, new tools or dependencies, branch creation or promotion, and execution push until specifically authorized. Preserve `third_party/`, frozen `projects/rescue/` and `research/pano-stock/` in full, including licenses, provenance and the historical SVG. Preserve root and bridge licenses and machine-consumed text byte-for-byte. Review embedded documentation only for affected references and contracts.

## Inputs and provenance

The December read-only audit job `10ca36f4dcbd46c898cb3138d5ca5df2` reported clean published `platform` at `ea1affb36373d24b30f95f129be65ccf356beccd`. Reuse `build/documentation-audit/report.md`, `spec-consolidation-review.md`, `inventory.tsv`, `link-audit.tsv` and `reference-audit.tsv`. The later spec review supersedes the earlier conservative retention and zero-rename proposal. The R2 planning baseline was clean published `platform` at `588ff79ad9f3551ac99fee5eafc56536d89c3c82`. The published comparison shows one intervening commit, limited to AGENTS and the five plan registry and initiative records. ChatGPT verified the clean, published R3 planning baseline as `platform` at `27e7f661e6e8a665891c07affab2415b33e84455`. The clean published R4 planning baseline is `platform` at `785ede1692b106cb186f6e2be4bacc28f7c4dce5`. R4 preserves the architecture material from the owner’s eleven screenshot descriptions and incorporates the read-only width review (job `473d7f602dd9409b8e48f16515d0aae5`, `final-message.txt`). The initial R4 draft from job `68c1b04e2eb5437888ad081e622d0bf1` had PLAN.md SHA-256 `78fc002723e341bf067ab982ba36c4331933690e5797830a3832819986f6921d`. The follow-up job `4167d66a3e064ff2b25ee18e3515bb42` incorporated eight further owner-described screenshots using the prior two-path, reset/loading and boot-policy reviews. The R5 visual review used both R4 task descriptions to reconstruct the 19 concepts with the pinned sources and evidence. Execution baseline and approval remain pending.

The audit screened 202 first-party text files and inventoried 126 entries (50 standalone and 76 embedded). Its initial dispositions were 17 keep, 103 preserve, five retire and one merge. Protected inventory counts were 5,913 upstream files across 13 component directories plus the registry, with 16 provenance manifests, 452 frozen Rescue files, and 22 stock research files. The link table has 624 data rows, including 368 OK, four unchecked anchors, ten stale anchors, and 242 unverified external targets (24 pinned and one branch target among them). No missing local paths were reported. The reference table has 743 data rows and includes ambiguous literals. Check affected references, globs, manifests and external consumers individually.

Pin original clauses to `https://github.com/sirchuckalot/panolab-direct/blob/ea1affb36373d24b30f95f129be65ccf356beccd/<original-path>` with original line ranges or headings after verifying their bytes. The review matched five PMC contract input fingerprints. The current and audit-pinned concise Direct v1.0 bytes both hash to `912c31cdbda2c0c8aece80ef80f4ba81d2e23d6270782047b3fc2351f0bd5df5`. The PMC contract cites `b142a02538b924079b7dc6887b75e53f6520ff04335f552ba5d60d78491e9e5b`. The audit-pinned blob ID is `0f4295079e10f9c21b82724e3469bbbdba61d9ce`. Trace the cited input before modifying attribution. Preserve distinct historical digests with their verified revisions and bytes.

### R5 conversation screenshot mapping

The owner identified the clean R5 starting point as `platform` at `7482b196c71a1859c1e37c1f7ea68959bb7f93f7`. R5 uses ChatGPT’s visual transcription of 19 original WebP screenshots in `build/documentation-audit/r5-screenshot-visual-reference.txt`. The transcription supplies the screenshot order and time keys below. Original filenames and raster bytes were unavailable in the Codex workspace. R5 retains the R4 requirements, evidence, gates and provisional migration dispositions. Figure source stays inline. Local render evidence is available under `build/documentation-audit/r5/`. GitHub rendering requires separate verification.

| Screenshot and time key | R5 destination | Treatment |
| --- | --- | --- |
| 01 · 18-06-46 | [DOCS-03](#docs-03), [DOCS-13](#docs-13), [DOCS-15](#docs-15) and the DOCS-03 responsibility table | The product stack, interfaces and launch path use their existing views. Proposed local launch goes through common admission before the BSP backend. |
| 02 · 18-07-09 | [Optional application capability table](#device-management-and-application-attachment) | Retains capability, ownership and retained PRP scope. |
| 03 · 18-07-33 | [DOCS-06](#docs-06) | Three aligned access columns share one physical flash. Native configuration reads the selected bitstream. Region labels express protection and proposed status without allocation. |
| 04 · 18-07-51 | [Figure inventory](#figure-inventory) | Retains all 15 stable IDs, sources and text equivalents. |
| 05 · 18-09-16 | [DOCS-08](#docs-08) | Stacked physical PHY, byte-wide framing, conversion and 32-bit system group. PHY pin widths and CDC beat width are explicit. |
| 06 · 18-10-15 | [DOCS-08 width table](#docs-08) | Retains per-stage widths and exact RX/TX ordering in the accompanying table and prose. |
| 07 · 18-10-36 | [DOCS-08 source excerpts](#docs-08) | Retains both exact source excerpts. |
| 08 · 18-11-04 | [Legacy clauses and open disposition](#legacy-clauses-and-open-disposition) and [DOCS-08](#docs-08) | Retains the supersession of the old fixed 8-bit app endpoints. |
| 09 · 18-11-25 | [DOCS-08 timing and raw capacity tables](#docs-08) | Uses exact table values for routed timing, LUTs and theoretical 4 versus 1 Gbit/s. |
| 10 · 18-12-17 | [DOCS-08 standards table](#docs-08) | Retains native 32-bit paths and board-specific PHY/framing. |
| 11 · 18-13-58 | [DOCS-08 assessment](#docs-08) | Retains documentation clarification and qualification boundaries. |
| 12 · 18-25-31 | [DOCS-14](#docs-14) | USB, JTAG and SPI stack with a temporary bridge inside the Spartan-6 boundary. |
| 13 · 18-27-06 | [DOCS-13](#docs-13) and [DOCS-03](#docs-03) | Physical board support and optional interfaces are grouped in the communications view. Composition and the four LiteX integration steps remain in DOCS-03. |
| 14 · 18-27-28 | [DOCS-10](#docs-10) | One designated window branches to Control, Memory and Peripherals. Private CSR access and initialization detail stay in prose. |
| 15 · 18-27-57 | [DOCS-11](#docs-11) | The candidate shows RX/TX directions, aligned packet-slot and CSR/IRQ cards and an app-local bus. Driver, map and IRQ qualification stay in prose. |
| 16 · 18-28-49 | [DOCS-13](#docs-13) and [Ethernet comparison table](#docs-08) | Aligned logical paths share one MAC. DHCP lease maintenance and Etherbone have separate roles. |
| 17 · 18-29-21 | [DOCS-12](#docs-12) | Paired PMC/application roles share a BSP. Parallel cards distinguish retained PRP and proposed Golden Slot 0. |
| 18 · 18-29-56 | [DOCS-03](#docs-03) | Host and FPGA target composition, with six application cards and shared board support. |
| 19 · 18-31-40 | [DOCS-09](#docs-09) | Equal 2×2 panels use solid connectors for selected interfaces and dashed stubs ending at interface cards marked Absent ×. |

### R6 original screenshot traceability

R6 uses the owner-identified clean `platform` checkpoint `a8f4a923e218edbb5b5110719427ee3b4e477353`. All 19 native attachments were inspected in chronological order. Their filenames, byte counts and SHA-256 values match the attachment manifest. The source keeps the 15 stable figure IDs. Local outputs and the detailed review are under `build/documentation-audit/r6/`.

| Original time key | Content | Visual finding and R5 comparison | R6 destination |
| --- | --- | --- | --- |
| 01 · 18-06-46 | Figure + responsibility table | Host above a blue PMC with two inset interfaces, optional dashed drops to one green application, then local launch through amber BSP to configuration hardware. R5 split the stack and detached PMC insets. The plan shows shared BSP support and distinguishes existing launch admission from the local proposal. | [DOCS-03](#docs-03), [DOCS-13](#docs-13), [DOCS-15](#docs-15) and the role table |
| 02 · 18-07-09 | Table + prose | Ten rows trace remote hardware, CPU/loading, instrumentation, networking, Linux and virtual I/O capabilities; the local launch request is narrow. Capability table preserves the facts, combining networking and Linux; no diagram required. | [Optional application capability table](#device-management-and-application-attachment) |
| 03 · 18-07-33 | Figure + prose | Three equal columns feed one amber flash enclosure containing four inset regions; native configuration is a read and Slot 0 update is proposed. R5 separated the flash title from the four-region enclosure and used separate transfer cards. | [DOCS-06](#docs-06) and [DOCS-07](#docs-07) |
| 04 · 18-07-51 | Table | Seven R3 IDs and change labels provide revision history. R5 expanded the maintained inventory to 15 without replaying historical change labels. | [Figure inventory](#figure-inventory) |
| 05 · 18-09-16 | Figure + prose | PHY, byte framing and conversion descend into one blue system enclosure with admission above two aligned paths. R5 separated the system heading/admission from the paths. | [DOCS-08](#docs-08) |
| 06 · 18-10-15 | Table | Per-stage widths from physical MII/GMII to optional RX, TX and Wishbone; protocol fields have different widths. R5 aggregates related rows and adds directional conversion/CDC detail. | [DOCS-08 width table](#docs-08) |
| 07 · 18-10-36 | Code + prose | Core specifies dw=32 and PHY-side framing; both app constructors use the same 32-bit endpoint. R5 retained both source excerpts. Editorial line wrapping differs from screenshot while excerpts use actual source. | [DOCS-08 source excerpts](#docs-08) |
| 08 · 18-11-04 | Table + prose | Three original 8-bit specifications, rule 4 and effective 32-bit contract. R5 retained history in prose. | [DOCS-08 width history](#docs-08) and [legacy disposition](#legacy-clauses-and-open-disposition) |
| 09 · 18-11-25 | Table + bar chart | Two routed fixtures; bars compare 4 versus 1 Gbit/s theoretical capacity. R5 dropped bar geometry while preserving the numbers and caveats. | [DOCS-08 routed timing and raw capacity](#docs-08) |
| 10 · 18-12-17 | Table + prose | Three 32-bit boundaries, board-specific PHY and native wire-level MAC. R5 combines the last two rows. | [DOCS-08 boundary standards](#docs-08) |
| 11 · 18-13-58 | Assessment prose | Preserve effective 32-bit architecture as a documentation clarification; old review scope and checkpoint are historical. R5 retained this as an evidence assessment. | [DOCS-08 evidence assessment](#docs-08) |
| 12 · 18-25-31 | Figure | Gray laptop and programmer above blue Spartan-6 enclosing the SRAM bridge, then narrower amber 16 MiB flash; labeled USB/JTAG/SPI path. R5 used the FPGA title in the bridge card and moved bus labels into endpoint cards. | [DOCS-14](#docs-14) |
| 13 · 18-27-06 | Figure + prose | External network above dashed target containing BSP, blue PMC with two logical paths, independently optional links and green application. R5 made most roles separate bands, and the two detailed views share the screenshot's composition and connection semantics. | [DOCS-03](#docs-03) and [DOCS-13](#docs-13) |
| 14 · 18-27-28 | Figure + prose | Host arrow to CPU-less PMC with inset master; bounded fan-out reaches three green cards inside a dashed application enclosure. R5 placed the designated window above the enclosure with a single edge to a group. | [DOCS-10](#docs-10) |
| 15 · 18-27-57 | Figure + prose | RX down and TX up into dashed application enclosure; aligned RX/TX/CSR cards above local bus and Linux. R5 used arrow glyph cards and dashed the adapter alone. | [DOCS-11](#docs-11) |
| 16 · 18-28-49 | Figure + table | Physical network and PHY descend into dashed PMC boundary around shared datapath and two colored lanes; grouped application has two corresponding endpoints. R5 used open bands on both sides. | [DOCS-13](#docs-13) and [Ethernet comparison table](#docs-08) |
| 17 · 18-29-21 | Figure + prose | Lab above enclosed reusable architecture with side-by-side peers over common BSP, branching evenly to PRP and dashed future product. R5 separated title, peer and BSP rows and introduced a branch label band. Future naming remains open. | [DOCS-12](#docs-12) |
| 18 · 18-29-56 | Figure + prose | Host with bidirectional PMC link above dashed FPGA envelope around PMC, six green cards in two rows of three, and amber BSP. R5 retained the card grid but separated its heading and omitted the target envelope. | [DOCS-03](#docs-03) |
| 19 · 18-31-40 | Figure + prose | Four equal outlined panels in a 2×2 grid with repeated PMC and application, green selected links and gray dashed links ending in ×. R5 retained the grid and panel outlines and placed the absence mark inside each disconnected interface card. | [DOCS-09](#docs-09) |

## Architecture foundation

Draft R4 extended the R3 architecture foundation with inline design views, interface tables and evidence. R6 reconstructs the screenshot-based views from the original raster attachments. The original scope, ownership and evidence levels continue to govern the views. Read the [product overview](#docs-03), [logical paths](#docs-13), [Rev B datapath](#docs-08) and [attachment configurations](#docs-09), then follow the [launch boundary](#docs-15), [lab and reference product](#docs-12), [flash access](#docs-06) and [golden-first boot lifecycle](#docs-07). Gray denotes host and external systems, blue PMC, green application and amber BSP or flash. Captions identify dashed relationships in each view. Existing contracts, source and historical evidence establish the baseline. Proposed interfaces and policies below require separate approval and qualification before implementation. The R2 destination inventory follows this foundation and is provisional.

### Device management and application attachment

The stable, reusable PMC is CPU-less and uses one shared physical MAC/PHY path. It owns the hardware ARP/IPv4/UDP and DHCP management path, bounded native Etherbone, immutable build-time management MAC and board/image/slot identity, the interface-version ABI and the logical reconfiguration command. The common CSR bank stays private. Management is mandatory in every compatible configuration; there is no CPU, firmware, general network stack, reset controller or flash manager in the PMC. Host tools use the generated map, check compatibility and verify the physical unit before mutation and after reconnect. Bound rediscovery and verify destination identity and application behavior separately. Invalidate stale maps and sessions after reconfiguration and reconcile ambiguous commands before any deliberate retry.

Each image may independently include either, both or neither of the two native 32-bit application attachments ([DOCS-13](#docs-13) and [DOCS-09](#docs-09)). DOCS-10 traces designated memory and peripheral access. DOCS-11 records a future Linux attachment candidate.

- A designated 32-bit Wishbone slave window gives the host bounded, image-specific read/write access through Etherbone, not an application-master path into the common PMC bank. The application owns slave decode, native adaptation and the resources behind the window. Keep bounds, finite completion, timeout and isolation at the management boundary. Whole-SoC bus access, unrestricted raw flash access and a common debug controller are outside this contract.
- A secondary L2 stream uses a distinct build-time assigned unicast MAC address and native 32-bit RX/TX frame endpoints through the shared physical MAC. The application owns its network adapter, MAC usage, IP/DHCP, protocols and any driver or width/clock adaptation; the PMC does not enforce the application TX source MAC. Preserve frame admission, byte lanes, discard and backpressure semantics from the joint amendment. Management has priority at frame boundaries; no lossless application service or symmetric fairness is promised. Shared MAC restart on management lease turnover can interrupt application traffic.
- Omit unused attachment resources at build time. Preserve management when either path is absent, congested or under application reset. Verify each selected composition and preserve open isolation and physical acceptance gaps.

Application reset, native LiteX CPU hold/release, bounded SRAM/DDR access, UARTCrossover, native BIOS Serial Flash Loader (SFL), LiteScope, video/input and other virtual I/O are application-owned uses. App-only reset leaves PMC and FPGA configuration running. Direct Etherbone/Wishbone transfers to an explicitly mapped memory slave do not require a running CPU; memory initialization, execution handoff and reset remain application responsibilities. Alternatively, a running CPU can load RAM via native BIOS/SFL through remote UART. A Linux application owns its CPU, RAM, boot firmware, network adapter and stack; no Linux-specific PMC feature is required. These are optional capabilities, not claims of implementation or qualification. The retained PRP demonstrates three configurations: Slot 0 PMC-only, Slot 1 CPU-less color bars, Slot 2 native LiteX CPU/BIOS, RAM, video terminal and a five-register UARTCrossover window. Neither reference application uses the optional L2 attachment or a direct memory/reset aperture. Historical Slot 2 hybrid UART loading and RAM execution demonstrated a 331-byte payload and five successful challenges with concurrent PMC access, but two of four RAM banks failed and full native SFL remains open. PRP is a reference example, not the limit of the architecture; retain independent PMC qualification of both optional interfaces, and distinguish outstanding existing PRP acceptance obligations from any new proposal to extend examples.

| Optional application capability | Interface and ownership | Retained PRP scope |
| --- | --- | --- |
| Remote peripherals | Host Etherbone through a designated Wishbone slave to app-owned control/status | Slot 2 exposes five UARTCrossover registers |
| UARTCrossover | App-owned remote UART console via the designated Wishbone window | Slot 2 BIOS console and hybrid load |
| CPU reset or hold/release | App-local control and handoff, optionally exposed through a bounded register window. PMC remains operational during app-only reset | No dedicated remote reset aperture |
| SRAM/DDR | Explicitly mapped app-owned memory slave with bounded access and defined initialization | Slot 2 integrated RAM with two failing banks on the retained deployment, no direct memory aperture |
| CPU-independent loading | Etherbone writes an expressly mapped memory slave while the CPU is stopped or absent. App owns verification, reset and execution handoff | No direct loader aperture |
| Native BIOS/SFL via UART | Running app CPU and BIOS accept serial traffic through UARTCrossover and load RAM | 331-byte hybrid transfer and five challenge responses. Full native SFL remains open |
| LiteScope | App-owned analyzer, signals and bounded access where exposed | Optional capability |
| Networking and Linux | Optional 32-bit L2, with application-owned adaptation, driver, stack and protocols. Linux also needs its own CPU, RAM and boot chain | Neither reference app uses L2. Slot 2 uses a bare-metal BIOS |
| Virtual peripherals | App-specific video, input or other I/O via the applicable local resource, bounded Wishbone or app L2 | Slot 1 color bars, Slot 2 video terminal and UART |

Requirements and source · [PMC contract and joint amendment](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md), [application integration §§5–20](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt), [original Direct owner input §5](../../PANOLAB_DIRECT_owner_input_v1_0.txt), [host interface §§10–19](../../PANOLAB_HOST_INTERFACE_MINIMAL_SOFTWARE_ARCHITECTURE_V1_0_FINAL.txt), [management bounds](../../../shared/pmc/management.py), [Slot 2 composition](../../../projects/prp/qualification.py). Evidence · [PRP](../../../projects/prp/README.md) and [PMC engineering acceptance](../../../projects/pmc/README.md#r7-preliminary-engineering-acceptance).

### DOCS-03

**Product architecture.** Intended system composition. Applies to the Host Interface, FPGA target, and application integration. Color identifies the host, PMC, application and board-support roles. [DOCS-13](#docs-13) expands the host traffic paths. [DOCS-15](#docs-15) expands logical launch.

```mermaid
---
config:
  themeVariables:
    fontSize: 13px
  flowchart:
    nodeSpacing: 28
    rankSpacing: 32
    curve: linear
---
flowchart TB
    H("Host Interface<br/>Discovery · Control<br/>Communication")
    subgraph F["FPGA target"]
      direction TB
      P("CPU-less PMC<br/>Management · Identity<br/>Ethernet · Control")
      subgraph A["Application · Hardware and software"]
        direction TB
        CPU["Processors"]
        IP["LiteX IP"]
        HD["Custom HDL"]
        IO["Peripherals"]
        RAM["Memory"]
        SW["Software"]
        CPU & IP & HD ~~~ IO & RAM & SW
      end
      B("Board support<br/>For PMC and application")
      P -.- A
      A --- B
    end
    H <--> F
style H fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P fill:#e5ecff,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style A fill:#4e985c20,stroke:#4e985c,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style HD fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style IP fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style CPU fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style SW fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style IO fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style RAM fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style B fill:#faf1dc,stroke:#ae7b25,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
style F fill:transparent,stroke:#8795aa,stroke-dasharray:6 4,rx:8px,ry:8px,stroke-width:1.4px
```

The Host Interface discovers and validates devices, controls them through the management ABI and communicates over the selected interfaces. The target composes the PMC and application as peers. The BSP supports both, adapting clocks, resets and board resources as required. Application hardware and software may include an optional CPU, native LiteX IP, custom HDL, peripherals and memory. Custom HDL remains subject to the existing source ownership and dependency policy. The original application specification concludes with four steps. Instantiate the PMC and application, connect the required interfaces, then build using LiteX. The device operates independently of the development laboratory ([DOCS-12](#docs-12)). [Host Interface](../../PANOLAB_HOST_INTERFACE_MINIMAL_SOFTWARE_ARCHITECTURE_V1_0_FINAL.txt) · [Application integration specification](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) · [Source and project architecture](../../PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md)

The host reaches mandatory management through the shared physical link. Either optional attachment can be omitted independently. App L2 carries the Ethernet header and payload without preamble or FCS, with low-byte-first data, valid, ready, first, last and error. Earlier beats enable all lanes and the last beat enables contiguous low lanes. A fresh first discards an incomplete TX prefix. The designated slave exposes bounded application-owned resources. Both remote and proposed local launch requests go through admission ahead of one BSP backend ([DOCS-15](#docs-15)). [DOCS-08](#docs-08) traces the packet and lease flows. [PMC contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) · [PMC composition](../../../shared/pmc/core.py) · [Rev B BSP](../../../boards/pano_g2_rev_b/bsp.py)

| Role | Responsibility |
| --- | --- |
| PMC | Mandatory management, shared MAC, DHCP lease, bounded Etherbone, identity, private CSR ABI and remote logical request |
| Application | Owns payload, local reset and any optional Wishbone slave or L2 adaptation |
| BSP | Board PHY, clock/reset and button semantics, validated logical slot map and single vendor launch backend |
| Golden Slot 0 | Proposed single maintenance, bounded flash and boot-policy application. Implementation and name remain open |
| Temporary SRAM bridge | Independent external provisioning, readback and recovery during temporary fabric replacement |
| PRP | Reference compositions and scoped qualification evidence across PMC-only, color bars and Slot 2 LiteX |
| Host | Discover and validate device/map, issue bounded requests and independently verify reconnect, destination and application behavior |

### DOCS-13

**Two logical Ethernet paths.** Source-backed PMC and BSP boundaries with illustrative app endpoints. Applies to logical addressing, mandatory management and independent optional attachments. Dashed links mark optional attachments. Blue identifies PMC logic, green app resources, amber board adaptation and gray the external network.

```mermaid
---
config:
  themeVariables:
    fontSize: 13px
  flowchart:
    nodeSpacing: 28
    rankSpacing: 32
    curve: linear
---
flowchart TB
    N("External Ethernet network<br/>Hosts and services")
    B("Rev B board Ethernet PHY<br/>GMII / MII")
    subgraph P[" "]
      direction TB
      S("CPU-less PMC<br/>Shared LiteEth MAC<br/>Frame admission<br/>TX arbitration")
      M("Mandatory management<br/>Primary MAC<br/>ARP · IPv4 · UDP<br/>Hardware DHCP<br/>Etherbone · Private CSRs")
      L("Optional application<br/>Secondary MAC<br/>Layer 2 Ethernet frames<br/>32-bit RX and TX")
      S --- M
      S --- L
    end
    subgraph A["Application"]
      C("Designated hardware slave<br/>CSRs · UART · Memory")
      E("App-owned network adapter<br/>Driver or protocol logic")
    end
    N --- B --- S
    M -.->|Optional 32-bit Wishbone| C
    L <-.->|Optional 32-bit Ethernet| E
style N fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style S fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style B fill:#faf1dc,stroke:#ae7b25,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
style P fill:transparent,stroke:#8795aa,stroke-dasharray:6 4,rx:8px,ry:8px,stroke-width:1.4px
style M fill:#d8e3fb,stroke:#8199c9,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style L fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style C fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style E fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style A fill:transparent,stroke:#8795aa,rx:8px,ry:8px,stroke-width:1.4px
```

The physical network enters through the board PHY and a shared MAC core. The primary address serves the mandatory hardware management stack. DHCP maintains the lease and Etherbone drives the private CSR branch and optional designated app slave. The independently optional secondary address identifies frames for the app-owned adapter on the same MAC core. [DOCS-08](#docs-08) expands framing, clock crossings, widths and lease behavior. [PMC contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) · [PMC composition](../../../shared/pmc/core.py) · [Management endpoint](../../../shared/pmc/management.py)

### DOCS-08

**Rev B Ethernet datapath and management separation.** Source-backed as-built view. Applies to the native 32-bit PMC system path and optional L2 contract, with board-specific PHY framing. The green card identifies the independently optional app connection.

```mermaid
---
config:
  themeVariables:
    fontSize: 13px
  flowchart:
    nodeSpacing: 28
    rankSpacing: 32
    curve: linear
---
flowchart TB
    H("Physical Ethernet PHY<br/>Rev B · 8-bit GMII / 4-bit MII")
    M("Native 8-bit MAC framing<br/>Preamble · CRC/FCS · Padding")
    C("Native width conversion<br/>8 ↔ 32 bits · 32-bit CDC")
    subgraph F["32-bit PMC system datapath · 125 MHz on Rev B"]
      direction TB
      S("Frame admission<br/>32-bit TX arbitration")
      P("Mandatory management<br/>ARP · IPv4 · UDP<br/>DHCP · Etherbone")
      A("Optional application<br/>Native 32-bit L2<br/>RX and TX")
      S --- P
      S --- A
    end
    H --- M --- C --- F
style H fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style C fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style M fill:#faf1dc,stroke:#ae7b25,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
style F fill:#4269c622,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style S fill:#d8e3fb,stroke:#8199c9,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style P fill:#d8e3fb,stroke:#8199c9,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style A fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
```

RX checks frames at byte width, widens them before packet buffering and CDC, then distributes 32-bit beats to management and, when fitted, an eligible app frame copy. App RX backpressure does not block management. With app L2 enabled, TX chooses a frame at system width before the CDC. Without it, management feeds the TX boundary buffer directly. Native TX narrows in the PHY TX domain and formats at byte width. DHCP sets the management IP/valid state. Etherbone separately reaches Wishbone, including the private CSR bank and any optional designated slave. `pmc_net` uses the system clock with separate lease-restart reset. [PMC composition](../../../shared/pmc/core.py) · [RX admission](../../../shared/pmc/admission.py) · [Native MAC core](../../../third_party/liteeth/a54c730c-pristine/src/liteeth/mac/core.py) · [DHCP](../../../shared/pmc/dhcp.py) · [Management endpoint](../../../shared/pmc/management.py)

| Property | PMC management path | Application L2 path |
| --- | --- | --- |
| MAC identity | Immutable build-time management MAC | Separate assigned unicast MAC. Application sets its TX source |
| Physical Ethernet | Shared physical MAC and PHY | Same physical MAC and PHY |
| Network layer | Hardware ARP and IPv4, UDP for DHCP and Etherbone | Native L2 handoff, with any higher layers owned by the application |
| IP | PMC obtains its management IPv4 lease via DHCP | Application selects its own addressing and DHCP or other configuration when needed |
| Interface | Etherbone to private common CSRs and, when enabled, a bounded designated Wishbone slave | Optional native 32-bit RX/TX frame endpoints and application-owned adapter, driver and protocols |
| Purpose | Device discovery, management, logical reconfiguration and optional bounded hardware access | Application-specific traffic |
| CPU | Management runs entirely in hardware | Application CPU optional. Hardware endpoints can implement their own protocols |
| Presence | Mandatory in every compatible image. Designated Wishbone is optional | Optional independently of designated Wishbone |

| Stage | Data bits per beat or physical transfer | Behavior |
| --- | ---: | --- |
| Rev B GMII pins | 8 | Byte per transfer, 125 MHz |
| Rev B MII pins | 4 | Nibble per transfer, 25 or 2.5 MHz |
| Native PHY facing the MAC | 8 | GMII passes bytes. MII packs/unpacks two nibbles per byte |
| Native MAC framing and checks | 8 | PHY-clocked preamble, CRC/FCS and padding or length processing |
| Native conversion | 8 → 32 RX, 32 → 8 TX | Conversion in the respective PHY clock domain |
| Buffered CDC | 32 | RX after widening and packet-drop FIFO. TX before narrowing |
| System MAC ports and buffers | 32 | Full RX/TX beats |
| MAC packetizer, depacketizer and EtherType crossbar | 32 | Management frame and payload beats |
| RX admission and distribution | 32 | Management admission and optional independent app frame copy |
| TX arbitration | 32 | Optional app queue and management-priority frame selection |
| ARP, IPv4 and UDP | 32 | Native protocol streams |
| DHCP and Etherbone UDP | 32 | UDP payload beats, with lease and bus functions separate |
| Native management and optional app Wishbone | 32 | Data words and four byte selects. The management master uses a 30-bit word address, translated to the app window offset |
| Optional app RX/TX | 32 | Ethernet frames with four byte enables and four error bits |

Widths describe payload beats, bus data words or active physical lines as labeled. MAC addresses are 48 bits, IPv4 addresses 32 bits and UDP ports 16 bits. Etherbone uses wire byte addresses and 8-bit record count and byte-enable fields. [Native protocol layouts](../../../third_party/liteeth/a54c730c-pristine/src/liteeth/common.py) · [GMII/MII selection](../../../third_party/liteeth/a54c730c-pristine/src/liteeth/phy/parallel/gmii_mii.py) · [MII conversion](../../../third_party/liteeth/a54c730c-pristine/src/liteeth/phy/parallel/mii.py)

The management composition sets `dw` to 32 and leaves formatting in the native PHY clock domains. [`shared/pmc/core.py:206–210`](../../../shared/pmc/core.py)

```python
        dw = 32
        self.mac = mac = LiteXModule()
        mac.core = LiteEthMACCore(phy, dw, with_sys_datapath=False,
            with_preamble_crc=True, with_store_and_forward=True,
            tx_cdc_buffered=True, rx_cdc_buffered=True, sys_clk_freq=freq)
```

Both app constructors use the same 32-bit endpoint description. [`shared/pmc/core.py:113,153`](../../../shared/pmc/core.py)

```python
        desc = eth_phy_description(32)
```

| Boundary | Standard to preserve |
| --- | --- |
| PMC system packet path | Native 32-bit beats through MAC system endpoints and management protocols |
| Optional app L2 | Native 32-bit frames under the joint interface amendment. App owns further adaptation |
| Management and designated app Wishbone | Native 32-bit data with bounded access |
| External PHY and MAC wire side | BSP-specific pins and timings. Use native PHY framing appropriate to the board, byte-wide on Rev B |

Original PMC §18, Application §11 and Virtual I/O specified 8-bit app endpoints. Rebaseline rule 4 separately removed mandatory system and app widths and preferred evaluating native 32-bit. The joint contract records passing 8/32/64-bit native frame tests and selects 32 bits for the system path and app attachment, matching DHCP/Etherbone. Carry the effective interfaces into the consolidation without redesign. [Original PMC §18, line 759](../../PANOLAB_PMC_MINIMAL_HARDWARE_ARCHITECTURE_V1_0_FINAL.txt) · [Application §11, line 456](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) · [Virtual I/O, line 587](../../PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) · [Rebaseline rule 4, line 34](../../PANOLAB_PMC_TRUSTED_COMPONENT_REBASELINE_DIRECTIVE.txt) · [Joint contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md#joint-pmc--application-ethernet-interface-amendment)

R5 moved formatting/checking into the byte-wide PHY clock domains to avoid the repeated 32-bit per-lane CRC selection critical path. Retained routed fixtures met 125 MHz. [Integration rationale, `shared/pmc/core.py:211–214`](../../../shared/pmc/core.py) · [PMC routed fixture report](../../../projects/pmc/README.md)

| Retained R5 ISE fixture at 125 MHz | Worst system slack | Slice LUTs | Timing violations |
| --- | ---: | ---: | ---: |
| Management only | +0.324 ns | 5,226 | 0 |
| Application loopback | +0.201 ns | 5,612 | 0 |

| Raw capacity at one transfer per cycle | Calculation | Rate before overhead |
| --- | --- | ---: |
| System-side beat | 32 bits × 125 MHz | 4 Gbit/s |
| Rev B GMII transfer | 8 bits × 125 MHz | 1 Gbit/s |

The raw calculation describes capacity before framing, buffering and stalls. Historical digital app throughput was about 717/686 Mbit/s TX/RX at equal clocks and 518/577 Mbit/s in the distinct-clock fixture. The later Rev B GTX phase correction demonstrated physical DHCP, ARP and Etherbone. Physical application L2 throughput and live mode-switch qualification remain open. PRP routed evidence has separate fixture provenance. [Digital measurements and gaps](../../../projects/pmc/README.md) · [Physical GTX correction](../../../boards/pano_g2_rev_b/README.md) · [PRP evidence](../../../projects/prp/README.md)

The source and retained generated Slot 0 HDL agree with the documented 32-bit system and app interface selection, native PHY-domain byte processing and distinct PHY pin widths. The generated Slot 0 fixture corroborates the shared MAC stages without exercising optional app L2. Keep this source conclusion, the routed fixtures, digital throughput and physical qualification at their respective evidence levels. Width review job `473d7f602dd9409b8e48f16515d0aae5` records the trace, including `build/platform-production-source-check-slot0-final/gateware/pmc.v:2551,2848`.

### DOCS-09

**Four application attachment configurations.** Intended composition with source-backed independent compile-time options. Applies to attachment selection and omission of unused resources. Each panel shows mandatory management and both attachment positions. Solid connectors trace selected paths from the PMC through the interface to the application. Dashed stubs and an × below each absent interface mark the disconnected paths. Examples illustrate possible app roles.

```mermaid
---
config:
  block:
    padding: 8
---
block-beta
columns 2
block:P0
  columns 2
  P0H["Management only"]:2
  P0P["CPU-less PMC · Management"]:2
  P0W["32-bit Wishbone"] P0E["32-bit Ethernet L2"]
  P0X["×"] P0Y["×"]
  P0A["Application<br/>Independent hardware<br/>or standalone app"]:2
end
block:P1
  columns 2
  P1H["Managed application"]:2
  P1P["CPU-less PMC · Management"]:2
  P1W["32-bit Wishbone"] P1E["32-bit Ethernet L2"]
  P1X["·"] P1Y["×"]
  P1A["Application<br/>Remote UART, registers,<br/>memory or instrumentation"]:2
end
block:P2
  columns 2
  P2H["Networked application"]:2
  P2P["CPU-less PMC · Management"]:2
  P2W["32-bit Wishbone"] P2E["32-bit Ethernet L2"]
  P2X["×"] P2Y["·"]
  P2A["Application<br/>Independent Ethernet<br/>application"]:2
end
block:P3
  columns 2
  P3H["Fully connected application"]:2
  P3P["CPU-less PMC · Management"]:2
  P3W["32-bit Wishbone"] P3E["32-bit Ethernet L2"]
  P3X["·"] P3Y["·"]
  P3A["Application<br/>Remote hardware control<br/>and independent networking"]:2
end
P0P -.- P0W
P0W -.- P0X
P0P -.- P0E
P0E -.- P0Y
P1P === P1W
P1W === P1A
P1P -.- P1E
P1E -.- P1Y
P2P -.- P2W
P2W -.- P2X
P2P === P2E
P2E === P2A
P3P === P3W
P3W === P3A
P3P === P3E
P3E === P3A
style P0 fill:transparent,stroke:#8795aa,rx:8px,ry:8px,stroke-width:1.4px
style P1 fill:transparent,stroke:#8795aa,rx:8px,ry:8px,stroke-width:1.4px
style P2 fill:transparent,stroke:#8795aa,rx:8px,ry:8px,stroke-width:1.4px
style P3 fill:transparent,stroke:#8795aa,rx:8px,ry:8px,stroke-width:1.4px
style P0H fill:transparent,stroke:none,font-weight:bold,rx:8px,ry:8px,stroke-width:1.4px
style P1H fill:transparent,stroke:none,font-weight:bold,rx:8px,ry:8px,stroke-width:1.4px
style P2H fill:transparent,stroke:none,font-weight:bold,rx:8px,ry:8px,stroke-width:1.4px
style P3H fill:transparent,stroke:none,font-weight:bold,rx:8px,ry:8px,stroke-width:1.4px
style P0P fill:#e5ecff,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style P1P fill:#e5ecff,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style P2P fill:#e5ecff,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style P3P fill:#e5ecff,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style P0A fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P0W fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P0E fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P1A fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P1E fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P2A fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P2W fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P3A fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P1W fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style P2E fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style P3W fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style P3E fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style P0X fill:transparent,stroke:none,color:#8795aa,font-weight:bold,rx:8px,ry:8px,stroke-width:1.4px
style P0Y fill:transparent,stroke:none,color:#8795aa,font-weight:bold,rx:8px,ry:8px,stroke-width:1.4px
style P1Y fill:transparent,stroke:none,color:#8795aa,font-weight:bold,rx:8px,ry:8px,stroke-width:1.4px
style P2X fill:transparent,stroke:none,color:#8795aa,font-weight:bold,rx:8px,ry:8px,stroke-width:1.4px
style P1X fill:transparent,stroke:none,color:transparent,rx:8px,ry:8px,stroke-width:1.4px
style P2Y fill:transparent,stroke:none,color:transparent,rx:8px,ry:8px,stroke-width:1.4px
style P3X fill:transparent,stroke:none,color:transparent,rx:8px,ry:8px,stroke-width:1.4px
style P3Y fill:transparent,stroke:none,color:transparent,rx:8px,ry:8px,stroke-width:1.4px
```

Select the two attachments independently when elaborating a target. Management-only has both absent, managed has only designated Wishbone, networked has only L2, and fully connected has both. These are four compositions of one PMC. Omit the designated window when no `app_bus` is supplied and omit the application frame ports and their queues when `application_mac` is absent. Omit unused app-side adapters, buffers and protocol logic as well. The application CPU, if any, is an independent choice. Common management remains present throughout. [Application integration §§8–11](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) · [PMC composition](../../../shared/pmc/core.py) · [Wishbone window](../../../shared/pmc/management.py)

### DOCS-10

**Direct memory and peripheral access.** Source-backed PMC boundary and intended application mappings. Applies to CPU-independent direct Etherbone access and app-owned initialization and reset. The dashed link marks the optional designated window. App-local initialization and CPU handoff are described below.

```mermaid
---
config:
  themeVariables:
    fontSize: 13px
  flowchart:
    nodeSpacing: 28
    rankSpacing: 32
    curve: linear
---
flowchart TB
    H("Host computer · LiteX tools")
    subgraph P["CPU-less PMC"]
      E("LiteEth Etherbone<br/>32-bit Wishbone master")
    end
    subgraph F["Application-owned designated resources"]
      W("Bounded 32-bit<br/>Wishbone slave")
      C("Control<br/>CSRs · Reset")
      M("Peripherals<br/>UART · I/O")
      I("Memory<br/>BRAM · DDR")
      W --- I
      W --- M
      W --- C
    end
    H -->|Ethernet| P
    P -.->|Optional window| F
style H fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P fill:#4269c622,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style E fill:#d8e3fb,stroke:#8199c9,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style F fill:#4e985c20,stroke:#4e985c,stroke-dasharray:6 4,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style C fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style M fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style I fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style W fill:#e8f3e9,stroke:#4e985c,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
```

The original owner input §5.3 specifies workstation → Ethernet → LiteEth/Etherbone → Wishbone → FPGA registers and memory, using existing LiteX host tools. Under the effective PMC contract that path reaches app-owned resources only through the designated slave's configured range. Expose explicitly selected control/status and memory regions, framebuffer, instrumentation and peripherals. The whole application bus stays private. Transfers can proceed with the CPU stopped or absent when the mapped hardware is clocked, ready and out of reset. App clock/reset and DDR initialization are separate prerequisites. Writing memory and releasing a CPU to execute it are separate operations. The retained Slot 2 window exposes only five UARTCrossover registers. Its CPU-assisted UART load is separate evidence, with direct memory/reset access still unqualified. [Original Direct owner input §5.3](../../PANOLAB_DIRECT_owner_input_v1_0.txt) · [PMC contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) · [Management bounds](../../../shared/pmc/management.py) · [PRP evidence](../../../projects/prp/README.md)

### DOCS-11

**Future RISC-V Linux networking over native app L2.** Source-verified candidate components and proposed integration. Applies to app-owned networking and its separation from the PMC Etherbone Wishbone attachment. Dashed links and direction labels identify the two proposed frame paths. Solid links trace the adapter and app-local interfaces within that candidate.

```mermaid
---
config:
  themeVariables:
    fontSize: 13px
  flowchart:
    nodeSpacing: 28
    rankSpacing: 32
    curve: linear
---
flowchart TB
    P("PMC · Secondary MAC<br/>Native 32-bit L2 frames")
    subgraph A[" "]
      direction TB
      I("Native LiteEth interface<br/>App-owned packet adapter")
      C["RX packet slots"]
      T["TX packet slots"]
      R["CSRs / IRQ"]
      W("Application SoC<br/>Local Wishbone bus")
      L("RISC-V Linux<br/>Driver · eth0 · IP · TCP/IP")
      I --- C & T & R
      C & T & R --- W
      W --- L
    end
    P -.->|app_rx ↓| I
    I -.->|app_tx ↑| P
style P fill:#e5ecff,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style A fill:#4e985c20,stroke:#4e985c,stroke-dasharray:6 4,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style I fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style L fill:#d8ecdb,stroke:#83ad88,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style R fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style T fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style C fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style W fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
```

The pinned `LiteEthMACWishboneInterface` exposes native frame `sink` and `source`, connects them to `LiteEthMACSRAM`, and presents `bus_rx` and `bus_tx` for the packet slots. The SRAM reader/writer provide CSRs and events for RX availability and TX completion, combined through `SharedIRQ`. Wire PMC `app_rx` into the adapter sink and the adapter source into PMC `app_tx`. Map the slots and CSRs to the app-local SoC bus and route the IRQ through the app interrupt controller. Linux owns the driver, `eth0`, application MAC, IP, TCP and DHCP. The optional PMC Etherbone/Wishbone window is independent of these local buses. The candidate uses native handshaked frame streams and CPU-accessible packet SRAM. It needs neither virtual GMII nor mandatory DMA.

Source inspection confirms the reusable blocks. Integration still needs device-tree and driver adaptation, including the actual packet-memory map, CSR/event and IRQ contract, MAC provisioning and link reporting. The pinned stock LiteX Ethernet helper and DTS generator provide reference mappings for their expected full PHY-facing configuration. Confirm byte order, final-lane semantics, slot sizing, clock/reset adaptation and congestion behavior, then qualify the selected Linux driver and board behavior. Compatibility and physical operation remain open. [Pinned LiteEth Wishbone interface](../../../third_party/liteeth/a54c730c-pristine/src/liteeth/mac/wishbone.py) · [Pinned LiteEth SRAM](../../../third_party/liteeth/a54c730c-pristine/src/liteeth/mac/sram.py) · [Pinned LiteX SoC helper](../../../third_party/litex/afed6623-pristine/src/litex/soc/integration/soc.py) · [Pinned LiteX DTS generator](../../../third_party/litex/afed6623-pristine/src/litex/tools/litex_json2dts_linux.py)

### Logical reconfiguration and physical ownership

The BSP owns PHY timing, physical clock/reset adaptation and sampled button semantics. Rev B uses PHY-derived 125 MHz for the PMC system clock. The board bus uses eight active data lines in GMII and four in MII. The native PHY presents an 8-bit MAC-facing stream in both modes (DOCS-08). Preserve a vendor-neutral logical FPGA configuration/reconfiguration boundary; ICAP is the Xilinx implementation, not the common architectural name. Other families may provide native remote-update mechanisms and require their own BSP qualification. The Rev B backend maps logical slots through the validated board layout to the existing single Spartan-6 ICAP sequencer. The current slot requests full reload and Slot 0 is the recovery target, not necessarily physical flash address zero. Unknown targets or an absent qualified map inhibit launch. IPROG triggers a native configuration-engine read and full fabric replacement, including PMC. The host CSR request supplies no completion or health acknowledgment. Same-image reload needs independent restart evidence.

Propose an optional trusted local logical-slot request with a grant on backend capture, independent of DHCP. Use one admission point and the existing backend for host and local requests, with deterministic arbitration and reset-safe request/target handling. A shared interlock must exclude launches during flash ownership, erase/program, verification, metadata commit or an unsafe bus state. Reset or uncertainty must leave launch inhibited until safety is established. Keep the existing host wire ABI, including CSR semantics and remote lease admission. The local request and interlock are open design work. The proposal uses the single existing reconfiguration controller and preserves the common interface.

The grant records capture of the request and slot together. Destination identity and application checks establish completion. Clear unaccepted requests on reset or inhibit and require a fresh request before another attempt. Arbitration priority and the exact handshake remain for design review.

Distinguish a physical configuration reset from a PLL or fabric reset and from the sampled maintenance input. Qualify those effects on Rev B. Other BSPs must establish their own reset, configuration timing and recovery behavior against the logical contract.

Requirements and source · [PMC contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md), [common registers](../../../shared/pmc/registers.py), [PMC composition](../../../shared/pmc/core.py), [Rev B BSP](../../../boards/pano_g2_rev_b/bsp.py). Evidence · DOCS-04 and the ledger section “Platform production source consolidation.”

### DOCS-15

**Logical slot selection and configuration.** Existing host path and proposed local request and interlock. Dashed edges mark proposed relationships. Applies to the common CSR ABI and BSP ownership of physical configuration.

```mermaid
---
config:
  block:
    padding: 16
---
block-beta
columns 2
H["Host Interface<br/>Etherbone to private PMC CSR"] A["Trusted local application<br/>Proposed logical-slot request"]
R["Existing remote path<br/>Lease checks and admission"] L["Proposed local path<br/>Grant on capture"]
Q["Common launch admission and logical-slot capture<br/>Proposed shared flash/launch interlock"]:2
B["BSP · Validated slot mapping and single launch backend"]:2
F["Native FPGA configuration hardware · Rev B ICAP/IPROG"]:2
H --> R
A -.-> L
R --> Q
L -.-> Q
Q --> B
B --> F
classDef host fill:#eef0f2,stroke:#64748b,color:#172235,rx:7px,ry:7px
class H host
class F host
classDef app fill:#e9f3eb,stroke:#509b59,color:#153d25,rx:7px,ry:7px
class A app
classDef pmc fill:#e9effb,stroke:#4273df,color:#172c59,rx:7px,ry:7px
class R pmc
class Q pmc
classDef future fill:#f8f2e7,stroke:#bf8b33,color:#493414,stroke-dasharray:6 4,rx:7px,ry:7px
class L future
classDef board fill:#f8f2e7,stroke:#bf8b33,color:#493414,rx:7px,ry:7px
class B board
```

The existing host request enters through the PMC common CSR ABI. The local proposal adds a trusted request at the same admission boundary, with grant on capture and a shared safety interlock. Both routes use the single BSP backend. Native configuration replaces the whole fabric, and destination checks establish completion. [Common registers](../../../shared/pmc/registers.py) · [PMC composition](../../../shared/pmc/core.py) · [Rev B BSP](../../../boards/pano_g2_rev_b/bsp.py)

### Laboratory, reference deployment and flash access

### DOCS-05

**Laboratory agent authority and engineering access.** Source-backed organizational and deployment view. Applies to owner direction, scoped implementation, independent verification and authorized publication.

```mermaid
---
config:
  block:
    padding: 16
---
block-beta
columns 3
O["Owner · Direction and approval"]:3
C["ChatGPT · Systems engineering and independent verification"]:3
L["PanoLab Direct Laboratory · Authenticated MCP"]:3
X["Codex<br/>Scoped work and evidence"] G["GitHub<br/>Authorized publication"] F["FPGA device<br/>Ethernet and USB/JTAG"]
O --> C
C --> L
L --- X
L --> G
L --- F
classDef h fill:#eef0f2,stroke:#64748b,color:#172235,rx:7px,ry:7px
class O h
class C h
class L h
class X h
class G h
classDef b fill:#f8f2e7,stroke:#bf8b33,color:#493414,rx:7px,ry:7px
class F b
```

The owner directs ChatGPT. ChatGPT scopes and independently verifies Codex work. The laptop laboratory runs the managed work and supplies engineering access and evidence. Authorized Git operations publish to GitHub. [DOCS-02](#docs-02) expands the lab deployment and [DOCS-12](#docs-12) shows its relationship to the standalone product. [Engineering policy](../../../AGENTS.md) · [Lab architecture](../../../docs/ARCHITECTURE.md)

### DOCS-12

**Laboratory, reusable device and reference deployment.** System context with historical Rev B reference compositions and a dashed future product direction. Applies to the boundary between engineering and runtime, and to retained versus proposed Slot 0 roles.

```mermaid
---
config:
  themeVariables:
    fontSize: 13px
  flowchart:
    nodeSpacing: 28
    rankSpacing: 32
    curve: linear
---
flowchart TB
    L("PanoLab Direct Laboratory<br/>Development · Build<br/>Test · Programming")
    subgraph D["Standalone PanoLab device architecture"]
      direction TB
      P("PMC<br/>Management")
      A("Application (optional)<br/>Hardware + software")
      B("Board support package<br/>Supports both")
      A --- B
      P --- B
    end
    R("Reference platform<br/>Retained Rev B<br/>Slot 0 · PMC only<br/>Slot 1 · Color bars<br/>Slot 2 · Development<br/>SoC")
    G("Golden Slot 0<br/>Future objective<br/>Boot and recovery<br/>Flash maintenance<br/>Transactional updates<br/>pending · Name open")
    L --> D
    D --- R
    D -.- G
style L fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style D fill:transparent,stroke:#8795aa,rx:8px,ry:8px,stroke-width:1.4px
style P fill:#e5ecff,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style A fill:#e8f3e9,stroke:#4e985c,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style R fill:#e8f3e9,stroke:#4e985c,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style B fill:#faf1dc,stroke:#ae7b25,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
style G fill:#faf1dc,stroke:#ae7b25,stroke-dasharray:6 4,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
```

The lab supports engineering and provisioning. The device runs independently over Ethernet with board support for the mandatory PMC and any application. The retained PRP illustrates three image compositions. The separate future branch proposes a unified golden Slot 0 flash and recovery application. Anchor naming remains open, and the historical transactional update objective awaits adoption and qualification. [DOCS-04](#docs-04) covers the observed PRP transitions and [DOCS-07](#docs-07) covers proposed boot policy. [Lab architecture](../../../docs/ARCHITECTURE.md) · [PRP evidence](../../../projects/prp/README.md) · [Anchor evidence](../../../projects/anchor/README.md)

### DOCS-04

**Historical physical observation on the retained configuration.** Applies to PRP-7/8 and the six directed transitions. Bidirectional connectors summarize the six directed December 11 ledger observations. DOCS-06 covers independent recovery and DOCS-07 covers proposed boot policy.

```mermaid
---
config:
  block:
    padding: 22
---
block-beta
columns 2
B["Cold boot · Retained PRP"]:2
S0["Slot 0 · PMC-only management"]:2
S1["Slot 1 · CPU-less color bars"] S2["Slot 2 · LiteX SoC and remote UART"]
B --> S0
S0 <--> S1
S0 <--> S2
S1 <--> S2
classDef b fill:#f8f2e7,stroke:#bf8b33,color:#493414,rx:7px,ry:7px
class B b
classDef p fill:#e9effb,stroke:#4273df,color:#172c59,rx:7px,ry:7px
class S0 p
classDef a fill:#e9f3eb,stroke:#509b59,color:#153d25,rx:7px,ry:7px
class S1 a
class S2 a
```

Cold boot reached Slot 0 and ICAP traversed all six directed edges on the retained configuration. A common CSR request maps a logical slot through the BSP's validated same-unit private layout to IPROG. The retained Slot 0 was PMC-only. Preserve all six direct edges as existing capability and keep forced fallback, same-image reload, final source-to-bitstream, installed-artifact and application qualification open. [Evidence ledger](../../../docs/EVIDENCE.md#platform-production-source-consolidation--2026-12-10-utc)

### DOCS-06

**Flash access and logical regions.** Source-backed external programming and native configuration, with proposed bounded in-system ownership. Applies to provisioning, configuration reads, protected regions and launch safety. The proposed maintenance column marks the future application path.

```mermaid
---
config:
  themeVariables:
    fontSize: 13px
  flowchart:
    nodeSpacing: 28
    rankSpacing: 32
    curve: linear
---
flowchart TB
    E("External JTAG<br/>Initial provisioning")
    N("Native FPGA<br/>Configuration")
    U("Golden Slot 0 app<br/>Proposed updates")
    J("Temporary SRAM<br/>JTAG-to-SPI bridge")
    C("Cold startup<br/>or warm ICAP")
    S("App SPI controller<br/>Firmware or logic")
    subgraph F["Physical configuration flash · Rev B 16 MiB SPI NOR"]
      direction LR
      G["Golden<br/>Protected"]
      A["Applications<br/>Bounded writes"]
      B["Boot state<br/>Proposed"]
      I["Identity erase unit<br/>Protected"]
      G ~~~ A ~~~ B ~~~ I
    end
    E --- J
    N --- C
    U -.- S
    J <-->|Read / write| F
    C ---|Bitstream read ↑| F
    S <-.->|Bounded read / write| F
style E fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style J fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style N fill:#e5ecff,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style C fill:#e5ecff,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style U fill:#e8f3e9,stroke:#4e985c,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style S fill:#e8f3e9,stroke:#4e985c,color:#153d25,rx:8px,ry:8px,stroke-width:1.4px
style F fill:#ae7b2522,stroke:#ae7b25,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
style G fill:#f2e4c3,stroke:#be9a59,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
style A fill:#f2e4c3,stroke:#be9a59,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
style B fill:#f2e4c3,stroke:#be9a59,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
style I fill:#f2e4c3,stroke:#be9a59,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
```

The laptop runs openFPGALoader over USB to the Xilinx programmer, which loads the temporary bridge through JTAG into Spartan-6 configuration SRAM. The bridge accesses the Rev B 16 MiB NOR over SPI for external provisioning, readback and independent recovery. Loading it into configuration SRAM replaces the entire running design and requires no functioning PMC or application. Native startup is performed by the configuration engine before any PMC or application exists; warm logical-slot commands reach the same engine through the BSP. The configuration engine reads the selected SPI image; it is not a general PMC flash data path. A future Slot 0 image may program via its own bounded SPI controller, with host operations mediated by the selected app attachment. Each path must have exclusive flash ownership while using the device. External writes follow the authorized board bounds. Proposed routine in-system writes target only eligible inactive app extents and separately authorized mutable boot state. Protect golden, last-known-good and the entire identity erase unit. These logical regions assign no physical offsets, sizes or erase sectors.

Requirements and source · [native loader acceptance](../../PANOLAB_OPENFPGALOADER_EXECUTION_PLAN_V1_0.txt), [bridge operating profile](../../../boards/pano_g2_rev_b/spi_bridge/README.md), [BSP](../../../boards/pano_g2_rev_b/bsp.py), and the [separate Slot 0 planning initiative](../slot0-flash/PLAN.md).
Evidence · On the retained PRP deployment, external programming targeted 51 of 64 erase sectors across three slots, 17 sectors each. The confirming full 16 MiB readback matched the expected image and verified protected extents after an initial discrepancy whose cause remains open. Cold Slot 0 entry and all six directed transitions were observed on that deployment (DOCS-04). Those results leave fresh routed-artifact closure, forced fallback, same-image reload, in-system programming and final application qualification open. The retained layout has 64 erase sectors of 256 KiB and 256-byte pages. Slot 0 starts at physical byte zero on this retained direct-start deployment; this is a BSP/layout decision, not a universal rule. A vendor-native startup header may select another initial image on a qualified target, but no new header or layout is proposed here. In-slot padding and untouched sectors retain their existing ownership. The observed map grants no new allocation. [Evidence ledger](../../../docs/EVIDENCE.md#platform-production-source-consolidation--2026-12-10-utc)

### DOCS-14

**Historical external JTAG provisioning.** Source-backed temporary configuration path with retained PRP programming evidence. Applies to external provisioning, readback and independent recovery.

```mermaid
---
config:
  themeVariables:
    fontSize: 13px
  flowchart:
    nodeSpacing: 28
    rankSpacing: 32
    curve: linear
---
flowchart TB
    H("PanoLab laptop<br/>openFPGALoader")
    P("Xilinx Platform Cable<br/>JTAG programmer")
    subgraph F["Spartan-6 FPGA"]
      J("Temporary JTAG-to-SPI bridge<br/>Volatile configuration SRAM")
    end
    N("Rev B 16 MiB SPI NOR flash")
    H -->|USB| P
    P -->|JTAG| F
    F <-->|SPI| N
style H fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style P fill:#eef0f2,stroke:#64748b,color:#172235,rx:8px,ry:8px,stroke-width:1.4px
style F fill:#4269c622,stroke:#4269c6,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style J fill:#d8e3fb,stroke:#8199c9,color:#172c59,rx:8px,ry:8px,stroke-width:1.4px
style N fill:#faf1dc,stroke:#ae7b25,color:#493414,rx:8px,ry:8px,stroke-width:1.4px
```

The laptop drives the programmer over USB. JTAG loads the temporary bridge into volatile FPGA configuration SRAM in place of the PMC and application. The bridge reaches the NOR over SPI within the authorized board bounds. [DOCS-06](#docs-06) compares this path with native configuration reads and prospective app-owned writes. [Loader acceptance](../../PANOLAB_OPENFPGALOADER_EXECUTION_PLAN_V1_0.txt) · [Bridge operating profile](../../../boards/pano_g2_rev_b/spi_bridge/README.md) · [PRP evidence](../../../projects/prp/README.md)

### Single golden Slot 0 application

The architecture calls for one golden Slot 0 boot and flash application, with Anchor as an undecided name for that role. Earlier descriptions of a separate flashing concept give way to this single role. The historical transactional update objective, including power-loss behavior and rollback, remains for explicit disposition and qualification. [Rescue V1](../../PANOLAB_RESCUE_V1.md) · [Anchor evidence](../../../projects/anchor/README.md) CPU firmware versus a hardware state machine driven by host software remains unselected, superseding the legacy CPU assumption for this draft. Keep policy with the Slot 0 application, reusing appropriate native LiteX/LiteSPI and qualified historical components where applicable; do not require a CPU, a particular update protocol or another common hardware framework. Keep the whole identity erase unit protected and separate from mutable boot state. Protect golden and last-known-good extents from routine app writes. Expose only bounded, authorized application operations through the selected existing attachment. No unrestricted raw flash command/address window or new common PMC programming ABI.

### DOCS-07

**Golden-first boot lifecycle.** Intended ownership and proposed phased behavior. Applies to Slot 0 policy, the BSP recovery boundary and writable-slot launch admission.

```mermaid
---
config:
  block:
    padding: 16
---
block-beta
columns 2
C["Cold start"] R["Intentional return, native fallback<br/>or ambiguous entry"]
G["Proposed Golden Slot 0 lifecycle<br/>Maintenance and explicit launch"]:2
M["Stay in maintenance<br/>Held button, unsafe state<br/>or no eligible target"] V["Check target and safe admission<br/>Explicit launch or proposed<br/>qualified cold auto-launch"]
space B["Selected image<br/>Single BSP launch backend"]
C --> G
R --> G
G --> M
G --> V
V --> B
classDef board fill:#f8f2e7,stroke:#bf8b33,color:#493414,rx:7px,ry:7px
class C board
class R board
class B board
classDef app fill:#e9f3eb,stroke:#509b59,color:#153d25,rx:7px,ry:7px
class G app
class M app
classDef future fill:#f8f2e7,stroke:#bf8b33,color:#493414,stroke-dasharray:6 4,rx:7px,ry:7px
class V future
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

| Legacy clause or reading | Draft treatment |
| --- | --- |
| Original PMC §18, Application §11 and Virtual I/O 8-bit application endpoints | The joint amendment selects native 32-bit app RX/TX. |
| Earlier mandatory internal and app-facing widths | Rebaseline rule 4 revoked those constraints and prioritized evaluating native 32-bit. The joint contract selects a 32-bit system datapath. Preserve the board-specific PHY and native byte framing. |
| Broad native host register/memory language and debug examples | Read against the private common bank and bounded designated slave. Carry compatibility, failure handling, lifecycle and test obligations. The original host text and application specifications remain inputs to clause mapping. |
| PRP-8/R3 “Verify Slot 0 remains active until instructed otherwise” and PRP-6/R4–R5 app Ethernet | Retain as PRP criteria. Candidate auto-launch is a later Slot 0 policy, and the PRP UART example does not close the app Ethernet requirement. |
| Rescue/Anchor CPU-based product realization and Slot 0 flash planning | Current owner direction selects one Slot 0 role and leaves implementation technology open. Map historical A/B, trials, rollback, confirmation, security/trust and qualification clauses for explicit later disposition. Neither the phased proposal nor the existing observations settle those obligations. |
| PRP README branch-era timing and inhibited or synthetic ICAP passages | Preserve their source and fixture context. Use the dated physical ledger for the retained configuration and keep physical qualification gaps visible. |
| Historical no-flash-write baseline and prior protected-region language | Preserve as scoped to the historic operation and carry forward continuing protection and authorization requirements. A separately authorized external campaign supplies evidence for its own bounded operation. |

Distinguish source inspection, fixture simulation, routed timing, installed readback, physical behavior and independent acceptance. Keep existing test infrastructure, provenance and unresolved qualification gaps. The readiness section below retains the PRP and laboratory checks. No final filenames, allocations or clause dispositions follow from this foundation.

## Draft R7 as-built system discovery

Owner direction, 2026-12-13, authorizes PLANNING discovery and draft records for independent ChatGPT review and a joint corrective loop. The source baseline is synchronized, clean laptop and published `platform` at `e5726860b9e634f7379bb55ae25b5374b744a7cb`. Incoming R6 PLAN SHA-256 is `1eb4e3028fbe94478994c265f6a2c50e021307a6cc1a12ecb4e795c121c71d9a`. R7 adds discovery and maintains the inherited migration scope and gates. The owner controls deployment and scope. ChatGPT controls independent review and any draft commit/publication.

### Evidence levels and current identity

| Level | What the evidence supports |
| --- | --- |
| Current source | Canonical paths and declarations at the planning baseline. Git metadata is masked in Dev. The gateway independently reported clean local and matching published `platform`. A source SHA identifies the checkout, independently of container builds, persisted ISE jobs and board contents. |
| Current bounded live observation | The authenticated gateway returned Access available, Dev busy, ISE available. ISE diagnostics reported readable settings, license and the smoke project inputs and writable results. `lab_status` projects bounded availability and busy state via native service calls. It does not inspect Docker containers, images or logs. These flags establish smoke-fixture and license readability, rather than license entitlement, worker MAC enforcement or design qualification. The Dev busy state exposes neither a job identity nor its result owner. The evidence is in `build/documentation-audit/r7/live-evidence.json`. |
| Prior live deployment | The December 12 three-container cutover and Access-only Git refresh were observed. On December 13 Access and Dev were recreated from `11a890ea0decd2b15a06f7bf9061a7b8578dd7c0`, the connector was refreshed, and ISE runtime fingerprints matched before and after. Exact currently installed image digests, source labels and private mounts were outside R7's inspection. [Dated live ledger](../../../docs/EVIDENCE.md#portable-attachment-exchange--live-qualification-2026-12-13-utc). |
| Source and simulation | Native build scripts, generated HDL, software tests, RTL/post-synthesis fixtures and BIOS tests support their individual claims. Recorded loopback and packet simulation use bounded test inputs. |
| Routed vendor results | Qualified report and bitstream identities apply to exact staged closures, implementation options and constraints. A successful generic build is insufficient for design timing closure. [ISE contract](../../../docs/TOOLCHAIN_MCP_CONTRACT.md). |
| Historical physical | The dated Ethernet/USB/XVC observation, prior PRP transition evidence and loader/flash qualification establish bounded observations on specific images and units. Current resident image, boot state and board behavior were not inspected in R7. [Physical ledger](../../../docs/EVIDENCE.md#post-cutover-physical-ethernet-usbjtag-and-xvc-qualification--2026-12-12-utc). |

### Ingress, service boundaries and authority

Use [DOCS-02](#docs-02) for the inherited deployment view and [DOCS-05](#docs-05) for the broader agent role view. This ingress view separates owner authority, the outbound tunnel session and runtime admission.

### DOCS-16

**Host tunnel ingress and admission.** Source-backed and live route availability. Systemd tunnel, Manager ingress and engineering policy.

```mermaid
flowchart TD
  O["Owner"] -.->|Engineering scope| C["ChatGPT connector"]
  O -.->|Provisions| T["Dedicated host tunnel principal"]
  C -->|MCP request| P["OpenAI tunnel control plane"]
  T -->|Opens outbound session| P
  P -->|Carries MCP request| T
  T -->|Fixed Unix socket with filesystem access controls| A["Manager socket-only ingress"]
  A --> M["Native operation admission"]
```

The owner sets engineering scope and provisions the host tunnel principal. The outbound session carries MCP to Manager over a fixed Unix socket. Host filesystem permissions control socket access. Manager applies native operation admission after ingress.

Owner instructions define engineering authority. ChatGPT sends scoped assignments, retrieves evidence and independently reviews changes. Codex runs natively in Dev and has the workspace authority given to that session. MCP admission enforces operation constraints separately from owner approval. The dedicated systemd tunnel principal runs the pinned OpenAI tunnel client, uses owner-provisioned configuration, a fixed Unix-socket upstream and a local health socket. The unit disables MCP OAuth discovery on this local route. The socket bind and host filesystem permissions enforce access to Manager's socket-only ingress. A legacy bearer branch remains in source. The tunnel process is outside the three containers. GitHub stores the published baseline. Committing requires an explicit allowed file selection, with a 20-path ceiling. Push is separately admitted, requires clean state, uses scoped authentication and rejects main and force. Inspection of the entire outgoing range and owner-authorized publication are engineering controls. [Tunnel unit, lines 6–25](../../../host/panolab-tunnel.service) · [Ingress, lines 21–94](../../../docker/control/mcp/ingress.go) · [Git gateway, lines 403–482](../../../docker/control/repo_gateway.py).

| Service | Source-backed boundary and evidence limits |
| --- | --- |
| Access | Manager on owner-bound ingress socket, integrated Git gateway on local RPC, read-only mount of Dev socket, authenticated ISE route on the private licensing network and separate egress network. The repo mount supports Git; generated build view and source staging are read-only and vendor project publication has a scoped writable destination. Scoped Git authentication and the native ISE worker bearer are mounted read-only. No Docker daemon socket. The egress network name does not demonstrate destination enforcement. [Access Compose, lines 13–96](../../../host/compose.consolidated-access.yaml). |
| Modern Dev | Bridge networking, Dev socket, one writable checkout with masked Git and read-only pinned upstream, Rescue and research subtrees. Protected Codex login input and temporary Codex home have distinct lifecycles. Owner-provisioned USB access has explicit device, firmware and host-permission prerequisites. Rootless outer Engine, read-only container root, cap drop, no-new-privileges, PID limit and init. [Dev Compose, lines 13–90](../../../host/compose.consolidated-development.yaml) · [Native image](../../../docker/control/Native.Dockerfile). |
| ISE 14.7 | Private worker MCP with independent admission, MAC tied to owner-controlled license setup, read-only vendor installation/license/project inputs, read-only worker bearer, and writable results. No checkout or Docker socket. Worker diagnostics are bounded readiness evidence. The license-validation record, exact entitlement and host/MAC enforcement have separate evidence requirements. [ISE Compose, lines 18–75](../../../host/compose.consolidated-ise.yaml) · [Worker, lines 185–275](../../../docker/ise14/mcp/main.go). |

### Provisioning, source ownership and recovery

### DOCS-17

**Owner-local provisioning and source mounts.** Source-backed. Rootless installer, storage helper and consolidated Compose. Existing-laptop deployment evidence.

```mermaid
flowchart TD
  O["Owner-local provisioning"] --> E["Rootless Engine"]
  O --> P["Private configuration and data"]
  E --> S["Reviewed Compose model"]
  P --> S
  R["Canonical checkout"] --> D["Modern Dev<br/>Git masked"]
  R --> A["Access container<br/>Manager and Git gateway"]
  S --> D
  S --> A
  S --> I["Licensed ISE worker"]
  P -->|Vendor inputs and license| I
```

The owner provisions the rootless Engine, private roots, and the model for Modern Dev, Access and licensed ISE. The Access container includes Manager and the Git gateway. Access and Dev use the canonical checkout. The ISE worker consumes private vendor inputs.

The top-level installer delegates to the owner-local rootless helper. Its default legacy install mode is retired. Current entry points cover prerequisite inventory, validated native tunnel archive staging, rootless Engine startup, check/status and scoped maintenance or Git credential provisioning. The active service model is the three Compose recipes, applied by the owner with explicit private inputs. The host prerequisites include ordinary x86-64 Linux user, rootless Docker/Compose, systemd cgroup v2, subordinate UID/GID setup and appropriate storage/device permissions. Fresh-host audit inventories prerequisites; the current operations guide contains the staged native cutover and access-only refresh alongside historical commands. [Installer, lines 8–70 and 178–185](../../../host/rootless-install.sh) · [Prerequisite audit, lines 75–180](../../../host/fresh-host-audit.py) · [Owner-local recipe index](../../../host/README.md) · [Consolidated cutover](../../../docs/GETTING_STARTED.md#owner-local-consolidated-cutover).

Configuration and data use distinct owner-controlled roots outside the checkout (defaults follow XDG). The recipe checks disjoint absolute paths and owner-only permissions. Vendor installation, licensed material and durable worker records depend on their designated private storage. The canonical checkout contains versioned source and Git-ignored `build/` outputs and evidence. Dev writes generated outputs there. Access mounts the checkout for Git, with a separate read-only build/staging view. Private host configuration and external data remain outside the checkout. Access publishes staged worker inputs into the external project store, which ISE mounts read-only. Worker results persist in the external writable results store. Journaled migration and reviewed prior models/images are recovery inputs only where they exist. The December 12 hard cutover removed old rollback objects. The December 13 rollout retained a rollback model. Its existence establishes neither retained images nor a tested restore. [Storage paths, lines 8–43](../../../host/storage_paths.py) · [Storage recovery](../../../docs/GETTING_STARTED.md#owner-local-storage-recovery) · [Cutover ledger](../../../docs/EVIDENCE.md#three-container-hard-cutover-and-live-functional-qualification--2026-12-12-utc).

`projects/` owns integration and build manifests. `boards/pano_g2_rev_b/` owns Rev B electrical resources, timing, identity/geometry integration and configuration adaptation. `shared/pmc/` owns reusable PMC behavior. The project manifest selects its board and declares closures; the source resolver loads pinned component versions from the upstream registry. These are distinct from openFPGALoader's board/cable/flash registry and its board-selected bridge. The selected loader source registers Rev B in `board.hpp:239`. The image recipe verifies the board/device listing and the bridge digest at lines 229–235. No live inventory follows from these static registrations. `third_party/` preserves provenance and licenses with scoped reviewed imports. Frozen Rescue and stock research retain evidence and have separate ownership from active sources. [Source standard](../../PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md) · [PRP manifest, lines 1–39](../../../projects/prp/project.toml) · [Source resolver, lines 12–80](../../../shared/source_registry.py) · [Upstream registry](../../../third_party/registry.toml) · [Loader board registry](../../../third_party/openfpgaloader/ea44bb1beab9057da40815ef34df3e5b05938e76/src/src/board.hpp) · [Bridge ownership](../../../boards/pano_g2_rev_b/spi_bridge/README.md).

### Build, ISE worker and result return

### DOCS-18

**Native ISE build and evidence sequence.** Source-backed and previously live-qualified within profile limits. ISE staging, native routing and worker.

```mermaid
sequenceDiagram
  participant C as ChatGPT
  participant A as Access
  participant W as ISE worker
  participant D as Modern Dev
  C->>A: Stage declared Dev outputs
  A->>A: Publish to shared project storage
  Note over A,W: Read-only worker project mount
  C->>A: Start staged project and profile
  A->>W: Authenticated start
  W-->>A: Job ID
  A-->>C: Job ID
  C->>A: Read status or result
  A->>W: Query job evidence
  W-->>A: Bounded evidence
  A-->>C: Validated projection
  Note over A,D: Separate ordinary bitstream export
  C->>A: Request bitstream export
  A->>W: Read metadata and pages
  W-->>A: Bounded bitstream pages
  A->>D: Send verified bytes to Dev receiver
  D-->>A: Published or identical existing file
  A-->>C: Artifact identity and path
```

Access publishes validated inputs to shared project storage for ISE and mediates job status and result projections. Ordinary export separately transfers verified worker bitstream bytes through Access to Dev and returns the artifact identity and path.

Modern Dev hosts source elaboration/generation via pinned LiteX/Migen, HDL simulation and open tools, RISC-V firmware build, source tests and artifact preparation. ISE owns the licensed Spartan-6 implementation pipeline. A build starts from declared generated Verilog, constraints, manifest and permitted initialization data in ignored staging. Access validates file/type/closure bounds and publishes the identified immutable inputs to the worker's read-only project mount. The worker checks input/profile, allocates a numeric job, isolates results and exposes status, cancellation and bounded read-only evidence. Reference timing and bridge profiles have distinct validation and return envelopes. [Modern recipe](../../../docker/modern/Dockerfile) · [Stage validator, lines 23–145](../../../docker/control/ise_staging.py) · [Native routing, lines 189–232](../../../docker/control/mcp/native_routes.go) · [Worker, lines 277–467](../../../docker/ise14/mcp/main.go).

Ordinary bitstream export uses a distinct bounded worker-to-Access-to-Dev publication path. Access reads worker metadata and pages, verifies the assembled bitstream and calls the fixed Dev receiver, which verifies and publishes atomically under `build/ise-artifacts/`. The caller receives the identity and relative path. The 8 MiB limit applies to the ordinary bitstream result export. Timing summaries, identities, limited path details, bridge pages and typed diagnostics follow their own result contracts. Historical `@ise-e2e` records remain read-only. Setup and maintenance are owner-local. The optional commissioning recipe remains separate from the normal three-service model. See R7-14 for the original worker surface and deployment clauses. A delivered image still requires independently authorized programming, board-specific image selection and physical verification. [Ordinary export](../../../docs/TOOLCHAIN_MCP_CONTRACT.md#ordinary-implementation-bitstream-export) · [Bridge export](../../../docs/TOOLCHAIN_MCP_CONTRACT.md#bounded-spi-bridge-build-and-artifact-export) · [Return broker, lines 84–138](../../../docker/control/ise_direct.py) · [Optional setup recipe](../../../docker/compose.setup.yaml) · [Compatibility routes, lines 123–149](../../../docker/control/mcp/native_routes.go).

### Managed engineering, review and publication

### DOCS-19

**Managed Codex result and publication sequence.** Source-backed interaction with policy-governed review. Native admission, launcher, Git gateway and AGENTS.

```mermaid
sequenceDiagram
  participant C as ChatGPT
  participant A as Access Manager
  participant D as Dev launcher
  participant G as Git gateway in Access
  C->>A: Start assignment
  A->>D: Admit and launch Codex
  D-->>A: Durable job ID
  A-->>C: Job ID
  C->>A: Poll status and result
  A->>D: Read job records
  D-->>A: Stored status and result
  A-->>C: Bounded response
  Note over C,A: Independent scope review
  C->>A: Authorized commit of explicit paths
  A->>G: Admit and commit
  G-->>A: Commit result
  A-->>C: Commit identity
  Note over C,A: Check outgoing range before push
  C->>A: Request authorized push
  A->>G: Admit and push
  G-->>A: Push result
  A-->>C: Publication result
```

ChatGPT starts and polls a supervised Codex job through Access Manager. After independent review, an authorized commit names explicit paths. A separate authorized push follows the outgoing-range check. Both Git requests go through Manager to its integrated gateway.

Manager checks Dev/vendor state around admitted engineering calls. Dev bounds the argument array and user selection, runs commands inside the container and permits designated managed reads during a busy response. Its PID-namespace check may report busy for a live process other than a launcher supervisor. Launcher admission checks the canonical workdir, policy, prompt and optional declared inputs and image identities. A detached supervisor rechecks inputs, starts native Codex (or resumes with a session UUID), holds the job lock and persists native events, logs, final message and atomic status under ignored `build/codex-jobs/<job-id>/`. Fresh jobs accept ordered images. Session resume depends on retained native state, whose persistence across recreation is unqualified. Process exit, verified native completion and independent engineering acceptance are distinct. A busy response calls for inspecting the existing job before retry; lab admission and Git rules do not implement a general checkout-wide single-writer lease. [Manager routes, lines 24–64 and 123–150](../../../docker/control/mcp/native_routes.go) · [Dev command admission](../../../docker/control/mcp/dev_native.go) · [Launcher, lines 165–204 and 290–483](../../../agent/launcher.py) · [Managed operations](../../../docs/GETTING_STARTED.md#managed-codex-execution).

Current code writes completion to durable files and exposes read-side status/result/tail. Retrieval during an active ChatGPT turn is demonstrated. Prior records describe read-only hourly supervision. A callback or event delivery would still need to demonstrate an actual new ChatGPT turn, correct job correlation, authorization and retrieval. No end-to-end wake-up evidence was identified. [Continuity clause §16.5](../../PANOLAB_DIRECT_ZERO_TRUST_NATIVE_MCP_ARCHITECTURE_V1_0_FINAL_DRAFT.txt) · [Native execution ledger](../../../docs/EVIDENCE.md#a-r9-live-native-execution-and-independent-review).

### Attachment exchange and visual review

### DOCS-20

**Attachment import and visual review cycle.** Source-backed transfer with live qualification plus planning review workflow. Attachment importer, artifact store, launcher and Mermaid recipe.

```mermaid
---
config:
  flowchart:
    rankSpacing: 26
---
flowchart TD
  F["ChatGPT file selection"] --> A["Access validates and fetches"]
  A -->|Private Unix stream| S["Dev verifies and stores artifacts"]
  S -->|Assigned paths| J["Codex workspace inputs"]
  S -->|Ordered image IDs| N["Fresh Codex session"]
  J --> M["Draft Mermaid in PLAN"]
  N --> M
  M --> R["Render and inspect both themes"]
  R -->|Correct source| M
  R --> D["Dev render files"]
  D -->|Bounded verified retrieval| X["Access workspace interface"]
  X --> C["ChatGPT independent review"]
  C -.->|Review findings| M
  C -->|After review and authorization| P["Draft publication"]
```

Access streams selected files to Dev. Codex may read generic artifacts at assigned workspace paths. Ordered image IDs are a separate fresh-session input. Bounded retrieval of verified render files supports the correction and independent review cycle before any authorized draft publication.

The connector binds one file or an ordered selection of up to 32 files. Access fetches bounded HTTPS inputs under the configured policy, validates destination and response, streams privately to Dev and returns ordered per-file results with sanitized failure diagnostics. The deployed exact-host policy is the recorded default. Configurable exact-host entries and public HTTPS opt-in are source capabilities; public-mode egress qualification is open. The default import limits are 16 MiB per file and 64 MiB per batch, with at most 32 files. The configurable file ceiling is 24 MiB. The Dev artifact store defaults to 256 MiB of reserved bytes with a 128-entry cap. These settings are independent of the 8 MiB ordinary ISE bitstream export limit. Artifact publication checks basename, size and digest. An assignment can use a generic artifact by its workspace path. The launcher instead resolves ordered image IDs to verified image paths for native visual inputs to a fresh Codex session. Established return options include the bounded Access workspace reader for base64 files and Dev artifact range reads via Access, with byte count and digest checked on reconstruction. Those routes return verified files independently of the launcher final message. Live originals and a small PNG return were verified. Larger range reconstruction was demonstrated in an integration fixture. [Native import code, lines 143–337 and 372–557](../../../docker/control/mcp/artifact_import.go) · [Artifact limits and verification, lines 16–25, 188–205, 266–395 and 467–477](../../../agent/artifact.py) · [Access workspace read, lines 62–70](../../../docker/control/mcp/main.go) · [Live attachment ledger](../../../docs/EVIDENCE.md#portable-attachment-exchange--live-qualification-2026-12-13-utc).

Local rendering uses the installed `panolab-mermaid` wrapper, pinned Mermaid CLI and Chrome for Testing. Use reviewed self-contained sources and the fixed configs, with sequential light/dark PNG and SVG exports. Compare edges, ordering, labels and evidence after rendering. Correct the source and rerender changed bodies, then return verified bytes with the exact draft/source manifest for ChatGPT's independent visual review. Chrome runs without its own sandbox inside the existing container; wrapper settings retain strict Mermaid mode and a browser request allowlist. The recipe documents that these are not OS isolation. Actual GitHub rendering is a separate pending check. [Renderer recipe, lines 3–39](../../../docker/modern/mermaid/README.md).

### Physical paths, device boundaries and user-facing tools

### DOCS-21

**Physical management and cable paths.** Source-backed and prior physical observations. Native loader, BSP and December 12 ledger.

```mermaid
flowchart TD
  H["Owner host tools"] -->|Direct loader| U["USB cable"]
  D["Modern Dev"] -->|Direct loader| U
  D -->|Dev loopback TCP| X["Temporary XVC server"]
  X -->|Exclusive cable use| U
  U -->|External JTAG| F["FPGA TAP"]
  F -.->|Only if volatile SPI bridge is loaded| N["SPI NOR"]
  D -->|UDP Etherbone| P["PMC management"]
  P -.->|Optional bounded access| A["Designated app resources"]
```

Dev reaches PMC over UDP Etherbone, with optional bounded access to designated application resources. Owner-host and Dev direct loader paths use USB/JTAG. The qualified XVC path used temporary loopback TCP inside Dev. NOR access over JTAG requires the volatile SPI bridge to be loaded.

Native openFPGALoader talks to the cable and JTAG TAP; the authorized USB profile and FX2 firmware lifecycle govern direct cable access. The qualified XVC case used TCP loopback inside Modern Dev to reach a temporary, single cable-owning server. The owner-host tools are a separate direct-access path. It is a different path from Ethernet Etherbone and from FPGA-resident JTAGBone. Programming SRAM, using a volatile SPI bridge to reach NOR, and powering up through native configuration are distinct operations. [DOCS-06](#docs-06) and [DOCS-14](#docs-14) describe those device paths. The December 12 observation supports warm USB identification, direct JTAG and temporary local XVC with restored direct access, plus bounded Etherbone on a previously deployed Slot 2 image. Broadcast attempts had no replies and unknown-subnet discovery was not demonstrated. Host-side Ethernet reachability and the target's PMC admission are separate boundaries. [USB/XVC and LAN evidence](../../../docs/EVIDENCE.md#post-cutover-physical-ethernet-usbjtag-and-xvc-qualification--2026-12-12-utc) · [G2 BSP, lines 185–289 and 320–382](../../../boards/pano_g2_rev_b/bsp.py).

| Device or host layer | As-built source / retained evidence | Requirement or unresolved qualification |
| --- | --- | --- |
| PMC and BSP | CPU-independent Ethernet management through PMC Etherbone to a private common CSR bank. The PMC Etherbone master may reach a bounded, designated application Wishbone slave. Independent optional RX/TX frame ports serve application-owned L2. Rev B BSP wraps PHY/clock/reset, slot-to-address and ICAP. Keep the role distinctions and widths in DOCS-03 and DOCS-08–15. | Current source includes real-device ICAP; source recovery, prior routed evidence and historical transitions do not qualify a new image on the board. [PMC contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) · [ICAP evidence](../../../docs/EVIDENCE.md#platform-real-device-icap-source-checkpoint--2026-12-11). |
| PRP | Reference fixtures for management-only Slot 0, Slot 1 video and Slot 2 native LiteX SoC with BIOS and bounded UART use. Current platform consolidation recovers production-source ownership. Historical physical transitions belong to the images and tests identified in R6. | PRP is a reference, with its own branched history and evidence. Preserve the distinction between its original management-only Slot 0 and the proposed golden application in DOCS-07. [PRP source and gates](../../../projects/prp/README.md#platform-production-source-consolidation-2026-12-10). |
| Anchor / Rescue | Anchor records approved A-01 and identifies PLR-ARCH-001 v1.2.0 as the sole normative Anchor product specification. The repo records design and candidate selection. Frozen Rescue provides historical evidence and candidate components. A full configuration replaces the previous FPGA image. | The tree contains the design/source selection record. Integrated product implementation, B–G results, deployment evidence and final golden-name mapping remain open. [Anchor, lines 3–46 and 72–93](../../../projects/anchor/README.md). |
| Common host utilities | Upstream LiteX tools, retained stock research discovery, owner-local diagnostics, and isolated PMC/PRP tests and utilities cover individual paths. LAN discovery evidence is a bounded candidate-subnet scan with identity checks. PRP UART window is a hardware adapter that exports five explicitly selected native CSRs and generated maps. It is application-specific. | No first-party packaged common Python Host Interface covering the full specified identity, discovery, launch, reconnect and designated access workflow was identified. [Host Interface §§3, 10–11 and 15–16](../../PANOLAB_HOST_INTERFACE_MINIMAL_SOFTWARE_ARCHITECTURE_V1_0_FINAL.txt) · [Research tools](../../../research/pano-stock/tools) · [PRP UART window](../../../projects/prp/uart_window.py). |

### DOCS-22

**Host and Virtual I/O contract boundaries.** Intended Host Interface and Virtual I/O contracts with retained PRP UART example. Host Interface §§3, 10–11 and 15–16, Virtual I/O §§3, 9–10 and 25.

```mermaid
flowchart TD
  H["Common Host Interface contract"] --> E["Mandatory PMC Etherbone"]
  E --> C["Private PMC CSR bank"]
  E -.->|Optional Wishbone window| W["Designated app slave"]
  W --> U["PRP example<br/>Five native UART CSRs"]
  T["Application host software"] --> L["Optional PMC frame ports"]
  L --> A["L2 path owned<br/>by application"]
  V["Intended optional Virtual I/O"] -.->|Physical management binding| H
  V -.->|Physical app data binding| T
  V -.-> S["Equivalent simulation bindings"]
```

Common Host Interface use reaches mandatory PMC Etherbone and the private CSR bank. The optional Wishbone window reaches a designated application slave, such as the PRP aperture for five native UART CSRs. Optional PMC frame ports carry application-owned L2. Virtual I/O defines optional bindings for these physical paths and equivalent simulation interfaces.

Virtual I/O specifies independent host-side peripheral interfaces across physical and simulated applications and permits coexistence with physical peripherals. Current PRP terminal/UART and simulation fixtures are concrete examples of individual mechanisms. The review identified no common Virtual I/O integration across those venues. Sections 3 and 9–10 permit independent or combined management and application-data bindings, with mandatory common management on compatible physical targets. They reuse designated interfaces and do not require a new host wrapper. The reviewed source does not contain an integrated common Virtual I/O package. [PMC management, lines 14–67 and 186–205](../../../shared/pmc/management.py) · [PMC core, lines 266–313](../../../shared/pmc/core.py). Earlier Direct video/framebuffer, audio, instrumentation and workstation ideas remain separately traceable to their original milestone and application-side scope. [Virtual I/O §§3, 9–10 and 25](../../PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) · [Owner input §§6–10, 13 and 15](../../PANOLAB_DIRECT_owner_input_v1_0.txt).

### R7 findings and decisions

Use these stable IDs in review. Source ranges refer to the R7 planning baseline. Earlier clause dispositions and their approval dependencies are preserved as draft records.

| ID | Observation and precise baseline anchors | Decision and evidence needed | Consequence |
| --- | --- | --- | --- |
| R7-01 | Architecture lines 19–24 call the three-service model future and reference five services. Ledger lines 1160–1172 and 1184–1190 record the hard cutover and paired refresh. Current status reports functional routes with Dev busy. | Review the replacement as-built wording. If exact installed identity is required, obtain owner-side sanitized image, model and process fingerprints and compare each deployed revision separately. | Architecture and operations must attach deployment claims to dated evidence. |
| R7-02 | Zero Trust §10 (lines 664–705) requires host-only credentials with the sole Codex exception. The as-built recipes mount Git auth and the worker bearer into Access (Access Compose 35–52), and the bearer and license into ISE (ISE Compose 43–71). Read-only mount mode restricts modification and still lets consuming processes read the material. §21’s December 11 correction (1783–1799) preserves working auth/network/USB/Git/ISE and withdraws proposed filters, OpenSSH/deploy keys and GitHub rulesets. §14.1’s December 12 correction (1141–1164) permits ordinary repository edits, including recipes and AGENTS, within scope and reserves installed controls and privileges to the owner. | Reconcile the textual credential conflict with the retained operating baseline through explicit owner disposition. Verify remaining applicable controls with sanitized evidence. The December 11 direction provides neither unperformed proofs nor authority for new exposure. | Functional deployment and bounded tool readiness do not establish host-only credential or full trust-boundary compliance. |
| R7-03 | Rootless installer 8–26 retires default install; host README 10–34 lists specialized and historical helpers. Fresh-host audit 75–181 and ledger 477–492 cover prerequisites and partial qualification; rollout evidence preserved a model after old rollback containers were retired. | Choose the owner-supported fresh-host/recovery procedure after an independently observed clean-host deployment, reboot and scoped recovery or explicitly carry the gap. Check required private inputs and exact recipe/image availability. | Current docs can describe a verified existing-laptop procedure. Portable installation and operational recovery remain unqualified. |
| R7-04 | Source standard §§2–4 and PRP manifest 1–39 distinguish board ownership, declared project closure and upstream snapshots. Toolchain Directives v1.0/v1.1 and OFL reconciliation retain scope and branch lineage. Ledger 1025–1043 separates platform integration, executable reproduction and physical findings. | Map active toolchain and board selections to pinned commit/build/bridge identity and retain original branch evidence. Decide if further loader migration or upstream contribution belongs in a separate initiative. | A board registry entry, built loader and qualified physical cable/bridge are separate identities. Root README lines 15–23 still say the installed loader is stock and link to the absent `AGENTS.md#owner-directed-transparent-usb-access-2026-12-07-utc` heading. The ledger (1029–1039 and 1174–1176) records the installed native loader and bounded physical observations. Resolve the stale claims and link in the eventual migration with verified deployment chronology and an effective policy reference. [Root README](../../../README.md). |
| R7-05 | ISE Compose 24–65 and worker 185–275 separate network MAC, license bytes, tool state and result writes. Access routing and return contract are distinct from the older setup/e2e paths. | Preserve the native workflow and documented historical readers. Use owner-provided sanitized license/MAC/bind verification for entitlement boundary and exact staged hashes/reports for any design closure claim. | Readiness and retained validated builds support limited operating claims. |
| R7-06 | Launcher 308–483 persists jobs and native state and performs no completion delivery; Zero Trust §16.5 lines 1411–1432 requires end-to-end wake-up proof and preserves existing hourly supervision. | Document polling and active-turn review as observed. Determine whether an existing supported platform trigger and correlation test warrant a separately approved wake-up effort. Test continuation into a fresh turn and session persistence only if authorized. | Durable results survive request lifetime. Automatic orchestration and recreation-safe session resume are unverified. |
| R7-07 | The gateway (403–482) admits explicit-file commits and clean, scoped non-force pushes with main protected. The roadmap requires a single writer and complete outgoing-range review. The December 11 §21 correction (1783–1799) preserves existing Git auth and controls and withdraws the OpenSSH/deploy-key and GitHub ruleset proposals. The December 12 §14.1 correction (1141–1164) admits ordinary repo policy and recipe edits while the owner retains installed administration. | ChatGPT verifies draft scope, exact diff and outgoing range, then verifies the published checkpoint through supported interfaces if publication proceeds. Carry the §10 credential conflict under R7-02 and the actual gateway evidence without reviving withdrawn migration proposals. | Gateway admission, engineering publication authority and installed privileges have separate evidence and ownership. |
| R7-08 | Attachment importer 89–139, 143–337 and 372–501 and ledger 1178–1190 establish exact-host configuration and source-tested public opt-in. Actual full large-file return was fixture-tested; live return used a PNG canary. | Keep exact-host behavior in the as-built view. Decide on any portability mode or expanded live transfer qualification only with separate owner approval and egress proof. | Current bounds and deployment are documented without generalizing to arbitrary storage or successful live return at every supported size. |
| R7-09 | Renderer README 3–39 and R6 progress distinguish installed Chrome output from GitHub. Current workflow collects trusted local outputs and checks semantics. | ChatGPT inspects the final artifact set. Verify the exact published PLAN on GitHub and record differences before migration when the draft is published. | Local output supports review. GitHub layout and palette remain open. |
| R7-10 | Host Interface lines 12–40, 441–482 and 774–869 specify common Python workflow and bounded identity-based discovery/reconnection. Ledger 1174–1176 supports a bounded subnet sweep and records broadcast failure. Current source supplies individual tools. | Decide packaging and scope through the existing legacy disposition. If carried forward, require compatible/incompatible discovery, timeout/reconnect and exact-unit evidence. Treat DHCP/ARP candidate discovery as a deferred alternative with no causal attribution to Docker. | Directed Etherbone and a bounded sweep qualify particular paths. The common Host Interface remains unqualified. |
| R7-11 | Virtual I/O §§3, 9–10 and 25 (lines 108–181, 471–571 and 1524–1610) specify optional physical/simulated peripheral integration. PRP UART/terminal and Rescue experiments have separate owners. Direct owner input §§6–10 and 13 adds application-side examples. | Determine which requirements remain normative and which concrete peripheral integrations are in scope. Require tests against equivalent application-side interfaces across one chosen physical/simulated pair before claiming shared Virtual I/O. | Preserve useful examples and the application/PMC boundary, without adopting a generic framework. |
| R7-12 | Reference Platform lines 34–102 and PRP execution plan §Scope prescribe focused branch and gate lineage. PRP README 50–98 records platform source consolidation. Anchor README 8–46 and 85–93 retain A-01 and B–G gates, while R6 carries a proposed golden application and separate Slot 0 qualification. | Resolve lane/branch disposition and golden product naming and authority. Tie independent image, board, flash/identity, ICAP and boot evidence to any accepted result. Keep the original requirement fingerprint issue and R6 boot/trust questions open. | Current branch membership, historical PRP slots, Anchor design and future golden application cannot share a single qualification status. |
| R7-13 | Loader execution plan §Scope, ledger 960–984/1037–1043/1174–1176 and G2 BSP 185–289 describe external XVC/JTAG, recovered bridge/loader evidence and real-device ICAP source. Retained Slot 2 lacks JTAGBone in inspected HDL. | Preserve physical, simulated and source distinctions. Decide any future JTAGBone or cold/hotplug qualification separately. Require exact target/image, repeatable authorization-bounded tests and same-unit provenance. | Warm communication evidence does not imply current flash contents, internal JTAGBone support or newly qualified reconfiguration. |
| R7-14 | Concise Direct lines 20–32 call for a tunnel container and exactly five worker tools. The owner-local systemd tunnel replaces the container role. The Go worker registers exactly those five tool names. Its toolchain and result responses include diagnostic fields and typed selectors, and Manager adds separate projections for staging and diagnostics. See worker main.go lines 229–275, 487–573 and 780–787, Manager ise_proxy.go lines 26–44, and setup Compose lines 1–16. | Map the historical topology and exact-tool clause to the host tunnel and the distinct worker and connector surfaces. Obtain owner disposition of the earlier container topology clause. Establish which live tools are connector-visible, Manager-only or worker-only using sanitized inventory and the accepted native cutover identity. | Avoid presenting the earlier four-role container scheme or bounded compatibility surface as the exact current public tool list. |

### Original requirements cross-check

All 21 original paths retain the individual provisional R2 destination rows below. This pass screened their scope and likely points of overlap. It uses the prior detailed specification audit for clause-level disposition and flags observed differences without deciding supersession.

| Original material | Reconciliation focus |
| --- | --- |
| Concise Direct and owner input, lab milestone, PMC minimal and implementation contract, PMC rebaseline directive, application minimal | CPU-less management versus application-owned CPU and Anchor product, independent attachment options, historical admission differences and reference milestones. Preserve fingerprint reconciliation and R6 recorded clause decisions. [Legacy clauses](#legacy-clauses-and-open-disposition). |
| Host Interface and Virtual I/O final texts | Preserve specified workflows and application/host boundaries. Track implementation and qualification separately in R7-10 and R7-11. |
| Source/project standard and Zero Trust native MCP draft | Preserve source ownership and trusted-host protections. Separate actual runtime routes, evidence and owner-corrected writable source from unresolved host-level security, credential and continuity clauses in R7-01–03 and R7-06–08. |
| Both toolchain integration revisions, both openFPGALoader records, Reference Platform and PRP execution plan | Preserve stage/tool/profile and physical evidence boundaries, original focused branches and gate dependencies. Track R7-04–05 and R7-12–13. |
| Rescue v1, Rescue upstream adoption review and Anchor finalization directive | Keep historical simulations and final product requirements separate. Anchor A-01 records its SPEC identity and candidate mapping. Review boot policy, persistent layout and trust decisions before assigning permanent destinations. [R6 legacy disposition](#legacy-clauses-and-open-disposition). |

## Permanent documentation

Root README provides navigation. Architecture owns structure and trust boundaries. Getting Started owns supported operations, checks and owner-local recovery. The MCP contract owns API and worker behavior. Component pages own implementation details. ChatGPT owns the milestone ledger, with current qualification status up front and unique dated records in chronological context. Preserve approvals, decisions, exact source/job/artifact references and hashes, limitations, and evidence with no reproducible original. Keep stable inbound anchors or redirect their mutable consumers, using pinned history for superseded narrative.

The R2 working inventory proposed seven normative specifications (Platform, PMC Implementation Contract, Application Integration, Host Interface, PRP, Rescue V1, and Source and Project Architecture). The count, filenames, destination tables and dispositions below are provisional and subordinate to the architecture foundation. Final allocations and dispositions await owner decision. `specs/README.md` indexes effective normative text, applicability, amendments, owning module or manifest, verification, evidence and status. Initiative plans remain separate under `specs/plans/`. Distinguish source, simulation, routed timing, physical observation and independent acceptance throughout.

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
| `PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md` | Keep and expand. Preserve `#joint-pmc--application-ethernet-interface-amendment` and common register ABI, including 32-bit native first/last/valid/ready/error and low-lane byte enable, abandoned TX prefix handling and independent application reset. Reconcile the Rev B physical wording with DOCS-08. Keep upstream hashes and original owner text provenance with the reconciliation below. Move dated measurements to evidence. |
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

## Documentation, deployment and figure inventory

Use accessible labeled Mermaid, with captions and text equivalents. Preserve existing IDs where recovered. The following IDs are proposed for enduring views derived from the audited records. Figure IDs identify the inline planning views. Final destinations remain open. Reconcile labels and arrows with source/requirements before approval and record GitHub rendering separately.

### DOCS-01

**Intended documentation ownership.** Applies to the permanent suite and AGENTS documentation policy.

```mermaid
---
config:
  block:
    padding: 8
---
block-beta
columns 3
R["Root README · Documentation entry point"]:3
A["Architecture<br/>Structure and trust"] O["Getting Started<br/>Operations"] M["MCP contract<br/>API and worker"]
E["Evidence ledger<br/>Results and gaps"] C["Component READMEs<br/>Implementation"] S["Specs index<br/>Applicability and provenance"]
space:2
P["Requirements and plan registry"]
S --- P
classDef host fill:#eef0f2,stroke:#64748b,color:#172235,rx:7px,ry:7px
class R host
class A host
class O host
class M host
class E host
class C host
class S host
class P host
```

The root leads to maintained documentation owners. The specs index leads to normative requirements and separately to the plan registry. Evidence records demonstrated outcomes and outstanding qualification.

### DOCS-02

**As-is topology, source plus recorded cutover evidence.** Applies to Platform trust and acceptance and the MCP contract. Adapts the native source routing view in Architecture using the December 12 cutover record.

```mermaid
---
config:
  block:
    padding: 13
---
block-beta
columns 3
C["ChatGPT MCP client · Laptop host systemd tunnel"]:3
M["Access container · Manager<br/>Ingress Unix socket"]:3
D["Modern Dev container<br/>Native MCP and Codex<br/>Dev Unix socket"] I["Licensed ISE container<br/>ISE 14.7 MCP worker<br/>Authenticated HTTP"] G["Access · Git gateway<br/>Private Unix socket<br/>Approved checkout operations"]
R["Canonical checkout<br/>Source and ignored build access<br/>Git metadata masked in Dev"]:2 H["GitHub<br/>Scoped publication"]
C --- M
M --- D
M --- I
M --- G
D --- R
G --- H
classDef h fill:#eef0f2,stroke:#64748b,color:#172235,rx:7px,ry:7px
class C h
class M h
class D h
class I h
class G h
class R h
class H h
```

The host tunnel enters Access at `/var/lib/panolab-mcp/ingress/manager.sock`. Manager reaches Dev by `/run/panolab-dev-mcp/dev.sock`, ISE by bearer-authenticated HTTP on the internal licensed network, and the colocated Git gateway by `/repo-rpc/panolab-git.sock`. The gateway mediates approved Git operations on the canonical checkout. GitHub egress for publication belongs to the gateway. Detailed views should show protected mounts, ISE input/result volumes, USB, Ethernet and setup outside the usual runtime path.

### Figure inventory

| ID and caption | Classification and governing sources | Text equivalent |
| --- | --- | --- |
| [DOCS-01](#docs-01) Documentation hierarchy | Intended ownership. Engineering policy and specs index | Requirements, architecture, operations and evidence have distinct owners |
| [DOCS-02](#docs-02) Container deployment and trust boundaries | Source-backed. Existing architecture, host service, Compose recipes and cutover record | The laptop tunnel enters Access, which mediates Dev, ISE and Git operations |
| [DOCS-03](#docs-03) Product architecture | Intended composition. Host and application specs and source architecture | The Host Interface reaches a LiteX target with independent PMC and app peers supported by the BSP |
| [DOCS-04](#docs-04) Retained PRP transitions | Historical physical evidence. PRP-7/8 and dated ledger | Cold start reaches PMC-only Slot 0. All six directed inter-slot transitions were observed |
| [DOCS-05](#docs-05) Laboratory agent authority and engineering access | Source-backed. Engineering policy and lab architecture | Owner direction, ChatGPT verification, scoped Codex work and authorized publication connect through the lab |
| [DOCS-06](#docs-06) Flash access and logical regions | Source-backed and historical external/native paths with proposed in-system writes. Loader, bridge, BSP and Slot 0 plan | USB/JTAG loads a temporary SPI bridge. Native configuration reads the NOR. Future bounded writes use app-owned SPI |
| [DOCS-07](#docs-07) Golden-first boot lifecycle | Intended ownership and proposed policy. PRP criteria, Rescue, Anchor and Slot 0 records | Golden Slot 0 provides maintenance and explicit launch. Automatic launch requires qualified cold entry and safe admission |
| [DOCS-08](#docs-08) Rev B Ethernet datapath and management separation | Source-backed. PMC joint amendment, source and pinned LiteEth MAC | Byte-wide PHY framing connects to the 32-bit system path, shared by mandatory management and optional app frames |
| [DOCS-09](#docs-09) Four application attachment configurations | Intended, with source-backed options. Application spec and PMC source | One mandatory PMC supports neither, either or both optional attachments by build selection |
| [DOCS-10](#docs-10) Direct memory and peripheral access | Source-backed boundary with intended use. Original Direct input §5.3, PMC contract and PRP evidence | Native Etherbone reaches explicit app memory and peripherals through a bounded slave |
| [DOCS-11](#docs-11) Future RISC-V Linux networking over native app L2 | Proposed integration with source-verified components. Pinned LiteEth Wishbone/SRAM and LiteX helper/DTS | Native frame ports connect to app-owned packet SRAM, CSRs and IRQs for a candidate Linux NIC |
| [DOCS-12](#docs-12) Laboratory, reusable device and reference deployment | Intended system context and historical PRP, with proposed golden application. Lab architecture, PRP and Anchor records | The lab develops the standalone product. Three PRP images illustrate the device and one future golden application serves maintenance |
| [DOCS-13](#docs-13) Two logical Ethernet paths | Source-backed PMC and BSP with illustrative app endpoints. Joint amendment and PMC source | One physical MAC serves mandatory primary management and optional secondary L2, with separate private CSR and optional app Wishbone paths |
| [DOCS-14](#docs-14) Historical external JTAG provisioning | Source-backed and historical. Loader, bridge profile and PRP evidence | USB and JTAG load a temporary SPI bridge into FPGA SRAM for access to the NOR |
| [DOCS-15](#docs-15) Logical slot selection and configuration | Existing remote path with proposed local admission and interlock. Common CSR ABI, PMC and BSP | Host and proposed local requests go through admission to the single vendor launch backend |

| [DOCS-16](#docs-16) Host tunnel ingress and admission | Source-backed and live route availability. Systemd tunnel, Manager ingress and engineering policy. | The owner sets engineering scope and provisions the host tunnel principal. The outbound session carries MCP to Manager over a fixed Unix socket. Host filesystem permissions control socket access. Manager applies native operation admission after ingress. |
| [DOCS-17](#docs-17) Owner-local provisioning and source mounts | Source-backed. Rootless installer, storage helper and consolidated Compose. Existing-laptop deployment evidence. | The owner provisions the rootless Engine, private roots, and the model for Modern Dev, Access and licensed ISE. The Access container includes Manager and the Git gateway. Access and Dev use the canonical checkout. The ISE worker consumes private vendor inputs. |
| [DOCS-18](#docs-18) Native ISE build and evidence sequence | Source-backed and previously live-qualified within profile limits. ISE staging, native routing and worker. | Access publishes validated inputs to shared project storage for ISE and mediates job status and result projections. Ordinary export separately transfers verified worker bitstream bytes through Access to Dev and returns the artifact identity and path. |
| [DOCS-19](#docs-19) Managed Codex result and publication sequence | Source-backed interaction with policy-governed review. Native admission, launcher, Git gateway and AGENTS. | ChatGPT starts and polls a supervised Codex job through Access Manager. After independent review, an authorized commit names explicit paths. A separate authorized push follows the outgoing-range check. Both Git requests go through Manager to its integrated gateway. |
| [DOCS-20](#docs-20) Attachment import and visual review cycle | Source-backed transfer with live qualification plus planning review workflow. Attachment importer, artifact store, launcher and Mermaid recipe. | Access streams selected files to Dev. Codex may read generic artifacts at assigned workspace paths. Ordered image IDs are a separate fresh-session input. Bounded retrieval of verified render files supports the correction and independent review cycle before any authorized draft publication. |
| [DOCS-21](#docs-21) Physical management and cable paths | Source-backed and prior physical observations. Native loader, BSP and December 12 ledger. | Dev reaches PMC over UDP Etherbone, with optional bounded access to designated application resources. Owner-host and Dev direct loader paths use USB/JTAG. The qualified XVC path used temporary loopback TCP inside Dev. NOR access over JTAG requires the volatile SPI bridge to be loaded. |
| [DOCS-22](#docs-22) Host and Virtual I/O contract boundaries | Intended Host Interface and Virtual I/O contracts with retained PRP UART example. Host Interface §§3, 10–11 and 15–16, Virtual I/O §§1, 3 and 25. | Common Host Interface use reaches mandatory PMC Etherbone and the private CSR bank. The optional Wishbone window reaches a designated application slave, such as the PRP aperture for five native UART CSRs. Optional PMC frame ports carry application-owned L2. Virtual I/O defines optional bindings for these physical paths and equivalent simulation interfaces. |

Final figure destinations remain open. Reconcile the following prior view material before migration.

| Prior view material | Source and scope |
| --- | --- |
| Access and Dev components | Manager admission, Dev entrypoint, launcher, gateway and ISE proxy |
| Slot 2 components and interaction | PRP source and evidence for PMC separation, SoC, remote UART, optional terminal and bounded host path |
| MCP/Codex and Git sequences | Ingress, admission, job/result/resume and explicit-file commit with verified publication |
| ISE interaction | Stage, start, status, result/cancel and hash-verified retrieval |
| Physical interaction | Distinct authorized programming and read-only observation, identification and readback/reconnect |

Preserve important diagrams, explanations, tables and source references inline in this plan as planning discussions occur. Capture substantive decisions and unresolved questions while their context is available. Recover equivalent prior views from available design records and supported Git history. Record origin, verification level, stable ID and provisional destination or leave the destination open. Use one maintained copy of each distinct view. Validate source structure, behaviors against existing evidence, and rendered GitHub layout separately. Any additional normative view must be reconciled and approved with the governing prose before migration.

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
