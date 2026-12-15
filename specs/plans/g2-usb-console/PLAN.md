# G2 USB Console

**Initiative:** `g2-usb-console`  
**State:** Planning / Draft R1 — discovery handoff; not an implementation directive  
**Discussion baseline:** December 14–15, 2026; canonical platform baseline `ecab23698804db33457661d9e05d3518df672e80`

## 1. How to use this record

This is the sanitized, decision-complete record of the owner discussion and reciprocal ChatGPT/Codex reviews. It preserves the decisions, motivations, technical alternatives, trade-offs, changes of mind, supporting evidence and remaining questions. A new conversation must be able to continue planning from this file and [PROGRESS.md](PROGRESS.md) without the original chat or job reports. The original technical specifications remain separate authorities; this file does not replace or silently amend them.

**Resume:** `Select G2 USB Console in planning mode. Continue discovery using PLAN.md and PROGRESS.md.`

The owner authorized creating and updating this planning initiative and preserving the discussion, not implementation. No approved execution plan exists. Do not write RTL, microcode, firmware, create implementation directories, change runtime infrastructure, load bitstreams, write flash or media, install dependencies, or make purchases on the basis of this draft. Follow [engineering policy](../../../AGENTS.md) and [roadmap](../README.md) for approval and execution. Later owner directions supersede earlier proposals within their stated scope; proposed technical details remain open until reviewed at an exact published revision.

## 2. Settled direction and deliverables

Build a useful, standalone peripheral console on the existing Pano Logic G2 Rev B as the first reference application for reusable peripheral technologies. **G2 USB Console** is the accepted name; use the short stable ID `g2-usb-console` for the initiative and eventual project. It is not a serial console, disk-only utility, USB gadget controller, or a native-only application.

The owner explicitly wants native USB **and actual Virtual I/O in the same first application**, not virtual stubs alone or an optional future project. Keyboard, mouse, joypads and storage all matter. The application should show useful real interaction, device/media information and image access, with the ability to compare physical and virtual behavior. It is not another disposable traffic generator, a whole historical computer port or a new general-purpose OS.

One initiative owns two separately assessable deliverables:

1. **G2 USB Console:** complete G2 application demonstrating native and host-backed virtual peripherals on physical hardware and equivalent simulated scenarios. Native operation should not depend on a connected PanoLab host. The virtual path is an additional useful capability, including for boards lacking particular physical peripherals.
2. **Portable microcoded ULPI USB host:** independently maintainable, buildable, testable, documented and packageable, with reusable microprogram, bounded RTL datapath and physical-interface contract. It is not dependent on the G2 Console, G2 BSP, general-purpose CPU, Linux, DDR2, filesystem or an entire retro computer.

The same effort develops independently useful normalized peripheral and storage/image services. Physical storage transport independence is an initial requirement, not a future refactor. The guest/application receives a logical disk backed by a named image file, **not implicit raw access to the physical USB medium**. SD/microSD, other physical block providers, direct-GPIO USB, existing MCU/Linux USB stacks and virtual providers must be architecturally accommodatable without becoming first-G2 hardware deliverables. Portability is a design and verification requirement now; actual operation on other physical hardware requires separate evidence.

These are settled discussion directions, not approved signal encodings, APIs, precise implementation milestones or acceptance thresholds. The technical details below are proposed discovery material; preserve the established archive's architecture and resolve genuine conflicts explicitly.

## 3. Sanitized discussion and decision history

### 3.1 Why stay with the Pano G2?

The earlier platform investigation sought meaningful computer applications, modern peripherals, a useful community and upstream participation, not a collection of interesting boards. KV260, KR260, Tang, ULX3S and other hardware were investigated. The owner challenged the shotgun approach: technical specifications and the existence of a port do not establish widespread adoption. KV260/KR260 offer the same modern K26 hard-processor/fabric platform, with KR260 adding direct PL networking and expansion. Tang has evidence of multiple independent retro developers, but family-wide activity is not proof of adoption of a particular 138K board. ULX3S has an established open hardware/tool ecosystem, not an obvious capacity upgrade. Registrations across multiple platforms, family-level backers, stars and multiple ports by the same author are not an exact-board adoption census. Retain the [KV260/x86 research](../kv260-x86-exploration/PLAN.md) and other exploration results rather than reopen board shopping.

The owner observed that G2 is already available, powerful enough for substantial work and has unfinished peripheral opportunities. The lab has demonstrated real physical engineering, so another board could restart the infrastructure cycle before a useful application is delivered. After challenge, both agents agreed: no new purchase now. Revisit hardware only when an actual required workload demonstrates a resource, timing, peripheral, reproducibility or supply limitation. Nexys4 DDR is a meaningful later portability candidate because its native interfaces differ, not an implementation or purchase prerequisite.

The broader aim is community participation: reuse upstream LiteX/LiteDRAM/LiteEth/LiteScope and original retro/USB cores; contribute verified fixes to the correct upstream owner. Avoid isolated private distributions and imposing LiteX on working cores merely for consistency. PanoLab is an engineering environment, not a mandatory user-facing runtime. Independent applications, builds, contributors and accepted upstream changes are better evidence than enthusiasm or stars. Community revival is a plausible outcome, not promised or required for the reusable engineering to have value.

Historical evidence and limits:

