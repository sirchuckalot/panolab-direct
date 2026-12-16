# G2 USB Console

**Initiative:** `g2-usb-console`  
**State:** Planning / Draft R6 — architecture selection closed; one CPU-less USB controller with compile-time microprogram profiles and independent image service; not an approved execution directive  
**Discussion baseline:** December 14–15, 2026; canonical platform baseline `ecab23698804db33457661d9e05d3518df672e80`

## 1. How to use this record

This is the sanitized, decision-complete record of the owner discussion and reciprocal ChatGPT/Codex reviews. It preserves the decisions, motivations, technical alternatives, trade-offs, changes of mind, supporting evidence and remaining questions. A new conversation must be able to continue planning from this file and [PROGRESS.md](PROGRESS.md) without the original chat or job reports. The original technical specifications remain traceable inputs. The owner's 2026-12-15 direction restores the compact microcoded host and fixes the raw-block boundary. The architecture is owner-selected; R6 reconciles remaining historical prescriptions. Exact publication, approval and execution direction remain required. The R5 hybrid study is historical, not an alternate path. No silent amendments or changes to other initiatives.

**Resume:** `Select G2 USB Console in planning mode. Continue discovery using PLAN.md and PROGRESS.md.`

The owner authorized creating and updating this planning initiative and preserving the discussion, not implementation. No approved execution plan exists. Do not write RTL, microcode, firmware, create implementation directories, change runtime infrastructure, load bitstreams, write flash or media, install dependencies, or make purchases on the basis of this draft. Follow [engineering policy](../../../AGENTS.md) and [roadmap](../README.md) for approval and execution. Later owner directions supersede earlier proposals within their stated scope; proposed technical details remain open until reviewed at an exact published revision.

## 2. Settled direction and deliverables

Build a useful, standalone peripheral console on the existing Pano Logic G2 Rev B as the first reference application for reusable peripheral technologies. **G2 USB Console** is the accepted name; use the short stable ID `g2-usb-console` for the initiative and eventual project. It is not a serial console, disk-only utility, USB gadget controller, or a native-only application.

The owner explicitly wants native USB **and actual Virtual I/O in the same first application**, not virtual stubs alone or an optional future project. Keyboard, mouse, joypads and storage all matter. The application should show useful real interaction, device/media information and image access, with the ability to compare physical and virtual behavior. It is not another disposable traffic generator, a whole historical computer port or a new general-purpose OS.

One initiative owns two separately assessable deliverables:

1. **G2 USB Console:** complete G2 application demonstrating native and host-backed virtual peripherals on physical hardware and equivalent simulated scenarios. Native operation should not depend on a connected PanoLab host. The virtual path is an additional useful capability, including for boards lacking particular physical peripherals.
2. **Portable USB host:** independently reusable, buildable, testable and packageable CPU-less microcoded host with shared streaming RTL transaction engine and replaceable physical adapter. The native profile exposes sanitized KEYBOARD_0, MOUSE_0, JOYPAD_0/1 and raw BLOCK_0 via fixed application-side adapters. One shared bounded command/data/result port also allows a future externally directed microprogram using the identical USB hardware and instruction format; full software-stack integration is not a current deliverable. No partition, filesystem, image, guest-machine, PMC or Console knowledge, processor or DDR2. The authorized consumer supplies physical block address and read/write operation.

The same effort develops independently useful peripheral and storage/image services outside USB. Physical storage transport independence is required now. USB exposes raw physical sectors to its authorized consumer. The Console initially chooses a named image; that application choice does not restrict USB to files. No implicit raw pass-through while an image is mounted. SD/microSD, other physical block providers, direct-GPIO USB, existing MCU/Linux USB stacks and virtual providers must be architecturally accommodatable without becoming first-G2 hardware deliverables. Portability is a design and verification requirement now; actual operation on other physical hardware requires separate evidence.

R6 selects one CPU-less implementation: shared streaming RTL transaction engine, compact cooperative microsequencer and board-specific PHY adaptation; then a separate CPU-less read-only image adapter. Do not reopen hybrid, CPU, MCU, RTOS or conventional host-stack selection. Microcode implements bounded procedures, not a general-purpose ISA. M1 unchanged. Native sanitized semantics, generic command/data/result aperture, logical-transaction and packet-byte boundaries preserve portability. Owner selects compile-time ROM-content substitution only: for a fixed physical adapter and resource configuration, the same USB Python/RTL, elaborated architecture, physical ports, microinstruction encoding and control-store depth serve both profiles. No runtime switching, processor addition/removal, profile-specific RTL or CPU attachment inside USB. The selected common instruction width is 18 bits, with an initial 2,048-word store and 11-bit PC; §4.3 fixes the disjoint branch/common/adapter-extension namespace. Complete opcode semantics, exact occupancy, timing and resource fit require qualification. Freeze the complete encoding and qualified capacity at the implementation gate; no width alternatives absent a demonstrated blocker and owner change control.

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

The selected console should give visible meaningful interaction: keyboard text/events/modifiers, mouse movement/buttons/navigation, independent joypad directions/buttons/axes where supported, media identification and configured image/sector access. Directory/file inspection may be useful, but the owner later explicitly preferred starting with a configured filename rather than an initial OSD selector. That choice does not reject future directory inspection; Draft R6 §9.1 limits the application to fixed-path image access and a small CPU-less hardware text dashboard/sector browser. A guest-equivalent block consumer is sufficient. Local and host-visible presentation derive from coherent semantic state, not a mandatory shared character framebuffer. Native USB and virtual services are coequal first-application capabilities.

### 3.4 Why one initiative and the short name

Initial alternatives: put everything in Virtual I/O Exploration; repurpose G2 Application Exploration; split a new USB host initiative and application initiative; or create one application-led initiative. The owner rejected overlapping planning authorities and premature generalization. Codex agreed that separate host/app approvals and checkpoints could create competing requirements before the first consumer establishes what is needed. One initiative owns the whole application and independently reusable components. Keep G2 Application Exploration R2 research, recording only the selection handoff in its progress and roadmap. Keep Virtual I/O Exploration R2 and its row unchanged as general research; actual needed native and virtual paths are developed here and proven findings can inform broader exploration later. Keep LiteX Upstream Adoption, KV260/x86 and other initiatives independent. No global active-plan pointer.

Naming evolution: Disk Console overemphasized storage; Peripheral Workbench sounded like a test fixture; USB Host obscured the application; G2 Native USB Peripheral Console was overlong and could imply virtual operation secondary. The owner specifically challenged sentence-like directory names and agreed on **G2 USB Console**. `g2-usb` is shorter but ambiguous between board adapter, USB component and application. `g2-usb-console` has 14 characters/two hyphens and distinguishes them. Common engineering practice is a short stable identifier with descriptive document titles, not a universal naming-length rule. Existing `anchor`, `rescue`, `pmc`, `pmc_loopback` and upstream names illustrate that. Use the same ID in `specs/plans/` and eventual `projects/`; no renaming unrelated source.

### 3.5 The owner's successive architectural refinements

The owner made portability explicit: a developer should be able to select a board and appropriate low-level peripheral implementations in Python, then present the same useful legacy-facing semantics. Another compatible ULPI board can reuse the host and microprogram through board binding. Pre-existing other board hardware may provide equivalent sanitized services; no such implementation here. R5's hybrid comparison is superseded by the owner's R6 CPU-less decision. Retain common USB procedures and logical transaction engine across physical adapters; select speed/topology-specific paths only when necessary. Common microprogram belongs outside BSP. Board-specific physical binding and service-provider selection are different decisions.

The owner also clarified storage: the retro guest does not need USB (pre-USB DOS/early PCs are the intent). Supply a disk-image filename/path, not the physical USB drive. Initially use a configured path; later OSD listing/selection supplies the same mount request. This preserves the raw USB BLOCK_0 interface underneath an independent filesystem/image layer. The owner then challenged USB-centric storage because many boards have SD but not USB storage, citing Nexys4 DDR. Both USB and SD must converge before filesystem processing. Finally the owner stressed direct D+/D- GPIO USB on boards without ports. That is another possible input provider, not a universal ULPI electrical substitution. The resulting architecture is described in §§4–8; these are not separate initiatives.

## 4. Authority and explicit historical reconciliation

Read [AGENTS](../../../AGENTS.md), [Source and Project Architecture](../../PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md), [Application Architecture](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt), [Virtual I/O FINAL](../../PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt), applicable PMC/Host Interface/BSP specifications and actual upstream protocol/electrical specifications. VIO FINAL §§4,6–8,19,21–25 and related communication rules support independent, optional physical/virtual/mixed peripherals, application-owned translation/arbitration and compatible behavior via adapters. It explicitly does not mandate a universal peripheral bus/class/registration system or emulation of USB/PS2 where direct input suffices. Existing management/application transport separation and physical Ethernet ownership remain relevant.

The owner-supplied `pano-g2-microcoded-usb-host-development.zip` is a ChatGPT Project attachment, not a committed repository file. Member prefix: `pano-g2-microcoded-usb-host-development/specs/`. ChatGPT reopened it on December 15 and independently verified exact hashes:

| Member | SHA-256 | Authority |
| --- | --- | --- |
| `PROJECT_CONSTRAINTS_v1_4.txt` | `66fe2a17574cbe3843a04630462c5207d49ee204790ab7be8a60dae472d5aaf7` | Historical parent constraints, supersedes v1.3; retained except explicit R6 proposed dispositions. |
| `USB_HOST_IMPLEMENTATION_ARCHITECTURE_DRAFT_0_4.txt` | `4b6cd094a21cb4873443d3e2dac27a6ab7371077b1a2e4fd48f169fb63b5e710` | Reviewed implementation draft, subordinate to parent; reconcile with final microarchitecture. |
| `USB_HOST_MICROARCHITECTURE_v1_0_FINAL.txt` | `ee0a6c7fb1461355c3a5d45293d1e243dcddf8715e9515f0d89e77fd8da7ea1e` | Historical final architecture; §0.2 gives parent and applicable protocol/electrical standards precedence. Owner reopened design assumptions; see explicit R6 dispositions. |

