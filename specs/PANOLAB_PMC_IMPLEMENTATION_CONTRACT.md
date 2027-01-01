# PMC v1.0 implementation contract — trusted-component rebaseline

Status: owner-approved R5 engineering checkpoint and R6 resource/performance disposition; R7 preliminary engineering acceptance under the owner-authorized PMC fallback. Trusted-component directive supersedes the original width and resource-selection policies. Routed reference timing, functional results and R7 reproducibility are documented in [PMC qualification](../projects/pmc/README.md). Independent Codex review and physical qualification remain pending.

## Controlling inputs and boundary

This contract implements, not revises, the owner-provided PMC Minimal Hardware
Architecture v1.0 FINAL (sections 4–8, 10–15, 17–23), Application Minimal
Integration Architecture v1.0 FINAL (sections 8–11), and Host Interface
Minimal Software Architecture v1.0 FINAL (sections 11–16). The Virtual I/O
architecture is an application-side consumer; Anchor is a separate paused
application, not part of PMC. The PanoLab Direct platform is the engineering
environment, not a mandatory subsystem. Repository ownership is governed by
[the source standard](PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md).
Input document SHA-256 fingerprints (owner-provided text originals). On January 1, 2027, the
stream width in the PMC, Application and Virtual I/O documents was corrected to 32 bits. Their
fingerprints below belong to the originals, in Git at commit 69f21bd:
- PMC: `fa09a23001ff7dfd3ca38ae2c48f102c788a511bc8ae221b70bae42876c58d97`
- Application: `968d91166a5475656ca7d5196a3a6774bb9cef9be7c91785957dd2b54d7c59d4`
- Host: `fc66124525a55cd7e7926ec66f705261acf34ea4ef6782bf37d2fcac5bc2f842`
- Virtual I/O: `93db8bf8afa86d07c8df889cc4ce99365858c07fc4838dede91c413a82c7d39b`
- Anchor: `8544a71caac74a2858ebaafdef632f66e323cb6b42c72dec83e991043671aa4d`
- Direct v1.0: `b142a02538b924079b7dc6887b75e53f6520ff04335f552ba5d60d78491e9e5b`

PMC owns only one PHY/MAC, ARP/IPv4/UDP, DHCP, Etherbone, immutable
identity, bounded reconfiguration, and the compile-time optional L2
application stream. No CPU, firmware, SPI/flash controller, debug, or new
protocol. Common hardware lives under [shared/pmc](../shared/pmc/README.md),
physical adaptation under `boards/pano_g2_rev_b/`, and the independent
complete qualification target lives in `projects/pmc/`.

## Joint PMC / Application Ethernet interface amendment

The trusted-component directive supersedes the fixed 8-bit width in PMC
architecture §18 and Application architecture §11 together. The one
standardized application-facing frame stream is now
`stream.Endpoint(eth_phy_description(32))`, in the PMC system clock
domain, for both `app_tx` and `app_rx`. This also supersedes the
corresponding 8-bit endpoint reference in the Virtual I/O architecture;
it does not add Virtual I/O to PMC. Native low-byte-first data uses a
contiguous low-lane `be` mask (all four lanes on non-final beats) and
native valid/ready/first/last/error semantics. A fresh `first` after
an abandoned application transmit prefix discards that prefix before
accepting the new frame. Application reset does not reset the PMC.
The physical PHY remains 8-bit GMII/MII. No second interface type or
host ABI change. The width selection remains subject to routed timing
and performance qualification; change both controlling contracts together.

## Source adoption and integration decisions

All source paths below are relative to each pinned snapshot's `src/`.
The central registry, upstream.toml and files.sha256 remain the source
authority. The selected upstream files are byte-identical to immutable official commits; upstream patches are prohibited by the directive.

| Pinned snapshot | Direct reuse and required integration |
| --- | --- |
| Migen 22514969 | Module/FSM/Signal, simulation and native clock/CDC mechanisms |
| LiteX afed6623-pristine | LiteXModule, stream.Endpoint, stream conversions/buffering, CSRStatus, CSR, CSRBank, Wishbone2CSR, Wishbone isolation/timeout, S6PLL, CSR export, CommUDP and CSRBuilder |
| LiteEth a54c730c-pristine | `liteeth/phy/parallel/gmii_mii.py`, `mac/core.py`, `mac/__init__.py`, `mac/packet.py`, `core/__init__.py`, `core/arp.py`, `core/ip.py`, `core/udp.py`, `core/dhcp.py`, `frontend/etherbone.py`, `fifo.py`, native endpoint layouts and crossbars |
| LiteX-Boards 2ccda127 | `litex_boards/platforms/pano_logic_g2.py`, reference `targets/pano_logic_g2.py`; explicit revision b, xc6slx150-2-fgg484, ISE 14.7 |

