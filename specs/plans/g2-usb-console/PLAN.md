# G2 USB Console

**Initiative:** `g2-usb-console`  
**State:** Planning / Draft R6 — editorial consolidation; architecture selection closed, owner approval and execution direction outstanding  
**Original discussion baseline:** December 14–15, 2026; platform `ecab23698804db33457661d9e05d3518df672e80`  
**Published architectural baseline:** [R6, commit 87b8a5249d3f2a8b0a81e37f1ed1240bd6190dfc](https://github.com/sirchuckalot/panolab-direct/blob/87b8a5249d3f2a8b0a81e37f1ed1240bd6190dfc/specs/plans/g2-usb-console/PLAN.md); SHA-256 `16415ec2acb698a6fbeb16b7c2c6f5590964e1a4afd6e12ed15f40b116250d2e`

## 1. Authority and use

This record defines the selected R6 architecture, scope, milestones and acceptance. It consolidates the published baseline editorially, not a new architecture or an approved execution directive. The selected CPU-less design supersedes R4/R5 hybrid proposals. Historical alternatives, decisions and evidence remain in §11, [PROGRESS.md](PROGRESS.md) and the exact published baseline above; they are not competing implementation options.

Follow [AGENTS.md](../../../AGENTS.md) and the [roadmap](../README.md). Verify the exact published commit, path and hash, then record explicit approval and execution direction before implementation. This draft does not authorize production RTL/microcode/firmware writes, new implementation directories, infrastructure changes, dependencies, purchases, programming or media writes. Material changes require owner approval; no other initiative is changed.

## 2. Settled direction and deliverables

Build a useful, standalone peripheral console on the existing Pano Logic G2 Rev B as the first reference application for reusable peripheral technologies. **G2 USB Console** is the accepted name; use the short stable ID `g2-usb-console` for the initiative and eventual project. It is not a serial console, disk-only utility, USB gadget controller, or a native-only application.

The owner explicitly wants native USB **and actual Virtual I/O in the same first application**, not virtual stubs alone or an optional future project. Keyboard, mouse, joypads and storage all matter. The application should show useful real interaction, device/media information and image access, with the ability to compare physical and virtual behavior. It is not another disposable traffic generator, a whole historical computer port or a new general-purpose OS.

One initiative owns two separately assessable deliverables:

1. **G2 USB Console:** complete G2 application demonstrating native and host-backed virtual peripherals on physical hardware and equivalent simulated scenarios. Native operation should not depend on a connected PanoLab host. The virtual path is an additional useful capability, including for boards lacking particular physical peripherals.
2. **Portable USB host:** independently reusable, buildable, testable and packageable CPU-less microcoded host with shared streaming RTL transaction engine and replaceable physical adapter. The native profile exposes sanitized KEYBOARD_0, MOUSE_0, JOYPAD_0/1 and raw BLOCK_0 via fixed application-side adapters. One shared bounded command/data/result port also allows a future externally directed microprogram using the identical USB hardware and instruction format; full software-stack integration is not a current deliverable. No partition, filesystem, image, guest-machine, PMC or Console knowledge, processor or DDR2. The authorized consumer supplies physical block address and read/write operation.

The same effort develops independently useful peripheral and storage/image services outside USB. Physical storage transport independence is required now. USB exposes raw physical sectors to its authorized consumer. The Console initially chooses a named image; that application choice does not restrict USB to files. No implicit raw pass-through while an image is mounted. SD/microSD, other physical block providers, direct-GPIO USB, existing MCU/Linux USB stacks and virtual providers must be architecturally accommodatable without becoming first-G2 hardware deliverables. Portability is a design and verification requirement now; actual operation on other physical hardware requires separate evidence.

R6 selects one CPU-less implementation: shared streaming RTL transaction engine, compact cooperative microsequencer and board-specific PHY adaptation; then a separate CPU-less read-only image adapter. Do not reopen hybrid, CPU, MCU, RTOS or conventional host-stack selection. Microcode implements bounded procedures, not a general-purpose ISA. M1 unchanged. Native sanitized semantics, generic command/data/result aperture, logical-transaction and packet-byte boundaries preserve portability. Owner selects compile-time ROM-content substitution only: for a fixed physical adapter and resource configuration, the same USB Python/RTL, elaborated architecture, physical ports, microinstruction encoding and control-store depth serve both profiles. No runtime switching, processor addition/removal, profile-specific RTL or CPU attachment inside USB. The selected common instruction width is 18 bits, with an initial 2,048-word store and 11-bit PC; §4.3 fixes the disjoint branch/common/adapter-extension namespace. Complete opcode semantics, exact occupancy, timing and resource fit require qualification. Freeze the complete encoding and qualified capacity at the implementation gate; no width alternatives absent a demonstrated blocker and owner change control.

## 3. Architecture invariants and project identity

| Independent substitution | Invariant | Selected scope |
| --- | --- | --- |
| Native versus externally directed microprogram | Same RTL/Python, sequencer, instruction format, ports, store depth and buffer configuration for a fixed adapter. Only initialized ROM words change. | Native CPU-less host and bounded bridge witness; full external software-stack integration deferred. |
| Physical USB adapter | Common byte/port interface, transaction engine, 18-bit ISA and applicable common microprogram source. Adapter-specific hardware and linked private leaves may differ; actual capabilities and observed topology select legitimate protocol paths. | G2 ULPI required; future qualified direct D+/D− or compatible PHY, not a second hardware deliverable. |
| Application peripheral provider | Sanitized input/raw-block contracts, independently selected per role; image interpretation independent of transport. | Real G2 native/virtual providers; PS/2, SD and pre-existing host services are distinct providers, not USB PHYs. |

Use the existing Pano G2 Rev B as sole first qualification board; confirm revision and electrical identity, not JTAG silicon identity alone. No board purchase or additional board prerequisite. Preserve native LiteX/Migen and reviewed Verilog reuse, existing PMC/BSP and isolated licensed ISE. Independent packaging and upstream-compatible contributions require provenance and licensing (§8), not adoption of the whole laboratory by application users.

One initiative owns the Console and independently reusable components. Use stable `g2-usb-console` for the plan and eventual project. G2 Application Exploration, Virtual I/O Exploration and other initiatives remain independent research records, not alternate controlling plans; no unrelated renames or changes. Common USB procedures belong outside BSP; provider selection and board wiring are distinct.

## 4. USB controller architecture and governing requirements

Read [AGENTS](../../../AGENTS.md), [Source and Project Architecture](../../PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md), [Application Architecture](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt), [Virtual I/O FINAL](../../PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt), applicable PMC/Host Interface/BSP specifications and actual upstream protocol/electrical specifications. VIO FINAL §§4,6–8,19,21–25 and related communication rules support independent, optional physical/virtual/mixed peripherals, application-owned translation/arbitration and compatible behavior via adapters. It explicitly does not mandate a universal peripheral bus/class/registration system or emulation of USB/PS2 where direct input suffices. Existing management/application transport separation and physical Ethernet ownership remain relevant.

The owner-supplied `pano-g2-microcoded-usb-host-development.zip` is a ChatGPT Project attachment, not a committed repository file. Member prefix: `pano-g2-microcoded-usb-host-development/specs/`. ChatGPT reopened it on December 15 and independently verified exact hashes:

| Member | SHA-256 | Authority |
| --- | --- | --- |
| `PROJECT_CONSTRAINTS_v1_4.txt` | `66fe2a17574cbe3843a04630462c5207d49ee204790ab7be8a60dae472d5aaf7` | Historical parent constraints, supersedes v1.3; retained except explicit R6 proposed dispositions. |
| `USB_HOST_IMPLEMENTATION_ARCHITECTURE_DRAFT_0_4.txt` | `4b6cd094a21cb4873443d3e2dac27a6ab7371077b1a2e4fd48f169fb63b5e710` | Reviewed implementation draft, subordinate to parent; reconcile with final microarchitecture. |
| `USB_HOST_MICROARCHITECTURE_v1_0_FINAL.txt` | `ee0a6c7fb1461355c3a5d45293d1e243dcddf8715e9515f0d89e77fd8da7ea1e` | Historical final architecture; §0.2 gives parent and applicable protocol/electrical standards precedence. Owner reopened design assumptions; see explicit R6 dispositions. |

The original ZIP is accessible through artifact ID `6d543a6bc16760ea25f737dd336ea842445a43c6f414a791af505bcff353aad5`, size 233008, SHA-256 `72a717c8a68d1da62df32748c28d4475d27d7984d4960a6200f047aaede01da0`. ChatGPT rehashed attachment and laboratory copy; Codex independently verified the three members in review `8382c29eaa844d46af248f463f96ee3e`. Revalidate access and use applicable original clauses rather than reconstructing requirements. The original final microarchitecture defers implementation, assembler, ROM, tests, timing/resource measurements and hardware bring-up. R6 selects width, prefix partition and initial capacity; individual semantics and qualification remain implementation work. Archive access is not approval or physical evidence. The [Anchor directive](../../PANOLAB_ANCHOR_PRODUCT_FINALIZATION_DIRECTIVE.txt) mentions a microcoded host without identifying these members; do not expand another product.

### 4.1 Requirements reconciliation

Parent §§19.3–19.5 define one outstanding raw sector request: USB sees sectors, not files. §25 sets resource review targets, not guarantees. FINAL §17.1 specifies one cooperative sequencer, shared datapath, bounded command/results, hardware ACK/timing, microcode HID/BOT, raw blocks and safe recovery. [Documentation consolidation R7](../documentation-cleanup/PLAN.md#architecture-foundation) DOCS-03/08/09/10/13/22 and the [PMC contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) govern unchanged CPU-less PMC, optional designated 32-bit Wishbone and native 32-bit L2, independent application reset and native LiteX/Migen/ISE workflow.

| Historical input | R6 disposition |
| --- | --- |
| Parent §§1–7; FINAL §§1,7–8 | Retain HS upstream, FS/LS splits, actual Single-TT mode, four ports, PING/NYET, no mandatory composite/nested hub. |
| Parent §§8–11,28; FINAL §§2–5,9–10,13,17–18 | Restore one bounded cooperative microprogram and shared streaming RTL packet/transaction engine. 18-bit word, prefix partition and initial 2048-word capacity selected; complete opcode semantics, occupancy and physical qualification remain implementation tasks. No general CPU or second stack. |
| Parent §§12–22; FINAL §§6–12,15–16 | Preserve timing, lifecycle, normalized input and raw BLOCK_0 READ/WRITE, V01–V24 and microcode ownership. No partition/FAT/file/image/guest interpretation in USB. |
| Parent §§23–24,27 M1,33; D-009/D-010 | Unchanged register-only M1, existing PMC/BSP, no mandatory UART, actual clock/reset/ULPI qualification, no flash. Bounded production-kernel feasibility proof after M1 before advancing M2. |
| Parent §§25–26 | Complete raw USB host ≤2500 LUT/≤6 BRAM18 review target, zero soft CPUs and DDR2; no silent budget/behavior change. Independent image service accounted separately. |
| R4/R5 studies | Historical only; retired execution options. No CPU/MCU, MCU-facing ABI, HCD implementation, CPU firmware RAM, TinyUSB dependency, RTOS, CPU-based filesystem or hybrid; common neutral aperture and bounded bridge witness required. |
| Historical 8-bit app Ethernet | Effective native PMC interfaces 32-bit; physical ULPI remains 8-bit. |

### 4.2 Component boundaries

**BSP / physical adapter.** BSP owns board pins, clocks, reference/reset/power and constraints. External USB3300 and USB2514 outside FPGA. ULPI adapter owns registers, DIR/NXT/STP/turnaround, RXCMD, TXCMD PID conversion, line/mode/termination, reset/chirp. Common packet controller sees complete PID bytes and narrow UTMI-like internal seam: tx_data/valid/ready, rx_data/active/valid/error (unthrottled RX), packet boundaries, line state/speed/mode, reset request/completion, connection/fault. Distinguish PHY acceptance from wire outcome; qualify pipeline/idle/timing. No class policy in physical adaptation.

**One shared RTL transaction engine.** One streaming transmit/receive datapath, CRC5/16, full PID validation, tokens, SOF/timebase, guarded immediate ACK, duplicate/toggle and acceptance/byte commit, direct/split transactions, PING/NYET, retries, hardware deadlines, eligibility/TT occupancy/reservations, buffer ownership and completion. No microcode bit-banging or separate packet engine per device. RTL owns timing-critical handshakes and context transitions, not duplicate procedure policy.

**One cooperative microsequencer.** Bounded USB-specific operations execute enumeration, hub management, descriptors, HID polling/profiles, BOT/SCSI raw-sector commands, recovery and cooperative selection of eligible work in the native microprogram. In a future externally directed microprogram, device/class policy resides in an existing application CPU's software; the same sequencer and RTL execute its admitted operations. No second sequencer, dual owner or native procedure duplication. Build-time ROM initialization selects the sole program; no live swap. The complete native program is the deliverable; only a small externally commanded proof microprogram is required now, not a second host or TinyUSB HCD. No general CPU, MCU, RTOS, conventional stack, unrestricted register-file/ISA, compiler runtime, task stacks or HCD. No filesystem or application policy. Common request/result semantics between sequencer and engine across physical adapters, speed/topology-specific paths only as necessary. Persist device/endpoint contexts and saved continuations; serial wire occupancy does not imply serial completion.

**Native public boundary — USB ends here.** KEYBOARD_0, MOUSE_0, JOYPAD_0/1 and BLOCK_0. Native typed adapters outside the controller preserve these service contracts; a neutral physical command/data/result port carries profile-specific operation meanings. CPU-specific bus/MMIO and any future HCD are application-owned, never additional controller hardware. No application-visible generic USB endpoint API in the native profile. Boot keyboard/mouse and documented joypad profiles, normalized key/button/axis/relative motion, availability/lifecycle, bounded delivery and error. Reject unsupported profiles safely. Logical role assignment is deterministic independent of enumeration order (e.g. documented physical-port order); clear held keys/buttons/axes and stale motion on disconnection; no persistent binding database. Authorized storage consumer chooses physical LBA and operation. USB provides one active LUN0 BOT medium, reported 512-byte logical sectors, readiness/capacity/write protection when determinable, validated READ/WRITE, completion/error and generation invalidation. Ambiguous multiple media safe unavailable. HS direct and FS through TT, no LS bulk; thumb drive and eligible HDD. USB sees sectors, not files: no partition, FAT, directory, filename, image, floppy/HDD identity or guest address interpretation. Raw consumer may bind directly. Application owns arbitration and optional independent image translation over same raw interface. Console, display, virtual providers and transport outside USB.

### 4.3 Controller, transaction contract and physical readiness

**G2USB-05 · Intended CPU-less USB controller (unapproved).** Parent §§4–7,19–22,30; FINAL §§3–12,15–18. One cooperative microsequencer controls USB procedures, shared RTL executes packets and timing-critical transactions. The native application sees sanitized input/raw BLOCK_0; both compile-time microprogram profiles use one identical bounded command/data/result aperture. The required bridge witness exercises the same aperture; a full future HCD is deferred. Native or bridge ROM contents are selected exclusively at build time. Common byte seam isolates ULPI. Illustrated four-port assignments are examples, not fixed logical bindings. No filesystem or general-purpose CPU.

```mermaid
flowchart TB
    APP["Native application adapters<br/>Keyboard · Mouse · Joypads · Raw sectors"]
    EXT["Bridge test driver<br/>Future HCD deferred"]
    subgraph USB["Reusable CPU-less USB host"]
        IO["One neutral command / data / result port<br/>Same ports in both profiles"]
        M["One 18-bit sequencer"]
        ROM["Native OR bridge ROM<br/>Build-time selection"]
        T["Shared RTL transaction engine<br/>Timing · splits · toggle · retry"]
        P["One streaming packet engine<br/>CRC · PID · guarded ACK"]
        B["Bounded contexts and buffers"]
        A["ULPI physical adapter"]
        ROM --> M
        IO <--> M
        M <-->|Logical operations / qualified results| T
        T <--> P
        T <--> B
        P <-->|Bytes / port control| A
        M <-.->|Adapter service| A
    end
    APP <-->|Native profile| IO
    EXT <-.->|Bridge profile only| IO
    A <-->|8-bit ULPI · 60 MHz| PHY["External USB3300"]
    PHY <-->|HS USB| HUB["External USB2514 · Single TT"]
    HUB --> P1["Port 1 · e.g. keyboard"]
    HUB --> P2["Port 2 · e.g. mouse or joypad"]
    HUB --> P3["Port 3 · e.g. joypad"]
    HUB --> P4["Port 4 · e.g. thumb drive"]
```

**Initial allocation, not verified fit.** One 2,048 × 18-bit control ROM (4.5 KiB raw instruction capacity, including parity lanes; two physical BRAM18 blocks in parallel 2048 × 9 organization), 11-bit word-addressed PC, bounded explicitly encoded extension words and ≤3 KiB logical working data. Width selected; initial depth is not a guarantee of complete native fit or an arbitrary acceptance ceiling. Count all instructions, extensions, literals, tables and padding; account separately for working-data constants; no implicit second ROM. Two generic 512-byte banks (native sector retention and packet scratch), five generic 64-byte mailboxes (native hub/four HID; at most three HID with storage), descriptor carry, BOT CBW/CSW, device/pipe/split contexts and normalized state. Seven active pipes: serialized EP0 with persistent per-device configuration/address-zero ownership, hub interrupt, up to three HID IN with storage, two MSC bulk directions. Admit simultaneous keyboard, mouse and two supported joypads without storage using five bounded mailboxes (320 B total; fourth HID slot unused with storage) and seven-pipe budget. The ≤3 KiB logical data and original USB review targets remain; actual packing and TT/periodic admission require proof. No overcommit. Retain address, direction, speed, MPS, interval, generation, TT route, toggle, phase, deadlines and continuation as needed. Reuse scratch only with ownership. One asynchronous plus up to three periodic outstanding splits is starting bound subject to actual admission and timing. Preserve mandatory A–E and actual-device acceptance; no silent shrink. No arbitrary DMA, caller pointers, unrestricted memory or generic endpoint API in the native profile. Account actual RAM packing, ports, CDC, neutral aperture and completions. A 100-byte EP0 data stage may use an available reserved bank, or a future application may aggregate packet-sized owned results; do not assume an extra aggregate buffer while a native sector is retained. Reject/defer before admission rather than alias or silently truncate; native parser releases scratch before reuse. The fixed capacity is not universal USB support.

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

**Portability.** Preserve the internal byte/port contract and common RTL/ISA/procedures. Other boards bind actual clocks, pins, power and topology. Direct D+/D− FS/LS may require common FS frames, LS keepalive and PRE where applicable; bypass absent HS/TT/PING paths. Pinned LiteX usb2_phy/fs.py provides digital NRZI/stuffing/EOP/recovery reference; phy.py is device-oriented (pullup). Host electrical/pulldown/VBUS/protection/timing require separate qualification (§7). No direct HS promise or second implementation.

**M1 starting evidence and unresolved defect.** Original ZIP `docs/IMPLEMENTATION_STATUS.md`, `docs/MILESTONE1_FIRST_HARDWARE_BRINGUP_PLAN.md`, `docs/USB_SUBSYSTEM_INTEGRATION.md` and `docs/G2_BOARD_REFERENCE_RTL_ONLY.md` identify a reusable register-only Verilog slice (`rtl/usb_subsystem.v`, `rtl/ulpi_link.v`, `rtl/ulpi_reg_access.v`) and direct benches. Historical Stage A CI 42965977127, commit `9c5b333dde0432f6fe1c08ab91aeaff1c1cc68c9`, passed narrow DIR+NXT false-success and clock/reset simulations; DIR=1/NXT=0 RX CMD ambiguity remains unresolved and needs discriminating evidence. Archived shell assumes valid 24 MHz/lock, lacks validated UCF and actual reference generation, and held hub reset during smoke; clock activity is not frequency measurement. Reuse useful archived RTL/benches via native LiteX/Migen or reviewed Verilog, preserving independent source/elaboration/simulation and synthesizable release; inspect generated ISE constraints. R6 reconciles parent §§23,33/D-009 to use existing PMC/BSP from M1 rather than require an all-Verilog board image or UART. Optional UART remains diagnostic/recovery only. No new qualification.

**M1 diagnostic composition.** Reuse `boards/pano_g2_rev_b/bsp.py:attach_g2_management` and existing G2 clock/GMII attachment; bounded app_bus/app_base/app_size leaves PMC unchanged. `shared/pmc/management.py` supplies designated window, finite bus timeout and quarantine; `projects/prp/uart_window.py` illustrates bounded CSR admission, not a USB driver. An application-local CSR adapter exposes clock/reset observations, qualified command admission/completion/error, PHY ID/Scratch and counters via generated metadata and existing host tooling. No CPU or UARTCrossover required. M1 diagnostic commands exclusively own the register engine; operational microsequencer subsequently owns procedures and shared RTL owns wire execution. No competing master or mandatory runtime mode switch; retained test entry must quiesce/invalidate old work. Keep PMC/sys clock/reset independent of PHY CLKOUT/USB reset; reviewed CDC crosses complete requests, reports and qualified ownership/results rather than each byte. Bounded local acknowledgment, stale completion rejection, reset-gated CDC, safe finite timeout/recovery; no bus wait on ULPI or stopped clock. Evidence derives from qualified physical completion, not UDP or write echo. Verify PMC during absent/stalled USB clock and reset. Use native FreqMeter where suitable (period+1 reference cycles; qualify independent reference and CDC constraints), measure 24/60 MHz against known reference. Keep USB packet/timing/control/context initially in returned 60 MHz domain (7,500 nominal cycles per 125 us). No PMC ABI or flash/ICAP change. M2–M7 retain PMC/BSP; portable core and direct tests remain independent. This reconciles diagnostic transport/top composition only, not USB behavioral scope (§4.1).

| First-milestone prerequisite | Source-backed candidate / remaining evidence |
| --- | --- |
| Physical identity | Pinned LiteX-Boards Rev B selects xc6slx150-2-fgg484; actual board revision/package/pin mapping and electrical suitability still to establish. |
| ULPI data and control | Community Pano.ucf candidate DATA[7:0] A4,A6,B6,C6,D6,A8,B8,A7; NXT C5, DIR C7, STP A5. Root Pano.ucf entries are commented; active matching entries in archived panologic-g2-master/spinal/Pano.ucf corroborate the same community source, not independent electrical qualification. Verify bit order, ownership and bank voltage. |
| Reference and reset | Candidate W12 24 MHz reference shared by PHY and hub; C12 returned nominal 60 MHz; C9 PHY reset and W11 hub reset. Verify actual mapping, polarity, power and startup; measure frequency independently. |
| Clock source | Y13 clock depends on Ethernet PHY R11 reset (reported 25/125 MHz). Reconcile current BSP and pinned board target; establish actual startup and legal 24 MHz generation/forwarding before build. |
| Diagnostic path | Reuse unchanged PMC designated application CSR access over Etherbone as primary M1 transport; bounded application-local register-only adapter and generated register description. Historical parent §§23,33 micro-HDMI UART TX AB19/RX AA21 is optional fallback if useful; no need to establish its availability before beginning. |
| First qualified result | Only after approval and verified constraints: minimal volatile JTAG test, demonstrate independent clock frequency, safe PHY and hub reset/release sequencing, ULPI turnaround and ownership, repeated valid ID 00h–03h reads and Scratch 16h write/readback. At least 20 complete ID quartets and at least three distinct Scratch patterns in each of two sessions (§9.2); project criterion, not vendor mandate. Capture ISE timing and physical logs; stop at register communication, no enumeration/CPU/FAT/application expansion. |

Cross-check board/electrical evidence as routine M1 engineering before board-specific constraints/load, and review archived RTL and source provenance during implementation; no additional theoretical discovery gate. The current pinned platform lacks USB resources and the current BSP has no USB binding. The candidate pins are not programming instructions. Additional ChatGPT source review of owner-provided panologic-g2-master.zip (SHA-256 6740a18b6efaf6e51ab71f76f54d3a6c30638134c70702c7a354939a783040bc) found active matching constraints in spinal/Pano.ucf (SHA-256 d73615fcebd6a4105c26d49772f94747d35a12cafa4ce1cd4264f85d9e635b00), a 125 MHz input DCM_CLKGEN ratio 24/125 in spinal/src/main/scala/pano/Pano.scala and README claims of a working historical bitstream. Same upstream project, not independent validation; its reset handling and clock generator are not adopted as-is. Original SMSC USB2514 Rev 1.98 (2007-11-19), p.22 MTT_ENABLE explicitly allows host-enforced Single-TT mode (https://studylib.net/doc/18139467/usb2514-usb-2.0-high-speed-4-port-hub-controller-data-sheet); Infineon KBA93279 (https://community.infineon.com/t5/Knowledge-Base-Articles/How-to-Check-Whether-a-USB-2-0-Hub-is-Multi-TT-or-Single-TT-KBA93279/ta-p/258747) documents descriptor/interface-mode verification. This supports a concrete M2 method, not the actual board's hub state.

## 5. Console composition and Virtual I/O

**G2USB-01 · Whole-system intended design, unapproved.** Requirements: §§2,4,6,9 and current DOCS-03/10/13/22. Text equivalent: external workstation uses existing Ethernet/PMC bounded attachment to independent CPU-less application. Native and virtual input converge at role selection; native raw blocks pass through an exclusive application-owned lease to either the independent read-only FAT/image service or raw diagnostic consumer. Host file bypasses FAT. Dashboard and independent local/remote presentation consume logical input/disk state. PMC is unchanged. BSP supplies board physical binding to both peers.

```mermaid
flowchart TB
    H["Workstation<br/>Native host tools + virtual providers"]
    E["External Ethernet PHY"]
    subgraph FPGA["G2 FPGA"]
        PMC["Unchanged CPU-less PMC"]
        subgraph APP["Independent Console application"]
            V["Designated app registers / buffers"]
            U["CPU-less USB host"]
            S["Native sanitized adapters"]
            I["Input role selection"]
            BIND["Exclusive raw lease"]
            RAW["Raw diagnostic viewer"]
            F["Independent CPU-less FAT/image adapter"]
            D["Logical disk binding"]
            C["Dashboard / sector viewer"]
            R["Native video"]
            U <--> S
            S -->|Native input| I
            V -->|Virtual input| I
            S <-->|Raw blocks| BIND
            BIND <--> F
            BIND <--> RAW
            F <--> D
            V <-->|Host image| D
            I --> C
            D <--> C
            C --> R
            C -->|Snapshot| V
            RAW <--> C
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
3. **Peripheral provider:** substitute a different implementation at the sanitized seam (SD, PS/2, existing MCU/Linux host or virtual service). A direct D+/D− adapter reusing the common controller belongs to level 2. The same application-facing behavior can remain invariant even if underlying packet and electrical machinery differ.

Select providers per peripheral through existing LiteX Python elaboration and project manifest; capability checks should prevent impossible profiles. Unused virtual peripheral hardware SHALL be omitted under VIO FINAL (prefer elaboration-time omission); omit other unnecessary functionality under the governing application requirements. No compulsory universal bus, peripheral packet format, class hierarchy, registration framework or universal PHY ABI; the narrow internal packet-byte seam is defined in §4.2. Use existing standards and streams where sufficient. Define only needed semantics: direction, representation, unit/encoding, state, timing/order, delivery/backpressure, failure, reset, version and lifecycle. HID key state/events/modifiers, mouse relative deltas/buttons, player/buttons/axes, block availability/capacity/requests/completion/errors, display pixel/frame or text semantics as appropriate. Exact signal encoding and capability representation are implementation choices within the proposed §9.1 contracts.

### 5.1 Real virtual path and native coexistence

The Console uses exclusive per-input-role ownership (no automatic merging), exclusive disk binding and independent simultaneous display sinks. First application must support real host-backed input, logical disk and display where applicable **on physical G2**, plus comparable simulated workloads. A useful native-only path works without PanoLab; virtual-only path requires no corresponding physical peripherals. Demonstrate mixed/coexisting operation including explicit provider selection and ownership switching. Application owns arbitration and translation. Source change, disconnection, lost host link and reset must release held inputs and reject stale events. A mounted disk must not silently switch providers or have multiple unsynchronized writers. Native USB protocol proof cannot be replaced by host-side enumeration, a virtual mock or a remote USB class driver.

Respect the existing PMC and Host Interface architecture. The physical target instantiates the application and unchanged PMC as independent modules; neither is inside the other. Mandatory ordinary PMC management remains operational without application execution. VIO FINAL distinguishes management and application data paths sharing the physical Ethernet PHY/MAC hardware. Application Ethernet, if enabled, SHALL use the existing optional PMC native 32-bit application frame interface and separately supplied application MAC address distinct from the management MAC; omit that path when disabled. Preserve management responsiveness/availability under peripheral load; application tolerates congestion, loss and backpressure. No duplicate physical MAC, new mandatory transport or application semantics inside PMC. Evaluate existing generated CSR metadata, optional application stream/data services, OS input APIs and appropriate host endpoints. LiteScope is optional instrumentation, not the application data path. Define actual endpoint/version, authorization, bounded delivery/error and backpressure. Don't assume management throughput suits storage/video. §9 specifies the comparison scenarios and first designated Wishbone register/memory binding. Optional L2 only on evidence and change control.

**G2USB-06 · Intended virtual communication and management isolation (unapproved).** Requirements: VIO FINAL §§9–12,19,24–25, existing PMC contract and §§2,5.1 of this plan. Text equivalent: host management and optional application Ethernet traffic share the external PHY and one FPGA MAC; separate PMC paths terminate at designated CSRs or application-owned networking. Input arbitration, provider lifecycle and exclusive disk binding belong to the independent application. Draft R6 §9.1 selects bounded designated 32-bit application Wishbone registers and explicitly mapped memory first; the optional native 32-bit L2 frame path is shown for architectural context, not automatic fallback or a mandatory network stack.

```mermaid
flowchart TB
    subgraph HOST["Host computer"]
        MG["PanoLab Host Interface"]
        VP["Virtual peripheral services"]
        VP <-->|Designated Wishbone access| MG
    end

    subgraph BOARD["Physical G2 board"]
    PHY["External Ethernet PHY"]
    subgraph FPGA["Single Spartan-6 FPGA"]
        subgraph PMC["Unchanged PMC"]
            ETH["Shared physical MAC and arbitration"]
            M["Mandatory management path"]
            E["Optional L2 (32-bit)<br/>Distinct app MAC address"]
            ETH <--> M
            ETH <--> E
        end

        subgraph APP["Independent application"]
            C["Designated 32-bit Wishbone<br/>Registers and bounded memory"]
            D["Conditional app frame<br/>adapter / protocol"]
            V["Virtual adapters<br/>Individually enabled"]
            A["Application arbitration<br/>Exclusive disk binding<br/>Provider lifecycle"]
            N["Native providers"]
            C <--> V
            D <--> V
            V <--> A
            N <--> A
        end

        M <-->|32-bit bounded Wishbone| C
        E -.->|app_rx · 32-bit| D
        D -.->|app_tx · 32-bit| E
    end

    PHY <--> ETH
    end
    MG <-->|Management traffic| PHY
    VP <-.->|Optional app traffic| PHY
```

The two host arrows are logical traffic classes sharing one physical Ethernet connection, not independent cables or duplicate PHY/MAC instances. Disabled virtual providers contribute no input, disk access or display traffic and their unused hardware is omitted; disabled application Ethernet omits the optional frame path while mandatory ordinary PMC management remains operational. No application IP, DHCP or peripheral semantics are assumed to be provided by PMC. Enforce bounded designated access, congestion/backpressure, loss and reset behavior. Native and mixed paths remain application-owned.

### 5.2 Guest adapter, not USB-aware legacy software

Future pre-USB retro systems consume keyboard/mouse/joypad and logical-sector services through adapters to historical PS/2, XT/AT, serial mouse, gameport, keyboard matrix, IDE/ATA, floppy or other guest interfaces. The consuming project owns guest-specific translation; genuinely reusable adapters can later be shared. USB never emits historical machine-specific signals itself. Partial later Windows USB support is irrelevant to the intended boundary. No full ao486 or z486 system required to validate services.

MiSTer is a conceptual precedent, not a requirement to reproduce HPS bus semantics. Inspected [ao486 hps_io](https://github.com/MiSTer-devel/ao486_MiSTer/blob/3f9d5095426c75abe9d0a0b9609b0d45c1d148c8/sys/hps_io.sv#L128-L140) contains mounted-image metadata and sector requests; top-level ao486 uses hps_ext management as well. sd_ack alone is not our explicit completion/error contract. Raw MBR image files may use a VHD suffix; don't assume a suffix identifies a supported container. Inspect exact future core and firmware/image rights. Use guest-equivalent sector consumption in this application.

## 6. Storage services and ownership

Public BLOCK_0 is raw physical-medium access, directly usable by an authorized consumer. Console chooses a named image, not whole-medium passthrough while mounted. Raw consumer, independent image adapter or application translator supplies physical LBAs. USB knows nothing about which is attached. USB, SD and other block providers converge below filesystem processing. Host virtual storage can bypass physical medium and filesystem by opening a file directly.

**G2USB-02 · Intended storage composition, unapproved.** Requirements: §§2, 4.1 and 6; parent §19, VIO FINAL §§6–8,21–25. Text equivalent: USB BOT and future SD supply physical blocks to FAT/image service; host-backed logical image has an equivalent guest contract. The mounted image consumer never receives implicit whole-media access. Alternative authorized raw consumer may hold exclusive ownership; neither is part of USB.

```mermaid
flowchart TB
    A["Console or guest disk adapter"]
    R["Optional authorized raw consumer<br/>Not concurrent with mounted image"]
    L["Logical image disk<br/>One selected provider per mount"]
    F["Read-only FAT/image adapter<br/>Path and file-offset mapping"]
    P["Exclusive raw lease<br/>Owned by application"]
    U["USB BLOCK_0<br/>Thumb drive or eligible HDD"]
    S["Future SD provider"]
    M["Non-USB raw FAT model<br/>Verification only"]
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

Physical LBA addresses the whole medium. Logical image sector N is offset N × 512 within the file, not physical LBA N or a compile-time fixed physical address. The file may be fragmented. Guest sees only selected file contents, capacity, partition/guest filesystem if present and sector results. Initial flat fixed-size raw file, positive sector-aligned size and supported capacity; no compressed/dynamic container, arbitrary filesystems or implicit raw guest passthrough while mounted. Respect FAT profile/file-size limits and actual geometry; do not assume a large HDD implies unlimited image size. Configuration supplies filename/path, format, logical drive and access policy; initial fixed SFN `/DISKS/SYSTEM.IMG`. Resolve path and open at runtime. A later OSD can list and select a path using the same mount/eject operation; not necessary now. Do not bake sector offsets or content into Python to avoid filesystem processing. Use legally distributable test images rather than assume rights to BIOS/games/OS images.

**Raw block public contract (all physical providers).** One serialized request, one 512-byte sector, physical LBA and read/write chosen by requester. Presence/ready, block size/count, write protection where determinable, media identity/generation, bounded request-valid/ready with operation identity, data-valid/ready and stable backpressured stream/owned sector, qualified completion/result and explicit consumption/retirement. Exact widths follow native stream/Wishbone composition. No filesystem policy, file offset, guest geometry or application access policy inside USB. Reject unsupported geometry, range/overflow, stale generation/unavailable media. No indefinite bus wait. Admission is not success. Read data visible as valid sector only after complete validated transport (USB requires successful validated CSW; other providers use their qualified completion). Fully stage immutable write until disposition; distinguish definite rejection/failure, success and uncertain possible write. Timeout or invalid CSW after possible acceptance is not proof nothing was written. No automatic uncertain-write replay, stale response or retargeting on reconnect. BOT success alone not power-loss durability. Physical provider owns live transfer, wire/sector RAM and protocol state, not mount ownership.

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
    Invalidating: Invalidating — revoke generation on entry
    Invalidating --> Unmounted: Retire work, handles and caches
```

**Portability proof now:** run the unchanged FAT/image implementation against a non-USB in-memory raw block FAT volume, including a fragmented image, offsets/sector crossings, bounds, injected errors, media change and read-only mount/eject/retirement semantics. Compare logical results with direct host-image service and physical G2 USB. A second logical-image mock alone does not prove physical storage independence. This demonstrates dependency isolation, not a real SD driver, timing or board operation. No Nexys board required for G2 completion.

## 7. Portability limits (no additional board deliverable)

### 7.1 Alternative peripheral providers

[Digilent Nexys4 DDR reference manual Rev C §§8,12, pp.10–11/22](https://digilent.com/reference/_media/nexys4-ddr/nexys4ddr_rm.pdf) and [schematic sheet 4](https://digilent.com/reference/_media/reference/programmable-logic/nexys-4-ddr/nexys-4-ddr_sch.pdf#page=4) distinguish the onboard PIC24 USB host from a raw USB PHY. The FPGA receives one boot keyboard **or** mouse via PS/2 (F4/B2), not USB packets, simultaneous independent HID, hub or runtime USB MSC. Thumb-drive configuration is not block access. The microSD bus is relinquished/power-cycled after configuration. Pinned LiteX-Boards `2ccda1274d9a00088af3407bc93f0c7dd4892981` [platform](https://github.com/litex-hub/litex-boards/blob/2ccda1274d9a00088af3407bc93f0c7dd4892981/litex_boards/platforms/digilent_nexys4ddr.py) and [target](https://github.com/litex-hub/litex-boards/blob/2ccda1274d9a00088af3407bc93f0c7dd4892981/litex_boards/targets/digilent_nexys4ddr.py) expose PS/2 and native/SPI SD. Those files are not currently vendored; LiteSDCard closure is future work. Verify revision, SD handoff/power, pins/card detection and timing if used. The non-DDR Nexys4 is a different board; Nexys A7 is the renamed DDR family, not proof all revisions match.

PS/2 is a sanitized input provider; SD is an independent raw-block provider. Neither is a USB PHY. Use keyboard **or** mouse with virtual complement/joypads where appropriate. Reuse upstream SD controller and minimal block adaptation when authorized; not a new SD stack. Preserve the same application source and disk-image path where capabilities permit; same image service and application semantics subject to actual capabilities and qualification. No binary/performance or device equivalence claim.

### 7.2 Replaceable physical USB adapter

A separately qualified expansion interface (e.g. [USB host Pmod precedent](https://github.com/nand2mario/usb_host_pmod)) may expose direct D+/D− LS/FS signalling or a suitable external PHY. Preserve the common RTL, ISA, applicable common procedures and adapter-private leaves (§4.3). HS 480 Mb/s does not follow from connecting two pins; LS 1.5 Mb/s and FS 12 Mb/s also require electrical and timing qualification. Verify voltage, impedance, slew, differential/single-ended receiver behavior, speed-dependent J/K/SE0, sampling/recovery, turnaround, pulldowns, series components, protected 5 V VBUS, overcurrent/ESD, bank compatibility and root/host timing including FS hub/LS PRE where applicable. No unqualified connections or compliance claims. [USB 2.0 specification](https://www.usb.org/document-library/usb-20-specification), ULPI, PHY and FPGA requirements govern. Historical direct-pin source evidence is retained in §11 and PROGRESS. No second PHY, board, new dependency or driver implementation is included.

### 7.3 Provider selection

Use existing LiteX Python elaboration/project manifests, selecting available native and virtual providers per role. G2 first: USB inputs and storage, configured `/DISKS/SYSTEM.IMG`, and required real virtual/mixed paths. Future Nexys example: PS/2 keyboard, virtual mouse/joypads, SD block provider and same image path. Omit unused hardware according to actual capabilities and VIO requirements; no new driver registry, environment per board or speculative backend.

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

Use selected shared/peripherals ownership; do not enforce speculative submodules or duplicate an existing diskio abstraction. Board file owns physical binding, not hub enumeration/USB policy. The USB engine has independent build/test/package entrypoints (native LiteX/Migen or reviewed Verilog and generated synthesizable RTL as appropriate); board integration uses existing composition and ISE constraints. Exact filenames and wrappers are routine implementation choices. Application-specific mounting policy, filenames, arbitration, translation, presentation and first host transport glue belong under the project. Platform `host/` owns platform lifecycle/control. Keep the initial project-specific companion local; promote reusable host-side endpoints/display components only when demonstrated and reviewed. Keep display application/board integration out of USB. Do not silently move unrelated code. Existing source policy requires demonstrated reuse suitability; independent component portability is a current deliverable. Demonstrate board-free source closure, component tests, no reverse imports, documented interfaces and independent packaging rather than requiring another physical board. No speculative universal framework or pre-created future backend directories.

Use selected upstream implementations, original names and exact source hashes/license notices, review dependencies and generated artifact rights. PanoLab-owned GPL-3.0-or-later policy remains; do not relicense other work or assume BIOS/ROM/image distribution rights. Review any LGPL/GPL combination and generated-content/bitstream redistribution obligations separately. Preserve original USB reference provenance, license/attribution for any adopted sources and upstream-compatible contributions; FatFs is historical study only. Provide RTL, microprogram, assembler/encoding, ROM and exact build configuration, documented interfaces and known-device/geometry limits, source closure, reproducible verification, timing/resource and physical evidence and license notices. Separate qualification of second board from component packaging. Ordinary native application users need not adopt entire lab or build system. Return proven general interface findings to Virtual I/O Exploration and suitable upstream fixes to their maintainers later; no duplicate active authority. No separate repository or license change authorized here. Use independently obtained licensed AMD media and applicable entitlement; ordinary Spartan-6 WebPACK coverage must not be assumed to include LX150 (UG631 Table 2-1). No vendor media/key redistribution or inference that legal use permits redistribution. Preserve [toolchain isolation and artifact handoff](../../../docs/TOOLCHAIN_MCP_CONTRACT.md).

## 9. Resource objectives, milestones and acceptance

Qualify one CPU-less USB component before the independent image service and complete integrated Console. Approval per §1.

### 9.1 Selected implementation and resource budget

Use §4.2–4.3 boundaries. Original parent §25 complete raw USB review target ≤2,500 LUT, ≤6 × 18-Kbit blocks (~12 KiB usable allocation at 2 KiB/block), zero soft CPU and DDR2. Four blocks (~8 KiB) stretch only. Selected 18-bit control word, initial 2048 words/11-bit PC (4.5 KiB raw instruction storage including parity bits, two BRAM18 blocks), ≤3 KiB logical data; include physical packing, ports, context, CDC, adapter extension, common aperture and completions. The six-block review target is unchanged; verify ISE RAMB16BWER ×9 mapping, INIT/INITP initialization and functional readback of all 18 instruction bits. Actual overflow or material excess is a blocker requiring owner change control, not a reason to silently shrink functionality, change the width or add a processor. Independent read-only FAT service target ~1,000 LUT/~8 KiB, combined native USB + image service ~3,500 LUT/~20 KiB. These are review objectives, not guarantees or measured integrated fit. Historical Slot1 reference 5,527 LUT/~15 KiB memory-equivalent (7.5 BRAM18 capacity equivalents including BRAM9; entire reference, not isolated PMC). Conditional arithmetic on XC6SLX150 92,152 LUT and ~536 KiB ordinary usable 32-bit memory organization excluding parity: 83,125 LUT (~90.2%) and ~501 KiB (~93.5%) left after baseline and target native services, before incremental Console/VIO costs. DDR2 unallocated. Actual vendor occupancy, packing and timing determine available fabric; no claim exact application fit. Historical non-equivalent reference measurements are recorded in §11 and PROGRESS, not current allocations. No general-purpose processor or software-stack allocation in R6; common aperture and single ROM included in native budget. Native one active LUN0; multiple drives, isochronous, nested hubs, mandatory composites, Multi-TT qualification, arbitrary endpoint sizes and full TinyUSB compatibility remain outside this initiative. A future application may use the fixed controller's actual advertised capabilities. Measure resources at each substantial milestone; identify expensive structures, sharing/encoding/packing, stop for owner review on material excess. No fallback architecture or silent feature reduction.

**Console implementation.** Native LiteX video/G2DVI/Terminus small text dashboard: input status/role/provider/errors, mounted image and sector hex/ASCII. Coherent application semantic state drives independent local/remote sinks/resync; no duplicate framebuffer, authoritative lossy mirror, shell or OSD. Apply per-role and raw/image ownership (§§5–6); release held state/generation on switch/loss and deduplicate relative deltas. Reject READ CAPACITY(10) sentinel; 512e eligible only with 512-byte logical sectors. Required native cold start, real virtual-only, mixed and equivalent simulation. Designated bounded 32-bit Wishbone registers/memory via existing Etherbone first, generated description and project-local companion; no indefinite bus wait, unrestricted memory or second MAC. Optional native L2 only on approved measured need; PMC unchanged.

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

**G2USB-04 · Illustrative verification relationship.** Requirements: §§2,4.1,5.1,6 and 9; parent §33 and VIO FINAL verification rules. Text equivalent: shared scenarios compare native-only, virtual-only, mixed and simulated providers. Separate native protocol, routed timing/resource and physical USB evidence is mandatory; routed timing/resource evidence also feeds Console acceptance. The unchanged FAT/image service runs against both physical USB raw blocks and the non-USB model. Both component and Console acceptance are required.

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

    R["Non-USB raw FAT model"] --> F["Unchanged FAT/image service"]
    N -->|Physical USB raw blocks| F
    F --> I["Compare fragmented image, bounds and errors"]
    N --> I
    V --> I

    U["Independent USB protocol and RTL verification"]
    T["Routed timing and resource evidence"]
    H["Physical ULPI and USB qualification"]
    U --> Q["Portable USB acceptance"]
    T --> Q
    H --> Q
    T --> A

    C --> A["Console acceptance"]
    I --> A
    A --> E["Initiative acceptance"]
    Q --> E
```

### Exclusions

No purchase, second physical board or Nexys4 DDR SD/PS2 implementation, GPIO soft PHY implementation, other MCU/Linux provider implementation or universal PHY ABI now. Those are accommodated architectural cases, not first deliverables. No full ao486/z486/PCXT/NES port, comprehensive OS or OSD, every USB device/class, nested hub or mandatory composite support. No CPU/MCU, hybrid, RTOS, conventional host stack, DDR2 allocation or competing host in these USB and image services; no filesystem/image/guest interpretation inside USB. This does not constrain a future consuming machine core's own processor or memory design. No implicit raw access while image mounted or implicit writable-image permission. No unrelated PMC/PRP/ICAP/slot0/flash, host infrastructure, toolchain replacement, global policy/Virtual I/O standard revision, new common bus/framework, duplicate MAC or broad upstream migration. If a genuine prerequisite affects another initiative, identify and obtain explicit scope approval. No implementation/hardware authorization from this draft.

## 10. Execution ladder — four gates, ten revisions

**Planning only; no execution authorization.** This ladder sequences the selected architecture and all existing requirements in §§1–9 without changing them. Architectural baseline: [published cleaned R6, platform commit cac934383e7c1fce30e4bdc3d38ac6e2e6fb516e](https://github.com/sirchuckalot/panolab-direct/blob/cac934383e7c1fce30e4bdc3d38ac6e2e6fb516e/specs/plans/g2-usb-console/PLAN.md), SHA-256 `39dc77c9de92286b13cc16b42be0b4e17a04f922d253f856718e31b6bcc33c8d`. Owner review and approval of this updated exact directive and explicit execution direction remain prerequisites (§1 and AGENTS.md). The ten revision labels below are implementation checkpoints, not architecture revisions. §9.2 is the mandatory detailed acceptance sequence; §9.3, parent/final specifications and applicable standards remain controlling. Do not trade completeness for a date.

### 10.1 Shortest authorized path to a working product

| Gate / revision | Build and demonstrate | Required checkpoint |
| --- | --- | --- |
| G1 Bring-up · R1 (M1) | Begin with the bounded reuse inventory (§10.2), then integrate the actual register-only diagnostic slice with unchanged PMC/BSP. Run existing/repaired direct simulations, elaborate and compile immediately; route ISE, check wiring, clock/reset, DIR/NXT discrimination and PMC isolation. After physical authorization and verified constraints, volatile JTAG and actual 24/60 MHz measurements; ≥20 complete ID quartets and ≥3 distinct Scratch patterns in **each of two sessions**. | M1 complete; report simulation/route/physical evidence separately; no enumeration. |
| G2 Common controller · R2 (M2 entry) | Build the production packet/transaction engine and sequencer, actual common instruction semantics, assembler, native kernel and bridge witness (§4.3, §10.2). Exercise the real aperture and abstract adapter-leaf witness, all M2-entry traffic, timing, admission/ownership, cancellation, saturation, CDC, fault and 18-bit initialization tests. Route actual native kernel; account occupancy, packing, latency and resources. | M2-entry PASS before advancing; freeze qualified encoding/capacity and interface semantics. No toy second host or full HCD. |
| G2 · R3 (M2) | Physical HS root/hub enumeration and management, SOF/CRC/control, four ports, confirm actual Single-TT and recovery. | M2 PASS. |
| G2 · R4 (M3) | FS/LS split operation in both directions, TT reservation/windows, retries and mixed-speed admission; actual descriptor timings and simultaneous modeled 1 ms periodic workloads under storage. | M3 PASS; not inferred from HS. |
| G3 Native USB product · R5 (M4) | Boot keyboard/mouse, one then two supported joypads; actual four-input HID-only workload with continuing hub service, normalized events, ownership, saturation and reconnect. | M4 PASS. |
| G3 · R6 (M5) | HS/FS BOT/SCSI LUN0, actual thumb drive and eligible HDD reads, raw sector integrity, recovery, faults and concurrent HID. Separately authorized disposable-sector writes/readback with unchanged neighbors and uncertain-outcome protection. | M5 PASS; no FAT dependency, no unauthorized media writes. |
| G3 · R7 (M6) | Finish native ROM and qualify all A–E, V01–V24, HS/FS/LS and final ROM-only witness; actual ISE route/resources (≤2,500 LUT/≤6 BRAM18 review target, zero CPU/DDR2), independent package. | M6 PASS; qualified reusable USB host delivered. |
| G4 Console · R8 (M7a → M7b) | First native dashboard/authorized raw diagnostic lease; **accept and publish M7a before beginning M7b**. Then actual virtual input/image/display, mixed providers, designated PMC memory binding, lifecycle and equivalent simulation. | Two ordered checkpoints within R8: M7a then M7b; neither skipped. |
| G4 · R9 (M7c) | Independent CPU-less read-only fixed-path fragmented FAT/image service, unchanged on raw model and USB, host-file bypass, invalid geometry/chains/bounds, lease retirement/rebinding. | M7c PASS, including raw lease fault tests. |
| G4 · R10 (M7d) | Integrated cold-start native, real virtual-only and mixed, coherent displays, exact logical sectors, isolation/fault/reconnect, route/resources, source/license and release evidence. | M7d and initiative acceptance; independent USB and full Console deliverables complete. |

Compile and run the first relevant regression as soon as R1 is authorized and source/fixture prerequisites allow, rather than spending a separate gate on speculative architecture. Aim for the first compiled and simulated diagnostic on the first execution day; no guarantee of physical acceptance or complete USB that day. No new gate is needed for ordinary debugging. Each revision may contain several bounded corrective iterations; test the changed behavior and applicable retained regressions before acceptance. Checkpoint accepted evidence, not a process exit. Keep earlier accepted work intact and do not promote later dependent revisions past a failed checkpoint.

### 10.2 Reuse and microcode foundation (R1/R2, not another architecture study)

At R1 entry, inspect the exact source/manifest/registry, original artifact and usable direct tests; record a concise reuse map in the owning implementation evidence/PROGRESS, with source path/revision, license, interface, tests to retain, and disposition (reuse, adapt or reference only). Select only applicable components; no dependency import or speculative framework without authority. The PMC manifest currently selects Migen `22514969`, LiteX `afed6623-pristine`, LiteEth `a54c730c-pristine` and LiteX-Boards `2ccda127`; verify effective bindings rather than taking an older registry entry by name. Inspected candidates at the published baseline include:

| Need | Existing source to inspect and reuse where suitable |
| --- | --- |
| ULPI register slice and regression | Original archive `rtl/{usb_subsystem,ulpi_link,ulpi_reg_access}.v` and direct benches, known DIR/NXT defect and board-reference sources (§4.3). Retain useful proven behavior; do not assume old clock/constraints are qualified. |
| Board/transport/diagnostics | `boards/pano_g2_rev_b/bsp.py:attach_g2_management`, `shared/pmc/management.py`, `projects/prp/uart_window.py`, current project manifests and generated CSR metadata; existing Etherbone designated Wishbone, no new stack. |
| Streams, CDC, timing, memory | Pinned Migen `genlib/cdc.py`, LiteX `soc/interconnect/{stream,wishbone}.py`, `soc/cores/freqmeter.py`, LiteEth `frontend/etherbone.py`; review reset/ownership and actual packing. Optional pinned LiteScope `b28dccce` for justified diagnostics, not a transport. Reuse existing vendor build/constraint path. |
| Protocol and ROM routines | Exact UKP original/dualport, TinyUSB, CherryUSB and original USB specifications/references in §§4,11/PROGRESS. Extract reusable sequencing, parameterization and tests, not a competing host, CPU stack or bit-level instruction scheme. Preserve provenance and licenses; do not copy assumptions of another PHY/topology. |
| Console/virtual I/O | Existing native LiteX video/G2DVI, Terminus snapshot `88599604`, bounded Wishbone/Etherbone, stream/CDC and host interface; apply the approved source-ownership and application-side arbitration contracts. Inspect actual available implementation before reuse. |

At R2 entry, derive a small routine/primitive and state/buffer map from actual representative native and bridge transaction traces, not a new ISA search. Reuse common operations for context selection, bounded byte/field access, SETUP/data/status, submit/yield/result, retries/recovery, deadline/admission, cancellation/retirement and generation fencing. RTL owns wire timing, CRC/PID, immediate ACK, toggles, split/TT/PING and committed byte ownership (§4.2–4.3); native microcode owns enumeration, hub, HID and BOT/SCSI policy; bridge microcode dispatches externally requested operations through the same aperture/engine. Parameterize shared procedures; keep PHY-only steps in the adapter or small stable symbolic leaves with bounded result/clobber contracts. Use one shared source and compile-time linking; portable/private escape semantics and capability differences remain as §4.3. Define only necessary instruction meanings within fixed 18-bit prefixes, 11-bit initial PC/2048-word store and existing operand/extension convention; no width/namespace change, second engine, profile-specific RTL or runtime swap. Verify assembly listing, code/data/padding counts, actual latency and same-structure ROM witnesses at M2 entry; a full native ROM remains M6 evidence. The map and encoding are implementation artifacts owned with the code, not a new governing architecture or extra gate.

### 10.3 Delegation, acceptance and actual blockers

- **Freedom:** implement within the approved gate: opcode meanings/predicates and operand details within the selected format; routine factoring, context and buffer packing, FSM/pipeline/CRC/CDC/scheduler details, use of applicable existing LiteX/Migen/shared components, test harness and ordinary defect fixes. Prefer reuse; if a candidate is unsuitable, show the actual interface/test/resource limitation and use an in-scope mechanism consistent with the selected architecture. No unnecessary reimplementation. A different explicitly selected component, dependency substitution or changed externally visible contract requires owner change control, not silent agent discretion.
- **Fixed:** architecture, ownership boundaries, selected components/transport, 18-bit format/prefixes and adapter namespace, one sequencer/one shared engine, compile-time ROM substitution, native/bridge/adapter contracts, CPU-less USB/image, zero DDR2, selected devices/roles/physical limits, resource objectives, gate order, complete acceptance. No hybrid, alternate controller, new board/PHY/HCD, new framework or new feature. No silently reduced test/workload, alternative architecture or substitute evidence on failure.
- **Before each revision:** verify exact approved directive commit/path/SHA-256 and authorized scope, clean/published predecessor, intervening changes, prerequisites and fixture/permission status. ChatGPT assigns one bounded Codex job with required evidence and stop conditions; Codex implements and tests, returns terminal results. ChatGPT independently checks source diff against §10 and §§1–9, actual test/route/physical evidence and reuse decisions. Correct only in-scope defects. Before checkpoint publication inspect the entire outgoing range; commit/push accepted scoped work and synchronize PROGRESS/roadmap per AGENTS. Record source/ROM/artifact hashes, tests, measurements, known limitations, status and next revision. Do not wait for another owner prompt after each accepted checkpoint if execution authority covers it.
- **Stop rule:** if a real correctness, timing, resource, safety, dependency, fixture or authorization blocker persists after reasonable in-scope correction, stop affected and dependent progression. Record exact failed requirement, reproducible evidence, last accepted checkpoint, what was tried, and the smallest owner decision or fixture needed. No architecture replacement or waiver; owner-approved published change control required for material deviations. Continue independent authorized work only within its current scope. No fabricated pass. Resolve ordinary implementation questions without owner input; ask only for actual missing decisions/permissions or physical assistance.

### 10.4 Known readiness gaps before execution

No new architecture decision is identified as necessary to start R1. The owner reports a thumb drive and wireless keyboard/mouse receiver attached, but the attachment, device identities, descriptors, speed/profile and media contents have not been verified. Do not assume the receiver is a supported boot HID device, two independent ports or mandatory composite support; use actual enumeration when M2/M3 allow, and obtain suitable independent fixtures if required for M4/M6. Check availability of the Rev B/JTAG route, valid pin/clock/reset and measurement capability for M1, known FS/LS inputs, two supported joypads, HS/FS mass storage and eligible HDD, local display, host link and known fragmented image for the corresponding gates. These are readiness/qualification questions, not architecture alternatives. Request physical attachment changes only when required; no remote claim of a connected device without evidence. Explicit execution approval, volatile physical programming scope and separate disposable-medium write authorization remain outstanding. No flash or production-media write. Do not read/enumerate/program the board during this planning task. Missing later fixtures need not prevent authorized early compile/simulation; never count an unavailable mandatory case as passed.

## 11. Historical rationale and evidence (non-normative)

The exact earlier [published R6 plan](https://github.com/sirchuckalot/panolab-direct/blob/87b8a5249d3f2a8b0a81e37f1ed1240bd6190dfc/specs/plans/g2-usb-console/PLAN.md) retains the complete decision narrative, candidate tables, citations, archive provenance and review IDs. [PROGRESS.md](PROGRESS.md) retains dated findings, measured studies and reciprocal audit records. Neither constitutes an alternative implementation.

| Decision history | Rationale and disposition |
| --- | --- |
| Board/application | G2-first uses available Rev B and existing lab evidence. KV260/KR260/Tang/ULX3S and PC/XT, NES, MSX, Next186, ao486, z486 remain research. Native USB was the strategic missing capability; the actual native/virtual Console exercises all target classes without a retro-system port. |
| Toolchain/community | Modern development container and isolated licensed ISE 14.7 preserve vendor stages; two disposable install/build/disposal tests are historical evidence, not deterministic bitstream or second-user cold-start proof. Community contribution/independent release are objectives, not adoption predictions. [Architecture](../../../docs/ARCHITECTURE.md), [evidence](../../../docs/EVIDENCE.md), [fresh installation](../fresh-installation/PLAN.md), [KV260/x86 research](../kv260-x86-exploration/PLAN.md). |
| Controller | R4/R5 CPU, RTOS, TinyUSB and FatFs hybrid studies retired. Reference procedures and test obligations inform one CPU-less streaming host. Native/bridge ROM-only substitution for fixed hardware. |
| Instruction/adapter | UKP 4/8-bit precedents motivate density analysis; selected 18-bit word uses Spartan-6 parity lanes at the same two-block allocation as 16 × 2048. Portable/private escape and assembly-time leaves avoid a second controller or per-adapter rewrite. |
| Storage/virtualization | USB raw read/write ends at BLOCK_0; fixed-path read-only image interpretation independent. SD/PS2 and host-file providers illustrate transport independence. Actual native and virtual operation both required. |
| Qualification | Existing PMC, JTAG access, historical G2 projects and source/measurement studies are not new USB, video, DDR2 or Console qualification. |

**Historical technical references and evidence.** [G2 reverse engineering](https://github.com/tomverbeure/panologic-g2), [G1 Z80](https://github.com/skiphansen/pano_z80), [G2 NES](https://github.com/skiphansen/panog2_nes), [G2 sniffer](https://github.com/skiphansen/panog2_usb_sniffer) and [G2 Linux](https://github.com/skiphansen/panog2_linux) establish prior uses and concrete USB/toolchain constraints, not a causal explanation for community inactivity. Historical 50 MHz VexRiscv/64 MiB DDR2 and reported 128 MiB installed capacity do not qualify current DDR2; zero allocation. Existing BSP/PMC evidence includes December 10 GMII phase correction and 1,000 randomized transactions/2,486 words without retries. Prior read-only JTAG scan IDCODE 0x3401d093, chain position 0, IR 6, cable firmware 18 after re-enumeration timeout confirms access at that time only.

Direct-pin evidence: [nand2mario UKP 678b0137](https://github.com/nand2mario/usb_hid_host/tree/678b0137bd32d1ca99fb2d48865f4eb1df712c4e) and [m1nl dualport f8f0b377](https://github.com/m1nl/usb_hid_host/tree/f8f0b377cfb9e87eec46260048269bc7adbaf836) share ancestry (Apache-2.0; verify lineage/rights before adoption). Original LS 12 MHz, 536 nibbles/268 B (185 instructions, 323 operands, 28 padding); dual LS/FS 60 MHz or LS-only 12 MHz, 1664 initialized B (686 instructions, 618 operands, 360 padding). Fixed address/restricted token CRC, SET_PROTOCOL-specific TX CRC16, unqualified RX CRC, limited HID, fixed SOF; not G2 HS/BOT/hub/TT. Historical Yosys 0.33 Spartan-6 maps: original 356 LUT1–6/315 FF/6 RAM32M/0 BRAM; dual 864 LUT1–6/473 FF/8 RAM32M/1 BRAM (three isolated parser substitutions). No ISE route, comparable functionality or G2 fit claim. [UltraEmbedded FS PHY](https://github.com/ultraembedded/core_usb_fs_phy), [FS SIE 81eb9f1](https://github.com/ultraembedded/core_usb_host/blob/81eb9f131dbb434a9047ae074fea5c31ef46ce5d/src_v/usbh_sie.v) (GPL-2.0-or-later notice), pinned LiteX FS/LS PHY and [Pico-PIO-USB](https://github.com/sekigon-gonnoc/Pico-PIO-USB) are reference mechanisms, not adopted dependencies. [TinyUSB](https://github.com/hathach/tinyusb) and [CherryUSB](https://github.com/cherry-embedded/CherryUSB) inform protocol/test obligations only. Prior VexRiscv isolated map 2397 LUT/6 BRAM equivalents, FatFs link-only 7052 B code/RO and 1636 B BSS are unequal-scope measurements. FatFs R0.14 corrupt chain 4→7→4 returned ABA/FR_OK rather than ABC, motivating mandatory finite cyclic-chain validation. See PROGRESS for exact study revisions and limitations.

The previous published record preserves detailed ISE entitlement/source links, independent-user reproduction criteria, MiSTer guest adapter references and rejected candidate comparisons. Preserve Git history and source/licensing provenance. This consolidation produces no implementation, new tests, timing/resource results or physical qualification.