ChatGPT's direct targeted clause inspection included parent §§4, 7, 16–22, 33 and microarchitecture §§0.1–0.4, 17 and 18.2–18.3 (not a claim to have audited every subsection), plus the v0.4 reviewed-draft header and §17 open items. Other clause summaries also draw on prior discussion/source review. The earlier R1 audit could match the microarchitecture hash against VIO R2 but could not independently authenticate archive bytes. That historical limitation was resolved in R2 and reconfirmed in R4. Architecture finality is not implementation acceptance. v1.0 §§0,17–18 explicitly defer RTL, instruction encoding, microprogram, assembler, ROM, testbenches, resource/timing measurements and hardware bring-up. Earlier exploratory models are not alternate authority. Reconcile original files and exact accessibility/provenance before proposing execution. Do not duplicate the entire specification or silently reconstruct exact requirements from memory. The original ZIP is now accessible through the laboratory artifact framework: artifact ID `6d543a6bc16760ea25f737dd336ea842445a43c6f414a791af505bcff353aad5`, size 233008, SHA-256 `72a717c8a68d1da62df32748c28d4475d27d7984d4960a6200f047aaede01da0`. ChatGPT independently rehashed the original attachment and the laboratory copy; Codex independently verified all three member hashes and read the original specifications in review `8382c29eaa844d46af248f463f96ee3e`. This resolves the former archive-access limitation for both agents; retain the source artifact and its provenance. Revalidate access when needed. Archive access is not approval or physical evidence. [Anchor directive](../../PANOLAB_ANCHOR_PRODUCT_FINALIZATION_DIRECTIVE.txt) mentions a microcoded host but does not identify these archive members; don't expand another product or reinterpret its scope.

### 4.1 Current foundation and explicit R6 supersession

Owner direction 2026-12-15 restores the specialized microcoded host and independent image translation. Codex convergence reviews `da99f2920bca436a91f37c23f6c16bf0` and `6b940ea93fbe4e84a3e2a0ce28efe8c9`, and boundary review `3118c58d67f5437e97366a59c70018ef` support this direction. The owner's explicit decision supersedes R5: no CPU, MCU, RTOS, conventional host software stack or hybrid implementation and no renewed comparison. Reopened parent §§19.3–19.5 explicitly state one outstanding raw sector request and USB sees sectors, not files. §25 sets resource review targets, not guaranteed results. FINAL §17.1 freezes one cooperative sequencer, shared datapath, bounded command/results, hardware ACK/timing, microcode HID/BOT, raw blocks and safe recovery. Current [documentation consolidation R7](../documentation-cleanup/PLAN.md#architecture-foundation) DOCS-03/08/09/10/13/22 and [PMC contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) govern composition. Unchanged CPU-less PMC, optional designated 32-bit Wishbone and native 32-bit L2, independent application reset. Native LiteX/Migen and ISE workflow.

| Historical input | R6 disposition |
| --- | --- |
| Parent §§1–7; FINAL §§1,7–8 | Retain HS upstream, FS/LS splits, actual Single-TT mode, four ports, PING/NYET, no mandatory composite/nested hub. |
| Parent §§8–11,28; FINAL §§2–5,9–10,13,17–18 | Restore one bounded cooperative microprogram and shared streaming RTL packet/transaction engine. Control store and encoding remain implementation tasks; no general CPU or second stack. |
| Parent §§12–22; FINAL §§6–12,15–16 | Preserve timing, lifecycle, normalized input and raw BLOCK_0 READ/WRITE, V01–V24 and microcode ownership. No partition/FAT/file/image/guest interpretation in USB. |
| Parent §§23–24,27 M1,33; D-009/D-010 | Unchanged register-only M1, existing PMC/BSP, no mandatory UART, actual clock/reset/ULPI qualification, no flash. Bounded production-kernel feasibility proof after M1 before advancing M2. |
| Parent §§25–26 | Complete raw USB host ≤2500 LUT/≤6 BRAM18 review target, zero soft CPUs and DDR2; no silent budget/behavior change. Independent image service accounted separately. |
| R4/R5 studies | Historical only; retired execution options. No MCU-facing ABI, HCD, CPU firmware RAM, TinyUSB, RTOS, CPU-based filesystem or hybrid in this initiative. |
| Historical 8-bit app Ethernet | Effective native PMC interfaces 32-bit; physical ULPI remains 8-bit. |

### 4.2 Component boundaries

**BSP / physical adapter.** BSP owns board pins, clocks, reference/reset/power and constraints. External USB3300 and USB2514 outside FPGA. ULPI adapter owns registers, DIR/NXT/STP/turnaround, RXCMD, TXCMD PID conversion, line/mode/termination, reset/chirp. Common packet controller sees complete PID bytes and narrow UTMI-like internal seam: tx_data/valid/ready, rx_data/active/valid/error (unthrottled RX), packet boundaries, line state/speed/mode, reset request/completion, connection/fault. Distinguish PHY acceptance from wire outcome; qualify pipeline/idle/timing. No class policy in physical adaptation.

**One shared RTL transaction engine.** One streaming transmit/receive datapath, CRC5/16, full PID validation, tokens, SOF/timebase, guarded immediate ACK, duplicate/toggle and acceptance/byte commit, direct/split transactions, PING/NYET, retries, hardware deadlines, eligibility/TT occupancy/reservations, buffer ownership and completion. No microcode bit-banging or separate packet engine per device. RTL owns timing-critical handshakes and context transitions, not duplicate procedure policy.

**One cooperative microsequencer.** Bounded USB-specific operations execute enumeration, hub management, descriptors, HID polling/profiles, BOT/SCSI raw-sector commands, recovery and cooperative selection of eligible work in the native microprogram. In a future externally directed microprogram, device/class policy resides in an existing application CPU's software; the same sequencer and RTL execute its admitted operations. No second sequencer, dual owner or native procedure duplication. Build-time ROM initialization selects the sole program; no live swap. The complete native program is the deliverable; only a small externally commanded proof microprogram is required now, not a second host or TinyUSB HCD. No general CPU, MCU, RTOS, conventional stack, unrestricted register-file/ISA, compiler runtime, task stacks or HCD. No filesystem or application policy. Common request/result semantics between sequencer and engine across physical adapters, speed/topology-specific paths only as necessary. Persist device/endpoint contexts and saved continuations; serial wire occupancy does not imply serial completion.

**Native public boundary — USB ends here.** KEYBOARD_0, MOUSE_0, JOYPAD_0/1 and BLOCK_0. Native typed adapters outside the controller preserve these service contracts; a neutral physical command/data/result port carries profile-specific operation meanings. CPU-specific bus/MMIO and any future HCD are application-owned, never additional controller hardware. No application-visible generic USB endpoint API in the native profile. Boot keyboard/mouse and documented joypad profiles, normalized key/button/axis/relative motion, availability/lifecycle, bounded delivery and error. Reject unsupported profiles safely. Logical role assignment is deterministic independent of enumeration order (e.g. documented physical-port order); clear held keys/buttons/axes and stale motion on disconnection; no persistent binding database. Authorized storage consumer chooses physical LBA and operation. USB provides one active LUN0 BOT medium, reported 512-byte logical sectors, readiness/capacity/write protection when determinable, validated READ/WRITE, completion/error and generation invalidation. Ambiguous multiple media safe unavailable. HS direct and FS through TT, no LS bulk; thumb drive and eligible HDD. USB sees sectors, not files: no partition, FAT, directory, filename, image, floppy/HDD identity or guest address interpretation. Raw consumer may bind directly. Application owns arbitration and optional independent image translation over same raw interface. Console, display, virtual providers and transport outside USB.

### 4.3 Controller, transaction contract and physical readiness

**G2USB-05 · Intended CPU-less USB architecture (unapproved).** Parent §§4–7,19–22,30; FINAL §§3–12,15–18. One cooperative microsequencer controls USB procedures, shared RTL executes packets and timing-critical transactions. The native application sees sanitized input/raw BLOCK_0; both compile-time microprogram profiles use one identical bounded command/data/result aperture. The future profile is a portability property, not a second deliverable. Common byte seam isolates ULPI. Illustrated four-port assignments are examples, not fixed logical bindings. No filesystem or general-purpose CPU.

```mermaid
flowchart TB
    APP["Native application adapters<br/>Keyboard · Mouse · Joypads · Raw sectors"]
    EXT["Future application-owned HCD<br/>Not implemented in this initiative"]
    subgraph USB["Reusable CPU-less USB host"]
        IO["One neutral command / data / result port<br/>Same ports in both profiles"]
        M["One microsequencer<br/>Native or external ROM contents<br/>Selected at build time"]
        T["Shared RTL transaction engine<br/>Timing · splits · toggle · retry"]
        P["One streaming packet engine<br/>CRC · PID · guarded ACK"]
        B["Bounded contexts and buffers"]
        A["ULPI link / port adapter"]
        IO <--> M
        M <-->|Logical operations / qualified results| T
        T <--> P
        T <--> B
        P <-->|Packet bytes and port control| A
    end
    APP <-->|Native ROM| IO
    EXT -.->|Future bridge ROM · exclusive| IO
    A <-->|8-bit ULPI · 60 MHz| PHY["External USB3300"]
    PHY <-->|HS USB| HUB["External USB2514 · Single TT"]
    HUB --> P1["Port 1 · e.g. keyboard"]
    HUB --> P2["Port 2 · e.g. mouse or joypad"]
    HUB --> P3["Port 3 · e.g. joypad"]
    HUB --> P4["Port 4 · e.g. thumb drive"]
```