Use 125 MHz sys, native 32-bit system datapath, one ARP entry, UDP port 1234
and buffer_depth=4. Retain full-MTU native store-and-forward buffering.
Native 8-, 32- and 64-bit frame tests passed; 32-bit matches DHCP/Etherbone.
Official current Migen resolves the previous simulation failure without a patch. ICMP,
IGMP and routing are disabled. The measured routed timing and utilization are in the qualification README; the owner accepted R6 without changing the R5 implementation. Board-owned clock/reset must use the
125 MHz PHY-derived reference without requiring an application CPU or
holding the user button; the existing BSP's RescueClock is a clock-only
reuse candidate (no Rescue project dependency). The stock board target uses
with_hw_init_reset=False because PHY clock availability is needed for
startup. Verify PHY release, reset, CDC constraints and actual link behavior
before physical acceptance. Never expose PHY/MDIO CSRs on the common bus.

### Management-only datapath (Gate B)

Compose native MACCore, packetizer/depacketizer/crossbar, ARP, IPv4 and UDP
around PMC-owned admission. Reuse native DHCP TX/RX on UDP 68; the small
PMC controller owns persistent XID and offer/ACK matching. The native decoder
view normalizes BOOTP siaddr to distinguish DHCP option 54, without wire edits. The implemented DHCPAddress controls
validity and dynamic IPv4 address. Retain expiry/reacquisition and no fixed
fallback. Confirm actual transaction/ACK/server matching and malformed
packet behavior before accepting the integrated DHCP path.

The pinned LiteEthIPRX with_ip_broadcast=True bypasses destination-IP
filtering (not merely a broadcast allowance); the MAC crossbar is an
EtherType dispatcher, not sufficient destination-MAC filtering. Narrow
admission at the existing MAC/IP/UDP interfaces: management unicast and
required broadcast/multicast, DHCP while acquiring, Etherbone only to a
currently valid management address. Reject foreign unicast, wrong IP and
non-DHCP traffic while invalid. Preserve packet boundaries and avoid
deadlocking a discarded stream. Reuse protocol parsers unchanged. PMC-owned UDP whole-datagram admission
rejects unaligned or overflowing local Etherbone addresses before decoding.
Wire the Etherbone Wishbone master to the common bank. Its pinned master
waits for ACK, not ERR alone. Invalid cycles must terminate without effects.
Optional app bus access is separately designated and bounded, with full
address decoding, no aliases, finite ACK-producing completion and no
application master access to protected PMC configuration or flash.
Test a stalled or misbehaving application slave and subsequent common access.
No whole-SoC bus exposure.

### Common register ABI

[registers.py](../shared/pmc/registers.py) is the implementation authority.
It constructs a single private bank at management byte address 0x00000000;
reserve the first 0x800-byte page for common PMC, independent of any app
SoC address space. Use native 32-bit Wishbone (word addressed internally),
32-bit CSR words, 32-bit byte addresses and big word ordering. The interface
version value is 0x00010000 (major 1, minor 0); management MAC is 48 bits,
board/image/slot IDs are unsigned 32-bit build-time values. The vendor
assignment and ID allocation are external; simulation identifiers are not
device identities. The 48-bit MAC is high word then low word. Immutable
identity is CSRStatus, not writable storage.

The sole command `pmc_reconfigure` is a full-word write of a qualified
logical slot; current slot reloads, 0 selects recovery, another allowed
slot selects that image. Native basic CSR has zero readback and no command
storage. Only an exact mapped full-word access may reach the bank. The
board adapter supplies its compile-time qualified logical slots (including
0 and current), asserts ready when able to accept, and acts only on the
one-cycle request strobe, never the request_slot value alone. Unknown slot,
busy, partial/invalid address and identity write have no reconfiguration
effect. Denied address/partial cycles ACK with all-ones data so the
Etherbone master cannot hang; this is not an authenticated or confirmed
operation response. The host must use board-qualified choices supplied by
its calling context, check device identity/version before mutation, and
verify reconnect and expected identity after a command. No auto-retry on
ambiguous reconfiguration and no claim of proven same-image reload from
static identity alone. No extra status or slot inventory registers.

