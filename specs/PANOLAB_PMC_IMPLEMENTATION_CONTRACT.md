# PMC v1.0 implementation contract — Gate A

Status: owner-authorized provisional engineering baseline on `pmc`;
independent Codex audit and integrated qualification remain mandatory.

## Controlling inputs and boundary

This contract implements, not revises, the owner-provided PMC Minimal Hardware
Architecture v1.0 FINAL (sections 4–8, 10–15, 17–23), Application Minimal
Integration Architecture v1.0 FINAL (sections 8–10), and Host Interface
Minimal Software Architecture v1.0 FINAL (sections 11–16). The Virtual I/O
architecture is an application-side consumer; Anchor is a separate paused
application, not part of PMC. The PanoLab Direct platform is the engineering
environment, not a mandatory subsystem. Repository ownership is governed by
[the source standard](PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md).
Input document SHA-256 fingerprints (owner-provided text originals):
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
complete qualification target will live in `projects/pmc/` when implemented.

## Source adoption and integration decisions

All source paths below are relative to each pinned snapshot's `src/`.
The central registry, upstream.toml and files.sha256 remain the source
authority. No upstream changes or additional imports are required by the
Gate A component smoke.

| Pinned snapshot | Direct reuse and required integration |
| --- | --- |
| Migen e19524c9 | Module/FSM/Signal, simulation and native clock/CDC mechanisms |
| LiteX afed6623 | LiteXModule, stream.Endpoint, stream conversions/buffering, CSRStatus, CSR, CSRBank, Wishbone2CSR, Wishbone isolation/timeout, S6PLL, CSR export, CommUDP and CSRBuilder |
| LiteEth a54c730c | `liteeth/phy/parallel/gmii_mii.py`, `mac/core.py`, `mac/__init__.py`, `mac/packet.py`, `core/__init__.py`, `core/arp.py`, `core/ip.py`, `core/udp.py`, `core/dhcp.py`, `frontend/etherbone.py`, `fifo.py`, native endpoint layouts and crossbars |
| LiteX-Boards 2ccda127 | `litex_boards/platforms/pano_logic_g2.py`, reference `targets/pano_logic_g2.py`; explicit revision b, xc6slx150-2-fgg484, ISE 14.7 |

Start with 125 MHz sys, 8-bit datapath, one ARP entry, default Etherbone
UDP port 1234 and buffer_depth=4. This follows the upstream Etherbone
target clock and GMII/MII mode detector's clock assumption; it avoids
choosing a 50 MHz x 8-bit core for a 1 Gb/s PHY. Automatic store-and-forward
selection is retained rather than suppressing necessary buffering. ICMP,
IGMP and routing are disabled. The selection is a starting point, not a
routed timing or resource result. Board-owned clock/reset must use the
125 MHz PHY-derived reference without requiring an application CPU or
holding the user button; the existing BSP's RescueClock is a clock-only
reuse candidate (no Rescue project dependency). The stock board target uses
with_hw_init_reset=False because PHY clock availability is needed for
startup. Verify PHY release, reset, CDC constraints and actual link behavior
before physical acceptance. Never expose PHY/MDIO CSRs on the common bus.

### Management-only datapath (Gate B)

Reuse LiteEthUDPIPCore and its single MAC; LiteEthDHCP on UDP 68, 32-bit
user port, existing width converter. The implemented DHCPAddress controls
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
deadlocking a discarded stream. Reuse protocol parsers; narrowly extend
pinned code only if existing interfaces cannot satisfy the checks.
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

Pinned LiteX `litex/soc/cores/icap.py` provides the architectural pattern,
but instantiates ICAPE2/ICAPE3, not Spartan-6. Do not instantiate it on
this FPGA. Read-only historical provenance: Rescue iteration-15
`icap/spartan6_icap.v` and its stub/testbench demonstrate an ICAP_SPARTAN6
16-bit warm-boot sequence with explicit target/fallback/opcode and per-byte
bit reversal. That fixed-destination one-shot logic is not a drop-in
logical-slot controller. Adapt only the needed sequence into the BSP with
qualified build-time destination lookup, correct Spartan-6 clock and
configuration format, CDC/handshake where needed, one-shot behavior and
invalid-slot rejection. Verify emitted words/clock/reset and actual
physical recovery separately. Do not depend at build time on frozen Rescue.
No actual flash addresses/opcodes or board slot map are approved by this
contract. Slot 0 is a logical label, not physical address zero. Physical
programming remains a separate owner approval.

### Optional application Ethernet (Gate D)

When application_mac=None, elaborate no app ports, storage, arbitration,
distribution or app MAC logic. When supplied, validate separate nonzero
unicast address; expose exactly app_tx/app_rx, native
eth_phy_description(8), sys domain, complete L2 frames excluding
preamble/FCS. Reuse the MAC core, packetizer/depacketizer, stream
arbitration and existing packet FIFOs. Pinned stock hybrid uses Wishbone
MAC storage, allows both sinks to throttle broadcasts and prioritizes
application TX while retaining ownership until last: not acceptable as-is.
Use bounded whole-packet buffering/drop admission where required (existing
PacketDropFIFO is a candidate, not accepted yet), so a blocked RX cannot
propagate backpressure and an incomplete TX cannot seize the physical MAC.
Management arbitration must be starvation-free under continuous app TX;
no indefinite ownership, no partial-frame delivery when dropping.
Only fixed two-MAC unicast/broadcast/multicast distribution, no switch or
extra stack. Verify behavior and resource impact before accepting sizes;
do not guarantee line rate or lossless delivery.

## Gate sequence and verification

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
E: both configurations ISE implementation, clock/CDC, routed timing
and complete resource reporting (<=1843 LUT, <=3686 FF, <=5 BRAM18,
0 DSP targets). Do not remove required behavior or inflate budgets.
F: separately authorized physical operation and end-to-end qualification.

Gate A's local source smoke uses the actual Rev B platform, clock, PHY,
MAC/IP/UDP, DHCP, Etherbone and identity components to generate RTL;
these are not yet the connected management datapath. It verifies the
snapshot manifest/checksum/license integrity and actual loaded FPGA library
module paths. The common register simulation proves immutable values,
address/byte-enable isolation, permitted logical command requests and
native host CSV consumption. See [component regression](../shared/pmc/README.md).
Full transitive source closure of the final connected qualification
project and vendor staging is required in B/E, not inferred from this
smoke. No physical operation or FPGA resource result is claimed.
All implementation and this Gate A baseline remain provisional pending
Codex audit; do not merge to development before review.