**Initial allocation, not verified fit.** One 2,048 × 18-bit control ROM (4.5 KiB raw instruction capacity, including parity lanes; two physical BRAM18 blocks in parallel 2048 × 9 organization), 11-bit word-addressed PC, bounded explicitly encoded extension words and ≤3 KiB logical working data. Width selected; initial depth is not a guarantee of complete native fit or an arbitrary acceptance ceiling. Count all instructions, extensions, literals, tables and padding; account separately for working-data constants; no implicit second ROM. Two generic 512-byte banks (native sector retention and packet scratch), five generic 64-byte mailboxes (native hub/four HID; at most three HID with storage), descriptor carry, BOT CBW/CSW, device/pipe/split contexts and normalized state. Seven active pipes: serialized EP0 with persistent per-device configuration/address-zero ownership, hub interrupt, up to three HID IN with storage, two MSC bulk directions. Admit simultaneous keyboard, mouse and two supported joypads without storage using five bounded mailboxes (320 B total; fourth HID slot unused with storage) and seven-pipe budget. This additional 64 B stays within ≤3 KiB logical data and original physical USB review targets; actual packing and TT/periodic admission still require proof. No overcommit. Retain address, direction, speed, MPS, interval, generation, TT route, toggle, phase, deadlines and continuation as needed. Reuse scratch only with ownership. One asynchronous plus up to three periodic outstanding splits is starting bound subject to actual admission and timing. Preserve mandatory A–E and actual-device acceptance; no silent shrink. No arbitrary DMA, caller pointers, unrestricted memory or generic endpoint API in the native profile. Account actual RAM packing, ports, CDC, neutral aperture and completions. A 100-byte EP0 data stage may use an available reserved bank, or a future application may aggregate packet-sized owned results; do not assume an extra aggregate buffer while a native sector is retained. Reject/defer before admission rather than alias or silently truncate; native parser releases scratch before reuse. The fixed capacity is not universal USB support.

**Internal procedural contract.** Bounded specialized SETUP/IN/OUT select admitted pipe, buffer, length and phase; wait/yield/branch on typed results, bounded call/return and saved continuation, field/match/advance/count/deadline, shared byte address/data and checked multibyte arithmetic. Within the selected 18-bit format and disjoint namespace below, define only the operations actually required by native procedures and the bridge witness; record occupied ROM words, literal/extension overhead and dispatch latency. Stream bounded configuration/report descriptors (initial 1024 B each, check lengths/remaining bounds and retain only fields/carry). Boot keyboard/mouse and documented joypad profiles, no arbitrary HID interpreter or mandatory composite/nested hub/isochronous. Reject unsupported speed/MPS/profile/descriptor or impossible schedule before admission. Hardware owns byte movement and immediate ACK, SOF/timebase and deadlines independently of procedure waits. Yield between packets/pending completions. No separate CPU-specific endpoint-submit register file; generic commands in the external profile use the same bounded port. Generic sequencer primitives include command receive/disposition, indexed context and bounded byte access, payload ownership, root/endpoint configuration/status, SETUP/IN/OUT, checked arithmetic, conditional branch, continuation/yield, typed result publication, cancel and retirement. Assemble both witness programs with the same selected 18-bit format and initial 2048-word capacity, including all extensions/constants; freeze the complete encoding and qualified capacity at M2 entry. No profile-dependent decode or elaboration; only initialized ROM words differ.

**Selected common microinstruction encoding — architecture cutoff.** The primary control word is 18 bits for every profile and adapter; retain one decoder and microsequencer. The following disjoint prefix partition is selected (the complete individual opcode/condition/extension semantics are implementation artifacts, not yet allocated):

| Prefix (most significant bits) | Remaining bits | Meaning |
| --- | --- | --- |
| `0000` | condition [13:11] (3), absolute target [10:0] (11) | Common conditional/unconditional branch; full initial 2048-word address range without alignment padding. |
| `00010` through `11110` | operand [12:0] (13) | 29 available common opcode slots. Interpret operands by operation, e.g. 5-bit field/8-bit immediate or 3-bit buffer/10-bit length with previously selected context. Slot availability creates no requirement to implement all operations. |
| `11111` | suboperation [12:8] (5), argument [7:0] (8) | Reserved physical-adapter extension family. The common decoder always dispatches the same generic bounded adapter command. Suboperation bit 4 selects portable service (0–15) or adapter-private service (16–31). Only private suboperation/argument meanings may differ by adapter. |

Unused encodings are illegal; capability-unsupported requests reject before execution. Keep common opcode, predicate, context, timing and result meanings invariant. Define a bounded generic extension-word convention in the common decoder if needed; larger adapter operands can reference existing selected context/parameter state, not new adapter-dependent fetch/decode logic or a general-purpose ISA. Common packet generation, CRC, wire scheduling, retry, split/handshake timing, ownership and procedure semantics do not migrate into the adapter escape. Store setup literals/parameters in bounded existing storage where advantageous, with explicit accounting. No per-byte instruction or microcode bit-banging.

**Physical-adapter extension boundary — portable leaf routines.** Within the existing 18-bit escape word `11111 + subop5 + arg8`, use suboperation bit 4 as a namespace discriminator: 0 = portable adapter service (suboperations 0–15); 1 = adapter-private service (16–31). The lower four bits select a service in that namespace. All slots are initially unallocated/illegal until a demonstrated requirement defines them. A portable service, if allocated, has invariant argument, result, capability and failure semantics across adapters; private numeric assignments and argument interpretation are owned only by the selected qualified adapter and its private microcode leaf. No common instruction, predicate, or portable service may be reinterpreted by an adapter. The common decoder forwards the five-bit service and eight-bit argument unchanged using the single existing bounded command/result handshake; no second decoder in the sequencer, extra register bank, or mandatory dispatch table. Use arg8 for small selectors/flags/immediates and existing selected context or bounded common extension convention for larger values. Do not introduce an adapter-dependent extension-word parser.

Prefer physical initialization, readiness, status, reset/recovery and line control within the adapter RTL or existing common port-control interface; portable procedure names are not a requirement to allocate matching escape opcodes. Where a microprogram genuinely needs a physical-specific step, call stable symbolic leaf entry points (e.g. adapter_init or adapter_recover) with a documented bounded input/result and clobber contract. Resolve at assembly/link time to the selected adapter fragment, using the existing common CALL/RET and continuation machinery; only private leaves may emit private escape instructions. A leaf can use the common port interface or allocated portable service, or complete without an extra operation if its required postcondition is already demonstrably satisfied. Never substitute a blind success/no-op for a mandatory physical operation. Keep enumeration, hub, HID, BOT/SCSI and external bridge procedures in shared source; both ROM profiles select the same adapter leaf fragment, with shared source/labels and relocation permitted. No runtime indirect dispatch, separate control store, duplicate host logic or per-transaction escape. Keep immutable normalized elaboration capabilities distinct from observed link speed, attachment and topology; select common speed/topology procedures only for real capability differences. HS/TT/split/PING/scheduling and transaction integrity remain common controller responsibilities, never adapter-private services.

One common capability-qualified command/result handshake (valid/ready, suboperation, argument, existing context/parameters; response valid/ready, bounded result/status); deterministic admission/rejection, bounded completion/timeout, reset cancellation and stale-response fencing. No extension may block an admitted SOF/split/periodic obligation, expose arbitrary raw signalling, bypass ownership or reinterpret common fields. For a fixed adapter/resource configuration, native/bridge differ only in ROM initialization. A future qualified direct D+/D− soft PHY replaces the physical adapter and its private fragment where necessary; the common RTL/ISA and applicable common microprogram source remain unchanged. No second PHY implementation or direct HS promise. If a future capability genuinely cannot fit this contract, it is separate change control, not an implied guarantee.

**Common aperture and admission invariant.** One neutral application-side clocked command/data/result fabric, fixed for both profiles. No CPU-specific MMIO or bus master, duplicate payload FIFO, or dual scheduler. Promptly consume ordinary command into reserved context or explicitly reject/defer with bounded disposition; never hold the command latch waiting on wire completion. Reserve terminal result and payload storage before acceptance; retain per-context terminal status/pending indication and explicit acknowledgment before reuse. Independent bounded control/status path for rejection, cancel, retirement and sticky detach/reset/generation/coherent port/frame visibility must progress even with all ordinary results retained. Define acknowledged stable-record CDC and explicit bank ownership across clocks; asynchronous ready/valid alone is insufficient. No implicit reuse on application stalls. Saturation must not starve SOF, mandatory already-issued split completion/recovery or admitted periodic opportunities; microprogram yields and services urgent work with proven worst-case arbitration, and hardware owns wire deadlines. External periodic work must be preposted; no guarantee for work the CPU has not supplied. Every admitted operation has reserved resources for completion, recovery, reporting and retirement independent of application consumption. A future HCD must aggregate packets into the submitted transfer's actual length/short/ZLP result, own caller-buffer revocation on abort, suppress stale completion and adapt actual TT mode/capability; this is not an HCD implementation or full TinyUSB compatibility claim. Native admitted workloads are lossless; under excessive consumer delay, explicitly signal overflow, resynchronize absolute state and bound accumulated relative deltas with loss indication; never replay stale motion or pretend lost motion was recovered.

**Wire correctness/scheduling.** One on-wire transaction, not one pending split. 60 MHz returned ULPI = 7,500 nominal clocks/125 us HS microframe. Separate physical wire occupancy from downstream Single-TT occupancy and pending completion. Reserve SOF, hub and periodic opportunities, bounded nonperiodic fairness; use actual speed, MPS, interval, worst-case stuffed packet duration, turnaround, TT think time, legal START/COMPLETE windows and retry opportunities. Three simultaneous 1 ms input profiles under storage/competing EP0 in model; actual descriptor workloads physically. Also admit and qualify keyboard, mouse and two supported joypads with continuing hub service and no storage. No guessed fixed schedule or global one-pending-TT simplification. Hardware eligibility/deadline state; one cooperative microprogram selects eligible procedures, no duplicate scheduler. Distinct bulk/control vs interrupt split handshake rules under USB 2.0 Chapters 8/11: bulk/control SSPLIT ACK confirms TT acceptance only, CSPLIT NYET pending, TT owns downstream handshakes; validated new IN or successful OUT disposition commits applicable count/toggle once. Duplicates ACK as appropriate without republishing. Retain context/buffer through split and cancel, drain or bounded TT clear/reset/re-enumerate before reuse if uncertain. Root reset/chirp link FSM; hub control/status/power/reset and actual Single-TT alt0 selection/confirmation in microcode. HS OUT ACK/NYET acceptance and PING per spec. EP0 SETUP 8 B DATA0, initial DATA1, status DATA1 ZLP opposite direction (no-data IN); SET_ADDRESS after successful status/recovery. Clear halt resets host toggle only after successful device clear. Distinct success/NAK/NYET/STALL/timeout/protocol/CRC/overflow/disconnect/cancel/clock loss, no uncertain write replay. Reserve storage and completion before acceptance. Unthrottled RX, fence bank ownership. Generation invalidation on reset/detach/address reuse; system watchdog isolates stopped ULPI, safe quiescence/reinit. PMC never waits for USB/consumer. M1 exclusive diagnostic master; operational microsequencer sole procedure owner.