- [Tom Verbeure's G2 reverse engineering](https://github.com/tomverbeure/panologic-g2) documents the substantial FPGA, DDR2, video, Ethernet, PHY and hub hardware. Supply and different G2 revisions remain constraints (Rev B LX150 and reported Rev C LX100 variants). Do not assume all units share the Rev B XC6SLX150 configuration, or infer board revision from JTAG silicon revision.
- [Pano Z80](https://github.com/skiphansen/pano_z80) on G1 demonstrates CP/M with USB keyboard/storage and video; G1 uses a dedicated host controller. [G2 NES](https://github.com/skiphansen/panog2_nes) demonstrates actual gameplay/audio/video, but uses an external I2C controller workaround. [G2 USB sniffer](https://github.com/skiphansen/panog2_usb_sniffer) is a different experiment, not a general host. G2's exposed ULPI PHY and onboard hub require host logic. USB was a concrete usability barrier. Neither that evidence nor project inactivity proves USB alone caused abandonment; legacy tools, supply, maintainers and competing hardware are plausible factors.
- [G2 Linux](https://github.com/skiphansen/panog2_linux) records a 2020 boot with a 50 MHz VexRiscv, 64 MiB and passing memory test. The [historical target](https://github.com/skiphansen/litex-buildenv/blob/pano_master/targets/pano_logic_g2/base.py) uses MT47H32M16 on bank B and S6HalfRateDDRPHY. Two DDR2 devices are present on the relevant G2 (128 MiB reported); this is evidence of one historical working configuration, not our current two-bank/DDR2 timing or memory-margin qualification. The historical Linux project also documented an unreliable-Ethernet workaround. The [upstream G2 target](https://github.com/litex-hub/litex-boards/blob/master/litex_boards/targets/pano_logic_g2.py) has continuing general maintenance; the stock pinned target supports Ethernet/Etherbone but does not integrate DDR2 and USB. DDR2 is recoverable research, not a dependency of the USB host.
- Our [BSP](../../../boards/pano_g2_rev_b/README.md) and [engineering evidence](../../../docs/EVIDENCE.md) record physical PMC communication and the December 10 GMII forwarded-clock phase correction, including the recorded 1,000 randomized transactions/2,486 words without retries. Licensed implementation and simulation are demonstrated. These do not qualify USB, video, DDR2, the Console or a new routed image.
- A useful independent release requires compatible hardware, licensing, repeatable programming/builds, actual application behavior and documented support limits. No mass-adoption census or future supply assurance was established.

### 3.2 Why legacy ISE is no longer the decisive local objection

The owner had avoided G2 for years because ISE required an obsolete Linux environment or VM. The intentional PanoLab solution is to encapsulate the original vendor implementation rather than reinvent it. A modern Ubuntu/LiteX development container and a legacy CentOS-compatible ISE 14.7 worker run separately; MCP controls immutable source staging, bounded jobs and verified artifact handoff. The actual XST, NGDBuild, MAP, PAR, TRACE and BitGen stages remain the vendor tools. LiteX's own remote-build SSH mechanism is not identical to our MCP adapter. This removes recurring local developer friction without claiming a new implementation engine or instantaneous builds.

Evidence: [modern Dockerfile](../../../docker/modern/Dockerfile), [ISE Dockerfile](../../../docker/ise14/Dockerfile), [architecture](../../../docs/ARCHITECTURE.md), [MCP contract](../../../docs/TOOLCHAIN_MCP_CONTRACT.md), and [evidence](../../../docs/EVIDENCE.md). Two disposable ISE installation/build/disposal tests passed on the provisioned laptop; independent binary hashes do not imply deterministic identical bitstreams. The owner uses a legitimately licensed native System Edition worker. [AMD licensing FAQ](https://www.amd.com/en/products/software/adaptive-socs-and-fpgas/licensing-faq.html), [ISE 14.7 archive](https://www.amd.com/en/support/downloads/adaptive-socs-and-fpgas/legacy-ise/v2012_4---14_7.html) and UG1227 document official no-cost licensing paths. [UG631 Table 2-1](https://www.amd.com/content/dam/amd/en/documents/products/adaptive-socs-and-fpgas/fpga/6-series/irn.pdf#page=8) documents historical standard Spartan-6 WebPACK coverage through XC6SLX75T, not LX150; ordinary WebPACK entitlement must not be assumed to cover LX150; the official prelicensed VM and native System Edition licensing are distinct. No-cost legal use is not a redistribution right, permission to expose media/keys, or proof every host/seat arrangement complies. Preserve separately acquired vendor media and entitlement and applicable terms. Keep old OS isolation and availability in view.

Codex initially over-weighted whole-lab reproduction; ChatGPT challenged the distinction between application users, FPGA/component contributors and PanoLab developers. Codex agreed: users should not need Docker/MCP/ISE to run a qualified bitstream, and contributors may work with the appropriate source and build recipe. [Fresh installation](../fresh-installation/PLAN.md) remains paused R8.1/V0 incomplete; independent installation and cold boot are not established. Strong reproduction evidence would include a second contributor on clean Linux with independently obtained AMD media and entitlement, building the published LX150 design with verified timing/artifacts and successfully operating the physical application without inherited lab state. This is not a prerequisite to useful component or application contributions. We cannot prove ISE or USB was the main historical reason the community slowed down. The owner has intentionally addressed local legacy tooling and wants actual engineering results rather than further infrastructure work.

### 3.3 How the application selection evolved

[G2 Application Exploration R2](../g2-application-exploration/PLAN.md) initially favored a PC/XT-class system: 256 KiB BRAM, 128 KiB fallback, host-backed virtual keyboard/display and replaceable disk image, DOS prompt and typed DIR; MSX1 fallback. At that stage USB was deferred until after an early visible application. A Codex review first favored PC/XT, then revised its recommendation to reviving the existing NES after ChatGPT challenged community continuity and the value of finishing known work. Both were reasonable under the earlier objective. The NES proposal explicitly sought a playable, legally distributable homebrew game on actual G2 using its proven controller or minimal host-backed input, with native USB afterward. Another owner successfully programming and playing it without assistance would be the first independent-use milestone; an independent rebuild, contributed fix or upstream acceptance would be stronger evidence. Reconsider NES if reproduction, legal redistribution or maintaining its original core requires substantial replacement. Codex subsequently suggested an Ethernet-accessible application as the fastest demonstrated path, then withdrew Ethernet-first as a general prescription when challenged: application needs, especially ordinary peripherals for standalone use, should determine priority, not which infrastructure already works.

The owner then made **native USB the strategic missing technology** and asked for an actual application that exercises it comprehensively, with sanitized services and a reusable deliverable. That changes the first application's success criteria; the earlier NES/PCXT and virtual-first/USB-deferred recommendations no longer govern this selection. Retain them as research, not competing implementation tracks.

| Candidate | Trade-off and disposition |
| --- | --- |
| Existing G2 NES | Historical success and natural gamepad use, potentially quick community release. Mouse and general block storage are not naturally exercised. Retain for later. |
| PC/XT | Authentic DOS computer, CGA, XTIDE/SerDrive, historical keyboard/mouse/joystick. BIOS, legal firmware and reduced RAM/storage integration add risks unrelated to USB. XC6SLX150 has 4,824 Kibit (~603 KiB) total BRAM before other uses; 640 KiB conventional RAM alone does not fit. Inspected reduced-memory selector applies to PCjr, not a proven small XT. 128/256 KiB fit and guest compatibility open. |
| MSX1/Z80 | Simple BASIC/CP/M interaction; disk-free MSX example doesn't exercise full target peripheral set. |
| Next186 | [Original SoC](https://opencores.org/projects/next186_soc_pc) reports ~5k LUT6 on Spartan-6. [Reference BIOS](https://github.com/ManuFerHi/SidewinderFPGA/blob/65472c8979454a8bf93ebc8782f44eb472a23eff/Cores/Next186/Next186_SoC/186Code/BIOS/BIOS_Next186.asm) expects SPI SD and design requires external RAM. Credible future PC alternative, no proof it is faster for complete USB verification. |
| ao486 | Established PC peripheral environment, [MiSTer wrapper](https://github.com/MiSTer-devel/ao486_MiSTer/blob/3f9d5095426c75abe9d0a0b9609b0d45c1d148c8/ao486.sv), [Verilator whole-system simulation](https://github.com/nand2mario/ao486-sim) with DOS/VGA/keyboard/IDE. Intended subsequent consumer, not prerequisite. G2 fit, ISE/SystemVerilog compatibility, DDR2, timing, firmware rights and HPS adaptation unverified. |
| z486 | Valuable newer x86 direction; [source](https://github.com/nand2mario/z486/tree/f150aef371fbfbf1698af876e3a943dc4212e2ef), z486_XL/z86 system integrations on other boards do not prove G2 fit or drop-in compatibility. |
| USB Peripheral Workbench | Proposed BRAM/text console, command/menu/editable text, mouse selection, independent gamepad displays, sector browser/hex viewer, read benchmark and explicitly enabled write/readback on expendable media. Controlled workloads for all classes and useful diagnostic visibility, but risks becoming another disposable test harness. |
| G2 USB Disk Console | Bare-metal FAT directory/file/sector browsing and input during transfers make a real workload. Initial proposal assigned an existing read-only FAT library exclusively to the application (outside the USB host), inspected candidate images and deferred actual image mounting and ATA translation. Owner supported application direction but rejected disk-centric scope/name. Later fixed-path image decision brings mounting into first-app scope; the subsequent ownership review makes FAT-backed image access an independently reusable service, with mounting policy still application-owned. Guest ATA translation stays deferred. |
| G2 USB Console | Selected: useful live keyboard/mouse/joypad and storage application, with native and actual virtual operation and independently qualified USB; no full x86 port. |

The selected console should give visible meaningful interaction: keyboard text/events/modifiers, mouse movement/buttons/navigation, independent joypad directions/buttons/axes where supported, media identification and configured image/sector access. Directory/file inspection may be useful, but the owner later explicitly preferred starting with a configured filename rather than an initial OSD selector. That choice does not reject directory inspection itself; keep its exact useful scope open. Do not require the earlier mock UI literally or create an elaborate GUI/OS. A small text-oriented bare-metal consumer, possibly using an existing LiteX CPU, is a candidate; choice and resource budget open. A guest-equivalent block consumer is sufficient. Local output and host-visible display support useful interaction/comparison, with exact representation open. Native USB and virtual services are coequal first-application capabilities.

### 3.4 Why one initiative and the short name

Initial alternatives: put everything in Virtual I/O Exploration; repurpose G2 Application Exploration; split a new USB host initiative and application initiative; or create one application-led initiative. The owner rejected overlapping planning authorities and premature generalization. Codex agreed that separate host/app approvals and checkpoints could create competing requirements before the first consumer establishes what is needed. One initiative owns the whole application and independently reusable components. Keep G2 Application Exploration R2 research, recording only the selection handoff in its progress and roadmap. Keep Virtual I/O Exploration R2 and its row unchanged as general research; actual needed native and virtual paths are developed here and proven findings can inform broader exploration later. Keep LiteX Upstream Adoption, KV260/x86 and other initiatives independent. No global active-plan pointer.

Naming evolution: Disk Console overemphasized storage; Peripheral Workbench sounded like a test fixture; USB Host obscured the application; G2 Native USB Peripheral Console was overlong and could imply virtual operation secondary. The owner specifically challenged sentence-like directory names and agreed on **G2 USB Console**. `g2-usb` is shorter but ambiguous between board adapter, USB component and application. `g2-usb-console` has 14 characters/two hyphens and distinguishes them. Common engineering practice is a short stable identifier with descriptive document titles, not a universal naming-length rule. Existing `anchor`, `rescue`, `pmc`, `pmc_loopback` and upstream names illustrate that. Use the same ID in `specs/plans/` and eventual `projects/`; no renaming unrelated source.

### 3.5 The owner's successive architectural refinements

The owner made portability explicit: a developer should be able to select a board and appropriate low-level peripheral implementations in Python, then present the same useful legacy-facing semantics. Another compatible ULPI board could reuse the microcoded host. A board with a PIC24, MCU, SoC/Linux controller or other hardware may supply equivalent services through its own stack. The microcoded implementation itself might be a peripheral for a CPU. The owner initially suggested a G2 driver containing microcode at BSP level; the reciprocal challenge clarified that common host operations and microprogram should remain outside the G2 BSP. Board-specific physical binding and service-provider selection are different decisions.

The owner also clarified storage: the retro guest does not need USB (pre-USB DOS/early PCs are the intent). Supply a disk-image filename/path, not the physical USB drive. Initially use a configured path; later OSD listing/selection supplies the same mount request. This preserves the raw USB BLOCK_0 interface underneath an independent filesystem/image layer. The owner then challenged USB-centric storage because many boards have SD but not USB storage, citing Nexys4 DDR. Both USB and SD must converge before filesystem processing. Finally the owner stressed direct D+/D- GPIO USB on boards without ports. That is another possible input provider, not a universal ULPI electrical substitution. The resulting architecture is described in §§4–8; these are not separate initiatives.

## 4. Authority: preserve the original microcoded host

Read [AGENTS](../../../AGENTS.md), [Source and Project Architecture](../../PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md), [Application Architecture](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt), [Virtual I/O FINAL](../../PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt), applicable PMC/Host Interface/BSP specifications and actual upstream protocol/electrical specifications. VIO FINAL §§4,6–8,19,21–25 and related communication rules support independent, optional physical/virtual/mixed peripherals, application-owned translation/arbitration and compatible behavior via adapters. It explicitly does not mandate a universal peripheral bus/class/registration system or emulation of USB/PS2 where direct input suffices. Existing management/application transport separation and physical Ethernet ownership remain relevant.

The owner-supplied `pano-g2-microcoded-usb-host-development.zip` is a ChatGPT Project attachment, not a committed repository file. Member prefix: `pano-g2-microcoded-usb-host-development/specs/`. ChatGPT reopened it on December 15 and independently verified exact hashes:

| Member | SHA-256 | Authority |
| --- | --- | --- |
| `PROJECT_CONSTRAINTS_v1_4.txt` | `66fe2a17574cbe3843a04630462c5207d49ee204790ab7be8a60dae472d5aaf7` | Authoritative parent constraints, supersedes v1.3. |
| `USB_HOST_IMPLEMENTATION_ARCHITECTURE_DRAFT_0_4.txt` | `4b6cd094a21cb4873443d3e2dac27a6ab7371077b1a2e4fd48f169fb63b5e710` | Reviewed implementation draft, subordinate to parent; reconcile with final microarchitecture. |
| `USB_HOST_MICROARCHITECTURE_v1_0_FINAL.txt` | `ee0a6c7fb1461355c3a5d45293d1e243dcddf8715e9515f0d89e77fd8da7ea1e` | Final architecture; §0.2 gives parent and applicable protocol/electrical standards precedence. |

ChatGPT's direct targeted clause inspection included parent §§4, 7, 16–22, 33 and microarchitecture §§0.1–0.4, 17 and 18.2–18.3 (not a claim to have audited every subsection), plus the v0.4 reviewed-draft header and §17 open items. Other clause summaries also draw on prior discussion/source review. The separate Codex audit could match the microarchitecture hash against VIO R2 but could not independently authenticate archive bytes. The three hashes are ChatGPT's directly computed member identities, not Codex's independent measurement. Architecture finality is not implementation acceptance. v1.0 §§0,17–18 explicitly defer RTL, instruction encoding, microprogram, assembler, ROM, testbenches, resource/timing measurements and hardware bring-up. Earlier exploratory models are not alternate authority. Reconcile original files and exact accessibility/provenance before proposing execution. Do not duplicate the entire specification or silently reconstruct exact requirements from memory. This plan preserves the discussion independently; if original files are unavailable in a new thread, record that as an implementation-authority gap. [Anchor directive](../../PANOLAB_ANCHOR_PRODUCT_FINALIZATION_DIRECTIVE.txt) mentions a microcoded host but does not identify these archive members; don't expand another product or reinterpret its scope.

### 4.1 Native G2 USB requirements carried forward

- **Physical and topology:** Pano Logic G2 Rev B, XC6SLX150, USB3300 (8-bit ULPI) PHY, USB2514 four-port HS hub. Nominal FPGA-generated 24 MHz reference and returned 60 MHz ULPI clock: verify actual source, reset, mapping/direction, startup, voltage, hub and power behavior against hardware/datasheets. Parent v1.4 §§4–6 specifies HS upstream, FS/LS downstream through TT, mixed speeds, Single-TT-compatible baseline, required splits and HS PING/NYET. Actual hub mode is not proven. One shared upstream packet path and one cooperative microsequencer. No mandatory composite support or nested external hub support. No extra USB controller or PCB modification required for the G2 design.
- **Ownership:** traditional control store and microprogram own protocol decisions, enumeration/configuration, endpoint/context/hub and TT scheduling, HID, BOT/SCSI, recovery, logical role assignment. RTL owns bounded ULPI/packet operations, immediate preauthorized handshake/ACK, CRC, timers/SOF/microframes, buffer services, validated publication, qualified completion and safe clock crossings. Physical encoding/recovery is the external PHY's job. No duplicate persistent state owner, unbounded blocking work starving unrelated transactions, general-purpose CPU/Linux/DDR2 or filesystem/OSD/guest knowledge in USB. Application may use a separate CPU, outside this component.
- **Logical roles:** KEYBOARD_0 max one, boot keyboard, modifier/key state or events; MOUSE_0 max one optional attached device, boot mouse relative X/Y and buttons, wheel optional. The new application demonstrates supported mouse. JOYPAD_0/1 up to two supported known HID report profiles, deterministic buttons/directions/axes where supported. Universal report parser not required. BLOCK_0 one active raw block medium. Unsupported devices safe reject. Role assignment deterministic, not accidental enumeration order or fixed to physical port numbers. Release inputs/axes on disconnect; mark unavailable; stale responses cannot affect replacement media. Ambiguous multiple-storage startup safe unavailable/error, no silently switched drive, persistent binding database or OSD-based physical-device policy. Document supported device profiles.
- **Four physical ports:** preserve parent §7 illustrative layout (port 1 keyboard; port 2 mouse OR first gamepad; port 3 second/only gamepad; port 4 mass storage). Examples, not restrictions; no five independently attached devices required. Demonstrate A: keyboard + mouse + joypad + storage, B: keyboard + two joypads + storage. Test actual mixed HS/FS/LS and responsiveness during storage. Both a USB thumb drive and a compatible external HDD are required target demonstrations in the discussion; an eligible SSD can be an additional case, not a silent replacement for HDD. If HDD feasibility fails, obtain owner disposition. Qualify within BOT, LUN 0, direct-access, 512-byte geometry/capacity and power budget. Consider HDD startup current, self-powered option, bridges; UAS-only and unsupported geometry/capacity must be rejected, not assumed to work.
- **Raw USB storage:** parent §19 preserves BLOCK_0 (not the guest disk). USB MSC BOT CBW/data/CSW, tag/direction/length/status/residue/phase validation, STALL/reset recovery, GET_MAX_LUN as required, SCSI INQUIRY, TEST UNIT READY, READ CAPACITY, READ(10), WRITE(10), REQUEST SENSE. 512-byte logical sectors, LUN 0, one outstanding request sufficient; one sector initially sufficient; small 512-byte buffer permitted. Conceptual status present/ready/read_only/block_size/block_count; request valid/ready/write/LBA/count; data valid/ready; completion/error. Exact RTL widths/encoding open. HS direct bulk, FS bulk through TT, no LS bulk. Respect PING/NYET on writes, no stale write to new medium. No USB-side filesystem, partitions, filenames, BIOS/ROM files or disk images.
- **Implementation boundary:** microarchitecture §§3–16 covers bounded commands/response, state/context generation, control transfers/address ownership, TT/splits/PING/toggles, buffer ownership, scheduling and fairness, atomic validated publication, failure/reset/recovery and verification. v0.4 four-bit primary opcode philosophy is a proposal, exact encoding, ROM depth, context/packet memory layout, scheduler implementation and actual timing are not frozen. Preserve the stopping rule; don't prolong theoretical ISA redesign absent a demonstrated conflict. Parent §33 identifies first milestone ULPI hardware bring-up. Reconcile its sequence with actual console-led verification instead of skipping it.

## 5. Layered design (candidate, not as-built)

**G2USB-01 · Intended design candidate, unapproved.** Requirements: §2 owner direction, §4 archive, Virtual I/O FINAL. Text equivalent: the application uses normalized input, logical image disk and display; native USB and actual virtual paths provide services independently. Future providers can substitute supported functions without requiring an identical USB engine or universal bus.

```mermaid
flowchart TB
    A["G2 USB Console or future retro core"]
    H["Normalized input services"]
    D["Logical image disk"]
    V["Display interface"]
    A --> H
    A --> D
    A --> V
    U["Portable microcoded ULPI USB host"]
    P["Physical block service"]
    F["FAT-backed image service"]
    R["Host-backed virtual input"]
    L["Host-backed logical image"]
    O["Local or host-visible display"]
    H --> U
    H --> R
    D --> F
    D --> L
    V --> O
    F --> P
    P --> U
    C["Physical target composition"]
    B["G2 BSP: PHY, hub, pins, reset, power"]
    C --> A
    C --> U
    C --> B
    U ---|ULPI binding supplied by composition| B
    P -.-> S["Future SD or other block provider"]
    H -.-> T["Future PS/2, GPIO USB, MCU or Linux"]
```

Directed arrows describe composition/use rather than Python imports or all signal directions; the undirected binding is the physical interface selected by composition, not a dependency of shared USB on BSP code. HID travels provider to application, block requests/data/status bidirectionally. USB engine cannot import the Console, BSP, FAT, image service or virtual transport. The board adapter supplies physical wiring/configuration and constraints; the shared host enumerates the hub and owns protocol, not the BSP. Local video is not a USB responsibility.

Two distinct portability levels:

1. **Board binding:** reuse the ULPI host on suitable PHY hardware through a thin board-specific adaptation (pins, clocks/reset, power, actual topology, timing). Not an instant compatibility promise for every ULPI board.
2. **Peripheral provider:** substitute a different implementation entirely (SD, PS/2, direct GPIO USB, MCU/Linux host or virtual service). The same application-facing behavior can remain invariant even if underlying packet and electrical machinery differ.

Select providers per peripheral through existing LiteX Python elaboration and project manifest; capability checks should prevent impossible profiles. Unused virtual peripheral hardware SHALL be omitted under VIO FINAL (prefer elaboration-time omission); omit other unnecessary functionality under the governing application requirements. No compulsory universal bus, peripheral packet format, class hierarchy, registration framework, mandatory discovery processor or common PHY ABI. Use existing standards and streams where sufficient. Define only needed semantics: direction, representation, unit/encoding, state, timing/order, delivery/backpressure, failure, reset, version and lifecycle. HID key state/events/modifiers, mouse relative deltas/buttons, player/buttons/axes, block availability/capacity/requests/completion/errors, display pixel/frame or text semantics as appropriate. Exact API/transport and capability representation are discovery questions.

### 5.1 Real virtual path and native coexistence

The owner explicitly corrected earlier drafts that deferred virtual support or treated it as simulation only. First application must support real host-backed input, logical disk and display where applicable **on physical G2**, plus comparable simulated workloads. A useful native-only path works without PanoLab; virtual-only path requires no corresponding physical peripherals. Demonstrate mixed/coexisting operation (including explicit provider selection); define when inputs can merge or need ownership switching. Application owns arbitration and translation. Source change, disconnection, lost host link and reset must release held inputs and reject stale events. A mounted disk must not silently switch providers or have multiple unsynchronized writers. Native USB protocol proof cannot be replaced by host-side enumeration, a virtual mock or a remote USB class driver.

Respect the existing PMC and Host Interface architecture. The physical target instantiates the application and unchanged PMC as independent modules; neither is inside the other. Mandatory ordinary PMC management remains operational without application execution. VIO FINAL distinguishes management and application data paths sharing the physical Ethernet PHY/MAC hardware. Application Ethernet, if enabled, SHALL use the existing optional PMC application frame interface and separately supplied application MAC address distinct from the management MAC; omit that path when disabled. Preserve management responsiveness/availability under peripheral load; application tolerates congestion, loss and backpressure. No duplicate physical MAC, new mandatory transport or application semantics inside PMC. Evaluate existing generated CSR metadata, optional application stream/data services, OS input APIs and appropriate host endpoints. LiteScope is optional instrumentation, not the application data path. Define actual endpoint/version, authorization, bounded delivery/error and backpressure. Don't assume management throughput suits storage/video. Exact physical and virtual comparison scenario matrix and display/transport binding remain open.

### 5.2 Guest adapter, not USB-aware legacy software

Future pre-USB retro systems consume keyboard/mouse/joypad and logical-sector services through adapters to historical PS/2, XT/AT, serial mouse, gameport, keyboard matrix, IDE/ATA, floppy or other guest interfaces. The consuming project owns guest-specific translation; genuinely reusable adapters can later be shared. USB never emits historical machine-specific signals itself. Partial later Windows USB support is irrelevant to the intended boundary. No full ao486 or z486 system required to validate services.

MiSTer is a conceptual precedent, not a requirement to reproduce HPS bus semantics. Inspected [ao486 hps_io](https://github.com/MiSTer-devel/ao486_MiSTer/blob/3f9d5095426c75abe9d0a0b9609b0d45c1d148c8/sys/hps_io.sv#L128-L140) contains mounted-image metadata and sector requests; top-level ao486 uses hps_ext management as well. sd_ack alone is not our explicit completion/error contract. Raw MBR image files may use a VHD suffix; don't assume a suffix identifies a supported container. Inspect exact future core and firmware/image rights. Use guest-equivalent sector consumption in this application.

## 6. Storage independence and named image files

The owner's later choice supersedes the earlier idea of raw thumb drive passthrough for guests. Preserve raw physical BLOCK_0 underneath; guest/application sees the selected image file. USB, SD and other physical block providers converge below filesystem processing. Host virtual storage can bypass physical medium and filesystem by opening a file directly.

**G2USB-02 · Intended storage candidate, unapproved.** Requirements: §§2, 4.1 and 6; parent §19, VIO FINAL §§6–8,21–25. Text equivalent: USB BOT and future SD supply physical blocks to FAT/image service; host-backed logical image has an equivalent guest contract. The guest never receives implicit whole-media access.

```mermaid
flowchart BT
    U["USB thumb drive or eligible HDD"] --> B["USB BLOCK_0"]
    S["Future microSD"] --> T["Upstream SD or SPI-SD"]
    B --> P["Minimal physical block adapter"]
    T --> P
    P --> F["FAT filesystem"]
    F --> I["Configured flat image file"]
    I --> L["Logical disk service"]
    H["Host image file"] --> V["Virtual logical image"]
    V --> L
    L --> A["Console or guest disk adapter"]
```

Physical LBA addresses the whole medium. Logical image sector N is offset N × 512 within the file, not physical LBA N or a compile-time fixed physical address. The file may be fragmented. Guest sees only selected file contents, capacity, partition/guest filesystem if present and sector results. Initial flat fixed-size raw file, positive sector-aligned size and supported capacity; no compressed/dynamic container, arbitrary filesystems or raw guest pass-through. Respect FAT profile/file-size limits and actual geometry; do not assume a large HDD implies unlimited image size. Configuration supplies filename/path, format, logical drive and access policy; illustrative `/DISKS/SYSTEM.IMG`. Resolve path and open at runtime. A later OSD can list and select a path using the same mount/eject operation; not necessary now. Do not bake sector offsets or content into Python to avoid filesystem processing. Use legally distributable test images rather than assume rights to BIOS/games/OS images.

A filesystem layer is essential for local image-file access. Pinned LiteX contains `third_party/litex/afed6623-pristine/src/litex/soc/software/libfatfs/` (FatFs R0.14, ChaN separate redistribution notice, diskio.h, ff.c/h, ffconf.h, ffunicode.c). Current config FF_FS_READONLY=1, FF_USE_LFN=1, FF_MIN_SS=512 and FF_MAX_SS=512 (directly checked in pinned ffconf.h). Writable FAT requires separately approved dependency/configuration work. Verify closure, exact FAT/partition support, long-name configuration, memory/stack/firmware cost, license and callbacks. Reuse existing library instead of inventing FAT. A small bare-metal application/service CPU outside USB is a plausible implementation; no CPU selected, no DDR2 requirement for USB, no obligatory CPU for HID-only consumers. Host-backed provider opens its file directly with matching logical disk behavior. FatFs diskio callbacks may provide the entire necessary physical abstraction; preserve archived USB BLOCK_0 and adapt minimally rather than force a universal HDL block bus or duplicate block abstractions.

Proposed contract issues to resolve: 512-byte logical sectors initially; explicit capacity, overflow-safe zero-based range, one serialized bounded request, complete transfer before success, distinguish observable unavailable/change, invalid range, unsupported, write-protection, timeout and I/O error. Partial read or unsupported geometry must not return misleading success. Preserve distinguishable errors even where FAT maps them. One owner/writer per mount; invalidate caches, file handles, outstanding requests and stale completions on confirmed media-generation change; require remount, never silently substitute disk. Test replacement/reset both during mount and while requests are outstanding, rejecting stale completion and cached state. Timeout alone cannot establish removal for a provider without card detection. Initial app browsing/image read-only. **Independently qualify required USB BOT WRITE(10)** with explicit physical-media authorization and disposable media, bounded sectors and readback; this does not authorize writable guest images. Future or separately approved writes stay within existing image length and require safe eject, filesystem synchronization and provider synchronization, explicit flush/error/removal policy; report actual strongest supported synchronization without claiming power-loss durability. Decide exact writable-image scope during discovery.

**G2USB-03 · Illustrative lifecycle, not frozen state encoding.** Requirements: §6, parent §§19–21 and VIO FINAL error/lifecycle rules. Text equivalent: configured path or future selector requests mount; only validated current image exposes sectors; eject, confirmed media change, reset or invalidating failure requires invalidation/recovery.

```mermaid
flowchart LR
    X["Unmounted / unavailable"] -->|Mount path| M["Validate media and image"]
    M -->|Success| R["Mounted current generation"]
    M -->|Failure| X
    R -->|Sector requests and completion| R
    R -->|Eject, media change, reset or failure| I["Invalidate requests and handle"]
    I --> X
```

**Portability proof now:** run the unchanged FAT/image implementation against a non-USB in-memory raw block FAT volume, including a fragmented image, offsets/sector crossings, bounds, injected errors, media change and appropriate sync semantics. Compare logical results with direct host-image service and physical G2 USB. A second logical-image mock alone does not prove physical storage independence. This demonstrates dependency isolation, not a real SD driver, timing or board operation. No Nexys board required for G2 completion.

## 7. Other-board examples and physical USB alternatives

### 7.1 Nexys4 DDR: real storage distinction

The owner identified Digilent Nexys4 DDR as a likely next board and challenged reliance on USB as the only storage medium. [Reference manual Rev C §§8,12, pp.11/22](https://digilent.com/reference/_media/nexys4-ddr%3Anexys4ddr_rm.pdf) establishes the PIC24 USB keyboard **or** mouse bridge on a shared PS/2-style interface; not simultaneous independent native HID channels, USB hub support, general USB MSC or native gamepads. USB configuration from memory stick is not gateware USB storage. After FPGA configuration PIC24 relinquishes/power-cycles microSD bus; native SD and SPI are possible. Check actual revision, handoff, power, pins/card detection and timing before using. Non-DDR Nexys4 uses cellular RAM and is a different board; Nexys A7 is the renamed DDR family, not evidence all revisions identical.

Pinned LiteX-Boards `2ccda1274d9a00088af3407bc93f0c7dd4892981`: upstream [platform](https://github.com/litex-hub/litex-boards/blob/2ccda1274d9a00088af3407bc93f0c7dd4892981/litex_boards/platforms/digilent_nexys4ddr.py#L87-L105) declares SD/SPI resources; [target](https://github.com/litex-hub/litex-boards/blob/2ccda1274d9a00088af3407bc93f0c7dd4892981/litex_boards/targets/digilent_nexys4ddr.py#L178-L181) supports with-spi-sdcard and with-sdcard. Pinned LiteX add_sdcard/add_spi_sdcard exists; those Nexys files are not currently vendored and LiteSDCard dependency closure remains future work. Use upstream controller and minimal block adaptation, not develop another SD stack or pre-create an SD component. Preserve same application source and disk-image path where capabilities permit, not binary/performance/native capability equivalence. Select keyboard OR mouse via shared PS/2 and use virtual complement/joypads as needed.

### 7.2 Connectorless boards and direct D+/D- interfaces

The owner emphasized a historically important microcoded approach: use suitable FPGA pins and USB connector/passive/electrical circuitry on boards lacking USB, rather than assume a dedicated PHY or controller is always necessary. Reuse-first evidence from community:

- [nand2mario/usb_hid_host](https://github.com/nand2mario/usb_hid_host/tree/678b0137bd32d1ca99fb2d48865f4eb1df712c4e): compact low-speed (1.5 Mb/s) microcoded HID host, reported <300 LUT, <250 registers, one BRAM. Not a general HS/MSC/hub/TT host.
- [m1nl/usb_hid_host dualport](https://github.com/m1nl/usb_hid_host/tree/dualport): extends direct bidirectional LS/FS, shared microsequencer and per-port state, documented testbench (review reported 60 MHz FS/12 MHz LS timing basis). No proof of BOT, hub/split, G2 ULPI compatibility or formal compliance. [USB host Pmod](https://github.com/nand2mario/usb_host_pmod) demonstrates expansion approach.
- [UltraEmbedded FS PHY](https://github.com/ultraembedded/core_usb_fs_phy) and [FS host](https://github.com/ultraembedded/core_usb_host) show 12 Mb/s soft PHY/host with register/software control, not proof of our microprogram compatibility. Apply actual [USB 2.0 specification](https://www.usb.org/document-library/usb-20-specification), ULPI, PHY and FPGA manufacturer requirements.

LS 1.5 Mb/s and FS 12 Mb/s may be possible with appropriate FPGA I/O/soft PHY or transceiver; HS 480 Mb/s does not follow from connecting two pins. USB needs correct voltage, impedance, slew rates, differential receiver sensitivity, independent single-ended sensing, speed-dependent J/K and SE0, sampling/clock recovery/timing/turnaround, pulldowns, series components, protected 5 V VBUS sourcing and overcurrent/ESD, I/O bank compatibility and qualification. Do not connect unqualified pins or claim compliance from a working demonstration. ULPI PHY delegates physical encoding/recovery to silicon; GPIO PHY has substantially different responsibilities. Reuse packet/microprogram machinery only where contracts and timing are demonstrated. Evaluate the existing LS/FS dualport community core before designing another GPIO implementation. Existing community core plus normalized HID adapter may suffice; no compulsory shared lower-level engine, universal PHY ABI, equivalent hub/storage capability or GPIO implementation in v1. An FPGA lacking storage/USB can still operate via real Virtual I/O; an SD-equipped board can use SD independent of USB.

### 7.3 Illustrative configuration (not a finalized API)

```python
# First G2 native profile
board = "pano_g2_rev_b"
keyboard = "usb"
mouse = "usb"
joypads = "usb"
storage = "usb"
disk_image = "/DISKS/SYSTEM.IMG"

# Future Nexys4 DDR example: shared PS/2 input and SD
board = "digilent_nexys4ddr"
keyboard = "ps2"
mouse = "virtual"
joypads = "virtual"
storage = "sdcard"
disk_image = "/DISKS/SYSTEM.IMG"
```

The physical provider selections change, the image and normalized semantics do not. Actual provider capability, board revision and dependencies must be checked; no same binary or performance claim. Mixed/all-virtual profiles are part of first G2 exploration, e.g. native mouse with virtual keyboard/disk. Omit storage entirely for a consumer not requiring it. Existing Python elaboration and manifest, not a new driver registry or environment per board.

## 8. Repository organization and independent release

Retain the existing ownership model ([source standard](../../PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md), [shared/README](../../../shared/README.md), [PMC manifest](../../../projects/pmc/project.toml), [board BSP](../../../boards/pano_g2_rev_b/bsp.py)). One obvious application entrypoint and manifest; exact dependencies selected from central registry; no second source lock/duplicate source tree. Reusable code is owned by behavior, not file language. Board-specific adaptation stays in boards; no app policy inside BSP. The portable USB component must not import G2-specific source or console. Image service must not import USB or HID. App consumes shared components; dependencies never point back to app.

**Proposed source homes only** (internal filenames illustrative; no implementation files created by this initiative's draft publication):

```text
specs/plans/g2-usb-console/
    PLAN.md
    PROGRESS.md
projects/g2-usb-console/
    README.md
    project.toml
    soc/             # composition and console logic
    firmware/        # application / optional service CPU and config
    host/            # first application-specific virtual companion
    tests/           # end-to-end scenarios
boards/pano_g2_rev_b/
    usb.py           # physical binding, constraints and board tests
shared/usb_host/
    README.md
    core.py
    ulpi.py
    rtl/
    microcode/
    tools/           # assembler / generation where needed
    tests/           # board-independent component tests
shared/peripherals/
    README.md
    hid.py
    block.py
    disk_image/      # independent file/image service, FAT adaptation, tests
third_party/         # pinned upstream closure, licenses and registry
```

`shared/io/` was considered but `shared/peripherals/` is clearer and avoids conceptual ambiguity with Python io. Do not enforce speculative submodules or duplicate an existing diskio abstraction. Board file owns physical binding, not hub enumeration/USB microprogram. The USB engine has its own independent build/test/package entrypoints (determine form in discovery). Application-specific mounting policy, filenames, arbitration, translation, presentation and first host transport glue belong under the project. The last prior review suggested top-level `host/` for virtual endpoints and shared display services. Reconcile that shorthand against the existing source standard: platform `host/` owns platform lifecycle/control, so keep the initial project-specific companion local and promote genuinely reusable host-side endpoints/display service components to appropriate shared or platform ownership only when demonstrated and reviewed. Keep display application/board integration out of USB. Do not silently move unrelated code. Existing source policy requires actual reuse suitability; Codex initially suggested waiting for a second consumer, then accepted explicit portability as current deliverable. Demonstrate board-free source closure, component tests, no reverse imports, documented interfaces and independent packaging rather than requiring another physical board. No speculative universal framework or pre-created future backend directories.

Use selected upstream implementations, original names and exact source hashes/license notices, review dependencies and generated artifact rights. PanoLab-owned GPL-3.0-or-later policy remains; do not relicense other work or assume BIOS/ROM/image distribution rights. Review any LGPL/GPL combination and generated-content/bitstream redistribution obligations separately. Preserve original USB reference provenance, FatFs ChaN terms and upstream compatible contributions. Provide RTL, microprogram, generation/assembler definitions, documented interfaces and known-device/geometry limits, source closure, reproducible verification, timing/resource and physical evidence and license notices. Separate qualification of second board from component packaging. Ordinary native application users need not adopt entire lab or build system. Return proven general interface findings to Virtual I/O Exploration and suitable upstream fixes to their maintainers later; no duplicate active authority. No separate repository or license change authorized here.

## 9. Proposed discovery and acceptance evidence

This is an outline for planning, not execution gates. Establish exact sequence and pass/fail thresholds in the next planning discussion, including the archive's ULPI-first action. Keep the work tied to actual usable application and independent host/component evidence. Avoid expanding infrastructure or theorizing indefinitely; don't require a full retro machine or second board to finish. Positive stop condition: owner-approved acceptance of a useful native/virtual console, independently packaged and verified portable host, required physical and virtual provider demonstrations and storage-independence evidence, with documented limitations. Further generalized framework, provider or additional hardware work requires separate demonstrated justification and authorization.

| Area | Candidate verification and evidence |
| --- | --- |
| Authority / feasibility | Reconcile exact archive, relevant VIO/application/PMC/source specs, G2 hardware facts, legal firmware/test media, component closure, CPU/BRAM/LUT/clock budget and display/host interfaces. |
| First ULPI action | Parent §33: minimal volatile JTAG-loaded test, reference clock, PHY/hub reset, returned 60 MHz, ULPI register read/write and PHY ID, ownership/turnaround/handshakes. Existing repurposed micro-HDMI DDC UART is archived diagnostic reference; verify actual availability and choose current diagnostic path. Separate load authorization; preserve recovery. |
| Native host protocol | Independent USB/microcode/packet tests including qualified completion, timing/CRC/ACK, address and endpoint context generation, enumeration, TT/splits, PING/NYET/toggles, scheduling/fairness, buffers, HID and BOT/SCSI, unsupported/malformed inputs, reset/recovery. Preserve archive sequence and stopping rule. No wire/timing claims from behavioral sim alone. Prefer Verilator where suitable; other tools as justified. |
| Physical native | Both four-port configurations, actual mixed speeds, bounded input responsiveness during sustained storage activity, deterministic role assignment, disconnect releases, stale generation rejection/re-enumeration, safe ambiguous/unsupported devices. USB thumb drive and eligible external HDD (SSD additional, not substitute) with capacity/error/data integrity evidence; document HDD startup current/power eligibility and seek owner disposition if infeasible. |
| Raw writes | Archive BOT WRITE(10) qualification independently of guest write policy; authorized disposable medium, bounded sectors, verified readback/recovery. No arbitrary user data writes. |
| File-backed image | FAT physical medium, configured image logical reads, fragmented files, unaligned offsets/sector crossings, capacity/geometry, failures/protection/removal/remount, no raw guest access. Initial normal image read-only; write expansion separately specified. |
| Physical block independence | Same FAT/image code against non-USB in-memory/raw FAT volume, compare actual USB and host-image results. No SD hardware claim. |
| Virtual I/O | Real host-backed keyboard, mouse, joypads, image service and usable host-visible display on physical G2. Native-only, virtual-only and simultaneous mixed/coexisting physical/virtual operation, explicit source selection/arbitration, loss/reset, stuck-input recovery, ordering/backpressure/errors and media ownership. Equivalent simulation scenarios; separate native host evidence mandatory. |
| Application | Visible useful peripheral interaction and configured image access, local native operation without host and useful remote virtual path, clear status/error handling. Small UI candidate, no full OS/OSD/x86 prerequisite. |
| Component/release | Board-independent component source/build/tests and application manifest closure; routed ISE timing and actual resource measurements, physical qualified operation, documented known-device limitations, license/provenance and reproducible release evidence. Other physical platform proof deferred. |

**G2USB-04 · Illustrative verification relationship.** Requirements: §§2,4.1,5.1,6 and 9; parent §33 and VIO FINAL verification rules. Text equivalent: shared scenarios compare native, real virtual and simulated providers; native protocol/timing/physical evidence is independent. A non-USB FAT model demonstrates dependency separation.

```mermaid
flowchart TB
    S["Common application scenarios"]
    S --> N["Physical G2 native USB"]
    S --> V["Physical G2 virtual services"]
    S --> M["Equivalent simulated providers"]
    M --> F["Non-USB FAT volume model"]
    N --> U["Independent USB protocol, timing and physical evidence"]
    N --> C["Compare normalized behavior"]
    V --> C
    M --> C
    F --> C
    C --> E["Application and component acceptance evidence"]
    U --> E
```

### Exclusions

No purchase, second physical board or Nexys4 DDR SD/PS2 implementation, GPIO soft PHY implementation, other MCU/Linux provider implementation or universal PHY ABI now. Those are accommodated architectural cases, not first deliverables. No full ao486/z486/PCXT/NES port, comprehensive OS or OSD, every USB device/class, nested hub or mandatory composite support. No CPU/DDR2/filesystem in USB host, raw guest pass-through or implicit writable-image permission. No unrelated PMC/PRP/ICAP/slot0/flash, host infrastructure, toolchain replacement, global policy/Virtual I/O standard revision, new common bus/framework, duplicate MAC or broad upstream migration. If a genuine prerequisite affects another initiative, identify and obtain explicit scope approval. No implementation/hardware authorization from this draft.

## 10. Next discovery: unresolved questions before owner review

- Establish accessible original archive authority and exact precedence; preserve v1.0 stopping rule, reconcile mouse demonstration and external HDD desired scope with parent constraints and applicable protocol/electrical specs. Do not restart theoretical architecture or previous board search.
- Verify actual G2 board variant, USB3300/USB2514 clock/reset/pins, electrical/timing/power/port topology and TT configuration, diagnostic channel and safe JTAG/recovery. JTAG identification is silicon, not board-revision proof.
- Choose bounded HID report/device profiles, capacity/sector and supported storage rules, latency/fairness and timing targets, context/buffer/CDC/reset and recovery, precise microinstruction encoding as implementation allows. Document measured limitations, not generic compatibility.
- Select smallest useful console interaction and display/host representation, whether directory inspection is needed beyond fixed image mount, service/application CPU and BRAM/resource budget and pinned firmware/filesystem closure. No new CPU requirement inside USB.
- Define exact independent HID, raw physical block and logical image interfaces/version, minimal adapters, FAT/partition/image profile, filename/format/drive configuration, media identity/generation, safe mount/ownership, failure and sync/write policy. Decide writable image milestone vs initial read-only; independent raw BOT writes still required. Ensure non-USB block model really reuses unchanged FAT code.
- Define actual native/virtual selection and simultaneous-use/arbitration semantics, virtual endpoint/version and authorization, input loss/backpressure, display and sustained transfers, common simulation/hardware scenarios. Freeze the qualification matrix, including simultaneous real virtual/native operation, host display and distinct thumb-drive/HDD cases, before approval. Preserve existing PMC and Ethernet ownership. Decide when endpoints deserve promotion beyond project-local integration.
- Establish sequential candidate milestones preserving ULPI-first action, independent USB verification, application behavior and component independence, resource/timing/physical criteria, test media/fixtures, source closure and release requirements. Then present exact plan commit/path/hash, review diagrams and prose, secure explicit approval and separate execution direction.

A new chat should read this file and progress first, then recover only needed canonical technical authorities. Do not require access to the original chat or prior job transcripts to understand what was decided.

## 11. Discussion provenance and evidence classification

The complete decision chain is consolidated above rather than reproduce private conversational text or agent logs. Earlier proposals were superseded by the later explicit owner choices. These completed review pairs are provenance only, **not required reading** to continue discovery:

| Subject | Review and reciprocal challenge |
| --- | --- |
| G2-first/community, PC/XT vs NES | `eb5adc62d65f4914b70e6acadbd60de9`, `5434370d201c456997c64a786aaca053` |
| ISE/licensing, DDR2, audience distinction | `27cd665eaf74437684b0ba5939eeed2b`, `755ce445bec34e3dae1b4000946bc998` |
| Native USB first application | `c5533263680241c99eaf10cb589f3306`, `c5c8e06a07324425b5dc32e968297af5` |
| Single initiative and complete peripheral scope | `717e6ec756c846e19b81f61cf005722c`, `376df7467d46428e85b651f4753160d1` |
| Short name and real Virtual I/O | `9dfc4b4a6d59426f8a636baa4fc847b0`, `2660c04bc0ca4b708b5fe8983ce515c1` |
| Source ownership, file-backed images, filesystem/guest boundary | `b81d7690404b4b6186c8ccd3021c0fd0`, `5105d0105ca94701997e6c0f7f8645cc` |
| Nexys4 DDR, SD and provider independence | `e13863a71e8b4192ac49b73698efe0c0`, `c07ad9fa8b15475fa4c29696f4e64489` |
| Direct GPIO USB, reuse and preservation of complete v1 scope | `5f8a718369014ce8a261c1bf0af23b36`, `6d222c2df5d74d08823d8b041e7a29de` |

Codex inspected repository and available upstream sources but did not independently reopen the attached original USB archive; ChatGPT reopened and verified its member hashes and relevant clauses. Git metadata was unavailable in some Codex review snapshots; ChatGPT checked canonical laptop status. Historical reported evidence, current existing lab results, intended design candidates and open choices are explicitly distinct. Prior read-only JTAG readiness scan verified XC6SLX150 IDCODE 0x3401d093 (chain position 0, IR 6 bits; xc3sprog cable firmware 18) after a cable firmware re-enumeration timeout and subsequent successful scan. No bitstream/flash write occurred. This confirms access at that time, not USB qualification or permanent availability. No USB implementation evidence produced by this planning discussion.