The native LiteX exporter generates the independent common `csr.csv`
via PMCRegisters.csr_csv(), including the configuration constants required
by the pinned CommUDP/CSRBuilder. The generated description is the host
map; do not separately hand-author a map. Tests freeze address, width,
ordering, mode and command isolation across different image identities.

### Board reconfiguration (Gate C)

Owner-directed source selection: use the upstream LiteX
`litex/soc/cores/icap.py` architectural template, independently adapt it
to Spartan-6 using Xilinx UG380 and UG615, and do not derive the adapter
from Rescue's historical ICAP implementation. LiteX's ICAPE2/ICAPE3
primitive and 32-bit configuration format are incompatible with this part.
The BSP shall own the ICAP_SPARTAN6 16-bit adaptation, qualified build-time
logical slot lookup, clock and configuration format, per-byte bit reversal,
one-shot behavior and invalid-slot rejection. Verify actual emitted words,
clock/reset behavior and physical recovery separately. No actual flash
addresses/opcodes or board slot map are approved by this contract. Slot 0
is a logical label, not physical address zero. Synthetic source/simulation
fixtures must not be deployed. Physical programming remains a separate
owner approval.

### Optional application Ethernet (Gate D)

When application_mac=None, elaborate no app ports, storage, arbitration,
distribution or app MAC logic. When supplied, validate separate nonzero
unicast address; expose exactly app_tx/app_rx, native
eth_phy_description(32), sys domain, complete L2 frames excluding
preamble/FCS. Reuse the MAC core, packetizer/depacketizer, stream
arbitration and existing packet FIFOs. Pinned stock hybrid uses Wishbone
MAC storage, allows both sinks to throttle broadcasts and prioritizes
application TX while retaining ownership until last: not acceptable as-is.
Use bounded whole-packet buffering/drop admission where required (native
PacketDropFIFO is used unchanged), so a blocked RX cannot
propagate backpressure and an incomplete TX cannot seize the physical MAC.
Management arbitration must be starvation-free under continuous app TX;
no indefinite ownership, no partial-frame delivery when dropping.
Only fixed two-MAC unicast/broadcast/multicast distribution, no switch or
extra stack. Verify behavior and resource impact before accepting sizes;
do not guarantee line rate or lossless delivery.

## Gate sequence and verification

The owner directive Gates R0–R7 supersedes the historical A–F sequence:
R0 pristine source, R1 native qualification, R2 management, R3 application,
R4 functional qualification, R5 timing, R6 resources/performance, R7 review.
The old labels below retain requirement mapping, not current acceptance. R5 development was stopped by the owner after same-route reference timing verification. No physical electrical or clock-switch guarantee is implied.

A: source selection, integrity, source-level elaboration, common CSR
implementation/host contract, board/optional path adoption decisions.
B: complete management-only PMC network integration with DHCP, identity,
Etherbone and bounded designated bus tests; standalone qualification
project manifest and verified build entrypoint. The existing registry
resolver handles the four selected snapshots but its run launcher is
Rescue-specific; extend only as required for the CPU-less qualification
target, with no BIOS dependency or separate toolchain.
C: board ICAP simulation and qualified slot integration.
D: optional application Ethernet and isolation stress.
E (R5/R6): both configurations ISE implementation, complete clock/CDC,
routed timing and resource reporting. Original 1843 LUT / 3686 FF / 5 BRAM18 /
0 DSP targets remain references. The owner sets ~2000 LUT stretch,
~3000–3500 desirable, ~5000 potentially reasonable if justified.
Stabilize first; optimize only meaningful native settings.
F: separately authorized physical operation and end-to-end qualification.

The complete regression command, source-build procedure, measured R5
results and limitations are maintained in [PMC qualification](../projects/pmc/README.md).
The independent qualification application consumes the standardized interface
without becoming a dependency of the PMC. All implementation remains
provisional pending independent Codex audit. Do not merge into development
before review or deploy synthetic qualification fixtures.