**Raw block integrity.** Parent §19: one outstanding request, one 512-byte sector initially. BOT 31 B CBW, 13 B CSW; validate signature, tag, direction, length, residue, status, actual bytes and phase. Failed DATA cannot become success via status. GET_MAX_LUN where required, LUN0 only; INQUIRY, TEST UNIT READY, READ CAPACITY, REQUEST SENSE, READ/WRITE(10), reset recovery and clear halt. Unsupported geometry/capacity/transport reject. Immutable fully staged write retained until disposition; reads staged unpublished until complete validated transport including successful CSW. No duplicate overwrite, early sector success, automatic replay of uncertain command, stale result or retargeting. Ownership until consumption/retirement; §6 defines raw handshake and external consumer lease, not FAT-aware controller.

**Portability.** Preserve sanitized service, common microcode procedures and logical transaction engine. ULPI initialization and signaling private to adapter; common packet-byte seam internal, not universal external bus. Other ULPI boards bind actual clocks/pins/power/topology. Future direct D+/D− FS/LS adapter replaces physical signaling and selects root FS frames/LS keepalive, PRE where supported/applicable; bypass absent HS/TT/PING paths. Reuse applicable HID/BOT/enumeration procedures. No direct HS promise or second physical implementation. Pinned LiteX usb2_phy/fs.py has NRZI/stuffing/EOP and recovery; phy.py device pullup, host electrical/pulldown/VBUS/protection/timing require qualification. §7.2 preserves source evidence.

**Archived implementation evidence, not new qualification.** Original ZIP `docs/IMPLEMENTATION_STATUS.md`, `docs/MILESTONE1_FIRST_HARDWARE_BRINGUP_PLAN.md`, `docs/USB_SUBSYSTEM_INTEGRATION.md` and `docs/G2_BOARD_REFERENCE_RTL_ONLY.md` identify a reusable register-only Verilog slice (`rtl/usb_subsystem.v`, `rtl/ulpi_link.v`, `rtl/ulpi_reg_access.v`) with direct tests and generic synthesis evidence. The latest recorded Stage A CI run 42965977127 on source commit `9c5b333dde0432f6fe1c08ab91aeaff1c1cc68c9` passed the narrow receive-style DIR+NXT false-success rejection and board-shell clock/reset simulations. The DIR=1/NXT=0 RX CMD ambiguity is unresolved; demonstrate discriminating evidence before accepting register completion. No tests were rerun in this planning pass. The old shell accepts an already valid 24 MHz reference and lock, has no validated UCF or real reference generation, and held the hub reset during isolated smoke. Clock-activity indication is not a calibrated frequency measurement. Retain directly useful archived Verilog and direct benches; R4 removes a mandatory exclusive handwritten Verilog prescription. Use native LiteX/Migen or reviewed Verilog mechanisms as appropriate, preserving independent component source/elaboration/simulation and synthesizable release. Owner's 2026-12-15 instruction to build upon the PMC foundation changes the proposed physical diagnostic composition: reuse the existing G2 BSP and unchanged PMC from M1 rather than require a standalone all-Verilog board image and physical UART. Generated LiteX/Migen board/PMC composition may instantiate the independent Verilog USB core; inspect generated ISE constraints. This narrow proposed reconciliation of parent §§23,33/D-009 preserves the no-soft-CPU, register-only USB milestone and its acceptance tests. Physical UART remains optional independent diagnostic/recovery aid, not an admission requirement.

**PMC-first diagnostic composition (owner direction, 2026-12-15; proposed for R6 approval).** Reuse `boards/pano_g2_rev_b/bsp.py:attach_g2_management` and the existing G2 clock/GMII attachment; it already admits an optional bounded `app_bus/app_base/app_size` and keeps PMC unchanged. `shared/pmc/management.py` provides the designated window, finite bus timeout and quarantine; `projects/prp/uart_window.py` is an example of bounded native CSR admission, not a USB diagnostic driver. M1 needs only an application-local CSR adapter to the standalone USB RTL: expose clock/reset observations, qualified command admission/completion/error, PHY ID/Scratch result and counters, using generated CSR metadata and existing host tooling. No soft CPU or UARTCrossover required for this register-only image. M1 diagnostic commands exclusively own the register engine in test mode; subsequent operational microsequencer is sole procedure submitter and exposes bounded observations; shared RTL is sole wire executor. No competing diagnostic command master or mandatory runtime mode switch. If retained, test-mode entry must quiesce and invalidate old work. Keep PMC/sys clock and reset independent of PHY CLKOUT and USB reset; cross commands/results through reviewed CDC with bounded local acknowledgment, no bus transaction held open awaiting ULPI, stale completion rejection and safe timeout/recovery. A host-visible result is evidence only if it derives from qualified physical ULPI completion, not UDP delivery or a write echo. Verify that PMC stays available during absent/stalled USB clock and reset. Use native FreqMeter where suitable (actual period+1 reference cycles, qualify independent reference and CDC constraints); report actual measured 24/60 MHz against a known reference, not a heartbeat. Keep USB packet/timing/control/context initially in returned 60 MHz domain, 7,500 nominal cycles per 125 us microframe. Cross complete logical requests, input reports and validated ownership/results to system domain, not each byte. Use reset-gated native CDC with safe recovery and finite app-local outcomes; no stopped clock stalls PMC. No PMC ABI or flash/ICAP change. Subsequent M2–M7 physical images continue to build on the same PMC/BSP; the portable USB block and direct tests remain independent of both. Historical standalone board-image and UART requirements are reconciled only for the diagnostic transport/top composition, not the original USB behavioral scope, except explicit R6 implementation-boundary reconciliation in §4.1. No execution authorized by this record.

| First-milestone prerequisite | Source-backed candidate / remaining evidence |
| --- | --- |
| Physical identity | Pinned LiteX-Boards Rev B selects xc6slx150-2-fgg484; actual board revision/package/pin mapping and electrical suitability still to establish. |
| ULPI data and control | Community Pano.ucf candidate DATA[7:0] A4,A6,B6,C6,D6,A8,B8,A7; NXT C5, DIR C7, STP A5. Root Pano.ucf entries are commented; active matching entries in archived panologic-g2-master/spinal/Pano.ucf corroborate the same community source, not independent electrical qualification. Verify bit order, ownership and bank voltage. |
| Reference and reset | Candidate W12 24 MHz reference shared by PHY and hub; C12 returned nominal 60 MHz; C9 PHY reset and W11 hub reset. Verify actual mapping, polarity, power and startup; measure frequency independently. |
| Clock source | Y13 clock depends on Ethernet PHY R11 reset (reported 25/125 MHz). Reconcile current BSP and pinned board target; establish actual startup and legal 24 MHz generation/forwarding before build. |
| Diagnostic path | Reuse unchanged PMC designated application CSR access over Etherbone as primary M1 transport; bounded application-local register-only adapter and generated register description. Historical parent §§23,33 micro-HDMI UART TX AB19/RX AA21 is optional fallback if useful; no need to establish its availability before beginning. |
| First qualified result | Only after approval and verified constraints: minimal volatile JTAG test, demonstrate independent clock frequency, safe PHY and hub reset/release sequencing, ULPI turnaround and ownership, repeated valid ID 00h–03h reads and Scratch 16h write/readback. Archived target: at least 20 complete ID quartets and three patterns in more than one hardware session; candidate project criterion, not vendor mandate. Capture ISE timing and physical logs; stop at register communication, no enumeration/CPU/FAT/application expansion. |

