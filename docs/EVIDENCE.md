# Engineering milestone ledger

This is the curated record of significant published engineering changes,
in publication order, not a second Git history or a per-task worklog.
[AGENTS.md](../AGENTS.md#engineering-milestone-ledger) defines the binding
editorial ownership, entry criteria and commit discipline. Use
[architecture](ARCHITECTURE.md) for current design and operating state and
[operations](GETTING_STARTED.md) for supported procedures. The existing
historical evidence below identifies earlier checkpoints and their limits;
original reports link to the Git revisions that preserve them.

| Record | Scope and later evidence |
| --- | --- |
| [Published development milestones](#published-development-milestones) | Original commits in order, acceptance evidence and pending integration. |
| [G2 engineering handoff](#g2-engineering-handoff) | Earlier deployment decisions and the G2 development stopping point. |
| [LM1](../specs/LAB_MILESTONE_1.md) | Reinstall and six-service reboot on the already provisioned laptop before ISE. Preserves legacy paths and the separate LM2 simulation fixture. |
| [First Rescue build](RESCUE_BUILD_EVIDENCE.md) and [upstream review](../specs/PANOLAB_RESCUE_UPSTREAM_ADOPTION_REVIEW.md) | Source selection, initial generated BIOS/RTL and generic simulation. Later diagnostic evidence is recorded at iteration 15. |
| [LiteX environment recipe](#litex-bootstrap) | Initial bootstrap evidence, package and source pin rationale. Use the current installer and Docker recipe for provisioning. |
| [Unified development image](#unified-development-image) | Laptop image rebuild, 23 tests and generic BIOS simulation. Later warning cleanup removed the named stopped rollback container. |
| [Toolchain warning cleanup](#toolchain-warning-cleanup) | Warning-free BIOS, RX/RW segments, owner-local Buildx setup and exact stopped-container cleanup. |
| [Source migration](#source-layout-migration) | Isolated source-layout and build-equivalence evidence. The later external storage migration has a separate accepted operational result. |
| [ISE bring-up](#licensed-ise-bring-up) and [milestone review](#remote-ise-milestone) | Generic licensed jobs, network-license correction, eight-container checkpoint and preserved image identities. |
| [Remote iteration](https://github.com/sirchuckalot/panolab-direct/blob/2ab466ce9977dd8880eba4fbb5ce2906caa0b7c6/docs/REMOTE_ITERATION_ARCHITECTURE.md) | Historical staging and temporary maintenance design, with the restricted updater still pending. |
| [On-demand setup](#on-demand-ise-setup) | Existing stopped setup lifecycle and worker build. Setup creation from absence remains separate. |
| [Disposable ISE installation](#disposable-ise-installation) | Two fresh vendor installs, builds and verified resource disposal through the normal MCP route on the provisioned laptop. |
| [Fresh-host admission](#fresh-host-admission) | Read-only empty-home fixture. Full fresh-host install and reboot remain open. |
| [External storage runbook](#external-storage-cutover) | Historical owner-local migration procedure and rollback details. See architecture for the accepted cutover evidence. |
| [Rescue BIOS plan](RESCUE_IMPLEMENTATION.md) and [iteration 15](../projects/rescue/experiments/iteration-15/README.md) | Historical implementation design and later G2 diagnostic timing and simulation. Physical recovery and product qualification are open. |
| [Stock research](../research/pano-stock/README.md) | Physical stock discovery and readback, with private evidence and restore limits. |

## Published development milestones

Entries follow publication order in the verified development history,
starting at `9490e0c`. Each link identifies an original commit. Historical dates are verified UTC Git committer dates.
Related changes are grouped into meaningful milestones; older checkpoint
details are retained below.

| Milestone | Published commits in order |
| --- | --- |
| 2026-11-24 UTC — Pinned LiteX and unified rootless development image | [9490e0c](https://github.com/sirchuckalot/panolab-direct/commit/9490e0c8e7d938d593785c4d65cab4b2d2dfda5c), [27c0122](https://github.com/sirchuckalot/panolab-direct/commit/27c0122d0edb13a5118f254f4c0a705a6da854ad), [8878d1c](https://github.com/sirchuckalot/panolab-direct/commit/8878d1c998793519beb1e6a2c7f2d04c1d2e6c94) |
| 2026-11-24 UTC — Guarded BIOS warning cleanup, owner-local Buildx and rollback cleanup | [f03660d](https://github.com/sirchuckalot/panolab-direct/commit/f03660d759bd532834c4b1948e054dde69b963ea), [9e00f98](https://github.com/sirchuckalot/panolab-direct/commit/9e00f983376c13cc76a2f145c0009477cc686513) |
| 2026-11-24 UTC — Opt-in scoped GitHub publishing and authentication evidence | [04632b4](https://github.com/sirchuckalot/panolab-direct/commit/04632b4c26ef2efa03f7c08e3cfc8219abea2e6e), [3f28679](https://github.com/sirchuckalot/panolab-direct/commit/3f28679f2b50e2736d082d4fcef94e00bae5d695) |
| 2026-11-24 UTC — Source ownership standard and source-visible G2 layout with pinned provenance | [fa33395](https://github.com/sirchuckalot/panolab-direct/commit/fa33395bb907186e1d6f16fcf632fcee5786eb9a), [3286ab3](https://github.com/sirchuckalot/panolab-direct/commit/3286ab33b76885ce6b5c367b922c5d8f39601039) |
| 2026-11-24 UTC — Licensed ISE worker, immutable build inputs and temporary remote integration | [48782c2](https://github.com/sirchuckalot/panolab-direct/commit/48782c296224b69fc09cc854a5f1dfcd84283688), [3e5e6c3](https://github.com/sirchuckalot/panolab-direct/commit/3e5e6c37841bb4d1607886749268b2ce3cd5ced3) |
| 2026-11-24 UTC — On-demand setup, disposable licensed acceptance, read-only fresh-host audit and engineering handoff | [df741db](https://github.com/sirchuckalot/panolab-direct/commit/df741db54dc6ce55cd687c2153cddfbd81a34e10), [fdffa91](https://github.com/sirchuckalot/panolab-direct/commit/fdffa9159639793a33c3ae048b5f692115596fe4), [5e5768a](https://github.com/sirchuckalot/panolab-direct/commit/5e5768aefa3b309e624f3de1ae03b981261ff4e1), [ef250a4](https://github.com/sirchuckalot/panolab-direct/commit/ef250a4fe2641c27939027dcec0aba13e52cf37a) |
| 2026-11-25 UTC — Research root approval, stock G2 research and preserved Rescue iteration-15 checkpoint | [029141f](https://github.com/sirchuckalot/panolab-direct/commit/029141fc6b212660e781461c5e4f1c3aa41f4da8), [50e8529](https://github.com/sirchuckalot/panolab-direct/commit/50e8529d50d25a040ebbd982668c9a96d1f137f4), [9e79ad9](https://github.com/sirchuckalot/panolab-direct/commit/9e79ad9f0c5223d15c6eb89c4c6e25004f06472a) |
| 2026-11-26 UTC — Read-only canonical research mount | [817829e](https://github.com/sirchuckalot/panolab-direct/commit/817829e385ffc8297c17c65458115750316ca5a6) |
| 2026-11-26 UTC — Fail-closed admission, closed-loop correction, delegated authority and the independent Anchor boundary | [520fe64](https://github.com/sirchuckalot/panolab-direct/commit/520fe64a54d47a66c643bff6aefdd67b698d4abf), [7a33408](https://github.com/sirchuckalot/panolab-direct/commit/7a334086743002804cb8f9a12832842c549f10f7), [85ddd33](https://github.com/sirchuckalot/panolab-direct/commit/85ddd33fd252dbf0277c9cf741a2ed943e30d275) |
| 2026-11-26 UTC — Bounded text retrieval, external configuration and data, full read-only `/repo` with Git metadata masked, installer configuration and guarded cutover shipped together. Two follow-ups corrected external-directory admission and accepted the actual ISE setup and worker job record schemas. | [9549c19](https://github.com/sirchuckalot/panolab-direct/commit/9549c19402b59cf9e7aa1ed91e322dad9b2f4ec8), [897cd12](https://github.com/sirchuckalot/panolab-direct/commit/897cd12e8dc47765b58c246faff807db4783a90d), [31534ed](https://github.com/sirchuckalot/panolab-direct/commit/31534ed99072af490360a7882103031de8609594) |
| 2026-11-26 UTC — Documentation sweep and canonical agent launcher enforcement shipped together | [2ab466c](https://github.com/sirchuckalot/panolab-direct/commit/2ab466ce9977dd8880eba4fbb5ce2906caa0b7c6) |
| 2026-11-26 UTC — Final platform operations, architecture and research documentation consolidation | [db8b329](https://github.com/sirchuckalot/panolab-direct/commit/db8b329ff53f1b3d9874c91332c90226e48e4213) |
| 2026-11-26 UTC — Repository ownership and coherent commit discipline: formalized the existing document ownership map, dependency-ordered milestones and reviewed publication, with 193 independent Python tests and live canonical agent-policy verification. No new documentation files. | [2c488e9](https://github.com/sirchuckalot/panolab-direct/commit/2c488e9c23fc096b5f721afb2dff52c461f51ab1), [351a146](https://github.com/sirchuckalot/panolab-direct/commit/351a14647c2779b012ea3ae0a5c16544b42d5abf) |
| 2026-11-26 UTC — Licensed ISE result integration: corrected build-backed license reporting and integrity-checked, bounded TRACE retrieval. Both normal interfaces retrieved the historical 71,042-byte report (constraint coverage incomplete); fresh job `1795699429166374456` passed all six implementation stages, 20 ns constraint met (2.666 ns reported minimum period, 276 paths, zero setup/hold errors), 4,220,305-byte bitstream, license validated against that job. 202 Python tests and both Go build/test stages passed; rebuilt management images accepted on laptop. See [toolchain contract](TOOLCHAIN_MCP_CONTRACT.md). Not hardware qualification. | [9a35de7](https://github.com/sirchuckalot/panolab-direct/commit/9a35de7998cece688a306de188832a3907fbf5a1), [bc1ace2](https://github.com/sirchuckalot/panolab-direct/commit/bc1ace2adb815a4ec104fc26fc33a5dc4b2eefa9), [6e53368](https://github.com/sirchuckalot/panolab-direct/commit/6e533680cf37e42b6356929ac4f34b4cc3afaa69) |
| 2026-11-26 UTC — Single-owner engineering milestone ledger: established ChatGPT editorial ownership, Codex evidence handoff, material-milestone-only entries and immutable chronological references. No new documentation files; 202 applicable Python tests and live policy canary `a66809d35ead41b3ba56744228a764f3` passed. | [6efbbb3](https://github.com/sirchuckalot/panolab-direct/commit/6efbbb3f3c4a9e70dbbfbe1ed591d69ac494aff2) |
| 2026-11-26 UTC — Anchor Gate A design freeze accepted: owner approved A-01, preserving the qualified factory identity erase unit in place by default and permitting relocation only with verified necessity, preservation and recovery. Adopted PLR-ARCH-001 v1.2.0 as sole normative product specification; captured selected components and all Q01–Q25/Gates A–G in [Anchor](../projects/anchor/README.md). Independent verification: 436 checkpoint inventory hashes, nine upstream pins, 23 stock tests, 19 matching diagnostic firmware files, 204 platform regressions; 28 historical regression groups reviewed. Gate B implementation, sanitized factory-record contract and fresh Anchor timing remain open; no board acceptance or physical operation. | [f1aa4fc](https://github.com/sirchuckalot/panolab-direct/commit/f1aa4fcc366a313310b09cb2bd08c2c775cd4ee5) |

For current commit rules, see the
[mandatory development process](../AGENTS.md#mandatory-development-process).

- **Storage cutover.** Laptop verification recorded 172 migration tests,
  about 43 GiB transferred and verified, and seven services restored.
  Licensed ISE smoke job `1795685528446716627` passed all six stages and
  produced a 4,220,305-byte bitstream. See the
  [accepted migration baseline](ARCHITECTURE.md#accepted-external-storage-and-source-mounts).
- **Launcher and documentation.** Managed startup canary
  `2281bc2389b944f2a22a7283b0eacbc6` verified startup with canonical root
  instructions. Documentation consolidation recorded 193 passing Python
  tests and reduced first-party documentation candidates from 47 to 36,
  excluding upstream and frozen material.
- **Remaining qualification boundaries.** Full fresh-host installation,
  complete reboot qualification for the current topology and physical FPGA
  qualification remain open. Historical timing coverage is not inferred
  from a successful implementation build.

## Published focused-branch PMC milestone

2026-12-01 UTC — Provisional Gate A engineering baseline on `pmc`, not
integrated into `development` and not independently accepted by Codex.
Owner-authorized fallback, hardware DHCP lifecycle, component-owned source
layout, and stable common CSR/host contract established in order:
[80e824c](https://github.com/sirchuckalot/panolab-direct/commit/80e824cb7dfb828e3a8d2e094c970558c8024d86),
[ecd561a](https://github.com/sirchuckalot/panolab-direct/commit/ecd561a4fa9f4223682fea22ae01766e52fdd43c),
[cbd1c1e](https://github.com/sirchuckalot/panolab-direct/commit/cbd1c1e71aed424296282a0bcbbd699a943ddbee),
[bba0718](https://github.com/sirchuckalot/panolab-direct/commit/bba07186f3627975a28365cd7d13943f8720617e).
Laptop canonical-mount regression: 10/10, four snapshot integrity and
import-origin checks, native CSR CSV consumed by CommUDP/CSRBuilder,
actual Rev B Spartan-6 component RTL elaboration. No upstream edits.
See [PMC implementation contract](../specs/PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md)
and [component tests](../shared/pmc/README.md). Gate B connected network and
complete project source closure, board ICAP, app Ethernet, vendor timing,
resources, physical qualification and independent Codex audit remain open.
No device or ISE operation was performed.

2026-12-01 UTC — Provisional Gate B1, Etherbone management endpoint and
bounded designated Wishbone attachment:
[f7288bf](https://github.com/sirchuckalot/panolab-direct/commit/f7288bf97025159a8ad359fe116762e26abd59d5)
corrects the pinned Migen write-only memory simulation lowering (provenance
and file checksums updated on the focused branch);
[4886a14](https://github.com/sirchuckalot/panolab-direct/commit/4886a14a04f03f3fe70018dda14aa6a1b88114db)
connects native Etherbone to the common bank and optionally to a bounded
application slave. Laptop canonical regression 15/15, plus nine existing
Migen tests on the repair candidate and six registry tests. Actual Etherbone
probe/read/write packet simulation through the 8-bit UDP crossbar verifies
identity, command isolation, app timeout, late ACK quarantine and subsequent
common access. See [Gate B1 component evidence](../shared/pmc/README.md).
No complete Ethernet datapath, project build, vendor qualification or
physical operation; Gate B and Codex audit remain open. Development/main
unchanged.

2026-12-01 UTC — Provisional Gate B2a, connected management-only Ethernet
datapath:
[e173b84](https://github.com/sirchuckalot/panolab-direct/commit/e173b84d88942b64b6ee6c3176d45a3798357cb2)
adds opt-in native LiteEth RX admission and strict DHCP reply checks;
[e91905e](https://github.com/sirchuckalot/panolab-direct/commit/e91905eeea8cd9b753dc2c5ee3dbe6b537d8cbd8)
assembles one native LiteEthUDPIPCore, DHCP, Etherbone, identity and
lease-aware receive/bus gating. Laptop evidence: 19 canonical tests passed,
plus the complete Ethernet-frame simulation on byte-identical candidate
sources (113.221 s), including DHCP, ARP, Etherbone identity, bad FCS and
wrong-destination rejection. See [PMC component evidence](../shared/pmc/README.md).
Rev B connected RTL elaboration passed. Full-stack lease turnover under
outstanding traffic, Etherbone address alignment, buffering/resource review,
B3 project closure, later gates and Codex audit remain open. No vendor
implementation or physical operation; development/main unchanged.

2026-12-01 UTC — Provisional Gate B2b address/retry boundary checkpoint:
[2a3f811](https://github.com/sirchuckalot/panolab-direct/commit/2a3f811ef42ed9af539b675cf9d5b0d5a1ecacf4)
enables strict Etherbone local byte-address alignment/overflow validation
before any bus access and preserves DHCP transaction sequence across timeouts.
The canonical laptop regression passed all 20 tests in two batches
(19 tests in 12.824 s; complete Ethernet simulation in 113.876 s), after
the combined invocation returned an internal execution error. Exact cause
unconfirmed; no skipped tests or changes to the execution service.
See [PMC component evidence](../shared/pmc/README.md). Full-stack lease
turnover, buffer consolidation/resource qualification, B3 and later gates,
and Codex audit remain open. No hardware operation or ISE implementation.

2026-12-01 UTC — Provisional Gate B2b lease-turnover isolation checkpoint:
[39e090e](https://github.com/sirchuckalot/panolab-direct/commit/39e090ebf0aa483e583016e988d5eca68779c7ea)
drains an admitted bounded bus cycle and resets only the management network
before DHCP reacquisition; preserves the physical PHY, identity, XID sequence
and application timeout quarantine. No new third-party changes. The prior
baseline reproduced failure to discover promptly with ARP outstanding at
expiry. Canonical laptop regression: 24/24 in 18.196 s, including changed-IP
and same-IP turnover, queued command discard, app timeout/late ACK, unequal
clock reset handshake, PHY boundary and Rev B elaboration. See
[PMC component evidence](../shared/pmc/README.md). Buffer optimization,
B3, vendor CDC/timing/resources, physical qualification and Codex audit
remain open. No vendor build or hardware operation.

2026-12-01 UTC — Provisional Gate B2b management packet sizing:
[ac8cee3](https://github.com/sirchuckalot/panolab-direct/commit/ac8cee336c7df2ecae69eaabe765e7fc35dd23d1)
adds opt-in native MAC TX packet FIFO sizing;
[23ef152](https://github.com/sirchuckalot/panolab-direct/commit/23ef152f6ce329bef1f3da46010eba0a226fe5df)
selects 512 PHY words for bounded management TX while preserving full-size RX.
Rev B elaborated logical memory fell from 75,657 to 57,225 bits (24.4%);
not vendor BRAM mapping. Canonical laptop regression 25/25 in 18.857 s,
including full-size DHCP OFFER, uninterrupted TX/FCS, inventory and source
integrity. See [PMC component evidence](../shared/pmc/README.md).
B3, full-size application TX, vendor resource/timing, physical qualification
and independent Codex audit remain open. No vendor or hardware operation.

2026-12-01 UTC — Provisional Gate B3 standalone PMC source qualification:
[1f5aac5](https://github.com/sirchuckalot/panolab-direct/commit/1f5aac5176a04d776dbf67b29bd5aa0d6c46c62c)
establishes the [PMC project](../projects/pmc/README.md) with a four-snapshot
manifest, CPU-less registry launch and native Rev B source-only generation.
Isolated closure with Rescue/Anchor and unrelated snapshots absent:
28/28 tests, build PASS. Canonical checkout: 28/28 in 18.696 s, build PASS,
six existing Rescue source-registry tests PASS. Generated RTL/UCF/ISE
inputs/CSR CSV and hashed source evidence retained in the workspace.
Explicit reference and PHY input period targets verified in UCF.
Fixture identities only; reconfiguration disabled. Immutable vendor worker
staging, generated clock/CDC timing, licensed implementation, ICAP,
application Ethernet, physical qualification and Codex audit remain open.
No third-party changes, vendor execution or programming.

2026-12-01 UTC — Provisional Gate C Spartan-6 ICAP source qualification:
[6131ef3](https://github.com/sirchuckalot/panolab-direct/commit/6131ef3ca947a5751d879386aecb43431fabee3b)
adapts the upstream LiteX ICAP architecture independently of the frozen
Rescue ICAP work, using the XC6SLX150-2 native 16-bit primitive and UG380
MultiBoot sequence. Board-qualified logical-slot interface, one-shot
sequencer and 7.8125 MHz divided clock; no upstream changes. Laptop
canonical regression 31/31 in 18.990 s; isolated declared-source
regression 31/31 in 19.051 s. Both disabled ordinary build and explicit
synthetic ICAP source fixture built, with unchanged host CSR rows and
verified 128 ns constraint. See [qualification project](../projects/pmc/README.md).
Actual flash destinations/read opcode, reset interruption and primitive
behavior, vendor timing/resources, physical recovery and Codex audit
remain unqualified. No hardware operation or vendor implementation.

2026-12-02 UTC — Provisional Gate D optional application Ethernet source qualification:
[bd08912](https://github.com/sirchuckalot/panolab-direct/commit/bd089122260ba532ad1dcbc64586a9db2e4a27fc)
adds an opt-in raw L2 TX hook to native LiteEth; 
[6400817](https://github.com/sirchuckalot/panolab-direct/commit/64008176c64e9405decdc152266c37e86dccf291)
implements independent application packet queues and management-priority
frame selection, with no optional hardware when disabled. Isolated 36/36
(26.796 s), canonical 36/36 (26.732 s); both Rev B source fixtures built
with ICAP, unchanged CSR ABI, checked source integrity. Application
RX overflow, incomplete TX, simultaneous continuous TX and identity
read, destination routing, FCS, lease turnover and queue reset tests pass.
Logical memory 57,225 bits disabled and 124,833 enabled; enabled resource
budget is a significant open risk, not accepted. See
[PMC component evidence](../shared/pmc/README.md). Gate E immutable staging,
vendor utilization/timing and buffer optimization, physical recovery and
independent Codex audit remain open. No ISE execution or hardware operation.

2026-12-02 UTC — Gate E first routed PMC implementation baseline (not qualified):
[a56de32](https://github.com/sirchuckalot/panolab-direct/commit/a56de32be8811e6ec1eab4cb2d75dc131820f18b)
removes the legacy PLL TIG from the PMC fixture only, after NGDBuild
rejected an optimized-away net. Isolated and canonical 36/36 regressions,
verified source equivalence and immutable staging. ISE jobs
1796176706746333051 and 1796176866925699646 completed all six stages.
Management/optional Ethernet respectively: 5156/5596 LUTs,
3386/3551 registers, 3.5/7.5 BRAM18 equivalents, 0/0 DSP;
125 MHz system slack -1.258/-1.197 ns. Both fail timing and LUT
targets; optional variant also fails BRAM target. See
[project baseline and exact report digests](../projects/pmc/README.md).
Further optimization, complete clock/CDC coverage, diagnostic review,
independent audit and physical qualification remain open. No programming.

2026-12-02 UTC — Gate E2 measured compact IPv4 checksum:
[c18e53f](https://github.com/sirchuckalot/panolab-direct/commit/c18e53f7d4b63560d8d2f86204cd3217a9499bf2)
adds optional accumulator mode without changing the default;
[3d60372](https://github.com/sirchuckalot/panolab-direct/commit/3d603724e79a8378e52da439334d843138fab8de)
selects it for PMC, with 262 checksum comparisons and isolated/canonical
37/37 tests. Verified ISE jobs 1796177660479378876 and 1796180071481414849
measure 4870/5006 LUTs (286/590 saved), 3140/3295 registers
(246/256 saved), unchanged 3.5/7.5 BRAM18 and zero DSP. Both fully
routed but fail timing and LUT targets; enabled also exceeds BRAM.
Management RX now has one timing violation; enabled worst system slack
worsened 0.021 ns. See [project evidence](../projects/pmc/README.md).
Buffer consolidation, timing/CDC closure, diagnostic review, Codex audit
and physical qualification remain open. No programming.

2026-12-02 UTC — Gate E2 measured compact packet memory:
[aed9c8a](https://github.com/sirchuckalot/panolab-direct/commit/aed9c8a30cc38e74e952d82c0a156719f97c0d63)
adds opt-in nine-bit committed byte storage and TX backpressure;
[779e3fa](https://github.com/sirchuckalot/panolab-direct/commit/779e3fa863eefd9a4b640cd80fbed3608b8f979f)
selects it for PMC with unchanged frame capacities and 39/39 isolated
and canonical tests. Verified ISE jobs 1796181083697581890 and
1796181989802589141 measure 4882/5009 LUTs, 3138/3289 registers,
2.5/5 BRAM18 equivalents (previously 3.5/7.5), zero DSP. Both fully
routed and meet the BRAM target; both fail LUT and timing targets.
System slack -1.978/-1.067 ns, management RX -0.046 ns. See
[project evidence](../projects/pmc/README.md). Timing/CDC closure,
common logic optimization, diagnostic review, Codex audit and physical
qualification remain open. No programming.

2026-12-03 UTC — Owner-approved R5 reference-timing checkpoint and PMC consolidation:
[pristine upstream import](https://github.com/sirchuckalot/panolab-direct/commit/b0e3553f34ab77df2bd479ed9cd5d7eb669a3255)
preserves legacy snapshots while making the exact 980-file pristine
selection available; [PMC foundation](https://github.com/sirchuckalot/panolab-direct/commit/c4d081c96c3f17f2d76ecd9e749279b3f07ccdc3)
consolidates the reusable Migen/LiteX integration and one 50-test
qualification entry point; [separate loopback fixture](https://github.com/sirchuckalot/panolab-direct/commit/3569852cd5f2e477a9104618e5974294d05f23f8)
consumes the PMC without a reverse dependency. The owner stopped R5
development and authorized these two publication milestones. Isolated
50/50 tests (35.210 s), published PMC 50/50 (35.960 s), separate loopback
entry 50/50 (35.188 s), and legacy registry 6/6 pass. Both published
source builds match the frozen R5 generated functional RTL (excluding
two timestamp comments), exact UCF and common register ABI; original
production Python and BSP bytes are unchanged. Both licensed ISE 14.7
designs fully routed; system slack +0.324/+0.201 ns, 5226/5612 LUTs.
Same-routed NCD alternate TRACE verified all five MII paths in each
configuration, with original GMII reference skew 0.084/0.085 ns and zero
violations in the analyzed reference views, including historical duty
assumptions. See [complete qualification and immutable evidence](../projects/pmc/README.md).
R5 is frozen at the owner-approved reference envelope; physical PHY/PCB
electrical limits, clock switching, actual ICAP/recovery, R6 and independent
Codex review are unqualified. No hardware programming, generated artifact
publication, new upstream patches, or integration into development/main.


2026-12-03 UTC — R6 resource/performance qualification evidence published:
[verified R6 tests and documentation](https://github.com/sirchuckalot/panolab-direct/commit/a867e845aaee0f090e32ceec32a7b8cb45f245ac).
Both retained licensed MAP/PAR reports agree with the R5 resource record;
the application-enabled fixture adds 386 LUTs, 203 registers and three
18-Kibit BRAM capacity equivalents. The 1,016-file candidate comparison
identified only the network regression and qualification README changes.
The prepublication laptop regression passed 50/50 (35.710 s), with all
four pinned dependency selections verified. Performance samples and
limitations, including small run-to-run cycle variations, are documented
in the [PMC qualification record](../projects/pmc/README.md#r6-resource-and-performance-qualification).
No worthwhile low-risk production optimization was identified; the R5
gateware, BSP, dependency selection and routed evidence remain unchanged.
Owner authorized this bounded publication and reconciliation; resource/
performance disposition acceptance, R7, independent Codex review and
physical qualification remain pending. No hardware programming.



2026-12-03 UTC — Owner accepted R6 resource/performance and R7 preliminary
engineering acceptance:
[qualification and audit handoff](https://github.com/sirchuckalot/panolab-direct/commit/1640c04c70bfc200a59084df26323e513d75c0a2).
The owner directed retention of the R5 production implementation. Isolated
management and application qualification each passed 50/50 tests, all four
snapshot manifests matched R5, and both configurations built twice. Original
R5 generated Verilog and CSR hashes were recovered by restoring only generated
comment timestamps; UCF, XST and build-script hashes match exactly.
Original licensed ISE results were retrieved and match recorded artifact
hashes and routed reference timing. No production source, dependency,
constraint or ABI change; no vendor reroute or hardware programming.
See [R7 evidence and independent audit boundary](../projects/pmc/README.md#r7-preliminary-engineering-acceptance).
Preliminary ChatGPT acceptance only; independent Codex review, final engineering
acceptance and separately authorized physical qualification remain pending.


## G2 engineering handoff

The handoff records the owner-laptop baseline, source and configuration
ownership, deferred control-plane work and the next G2 engineering steps.
It records seven running services, nine verified source snapshots and
generic licensed ISE implementation at the development baseline. Use [architecture](ARCHITECTURE.md)
for current ownership, topology and qualification status. The historical G2
diagnostic stopping point remains in the [iteration-15 record](../projects/rescue/experiments/iteration-15/BUILD_RECORD.md).
[Original engineering baseline and handoff](https://github.com/sirchuckalot/panolab-direct/blob/31534ed99072af490360a7882103031de8609594/docs/ENGINEERING_BASELINE.md)

## Source layout migration

On 2026-11-23, the isolated laptop candidate verified tracked source
resolution, a warning-free non-RWX BIOS, 9 SoC tests and 66 cross-repository
tests. The 39,156-byte BIOS matched the pre-migration SHA-256
`52323e59edb6fe30c9b6d5d12b20be1ad7569eac2093217dacc4545db1d822a9`.
The UCF matched byte-for-byte. Verilog differed in timestamps and
nonfunctional blackbox display ordering. The test covered source layout
and equivalence. Canonical checkout and broker cutover had separate gates,
and the candidate did not exercise licensed ISE or hardware.
[Original migration acceptance](https://github.com/sirchuckalot/panolab-direct/blob/31534ed99072af490360a7882103031de8609594/docs/SOURCE_MIGRATION_ACCEPTANCE.md)

## Unified development image

PLR-ENV-003, 2026-11-24 UTC, accepted the owner-laptop rebuild and
dev-only replacement at `27c0122d0edb13a5118f254f4c0a705a6da854ad`.
The running image was
`sha256:c5799cd625d42ff4bd8158767a0917a5cda18082e2dc1976869400c93b5b1479`.
Independent MCP verification recorded 23 tests, seven matching source
pins, six running services, and a generic VexRiscv BIOS prompt with CRC
`7c83c0ea`. The interactive simulator was stopped by the expected timeout.
The 39,156-byte BIOS hash was
`8f9b16abc01f2d789cf7d190df97b690429d3b2d8032383417444d5b210399d3`.
The 492,579-byte HDL hash was
`1461a0e5c9e6a33ef83ae6976b4ed7034e84bfabc080fb0fc9ee8e06f767cf09`.
The stopped rollback was retained at this checkpoint. The
[later cleanup](#toolchain-warning-cleanup) records its removal.
Rollback execution, Ethernet TAP, vendor implementation and physical
qualification were outside this image acceptance.
[Original laptop acceptance and test matrix](https://github.com/sirchuckalot/panolab-direct/blob/31534ed99072af490360a7882103031de8609594/docs/UNIFIED_DEV_IMAGE_ACCEPTANCE.md)

The earlier pinned workspace build passed eight recipe tests and nine G2
tests. The guarded upgrade added four offline contracts and three
disposable-Git history checks. The historical reconciliation matched
`f1ca3a66` and `8637150` and preserved
`panolab/backup-development-f1ca3a66`. Use the
[current upgrade procedure](GETTING_STARTED.md#controlled-development-image-upgrade)
for new work.
[Original upgrade record](https://github.com/sirchuckalot/panolab-direct/blob/31534ed99072af490360a7882103031de8609594/docs/UNIFIED_DEV_IMAGE_UPGRADE.md)

## Licensed ISE bring-up

On 2026-11-24 two generic, unconstrained XC6SLX150 jobs passed XST,
NGDBuild, MAP, PAR, TRACE and BitGen on the normal licensed laptop worker.
Each produced a 4,220,305-byte bitstream, timing report and six stage logs
without another worker rebuild or restart between runs.

| Job | Immutable source SHA-256 | Bitstream SHA-256 |
| --- | --- | --- |
| `1795535626519203841` | `7b13ec8198956c61a8551e3c205f35372aa5218af0d01546d640250124a285e5` | `2d80c633d3e4915a65308fd58ff39828b8d3d4dd475ee244a2d2fef2aa11f1f9` |
| `1795535788871331709` | `c784a423993f8a9d9ea69338ccc8c60f97c92b932bdaf4e96aec18b57e8b237b` | `da710d59aa60d5e9806bcc83e2ce82c9d2d38f549090ecd13f996ead7bce8bac` |

Earlier job `1795527453486516942` failed at XST (127) and
`1795528026936978616` failed at MAP (2). The repairs used absolute vendor
binary paths, lowercase MCP argument names, a broker directory bind, and
an internal worker network presenting the existing licensed Ethernet
identity. Independent checks verified artifacts and worker isolation.
Board constraints, board timing and programming remain separate.
[Original bring-up evidence and failure chronology](https://github.com/sirchuckalot/panolab-direct/blob/31534ed99072af490360a7882103031de8609594/docs/ISE14_REMOTE_BRINGUP_EVIDENCE.md)

## Remote ISE milestone

The 2026-11-24 review began at `3286ab33b76885ce6b5c367b922c5d8f39601039`
with 25 changed or untracked paths and eight active containers. The review
record preserves the path-by-path decisions, seven checkpoint/rollback
image tags and two stopped ISE worker backups. Candidate manager, broker,
worker and setup image tests ran without swapping running services.
The private image/container inventory remains at
`maintenance/checkpoint-20261124-images-and-rollbacks.json` in the owner
workspace. The eight-service checkpoint did not establish reboot recovery
or fresh-host provisioning. See [architecture](ARCHITECTURE.md) for the
subsequent topology and rollback boundaries.
[Original source review and checkpoint image inventory](https://github.com/sirchuckalot/panolab-direct/blob/31534ed99072af490360a7882103031de8609594/docs/ISE14_REMOTE_MILESTONE_REVIEW.md)

## On-demand ISE setup

The 2026-11-24 test passed for a previously provisioned setup container.
Normal authenticated MCP completed 20/20 concurrent status calls
in about 30.8 seconds, three stop/start cycles and one additional
round trip after applying `restart: no`. Ten setup contract and dispatch
tests passed. Vendor media was 6,538,618,880 bytes, SHA-256
`cee0b046c1bbcfafcae59a96c7596c55c5477628c39bafefff8992cb8d33adaa`.
With setup stopped, job `1795542077281586637` passed all six stages,
producing a timing report and a 4,220,305-byte bitstream with SHA-256
`f0ad3f96557a41ba5e994982e929c98b3c393e1ec61d7ee7a0cfe1516bcbfab7`.
Private file hashes matched the pretest snapshot. Setup finished stopped
and seven services remained active. Provisioning setup from absence,
cold reboot, read-only request serialization and board qualification
remain open. Use the [current setup controls](GETTING_STARTED.md#on-demand-ise-setup-controls).
[Original lifecycle and stress-test evidence](https://github.com/sirchuckalot/panolab-direct/blob/31534ed99072af490360a7882103031de8609594/docs/ISE14_SETUP_ONDEMAND_STRESS.md)

## Scoped GitHub authentication

On 2026-11-23 Pacific, the owner-local setup reported
`GITHUB_SECRET_MOUNT_SCOPE=PASS`, `GITHUB_SECRET_AND_ASKPASS=PASS` and
`GITHUB_PUSH_AUTH=PASS`. Independent `repo_push` reported
`Everything up-to-date`. This exercised scoped authentication and a
no-op push. Use the [current owner procedure](GETTING_STARTED.md#scoped-github-push)
for provisioning or renewal.
[Original authentication record and procedure](https://github.com/sirchuckalot/panolab-direct/blob/31534ed99072af490360a7882103031de8609594/docs/GITHUB_PUBLISHING.md)

## LiteX bootstrap

PLR-ENV-001 verified seven pinned source revisions, the pinned Python virtual
environment and a fresh workspace BIOS/HDL build. The pinned Git Picolibc
data and wrapper replaced the incompatible PyPI layout. An absolute data
symlink within the container survives LiteX's source copy. Native simulation
dependencies built successfully. Ethernet TAP execution remains open under
the rootless policy. [Original bootstrap record](https://github.com/sirchuckalot/panolab-direct/blob/2ab466ce9977dd8880eba4fbb5ce2906caa0b7c6/docs/RESCUE_ENVIRONMENT_RECIPE.md)

## Toolchain warning cleanup

PLR-ENV-004 verified the six SHA-256-guarded build-output overlays on the
laptop. The BIOS rebuilt with zero warnings/errors and separate RX/RW ELF
segments. Nine G2 tests and 13 overlay and host maintenance tests passed.
The owner installed pinned Buildx, confirmed the default rootless driver and
removed only the named rollback ending in `020818Z`. Independent status
confirmed six services. A fresh Buildx image rebuild and live generic
simulation using the patched G2 BIOS remained pending at that checkpoint.
[Original cleanup record](https://github.com/sirchuckalot/panolab-direct/blob/2ab466ce9977dd8880eba4fbb5ce2906caa0b7c6/docs/DEV_TOOLCHAIN_WARNING_CLEANUP.md)

## Disposable ISE installation

On 2026-11-24 both runs used the normal authenticated manager/broker path.
Independent inspection confirmed disposal and matching private license,
installation-state and settings hashes. The run venue was the provisioned
laptop. Full timing-report retrieval and separate board acceptance remain open.

| Evidence | First completely disposable run | Repeat run |
| --- | --- | --- |
| Run ID | `f0080a606722` | `e65e511a8633` |
| Vendor job ID | `1795543475178815872` | `1795543672971384328` |
| Archive SHA-256 approved and checked | PASS | PASS |
| Fresh installation from initially empty volume | PASS | PASS |
| Unattended native installer status | `succeeded` | `succeeded` |
| Actual licensed implementation | 6/6 stages passed | 6/6 stages passed |
| `design.bit` | 4,220,305 bytes | 4,220,305 bytes |
| Bitstream SHA-256 | `09d4ada91e617928c79ee3b050a6f5bc641727da23eae73d303ca0fc7d8727f6` | `200a1df5fc44afe5c9811682fdd4ad9b5666d535cb9bb3cf361f480890fbef50` |
| Timing report and six stage logs | Present and hashed | Present and hashed |
| Controller terminal state | `passed`, `finished` | `passed`, `finished` |
| Verified test resource disposal | `disposed:true`, eight absent | `disposed:true`, eight absent |

Both runs used identical source inputs:
`acceptance_build.json` SHA-256
`46ba12cf2ed227b6eb49722612fcfd743520b40eaafb611ba7a5f549201141a7`
and `acceptance_design.v` SHA-256
`a9375958f743a8518ce7c4b99c10bf72765f7d04e58a065fa6970624f35fcfe2`.
Different bitstream hashes between runs are not interpreted as a
deterministic/reproducible binary-output claim; both outputs were independently
verified as real, nonempty vendor artifacts.

One attempted overlapping `@ise-e2e start` request was rejected safely
while the first run was active. Thirteen non-Docker unit tests covered
safe resource names, exact media/terms policy, source/mount separation,
caller output filtering, simulated success/failure and cleanup failure.
A build-time broker candidate with the initial test suite also passed;
no candidate image was promoted solely to run the acceptance tests.

[Original acceptance record](https://github.com/sirchuckalot/panolab-direct/blob/2ab466ce9977dd8880eba4fbb5ce2906caa0b7c6/docs/ISE14_DISPOSABLE_INSTALL_ACCEPTANCE.md) ·
[Current procedure and criteria](GETTING_STARTED.md#disposable-unattended-ise-147-acceptance)

## Fresh-host admission

The read-only 2026-11-24 empty-home fixture returned
`FRESH_HOST_PREREQUISITES=BLOCKED` (exit 10) for 20 missing fixture conditions.
Eight source and behavioral tests passed. An independent installation and
reboot remain pending, including rootless and private-input provisioning,
persistent worker commissioning from scratch, and entitlement on the test host.
[Original fixture and blocker evidence](https://github.com/sirchuckalot/panolab-direct/blob/2ab466ce9977dd8880eba4fbb5ce2906caa0b7c6/docs/FRESH_HOST_ACCEPTANCE.md) ·
[Independent acceptance sequence](GETTING_STARTED.md#independent-fresh-host-qualification)

## External storage cutover

The [accepted migration baseline](ARCHITECTURE.md#accepted-external-storage-and-source-mounts)
records the live cutover. The original owner-local procedure preserves all
transaction-specific paths, commands, inventory and rollback sequencing.
[Original cutover and rollback runbook](https://github.com/sirchuckalot/panolab-direct/blob/2ab466ce9977dd8880eba4fbb5ce2906caa0b7c6/docs/EXTERNAL_STORAGE_CUTOVER.md)

## PRP branch establishment — 2026-12-04 UTC

Owner-directed PRP launch inherited the unchanged PMC preliminary R7 revision
[`c1216032`](https://github.com/sirchuckalot/panolab-direct/commit/c1216032cc4bbb9a7807cdfcb8cb871548cd61d6).
The initial local and published PRP revisions were identical at that commit.
The scoped repository gateway admission correction
[`590abb7`](https://github.com/sirchuckalot/panolab-direct/commit/590abb70116edf4efa01bcb426726abb3812d157)
passed seven laptop regression tests and owner-local deployment; normal MCP
branch switching, committing and non-force publication were independently
verified. The source-input milestone
[`aa98656`](https://github.com/sirchuckalot/panolab-direct/commit/aa98656f1b2a25cc0da7d9779b927535faa0352f)
preserves the [PRP specification](../specs/PANOLAB_REFERENCE_PLATFORM_V1_0.txt)
and six governing owner inputs byte-for-byte (SHA-256 verified), alongside the
inherited PMC implementation contract and source architecture. The existing
concise Direct baseline is retained separately. No PMC production source was
modified and no branch was merged. PRP-1 source and branch establishment is
complete; PRP-2 through PRP-9 remain open. Codex executable and input path
availability are verified, but managed execution and provider capacity are not
re-established; the PMC-specific fallback and supervision do not transfer.
No physical FPGA operation was authorized or performed.

## Reusable BSP engineering policy — 2026-12-04 UTC

Owner-directed [policy and G2 board knowledge baseline](https://github.com/sirchuckalot/panolab-direct/commit/5a273e6ccdcc844c8633ae5f7eb3064ac6595390)
establish reuse of board-specific PMC integration, qualified constraints and
placement guidance before each new application build. The board documentation
distinguishes private experimental evidence from published implementation.
Both Slot 0 fixtures and the initial combined Slot 1 fixture met the four
applicable reference TRACE views; the retained RX region carried forward to
Slot 1 without a new placement iteration. Source-level consolidation in the
private PRP candidate regenerated both Slot 0 variants with timestamp-only
differences and Slot 1 with timestamp and generated hierarchy-name differences
only. This is not physical placement equivalence or acceptance of a newly
routed artifact. No product source or incomplete PRP gate is published here.
Physical qualification and independent Codex review remain open.

## Reusable G2 timing evidence checker — 2026-12-04 UTC

Owner-authorized [reference timing verification tooling](https://github.com/sirchuckalot/panolab-direct/commit/0f6b9568abb93b1be3c1c66cb0796edc4a8f4448)
automates the established same-route G2 checks without rebuilding FPGA
artifacts. On the laptop, nine maintained regression tests passed. The
legacy ISE worker checker matched recorded hashes and all four reference
views for the three retained passing routes (1796420010578787834,
1796419721011194879, 1796421782491892885), rejected the real failed route
1796418034076603668, and verified an isolated alternate TRACE collection
on the existing Slot 1 NCD. The final preflight correctly skipped fresh
analysis of the failed route. No synthesis, mapping, routing, physical
operation, infrastructure alteration or product gate acceptance occurred.
The [board instructions](../boards/pano_g2_rev_b/README.md#automated-reference-timing-evidence-check)
define the profile, artifact identity and limitations. New application
timing/CDC, mapped reset scope, video falling-edge/receiver timing,
physical qualification and independent Codex review remain applicable.

## Bounded ISE memory initialization staging — 2026-12-05 UTC

[Broker and ISE worker input-closure extension](https://github.com/sirchuckalot/panolab-direct/commit/708af49b2f2c63d42888003cf56f4c8eff1c344a)
supports explicitly declared memory initialization inputs in the existing
immutable staging flow. The normal image recipes built successfully on the
laptop; 69 broker image regression tests and both checksum-locked Go test
suites passed. The existing broker and worker were replaced with their
restricted runtime profiles preserved; rollback assets are retained.
The normal staging interface accepted the previous four-field Slot 1
manifest unchanged and the six declared Slot 2 initialization files with
matching source, staged and worker-job SHA-256 identities. XST reported
reading all six files and completed with zero errors; MAP completed.
The first combined Slot 2 job (1796428818560386330) was still routing
at infrastructure publication. This verifies the memory staging and
consumption capability, not combined product timing or PRP gate acceptance.
The [input contract](TOOLCHAIN_MCP_CONTRACT.md#declared-ise-project-input-closure)
defines limits and supported syntax. No new agent-facing worker operation,
physical operation or change to the authorization boundary occurred.
Independent Codex review and the remaining Slot 2 qualification are open.

## Docker replacement retirement discipline — 2026-12-05 UTC

[Lifecycle and installation procedure](https://github.com/sirchuckalot/panolab-direct/commit/cc6b09c1d7e4bee1f7d16445613a1cd1f773e1f1)
supersedes retention of obsolete Docker rollback objects after successful live
verification and publication. The ISE staging repair completed the actual
Slot 2 six-stage vendor build (1796428818560386330), validated the existing
license and produced a nonempty bitstream. Product timing failed (912 reported
timing errors); infrastructure acceptance does not establish product timing
acceptance. Exact-ID cleanup removed one stopped superseded worker, four
obsolete/test images and three duplicate tags, including the already
superseded repository-gateway image. Seven intended services remain running,
with canonical images and reusable build dependencies. Private persistent data
and retained engineering evidence were preserved. Existing Docker recipes
incorporate the published staging source and tests; full fresh-host
installation and independent Codex review remain unverified.

## PRP offline device configuration source recovery — 2026-12-05 UTC

Owner-directed revision recovery published the independently bounded
[PRP-2/R2 offline helper and maintained regression](https://github.com/sirchuckalot/panolab-direct/commit/e2e6f32ce1d3a55d639d42e767aab0294831e831).
The recovered source and test digests matched the private evidence, and ten
laptop tests passed both before publication and from the synchronized
canonical checkout. The [project README](../projects/prp/README.md) records
scope and reproducibility. This is an authoritative offline source checkpoint,
not PRP-2 gate acceptance. Physical identity, actual LAN conflict validation,
JTAG/recovery, flash geometry and backup remain open. No private identity,
experimental gateware, or later implementation was published. Independent
Codex review remains required.

## PRP common integration and Slot 0 source recovery — 2026-12-05 UTC

[Recovered common BSP and offline Slot 0 source](https://github.com/sirchuckalot/panolab-direct/commit/2db3ae77acc043586fee8fdd54d87b3fd67fe06e)
selects the previously passing RX-region solution and the exact historical
common BSP digest, preserving the inherited PMC and four pinned snapshots.
The canonical laptop checkout passed 50/50 functional/admission tests and
both source builds. Verilog and CSR maps match the earlier RX-region
fixtures excluding exact generated timestamp lines; UCF is byte-identical.
Retained routed jobs 1796420010578787834 and 1796419721011194879 passed the
historical four-view reference checks. No fresh routed or physical acceptance
is inferred. The [project README](../projects/prp/README.md) records the source
checkpoint and reproduction commands. PRP-2 physical prerequisites,
PRP-3 physical qualification, subsequent source recovery and independent
Codex review remain open. No later application candidate was published.

## PRP Slot 1 offline video source recovery — 2026-12-05 UTC

[Recovered native video source](https://github.com/sirchuckalot/panolab-direct/commit/cf56df605f1f8c4e686d7f2ed4f6d02855e06806)
adds the exact earlier pre-terminal board adapter and maintained video tests to
the canonical PRP source. Eight video simulations and all 50 management and
admission regressions passed; standalone and combined source builds passed.
Combined Verilog and CSR maps match the retained packaged Slot 1 build except
exact timestamp lines, with byte-identical UCF. The standalone build has
hierarchy differences; old routed evidence remains specific to its original
artifact. Original combined job 1796421782491892885 passed the reference
four-view checks. See [project README](../projects/prp/README.md) for scope,
receiver timing and physical limitations. No new routed or physical acceptance,
Slot 2 source, or independent Codex review is inferred.

## PRP independent native SoC and BIOS recovery — 2026-12-05 UTC

[Recovered Slot 2 R1/R2 independent source](https://github.com/sirchuckalot/panolab-direct/commit/527648de4c9d9ae7c3de9277bfb4f1407c9d3784)
reuses eight approved upstream snapshots and native SoCCore/VexRiscv at
125 MHz, with native integrated memory and UARTCrossover. Fresh laptop BIOS
compilation produced the same 23,500-byte binary as historical evidence;
ELF and ROM checks and generated CSR-map equivalence passed. Native compiled
RTL simulation observed BIOS CRC, boundary access and the full 128 KiB
memory test. All 50 management/admission regressions passed. The [project
README](../projects/prp/README.md) records exact artifact evidence and scope.
No combined timing, remote UART, terminal, physical qualification or Codex
independent acceptance is inferred.

## PRP bounded UART integration recovery — 2026-12-05 UTC

[Recovered Slot 2 R3 source](https://github.com/sirchuckalot/panolab-direct/commit/ef08c8077aa5cbfa10f8f29b1abe19800acb8abe)
uses the native CSR-local arbitration boundary and unchanged PMC router.
Five UART tests and 50 inherited management/admission tests passed.
Headless combined source elaborated; bounded CSR-only native CPU simulation
passed BIOS CRC and the full 128 KiB memory test. Both Slot 0 variants and
Slot 1 regenerate with equivalent HDL and CSR maps except timestamps and
byte-identical UCFs. See [project README](../projects/prp/README.md) for
exact retained evidence and source scope. No physical Ethernet, interactive
console, terminal, routed timing or independent acceptance is inferred.

## PRP native terminal source recovery — 2026-12-05 UTC

The [pinned font import](https://github.com/sirchuckalot/panolab-direct/commit/4e443c72528fd98c536adff3995db86d6d9dea8a)
retains the exact upstream BDF, AUTHORS and OFL license with verified blob
identities. [Recovered terminal integration](https://github.com/sirchuckalot/panolab-direct/commit/4edd4cbc7a6cc5f0988b0fedfa17d028ed43be69)
uses native VideoTerminal and the nonblocking UART mirror. Two terminal,
eight video and 50 management/admission tests passed; combined source
elaboration and generated CSR compatibility passed. Nine pinned snapshots
verified. The [project README](../projects/prp/README.md) records the retained
evidence. Later timing corrections are excluded; no routed timing, physical
video, software loading or independent acceptance is inferred.


## PRP registered-memory timing candidate source recovery — 2026-12-05 UTC

[Canonical recovered Slot 2 R5 candidate](https://github.com/sirchuckalot/panolab-direct/commit/89808d5f04d9a49206ea441c275f97fb622fb6af)
reconstructs the earlier registered-memory response and narrow terminal
Gray-pointer constraints, excluding the later readback and reduced-clock
experiments. Complete generated Slot 2 Verilog and three CSR CSV maps
match the retained 134-error job's inputs except exact generated timestamps;
UCF and all six initialization files are byte-identical. Both Slot 0
variants and Slot 1 likewise regenerate equivalent HDL/CSR maps and
byte-identical UCFs. Nine pinned snapshots verified, inherited PMC unchanged.
All 50 management/admission, eight video, five UART, ten device-configuration,
two terminal and eleven timing-checker tests passed; registered-memory
transaction regression and both actual native VexRiscv BIOS simulations
passed CRC and full 128 KiB memory tests. See the [canonical project
checkpoint](../projects/prp/README.md#prp-5r5--recovered-registered-memory-timing-candidate-timing-open)
for exact evidence hashes and reproduction entry points.

Historical route 1796431554275610893 remains timing-failed (134 reported
errors); no new vendor route, physical action, timing waiver, or gate
acceptance occurred. The normal interface limitation for detailed path
inspection and alternate TRACE remains INFRASTRUCTURE_BLOCKED; no
maintenance workaround is authorized. The private candidate is retained
only for historical evidence, not as active source or a build prerequisite.
Independent Codex review and all earlier physical dependencies remain open.

## PRP obsolete source retirement — 2026-12-05 UTC

At the owner's explicit direction, the redundant private PRP source tree
and nine loose source copies/drafts were deleted after verifying the clean,
synchronized published source checkpoint 72e09c3 and absence of active PRP
writers. All 4,762 candidate-tree files had canonical counterparts; only
four differed, reflecting superseded source or documentation. No archive of
the retired source was created. The published Git history is the source
revision mechanism. Generated build outputs, unique timing and simulation
evidence and protected recovery inputs are not competing source trees.
The owner-directed PRP single-source rule in AGENTS.md supersedes prior
private candidate-source provisions for PRP. R5 timing and independent
review remain open.

## Restricted ISE failing-path evidence retrieval — 2026-12-05 UTC

The owner-authorized [bounded failing-path projection](https://github.com/sirchuckalot/panolab-direct/commit/fb8dfa785e64fc92eacf4a0222a38063856aecd6) passed 31 broker, four maintenance-boundary and eleven reference-checker regressions. Owner-local activation passed the manager/broker image build and test stages without replacing the developer or ISE worker. Normal authenticated retrieval for retained job 1796431554275610893 verified the recorded TWR digest and returned six complete endpoint pairs. These establish native management TX CRC and application RAM-response timing violations; see the [PRP checkpoint](../projects/prp/README.md#prp-5r5--recovered-registered-memory-timing-candidate-timing-open). The limited projection does not cover all 134 errors or the RX input failure details. Routed-artifact and alternate TRACE access, original-route timing closure, independent Codex review and physical acceptance remain open. No new vendor run or hardware operation occurred.

## Native ISE runtime timing interface — 2026-12-06 UTC

The [published native timing milestone](https://github.com/sirchuckalot/panolab-direct/commit/73f42e7d12b7bce18fc7ff47f9f9f96291113cbc)
replaces broker-side timing execution with direct authenticated Manager-to-ISE
MCP operations. The generic q1 interface selects bounded TRACE depth,
constraint, endpoint/clock, slack and pagination parameters at runtime.
Both rootless image builds and coordinated activation/refresh passed;
19 native timing-core, 11 board-checker and one installer regression passed.
Live tests recovered both Slot 2 RX setup endpoints, exercised parameterized
queries on passing and failing routes, verified original identities, rejected
invalid inputs, and preserved prior results across restart. The fresh Slot 0
fixture passed all four reference timing views. See the [toolchain contract](TOOLCHAIN_MCP_CONTRACT.md#bounded-same-route-reference-timing)
for exact jobs, digests, results, limits and the agent-facing interface.
The milestone includes permanent AGENTS.md usage guidance without temporary
permission grants. Queries cover reported samples, not the complete timing
graph; legacy staging and report projections retain their existing interfaces.
This supersedes the previous missing native timing-interface blocker, not the
134 Slot 2 timing errors. Independent Codex review, deliberately untested
live rollback failure behavior, exact superseded Docker resource retirement,
and physical product qualification remain outstanding. No product gate or
hardware acceptance is implied.

## Native ISE report-limit and failure-classification repair — 2026-12-06 UTC

The [published correction](https://github.com/sirchuckalot/panolab-direct/commit/37b186fd59a35b2bb63508530b4995e4130781e5)
separates bounded TRACE intermediate-file writes from final diagnostic
report limits after the confirmed 1 MiB TWX truncation on job
1796530925441349426. Durable, allowlisted timing failure classifications
now cross the native authenticated interface without exposing raw logs.
All 69 scoped Python regressions and both image build-stage Go suites
passed; owner-local guarded refresh passed. Exact depth-64 replay
1796532595886956471 succeeded with 698 reported samples, 68 matches
and 12 returned paths; fresh Slot 0 four-view reference job
1796532639242600167 passed. Live cancellation returned EXECUTION_CANCELLED;
failing-original reference preflight and negative admission checks
behaved as required. Original identities and prior reference evidence
were preserved. See the [toolchain contract](TOOLCHAIN_MCP_CONTRACT.md#native-timing-failure-classification)
for complete bounded evidence and limitations. The demonstrated
infrastructure execution blocker is resolved; PRP-5/R5 still has 134
timing errors, incomplete diagnostic samples are not exhaustive coverage,
and independent Codex review and exact owner-local retirement of
superseded Docker resources remain outstanding. No modern-container
modification, product gate advancement or physical operation occurred.

Exact-resource retirement subsequently passed on 2026-12-06 UTC. The
owner-local guarded operation removed the one stopped initial rollback
container, four verified superseded images and two redundant candidate
tags; the canonical ISE and Manager :local images and all six running
services were retained. Post-retirement authenticated MCP checks confirmed
service health, q1 capability and unchanged retained depth-64 diagnostic
and Slot 0 reference evidence identities. Infrastructure retirement is
closed; independent Codex review and PRP timing/physical acceptance remain
open.

## PRP-5/R5 offline reference timing baseline — 2026-12-06 UTC

Published in dependency order: [native ISE implementation and bounded MAP cost-table profiles](https://github.com/sirchuckalot/panolab-direct/commit/d1f552b072b264728440bb1f6ec72b4bbe1f9e9e), then [banked RAM and native PMC UDP receive buffering with offline reference timing closure](https://github.com/sirchuckalot/panolab-direct/commit/59985b5eba661f1eefafb8adc0750a759b7a2afe).
Standard VexRiscv, the 125 MHz system clock, 128 KiB RAM, pinned dependencies
and timing constraints are retained. The approved fixed MAP cost tables
2–4 add no arbitrary vendor command access. Both image build-stage Go
suites and guarded owner-local refresh passed; 32 broker, 27 timing and
one installer regression passed. The live legacy broker still lacks
summary projections for the new placement profiles; native identity and
timing evidence are supported. Exact superseded image retirement remains
pending under the owner-local procedure.

The [PRP offline timing evidence](../projects/prp/README.md#prp-5r5-offline-reference-timing-closure)
records exact stages, routed identities, implementation and reference jobs,
and qualification limits. All four synthetic configurations (Slot 0,
Slot 0 ICAP, Slot 1, Slot 2 native t4) passed all four same-route views
with zero timing errors and zero setup/hold scores. System slack was
+0.317, +0.335, +0.338 and +0.059 ns respectively; RX input setup margins
are 1–5 ps. The nine pinned dependencies, banked memory/BIOS evidence,
51 PMC, two terminal, five UART and eight video regressions were reviewed.
Codex's focused independent source/evidence review completed; it did not
replay vendor jobs. This is an authoritative offline engineering baseline,
not full PRP-5 acceptance. Resource utilization, video DDR falling-edge
and receiver/PCB margins, mapped preset scope, terminal second-stage
connectivity and reset/CDC behavior, real-device identity and physical
qualification remain open. Synthetic fixtures are not deployment images.

## PRP-2 owner-local JTAG detection baseline — 2026-12-06 UTC

The [published detect-only source milestone](https://github.com/sirchuckalot/panolab-direct/commit/ceb9466297e3df567a7985054277fce49b5b9078) retains the owner-local cold-start detection wrapper, bounded argument-free operation, regression tests, and reproducible openFPGALoader v1.2.0 XC6SLX150 device-table correction. Owner-supplied physical diagnostic output established cold USB `03fd:000d`, ISE 14.7 `xusb_emb.hex` FX2 RAM initialization, warm USB `03fd:0008`, a connected cable at 750 kHz and one XC6SLX150 (reported normalized IDCODE `0401d093`, IR length 6). The earlier raw IDCODE was `3401d093`. Codex implemented and reconciled the source; ChatGPT independently reviewed it and reran all 12 synthetic laptop regressions and the extra-argument rejection. See [owner-local qualification](GETTING_STARTED.md#owner-local-jtag-cable-qualification). This is a verified source and direct diagnostic milestone, not PRP-2/R1 or R3 acceptance. The installed binary/firmware digests, integrated cold-start operation, host isolation, authenticated native MCP routing, actual board revision/package/speed grade and independent recovery remain open. No FPGA programming or SPI modification was performed.

## PRP-2 modern-container JTAG toolchain source — 2026-12-07 UTC

[Published source milestone](https://github.com/sirchuckalot/panolab-direct/commit/063cdb5492ecb3e33dd048ddb258c3b6b143f7c6): owner-selected unified modern image integration of pinned openFPGALoader v1.2.0, XPCU and DirtyJTAG, guarded XC6SLX150 device-table patch, and updated installer/upgrade recipe. The owner authorized retirement of the uncommitted native host MCP experiment; the original published host detector and measured cable evidence remain intact. Codex implemented and corrected the source; ChatGPT independently reran 26 image/installer/mount regression tests and 12 retained detector tests on the laptop using `TMPDIR=/repo/build`; both installer shell syntax checks passed. The default `/tmp` mount is non-executable, so executable synthetic fixtures use the designated build directory. See [modern-container qualification](GETTING_STARTED.md#modern-container-jtag-source-and-owner-local-qualification). This is a source-only milestone: actual image build and controlled upgrade, a narrowly isolated USB forwarding mechanism including reenumeration and revocation, and physical cold detection from inside dev remain unverified. USB forwarding is disabled; the abandoned native host MCP route is not a required dependency. No live container replacement, FPGA programming, or SPI modification occurred.

## PRP-2 rootless USB forwarding and revocation — 2026-12-07 UTC

[Published USB profile milestone](https://github.com/sirchuckalot/panolab-direct/commit/0717b433e0fb003f3706e8d1ad7a31c06a792e36) adds explicit disabled/general USB/Xilinx owner-local profiles in the existing single-tree installer and broker. Codex and ChatGPT independently ran 44 passing offline regressions; shell checks passed. The owner deployed the existing modern image `sha256:85484c747aaa0799e305bcea0a9792a9bd0cafc45821a774d909bdd59000efa5` and verified actual cold USB open, dynamic unplug/replug with identical container ID/start time, FX2 firmware transfer and `03fd:000d` to `03fd:0008` reenumeration, and warm USB open. Fresh openFPGALoader v1.2.0 initialized the warm cable at 750 kHz (FX2 0404, CPLD 1200); same-process warm rediscovery timed out. Ubuntu libusb `2:1.0.27-1`; binary SHA-256 `579f09d97e618b8428c387cfd64ca271c8da436d55dafaa7252f708d30bad30f`, firmware SHA-256 `c0a7a1f0110d110a2ce2a577ec1ebaf528fd066feac54f6ffc9816be22fac9d4`. The FPGA was disconnected for this qualification; no chain acceptance. Remote execution denial while enabled and restored remote execution with both USB and firmware mounts absent after revocation were independently verified. Six services running. The narrow owner udev permission setup is the only host USB customization; no host JTAG software or rootful Docker. See [qualification procedure](GETTING_STARTED.md#activate-or-revoke-usb-on-the-laptop). Loader context correction, repeated cold-start detection, approved agent access and PRP-2 physical identity/recovery remain open. Two stopped transition rollback containers remain pending exact owner-local retirement; no FPGA programming or flash modification.

## PRP-2 FX2 reload lifecycle correction — 2026-12-07 UTC

[Published correction](https://github.com/sirchuckalot/panolab-direct/commit/59263bbea3670829753e00230522d05d1e68b7bc) implements fresh bounded libusb contexts after a single firmware transfer, unconditional disconnected-handle cleanup, rejection of ambiguous cold/warm candidates, original bus/port correlation, and failure on short control writes or parser errors in the pinned openFPGALoader source. The existing modern image recipe runs 16 compiled synthetic libusb lifecycle tests before building the loader; 16/16 and 44/44 existing platform regression tests passed on the laptop, shell syntax passed, and the full candidate build retained v1.2.0, Xilinx/DirtyJTAG cable support and XC6SLX150 recognition. Candidate binary SHA-256 `42b064b1aefd9389d5cd65f151252f12cf968a12c8b3d42ee3d6f76bdcfe5d78` is a build-only artifact, not an installed image identity. ChatGPT implemented and tested under the owner-authorized PRP fallback after Codex capacity exhaustion (job `129420ad88544a67a2c712f7c2680dde`); independent Codex audit remains required. Owner committed the exact ten tested paths locally after gateway rejection of `.dockerignore`; non-force push and local/remote equality verified. Preliminary source-level acceptance only: owner-local v4 image deployment, repeated single-process cold-to-warm hardware test, authorized FPGA detection and controlled agent JTAG access remain open. No changes to host software, USB permissions or live container security. See [modern container qualification](GETTING_STARTED.md#modern-container-jtag-source-and-owner-local-qualification).

## PRP-2 live FX2 reload and JTAG transfer-error correction — 2026-12-07 UTC

The owner deployed the [v4 reload correction](https://github.com/sirchuckalot/panolab-direct/commit/59263bbea3670829753e00230522d05d1e68b7bc) in image `sha256:5a5302e5317214701af73b73aafcbffc6b65ddafd6a195dad215e454db926268`; independently verified installed binary SHA-256 `42b064b1aefd9389d5cd65f151252f12cf968a12c8b3d42ee3d6f76bdcfe5d78` and exact recipe. Two owner-local cold invocations completed firmware loading, same-process warm reopen after about three retry attempts, FX2 0404/CPLD 1200/status 42 and actual 750 kHz; both then reported `LIBUSB_ERROR_OVERFLOW` and different invalid IDCODEs, not physical target evidence. The owner revoked USB access; ChatGPT verified absent USB/firmware mounts and restored remote execution. [Published v5 correction](https://github.com/sirchuckalot/panolab-direct/commit/da459ec5739dac6a762c790cc4758f69d54ce14a) preserves the proven reload correction and existing wire framing, uses packet-aligned EP6 receive buffers with exact-length acceptance, validates alternate endpoint availability, propagates JTAG read/TMS failures before decoding data, closes the failed scan and prohibits buffered-transfer replay. Actual underlying oversized-response cause is not yet established. On the laptop, the exact guarded recipe was reapplied to the pinned upstream, 27 compiled synthetic FX2/XPCU/JTAG cases and 44 existing platform regressions passed, shell syntax passed, and the full candidate build retained both cable entries and XC6SLX150 recognition. Candidate SHA-256 `527fb77000014fb9705abd19a4a215716a97a2cf20868eacb5c4ee9471f236e7` is not an installed image identity. ChatGPT fallback preliminary source acceptance, independent Codex audit outstanding. Physical v5 bulk-response verification and authorized target identification remain open. Five stopped transition containers await exact retirement; no host software or USB-policy changes.

## PRP-2 physical reply-length evidence and A6 framing correction — 2026-12-07 UTC

The owner deployed the [v5 correction](https://github.com/sirchuckalot/panolab-direct/commit/da459ec5739dac6a762c790cc4758f69d54ce14a), image `sha256:81e2044535da430d9b5bcb6f2328a78fecbe3f1b1b0fea29646f73878f8700f8`, installed loader SHA-256 `527fb77000014fb9705abd19a4a215716a97a2cf20868eacb5c4ee9471f236e7`. Cold firmware load and warm reopen again passed; XPCU reported FX2 0404, CPLD 1200, status 42, actual 750 kHz, followed by exact diagnostic expected 4 bytes, received 6, endpoint packet 64; the failed scan discarded its reply. Owner observed warm `03fd:0008` at bus 003 device 022, revoked access, and ChatGPT verified normal remote execution with USB/firmware absent and the installed binary unchanged. The [v6 correction](https://github.com/sirchuckalot/panolab-direct/commit/5f0c0c955bd973b914a7d84f89840ceadea04cc1) independently implements direct A6 wire count and one zero/no-clock/no-sample operation at multiples of four, following the protocol facts in the owner-supplied xc3sprog `ioxpc.cpp` (SHA-256 `3eba0b7f330950c12f29afff708e3aeabaad7747024e2760dc535fe`, external transfer sections). Existing strict reply checks and real TDO counts remain unchanged. Laptop exact pinned recipe rebuild PASS: 65 compiled cases (27 previous plus 38 TDO/TMS boundary tests at 19 lengths through 16,382 bits), 44 existing platform regressions and shell syntax PASS. The old v5 source was intentionally tested against the new oracle and rejected for wire-count/padding mismatch; the final recipe was reapplied from clean pinned input and passed. Candidate binary SHA-256 `519b03f3af41e78c0c1b360ad7d37dfc993ba1752417ebb70c057a8abbcfcef4`. This is preliminary source acceptance under ChatGPT fallback, not proof of the physical cause or FPGA identity. Owner-local v6 deployment and cold disconnected test, authorized target qualification, controlled agent JTAG integration and independent Codex review remain open. Seven stopped rollback containers await exact retirement. No host or security-policy changes.

## PRP-2 transparent agent USB forwarding restored — 2026-12-07 UTC

Owner redirected the infrastructure objective to native-like USB access from the existing development container, not programmer-driver development. The [corrective source revision](https://github.com/sirchuckalot/panolab-direct/commit/35ae4e436dfcd97f75febbe27f60c67cb430c062) removes the custom loader patches (including the part-table edit) and synthetic driver tests, restores unmodified pinned openFPGALoader and stock fxload, and admits normal authenticated agent execution with the selected USB profile. Prior driver investigations are superseded, not active qualification requirements; v6 still measured six bytes instead of four, so the proposed physical framing cause was not established. The owner fast-forwarded the canonical checkout and deployed the replacement modern image `sha256:6849d0f41c456662c38299584e7e6b19956259be939e82f6686dc8d61e706e5b` and broker `sha256:682b340f646b03e536630e54ab9b025c45025ed3e2f1c16d548a25fbcb8705e3` with the existing xilinx profile. ChatGPT independently verified normal remote execution, read-only USB and private firmware mounts, unique warm cable `03fd:0008` on port 3-9 at bus 003 device 026 opened O_RDWR and closed without I/O, compiled and executed a C test in `/repo/build` then removed the test outputs, verified stock loader provenance and SHA-256 `49bd9b70559c2947e1bfa5a9758cf973af4ba75a817dcf8ed679b972bc023da0`, verified absence of custom driver recipe files, 44 platform regression tests and shell syntax PASS, normal repo_sync PASS, ISE 14.7 license validated via toolchain_info. No FPGA scan/programming performed in this verification. Earlier observed hotplug and reenumeration evidence remains applicable to the unchanged forwarding mechanism; new live hotplug was not repeated. USB boundary and normal agent access accepted as preliminary infrastructure evidence; actual FPGA identification/recovery and independent Codex audit remain open. Nine stopped rollback containers remain pending exact owner-local retirement; no extra services or host changes. Historical reference checksum in earlier ledger entry is truncated; no qualification relies on it.

## PRP-2 remote target observation and laboratory handoff — 2026-12-07 UTC

After the owner connected the Pano G2 for remote investigation, the normal authenticated development interface opened the single warm Xilinx programmer at its observed port. A stock openFPGALoader v1.2.0 detect-only invocation reported FX2 0404, CPLD 1200, status 43 and actual 750 kHz, then raw IDCODE `0x3401d093`, matching the prior host diagnostic. No USB transfer error was reported, but the stock loader rejected the unrecognized part-table entry and exited 1. This establishes a remote target-response observation, not a completed chain scan, board revision/package/speed proof, physical programming, or independent recovery qualification. A targeted stock Ethernet discovery at the previously observed address and a bounded directed scan of the previously owner-authorized private /24 returned no candidates; current Ethernet identity remains unverified. No FPGA configuration, flash operation, driver patch or new image build occurred. The [documentation and agent handoff revision](https://github.com/sirchuckalot/panolab-direct/commit/4357bb932455f77ebbb5aee8f24ab6edfdfde37e) updates the root, agent, board and PRP READMEs, policy and operations/architecture to describe the actual working environment. Platform regression 44/44, documentation 8/8 and launcher 21/21 passed. Two pre-existing stale documentation-test assumptions were corrected: registry growth and OFL license, and expanded Compose build mapping. Removed the superseded ignored loader dependency checkout, trial scripts, fixture and binaries; retained 13 diagnostic logs for independent audit, unrelated builds and job/recovery evidence untouched. Nine stopped rollback containers remain outside normal dev authority; exact retirement remains owner-local. Codex capacity remains unverified, no retry. Continue normal in-container work using stock tools, one source tree and ignored build outputs; no physical write authority inferred.

## PRP-2 direct JTAG identification and complete SPI readback — 2026-12-07 UTC

Owner explicitly authorized connected-target JTAG, a temporary SRAM SPI bridge and full readback; no persistent writes. The stock openFPGALoader v1.2.0 has no Pano board profile or non-T LX150 part entry. The [Pano-specific procedure](https://github.com/tomverbeure/panologic-g2/wiki/xc3sprog) instead uses xc3sprog and a bridge that preserves JTAG reference voltage. Stock Ubuntu Noble xc3sprog `0+svn795+dfsg-4` and its runtime dependencies were downloaded using signed APT metadata and extracted in the private ignored build directory, without host changes or image rebuild. The upstream LX150 bridge bytes matched three owner archives. A full stock chain scan recognized XC6SLX150, IDCODE `0x3401d093`, IR length 6. After volatile bridge load, repeated actual JEDEC reads returned `20 20 18`, identifying M25P128, 16,777,216 bytes and 65,536 256-byte pages. Manufacturer geometry is 64 256-KiB sectors; no physical erase test. Two complete binary acquisitions with different chunk boundaries matched exactly, including the initial independent 64-KiB probe; exact lengths, address coverage, tool/bridge identities, private unit evidence and SHA-256 values retained in owner-private ignored build storage. Actual image layout differs from the earlier stock map, so do not infer same-unit historical identity, protected regions or permissible allocations. No flash erase/program or restoration performed; temporary bridge left loaded. [Procedure and BSP/PRP evidence documentation](https://github.com/sirchuckalot/panolab-direct/commit/360637624063f2e0deff070199ff9a90111f6cba) published; 8/8 documentation tests and full-file comparison passed. Physical board revision, factory MAC, protected-region reconciliation, independent recovery demonstration and Codex audit remain open. No raw device data committed.

## Pano G2 native openFPGALoader preliminary port — 2026-12-07 UTC

Owner initiated a separate board-support contribution to move the proven Pano G2 SPI readback from xc3sprog to modern openFPGALoader. Exact current upstream `ea44bb1beab9057da40815ef34df3e5b05938e76` and xc3sprog reference `d2470e5c78bbc638d92ddfe7ff03010e39ce6d47` acquired in ignored build storage. Historical customized 2019 bridge binary has a traceable generic HDL ancestor but exact modified build project not recovered. Community evidence identifies unused-pin pulldowns as the Pano power/JTAG dropout cause; native openFPGALoader protocol is distinct from the legacy RAM/magic-header protocol. [Preliminary source candidate](https://github.com/sirchuckalot/panolab-direct/commit/d4e17d4925d9ab421dc5e0623d57b5a397d64523) adds two host table entries, four-pin board adapter using unchanged native v2 core, documented 2.5-V VCCAUX and 3.3-V SPI pin constraints, mandatory explicit floating-unused-pin BitGen options, simulation and provenance. Candidate CMake build PASS, current warm physical detect-only scan recognized normalized XC6SLX150 ID `0x0401d093`, IR6. Cold same-process firmware reload/reopen failed; fresh-process warm scan passed without cable-driver changes. Five actual Icarus checks and 8 documentation tests passed. Existing stock loader and Docker image untouched, original two flash acquisitions verified unchanged. No new bridge loaded, flash write or upstream PR. Canonical upstream snapshot import blocked by `PROTECTED_OR_GENERATED_PATH` on `third_party/`; no protection bypass, pinned temporary sources retained pending authorized import. Current ISE worker has fixed BitGen arguments lacking `UnusedPin:Pullnone` and normal remote interface lacks verified bitstream export; vendor/physical readback, independent comparison with xc3sprog, and Codex audit remain pending. Do not treat candidate as qualified or load an ordinary generic bridge. No PRP gate acceptance inferred.

## OFL-A — native openFPGALoader branch admission — 2026-12-07 UTC

The owner paused PRP and established the dedicated `openfpgaloader-pano-g2-rev-b` branch from exact published PRP revision `012c84504da3137e4294c2fb971f07e30806c87e`. The owner-local [admission revision](https://github.com/sirchuckalot/panolab-direct/commit/5555f41502f878d4971997c751f350e830544f90) adds only the scoped gateway allowlist, branch workflow regression, operational documentation and owner-authorized OFL fallback. Owner terminal evidence: rootless preflight passed, all eight gateway tests passed, private external recovery copies of both SPI acquisitions, historical bridge and acquisition manifest verified, existing repo-git image rebuilt and service recreated. Independent authenticated remote checks confirmed clean canonical checkout on the new branch, exact local/remote revision equality, unchanged PRP and PMC refs, all six active laboratory services, normal dev execution, unchanged read-only third_party mount, and both original 16,777,216-byte acquisition hashes matching `1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4`. External private copies were owner-verified, not remotely accessed. Source ownership follows the existing architecture: selected pinned upstream sources and distinct GPLv2 historical reference under third_party; board adaptation under the existing BSP; Apache-compatible contribution licensing requires review before upstream submission. No new physical operation, unrelated source change or upstream submission. Preliminary OFL-A acceptance under authorized fallback; Codex audit outstanding. OFL-B source admission remains blocked by the protected third_party path and requires the reviewed owner-local import procedure. Bounded ISE BitGen option and artifact export requirements remain open for OFL-D. Hourly OFL supervision is enabled; no verified event-driven wake-up. Nine previously stopped rollback containers and the new gateway rollback tag remain pending exact owner-local retirement.

## OFL-B-R1/R2 — canonical source and full-feature pristine native build — 2026-12-07 UTC

Owner-local [pristine import](https://github.com/sirchuckalot/panolab-direct/commit/70ec1d1abc3ba87b331f122833a86b5e2e01212c) independently verified remotely: the existing registry resolver validated both snapshots; 136 openFPGALoader and 11 xc3sprog source files, executable modes and original license bytes matched pinned upstream Git objects, whose commit identities were also verified against the respective official GitHub repositories. The preliminary Pano part/profile edits are absent; native core pin and both original 16 MiB recovery hashes match. The old temporary checkout lacked an origin remote; its Git object identity, not its mutable remote configuration, was used for byte comparison. [OFL-B-R2](https://github.com/sirchuckalot/panolab-direct/commit/4564185b236b754501ca8ae4a25d285bbb801f3d) adds the maintained [native build and qualification procedure](../boards/pano_g2_rev_b/spi_bridge/README.md#canonical-native-source-and-build-ofl-b-r1r2). Current image lacked FTDI/HIDAPI/GPIO/udev development packages; nine exact Noble amd64 archives verified against authenticated APT metadata and extracted into the ignored build root without installation. APT download required the already confined current container UID because the rootless capability policy denies switching to _apt; no privileges, mount, service, image or host configuration changed. Explicit pinned HTTPS acquisition independently reproduced one missing archive; missing dependency correctly rejected. GCC 13.3.0/CMake 3.28.3 Release builds: 56 translation units, 32 actual compile definitions including XPCU and both XVC roles, no compiler warnings; startup/help/version/listings/runtime linkage PASS. Repeated executable SHA-256 `627106d80dc4d1ac5cc514fdf1642874d334852801e370daa7c70ceb98c0ea32` in the same environment. Canonical registry regression 9/9, documentation 8/8, bridge simulation 5/5. The build uses only the imported source, not old temporary checkouts; excluded unrelated runtime bridge/firmware assets are not qualified. Stock installed loader unchanged; no hardware operations. Remote local/published B2 revision equality and two-file scope independently verified. Preliminary R1/R2 acceptance under authorized fallback; independent Codex audit outstanding. OFL-B-R3 requires controlled branch-specific source-development admission; current manager rejects protected third_party writes, and dev mount remains read-only. No physical programming or vendor-interface changes.

## OFL-B-R3/R4 — controlled source development and native architecture — 2026-12-07 UTC

Owner-local activation of the exact five-file candidate passed rootless preflight, manager Go tests/build and gateway image build; only existing manager and repo-git services replaced. [R3](https://github.com/sirchuckalot/panolab-direct/commit/cad85ce96e565fac7fe621c5426cdac201bcf223) verified remotely: 10/10 gateway, 9/9 registry, 7/7 snapshot and 8/8 documentation tests; authenticated unchanged-byte write to the selected upstream part table succeeded; original license, registry, legacy reference, Rescue and research writes denied; selected protected commits denied; dev third_party remains read-only and canonical status clean after publication. The gateway is branch-scoped, checks complete source/manifest changes before commit, and does not grant a writable dev mount to Codex. [R4](https://github.com/sirchuckalot/panolab-direct/commit/1528d6786f745964b058551f2ae13089d6634e53) records the [upstream integration and acceptance matrix](../boards/pano_g2_rev_b/spi_bridge/README.md#native-integration-architecture-and-acceptance-coverage-ofl-b-r4). Material finding: XVC server presently supports FTDI MPSSE and libgpiod, not XPCU, and ignores its IP argument (INADDR_ANY); resolve at G5 before physical server qualification. Geometry/bridge selection findings retained for C4/C5/D. Gate B preliminarily accepted under fallback; independent Codex review pending. The prior broad platform regression retains 14 host-fixture/user-identity failures outside the accepted R3 scope; exact retired service rollback tags and nine historical stopped dev rollback containers remain owner-local retirement items. No cleanup, bypass or physical operation performed.

## OFL-C-R1/R2 — native LX150 device and Pano G2 board profile — 2026-12-07 UTC

[R1](https://github.com/sirchuckalot/panolab-direct/commit/d04387160f8d2c7258e74d75fd498a5042e3b447) adds the normalized 0x0401d093 LX150 IR6 part-table entry; existing exact-ID then masked-ID lookup unchanged. Maintained loopback XVC TAP fixture reproduced absent LX150 in pristine loader; corrected test verbosity to expose raw ID, existing LX100/LX150T and unknown-device controls passed. Rebuilt canonical native executable passed 7/7 detection tests, including 0x3401d093 and version variants. [R2](https://github.com/sirchuckalot/panolab-direct/commit/f5008c2646554c29ab6b2f0fd08e460db86eef9c) adds ordinary JTAG_BOARD profile pano_g2_rev_b / xc6slx150fgg484, SPI mode, explicit cable selection supported, upstream default clock. A temporary named-profile detect-only qualification guard rejects unqualified operations before cable/protocol initialization; this is not a general access-control boundary and must be reconciled before upstream submission. Native build: 56 translation units, 32 feature definitions, no compiler warnings, SHA-256 50684673a1c20f969cef93af8809db018d99a1c3a878a09833a324b8290620d7. 13/13 native CLI/TAP regression methods (11 negative operation subcases), registry 9/9, snapshot 7/7, documentation 8/8. Native board and FPGA listings checked; source manifests retain original import identity and cover current modifications. Actual scoped protected-source commits and non-force pushes succeeded, local/published equality and four-commit scope checked. Original recovery image and legacy bridge hashes unchanged. Xilinx USB 03fd:0008 and forwarded node observed from sysfs; no node opened, physical JTAG scan or configuration attempted, target identity not verified. C3 awaits specific owner authorization for bounded physical detect-only operation. C4 and later revisions remain dependent. Independent Codex audit pending; no deployment of development binary or upstream PR.

## OFL-C-R3 — native physical JTAG identification — 2026-12-07 UTC

With explicit owner authorization for bounded detect-only physical JTAG, tested the exact [C2 implementation](https://github.com/sirchuckalot/panolab-direct/commit/f5008c2646554c29ab6b2f0fd08e460db86eef9c) from the clean synchronized canonical checkout at 97a8c96f16336d3823f8e990f323222381f91eae. Registry verified; development executable SHA-256 50684673a1c20f969cef93af8809db018d99a1c3a878a09833a324b8290620d7. One warm Xilinx Platform Cable USB II (03fd:0008) forwarded node observed, approved private firmware path readable. Existing normal dev interface, explicit board pano_g2_rev_b, cable xilinxPlatformCableUsb, cold PID selector 0x000d (avoids reloading the already warm cable), approved firmware path, 750000 Hz, verbose level 2, detect only; three fresh processes each bounded to 15 seconds. All three exit 0 with byte-identical logs: FX2 0404, CPLD 1200, status 43 connected yes, actual 750000 Hz, raw 0x3401d093, end-of-chain 0xffffffff, one device, normalized 0x0401d093, Xilinx Spartan-6 xc6slx150, IR length 6 from native part table. IR length is the recognized table value, not a separate physical IR-length measurement; board/package/speed grade remain BSP identity, not independently encoded by the IDCODE. The maintained C1/C2 regression covers unknown device and invalid board rejection without hardware. Private logs build/pano-openfpgaloader/c3-physical-detect-{1,2,3}.log each SHA-256 765d59fe6fef70397586930547640a5b204479ca0a4b38bd2c9919c8b26d5aaf. Both original recovery acquisitions and legacy bridge hashes verified unchanged before/after; no target configuration, flash reads, erase or program commands issued. This establishes repeatable native warm physical detection, not cold initialization, SRAM programming, independent recovery or flash qualification. Cold same-process firmware reopen remains a G1 finding. C3 preliminarily accepted within its detect-only scope; independent Codex review outstanding. Next C4 generic SPI NOR geometry, software-only. No source implementation change or empty commit required.

## OFL-C-R4/R5 — generic SPI geometry and M25P128 device support

[R4](https://github.com/sirchuckalot/panolab-direct/commit/0a82c0e0c8932603871d28a6fc5d0906fc3a6693) adds device-specific D8 erase geometry and independent protection unit, checked arithmetic and aligned erase bounds, sparse-section merging, actual page-boundary splitting, 3/4-byte read splitting and error propagation; fixes false-success flash-read exception path. [R5](https://github.com/sirchuckalot/panolab-direct/commit/fe54f4dd7e7a95fa235253f2ef70cbc4847ba185) adds M25P128 0x202018, 16 MiB/64 x 256 KiB, three-byte RDID, documented no-reset/no-DPD/no-quad policy, top-only BP and SRWD preservation, monotonic device deadlines, and failure on unsuccessful protection restoration. Existing entries keep legacy defaults; a read-only initial RDID precedes legacy initialization. Manufacturer Rev 3 datasheet linked in source and owning BSP README. Sanitizer-backed actual SPIFlash mock transport regression passed, including legacy geometry, address/range/erase/page/protection tests, M25P128 command allowlist, busy/WEL/deadline errors; native build 56 translation units/32 feature definitions, no compiler warnings, 13/13 CLI/TAP tests, registry 9/9, snapshot 7/7, documentation 8/8. R5 executable SHA-256 30a6c7e737490a9fd1c4dfcc87b2b8c9a219fba3e9c25610ce9681ad786d12b4. Both revisions clean and synchronized at publication. Gate C preliminarily accepted; independent Codex review, real flash identification/transport timing/programming/recovery, and existing-device physical qualification remain outstanding. No physical I/O, installation, or hardware mutation in R4/R5. Next D1 native bridge reuse.

## OFL-D-R1 — native Spartan-6 wrapper reuse; D2 electrical review open

[Verified R1](https://github.com/sirchuckalot/panolab-direct/commit/d571fa3e89612b6b89862a904bcb5d432f81c3fd) adds a narrow four-pin Spartan-6 option to the canonical upstream wrapper, retaining ordinary six-port Spartan-6 behavior. Core SHA-256 remains 3844577787dd70f8de317c3f28542f81d50ea8855de93837d3e6c53d464ee230. The expanded Icarus fixture ran both the old adapter and new wrapper with identical result logs before the old adapter was retired; maintained regression passed version 02.00, short/extended 1–8191-byte transfers, MOSI/MISO, CS termination/extra clocks, UPDATE abort, infinite mode and consecutive frames. Yosys hierarchy/proc/opt/check and exact four/six-port assertions passed; simulation model initial declarations adjusted for Yosys compatibility. Registry 9/9, snapshot 7/7, documentation 8/8. Clean non-force publication confirmed. Independent Codex audit and vendor/physical qualification outstanding.

D2 source review (not accepted): all four existing UCF mappings and LVCMOS33 match the pinned LiteX Pano platform and historical xc3sprog pin mapping. The generic historical reference UCF says VCCAUX 3.3; the Pano-specific LiteX platform and owner-provided panologic-g2 Pano.ucf independently specify 2.5, retained. Historical same-target readback with a four-wire bridge demonstrates functional SPI reads but does not prove board WP/HOLD wiring or levels. No trustworthy Pano-specific WP/HOLD schematic or continuity evidence located in supplied sources or public reverse-engineering references. The native top-level exposes no auxiliary outputs. Existing BitGen settings UnusedPin:Pullnone and StartUpClk:JtagClk retained; upstream Xilinx::program_mem issues JSTART and 2000 TCK clocks. Actual configuration/pin reports remain D5 work; toolchain_info confirms existing licensed ISE worker but no bridge-specific profile or verified bitstream export. D2 physical termination evidence remains a prerequisite, not a simulated pass. No new hardware operation or vendor build. Need board-specific schematic/trace or owner-approved safe physical inspection evidence before closing D2; do not infer wiring or generate/load a bridge on that assumption. Existing detect-only guard, recovery material, and all other project branches unchanged.

## OFL-D-R2 — established Pano electrical interface, 2026-12-07 UTC

[Source/functional electrical acceptance](https://github.com/sirchuckalot/panolab-direct/commit/e93a09f55dabe83cde54d586589e7da6b94ac0ee) supersedes the prior D2 evidence gap without requiring an unrelated PCB reverse-engineering campaign. Owner directed use of the established working community implementations. Skip Hansen's [LX150 Linux programming transcript](https://github.com/skiphansen/panog2_linux) documents three successful erase/program/verify sequences with the M25P128 and matching legacy bridge header, followed by Linux boot. Tom's Rev B Makefile, pinned legacy four-port RTL/host command path, and Pano firmware SPI driver corroborate the established four-wire interface; Tom issue 7 directly documents floating unused outputs as the successful correction. Three supplied archive bridge hashes equal the locally proven historical bridge SHA-256. WP/HOLD operational treatment (no FPGA control needed) verified by historical working implementations; exact physical net/pull topology/voltages not measured or claimed. No extra outputs or protection bypass. Existing D2 pin/voltage/target/BitGen settings unchanged, source constraints and retained bridge hash reverified, full D1 Icarus regression passed; registry 9/9, snapshot 7/7, documentation 8/8. D2 preliminary electrical design accepted, D5 actual vendor pin/configuration reports and E/F native physical qualification remain mandatory. No new hardware operation. Independent Codex audit pending. Next D3 board-specific bridge selection.

## OFL-D-R3 — native board-specific bridge selection — 2026-12-07 UTC

[Verified revision](https://github.com/sirchuckalot/panolab-direct/commit/9bfaeb5ba1a38eda8ae16dac8cf6009432bcf38d) adds an optional board-level SPI bridge suffix passed from the existing native CLI to Xilinx::load_bridge. Pano retains xc6slx150fgg484 and selects spiOverJtag_pano_g2_rev_b.bit.gz; explicit --bridge takes precedence, existing package naming and OPENFPGALOADER_SOJ_DIR remain unchanged. No generic-package fallback; existing same-name .bit fallback remains. Reject unsuccessful parser or empty bitstream before configuration. Maintained C++ resolver/actual BitParser regression verifies every existing board's default, Pano selection, explicit/directory overrides, missing package, missing/corrupt board file with generic file present and uncompressed fallback. Full native build 56 translation units/32 feature definitions, zero warnings, binary SHA-256 224d2ad564539315923f7a626e71b021f2ad15e3a207d7779be9fbebf78e7f61; native CLI/TAP 13/13, existing mock flash regression, registry 9/9, snapshot 7/7, documentation 8/8 passed. Clean synchronized publication. No generated or installed Pano bridge yet; detect-only guard retained, no hardware operations, independent Codex audit pending. D4 live toolchain discovery confirms missing fixed explicit BitGen profile and normal verified bridge artifact export; proceed only through reviewed owner-local interface correction, no default-profile hardware bridge or maintenance bypass.

## OFL-D-R4 — bounded native ISE bridge build/export, 2026-12-07 UTC

[Verified infrastructure revision](https://github.com/sirchuckalot/panolab-direct/commit/a931bdeef97fd0a484e2bb5786115bb731a98b5f) adds fixed bridge profile and b1 artifact export to the existing five-tool worker/Manager contract. Both owner-local image builds passed mandatory Go suites; guarded refresh authenticated canary passed, unchanged other services. Worker image sha256:a49315b1a47c7f9226045eb44bee1732e52ca16b2b12c97d29f3578ca506152b; Manager sha256:6389e5f251d67db3678cdabbcf6653ecb0b11c7024d9fc1c8d95e71e3874c443. Activation script contained one malformed checksum line for main_test.go; independent laptop check matched previously recorded c573ba49a4b0488fea52469d2a7005500cb36d2b781a0015f3d2ad32aa390564, no source drift. Python staging 14/14, legacy proxy 32/32, timing core 27/27, registry 9/9, docs 8/8. Retained reference job 1796532639242600167 returned REFERENCE_CHECK_PASS; ordinary fixture job 1796628783401143054 completed all six stages and exact routed identities; license now validated. Actual bridge job 1796628841436593540, source SHA-256 09dc5b2811a0d27c97db671174238f4feb564058ff1f39a4827ded9749bc042f, all six stages succeeded; authenticated b1 pages reassembled and SHA-verified on laptop: gzip 8184 bytes 5c2cd7e0c88ff6e5b5deba22ee4df9510dd6735fbc9b963bb7b992d7c476407e, decompressed 4220305 bytes 485b35c0741162be80f8e4b148bda7a0e67ee10536fe9bc6bf30889cc33be961. BitGen report confirms UnusedPin Pullnone, StartupClk JtagClk, VCCAUX 2.5, zero DRC errors/warnings; PAD reports exact four pins/standards; PAR fully routed, MAP 82 FF,116 LUT,36 slices,4 IOB,2 BSCAN. Configuration/timing/pad/PAR/MAP reports retrieved with full digest checks. Invalid offset, path, raw bitstream and ordinary-job export rejected. D4 accepted provisionally, but D5 not accepted: TRACE explicitly reports no timing constraints; zero PAR score does not prove timing closure. No hardware load. Existing license subscription warnings retained; exact rollback retirement owner-local and independent Codex audit pending. Next D5 native build integration, real clock/timing coverage and repeatability.

## OFL-D-R4 diagnostic correction and OFL-D-R5 — constrained native bridge, 2026-12-07 UTC

[Verified d1 diagnostic correction](https://github.com/sirchuckalot/panolab-direct/commit/31e8b9c37aaa2428e2d6616c45146b8c706a754b): owner-local pinned Go builds and authenticated canary passed, all nine pre-activation checksums correct. Worker image sha256:35c25fe8d956756b2d8144f7d1a227db6a17b325276753faf7471cf7dfebe21b; Manager sha256:d453fdef34d9efa208383413d39db069e357e60230b7eccd1fdc45adcd76cde2. Live retained failure 1796629619661393563 yielded two ConstraintSystem:59 MAXDELAY net binding errors, exact 1569-byte NGDBuild log SHA-256 8e8ce968449332e1479556ff832256a3ff5aa26a496b43ca65a6e36ba0f8aace. Exact offending names not returned; corrected alias-based constraints by tested iteration. Success-job and traversal diagnostic requests rejected; retained reference timing PASS. No raw log exposure.

[Native implementation revision](https://github.com/sirchuckalot/panolab-direct/commit/a76fc7e3adc39687ea323c0dca263f1ee2c13d7a): two independently executed licensed builds 1796631076459600016 and 1796631198268967329 from exact reconstructed source digest 028818c34f140d0498fdcf3abee7c8bc15ba5780552cc9a3ad24634f4eb8d7f0. Two 100 ns domains, 1028 paths, 13 nonempty net constraints, 556 connections, all constraints met, 0 timing errors, worst registered-output slack +2.934 ns. Actual routed pin/BitGen reports verify four LVCMOS33 signals, Pullnone, JtagClk, VCCAUX 2.5, 0 DRC errors/warnings; PAR fully routed, 82 FF,116 LUT,36 slices,2 BSCAN. Full retrieved .bit SHA-256 526eb75aae7a9db88affc7dae296572f3a82aa8aead1f293c98bc796c9d10460 and b32ad222736b1c20b430a2ea624c986c3668e83511461d2f9e41a03911014ee0 differ in time field only; exact 4220212-byte configuration payload SHA-256 c129dd5571312478dd092a422420bec607c9b627cdf4ae342329212b40109e34 identical; TRACE/BGN timestamp-only differences. Native-named gzip 8168 bytes SHA-256 24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41 retained in ignored build storage. Full Icarus/Yosys bridge, native resolver/actual BitParser, CLI/TAP 13/13, registry 9/9, snapshot 7/7, docs 8/8 passed. D5/Gate D preliminary PanoLab implementation acceptance, not external timing or physical qualification; 10 MHz internal target and 6 MHz-derived routing budgets do not prove external setup/hold. Initial physical qualification at 750 kHz. Standalone upstream build/distribution integration remains later integration/contribution work. Before E resolve host packet bounds and startup behavior, verify recovery hashes, require explicit physical approval. No hardware operation. Independent Codex audit and owner-local exact retirement pending.

## Native host frame-boundary correction before OFL-E — 2026-12-07 UTC

[Verified correction](https://github.com/sirchuckalot/panolab-direct/commit/63dbe13c8379cbb0ad297600a9320bc0ad89572a) fixes the v2 host short/extended header boundary at total length 32, rejects payload >8190 before JTAG, and exposes transport payload limits to the generic flash read chunker (8187/8186 read bytes with 3/4 address bytes). The named Pano rejects a non-v2 bridge; dump write/close failures propagate. All 8191 representable frame lengths checked with actual production header helper; ASan/UBSan flash mock verifies continuous multi-frame read, address width transition, insufficient limits and injected failures; actual vendor artifact parser, native 56 TU/32 feature build, CLI/TAP 13/13, registry 9/9, snapshot 7/7, docs 8/8 pass. Native binary SHA-256 32c14ed3ebdeac653840d9e192a77257ee1ed3dd0550581444d9acfa43fb376d. Stage source digest unchanged; no RTL/bridge artifact change. Preflight rehashed both 16 MiB originals (1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4), historical bridge af66b86bd1cf0aece5efe423ace7d6e4520141b29692c8eb91f30e702fe012c4; passive sysfs sees 03fd:0008. Startup review finds native program_mem INIT_B poll unbounded and DONE failure not propagated; Jtag::read_write ignores low-level writeTDI return. Resolve bounded startup/error propagation and scoped read-only CLI admission before E2, with tests. E1 physical scope approval not yet granted; prior C3 detection-only authorization does not extend. No new physical operation. Independent Codex audit pending.


## OFL-E-R1 admission and OFL-E-R2 configuration blocker — 2026-12-07 UTC

The owner explicitly authorized exact-artifact volatile configuration, identification, read-only SPI acquisition and normal boot restoration, excluding persistent flash mutation. [E1 admission revision](https://github.com/sirchuckalot/panolab-direct/commit/1945a56fde00a763a92be3779153b1de8c9efb6e) adds bounded startup and transport error handling, exact-target/bridge admission, read-only CLI/SPI scope and native loopback failure tests. Native build 56 TUs/32 features, CLI/TAP 24/24, geometry sanitizer and source/documentation regressions passed; exact candidate binary 1aa9eb31d38ea4b18f1c4793c715f770cfad7749779f438d2c16af6c1d0318b7. E1 prerequisites satisfied: actual cable status 43, warm 03fd:0008, XC6SLX150 raw 0x3401d093, 750 kHz; both 16 MiB original images SHA-256 1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4, legacy bridge af66b86bd1cf0aece5efe423ace7d6e4520141b29692c8eb91f30e702fe012c4, exact qualified native gzip 24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41 and recovery runtime verified. E1 preliminary acceptance; no recovery demonstration inferred.

First native load transferred the complete stream but exited 1, IR 0x11, INIT=1 DONE=0, log SHA-256 d483a1f07e60e35a74b730fe0629e89e55571aa7a4162482d13e0cb444f67563. No USER4/SPI command followed. [Diagnostic correction](https://github.com/sirchuckalot/panolab-direct/commit/6bb2e1bef7666f840706acc5e0ba9e8eb4c890ef) corrects Spartan-6 USER4 to 0x1b, implements family-specific 16-bit STAT read and independently documented XPCU A6 count/padding. Native full build, 25/25 CLI/TAP, 38 fake FX2 transfer cases plus failure/no-replay, registry 9/9, snapshot 7/7, docs 8/8 pass. Exact binary a3b0ecae31449801e9c5fbbdba9252997bfb3062c492982cadd6d0f9a9e536e1. Actual detect at 750 kHz still succeeds; second native load produced the identical failure log. Actual STAT 0x0305 after both attempts, CRC_ERROR=1, log SHA-256 0dfb4eb915bc946b00fc51b5b21ce96dfa50117075ac11b57141d9e794aabc98. This framing change has not resolved physical configuration.

Independent comparative SRAM-only load of exact raw native .bit SHA-256 526eb75aae7a9db88affc7dae296572f3a82aa8aead1f293c98bc796c9d10460 with previously used xc3sprog (tool hash c600dc7052e74a1a42b1e70fb7a98ef609fd69e81f80ab1142ebbc5ce02a0a88) reported configuration failure IR 0x19 despite exit zero. Legacy tool uses its own historical cable clock initialization; clock rate was not measured. Subsequent native STAT 0x0301 CRC_ERROR=1, log e9ca307cce185e1d59fc9cd1857f75ec9d08005509811a02011f2160b81d42e6. Historical recovery bridge also reported IR 0x19 despite exit zero. Native normal boot restoration exited 1 with INIT/DONE deadline exceeded, log ef3212ea817227eec2b4eda19b1cc624ee213f87433c9c664cef54da1a1ec606. Correct JTAG identification remains available, but no running FPGA configuration verified. Common failure does not isolate the root cause. Stop physical operations pending owner power cycle and fresh baseline verification. No persistent SPI operations issued during E2; both preserved original images and historical bridge rehashed identically (not a fresh physical flash comparison). Private detailed logs, including device identifiers, remain ignored under build/pano-openfpgaloader/gate-e/. E2/E3/E4 remain open; 19/49 revisions, 4/10 gates preliminarily accepted. Independent Codex audit still required.


## OFL-E-R2 — Post-power-cycle native volatile configuration, 2026-12-07 UTC

Owner confirmed physical Pano power cycle. Canonical checkout aa3f3f477c5c39e3b0ed5a91584e20a1cb2735e9 clean and synchronized at admission. Reverified native executable a3b0ecae31449801e9c5fbbdba9252997bfb3062c492982cadd6d0f9a9e536e1, native bridge gzip 24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41, historical recovery tool/bridge and both original backup identities. Fresh native STAT 0x2000 (DONE=1, CRC_ERROR=0); warm USB 03fd:0008, cable status 43, LX150, 750 kHz. Historical xc3sprog -I recovery procedure succeeded with JEDEC 20 20 18 and 65536-byte read at offset zero matching both originals exactly, SHA-256 02c6d6530afaa5b8a06e1443fb09438603a366ad192f856154f1eca3376013ae. Two actual fresh-process native volatile loads of the same D5 artifact then exited zero, IR 0x35 (INIT=1 DONE=1), USER4 exact 02.00, JEDEC 0x202018, 64 x 262144 bytes, RDSR 0x00 (WIP/WEL=0); identical logs SHA-256 4f0e3ac4ce88f1d2556a76ffd017788c9f6db3ff68a493214fb544e80fbff759. Separate intervening warm reopen with --skip-load-bridge repeated version/JEDEC/status successfully, log d4e0bfb4cfde86f0534f9939b6366d402d0e5de0523af59f3edbf7dfcb7ca613. Prior CRC failure cleared after owner power cycle, exact root cause not isolated; no claim that a specific USB patch alone fixed it. No unexpected cable disconnect or reported electrical anomaly; no direct voltage/timing measurement. E2 preliminary physical acceptance for this unit and 750 kHz only; no persistent flash writes. E3 bounded native read comparisons and E4 full independent acquisition remain required. Independent Codex audit pending. Private logs under build/pano-openfpgaloader/gate-e/.


## OFL-E-R3 — Native physical SPI bounded reads, 2026-12-07 UTC

From synchronized E2 checkpoint 51955cce1d0530212044c2540e0ea60ce131e1cb, exact native binary a3b0ecae31449801e9c5fbbdba9252997bfb3062c492982cadd6d0f9a9e536e1, same qualified bridge retained in SRAM, fresh processes at 750 kHz with --skip-load-bridge --skip-reset; every operation rechecked native USER4/JEDEC/status. Seven exact-length reads matched both original 16 MiB acquisitions byte-for-byte: (offset,length) (0x000000,4096), (0x012345,513), (0x0000ff,257), (0x03fff0,300), (0x800013,1025), (0xfffff0,16), (0xffffff,1). Page and 256 KiB sector boundaries included; first five samples contained multiple distinct byte values, last two all one value (not independent proof of non-aliasing). Overflow (0xffffff,2), zero length and outside-capacity (0x1000000,1) rejected by CLI before cable initialization with no output file. No persistent writes; private data/logs retained under build/pano-openfpgaloader/gate-e/. E3 preliminary acceptance on this unit; full acquisition E4 remains open. Independent audit pending.


## OFL-E-R4 and Gate E — Complete independent native SPI acquisition, 2026-12-07 UTC

From synchronized E3 checkpoint c43058c4d4ebc85bbde72c19adf906e76cdef739, exact native binary a3b0ecae31449801e9c5fbbdba9252997bfb3062c492982cadd6d0f9a9e536e1 and retained D5 bridge, acquired sixteen consecutive 1048576-byte chunks (offsets 0x000000 through 0xf00000) using fresh native processes at 750 kHz, --skip-load-bridge --skip-reset. Every chunk verified against both originals immediately; elapsed 24.15–24.29 s per MiB, approximately 387 s acquisition total. Assembled exactly 16777216 bytes, byte-for-byte comparisons with both independent historical acquisitions and all 64 physical sectors passed; all three full images SHA-256 1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4. Native offset/length semantics and byte order agree throughout actual address space. Private native full image, per-chunk data/logs and acquisition procedure retained under build/pano-openfpgaloader/gate-e/. No flash contents or private device identifiers committed.

Authorized native --reset exited zero with normal boot INIT/DONE/IR check passed, log cb3ef263172f7b48450688a4d49f4fd26390c05cb56185a2086e13ba98b9af29. Fresh STAT read 0x2000, DONE=1 CRC_ERROR=0, identical to post-power-cycle baseline, log 44ff93b2e0a42b6d9355379d7a89035b33a4ba90daf0d1e382bb640452cf8d99. Configuration recovery demonstrated, application/network health not tested. No persistent flash mutations issued. E4 and Gate E preliminary physical acceptance on this target at 750 kHz, pending independent Codex audit; prior configuration failure exact cause remains unisolated. 22/49 revisions, 5/10 gates preliminarily accepted. Gate F requires independently reviewed exact sector/region map, recovery and separate owner-approved persistent mutation scope; no authorization inferred from the read-only campaign.


## OFL-F-R1 — Current flash layout and bounded mutation admission review, 2026-12-07 UTC

[Verified preflight and regression revision](https://github.com/sirchuckalot/panolab-direct/commit/6dca874183e7ec4ac879c8438ec0b56c5b5d560a) reconciles the actual three matching full-chip acquisitions, not the incompatible stock reference layout. Exact installed compressed configuration payload 2753486 bytes (0x2a03ce), SHA-256 3cd48638222a2ab27a76e1fcb8210c4633fce4f30fab9c9ddc73ed74f99ac5cd, matches public panog2_opl3 prebuilt/pano-g2.bit blob 8a078b87f3d9a5ceea05dfc7e84a7065d1198135 at revision 0d1f7bdf714206662dae2c859c07416f34899ac6. Entire filesystem at 0x8a0000–0xffffff matches published Git blob eaec16467456fa0651d316a444245e4b62cf6ed1; fixed singleton runtime config and read-only HAL confirm application use. Boot padding and all other nonempty/unknown metadata remain protected. Selected proposed complete 256 KiB sector 0x3c0000–0x3fffff is outside boot and application allocation; original and immediate guards all FF, exact SHA-256 3b874d3ba46c638fc3094f8e92fb744ca974893873f8885f54e23760f9b6311b, separate private copies saved. Reverified all three full images, historical recovery tool/bridge, current native artifact/binary; warm USB 03fd:0008 observed passively. No new physical operation.

Actual contiguous native erase/program/verify path reviewed, including D8 rounded extent, page splits, status deadlines, failure exit and native verification. Maintained stateful NOR mock (ASan/UBSan) exercises sector seed, observable erase using ordinary combined write with FF payload, nonzero/partial/full/crossing pages, final byte, complete restoration, and silent ignored program rejected by verify; synthetic adjacent non-FF contents unchanged. CLI/TAP read-only 25/25, registry 9/9, snapshot 7/7, docs 8/8 pass. Existing production Gate E guards unchanged; test scope is software only, not physical geometry proof. Adjacent all-FF sectors cannot reveal redundant erase from byte comparisons alone. F1 remains OPEN pending explicit owner mutation authority for this exact sector and implementation/verification of temporary scoped CLI and transport admission; no persistent mutation, no broad erase/protection operation. 22/49 revisions, 5/10 gates preliminarily accepted; independent Codex audit pending.


## OFL-F-R1/R2 — Owner-scoped admission and native physical erase, 2026-12-07 UTC

Owner explicitly approved erase, test pattern programming, verification and restoration of the single 256 KiB sector 0x3c0000–0x3fffff on the connected unit. [Scoped admission implementation](https://github.com/sirchuckalot/panolab-direct/commit/595a0f26ab47c018c94a673a7c72166bd2463ea4) restricts parsed raw binary range, CLI verification and transport WREN/D8/PP to approved contiguous write; other mutation opcodes forbidden. Full 56-TU native build, all 256 opcode predicates, 27 CLI/TAP methods incl stateful write/verify failure, registry 9/9, snapshot 7/7 and docs 8/8 pass. Binary SHA-256 9e9168e7923184bd7cdb2ddcc3f5c2cfefd490bd10365f4ca6163303409b7ff0. Live exact D5 bridge, 750 kHz, USER4 02.00, JEDEC 202018, RDSR 00; current boot prefix, complete three sectors, filesystem prefix and last 64 KiB match originals. All original recovery identities reverified. F1 accepted preliminarily.

F2 seed: native verified raw 262144-byte payload at 0x3c0000, exactly one logged D8 at that address, 1025 non-FF marker bytes distributed over all 1024 pages including final byte. Exact entire selected sector SHA-256 c63a4854071d48619c0c4cb16fc73a08a102309c472d9484bc5b8f1edffb9023; both full adjacent sectors preserved in independent 786432-byte acquisition SHA-256 9ec592de2b6ab50e08bde95cf3fd495f234d716370fabc4ecea2ac28df18b5da. F2 erase: native verified one-byte FF write (combined ordinary erase/program), exactly one D8 at 0x3c0000, all 262144 target bytes returned to FF, SHA-256 3b874d3ba46c638fc3094f8e92fb744ca974893873f8885f54e23760f9b6311b; all three sectors returned to original SHA-256 902ab44f9b6b07c34a29958b325726ba7f6d506403335cf95a2af25e0ca1ad00. Program/erase operations exited zero in 14.14/1.78 seconds; RDSR 00 before/after each; no retries. Physical 256 KiB extent successfully erased; actual native command address logged, surrounding data preserved, but already-FF neighbors cannot expose redundant erases via byte equality alone; no physical signal capture. F2 preliminary acceptance of observable behavior at 750 kHz, limitation retained for independent audit. F3–F5 remain open. Private evidence in build/pano-openfpgaloader/gate-f/; current selected sector restored, FPGA bridge remains volatile. 24/49 revisions, 5/10 gates preliminarily accepted.


## OFL-F-R3 — Physical native page programming, 2026-12-07 UTC

From published F2 checkpoint 681b448ae7a43ebfa1b18189e8dd1d5a7207324f, unchanged native binary 9e9168e7923184bd7cdb2ddcc3f5c2cfefd490bd10365f4ca6163303409b7ff0 and exact D5 bridge at 750 kHz. Four fresh native raw binary writes with mandatory verify, each logging exactly one D8 at authorized 0x3c0000: unaligned 29 bytes at 0x3c0011, complete 256 bytes at 0x3c0100, 513 bytes crossing multiple pages at 0x3c01f0, and one byte 00 at 0x3fffff. Independent pre/post 786432-byte acquisitions of the entire target and both neighboring sectors matched all expected bytes. All four writes exited zero in 1.78–1.80 s; native USER4 02.00, JEDEC 202018 and RDSR 00 confirmed before/after every mutation. No retries or other mutation extent. Last sector SHA-256 451bb74813c0e327c931984ef4b55b495138ef0ffa4d377391c9002fc0c5b255, one non-FF byte. F3 preliminarily accepted for this unit; proceed directly to authorized F4 restoration, then full independent flash acquisition. Adjacent all-FF limitation and independent Codex audit retained. Private exact patterns, command logs and readbacks under build/pano-openfpgaloader/gate-f/. 25/49 revisions, 5/10 gates preliminarily accepted.


## OFL-F-R4 — Complete original persistent contents restored, 2026-12-07 UTC

From published F3 checkpoint 0504470b62ec1f92456029716a5f2c68b65d0572, unchanged exact native F binary and D5 bridge at 750 kHz. Verified pre-read of target and both neighbors, native combined erase/program of one FF byte at 0x3c0000 with exactly one logged D8, native verify and separate complete 786432-byte post-read equal original (SHA-256 902ab44f9b6b07c34a29958b325726ba7f6d506403335cf95a2af25e0ca1ad00); RDSR 00 before/after. Independently acquired all 16 MiB in sixteen 1 MiB chunks and compared every chunk, assembled length 16777216, all 64 sectors and full file byte-for-byte with both historical acquisitions and native E4. All four SHA-256 1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4. Native --reset exited zero, INIT/DONE/IR check passed (log cb3ef263172f7b48450688a4d49f4fd26390c05cb56185a2086e13ba98b9af29); separate fresh STAT 0x2000 DONE=1 CRC_ERROR=0 (log 44ff93b2e0a42b6d9355379d7a89035b33a4ba90daf0d1e382bb640452cf8d99). Exact persistent restoration and FPGA configuration demonstrated, not application/audio health or proof against redundant erase of already-FF neighbors. No further physical mutation is needed for F5; error/protection tests offline. Private full image and evidence retained under build/pano-openfpgaloader/gate-f/. F4 preliminarily accepted, 26/49 revisions, 5/10 gates; independent audit pending.


## OFL-F-R5 and Gate F — Bounded failure handling and restoration, 2026-12-07 UTC

[Maintained offline failure qualification](https://github.com/sirchuckalot/panolab-direct/commit/c94b238b2d5ce5eef2a08a64e7cb153d28569862): 30 native CLI/TAP methods passed, including injected truncated reply after D8, first PP, and verification READ, nonzero process result with no further mutations, fresh independent read-only recovery of modeled observed bytes, actual production PP busy deadline, full-device protection denial before WREN. Fake FX2 actual backend 38 framing transfer cases and five control/error/short I/O faults with latched failure/no replay and fresh synthetic reopen passed. ASan/UBSan stateful NOR and geometry tests cover invalid bounds/unsupported erase, read/erase/program/status/verify failures, ignored commands, busy timeouts, reversible modeled BP and SRWD preservation. Registry 9/9, snapshot 7/7, docs 8/8 passed. Physical protection settings untouched; actual status zero before/after each of seven approved writes. No new physical fault injection or mutation for F5. Exact native binary 9e9168e7923184bd7cdb2ddcc3f5c2cfefd490bd10365f4ca6163303409b7ff0 and D5 artifact unchanged, target restored by F4. Gate F preliminarily accepted (27/49 revisions, 6/10 gates), for this unit and qualified extent at 750 kHz only; actual selected sector observable erase and adjacent content preservation verified, inability to detect redundant erase of already-FF neighbors explicitly retained. Independent Codex revalidation, original CRC cause, broader regressions and application/runtime health remain open. Next G1 cold cable lifecycle qualification, no additional physical mutation inferred.


## OFL-G-R1 — Supported cable lifecycle without cold-start redevelopment, 2026-12-07 UTC

[Reviewed operating procedure](https://github.com/sirchuckalot/panolab-direct/commit/f1cbed08aa68f0523ac7e2948b7ced367cc9277a) establishes the owner-directed unchanged stock firmware initialization and fresh-process workflow. Reused prior physical cold 03fd:000d, stock FX2 initialization, same-port warm 03fd:0008 and USB hotplug evidence, C3 three identical native warm scan logs and subsequent E/F fresh-process operation. Preliminary same-process cold log shows firmware load completion followed by explicit reopen failure; next fresh process identifies XC6SLX150 at 750 kHz. Parent objective section 6.2 explicitly permits separate reliable stock initialization; no requirement to correct same-process reopening for board support. Owner-directed unpublished G1 driver experiments withdrawn; exact restored Gate F native executable SHA-256 9e9168e7923184bd7cdb2ddcc3f5c2cfefd490bd10365f4ca6163303409b7ff0, D5 bridge gzip 24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41 and both original 16 MiB backup hashes reverified. Native CLI/TAP 30/30, retained fake FX2 38 transfer and five fault/no-replay/reopen cases, documentation 8/8 passed. Passive warm USB identity observed; no new physical transaction or cold-start test. G1 preliminary acceptance for the documented separate-init workflow, not same-process automatic reopen or fresh end-to-end physical reconnect of this exact binary; composite evidence and audit limitation explicitly retained. 28/49 revisions, 6/10 gates preliminarily accepted. Independent Codex audit pending. G2 requires known board-compatible application artifact and specific physical SRAM authorization; no authorization for new physical mutations inferred.


## OFL-G-R2 — Native application SRAM programming and boot restoration verified, 2026-12-07 UTC

[Published implementation, regression and physical evidence](https://github.com/sirchuckalot/panolab-direct/commit/c42c74232a5fe836dc1e4e8130635563bb170cef) admits native positional and explicit --write-sram .bit at 750 kHz, checks parsed target/length before configuration, preserves the existing cable/bridge/flash programming paths. Exact public OPL3 bitstream SHA-256 876d04317c63280b4b8e90ef2e56bd610370a12c909297ef392121ace940e8db, 2753486-byte payload matches both original backup prefixes. Exact native candidate SHA-256 01c2fa8703dc88ebbb23abfebed5942488899030ff6fe0b17070b3fd919e0fff; 56 translation units/32 feature definitions, 32/32 CLI/TAP methods incl exact synthetic SRAM data and no SPI transactions, wrong-part/truncated/empty input rejection, registry 9/9, snapshot 7/7, docs 8/8 passed. Explicit owner authorization: two actual native SRAM loads, 45.46/45.36 s, exit zero, IR 0x35 INIT/DONE asserted; independent detect and STAT 0x373c after each (configuration startup flags set, ID/CRC/DEC errors clear). Normal flash boot reset and continued JTAG passed; immediate STAT 0x2000 became settled 0x373c. Both original backup file hashes unchanged; no persistent flash command issued, no new complete live flash acquisition. Audible/serial playback during SRAM operation remains unobserved because neither interface is exposed to dev; G2 remains open for application-level startup observation, not a programming failure. Coherent verified implementation published with this limitation; 28/49 complete revisions, 6/10 gates. No cold-start changes or Codex invocation. Eventual independent audit remains required. Private evidence build/pano-openfpgaloader/gate-g/.


## OFL-G-R2 — Owner-observed application startup closes physical SRAM qualification, 2026-12-07 UTC

[Application playback observation](https://github.com/sirchuckalot/panolab-direct/commit/d31536388f0cb39a51ff9f1ac8f876a27cb7b3e2) supplements the preceding measured SRAM and restoration evidence. Owner directly heard music, interruption during reload, and resumed playback; the application startup criterion is met by physical owner observation, not inferred from STAT or represented as an agent audio capture. No repeat hardware operation or implementation change was needed. Documentation 8/8 passed. G2 preliminarily accepted, 29/49 revisions, 6/10 gates; eventual independent audit remains pending, no Codex invocation.


## OFL-G-R3 — Flash boot, reset and application-independent recovery, 2026-12-07 UTC

[Reviewed composite recovery evidence](https://github.com/sirchuckalot/panolab-direct/commit/b636bc762432f2e6df13e399a59815ed9be7c227) closes G3 using physical E2–E4, F4 and G2 results: application-independent JTAG and legacy recovery readback, subsequent bridge loading and native flash boot restoration, full 16 MiB equality after the authorized F campaign, return from application SRAM to healthy settled flash boot, owner-observed playback and 32/32 native regression. No redundant physical action; no new persistent operation in G2. Initial CRC failure cause remains unisolated and owner power-cycle recovery retained. Documentation 8/8 passed. G3 preliminarily accepted, 30/49 revisions, 6/10 gates; eventual independent audit pending.


## OFL-G-R4 — Applicable Spartan-6 diagnostic coverage, 2026-12-07 UTC

[Published diagnostic capability classification](https://github.com/sirchuckalot/panolab-direct/commit/c3944a54009be0575a594859da9ada04c386f358) distinguishes physically verified identification, chain enumeration, configuration completion, STAT and boot status from unsupported native DNA/other-register and inapplicable later-family XADC operations. Four offline invalid-operation checks rejected before cable creation; documentation 8/8 passed. No redundant physical action or new silicon feature. G4 preliminarily accepted, 31/49 revisions, 6/10 gates, eventual independent audit pending.


## OFL-G-R5 — Native XVC software implementation and offline verification, 2026-12-07 UTC

[Published native XVC implementation](https://github.com/sirchuckalot/panolab-direct/commit/d2f85408a54fbe957963e05185d4f3896e4c715b) connects the upstream server to XPCU via the existing A6 framing and exact TMS/TDI/TDO vectors; corrects XVC maximum vector length negotiation, loopback-only XPCU server admission at 750 kHz, one client, bounded framing, connection recovery and terminal backend error reporting. Cold initialization, direct programming and SPI implementation retained. Native build SHA-256 470c84167c0daf55606513a2a4c4109d60e18b1c1130f0413a052fd451607edd; 38/38 native CLI/TAP/server methods (six new actual server tests with fake FX2), 38 direct + seven mixed-vector + ten fault/no-replay framing cases, registry 9/9, snapshot 7/7, docs 8/8 passed. Exact bridge, OPL3 image and both original backup hashes rechecked. No physical operation; software milestone only, 31/49 revisions and 6/10 gates complete. Physical XVC ownership and detection remain to qualify under specific owner approval; G6 remote volatile/bridge/read-only/restore operations remain open. No persistent mutation, public listener, cold-start change, or Codex invocation. All maintained source and tests are tracked; generated artifacts remain ignored.


## OFL-G-R5 — Physical native XVC and exclusive cable ownership, 2026-12-07 UTC

[Published physical G5 verification](https://github.com/sirchuckalot/panolab-direct/commit/79d1d8eb2100468c46094f00c44ccb77ae017493) establishes XVC 1.0/8192-bit negotiation, 750 kHz actual cable, two fresh native remote detections of the physical LX150, STAT 0x373c, second TCP client rejection and competing direct USB claim rejection, clean server shutdown and recovered direct detection. Exact native candidate SHA-256 470c84167c0daf55606513a2a4c4109d60e18b1c1130f0413a052fd451607edd, no persistent change or cold-start change. G5 preliminarily accepted, 32/49 revisions, 6/10 gates; eventual independent review pending.

## OFL-G-R6 — Remote SRAM verified; recurrent bridge CRC failure, 2026-12-07 UTC

[Published G6 evidence and recovery boundary](https://github.com/sirchuckalot/panolab-direct/commit/82088322cd96491492040de7500513649b97d36f): exact OPL3 SRAM load over physical XVC in 60.04 s, IR 0x35 INIT/DONE, fresh detection and STAT 0x373c, XVC flash boot restoration passed. Corrected local log-descriptor harness error before any client command; subsequent exact D5 bridge load failed IR 0x11 after 92.19 s, no SPI commands reached. Single direct control reproduced IR 0x11 after 69.36 s and STAT 0x0305 CRC_ERROR, ruling out an exclusively XVC-specific failure as established cause. Exact full 4220212-byte bridge client payload matched expected offline (4201 vectors); modeled flash identification passed. Normal direct boot restored, settled STAT 0x373c, original backup hashes unchanged, no active server or flash mutation. Earlier same Gate E native/legacy CRC failure cleared by owner power cycle; actual root cause remains unisolated. Next action one owner-local Pano power cycle without changing cable cold-start, then verified warm identity/status and bounded remote bridge/read-only campaign. G6 and G7 remain open; 32/49 revisions, 6/10 gates. No Codex invocation. Docs 8/8 passed; private evidence preserved.


## OFL-G-R6 — Raw JTAG recovery diagnostics, 2026-12-07 UTC

Owner directed raw nonpersistent JTAG recovery before modifying production routines, superseding routine manual power cycling. Existing physical XVC server and unchanged candidate binary used. Physical BYPASS comparison passed 8,388,608 pseudorandom bits without errors. Raw JSHUTDOWN lowered DONE; JPROGRAM/ISC flow measured INIT low/high, but full exact bridge and known OPL3 loads, CRC accumulator reset, and legacy IPROG did not establish startup. STAT 0x8305 observed after OPL3 failure; ISC sequence removed the strikeout indication but CRC_ERROR remained (0x0305). Other register reads including BOOTSTS returned unvalidated 0xBEEF; no strike count inferred. Short exact bridge-prefix test failed expected COR1/COR2 readback before frame-data transfer. Last normal reset timed out; current boot not verified, superseding previous healthy state. See [G6 raw investigation](../boards/pano_g2_rev_b/spi_bridge/README.md#g6-owner-directed-raw-jtag-recovery-investigation-2026-12-07-utc) for detailed results and limitations. No persistent flash operation, CRC bypass, cold-start change, production source modification or Codex invocation. Private evidence retained, original backup hashes unchanged, local servers exited. G6/G7 remain open, 32/49 revisions and 6/10 gates preliminarily accepted; root cause not established. Next discriminate configuration packet acceptance against the vendor reference sequence rather than repeating unchanged transfers or treating manual power cycling as the correction.


## OFL-G-R6 — Owner-deferred recovery defect and restored baseline, 2026-12-07 UTC

[Owner deferral and measured restoration](https://github.com/sirchuckalot/panolab-direct/commit/99b851b8eccadcbd8bc1a19676782d9cdae3be00): owner power-cycled the Pano and directed that recurrent configuration CRC/recovery debugging be deferred. Exact unchanged native binary, bridge and both original backup hashes verified; warm cable, correct LX150 detect, initial STAT 0x2000 then settled healthy 0x373c. No additional configuration or persistent flash operation. Root cause and deterministic JTAG-only recovery remain open; power cycle is a workaround, not a fix. Preserve existing raw evidence and upstream comparison. Resume normal authorized G6 bridge/read-only/restore qualification; no further exploratory recovery work. G6/G7 not yet accepted; 32/49 revisions, 6/10 gates. Documentation 8/8 passed; independent audit pending.


## OFL-G-R6/R7 — Physical XVC completion and complete operational regression, 2026-12-07 UTC

[Remote physical qualification](https://github.com/sirchuckalot/panolab-direct/commit/9fe5453826198a95528e2e6eca15803c03929437) passes exact bridge configuration through XVC in 94.77 s, IR 0x35, USER4 2.0, M25P128 JEDEC 0x202018, RDSR 0x00; four fresh read-only clients compare all 74240 sampled bytes (boot, sector/page boundary, filesystem, last flash byte) against both original backups. XVC reset passed, listener closed, fresh direct detect and settled healthy STAT 0x373c passed. No persistent mutation. [G7 integrated regression](https://github.com/sirchuckalot/panolab-direct/commit/29c2ca5ab77956ea642e1a2e3c404bbe7ea8568f) rebuilds byte-identical native executable 470c84167c0daf55606513a2a4c4109d60e18b1c1130f0413a052fd451607edd (56 TUs, 32 features); 38/38 CLI/TAP/XVC, 55/55 XPCU, 13 bridge simulation observations, bridge selection/parser, sanitizer flash geometry/stateful NOR, registry 9/9, snapshot 7/7, documentation 8/8 all pass. Exact D5 bridge/OPL3 artifact hashes unchanged; both originals and E4/F4 complete native flash acquisitions all match length and SHA-256. G6/G7 and Gate G preliminarily accepted (34/49 revisions, 7/10 gates); no redundant destructive test. Deferred intermittent CRC/JTAG-only recovery defect, separate cold cable initialization, unavailable other cables and unsupported diagnostics retained as limitations; Codex independent audit remains mandatory. No deployment or upstream contribution implied.


## OFL-H-R1/R2 — Canonical source reconciliation and operating documentation, 2026-12-07 UTC

[Source reconciliation](https://github.com/sirchuckalot/panolab-direct/commit/5ad1e6ba0ba989eee6027e6d6cbec90161776134) retires redundant preliminary board/part patch after verifying canonical board and device entries, automatic bridge selection, original import/provenance, license preservation and no hidden experimental source dependency. Vendor staging hash 028818c34f140d0498fdcf3abee7c8bc15ba5780552cc9a3ad24634f4eb8d7f0 matches qualified D5 inputs. [Operating documentation](https://github.com/sirchuckalot/panolab-direct/commit/4d6181f86b481ba42ce279507a1edc4c7a59b10e) consolidates capability/verification matrix, direct and temporary XVC operation, exact development build, flash scope and recovery limits, existing owner-local installation procedure and current stock-installed/development-candidate distinction. Registry 9/9, snapshot 7/7, documentation 8/8 pass. No production code change, new physical operation, installed-tool change or removal of unique private evidence. H1/H2 preliminarily complete (36/49 revisions, 7/10 gates); H3 independent Codex audit outstanding, H4/H5 require separately approved controlled owner-local unified image deployment and actual installed-tool verification. Existing temporary qualification guards and contribution licensing require review before wider operational migration or upstream contribution. No dependent gate acceptance or permission inferred. Legacy recovery remains preserved. The recurrent CRC/JTAG-only recovery defect remains owner-deferred, not fixed.

## OFL-H-R3 — Known-working Pano checkpoint and independent scope audit, 2026-12-07 UTC

Owner designates [the physically exercised, published baseline](https://github.com/sirchuckalot/panolab-direct/commit/fd18e2971ca7051c33f2fdd1b012e7c9ce7d6874) as the known-working Pano G2 Rev B recovery checkpoint before software scope reconciliation. Preserve this immutable revision and exact qualified native executable SHA-256 470c84167c0daf55606513a2a4c4109d60e18b1c1130f0413a052fd451607edd and D5 bridge SHA-256 24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41 (both rechecked); retain private evidence and original flash backups. This designation is not general cross-board qualification or final release acceptance. Codex independent read-only audit job deecdbec09a644b59b4c4b6d0415d182 returned COMPLETED, exit 0, no infrastructure blocker; ChatGPT independently confirmed scope findings and representative source differences. Against pristine import 70ec1d1abc3ba87b331f122833a86b5e2e01212c / upstream ea44bb1beab9057da40815ef34df3e5b05938e76, 20 of 136 selected upstream files differ. Shared NOR initialization, erase/protection semantics, XVC session behavior, Xilinx startup timing and JTAG error contracts extend beyond board support. Owner directs minimum additive Pano support and preservation of upstream defaults, with only indispensable, independently justified shared prerequisites; unrelated bug fixes excluded from board contribution. H3 review performed but corrective reconciliation and differential software regression remain open; H4/H5 and upstream submission held. Software changes only, no physical operations, deployment, cold-start changes or reopening deferred intermittent CRC/recovery investigation. The cause of that defect is not established by the audit. No new physical qualification implied.

## OFL-H-R3 corrective milestone 1 — Cable and JTAG scope reconciliation, 2026-12-07 UTC

[Published JTAG reconciliation](https://github.com/sirchuckalot/panolab-direct/commit/409aeb1dd58519a01ca673ac2f661a68d4d9ba4d) restores upstream return and flush conventions for unrelated backends while retaining required XPCU exact-count and XVC negative-result handling. Codex authored and tested the selected patch; ChatGPT reviewed and transferred it through the approved gateway, independently checked source and artifact identities, reviewed differential test evidence, and reran native regression 39/39, registry 9/9, snapshot 7/7 and documentation 8/8. Offline build 56 translation units/32 features; XPCU 38 direct, 7 mixed and 10 fault cases passed. Identical synthetic tests passed generic JTAG on pinned and candidate versions; pinned XVC and XPCU failed the expected negative-result and wire-count assertions, respectively, while candidate passed. Candidate executable SHA-256 12af3b823cb741d0d480ccc4f1a913c4aabd96ee964e15ffdfe4d5405dafd20a; known-working qualified executable and D5 bridge remain preserved and hash-verified. Codex verification job 5d1092612876456e81bea91374c0a949 PASS. This accepts software corrective milestone 1 only, not H3 completion or renewed physical qualification. Milestones 2–5 remain; no hardware, deployment, cold-start or deferred CRC investigation.

## OFL-H-R3 corrective milestone 2 — Native board/device integration, 2026-12-07 UTC

[Published board/device reconciliation](https://github.com/sirchuckalot/panolab-direct/commit/6a7f26706aa4c2d0f82abb1021de267a0abbd789) separates named Pano identity from bridge selection, scopes qualification/startup/STAT and preserves both campaign guards with one extent; restores legacy status/reset and retains necessary USER4/v2/exact-burst behavior. Codex verification job 403e79bf1d394f7687cd1d13e0628f96 PASS: offline build 56 translation units/32 features, 42/42 native including three exact-pin differential cases, 55 XPCU cases, bridge selection/guard/header checks, three default/opt-in RTL runs, ASan/UBSan NOR rehearsal, disabled-Xilinx compile probe, 24 registry/snapshot/docs tests. ChatGPT reviewed source and raw results, reverified artifact hashes and reverse patch, independently reran native differential and all 24 integrity/documentation tests. Pinned/candidate legacy STAT/reset/delayed INIT traces agreed; candidate exact 200-byte burst 1600 clocks versus pinned 1601, both 1608 on 201-byte partial burst. Exact-pin reference SHA-256 627106d80dc4d1ac5cc514fdf1642874d334852801e370daa7c70ceb98c0ea32; candidate 2098d73039bc1eea6a70248125b43c4075d47fca12be9a485c00fc78ee1332d7; qualified recovery binary and bridge unchanged. Software milestone 2 only accepted; milestones 3–5 and physical requalification remain open. No hardware, deployment, policy changes or deferred CRC investigation.

## OFL-H-R3 corrective milestone 3 — SPI NOR scope reconciliation, 2026-12-08 UTC

[Published SPI NOR reconciliation](https://github.com/sirchuckalot/panolab-direct/commit/0306c9fe93e9450f85da1691c873ce04b71663a6) restores pinned legacy flash initialization, operation, error and protection behavior while isolating necessary M25P128 geometry, bounded operations and readback safeguards. Codex verification job 9c32fad1f20644aca8979c208d9c80fd PASS after verified capacity restoration: offline native build 56 translation units/32 features, ASan/UBSan three harnesses including stateful NOR rehearsal, 533 byte-identical legacy trace lines (SHA-256 64233e2b2b256bc31568b6dfe467c2d21f1436a05e541004007e4d74498d179b), native 42/42, XPCU 55, bridge selection/guards/parser/header, three RTL runs with identical pinned/candidate default logs, registry 9/9, snapshot 7/7, documentation 8/8. ChatGPT independently verified corrected fixture, product patch, artifact identities and raw results; reran native 42/42 and all 24 integrity/documentation tests. Candidate executable SHA-256 166d5219252a1e72f74cb3f3f84cefcacd00fd43b7effd5da0120f1a74b8eef4; original qualified executable, bridge and M2/reference artifacts preserved. Software milestone 3 accepted; M4 XVC, M5 final regression and physical requalification remain open. No hardware, deployment, policy change or deferred CRC investigation.

## OFL-H-R3 corrective milestone 4 — XVC scope reconciliation, 2026-12-08 UTC

[Published XVC reconciliation](https://github.com/sirchuckalot/panolab-direct/commit/694811aa0470eabf6e5961f158a90ab07f932b65) restores pinned FTDI/GPIO session, binding, clock echo, filtering and lifecycle behavior; retains scoped XPCU loopback, bounded vectors, exclusive access, transparent client-controlled TAP sequences and terminal failure handling, plus demonstrated XVC client interoperability corrections. Codex authored the implementation, corrected the legacy session fixture, and created the final diagnostic patch before provider capacity exhaustion in job a08452f1d4604aa5ae7d32e051e60441 (provider retry estimate 5:37 PM, timezone unstated; missing final verdict secondary). ChatGPT independently reviewed and transferred that exact patch under the owner-authorized capacity fallback, refreshed and verified all 136 manifest entries, and ran the complete M4 software verification: exact-pin XVC protocol 5/5, offline native build 56 translation units/32 features, native 42/42 including terminal fault/listener closure, XPCU 55/55, registry 9/9, snapshot 7/7, documentation 8/8. Candidate executable SHA-256 88f1da7b26d5dc09319ac7f6df6e77172d0b8ab5e4b1505c229b48df7c3ef4df; source manifest SHA-256 8f9689b02ca8c08422703fef85dd0311d50d5ca634e462421c1a351c80412352. Original qualified and M3 binaries preserved. M4 technically verified and preliminarily accepted for progression to M5; independent Codex audit remains required when capacity returns. Windows terminal-fault shutdown remains unqualified. No physical operation, installation, deployment, policy change or deferred CRC investigation.

## OFL-H-R3 corrective milestone 5 — Complete software regression and reconciliation closure, 2026-12-08 UTC

Owner explicitly approved completing the final review without another Codex assignment or redundant self-audit of M4/M5: Codex authored the M4 product changes and final diagnostic patch; ChatGPT independently reviewed, integrated and verified them, and executed the established M5 regressions under the existing capacity fallback. This is a milestone-specific owner decision, not a general policy/launcher amendment or waiver of future independent review. [Reconciled source baseline](https://github.com/sirchuckalot/panolab-direct/commit/694811aa0470eabf6e5961f158a90ab07f932b65), [M4 evidence](https://github.com/sirchuckalot/panolab-direct/commit/8c890f3ab26606365e5867b3171337cd8327f413). Final M5 offline rebuild from canonical published source reproduced executable SHA-256 88f1da7b26d5dc09319ac7f6df6e77172d0b8ab5e4b1505c229b48df7c3ef4df (56 translation units, 32 feature definitions); all runtime libraries resolved within the established development environment, including cached native dependencies. Native CLI/JTAG 42/42, exact-pin XVC 5/5, XPCU 55/55, registry 9/9, snapshot 7/7, documentation 8/8, bridge selection/guards/parser/header, three RTL runs (13 pass markers each, pinned and candidate default logs identical, Pano opt-in separate), three ASan/UBSan NOR/geometry harnesses with no sanitizer findings and 533 identical legacy trace lines (SHA-256 64233e2b2b256bc31568b6dfe467c2d21f1436a05e541004007e4d74498d179b), current-source disabled-Xilinx main/server compile probes all passed. Final review checked exact upstream pin ea44bb1beab9057da40815ef34df3e5b05938e76: 136 selected source hashes valid, 117 byte-identical to upstream, 19 modified (+1070/-201 lines by unified-diff count; scope restoration, not a claim of fewer net added lines), original Apache-2.0 license unchanged. Earlier accepted M1–M3 evidence retained; no unreviewed admitted-source changes beyond the reviewed M4 diagnostic, refreshed metadata, evidence and rebuilt artifact. Qualified recovery executable and bridge and M3 binary hash-verified unchanged. M4 and M5 accepted for the authorized H3 software reconciliation objective with the additional Codex audit explicitly waived by owner; no remaining required software regression failure identified. Windows terminal-fault shutdown remains unqualified, Linux synthetic regression does not establish universal board/hardware compatibility, cached development dependency closure is not installed-tool qualification. H4/H5 controlled owner-local deployment and renewed physical qualification, subsequent Gate H closure and upstream contribution approval remain outside this authorization. No physical operation, installation, deployment, policy change, or deferred CRC investigation performed. Known-working checkpoint remains preserved.

## OFL-H-R3 reconciled candidate — bounded physical identification and XVC, 2026-12-08 UTC

Owner authorized connecting the newly reconciled development executable to the Pano G2. Bounded non-destructive identification/status campaign only, using [closed H3 baseline](https://github.com/sirchuckalot/panolab-direct/commit/51ba09dd4a436317ff347b0937050dc8f22b3cec), exact candidate SHA-256 88f1da7b26d5dc09319ac7f6df6e77172d0b8ab5e4b1505c229b48df7c3ef4df. Original recovery executable, bridge, compatible application and both private backups hash-verified before access. Generic scan-usb returned no listed probes and lsusb was unavailable; existing USB sysfs identity and forwarded node confirmed warm 03fd:0008. Direct native board-profile detection returned normalized IDCODE 0x0401d093, XC6SLX150, Spartan-6, IR6, one device, real clock 750000 Hz; direct STAT 0x373c with all required startup flags asserted and ID/CRC/DEC/SWWD errors clear. Temporary loopback-only native XPCU XVC server accepted two sequential fresh native clients, each exited zero (detect then STAT), 8192-bit advertised vectors, identical identity/status. Normal server newline shutdown exit zero and listener closure verified; fresh direct STAT again 0x373c. Private logs retained under build/pano-openfpgaloader/h3-reconciled-physical-*.log. No FPGA bitstream load, flash read/erase/write, reset command, installation, public listener or new vendor implementation performed. This is renewed bounded physical identification/status and XVC interoperability evidence for the development candidate, not complete H4/H5 or proof of resolution of the deferred intermittent CRC issue. No additional Codex assignment.

## OFL-H-R3 reconciled candidate — physical SPI bridge and complete readback, 2026-12-08 UTC

Owner expressly authorized volatile native SPI bridge loading, physical flash identification, full read-only acquisition and normal boot restoration using the reconciled executable. Starting published baseline [7125be83](https://github.com/sirchuckalot/panolab-direct/commit/7125be83b3d588e8d3dd72e0ed7544e39f03f647); candidate SHA-256 88f1da7b26d5dc09319ac7f6df6e77172d0b8ab5e4b1505c229b48df7c3ef4df. Reconstructed bridge staging from current authoritative sources via build-native.sh stage-bridge: exact original qualified digest 028818c34f140d0498fdcf3abee7c8bc15ba5780552cc9a3ad24634f4eb8d7f0, matching both D5 licensed builds. Existing native board-named gzip byte-identical to original qualified ISE export, SHA-256 24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41; decompressed SHA-256 526eb75aae7a9db88affc7dae296572f3a82aa8aead1f293c98bc796c9d10460. No new vendor build needed. Verified original recovery backups and compatible application, warm cable 03fd:0008, no active managed engineering job, no old programmer executable or USB device owner visible in dev process namespace. Fresh direct candidate invocations only, no XVC server used for flash acquisition. Preflight STAT 0x373c; volatile bridge load at 750 kHz passed IR 0x35, INIT/DONE=1, USER4 v2.00, JEDEC 0x202018 M25P128 64 x 256 KiB, RDSR 0x00. Sixteen sequential 1 MiB read-only chunks using skip-load-bridge/skip-reset, each checked for exact bridge/JEDEC identity and compared with both original backups. Initial log assertion incorrectly expected RDSR in dump output; first completed chunk independently verified without repeating it; RDSR was established during identification. Full 16,777,216-byte image, all 64 sectors and every byte match both original backups, SHA-256 1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4. Normal boot reset passed INIT/DONE/IR check; fresh detection identified LX150, initial STAT 0x2000 (DONE only), subsequent settled STAT 0x373c with all startup flags asserted and ID/CRC/DEC/SWWD errors clear. Postflight verified no programming process or USB node owner visible in dev namespace; backups unchanged. Host processes outside the authorized container namespace were not inventoried. Private acquisition and logs retained in build/pano-openfpgaloader/h3-reconciled-flash-readback and h3-reconciled-flash-*.log; no private contents published. No flash mutation, new persistent programming campaign, tool installation, deployment, additional Codex assignment or investigation of deferred intermittent CRC issue. This establishes renewed physical bridge/readback/boot evidence for the exact development candidate; not complete H4/H5 or independent qualification of all supported hardware.

## Platform branch and gateway admission — 2026-12-09 UTC

[Owner-authorized platform admission](https://github.com/sirchuckalot/panolab-direct/commit/947bc41a0982e2f44703466d9137ef7e351a25eb) directly inherits the published reconciled OFL baseline `80bc77fd6265f55f395c9fa623899714e3522334`. Owner-local preflight, development and ISE idle checks, exact local/remote initial branch creation, 11/11 gateway regression tests, clean source publication, scoped rootless repo-git replacement, installed gateway/source checksum equality, authenticated platform dry-run push and unchanged other five service IDs passed. Independent authenticated MCP readback confirmed platform active, writable and clean with matching local/live remote revision; PMC, PRP, OFL and development published heads unchanged, main protected. Platform-specific capacity fallback recorded; independent review remains required. No FPGA operation or modern-image deployment. Nine historical stopped development rollback containers retained pending scoped retirement. H-R4 is the next objective; no H-R4/H-R5 acceptance implied.

## Platform OFL-H-R4 integration and H-R5 nonphysical deployment verification — 2026-12-09 UTC

[Published integration source](https://github.com/sirchuckalot/panolab-direct/commit/c10daceb642986c5234172647b12edf2df979dfa). Owner-local BuildKit build of the unified image from the canonical 136-file reconciled snapshot (manifest SHA-256 `8f9689b02ca8c08422703fef85dd0311d50d5ca634e462421c1a351c80412352`), exact nine archive dependency lock and qualified Pano bridge succeeded; native build layer executed, base/LiteX layers cached. Standalone immutable offline verification and guarded dev-only replacement passed, preserving the five other service IDs. Active image `sha256:7f58711af427ec284f7d575f5ea196281bf2eb12a70fe6f5652ae15c71ba9c02`; installed executable SHA-256 `3119e2208f02baf7228b1aba9d45d0dee5d0a9f95aa7cfa9d1ee268bb049f7de`, qualified development reference `88f1da7b26d5dc09319ac7f6df6e77172d0b8ab5e4b1505c229b48df7c3ef4df` preserved. Exact byte identity not claimed: installed build uses system dependencies and no workspace RPATH; GCC 13.3.0/CMake 3.28.3. Installed bridge SHA-256 `24600d273c7615285608fea196368e82ea7baebbdd4b420b7bebdfaeb1f16c41` verified alongside all 118 runtime assets. Independent live MCP verification confirmed clean published branch, protected mounts, normal tools, Migen/LiteX imports, 42/42 installed native synthetic tests, 13/13 bridge simulation markers, recipe 13/13, registry 9/9, snapshot 7/7, documentation 8/8 and mount 19/19. Initial direct invocation of mount test module ran no tests; corrected to unittest discovery and verified actual 19 results. All 68 managed Codex jobs terminal; authentication passed but capacity restoration remains unverified. USB sysfs warm cable 03fd:0008 and forwarded node/firmware access verified passively, no JTAG transaction. Existing generic counter fixture staging `b800ec7bf2bf7fa7de5c71026e51017da6f2c58418975f9ebc183efb442cbdb6`, licensed ISE job `1796786513041843949` succeeded exit 0, six stage logs and actual artifact metadata retrieved; 4220305-byte bitstream SHA-256 `48bfd00f4b002e8a31ca75ca84fc041a956200c3fefc5c12ff463ba762204013`, NCD/PCF/TWR/BIT identities returned. Unconstrained fixture, never deploy. Both original 16 MiB backups, historical bridge, known application and original recovery executable rehashed unchanged. No physical operation, no persistent mutation, no independent uncached image reproduction yet; installed physical acceptance, applicable restart recovery, independent review, H-R6 and exact retirement of ten stopped managed dev rollbacks remain open. Preserve the live image and all required recovery material. Next action: owner-local independent build verification and specific installed-loader physical qualification authorization; do not proceed to device deployment or retire rollback resources before applicable acceptance.

## Platform OFL-H-R4 independent executable reproduction — 2026-12-09 UTC

Owner-local full `--no-cache` BuildKit rebuild from published [integration source](https://github.com/sirchuckalot/panolab-direct/commit/c10daceb642986c5234172647b12edf2df979dfa) completed all recipe stages, including fresh package installation, pinned LiteX bootstrap, 136-file snapshot verification, nine dependency archive checksum checks, 56 translation units/32 feature definitions, 117 upstream runtime assets, qualified bridge verification and 42/42 synthetic native tests. Rebuilt executable SHA-256 exactly matched installed `3119e2208f02baf7228b1aba9d45d0dee5d0a9f95aa7cfa9d1ee268bb049f7de`; offline probe passed. Temporary reproduction image `sha256:c0bae3d65d7709e190ddd29eb4a8940b7c83ca118ef00ece7fd982f410c8c893` removed by owner-local command. Independent live MCP readback verified installed executable and qualified bridge identities, both original flash backup hashes, preserved reference binary and known-compatible application, six running services, clean synchronized platform and 68 terminal managed jobs. This closes the executable reproducibility check for the tested inputs, not entire-image bit reproducibility, future APT snapshot stability, or independent Codex review. Installed physical equivalence and H-R5 restart recovery remain open; obtain specific physical-operation approval before JTAG, temporary SRAM/bridge loads, read-only SPI and loopback XVC verification, and normal boot restoration. No persistent writes authorized or performed. Ten stopped rollback containers retained pending applicable acceptance and scoped retirement.

## Platform installed-loader physical qualification finding — 2026-12-09 UTC

Owner identified the actual harness-equipped Rev B development unit by its photographed factory labels and confirmed that prior flash contents overwrote its identity. A private, ignored device configuration now retains the verified label MAC/serial, existing PRP allocator outputs, owner-selected isolated-LAN policy, label-derived stock register fields with unknown bits explicitly distinguished, and deployment readiness false. No per-unit values or raw data are published. Historical stock reference identity belongs to a different unit; its factory records are not transferable. The present backup's historical factory-sector address range contains extensive non-erased data, not the documented stock identity record structure; the photograph cannot recover unrelated factory records or prove a complete original sector payload. Actual installed loader detected XC6SLX150 normalized IDCODE 0x0401d093, IR6 at 750 kHz, settled STAT 0x373c; known compatible application volatile load and independent STAT passed. Automatic installed-path bridge selection, USER4 2.00, JEDEC 0x202018, 64 sectors, RDSR 0x00 passed. First live 4 MiB acquisition had one differing bit relative to both preserved backups; two deliberately targeted overlapping 8 KiB reads with different starting addresses independently matched both preserved ranges. This suggests a transient read discrepancy but does not qualify full readback or isolate its cause. Original failed acquisition and diagnostics retained privately. Authorized normal boot restoration succeeded, immediate STAT 0x2000 followed by healthy settled 0x373c. No persistent erase/program operation. H-R5 remains open: resolve read integrity, full acquisition, applicable XVC and restart verification; independent review and H-R6 remain open. Exact private device-specific build inputs now known, but existing PRP build entry points are synthetic fixtures and do not establish a production slot map or real-device candidate. No deployable slot images built or factory sector fabricated; physical deployment remains blocked pending prerequisite closure. No unrelated branch or Docker resource changes.

## Platform device-specific recovery acquisition — 2026-12-09 UTC

Owner directed a fresh as-found backup of the photographed harness-equipped development unit, with MAC and serial in private backup filenames rather than relying on unlabeled historical acquisitions. Initial temporary SPI bridge configuration failed with INIT=1/DONE=0 before any flash read; failure logs preserved. Following owner-confirmed power cycle, normal settled STAT 0x373c, installed loader identity, automatic qualified bridge selection, USER4 2.00, JEDEC 0x202018 and RDSR 0x00 verified. Two independent full 16 MiB acquisitions covered every address with different chunk boundaries (4+4+4+4 MiB and 2+4+4+4+2 MiB). Both matched byte-for-byte, SHA-256 `1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4`, including the earlier transient discrepancy address. Both historical unlabeled files also match the new content exactly; historical identity provenance remains unverified. New device-specific immutable-permission images, acquisition manifest, chunk hashes and logs are retained in owner-private ignored storage, and the private device configuration now identifies this manifest as its recovery baseline. Settled normal boot restored (STAT 0x373c); no persistent erase/program commands. These are as-found backups, not original factory images or proof of successful future restoration. Separate-media preservation, factory record reconstruction, physical slot map, remaining installed-toolchain qualification and independent review remain open. No device-specific identifiers or raw flash contents published.

## Platform production source consolidation — 2026-12-10 UTC

Three coherent product milestones and a reusable diagnostic dependency import, owner-approved on platform only:

* [Native openFPGALoader physical-range correction](https://github.com/sirchuckalot/panolab-direct/commit/9562e8d0ce09cc38d6dc755367d89d9862ebb906): remove the laboratory fixed-sector limit, retain 16 MiB geometry and per-operation erase/program bounds, verify offline range/opcode predicates. See the [native operating baseline](../boards/pano_g2_rev_b/spi_bridge/README.md). Expanded-range native integration, installed executable replacement and physical qualification remain open; no identity write is implied.
* [Production PMC GMII phase correction](https://github.com/sirchuckalot/panolab-direct/commit/17882a93e1243b88a00f515e8baa389a29fe6b49): retain native PHY with forwarded GTX DDR input swap, restore normal non-instrumented PRP build paths and private device-input validation. Owner accepted the physical SRAM diagnostic image's management baseline after DHCP, ARP, native host access, repeated/randomized reads and rejection/recovery checks; see the [BSP physical evidence](../boards/pano_g2_rev_b/README.md#production-gmii-forwarded-clock-phase-correction-2026-12-10). Fresh 52/52 PMC simulations and clean Slot 0/1/2 source builds passed (Slot 2 used retained BIOS artifacts verified against recorded hashes); all three generated designs were inspected for the GTX ODDR2 polarity and absence of LiteScope/JTAG diagnostic primitives. These are source-only fixtures, not deployable images. Clean routed artifact timing, physical verification, persistent deployment and ICAP remain open.
* [ISE artifact retrieval and platform loader integration](https://github.com/sirchuckalot/panolab-direct/commit/fc565f090b0cbf94dd5d8eef31b8ec540f1b8d54): 87/87 control regression tests passed, live ordinary export of the retained implementation bitstream confirmed exact size/hash and mode 0600; see the [toolchain contract](TOOLCHAIN_MCP_CONTRACT.md#ordinary-implementation-bitstream-export). The normal bounded transfer avoids manual artifact copies and does not authorize programming. Independent Codex audit remains pending.

* [Optional LiteScope diagnostic tooling](https://github.com/sirchuckalot/panolab-direct/commit/76cd625e46fda91157b38ae0760191539145e93b): retain the pinned upstream snapshot, registry, license and reusable operations guidance. Source integrity, generic analyzer construction, host driver import and production dependency isolation passed. No task-specific analyzer, permanent debug transport or production manifest change.

Owner-directed GitHub-first publication reconstructs the finalized source from preserved laptop commits `32b0cd630c555e0c55aa7430b6e1ba9eeb827166` and `257bbe01816c25ae944c3da2298faa298d591100` plus the optional dependency import. All selected source blobs were checked against the laptop; publication uses new commit identities, so laptop history reconciliation remains outstanding. Preserve the existing laptop commits and evidence; no force push, reset or destructive cleanup.

No one-off diagnostic integration source, build outputs, private identity, or flash contents belong to the publication. No physical programming or new licensed routing was performed in this source-consolidation milestone.

## Platform real-device ICAP source checkpoint — 2026-12-11

Preserve the previously exercised board-level ICAP naming and real-device PRP source generation separately from the agent reset. Current BSP and qualification source SHA-256 values match both corresponding entries in retained Slot 0 and Slot 1 name-check and Slot 2 source-generation evidence. Python syntax checks passed on both files. The source generator remains explicitly source-only and does not admit flash programming. Retained owner-private deployment evidence records exact full 16 MiB flash readback, verified protected extents, cold boot into Slot 0 and all six directed management ICAP transitions passing. An earlier readback discrepancy is documented; no rewrite was needed for confirmation. Those records are historical physical observations, not a fresh deployment or a newly established complete source-to-routed-bitstream audit. Full application qualification, physical display, native serial loading reliability, two failing RAM banks and independent review remain outstanding. No new physical action taken during reconciliation. The local merge 83401a302e330068f096fffa2c08f1d1c58984b7 preserves both earlier histories with a committed tree identical to published 20a9d70; all 17 optional LiteScope files matched byte for byte. No private device identity, configuration inputs or flash contents are included.

## Agent reset — Milestone A (2026-12-11)

ChatGPT implemented the owner-authorized initial reset on `platform` without a live Codex model assignment. [Compact policy correction](https://github.com/sirchuckalot/panolab-direct/commit/20a9d70eca97146dc49ff7287cc1cd3dab29d51f) published and exact working/published policy contents verified (55 lines, 8,403 bytes). Installed Codex CLI 0.171.0 supports JSON events, final-message output and explicit resume. Its local `debug prompt-input` diagnostic observed one canonical policy and one global shim before removal; after exact runtime shim removal, one canonical policy, zero shim and one test prompt were observed with masked Git metadata. The locally verified candidate passes task-only input to the CLI, uses native JSONL events and native final-message files, reports session/turn/usage, accepts optional additional prerequisite manifests and explicit session resume, and no longer creates log-tail snapshots or injects custom verdict requirements. Existing broker serial admission, detached execution, private job records and explicit input-integrity checks remain. Agent documentation consolidated into existing owners; two obsolete agent documents retired in the working tree. Local deterministic verification: 23 launcher, 7 snapshot/documentation, 5 broker/maintenance tests passed. Existing physical device, installed FPGA configurations, credentials and licensed worker untouched. Two old supervision tasks paused to prevent competing objectives. This is local implementation and offline qualification, not full Milestone A acceptance. No live native session persistence, usage savings or independent Codex review claimed. The read-only mounted old shim remains; the corrected startup recipe has not been deployed. Owner-local reconciliation merged the original laptop and published histories at 83401a3, preserving both histories and the complete published evidence. The previously unpublished product source was separated from the agent reset; final publication and live native qualification remain pending. No history rewrite, destructive cleanup, or security bypass.

### A-R9 live native execution and independent review

Owner authorized A-R9 after initial reset publication at `10652d7e3979f957254cc901466ccc73d5bf7f28`. Native read-only account rate-limit query (no model turn or reset-credit consumption) reported 0% five-hour and 77% weekly usage before admission; after the review, 2% and 77% respectively. The single independent read-only review job `ba137d51865b46148d6fa53d0f3e309e` completed with exit 0, native completed turn, zero event parse errors and native session `01a2674b-df63-7ce1-94b3-6104ec010624`. Its 935-byte task-only prompt was byte-identical to the managed stdin snapshot; the canonical policy SHA-256 was `af60786df7940fefd03c6a45102082668f15280d1bc3ebcd8a75b94dc67a2fd9`. Codex reported the inherited project policy in its initial context and independently passed the 23-test launcher regression. Native rollout retained between invocations. Native usage: 469387 input, 437760 cached input, 1782 output, 95 reasoning output tokens. The historical usage measurements are not necessarily directly comparable; no overall token or allowance reduction is claimed.

Codex found two bounded result-integrity issues: zero-exit jobs could return success with unverified native completion evidence, and missing/invalid/mismatched native session identity was not rejected. One related correction job `5e36de105a3944ca82a2e7ae8ba72f7f` resumed the exact original native session, completed with exit 0, matching returned session ID, completed native turn and zero parse errors. Its task-only 779-byte stdin snapshot matched exactly. Native usage: 717304 input, 681600 cached input, 3874 output, 189 reasoning output tokens. Only launcher and launcher regression source changed. Zero-exit jobs with invalid native completion/session evidence now retain the process state but report an explicit infrastructure evidence blocker and nonzero status/result; engineering acceptance remains separate. Six targeted synthetic cases added. ChatGPT reviewed the actual implementation and independently verified 29 launcher, 7 source/documentation and 5 broker/maintenance tests (41/41). No new independent Codex session, additional AI agents, physical actions, infrastructure replacement or credential changes. Same-container native session continuity demonstrated; persistence through container replacement/reboot is not established and is not assumed. The active runtime has no global shim, but the owner-local read-only mount still contains the obsolete shim; remove only that exact file through owner-local maintenance. Corrected startup recipe already published; no reason to replace the current development container solely to remove an inactive copy operation when the source file is removed. Final mount verification remains pending.

### Milestone A acceptance — 2026-12-11

Owner-local cleanup removed the exact verified obsolete global project-policy shim from the actual rootless development container's configuration mount. ChatGPT independently confirmed that both mounted and runtime AGENTS.md shims are absent; canonical policy SHA-256 unchanged, runtime authentication and installation identity files present, the qualified native session retained, and no running managed job records. The published startup recipe omits the shim. No container replacement, restart, credential change or physical action was necessary. Milestone A accepted against the owner-directed reset directive: native discovery, task-only delivery, sequential broker admission, native results and usage, same-container session resumption, independent review and corrective implementation, 41/41 local regression checks, documentation consolidation and synchronized source publication demonstrated. Cross-restart session retention, overall token-efficiency improvement and deployment of the corrected startup recipe itself remain unverified; the retired shim cannot be recopied by the current recipe because its source has been removed. Broader deployment and host authentication changes belong to Milestone B. Preserve the existing physical FPGA state; no additional Codex assignment is needed for Milestone A.

## Milestone B — Gate B-A: architecture and migration baseline (2026-12-11)

Owner accepted the eight-gate, nineteen-revision joint execution plan; canonical subdivisions are in the existing [architecture specification](../specs/PANOLAB_DIRECT_ZERO_TRUST_NATIVE_MCP_ARCHITECTURE_V1_0_FINAL_DRAFT.txt), section 21. Baseline `d61f7e7cbbb5fb6f59575db66f571ef4a2071b1e`, clean platform checkout and exact GitHub match. Codex planning job `c0e1efbc30504fb0b9a499baf403ad74` and resumed baseline analysis `add1d8c3dc0d4029bbff2ca052cfe493` completed with native completed turns, exit 0 and no parse errors, one session `01a26757-fa69-7ff2-9347-875f2740ae6f`. No competing managed job at admission. ChatGPT reconciled their source findings with owner-local trusted rootless Docker 29.1.3 inventory and live MCP observations. Exact deployed identities (image IDs are SHA-256, not asserted to be source commits):

| Component | Container ID | Image ID |
|---|---|---|
| Tunnel | `06225a84825d74add26d7eaad576239e8ab0435cc5c71c7baa5e477fe7da0c0c` | `983df88cd56d49ae3863ae52b751d106c95aba8a03783c87ac2304b4e0cd154a` |
| Manager | `a38b95352be20ff818bd07cafca142ac7fceaa1ce7db42132412abeea4cad341` | `d453fdef34d9efa208383413d39db069e357e60230b7eccd1fdc45adcd76cde2` |
| Broker | `579628d357975b0a3618a373a21e42844661ed60603c5a930c607f292cc28c86` | `301bb603e76aded50965cc76a00c5523940f83b8cb66142f948b4edeacf8c6ba` |
| Git gateway | `bd650b93b4faac8ffc260cfc047cf7ea9ecb80fe1a64c24e72c15a508664964e` | `89094557a961ff6a339ab9b66c1f8fdaadd38c04f4c966e2b247ddd7801eb8d3` |
| Modern dev | `45301b8b882a19b6ad5cb737ba7a84a36819d8e0ea05ced4f594fa4895115069` | `7f58711af427ec284f7d575f5ea196281bf2eb12a70fe6f5652ae15c71ba9c02` |
| ISE worker | `3ea751f1ade171fcf81dee1999290b050856ef5216502cd01e3a0860ae9ef1b8` | `35c25fe8d956756b2d8144f7d1a227db6a17b325276753faf7471cf7dfebe21b` |

All six running, root filesystem RO, nonprivileged, no published ports, restart unless-stopped. Processes respectively tunnel-client, panolab-manager, python3, python3, sleep, panolab-ise-mcp. Tunnel v0.0.21 source label `714f2d67844b660af25754f1d19b0360b346b13b`; remaining image revision labels absent. Manager/worker image IDs match the earlier d1 activation evidence at 31e8b9c; modern image matches the December 9 unified deployment at c10dace (recipe modern-unified-dev-20261209-native-ofl). Broker/Git image identities recorded without claiming exact build source provenance. Ten stopped dev rollback containers inventoried; no deletion or assertion of absence of unique data before H.

| Observed network | ID | Members among active services |
|---|---|---|
| external_lab-backend (noninternal bridge) | `1c59607ffa7680ed491a92738601187437b02ac1647408faec305c06459dfdd3` | Tunnel, Manager, Git |
| panolab-direct-ise14-license-internal (internal bridge) | `7dac8f69d06b4721ea06da60e793c5aab12d2ed200b58da0995ee4b40e0f1128` | Manager, ISE |
| bridge (noninternal) | `101dcf2b9752b74afe2497234df5a1efcc1734dc5c504904e88ca06bc3376724` | Dev |
| none (null) | `155d8b8fd4f75fc91cc6f108be21d9dac93058b1b0a557fbf40e02db4d57c4ae` | Broker |

All listed networks IPv6 disabled. Observed mount roles: tunnel read-only API key and ingress bearer; Manager read-only ingress/worker bearers, build and Git RPC, writable broker RPC volume; broker writable rootless Docker socket, RPC and vendor staging destination, read-only source staging; Git writable canonical source/RPC and read-only push credential mount; dev writable canonical tree, read-only credential, protected dependency/rescue/research and USB/firmware mounts; ISE read-only installation/license/project/worker bearer, writable results. Current source defines tunnel to Manager :8767, Manager to broker/Git private sockets and native ISE :8765, legacy staging/exec through broker; optional setup/maintenance profiles not running. Current Git and native worker overlays evidenced by mounts and operational MCP. Dev Git mask is established in the existing recipe and prior live evidence, not re-proven by Docker Mounts listing (tmpfs). Neither network membership nor RO mounts prove security. The credential exposures and broker Docker authority are explicit migration deficiencies, not accepted final boundaries.

Live ISE toolchain_info reported ISE 14.7 and retained validated entitlement job `1796946891042424311`; diagnostics report admitted-project inputs readable and results writable. No new build or physical operation. Actual MAC-to-entitlement and host-only license boundary remain B-B-R4 proofs. Recovery reference: existing installer/overlays at admitted baseline, prior installation evidence and [owner-local recovery procedure](GETTING_STARTED.md#owner-local-storage-recovery); exact runtime IDs above; keep owner-private configuration, license/installation, project inputs and retained results, no relocation or secret disclosure. At cutover quiesce, capture actual pre-cutover identities and necessary owner-held recovery metadata, use existing recipes and owner-local recovery (ingress stop disconnects MCP). No parallel checkout, no general administrative remote path, no global prune.

Target flow matrix: external tunnel to local Manager only; Manager to fixed native dev/ISE MCP endpoints; dev to approved Codex and repository-scoped standard Git; verified vendor input closure and retained results only. Deny extra ingress, arbitrary proxying, direct dev-to-ISE and undeclared lateral/reverse traffic, general egress, protected-path/ref writes, secret extraction, Docker/host execution and changes to host-established controls. See sections 10–13 and Gate B for proof requirements. Rootless enforcement, client authentication, GitHub rules, exact vendor licensing and native caller isolation not yet qualified. No source implementation, hardware, credentials or deployed topology changed. Gate B-A baseline and approved sequence accepted; B-B begins with actual supported authentication feasibility, no dependent migration until Gate B passes.


### B-B-R1 native tunnel candidate and owner-local proof (incomplete gate)

Owner authorized the official OpenAI tunnel runtime on the trusted host, with three permanent engineering containers unchanged, standard installation convergence for migrated and fresh hosts, and no TPM/custom secret-store requirement. Pinned v0.0.21 Linux archive SHA-256 `fa53182b766aeaceb652d86aee291c48daf7b90b5d73586dba370f4c1801325e`; runtime binary SHA-256 `d82fa113e4bc7ab896ff143120b725e588c2f244935e6d315ccea4ee90c03647`. Use upstream systemd pattern and file-reference auth with native LoadCredential. Candidate unit SHA-256 `9775b55eb3fc4f00af776dd359c8a3993bae499727bb08a4014f3ada5081dae2`. Fixed host socket path under /var/lib/panolab-mcp/ingress; container /run/panolab-mcp/manager.sock. Root-owned ACL parent remains outside the container mount. The first owner-local proof under /run failed because the rootless daemon could not see the bind source. Owner repeated under /var/lib and reported PASS: actual Manager MCP initialization/list/read-only workspace call, unrelated mapped-user and sibling-image isolation, SIGTERM and SIGKILL recovery. Extended owner-local test reported PASS for actual tunnel account MCP access and unrelated host/mapped-user denial. Owner reported matching archive, runtime, unit, probe and proof-binary digests; existing registration and runtime key copied to root-owned protected files, direct persistent credential read denied to tunnel and nobody accounts, systemd-analyze verify passed, native unit installed inactive and disabled. Old credential sources retained; no registration or license change.

Implementation/correction jobs `67f4cfb234bc4da79d362f36abe0d543` and `d22bd8d801354e598b1999c40f6aa17c` completed, native session `01a26766-fa66-7052-9675-49a9c2060373`. Static proof binary SHA-256 `15bfbc0321864365835c778274996ca965485d15d867b7b1eba8721d35aad0b9`. Staging job `65add0523bf143d895c26f442885882d` completed with exit 0, native completed turn, zero parse errors, session `01a267c3-a042-7a22-9480-b566e2d6a996`. Opt-in existing installer actions build/identify and read-only check an isolated Manager Compose candidate; default legacy installation unchanged. ChatGPT independently reran 47 Manager cases, 3 installer cases (actual Compose v2.40.3 rendering with synthetic fixture inputs, including negative admissions) and 9 audit cases: 59 passed, zero failures/skips. Bash syntax passed. No real image build or live host deployment from the agents. Moving base tags require resolved digests for exact repeat builds. Candidate intentionally has no network, no secrets, no production workspace, and no broker/Git/ISE access; it cannot substitute for the production Manager. Same registration proof requires exclusive polling and quiesced unrelated traffic; restore exact legacy poller after temporary proof. Host ACL metadata must be verified explicitly, not inferred solely from mode bits. Full native authenticated round trip, network controls, Codex/Git/ISE and credential lifecycle proofs remain open. Gate B-B is not accepted; no permanent cutover, retirement or publication.

Owner-local follow-up: persistent /var/lib ACL checks and actual candidate build/preflight passed. Candidate image `sha256:98bffcc14291d218a2eb1184ea84a410cfb0dd25fd5154201d7648b84dd923fa`; Dockerfile Go tests ran successfully. Built image started with network none and returned real MCP initialize (2025-06-18) under the actual tunnel service account at the permanent Unix socket. Original remote workspace call remained functional. Full base-image digests were not retained in the pasted terminal output. Host inventory reported systemd 255.4-1ubuntu8.19, cgroup2fs, nft/iptables/bpftool available, RootlessKit/slirp4netns; transient systemd loopback allow and deny both passed. This proves IP filtering capability, not exact provider destination or per-container egress policy. Codex review `aa63ec0c6dd841f1ada69ef68f7fc559` and endpoint refinement `abb875d3518d4d339bf11ba03111a136` completed native turns with zero parse errors. Pinned OpenAI client explicit global residency retains the fixed global API origin and rejects control-plane redirects; independently reran 4 installer and 9 audit tests successfully (60 including earlier 47 Manager cases). Owner installed revised inactive unit SHA-256 `0dc601fe67eca5ba49e2133a1553d9f2c5109cae7941a718bf27ce3a3eb6dbb8`, reported checksum and systemd verification PASS. Original credentials and active tunnel preserved. Native application endpoint selection does not replace host-enforced destination isolation; final policy and authenticated proof remain open. No gate acceptance or publication.

Authenticated native round-trip and rollback: owner stopped the recorded legacy tunnel and started the installed native service under a bounded local rollback timer; ChatGPT's actual external MCP workspace_list returned the isolated candidate's empty entries list rather than the production workspace. Owner invoked rollback and canceled the timer. ChatGPT independently confirmed the original tunnel running and the production workspace restored (76 entries, including retained qualification evidence). Native runtime authentication, existing registration reuse, actual external call and legacy recovery demonstrated. No independent host hostname enforcement, credential revocation/renewal, restart persistence, or final three-container acceptance claimed. Temporary isolated Manager remains for owner-local cleanup. No legacy retirement or publication.

Codex native harness/executor boundary review (B-B-R1): job `53a808d1cae74a338fd2084883e2d292` completed native turn, exit 0, zero event parse errors, session `01a26801-51ab-7bc0-9dd8-2a339c76283a`. Offline dummy-home test of pinned 0.171.0 native stdio executor demonstrated remote file/process operations in the test executor, /repo working directory, local command/exec, process/spawn and fs/readFile rejection before and after executor disconnect. The test also returned a harness-side project config marker through config/read despite include_local=false. Source review identifies harness-side hooks and local config discovery; stock app-server must not be exposed to dev. No actual host/provider test, no real credentials, no source or deployment modifications by Codex. Section 8 currently requires Codex in dev; host authenticated harness with container executor requires explicit owner architecture decision and a restricted trusted launch path, not merely a configuration toggle. No general host RPC, local tools or executable hooks permitted. Full host boundary proof remains open.

Orchestration continuity review: job `bb7f5aede35d451b971311e6a6926b52` completed 2026-12-12 02:50:05 UTC (39.6 s elapsed), native session `01a26827-c3d6-7960-befe-0010ec7e0c82`, exit 0, completed native turn, zero parse errors. ChatGPT collected and independently read the final report within the same active user turn, without owner prompting. A-R9 and B both use the same detached native CLI supervisor; A was predominantly ChatGPT-led, B includes more multi-minute delegated jobs. The launcher does not wake a terminated ChatGPT turn; existing broker admits status/result/tail while a job runs, with no caller-facing wait. Actual prior turn telemetry is unavailable, so a platform timeout or mode change cannot be established. User observed repeated premature returns during B, inconsistent with AGENTS.md continuity policy. Existing active-turn status retrieval and independent review are preferred; no app-server migration, new scheduler, or redundant execution framework justified by this observation. Event-triggered continuation is not qualified: current event-source discovery action returned unavailable; prior wake canary not established. Preserve existing runtime and distinguish a genuine owner-only decision from an in-flight job or recoverable engineering issue. No runtime changes or publication.

Final native Codex authentication option assessment (B-B-R1): owner authorized continued execution with native components and preservation of working CLI/MCP behavior, not unilateral security-boundary changes. Job `2403af1c9bd84eb4804035d409498df1` completed in 80.36 s (2026-12-12 03:03:52–03:05:12 UTC), native session `01a26834-fb73-7542-a3ce-c8d7769c7bc9`, exit 0, native completed turn, zero parse errors. ChatGPT retrieved and reviewed it in the same active user turn, with no owner wake-up. Independent source inspection confirmed pinned provider bearer construction, external command returning and caching the bearer, externally managed ChatGPT access-token protocol handing bearer to Codex, and native executor config including local-environment selection. Agent identity code also uses private signing material locally and ChatGPT bootstrap can fall back to bearer; not a host-only alternative for the complete in-container CLI. Current upstream authentication, gateway and federation documentation supports the distinction: token delivery, keyring, short-lived assertion/token, or credential helper does not establish host-only confidentiality; ChatGPT-sign-in gateway forwards the client's ChatGPT credential. No supported complete in-container CLI with existing login and no accessible provider credentials established. Native host harness plus dev executor remains a candidate, requires owner architecture approval and actual managed entry-point confinement proof; accepting a readable limited bearer would change the explicit security requirement. No such exception authorized or implemented. In parallel read-only checks: actual legacy ISE 14.7 toolchain_info reported license validated job 1796946891042424311 and eight profiles, diagnostics all true; not entitlement/MAC or host boundary acceptance. Existing Git gateway reports platform local/remote exact 91113e8c7f39616f4416e480b29bf88835725def; main local differs from remote, no unrelated sync attempted. Standard SSH agent candidate still requires effective GitHub rules and actual identity qualification; public repository push-rule availability and protected path authority remain to be resolved. No physical action, credential read, host change, new service, or Git publication. B-B remains open; dependent migration not authorized until proof.

Owner-directed Codex containment decision (B-B-R1), 2026-12-12 UTC: owner explicitly rejected any Codex process, harness, executor split or authentication outside the development container and accepted the existing native Codex provider login exposure as the sole bounded exception to private-credential isolation. Job `743ab81b30ba42f2bcf9025f534fba26` completed in 135.17 seconds (03:18:41–03:20:56 UTC), exit 0, native completed turn, zero parse errors, session `01a26842-8aa6-70c1-a1cd-46c95f4c5c10`; ChatGPT retrieved and independently reviewed in the same active turn. Canonical specification and existing ARCHITECTURE/GETTING_STARTED reconcile this explicit owner decision; AGENTS.md and working launcher untouched. Independent actual dev metadata checks: UID/GID 0:0, /codex-auth read-only, /tmp/panolab-codex writable, auth.json/config.toml both mode 0600 UID0 in both locations, installation_id 0644; no credential contents read. Existing dev can read the login, and credential replay, stale restart copies and renewal/revocation limitations are explicitly acknowledged; no other exposure is approved. Current dev checks found rootfs and pinned dependency/historical mounts read-only, .git masked read-only, no Docker socket, tunnel/Manager/ISE bearer, ISE license or Git auth mount at inspected paths. Canonical AGENTS.md, host/ and docker/ are currently writable under /repo; protected-source enforcement is not yet qualified. These are in-container observations, not independent host-side negative proof. No runtime or container change. Public GitHub rulesets support branch/tag constraints; path-specific push rules are documented for private/internal repositories on eligible plans (https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository). Actual active repo authority and protected-infrastructure policy still require owner-host and GitHub verification. Do not claim complete Gate B. Existing native tunnel round trip and rollback remain proven. No Git publication or physical operation.

B-B-R2 protected-source candidate, 2026-12-12 UTC: Codex job `7e46eb0ab3dc428aa14229da13690534` completed in 102.52 s, native session `01a2684a-9144-74a0-a165-3b20d317bbf8`, exit 0, completed turn, zero parse errors. Candidate uses canonical /repo read-only and exact writable mounts for build, projects/anchor, projects/pmc, projects/pmc_loopback, projects/prp; read-only existing Codex login source, Git metadata mask; no new checkout or permanent service. Existing dev_source.py opt-in metadata validator and contract tests preserve legacy admission. Initial independent regression found published-baseline fixture missing broker's publish_bitstream callback; independently confirmed both original files at 91113e8 via GitHub. Bounded test-only corrective job `91ed8498abc5482facec2b7e585dcab0` completed in 48.69 s, native session `01a2684d-c529-7c72-bbd1-7de780e567e0`, exit 0, completed turn, zero parse errors. Independently reran 6 source contract, 19 mount/broker, 9 registry tests: 34/34 passed. Candidate dev_source.py SHA-256 882081fb15ba73cc4713989c69ee83c18b9d63ece3f99437990d310540801cdd; metadata tests d4d8b02459562205433b4d918389696ee172e2fcb8a1fca94b03d950b2af7f91; corrected regression fixture 668537c1e9010dc4489482060b22456f19b82c0389a7b2846a0b56e94e3abaf2. Both results retrieved/reviewed in same active ChatGPT turn; no owner wake-up. Actual rootless Docker mount test on disposable fixture remains required; no live deployment or source-protection acceptance. Production admission must address nested mounts, aliases, host consumers and writable Git metadata; legacy upgrade/broker layout intentionally untouched. Existing fixed Unix-socket Manager pattern may support internal isolation without new proxy; ISE needs its licensed MAC preserved, dev needs approved provider/Git egress. Read-only source review confirms existing ISE bringup requires one Ethernet HOSTID and matches preserved license copy, but actual host match not yet independently verified. GitHub public rulesets support branch controls, not protected path push rules; neither effective protection nor delegated identity tested. No new exposure, source publication, host security change or physical action.

Owner-local rootless protected-source fixture: owner ran the disposable actual dev-image/rootless Docker mount test and reported PASS for all five writable areas, denial of modification/deletion of AGENTS.md and host/docker/agent sentinels, denial of host directory rename, protected-to-writable hard link, and write through writable symlink to protected source. Fixture had no real credentials or network, and cleanup was built into the shell trap. This qualifies the native read-only-parent/writable-child mount mechanism on this host; actual production mount identity, existing hard-link aliases, nested mounts, host consumers, Git metadata and final enforcement remain open. No live deployment or FPGA operation.

B-B-R2 pre-aggregation network review: Codex job `fc61308cf9be478790562cab1a1b706e` completed 2026-12-12 03:35:48–03:37:21 UTC (92.8 s), native session `01a26852-37f6-7c80-91da-aad82cf27e90`, exit 0, native completed turn, zero parse errors. ChatGPT collected the result within the same active turn. RootlessKit documentation independently confirms the child network namespace and network-namespaced firewall operations. Candidate uses standard owner-loaded nftables in that namespace before Docker NAT/slirp4netns aggregation, with independent tunnel service UID output filtering, fixed private MCP pathname sockets, and ISE retaining its isolated licensed Ethernet interface. No custom proxy, relay, extra daemon, or host Codex. Proposed disposable user/network namespace fixture has positive baseline connections to three synthetic tuples, then one allowed and two denied tuple checks; not executed yet. It does not establish actual production bridge attribution, IPv6/DNS/INPUT/OUTPUT, restart persistence, or exact host-enforced provider hostname restrictions. Shared/dynamic destination IPs do not prove host-level domain enforcement. Native tunnel client fixed HTTPS origin, verified TLS and redirect rejection remain independently qualified. Owner approval would be required for an explicit address/port versus exact hostname boundary decision; no requirement silently waived. GitHub documentation independently confirms public branch rulesets and private/internal push rules availability on eligible plans. No runtime, host, source deployment, credential, Git or physical action by the network review.

Owner-directed preservation of development LAN communication: owner identified dynamically addressed physical FPGA discovery and communication as essential existing capability and rejected networking changes that break it. Independent inspection confirmed canonical PMC minimal hardware architecture §14 and host-interface minimal software architecture §10 require native Etherbone probing, authorized candidate ranges/DHCP and compatible identity reads without state changes; installed LiteX CommUDP has native probe/scan and matches the pinned source. Development currently has a default IPv4 route through its Docker virtual network; no fresh physical scan or FPGA operation was performed. Canonical consolidation specification §6.3 and Gate G qualification now explicitly preserve authorized LAN discovery and device communication, without a fixed device address, new discovery service, or host engineering process. Retain existing working development networking pending demonstrated equivalence; the proposed external-only firewall fixture is deferred, not accepted as production policy. No blanket waiver of remaining network boundary requirements, host access, or unauthorized network use. No runtime, credentials, source publication or physical state changes.

B-B preservation compatibility correction: owner explicitly requires unchanged established USB/JTAG forwarding, Xilinx FX2 two-stage initialization/reenumeration, qualified openFPGALoader and existing LAN FPGA discovery; these are now normative in §§6.3,8 and Gate G. Codex job `fa645850ed6240cdb6dde5275a10c87e` completed 166.67 s, session `01a2685f-d41f-7210-8958-74c79767f94e`, exit 0, native completed turn, zero parse errors; offline candidate now uses existing usb_binds and explicit selected profile/config; legacy path untouched. Independent 8 source contract, 19 research mount, 9 registry passed; adjacent old reboot-policy mock failed 9 subcases because it supplied stale inspect shape and missing USB profile. Codex corrective job `56ee8ca7a00b4a40b9d6b10eafa03900` completed 51.96 s, session `01a26863-5eac-7e22-8032-09ee448ef718`, exit 0, completed turn, zero parse errors. Candidate adds writable exact existing declared product owners shared/pmc and boards/pano_g2_rev_b (PMC/PRP manifests), not shared/tests parent; legacy reboot fixture corrected without production startup edits. Independently reran all four suites: 8+19+9+8 =44/44 PASS. Final dev_source.py sha256 21a21d8004e1e87b962c429aacde2bddc127e9f0d3fd84d6e927ab887fee8b60; source contract tests 285586c3d252621e62ca97ed44394c02504904bd2ae4862c5522df7069d1c8a1; reboot fixture 878694ebc1a1a0662ef596664b775c1ef273acf8f1a32c04cd7c298ef62066a9. Host disposable proof covered original five writable subtrees, not new two or production mounts. Current active platform branch exact local/remote 91113e8; Codex Git suggestion named development but platform is actual current authorized ref; do not change branch. ISE live retained license-validation job 1796946891042424311, eight profiles, diagnose all true. Prepared owner-local read-only license equality, node-locked HOSTID, worker MAC/bind check, not run. Remaining owner boundary choices: preserve current dev egress versus §6.4 strict workload destination control (recommend explicit narrow deferral rather than new networking); public GitHub branch rulesets vs unavailable native file-path push rules (recommend reviewed publication and protected host deployment, not custom gateway); actual scoped SSH identity and ISE owner-local confirmation pending. All Codex results collected and reviewed within same turn, no owner wake-up. No runtime, networking, credentials, USB, FPGA, or publication changes; Gate B remains open.

B-B-R4 existing-worker license verifier: Codex job `879bbf87d5b24d5bb9a7e768b9a719ae` completed 2026-12-12 04:00:46–04:02:43 UTC (116.37 s), native session `01a26869-154b-7d92-ae7d-7ea3c54d26a2`, exit 0, completed native turn, zero parse errors. Added opt-in `verify-existing-worker-license` to existing host/ise14-bringup.py; no default install or runtime changes. It verifies owner-local rootless socket, original/staged protected file permissions and byte equality, single serverless Ethernet HOSTID, exact running managed worker, read-only bind and internal managed network MAC; no license contents or private identity printed. Independent first test run with TMPDIR within /repo correctly failed external-storage fixture admission (test harness environment error); reran with TMPDIR=/tmp outside checkout: 14 cutover/license + 8 external storage + 10 remote cutover =32/32 PASS. SHA256 host/ise14-bringup.py 6e6e9c859a545a64c48b0ec36ec7f613abcac6fe88c8c72deac3541ba50e3307; host/test_cutover_external_storage.py 973df30250653574d0e4927b9ff8673c942bc65c55fc5c373f72dbb73b6739da. GETTING_STARTED records read-only command and replaces outdated active-branch assumption with actual approved-branch query. GitHub connector GET rulesets returned [] and repo metadata public/default main, no ruleset mutation capability; standard Git 2.43.0 present in dev but OpenSSH binaries absent. Existing active work branch platform, not development. Owner-local license check not executed; no fresh licensed build, mounted-inode bytes check, or production boundary acceptance. Remaining decisions are explicit deferral of strict dev egress enforcement with working LAN preserved and reviewed protected-path publication rather than unavailable public native push file rules; actual GitHub ref rules and scoped SSH identity remain unqualified. No runtime/host/USB/FPGA/credential/publication changes. Codex completed and results independently reviewed in same turn; no owner wake-up.

Owner-local existing ISE worker license verification PASS: owner reported actual terminal execution of `python3 -B host/ise14-bringup.py verify-existing-worker-license` from the canonical laptop checkout with `ISE_WORKER_LICENSE_VERIFY=PASS`. This confirms point-in-time owner-controlled original/staged file equality and permissions, the exact managed running rootless worker, read-only license bind, and matching node-locked Ethernet HOSTID/internal network MAC. Together with retained validated ISE job 1796946891042424311 this supports preservation of the existing license and MAC arrangement. No mounted-inode byte read or fresh build was performed, and this is not final integrated Gate B acceptance. No licensing redesign, host change, restart or FPGA operation.

B-B-R3 native Git preparation, 2026-12-12 UTC: Codex job `b5342aaa50ea4914a6c55b304ee1f10a` completed 79.997874 s, native session `01a2688d-cd86-7432-87cd-d3980f090069`, exit 0, completed turn, zero parse errors. Candidate modern Dockerfile adds only standard openssh-client; independent comparison against published 91113e8 proves exact one-package delta. Existing operations guide documents scoped owner-only deploy-key enrollment and read-only SSH probe using dedicated host agent, verified host keys and explicit rootless Docker socket; no general-purpose identity, private key bind or custom relay. Reviewed three native GitHub rulesets cover all-branch creation/deletion/force-push restrictions, updates except current approved platform, and all tag creation/update/deletion; engineering identity has no bypass; owner administration remains reserved. GitHub public-repo protected-path push rules unavailable; reviewed publication and host execution boundary still require explicit owner decision. No new credential, build, enrollment, ruleset mutation, production activation or Git publication. Existing gateway unchanged. Read-only SSH lookup is not write/ref-authority qualification. R3 remains open.

B-B-R2 direct native ISE socket transport candidate: Codex job `635db219cfc443009d93e911a50a1e1d` completed 188.73 s, native session `01a26890-a45d-7ff2-8d41-2ca5fcafcf3e`, exit 0, completed turn, zero parse errors. Opt-in worker PANOLAB_MCP_TRANSPORT=unix and Manager PANOLAB_ISE_NATIVE=1/PANOLAB_ISE_NATIVE_TRANSPORT=unix use fixed /run/panolab-ise-mcp/ise.sock, owner-supplied 0700 directory and 0600 socket, same effective owner UID, no bearer or TCP fallback for selected native calls. Independent pinned Go reruns: worker/setup 31 tests +5 subtests, Manager 24 tests +31 subtests, focused single-tree 3 tests +5 subtests all PASS; actual SDK fixtures exercised read-only toolchain_info, unsafe socket/path rejection, stale recovery and redirect denial. Compared worker main.go to published baseline: all code before main identical, entrypoint only adds unix option; Manager delta limited to mode and bearer handling. Existing broker admission, staging and legacy result paths remain until subsequent gates. SHA256 worker main 44e4d89c4821059ba3bd0d92f8333684d011e3162dc1c8b1264d6ae2de2335da; worker unix.go 3a0834ad7b0d51cec79de8c2c34f3e7cc859216b26d974239103513f78846c6b; Manager ise_native.go 4b94000b86f9d379b3af96dc2acb6d949ec201a0ce21ac2193fd8e4d12f23d6e; ise_unix.go 2d5973f8dcd75ae62631fe0edb68c8b1a3dc13737db3588071c88c89fd218466. No production deployment, actual cross-container identity proof, vendor build, hardware, network, credentials or Git publication. Both Codex jobs collected and independently reviewed; no new engineering assignment started while active. Gate B remains open for actual host and Git prerequisites; candidate source work not gate acceptance.

Owner scope correction — consolidation only, 2026-12-11 local: Owner rejected the proposed GitHub rulesets, deploy-key and SSH migration work and directed preservation of the existing working authentication, Git branch/publication workflow, networking, USB/JTAG, licensed ISE and FPGA tools; consolidate the existing recipes into three containers using the demonstrated native OpenAI authentication. No additional Codex assignment authorized by this correction. GitHub compare from accepted platform 91113e8c7f39616f4416e480b29bf88835725def to current platform returned identical, zero commits/files, and local/remote heads match. No published experimental changes to revert. Removed the uncommitted openssh-client package addition (restored Dockerfile byte-for-byte against published baseline) and the rejected SSH/rulesets operating procedure, leaving other pending candidate work untouched for scoped review. Earlier SSH and GitHub ruleset proposals in this ledger are historical rejected work, not instructions. No runtime, credentials, remote settings or source publication changes. Gate B-B remains unaccepted; do not restart exploratory work or discard authorized native tunnel evidence.

Consolidation-only Manager integration recipe: owner reiterated existing functionality preservation and roadmap execution, with no new firewall/GitHub/credential work. Recorded scope correction in canonical roadmap without changing gate order or asserting acceptance. Added opt-in `native-tunnel-integration` profile to existing host/compose.manager-native.yaml, reusing the qualified native Manager image, fixed native host ingress, canonical build bind and existing broker/Git sockets plus existing native ISE connection. Legacy ISE token is retained only as the existing transitional Manager mount; no new credential or exposure. Existing proof profile is unchanged. Independent actual Compose config rendering of both profiles passed: exact service selection, canonical Manager name, RO mounts, no Docker socket/public ports, existing ISE internal network, no dev/worker changes. Installer regression initial run used /tmp noexec and failed three tests because mock executables could not run; rerun with established executable TMPDIR under build/bbr1-tools/tmp and actual standalone Compose passed 4/4. No new Codex assignment, image build, host activation, container restart or publication. The integration profile is a candidate for owner-controlled native tunnel/Manager transition, not completed Gate B/C or a final three-container recipe. Preserve existing Git gateway and broker until their roadmap removal steps; no new authorization system.

Owner-local Manager transition preflight PASS: Owner identified the running isolated proof Manager 8bc0ac5632d4 owning the socket, with native service inactive; stopped and removed that exact test container. Reran `bash ./panolab-install.sh --stage-native-tunnel --manager-check` successfully. Legacy tunnel ID 06225a84825d74add26d7eaad576239e8ab0435cc5c71c7baa5e477fe7da0c0c, legacy image sha256:983df88cd56d49ae3863ae52b751d106c95aba8a03783c87ac2304b4e0cd154a, candidate Manager image sha256:98bffcc14291d218a2eb1184ea84a410cfb0dd25fd5154201d7648b84dd923fa. Owner output confirms preflight, not production activation. Independent lab_status confirmed six existing services running. Next: bounded owner-local integrated Manager/native tunnel trial, preserve original containers for rollback and all other working services. No Codex use, no image rebuild, no Git publication.

Integrated Manager candidate staged PASS: Owner-local Compose create returned INTEGRATED_MANAGER_STAGED=PASS and verified image sha256:98bffcc14291d218a2eb1184ea84a410cfb0dd25fd5154201d7648b84dd923fa. Candidate aaa85f7ceefa5cb8a8fc4edba8856b0703b0c8a32ca6502a916290cd2bab3e1e; original Manager a38b95352be20ff818bd07cafca142ac7fceaa1ce7db42132412abeea4cad341; original tunnel 06225a84825d74add26d7eaad576239e8ab0435cc5c71c7baa5e477fe7da0c0c. Independent lab_status still shows six working services; no active Codex jobs in observed status records. Next authorized operation is owner-local bounded integrated native tunnel trial: start candidate without stopping original Manager, check local socket, arm independent timed rollback, stop only original tunnel and start installed native service; verify actual MCP before acceptance. Retain both original containers, no permanent retirement, no new credentials or builds.

Integrated native tunnel trial external qualification PASS: Owner-local activation output confirms candidate aaa85f7ceefa5cb8a8fc4edba8856b0703b0c8a32ca6502a916290cd2bab3e1e started, legacy tunnel 06225a84825d74add26d7eaad576239e8ab0435cc5c71c7baa5e477fe7da0c0c stopped, native panolab-tunnel.service active, ten-minute panolab-manager-trial-rollback.timer armed. Independent external calls succeeded: workspace_list 76 entries, repo_status platform head 91113e8, dev_exec Python sentinel NATIVE_DEV_EXEC=PASS, ISE toolchain info validated entitlement job 1796946891042424311 and eight profiles, worker diagnostics all true, lab_status legacy tunnel Exited(0) 31s ago with other five legacy services up. Candidate name excluded by existing lab_status filter; no claim of final container count from that tool. These are live positive integration proofs, not native Git publication, licensed build, hardware test or final gate acceptance. No new Codex assignment. Retain original Manager and tunnel for rollback until acceptance and owner-authorized retirement. Next owner operation: end bounded trial by executing scheduled rollback, cancel timer and verify restored original access; then prepare permanent native ingress migration under the existing roadmap without changing working engineering components.

Integrated native tunnel trial rollback PASS: Owner executed panolab-manager-trial-rollback.service and stopped its timer; panolab-tunnel.service reported inactive. Independent external lab_status shows original tunnel Up 18 seconds, other five legacy services running, workspace_list 76 entries, repo_status platform 91113e8 with same pending changes. Live positive integrated Manager/native host tunnel and recovery demonstrated. No container retirement or Git publication yet. Next owner-local transition: activate integrated Manager and host tunnel with original Manager and Docker tunnel stopped, both retained for recovery, then verify external operation before making native service persistent. Do not rebuild images or use Codex for this operation.

Native ingress cutover external qualification PASS: Owner started integrated candidate aaa85f7ceefa5cb8a8fc4edba8856b0703b0c8a32ca6502a916290cd2bab3e1e, stopped original tunnel 06225a84825d74add26d7eaad576239e8ab0435cc5c71c7baa5e477fe7da0c0c and original Manager a38b95352be20ff818bd07cafca142ac7fceaa1ce7db42132412abeea4cad341, started native service and armed ten-minute panolab-native-cutover-rollback.timer. Actual external calls: workspace_list 76 entries, repo_status platform 91113e8, dev_exec sentinel NATIVE_CUTOVER_DEV=PASS, ISE eight profiles and validated license, all worker diagnostics true. lab_status shows both original Manager and tunnel exited, existing broker, Git, dev and ISE running. Candidate excluded from legacy status name filter; owner start and external responses establish operating native Manager. Five intended running services during trial, not independently enumerated total Docker count. Owner must make verified cutover persistent and cancel rollback, with original containers retained, before claiming sustained deployment. No Codex assignment, image build, Git publication or physical hardware change.

Persistent native ingress deployment PASS: Owner-local output confirms candidate restart policy unless-stopped, native panolab-tunnel.service enabled and active, rollback timer canceled and exact five running containers: panolab-native-manager-integration-candidate, panolab-direct-connect-docker-broker-1, panolab-direct-dev-1, panolab-direct-connect-repo-git-1, panolab-direct-ise14-worker-1. Original Manager/tunnel retained stopped for recovery. Prior live positive MCP and rollback checks apply. Reboot recovery not tested. No additional Codex, Git publication or hardware changes. Continue consolidation of broker/Git only, with no changes to GitHub administration or existing toolchains.

Broker-free source implementation (owner-directed recipe freeze): Codex job 1c922b20f93246c4a7c53c803ff9a70d completed exit 0, native session 01a268cd-4d8f-7872-b28e-c8628395d792, 2026-12-12 05:50:14–06:00:48 UTC. Source-only opt-in PANOLAB_BROKER_FREE=1: Manager direct fixed native development MCP, shared sequential admission for development/ISE/Git operations, legacy broker RPC fails closed, administrative tools denied; worker native busy/diagnostic state; existing immutable staging, validated report/bitstream projections use direct worker transport. Independently reran pinned offline Manager Go 27 top-level +31 subtests, ISE Go 32 top-level +5 subtests, Python 79 tests, all passed. All six host Compose YAMLs SHA256 identical to pre-assignment values, including three consolidated recipes. Existing live external MCP remains operational; no runtime change, Git publication, physical programming or licensed build. Native availability replaces Docker-specific log/status reporting; historical acceptance reads need retained records and setup availability remains owner-local under Unix ingress. Future recipe wiring must install updated binaries/helpers, provide dedicated native dev socket, select native mode, omit broker process and remove Docker socket/CLI mount. Frozen recipes still contain broker packaging, so not deployed or qualified as broker-free. No further work beyond broker source correction authorized in this step.

### Three-container hard cutover and live functional qualification — 2026-12-12 UTC

Owner-local hard cutover removed 17 old containers, including 10 rollback objects, and created the three replacements. Evidence: build/final-native-cutover.vdLW2w1Q/. Deferred image inventory failed on absent retired image 1985069891a5b4bf989da11160fd9d44136a624d1d943eac25d4b7e8b8e47d1e after local MCP and ISE license checks and tunnel activation; do not rerun cutover. Independent external MCP, all three named services, repo status, GitHub branch lookup, development commands, ISE diagnostics 8/8 passed. Development PID1 docker-init, 16/256 tasks, zero zombies and PID-limit events, no effective/bounding capabilities, NNP, seccomp, read-only root, existing protected mounts, no standard Docker socket. Whole repo RW: §14.1 NOT accepted. Git hidden-path, dirty-push, invalid vendor profile denial passed.

Codex 231305b3202e4fe68f957bb626ffb76e completed exit 0, native session 01a2693d-8b5b-7db3-b019-b1a0809b7171. Evidence build/post-cutover-qualification.AneV9zoX/: actual login, busy/status, RTL and post-synthesis simulation, RV32 firmware compilation, orphan reaping, Etherbone loopback, tool availability. ISE job 1797062208125361712 succeeded with 4,220,305-byte bitstream, 6 stage logs and 4 routed hashes; license validated. Busy denial; 1797062250027361475 cancelled; follow-on 1797062275232019442 succeeded. Historical 1796946891042424311 retained and detailed timing parsed; unconstrained counter timing summary unrecognized; no timing closure claim.

Codex closeout 453593bb595d4587a6aaede50eaa2b46 completed exit 0; script build/final-native-postcutover-acceptance.sh SHA256 5c02d3b2ee4e1f654416767bd5d6dc22bfa4e9e3fff197c96dac3b93ad572764, syntax and fixture checks passed; independent checksum and embedded Python compilation passed. Owner-local script not executed. Full acceptance blocked by §14.1 protected source permissions (both dev and access), owner-local host isolation/restart/reboot, physical board tests, and publication: 87 dirty paths before this entry, including 2 deleted legacy top-level Compose files outside gateway allowlist. No publication or obsolete-image cleanup claimed. Existing approved credential/network caveats retained. Functional deployment verified, full Zero Trust acceptance open.

### Owner-approved autonomous Git publication correction — 2026-12-12 UTC

Owner approved writable ordinary repository source including infrastructure and policy source; deployed privileges and runtime controls remain owner-controlled. Codex job 4d46d91de97546709a7f26efeb70dc85 completed exit 0. Gateway admits two retired tracked Compose deletions and ordinary source/recipe edits; literal explicit-file staging, private/generated/frozen path denials, non-force and main protection retained. Codex 86 tests passed; independent supervisor reran 54 control, 11 Git auth, 7 snapshot, 6 source contract and 8 documentation tests (86/86). All 88 current status paths pass revised filesystem admission; actual commit/push not yet performed. Owner-local access-only refresh script build/git-autonomy-access-refresh.sh SHA256 c63821cc03c1f239603658ed5ff69d59a5cc03cf0b771d10daa08ef7bcbd2641, syntax and saved model digest verified. Installed access image still old; refresh and live Git publication remain required. Development and ISE are not to be rebuilt or restarted.

Live Git autonomy activation: owner-local access-only refresh built and passed 14/14 packaged Git fixture tests; new Access image sha256:6ab0476a93e7917a01e66ce4489cedbd809cb5efdb592a38499f278e79292161. Development and ISE retained their container identities and start times per refresh guards. Independent external MCP reconnection, repository branch lookup, development pwd and licensed ISE toolchain_info passed. Live selected-file commit 496e650df968b7b2763db86726a7123ac157f918 successfully included both formerly blocked tracked Compose deletions. Subsequent native routing, ISE, packaging and host-operation commits succeeded, reaching 8cb212d799226e0dc296db83d4a7cee2f0a387e0 before final documentation and test commit. Publication verification follows via the existing non-force gateway; no main promotion. Full host reboot, physical board and obsolete-resource cleanup remain separate outstanding qualifications.

### Post-cutover physical Ethernet, USB/JTAG and XVC qualification — 2026-12-12 UTC

On published platform baseline 1a8ea4f5280135eb52dfd8e0ec5715585d315e5f, all three native services independently available; actual physical tests ran via the authenticated Development interface. Initial directed Ethernet probe/read at prior address passed but was not autonomous discovery. Blind native Etherbone probe sweeps across all 254 usable addresses of the authorized candidate /24 (no device IP/MAC/ID hint) sent 508 probes with no send errors in 7.641 s; a repeat 508-probe search took 7.635 s, same sole responder twice per run. Six common PMC identity words confirmed compatible v1.0 and owner-confirmed Slot 2. Bounded register test 80/80 requests, 120 words, 60 single and 20 multiword, median 0.841 ms; initial six-word request timed out (native four-word bound), two old-image expectation mismatches were valid responses. Limited and directed broadcasts repeatedly returned no replies; Docker bridge causality not proven, unknown-subnet determination and DHCP/ARP alternatives untested. Warm USB, stock xc3sprog physical chain scan and installed native openFPGALoader detect passed; XC6SLX150 IR6, raw 0x3401d093 and normalized 0x0401d093. Initial reference STAT 0x2000, later settled 0x373c, no reported CRC/ID/decode errors; initial discrepancy unexplained. Actual temporary loopback XVC v1.0 detect/STAT both exit 0, server exit 0/listener closed, direct access restored; repeat direct JTAG and Ethernet Slot 2 verified. JTAGBone absent in retained Slot 2 HDL, not live-qualified. No FPGA programming, flash access, register writes or configuration reset. Detailed private report and raw evidence under ignored build/physical-lan-qualification and build/physical-jtag-qualification; report POST_CUTOVER_PHYSICAL_CONNECTIVITY_QUALIFICATION_20261212.md SHA256 88c375a372a9e79b8b0e440bae3c8ede8dc10f7ba72387548823aa84000e7bb7. Owner subsequently authorized milestone publication of this sanitized ledger entry; detailed private report and raw records remain local and ignored. Physical communication qualified; remaining host reboot, cleanup, cold/hotplug, broadcast, internal JTAGBone and application/persistent hardware operations not accepted here.

### Portable attachment exchange — source qualification, 2026-12-13 UTC

Owner-directed correction on synchronized platform baseline `5320cdd9216a64dcc9af6bed655d20b4b78c0ce6`. Codex planning `7a63cde10a404451bf84311ad548f28c`, implementation `bd197af04d074b7fbc0d5a4052ea3b27` and corrective review `f4919f8882344e0e9577a6ab3eacc6c4` all completed; ChatGPT independently reviewed source, found Azure virtual platform-address and staging crash/accounting issues, directed correction, verified the final changes and independently reran acceptance. Exact-host configuration remains default; owner-configurable hosts avoid image rebuilds, and public HTTPS is an explicit opt-in requiring protected host/cloud egress. The option was not activated. Native ordered file arrays, bounded private Unix-socket streaming with independent digest verification, actionable sanitized rejection diagnostics, ordered launcher image lists, inventory and ranged retrieval retain the existing three services and artifact identity format. Default file bound 16 MiB, configurable through 24 MiB within the existing Access tmpfs; ISE envelope unchanged. Published retry no longer writes another copy; crash recovery preserves conflicting bytes and removes only verified redundant staging.

Independent laptop tests: Access/Dev Go 36 top-level +105 subtests, ISE worker Go 32 top-level +5 subtests, five repeated native-transfer fixture passes, Python agent 44 tests and documentation/recipe/snapshot 34 tests, all passing. The actual local MCP/Unix-socket/Python fixture imported 19 distinct ordered files and reconstructed a 9 MiB original through ranged retrieval with matching SHA-256; boundary, unknown length, lost reply, quota/typed rejection, interrupted publication, unsafe DNS, redaction and 19/32-image order/33 rejection covered. Independent Compose default, customized exact, public opt-in, candidate and rollback renders passed; ISE service and network/mount/port definitions unchanged. Evidence: `build/attachment-chatgpt-review.p5sAYPFW/`, `build/attachment-chatgpt-compose.tmp6FPdb/`, Codex `build/attachment-correction.QxCk35bL/`. Documentation-cleanup Draft R6 SHA-256 `1eb4e3028fbe94478994c265f6a2c50e021307a6cc1a12ecb4e795c121c71d9a` unchanged. Source qualification accepted by both agents; no live container replacement, host security changes, FPGA/ISE operations, or new native connector array binding/display verified. Owner-local paired Access/Dev rollout, Scan Tools, and live original-file and rejection-display acceptance remain distinct deployment checks. See [attachment operations and recovery](GETTING_STARTED.md#native-chatgpt-attachment-import).

### Portable attachment exchange — live qualification, 2026-12-13 UTC

Owner deployed source `11a890ea0decd2b15a06f7bf9061a7b8578dd7c0` on the existing rootless laptop and refreshed the ChatGPT connector. Access and Dev rebuilt and recreated successfully, both reachable through MCP; ISE running and before/after runtime/configuration fingerprints byte-identical. Existing 19 original WebP artifacts independently reverified (1,398,114 bytes); documentation-cleanup Draft R6 hash unchanged. Rollout evidence and saved rollback model: `build/attachment-exchange-rollout/owner-recreate.00UsPHKy/`.

The refreshed native file-array tool imported three actual project source archives in one call: panologic-g2-master.zip (14,106,680 bytes), migen-master.zip (341,969 bytes), litespi-master.zip (610,360 bytes). Total 15,059,009 bytes; all three returned sizes and SHA-256 values independently matched the original mounted bytes and rehashed Dev artifacts. The 14,106,680-byte archive exceeded the former 8 MiB limit; repeated native single-file import returned the same artifact ID. A live mixed batch rejected the oversized pano_blocks-master.zip with ATTACHMENT_TOO_LARGE, stage download, exact storage hostname, reason, corrective action and correlation ID, then successfully returned the subsequent valid archive. No temporary URL, query or file ID appeared in the diagnostic. Owner-local Access log correlation was not independently read via MCP. Exact-host policy remained enabled; public HTTPS and previously unseen live storage host admission were not exercised.

Fresh managed Codex job `82af1b9ae76246adb1933279d8bc16db` received all 19 original WebPs using a single ordered remote --image-list argument; all job-record identities matched the original manifest. Native completion exit 0, one agent message and no tool calls; Codex described all 19 screenshots in order, consistent with Draft R6 screenshot mapping, noting one partially obscured sentence. The existing 21,399-byte PNG return canary was retrieved through two live get-range calls and reconstructed bytes matched its original base64 byte-for-byte (SHA-256 d41ae529ef281f12caf159cf8e83c13a5ec41b6e1fa4ef59b8013131c94d7fef). The full larger-file return was exercised in the earlier local integration fixture, not over ChatGPT in this live check. Raw originals, test imports and job evidence remain ignored local artifacts; no FPGA programming or ISE job performed. Native multi-file transfer, >8 MiB import, ordered visual delivery, retrieval and diagnostic display qualified on the installed exact-host configuration. Full clean-host/cloud installation and public-mode egress qualification are not claimed. See [attachment operations](GETTING_STARTED.md#native-chatgpt-attachment-import).


Owner-authorized repeatable access refresh (2026-12-17, tooling only): the earlier ignored access-refresh script refused because it expected the original cutover image rather than the documented successful Git autonomy activation. Published recipe `host/access-refresh.sh` uses `host/access-refresh-baseline.json` as the initial successful record and thereafter the owner-private `build/access-refresh-state.json` journal; `host/access-refresh-state.py` validates its scope and chain and atomically appends only after the original deployment guards and local MCP initialization pass. Decision: use the recorded successful image, never arbitrary live inspection as authority, and preserve every original safety check; serialize refreshes, retain the last success on failure, and reject a mismatching live image before build. No source-design, PLAN, FPGA, service privilege, dev/ISE or live access changes. Source verification: Bash syntax and comparison against the original recipe; 9 journal unit tests and 4 mocked host workflow tests passed, including two consecutive refreshes, mismatch before build, gateway test failure, and failed initialization with refusal on retry. The initial mocked workflow fixture could not execute scripts on the dev container's noexec /tmp; explicit fixture interpreters corrected the test harness without changing the production recipe. Live rootless build/recreation and external wait/heading-scoped reads remain pending owner-local invocation and connector schema refresh; no claim of live deployment success.

Access refresh baseline reconciliation (2026-12-17): owner-local execution refused before build; no successful refresh journal exists. Owner read-only live inspect confirms Access image sha256:da0ec106bbcb84be812381be35dc3fb1b5187970b464b259fbdae8bef58741fc, running true, project panolab-native, service manager-consolidated. Independent retained December 13 successful attachment-exchange rollout model `build/attachment-exchange-rollout/owner-recreate.00UsPHKy/recreate.json` SHA-256 e80c74a40867f17404c86502bf938449057938d8ec72b7ba06ed5202c109cdcf contains the identical image; December 14 Focal SSH candidate and rollback models retain that exact Access configuration. Compared original pinned cutover model to attachment deployment: Access service identical after removal of build and image substitution, all top-level non-service settings equal. Earlier initial record incorrectly selected December 12 Git autonomy deployment, superseded by December 13 live-qualified rollout. Correct only the published initial baseline and its rollback reference, not the safety guard or persistent journal. Existing workers and PLAN unchanged. No runtime changes; local invocation and external wait/section verification still pending.

Access refresh live verification (2026-12-17): owner-local recipe built and recreated Access only; packaged gateway 16/16 tests passed; local MCP initialized, worker fingerprint guards passed and private mode-0600 success journal advanced from da0ec106bbcb84be812381be35dc3fb1b5187970b464b259fbdae8bef58741fc to cbfcaed76b34aaff17729515eb5d824100d9c7f604b1450998564b89b68b46e5 at 14:03:33 UTC. Independently verified journal readback, live access/development/ISE availability, ISE 14.7 validated license, clean synchronized repository and direct launcher.py wait on completed job 056a88441310455ea1d5176730ff3191 (succeeded, exit 0, no new job). Owner reported Scan Tools complete; current external conversation still advertises repo_read with only Path. Actual attempted Heading parameter rejected by connector validation (Additional properties are not allowed ('Heading' was unexpected)); not dispatched to Manager. Full file read works, section read remains unverified externally. A fresh conversation with refreshed connector schema is the next bounded check, not another container rebuild. No engineering progression, PLAN or hardware changes.

Access refresh final external verification (2026-12-17): after owner repeated connector Scan Tools, the exposed repo_read schema includes optional Heading. Actual live repo_read AGENTS.md Heading "## Evidence order" succeeded, returning exactly lines 87–103, commit 0d379cd018fca89152602ca8e4de5e707186700e, full-file SHA-256 0fba784429a44e7f1c262e617e2493ac4ae3b8df75d7f0f2288048a53a3f703e; independent full-file read and sha256sum matched. Nonexistent heading correctly rejected with "missing or ambiguous Markdown heading"; no full-file fallback. Direct launcher.py wait on known terminal job 056a88441310455ea1d5176730ff3191 again succeeded exit 0; all three services available, ISE 14.7 license validated, persistent journal reads cbfcaed76b34aaff17729515eb5d824100d9c7f604b1450998564b89b68b46e5, repository synchronized. Access-refresh tooling acceptance complete for the requested live checks. No engineering, PLAN or hardware changes; PLAN hash remains 9402f4cc05746203312cc466892218d94e04f1e9ceda8b7268d6017156980319.

## G2 USB Console historical tooling and access records

Moved from the G2 USB Console progress record by owner direction on 2026-12-17; dated earlier dispositions are historical, not current authorization. The later access-refresh live verification above supersedes pending deployment/verification notes. The R1.3 exit supersedes the proposed vendor interface extension; no extension authorized.

Gateway deployment is owner-authorized. The deployed control endpoint has no host deployment interface and the development container lacks the host Docker socket. Live activation and verification remain pending owner-local application of the deployment recipe.

- Plan basis: “Assess its existing single route and retained simulations without rebuilding.” Reverified retained ISE job `1797511467916322771`, succeeded, NCD SHA-256 `9fc8c18f0774a80d7baf075e4b786da64c6fc7da06c2f6e055900da410a7a91a`, PCF `83d68a6455e2eec59443c7579f7e4102b47e8f0134d36a90a902cd735dd9d9b0`, original TWR and BIT match recorded hashes. Reviewed the actual native TRACE allowlist: diagnostic execution accepts only -v 1..64 with fixed paths, no -u, -n or -timegroups. Manager rejects standalone trce.log selector (INVALID_RESULT_ARGUMENTS); retained generated development files contain no routed NCD, PCF, XDL or full TWR. The worker holds originals in /results/jobs; dev_exec is development-only. No supported remote exhaustive evidence path found. Decision: reject sampled-path counts, source-only sink counts and functional simulation as equivalent proof: none identifies and reconciles the optimized/routed physical clock sinks with analyzed paths. Use one owner-local TRACE analysis of copies of the exact retained NCD/PCF with uncovered-path reporting, endpoint reporting and timegroup membership, plus a read-only XDL export for independent sink reconciliation if required. UG628 v14.7 ch.13 documents -u, -n, -timegroups; verify report completeness and explicitly distinguish ignored paths. This evidence method needs no new route, product source change, or acceptance change. The owner-local worker invocation and report transfer are not exposed by current remote tools. No new timing job, rebuild or load was launched. Actual blocker remains access to exhaustive routed coverage; uncovered sinks unknown, R1.4 contingent.

- Owner will separately execute the access refresh and report completion. ChatGPT will verify the live wait and section reads then; the refresh does not extend vendor timing options.

- Decision: smallest infrastructure option is a fixed, read-only retained-route clock-coverage operation through the existing licensed worker and Manager, identity-bound to the NCD/PCF/TWR/BIT, with bounded evidence (sink membership, analyzed groups, uncovered/ignored CLKOUT paths and explicit truncation/failure), no arbitrary commands, new services, rerouting, constraint changes or hardware access. Reuse the existing diagnostic lifecycle and deployment boundaries. Owner-only yes/no authorization requested for this narrowly scoped infrastructure change; do not implement or deploy it before approval. Existing control refresh remains separate and owner-local. R1.3c open, R1.4 not started.

### Separate control access refresh diagnosis — 2026-12-17

- Owner reported exact refusal “Live access differs from the saved cutover.” No runtime changes reported. Owner-directed access refresh is separate from R1.4; no new FPGA work. Read-only review of build/git-autonomy-access-refresh.sh (SHA-256 c63821cc03c1f239603658ed5ff69d59a5cc03cf0b771d10daa08ef7bcbd2641), original saved model (6a5d20a637020e28767cd151cf28add1e2323100c2dc01f15c548ce8378885e7), docs/GETTING_STARTED.md and docs/EVIDENCE.md identifies stale expected image 77acc56f0b799c0ccbda2471ef38a6cea283977290dc1115d430e1ace3914ea1. The recorded successful later access-only refresh deployed 6ab0476a93e7917a01e66ce4489cedbd809cb5efdb592a38499f278e79292161. Its retained access.json SHA-256 d648594adcd65eb6da9469cfd1e7fa7c5ba11fc5da168e2efeeff53e44405405 exactly matches the original model after documented image substitution, service selection, build removal and bind create_host_path=false. All three services available. Actual live host image and compose labels not remotely inspectable (no host Docker engine/socket in dev); last deployed image is documented, not a new live inspection.
- Decision: reuse previously authorized access-only refresh, changing only the expected old image in a temporary in-memory copy of the hash-verified script, conditional on read-only owner-local Docker inspection matching the independently recorded image, running state, project and service. Preserve original model/hash, rootless builder, base-image, worker fingerprints, isolated regression and local initialization guards. No new permissions, service or infrastructure scope; no new authorization required. If host values differ, stop before build, capture the four-field result and reassess rather than accept arbitrary image. Owner-local command required by existing host boundary; no remote redeploy or live section/wait claim. On owner completion verify fresh external MCP repo section read and direct managed wait plus services. Previous R1.4 blocker and authorizations unchanged.