Cross-check board/electrical evidence as routine M1 engineering before board-specific constraints/load, and review archived RTL and source provenance during implementation; no additional theoretical discovery gate. The current pinned platform lacks USB resources and the current BSP has no USB binding. The candidate pins are not programming instructions. Additional ChatGPT source review of owner-provided panologic-g2-master.zip (SHA-256 6740a18b6efaf6e51ab71f76f54d3a6c30638134c70702c7a354939a783040bc) found active matching constraints in spinal/Pano.ucf (SHA-256 d73615fcebd6a4105c26d49772f94747d35a12cafa4ce1cd4264f85d9e635b00), a 125 MHz input DCM_CLKGEN ratio 24/125 in spinal/src/main/scala/pano/Pano.scala and README claims of a working historical bitstream. Same upstream project, not independent validation; its reset handling and clock generator are not adopted as-is. Original SMSC USB2514 Rev 1.98 (2007-11-19), p.22 MTT_ENABLE explicitly allows host-enforced Single-TT mode (https://studylib.net/doc/18139467/usb2514-usb-2.0-high-speed-4-port-hub-controller-data-sheet); Infineon KBA93279 (https://community.infineon.com/t5/Knowledge-Base-Articles/How-to-Check-Whether-a-USB-2-0-Hub-is-Multi-TT-or-Single-TT-KBA93279/ta-p/258747) documents descriptor/interface-mode verification. This supports a concrete M2 method, not the actual board's hub state.

## 5. Layered design (R6 candidate, not as-built)

**G2USB-01 · Whole-system intended design, unapproved.** Requirements: §§2,4,6,9 and current DOCS-03/10/13/22. Text equivalent: external workstation uses existing Ethernet/PMC bounded attachment to independent CPU-less application. Native and virtual input converge at role selection; raw native blocks pass to independent read-only FAT/image service; host file bypasses it. An authorized raw consumer may instead bind directly. Dashboard and independent local/remote presentation consume logical input/disk state. PMC is unchanged. BSP supplies board physical binding to both peers.

```mermaid
flowchart TB
    H["Workstation<br/>Native host tools + virtual providers"]
    E["External Ethernet PHY"]
    subgraph FPGA["G2 FPGA"]
        PMC["Unchanged CPU-less PMC"]
        subgraph APP["Independent Console application"]
            V["Designated app registers / buffers"]
            U["CPU-less USB host"]
            I["Input role selection"]
            F["Independent CPU-less FAT/image adapter"]
            D["Logical disk binding"]
            C["Dashboard / sector viewer"]
            R["Native video"]
            U -->|Native input| I
            V -->|Virtual input| I
            U <-->|Raw sectors| F
            F <--> D
            V <-->|Host image| D
            I --> C
            D <--> C
            C --> R
            C -->|State snapshot| V
        end
        B["G2 BSP · physical binding"]
        PMC <-->|32-bit Wishbone| V
        B --- PMC
        B --- U
    end
    H <-->|Ethernet| E
    E <--> PMC
    U <-->|8-bit ULPI| P["External USB3300 PHY"]
    P <-->|HS USB| HU["USB2514 · Four downstream ports"]
    R --> L["Local display"]
```

Arrows show service/data paths and requests/results, not Python imports. The application owns per-input source selection and disk mount binding. Elaboration selects available providers and omits unused hardware; application controls permitted runtime combinations. The shared USB RTL/microcode does not import the BSP, PMC, Console, FAT/image service or virtual transport. The G2 board adapter supplies physical wiring, clocks/reset and constraints; hub enumeration and USB policy remain in the shared host. Local video is outside USB.

Three distinct portability levels:

1. **Board binding:** reuse the ULPI host on suitable PHY hardware through a thin board-specific adaptation (pins, clocks/reset, power, actual topology, timing). Not an instant compatibility promise for every ULPI board.
2. **Physical adapter:** retain common USB microcode, logical transaction engine and sanitized services when changing physical signaling; select only necessary speed/topology-specific paths. No assumption of identical capabilities or direct HS.
3. **Peripheral provider:** substitute a different implementation entirely (SD, PS/2, direct GPIO USB, MCU/Linux host or virtual service). The same application-facing behavior can remain invariant even if underlying packet and electrical machinery differ.

Select providers per peripheral through existing LiteX Python elaboration and project manifest; capability checks should prevent impossible profiles. Unused virtual peripheral hardware SHALL be omitted under VIO FINAL (prefer elaboration-time omission); omit other unnecessary functionality under the governing application requirements. No compulsory universal bus, peripheral packet format, class hierarchy, registration framework or universal PHY ABI; the narrow internal packet-byte seam is defined in §4.2. Use existing standards and streams where sufficient. Define only needed semantics: direction, representation, unit/encoding, state, timing/order, delivery/backpressure, failure, reset, version and lifecycle. HID key state/events/modifiers, mouse relative deltas/buttons, player/buttons/axes, block availability/capacity/requests/completion/errors, display pixel/frame or text semantics as appropriate. Exact signal encoding and capability representation are implementation choices within the proposed §9.1 contracts.

### 5.1 Real virtual path and native coexistence

The owner explicitly corrected earlier drafts that deferred virtual support or treated it as simulation only. Draft R6 §9.1 retains per-input-role exclusivity (not automatic merging), exclusive disk binding and independent simultaneous display sinks as proposed defaults. First application must support real host-backed input, logical disk and display where applicable **on physical G2**, plus comparable simulated workloads. A useful native-only path works without PanoLab; virtual-only path requires no corresponding physical peripherals. Demonstrate mixed/coexisting operation (including explicit provider selection); define when inputs can merge or need ownership switching. Application owns arbitration and translation. Source change, disconnection, lost host link and reset must release held inputs and reject stale events. A mounted disk must not silently switch providers or have multiple unsynchronized writers. Native USB protocol proof cannot be replaced by host-side enumeration, a virtual mock or a remote USB class driver.

Respect the existing PMC and Host Interface architecture. The physical target instantiates the application and unchanged PMC as independent modules; neither is inside the other. Mandatory ordinary PMC management remains operational without application execution. VIO FINAL distinguishes management and application data paths sharing the physical Ethernet PHY/MAC hardware. Application Ethernet, if enabled, SHALL use the existing optional PMC native 32-bit application frame interface and separately supplied application MAC address distinct from the management MAC; omit that path when disabled. Preserve management responsiveness/availability under peripheral load; application tolerates congestion, loss and backpressure. No duplicate physical MAC, new mandatory transport or application semantics inside PMC. Evaluate existing generated CSR metadata, optional application stream/data services, OS input APIs and appropriate host endpoints. LiteScope is optional instrumentation, not the application data path. Define actual endpoint/version, authorization, bounded delivery/error and backpressure. Don't assume management throughput suits storage/video. §9 specifies the comparison scenarios and first designated Wishbone register/memory binding. Optional L2 only on evidence and change control.

**G2USB-06 · Intended virtual communication and management isolation (unapproved).** Requirements: VIO FINAL §§9–12,19,24–25, existing PMC contract and §§2,5.1 of this plan. Text equivalent: host management and optional application Ethernet traffic share the external PHY and one FPGA MAC; separate PMC paths terminate at designated CSRs or application-owned networking. Input arbitration, provider lifecycle and exclusive disk binding belong to the independent application. Draft R6 §9.1 selects bounded designated 32-bit application Wishbone registers and explicitly mapped memory first; the optional native 32-bit L2 frame path is shown for architectural context, not automatic fallback or a mandatory network stack.

```mermaid
flowchart TB
    subgraph HOST["Host computer"]
        MG["PanoLab Host Interface"]
        VP["Virtual peripheral services"]
        VP <-->|Designated management access where suitable| MG
    end

    subgraph BOARD["Physical G2 board"]
    PHY["External Ethernet PHY"]
    subgraph FPGA["Single Spartan-6 FPGA"]
        subgraph PMC["Unchanged PMC"]
            ETH["Shared physical MAC and arbitration"]
            M["Mandatory management path"]
            E["Optional 32-bit L2 frame interface<br/>Distinct application MAC"]
            ETH <--> M
            ETH <--> E
        end

        subgraph APP["Independent application"]
            C["Designated 32-bit Wishbone<br/>Registers and bounded memory"]
            D["Optional app-owned<br/>Frame adapter / protocol"]
            V["Virtual adapters<br/>Individually enabled"]
            A["Application arbitration<br/>Exclusive disk binding<br/>Provider lifecycle"]
            N["Native providers"]
            C <--> V
            D <--> V
            V <--> A
            N <--> A
        end

        M <-->|32-bit bounded Wishbone| C
        E -->|32-bit app_rx| D
        D -->|32-bit app_tx| E
    end

    PHY <--> ETH
    end
    MG <-->|Management traffic| PHY
    VP <-->|Optional application traffic| PHY
```

The two host arrows are logical traffic classes sharing one physical Ethernet connection, not independent cables or duplicate PHY/MAC instances. Disabled virtual providers contribute no input, disk access or display traffic and their unused hardware is omitted; disabled application Ethernet omits the optional frame path while mandatory ordinary PMC management remains operational. No application IP, DHCP or peripheral semantics are assumed to be provided by PMC. Enforce bounded designated access, congestion/backpressure, loss and reset behavior. Native and mixed paths remain application-owned.

### 5.2 Guest adapter, not USB-aware legacy software

Future pre-USB retro systems consume keyboard/mouse/joypad and logical-sector services through adapters to historical PS/2, XT/AT, serial mouse, gameport, keyboard matrix, IDE/ATA, floppy or other guest interfaces. The consuming project owns guest-specific translation; genuinely reusable adapters can later be shared. USB never emits historical machine-specific signals itself. Partial later Windows USB support is irrelevant to the intended boundary. No full ao486 or z486 system required to validate services.

MiSTer is a conceptual precedent, not a requirement to reproduce HPS bus semantics. Inspected [ao486 hps_io](https://github.com/MiSTer-devel/ao486_MiSTer/blob/3f9d5095426c75abe9d0a0b9609b0d45c1d148c8/sys/hps_io.sv#L128-L140) contains mounted-image metadata and sector requests; top-level ao486 uses hps_ext management as well. sd_ack alone is not our explicit completion/error contract. Raw MBR image files may use a VHD suffix; don't assume a suffix identifies a supported container. Inspect exact future core and firmware/image rights. Use guest-equivalent sector consumption in this application.

## 6. Storage independence and named image files

Public BLOCK_0 is raw physical-medium access, directly usable by an authorized consumer. Console chooses a named image, not whole-medium passthrough while mounted. Raw consumer, independent image adapter or application translator supplies physical LBAs. USB knows nothing about which is attached. USB, SD and other block providers converge below filesystem processing. Host virtual storage can bypass physical medium and filesystem by opening a file directly.

**G2USB-02 · Intended storage candidate, unapproved.** Requirements: §§2, 4.1 and 6; parent §19, VIO FINAL §§6–8,21–25. Text equivalent: USB BOT and future SD supply physical blocks to FAT/image service; host-backed logical image has an equivalent guest contract. The mounted image consumer never receives implicit whole-media access. Alternative authorized raw consumer may hold exclusive ownership; neither is part of USB.

```mermaid
flowchart TB
    A["Console or guest disk adapter"]
    R["Optional authorized raw consumer<br/>Not concurrent with mounted image"]
    L["Logical image disk<br/>One selected provider per mount"]
    F["Independent CPU-less FAT image adapter<br/>Runtime path and file-offset mapping"]
    P["Exclusive raw block binding<br/>Application-owned lease"]
    U["USB BLOCK_0<br/>Thumb drive or eligible HDD"]
    S["Future SD provider"]
    M["Non-USB raw FAT model for verification"]
    V["Virtual image provider"]
    H["Host-opened image file"]

    A <-->|Logical requests and results| L
    L <-->|Local binding| F
    L <-->|Remote binding| V
    F <-->|Physical sectors| P
    R <-->|Physical sectors| P
    P <--> U
    P -.- S
    P <--> M
    V <-->|File operations| H
```

Physical LBA addresses the whole medium. Logical image sector N is offset N × 512 within the file, not physical LBA N or a compile-time fixed physical address. The file may be fragmented. Guest sees only selected file contents, capacity, partition/guest filesystem if present and sector results. Initial flat fixed-size raw file, positive sector-aligned size and supported capacity; no compressed/dynamic container, arbitrary filesystems or implicit raw guest passthrough while mounted. Respect FAT profile/file-size limits and actual geometry; do not assume a large HDD implies unlimited image size. Configuration supplies filename/path, format, logical drive and access policy; illustrative `/DISKS/SYSTEM.IMG`. Resolve path and open at runtime. A later OSD can list and select a path using the same mount/eject operation; not necessary now. Do not bake sector offsets or content into Python to avoid filesystem processing. Use legally distributable test images rather than assume rights to BIOS/games/OS images.

**Raw block public contract (all physical providers).** One serialized request, one 512-byte sector, physical LBA and read/write chosen by requester. Presence/ready, block size/count, write protection where determinable, media identity/generation, bounded request-valid/ready with operation identity, data-valid/ready and stable backpressured stream/owned sector, qualified completion/result and explicit consumption/retirement. Exact widths follow native stream/Wishbone composition. No filesystem policy, file offset, guest geometry or application access policy inside USB. Reject unsupported geometry, range/overflow, stale generation/unavailable media. No indefinite bus wait. Admission is not success. Read data visible as valid sector only after complete validated transport including CSW. Fully stage immutable write until disposition; distinguish definite rejection/failure, success and uncertain possible write. Timeout or invalid CSW after possible acceptance is not proof nothing was written. No automatic uncertain-write replay, stale response or retargeting on reconnect. BOT success alone not power-loss durability. Physical provider owns live transfer, wire/sector RAM and protocol state, not mount ownership.

**Application-side ownership.** One exclusive raw consumer per medium generation; mounted image service holds lease throughout mount. No competing diagnostic reads/writes or implicit provider switch. Explicit unmount, revoke lease, retire work and reconcile uncertain writes before transfer. Removal/reset invalidates mappings, leases, outstanding publication; require remount. Bound buffer lifetime; HID/USB progress independent of external consumption. Reuse provider-owned bank/stream via explicit acquire/release for metadata/data where possible; no mandatory extra sector copy per layer, no USB-private buffer access. Other raw provider may use its own memory with identical semantics. Raw contract works absent image adapter.

**Independent CPU-less image service.** Console selects configured SFN /DISKS/SYSTEM.IMG. Separate bounded RTL/procedural state machine in shared/peripherals/disk_image owns MBR primary FAT32 partition, geometry, fragmented directories/files, FAT traversal, file length and logical-to-physical mapping, read-only mount, checked 32-bit/intermediate overflow arithmetic, finite traversal/cycle and extent-length validation, invalid cluster/early EOC and generation fences. 512-byte sectors, positive aligned length ≤4,294,966,784 B and actual geometry. No exFAT, arbitrary path selector/OSD, second filesystem, CPU or MCU. Reuse owned sector stream/bank with explicit lifetime; bounded metadata/traversal state, no mandatory extent table, unbounded cache or duplicate disk buffer. Independent logic consumes asynchronous raw requests/results; cannot call USB microcode or access private packet RAM/scheduler/address state. Test unchanged with non-USB raw FAT model and USB; host file bypass. Prior FatFs R0.14 probe returned ABA/FR_OK for corrupt 4→7→4 chain rather than ABC; historical integrity test evidence, not a selected library. No CPU fallback.

**Raw write and image policy distinct.** USB must implement raw WRITE(10), separately qualified on expressly authorized disposable unmounted medium and readback including unchanged neighbors. Raw write independent of initial read-only image service; USB knows no file mount. Caller/lease arbitration determines authorization; USB respects device write protection and validated transport. Writable images not in scope, require separate approval and synchronization/eject/durability semantics. M5 qualifies raw host without FAT or Console; M7c same image adapter against non-USB model and USB; M7d integrated.

**G2USB-03 · Illustrative lifecycle, not frozen state encoding.** Requirements: §6, parent §§19–21 and VIO FINAL error/lifecycle rules. Text equivalent: explicit path and provider binding validate a mount; only a current generation exposes sectors. Revoke the generation on invalidation entry, retire outstanding work, clear affected caches and handles, and require explicit remount. Recoverable errors need not invalidate the current mount.

```mermaid
stateDiagram-v2
    [*] --> Unmounted
    Unmounted --> Validating: Explicit mount and provider binding
    Validating --> Mounted: Valid image and current generation
    Validating --> Invalidating: Failure, reset, change or cancellation
    note left of Mounted
        Completion or recoverable error
        leaves the current mount active
    end note
    Mounted --> Invalidating: Eject, confirmed change, reset or invalidating failure
    Invalidating: Revoke generation on entry
    Invalidating --> Unmounted: Retire work, handles and caches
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

LS 1.5 Mb/s and FS 12 Mb/s may be possible with appropriate FPGA I/O/soft PHY or transceiver; HS 480 Mb/s does not follow from connecting two pins. USB needs correct voltage, impedance, slew rates, differential receiver sensitivity, independent single-ended sensing, speed-dependent J/K and SE0, sampling/clock recovery/timing/turnaround, pulldowns, series components, protected 5 V VBUS sourcing and overcurrent/ESD, I/O bank compatibility and qualification. Do not connect unqualified pins or claim compliance from a working demonstration. ULPI PHY delegates physical encoding/recovery to silicon; GPIO PHY has substantially different responsibilities. A future direct-pin host must qualify physical and root-port timing. Reuse common byte/packet/transaction RTL and applicable microprogram across adapters. Existing UKP HID-only outputs are useful precedent, not complete G2 host. No fake hub, equivalent HS/hub/storage capabilities or GPIO implementation in v1. An FPGA lacking storage/USB can still operate via real Virtual I/O; an SD-equipped board can use SD independent of USB.

**Source-backed direct-pin review (2026-12-15):** [nand2mario 678b013](https://github.com/nand2mario/usb_hid_host/tree/678b0137bd32d1ca99fb2d48865f4eb1df712c4e) and [m1nl dualport f8f0b377](https://github.com/m1nl/usb_hid_host/tree/f8f0b377cfb9e87eec46260048269bc7adbaf836) share UKP ancestry; not independent architectures. Original LS single-port 12 MHz, 536 4-bit ROM entries (instructions and operands) (268 B); dualport LS/FS 60 MHz or LS-only 12 MHz, shared 8-bit sequencer, 1664 initialized B of 2048 B ROM. Both Apache-2.0; preserve lineage/attribution and check older source rights if ever incorporated. Actual source inspection: fixed address 1 and restricted token CRC5, SET_PROTOCOL-specific TX CRC16, receive CRC16 unchecked, limited HID buffers/descriptor and class policy in ROM, fixed SOF frame; no generic host HCD. Optional writable ROM is program load only, not needed for transfer contract. Retain useful NRZI, stuffing, filtering, timing, line control, sequencer concepts/assembler and tests if justified; generalize bounded enumeration/profile microcode and normalized interface as needed for the selected host. RTL also needs generalized address/token/CRC, streaming payload RAM, full PID and CRC validation, toggle/duplicate and guarded ACK, dynamic frame/reset/keepalive, scheduled bounded transfer/cancel/retire. ROM edits alone insufficient. No direct HS promise. [nand2mario VexRiscv/FS example](https://github.com/nand2mario/usb_host_example) uses UltraEmbedded/usb1_host on Tang Mega 60K, real precedent for MCU+direct FS; not TinyUSB or HS/TT qualification. [UltraEmbedded SIE 81eb9f1](https://github.com/ultraembedded/core_usb_host/blob/81eb9f131dbb434a9047ae074fea5c31ef46ce5d/src_v/usbh_sie.v) demonstrates arbitrary token fields, CRC5/16 and autonomous guarded ACK, FS-only reference (GPL-2.0-or-later file notice). Pinned LiteX FS/LS PHY remains direct-pin digital mechanism reference. No new dependency adoption.

**Measured baseline only:** exact upstream cores mapped in existing Yosys 0.33 Spartan-6 (see PROGRESS): original 356 LUT1–6, 315 FF, six RAM32M, no dedicated BRAM; dualport 864 LUT1–6, 473 FF, eight RAM32M, one 18-Kbit dedicated block. Three prefix-increment loop syntax substitutions for older parser in isolated dualport derivative only; no upstream production modifications. Not equal functionality, no ISE route or actual adapted resource figure. Microcode ROM itself modest; no evidence it reduces G2 HS/TT complete cost. R6 restores compact cooperative microcode plus fixed timing-critical RTL for G2. Prior UKP evidence motivates resource discipline, not proof of G2 fit. No extra memory for future backend or second implementation.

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
    host/            # first application-specific virtual companion
    tests/           # end-to-end scenarios
boards/pano_g2_rev_b/
    usb.py           # physical binding, constraints and board tests
shared/usb_host/
    README.md
    core.py
    ulpi.py
    rtl/
    microcode/       # bounded USB procedures, assembler and generated ROM
    tests/           # board-independent component tests
shared/peripherals/
    README.md
    hid.py
    block.py
    disk_image/      # independent file/image service, FAT adaptation, tests
third_party/         # pinned upstream closure, licenses and registry
```

`shared/io/` was considered but `shared/peripherals/` is clearer and avoids conceptual ambiguity with Python io. Do not enforce speculative submodules or duplicate an existing diskio abstraction. Board file owns physical binding, not hub enumeration/USB policy. The USB engine has independent build/test/package entrypoints (native LiteX/Migen or reviewed Verilog and generated synthesizable RTL as appropriate); board integration uses existing composition and ISE constraints. Exact filenames and wrappers are routine implementation choices. Application-specific mounting policy, filenames, arbitration, translation, presentation and first host transport glue belong under the project. The last prior review suggested top-level `host/` for virtual endpoints and shared display services. Reconcile that shorthand against the existing source standard: platform `host/` owns platform lifecycle/control, so keep the initial project-specific companion local and promote genuinely reusable host-side endpoints/display service components to appropriate shared or platform ownership only when demonstrated and reviewed. Keep display application/board integration out of USB. Do not silently move unrelated code. Existing source policy requires actual reuse suitability; Codex initially suggested waiting for a second consumer, then accepted explicit portability as current deliverable. Demonstrate board-free source closure, component tests, no reverse imports, documented interfaces and independent packaging rather than requiring another physical board. No speculative universal framework or pre-created future backend directories.

Use selected upstream implementations, original names and exact source hashes/license notices, review dependencies and generated artifact rights. PanoLab-owned GPL-3.0-or-later policy remains; do not relicense other work or assume BIOS/ROM/image distribution rights. Review any LGPL/GPL combination and generated-content/bitstream redistribution obligations separately. Preserve original USB reference provenance, license/attribution for any adopted sources and upstream-compatible contributions; FatFs is historical study only. Provide RTL, microprogram, assembler/encoding, ROM and exact build configuration, documented interfaces and known-device/geometry limits, source closure, reproducible verification, timing/resource and physical evidence and license notices. Separate qualification of second board from component packaging. Ordinary native application users need not adopt entire lab or build system. Return proven general interface findings to Virtual I/O Exploration and suitable upstream fixes to their maintainers later; no duplicate active authority. No separate repository or license change authorized here.

## 9. Proposed execution and acceptance — Draft R6, unapproved

One implementation only. CPU-less USB component qualification precedes independent image service and integrated Console. Do not implement hybrid, MCU or second host. No execution inferred from planning approval.

### 9.1 Selected implementation and resource budget

Use §4.2–4.3 boundaries. Original parent §25 complete raw USB review target ≤2,500 LUT, ≤6 × 18-Kbit blocks (~12 KiB usable allocation at 2 KiB/block), zero soft CPU and DDR2. Four blocks (~8 KiB) stretch only. Selected 18-bit control word, initial 2048 words/11-bit PC (4.5 KiB raw instruction storage including parity bits, two BRAM18 blocks), ≤3 KiB logical data; include physical packing, ports, context, CDC, adapter extension, common aperture and completions. The six-block review target is unchanged; verify ISE RAMB16BWER ×9 mapping, INIT/INITP initialization and functional readback of all 18 instruction bits. Actual overflow or material excess is a blocker requiring owner change control, not a reason to silently shrink functionality, change the width or add a processor. Independent read-only FAT service target ~1,000 LUT/~8 KiB, combined native USB + image service ~3,500 LUT/~20 KiB. These are review objectives, not guarantees or measured integrated fit. Historical Slot1 reference 5,527 LUT/~15 KiB memory-equivalent (7.5 BRAM18 capacity equivalents including BRAM9; entire reference, not isolated PMC). Conditional arithmetic on XC6SLX150 92,152 LUT and ~536 KiB ordinary usable 32-bit memory organization excluding parity: 83,125 LUT (~90.2%) and ~501 KiB (~93.5%) left after baseline and target native services, before incremental Console/VIO costs. DDR2 unallocated. Actual vendor occupancy, packing and timing determine available fabric; no claim exact application fit. UKP measured 356/864 LUT primitives, VexRiscv isolated 2397 LUT primitives and 6 BRAM equivalents, FatFs link-only 7052 B code/RO and 1636 B BSS are historical non-equivalent measurements. No general-purpose processor or software-stack allocation in R6; common aperture and single ROM included in native budget. Native one active LUN0; multiple drives, isochronous, nested hubs, mandatory composites, Multi-TT qualification, arbitrary endpoint sizes and full TinyUSB compatibility remain outside this initiative. A future application may use the fixed controller's actual advertised capabilities. Measure resources at each substantial milestone; identify expensive structures, sharing/encoding/packing, stop for owner review on material excess. No fallback architecture or silent feature reduction.

Small text dashboard native LiteX video/G2DVI/Terminus, input status/role/provider/errors, mounted image and selected sector hex/ASCII. Application owns semantic state, independent local/remote sinks/resync, no framebuffer duplication or authoritative lossy mirror, no shell/OSD. Per-input role exclusive provider; mixed roles, release old state and generation on switch/loss; deduplicate relative deltas. One raw provider consumer lease and logical disk provider per mount, explicit unmount/remount. BLOCK_0 raw read/write one 512-byte sector, LUN0, checked geometry/bounds, READ CAPACITY(10) sentinel reject, 512e eligible only with 512-byte logical sectors. Initial Console file read-only fixed SFN /DISKS/SYSTEM.IMG, FAT32 MBR primary and fragmented directories/file, positive aligned length ≤4,294,966,784 B. Independent raw write tests authorized disposable unmounted medium only. Host image bypasses FAT. Real virtual-only, native-only cold start, mixed and simulation required in final integration. Bounded designated 32-bit Wishbone registers/memory via existing Etherbone first, generated description/project host companion. No unbounded bus wait, unrestricted memory or second MAC. Optional native L2 only on approved measured need; PMC unchanged.

### 9.2 Sequential milestone checkpoints

| Checkpoint | Required evidence before advancing |
| --- | --- |
| M1 — ULPI register communication | Existing PMC/BSP, CPU-less register-only, archived tests incl DIR/NXT ambiguity; verify pin/rail/reset/reference, independently measured 24/60 MHz, safe turnaround, repeated correct IDs 00h–03h and Scratch 16h. Authorized volatile JTAG only, ≥20 complete quartets and ≥3 distinct patterns in each of two sessions; actual ISE timing/resources, PMC independence with stopped USB clock. No enum/display/FAT. |
| M2 entry — bounded production-kernel feasibility | Actual production RTL and assembled native kernel plus tiny externally commanded bridge witness (not second host/HCD). Same Python/RTL, parameters, elaborated structure/physical ports and instruction format/store capacity; compare structural netlists excluding ROM initialization where practical. Exercise both through real aperture, no internal injection: root status/reset, endpoint configuration, 8 B SETUP, 100 B EP0 IN (64+36 where MPS64, available reserved bank or application aggregation) and opposite DATA1 ZLP, interrupt IN, bulk OUT, short/ZLP, multi-packet sequencing, generation and cancellation/retirement. Timestamp HS bulk, mixed-speed periodic and FS bulk split traffic, competing EP0, both split directions, TT reservations, saturation/stopped consumer, rejected admission, cancellation and detach/reset races, CDC, delayed completion, retries/duplicates, immutable/retired buffers, toggle/commit, bounded progress and zero missed admitted windows. Route native production kernel with common aperture and comparable PMC, record resource/timing, both witness ROM occupancies (instructions, extensions, literals, tables and padding), dispatch latency and physical packing. Verify all 18 bits, including the parity lanes, through ISE mapping and initialized functional readback. Exercise the common adapter escape contract through a bounded model/actual supported adapter operation as applicable: supported result, unsupported rejection, timeout/reset cancellation, stale-response rejection and no interruption of admitted timing-critical work. Add a bounded assembly/link portability witness: assemble identical common procedure source against two small selectable adapter fragments with the fixed decoder/store and an abstract adapter test double (not a second physical adapter). Demonstrate distinct private service encodings confined to selected leaves, identical portable service semantics, unchanged common source, normalized outcomes and allowed relocations; check source hashes, symbol maps, listings, ROM hashes, occupancy and dispatch latency. Exercise unsupported/illegal requests, mandatory failure, timeout/reset/stale response and no missed admitted deadlines. No second adapter implementation. Passing establishes kernel and ROM-only substitution viability, not complete native ROM or full host fit. Missing primitives, profile-dependent hardware, impossible schedule, ownership failure, ROM overflow, timing or material budget excess block progression; correct within approved architecture or return to owner. No architecture substitution. |
| M2 — HS hub | Actual shared engine, root HS negotiation/SOF/CRC/control, one cooperative microprogram, physical HS USB2514 enumeration, four port status/power/reset, actual Single-TT confirmation and bounded recovery. |
| M3 — FS/LS split | Physical FS/LS devices, correct SSPLIT/CSPLIT for SETUP/IN/OUT, pending context, TT windows/occupancy, retry/NYET/NAK. Simultaneous modeled 1 ms input profiles under storage, actual descriptor admission/timing. |
| M4 — HID | Real boot keyboard/mouse, one then two known joypads; simultaneous keyboard, mouse and two supported joypads without storage and with continuing hub service. Demonstrate scheduling/admission, mailbox ownership, mixed speeds, normalized state/events, no missing/duplicate/stuck input, detach/reconnect and saturation. |
| M5 — raw storage | HS/FS bulk through appropriate path, actual thumb drive and eligible HDD, BOT/SCSI integrity/recovery, raw sector equality and separately authorized disposable writes/readback incl unchanged neighbors, uncertainty and concurrent HID. No image/FAT dependency. Fault injection: no read publication before validated successful CSW/current generation; immutable write retention, explicit uncertain outcome on lost/invalid status after possible acceptance, no automatic replay; no bank reuse before retirement under backpressure, cancel, reset or disconnect. |
| M6 — independently reusable host | All five A–E combinations, HS/FS/LS, V01–V24 behavior retained, standalone RTL/microcode/ROM and tests, complete native assembled ROM fits fixed store, complete native host including aperture measured against ≤2,500 LUT/≤6 BRAM18 and timing, repeat same-structure ROM-substitution witness on final controller, package independent of FAT, Console, PMC and BSP. |
| M7a | Native hardware dashboard, sanitized input, raw diagnostic viewer with exclusive raw lease; no mounted image yet. |
| M7b | Real virtual input/image/display and mixed sources, existing PMC designated memory binding, loss/reconnect and equivalent simulation. |
| M7c | Independent CPU-less FAT/image adapter, read-only fragmented fixed path; checked geometry, cycles, bounds and lifecycle; unchanged service on non-USB raw model and physical USB, host file bypass. Exercise exclusive raw lease across mount, blocked competing raw access, cancellation/backpressure/reset/disconnect, retirement and explicit release followed by successful rebinding. |
| M7d | Integrated native cold start, actual virtual-only and mixed, semantic display coherence, image access, resource/timing/source/release evidence. |

Stop affected work on demonstrated correctness, resource/timing, safety or required fixture failure; ordinary in-scope corrections proceed only within approved checkpoint. Material changes require owner review. No parallel host, processor fallback or unrelated repair.

### 9.3 Acceptance scenarios and objective checks

| Case | Required result |
| --- | --- |
| Parent M6 A–E | A keyboard+storage; B keyboard+storage+mouse; C keyboard+storage+one joypad; D keyboard+storage+two joypads; E keyboard+storage+mouse+one joypad. Four physical connections maximum. Actual HS storage, FS and LS inputs, concurrent traffic and safe duplicates/storage ownership. FS storage through TT independently in M5. |
| Instruction and adapter contract | M2 entry: selected 18-bit branch/common/adapter escape prefix decode is disjoint; illegal and unsupported operations reject; common semantics invariant; count full ROM occupancy including data/padding/extensions and verify initialized 18-bit readback (including parity lanes), bounded adapter command/result progress and no lost admitted deadlines. Verify portable/private suboperation partition, stable symbolic leaf contracts, unchanged common source across two small linked fragments using an abstract adapter model, private opcode confinement, allowed relocations and source/listing/ROM provenance; no second physical qualification. M6: complete native ROM fit and same qualified encoding/capacity for bridge witness, complete resource review. No alternative widths or second PHY. |
| ROM-only portability | M2 entry and final M6: real aperture, native and tiny bridge ROMs assembled with identical instruction encoding/store capacity; unchanged USB source/parameters/ports and elaborated structure except ROM initialization. Trace admission, full result saturation, independent cancellation/retirement/lifecycle visibility, CDC/reset, reserved data/result ownership and issued split progress with stopped consumer. No full HCD, runtime switching or bit-identical placed-image guarantee. |
| HID-only four-port | Simultaneous keyboard, mouse and two supported joypads with hub service, no storage; actual admitted descriptor schedule and bounded mailbox/pipe ownership within original target. |
| Raw ownership and integrity | Fault injection shows no read sector publication before validated successful CSW and current generation; immutable write staging retained through disposition; lost/invalid status after possible acceptance returns explicit uncertain outcome, never automatic command replay. No lease reassignment or bank reuse before retirement under backpressure, cancellation, reset or disconnect. Competing raw access denied while image lease held; explicit unmount/quiescence/retirement followed by successful raw rebinding. |
| Device coverage | Thumb drive and eligible external HDD independently read known sectors and mount/compare the configured image; HDD power/startup/transport/geometry recorded; SSD additional only. Raw writes independently on authorized disposable media, not on the mounted image or necessarily the HDD. |
| Scheduling and protocol | All supported periodic endpoints meet deadlines derived from protocol and actual descriptors under the qualification workload; no missed mandatory split windows or SOF timing. Every admitted operation completes or explicitly fails at a finite documented deadline; repeated NAK/NYET/split deferral must not starve eligible work. Record actual latency/throughput and test parameters, not speculative performance targets. |
| Native-only | Cold start without connected workstation: actual local display, native input, mount configured fragmented native image and navigate correct logical sectors. Raw diagnostic viewer is not final acceptance. |
| Virtual-only | Real host-backed keyboard, mouse, both joypads, logical image and display with no corresponding physical peripherals. Not simulation-only. |
| Mixed and source changes | Physical keyboard/USB disk plus virtual mouse/joypads/display; virtual keyboard/host disk plus native input/display. Local and remote display may coexist. Test source switch with held inputs, loss/reset, stale-event rejection, disk invalidation/eject/remount. |
| Display | Observe actual local output and compare required fields against coherent application semantic state; independently verify equivalent remote information, snapshot consistency (sector identity/data), loss/reconnect and resynchronization. Independent presentation geometry/refresh permitted; neither sink blocks the other or USB indefinitely. |
| Storage and simulation | Identical expected logical-sector bytes on USB FAT, unchanged CPU-less FAT/image adapter using non-USB raw FAT model, and direct host-file provider. Fragmented directories/file, invalid geometry, invalid/premature/cyclic cluster chains, file offsets and sector boundaries, last sector, invalid ranges, partial/error, mount and request removal/replacement, generation rejection. Equivalent scripted native/virtual/mixed scenarios and negative injection. Zero partial success, incorrect bytes or stale publication. |
| Management | Ordinary management checks pass during maximum supported workload; zero application-induced management timeouts or quarantine in normal operation. Deliberate stall injection separately verifies documented isolation, timeout/quarantine and recovery; do not require impossible zero errors in an intentional fault test. |
| Timing/resource/source closure | Actual vendor routed timing/resources, all required clocks and CDC paths, no unexplained unconstrained required paths; assembled microcode occupancy, context/buffer storage and physical memory packing. Comparable PMC+BSP baseline, incremental USB attribution including shared effects, separate Console/video/FAT/transport and complete integrated results. Record USB LUT/register/BRAM, control store, context/buffers and separate image-service allocation; review excess per parent §25. CPU-less complete USB and image services, zero DDR2. Independent RTL/microcode package and exact application build; explicit qualification limits and source/license evidence. |

Finite implementation timeouts, descriptor-derived service deadlines, test fixtures, actual workload and repetition counts beyond the archived M1 threshold shall be defined and reviewed **before the corresponding tests**, not retrospectively adjusted to pass. Do not treat unspecified generic latency numbers as owner requirements. The requirement matrix is fixed by the approved plan and parent/final, not by hardware that happens to be available. No unavailable mandatory case can be counted as passed.

**G2USB-04 · Illustrative verification relationship.** Requirements: §§2,4.1,5.1,6 and 9; parent §33 and VIO FINAL verification rules. Text equivalent: shared scenarios compare native-only, virtual-only, mixed and simulated providers. Separate native protocol, routed timing/resource and physical USB evidence is mandatory; the non-USB raw FAT model runs the unchanged FAT/image service. Both component and Console acceptance are required.

```mermaid
flowchart TB
    S["Common application scenarios"]
    S --> N["Physical G2 native-only"]
    S --> V["Physical G2 real virtual-only"]
    S --> X["Physical G2 mixed and source changes"]
    S --> M["Equivalent simulation"]
    N --> C["Compare normalized behavior and failure handling"]
    V --> C
    X --> C
    M --> C

    R["Non-USB raw FAT volume"] --> F["Unchanged FAT and image service"]
    F --> I["Compare fragmented image, bounds and errors"]
    N --> I
    V --> I

    U["Independent USB protocol and RTL verification"]
    T["Routed timing and resource evidence"]
    H["Physical ULPI and USB qualification"]
    U --> Q["Portable USB acceptance"]
    T --> Q
    H --> Q

    C --> A["Console acceptance"]
    I --> A
    A --> E["Initiative acceptance"]
    Q --> E
```

### Exclusions

No purchase, second physical board or Nexys4 DDR SD/PS2 implementation, GPIO soft PHY implementation, other MCU/Linux provider implementation or universal PHY ABI now. Those are accommodated architectural cases, not first deliverables. No full ao486/z486/PCXT/NES port, comprehensive OS or OSD, every USB device/class, nested hub or mandatory composite support. No CPU/MCU, hybrid, RTOS, conventional host stack, DDR2 allocation or competing host in these USB and image services; no filesystem/image/guest interpretation inside USB. This does not constrain a future consuming machine core's own processor or memory design. No implicit raw access while image mounted or implicit writable-image permission. No unrelated PMC/PRP/ICAP/slot0/flash, host infrastructure, toolchain replacement, global policy/Virtual I/O standard revision, new common bus/framework, duplicate MAC or broad upstream migration. If a genuine prerequisite affects another initiative, identify and obtain explicit scope approval. No implementation/hardware authorization from this draft.

## 10. Release to execution

Owner selects R6 CPU-less streaming host with build-time microprogram substitution only: one fixed common aperture, RTL/Python, sequencer/encoding, physical adapter and resource configuration; only ROM initialization contents change for the future externally directed profile. Native sanitized input/raw physical sectors; partition/FAT/image/guest interpretation outside USB. No runtime switching, conditional USB hardware, dedicated CPU, second host, full TinyUSB port, or extra board. R5 hybrid is superseded, not a fallback. Architecture discussion closes on reciprocal PASS (conditional implementation feasibility), including the selected 18-bit common word and reserved adapter escape, initial 2048-word store and 11-bit PC; no further theoretical redesign. M1 first, then M2 entry production-kernel and small ROM-only bridge witness; M6 full native resource/ROM fit, original physical and functional gates unchanged. Stop on measured blockers; correct within selected architecture or obtain owner-approved change control. Exact R6 publication, explicit owner approval and execution direction required. No flash, purchase or unrelated initiative change.

## 11. Discussion provenance and evidence classification

The complete decision chain is consolidated above rather than reproduce private conversational text or agent logs. Earlier proposals were superseded by the later explicit owner choices. These completed review pairs (including superseded R4/R5 and R6 in PROGRESS) are provenance only, **not required reading** to continue discovery:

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
| R6 CPU-less convergence and resource challenge | `da99f2920bca436a91f37c23f6c16bf0`, `6b940ea93fbe4e84a3e2a0ce28efe8c9` |
| R6 explicit sanitized/raw-block boundary | `3118c58d67f5437e97366a59c70018ef` |
| TinyUSB/CherryUSB as protocol references (not dependencies) | `0b8a63554c184088981ba85f91653cbd`, `1fb9f63042514e30a80f44d3042d07f0`, `e6740337159342b898192c29b5c6e95d` |
| Same controller and instruction format, compile-time ROM profile refinement | `53a8836f4caf441cb8ed8493d2442e6e`, `6d660dc5ba62453f8abcacb7595c1a82`, `a0ba3408ffe6458fbe59d7faaa176e58`, `7ee9bcb40f7f406da146d52a99d14343` |
| Final adversarial trace and reciprocal PASS, conditional feasibility | `f73d8c1e3c2442199dc5ffc49ec2b9ba`, `b438e46b25014110a620f8c9ff6b7f3f` |
| Actual UKP control-word studies and reciprocal review | `fde638e26d7a4aeca07017b5287e63dd`, `ab308f608c524457a33274a8c7134e1b` |
| Final 18-bit and adapter escape decision, reciprocal PASS | `eeaa6635876f4e2fb390932d8ef3511a`, `acddc476d872411fa488b7eddf4021d7` |
| Portable/private adapter namespace and assembly-time leaf refinement | `3652eb84802844b09ec8ea1dc843369f` |

During the R1 discussion Codex inspected repository and available upstream sources but could not independently reopen the attached original USB archive; ChatGPT reopened and verified its member hashes and relevant clauses. In R2 discovery both agents independently verified archive member identity using the imported original, and completed reciprocal source/diagram reviews (see progress). Git metadata was unavailable in some Codex review snapshots; ChatGPT checked canonical laptop status. Historical reported evidence, current existing lab results, intended design candidates and open choices are explicitly distinct. Prior read-only JTAG readiness scan verified XC6SLX150 IDCODE 0x3401d093 (chain position 0, IR 6 bits; xc3sprog cable firmware 18) after a cable firmware re-enumeration timeout and subsequent successful scan. No bitstream/flash write occurred. This confirms access at that time, not USB qualification or permanent availability. No USB implementation evidence produced by this planning discussion.
