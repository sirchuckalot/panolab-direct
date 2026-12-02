# PanoLab Management Core (PMC)

Reusable board-independent PMC hardware and component-level regression tests live here. Board-specific PHY, clock and ICAP adaptations remain in `boards/<board-id>/`. Complete standalone qualification targets belong in `projects/`.

## PMC DHCP lease controller (provisional fallback implementation)

`dhcp.py` reuses the pinned LiteEth DHCP engine and controls address
ownership without a CPU or new network protocol. It waits for an actual
transaction, rejects timeout and invalid leases, clears the address at
expiry, and retries acquisition with a bounded one-second backoff. The
initial policy is to relinquish the old address at expiry and reacquire
rather than claim uninterrupted DHCP renewal. The management datapath must
use `address_valid` to exclude non-DHCP traffic while invalid; that
integration is not implemented by this component.

Regression on the existing laptop development container, from the canonical
source mount (FPGA library imports selected from the registered snapshots):

```sh
PYTHONPATH=/repo:/repo/third_party/migen/e19524c9/src:/repo/third_party/litex/afed6623/src:/repo/third_party/liteeth/a54c730c/src:/repo/third_party/litex-boards/2ccda127/src \
  python3 -B -m unittest discover -s /repo/shared/pmc/tests -v
```

The five DHCP tests cover: mocked idle/timeout/invalid lease handling, acquisition and
expiry/reacquisition, actual engine elaboration, and real LiteEth DHCP
UDP-payload DISCOVER/OFFER/REQUEST/ACK simulation followed by expiry,
server absence, and retry. The packet-level simulation is at the UDP user
port, not a complete Ethernet PHY test. Pinned Migen, LiteX, LiteEth and
LiteX-Boards snapshot integrity was checked using the existing registry
resolver. No FPGA synthesis or hardware tests have been performed.

Open integration findings: LiteEth's broadcast IP receive option bypasses
destination-IP filtering, and the stock hybrid MAC can block the management
path behind application RX/TX. Confirm ACK/server/address matching and
transaction-ID behavior on DHCP retries against the pinned implementation
before management-network acceptance. See the [Gate A implementation contract](../../specs/PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md)
for the selected component integrations and remaining gates.

## Common register bank and source admission

`registers.py` owns the fixed v1 management address space using native LiteX
CSRStatus, CSR, CSRBank and Wishbone2CSR. Its `csr_csv()` method uses the
LiteX exporter; no application-specific CSR description is needed. The
board-supplied logical-slot allowlist admits only whole-word commands while
the board reconfiguration adapter is ready. Its request output is not a
physical ICAP implementation.

Run the same regression command above. Ten tests pass on the existing
laptop development container: the five DHCP regressions, four common
register/host-compatibility regressions, and one pinned Rev B source
admission/elaboration smoke. The smoke verifies the snapshot checksums and
actual imported module origins, selects the correct FPGA, and generates
Spartan-6 RTL from the selected components. It is not a complete connected
management network or a complete FPGA project build. No new upstream source,
vendor build, or hardware access occurred.

The Gate A baseline is provisional until Codex independently audits the
fallback work. Gate B connects the management datapath and proves it in
simulation; Gate C implements and qualifies the board-specific ICAP path.

## Gate B1 — Etherbone endpoint and designated management bus

`management.py` connects the native LiteEthEtherbone master to the common
CSR bank and, independently of application Ethernet, an explicitly supplied
32-bit Wishbone slave. With no attachment, the master is wired directly to
PMCRegisters; no app decoder, timeout or quarantine logic is elaborated.
With an attachment, the caller supplies a nonoverlapping aligned byte
window and a slave capable of addressing that window. The app receives
relative word addresses, not the entire system bus. Unmapped reads return
all ones and writes have no effect. A slave ERR is translated to ACK with
all-ones read data because the pinned Etherbone master waits for ACK.

The optional attachment uses native LiteX Wishbone Timeout (default 1024
cycles, configurable at elaboration). A timed-out attachment is disconnected
until PMC reset so a stale or late ACK cannot satisfy another access.
Common access remains available. No retry or rollback of a possibly
executed application write is implied. This is not an authentication or
operation-confirmation mechanism. The endpoint requires an already-admitted
management UDP path; MAC/IP admission and DHCP validity gating are still
required before it can be used as a complete network PMC.

The 2026-12-01 Gate B1 component regression uses real LiteEth Etherbone
packets encoded and decoded by LiteX host classes, through the pinned 8-bit
UDP crossbar with its 32-bit user port. It exercises probe replies, multiword
identity reads, immutable writes, invalid commands and alias addresses,
qualified-slot request strobes, app reads, timeout and subsequent common
reads, including a stale app ACK. Direct bus tests also verify window
bounds, error completion and absence of app-specific logic when disabled.
It does not send Ethernet frames, open sockets or issue hardware commands.

Simulator repair: the first packet test exposed MemoryToArray lowering a
read operation on a write-only Migen Memory port with dat_r=None. The pinned
Migen source now skips only that nonexistent read path; write lowering and
normal synthesis are unchanged. See snapshot upstream.toml, files.sha256
and the separate correction commit. Regression covers byte writes and
readback in three memory modes; nine existing Migen FIFO/FSM/passive/VCD
tests and six source-registry tests passed. The upstream submission and
Codex audit are pending; development/main pins are unchanged.

Current laptop component regression: 15/15. Gate B remains open for
integrated DHCP + MAC/ARP/IPv4/UDP admission, end-to-end Ethernet simulation,
and the standalone qualification project. No ISE or physical qualification.

## Gate B2a — Connected management-only Ethernet baseline

`core.py` instantiates the native LiteEthUDPIPCore, one physical MAC, DHCP,
and the Gate B1 endpoint. Application Ethernet is not implemented in this
increment; a non-None application MAC is rejected at elaboration. No CPU or
firmware is involved. Board-owned PHY and reconfiguration handshake remain
external. `admission.py` uses the pinned PacketDropFIFO and inspects only
fixed Ethernet/IPv4/UDP fields needed to admit management traffic. Native
LiteEth parsers still process protocol headers and checksum/FCS. Whole
frames with unsupported destinations, malformed lengths, MAC errors,
invalid byte enables or overflow are discarded without delivering prefixes.
During acquisition only DHCP server-to-client frames addressed to the
management MAC or broadcast and to broadcast/yiaddr are admitted. A valid
lease permits ARP and Etherbone addressed to the management MAC/IP (ARP
broadcast is allowed). No ICMP/IGMP or IP routing.

The local LiteEth snapshot has two opt-in extensions: a caller-owned RX
admission stream hook on the existing MAC/IP/UDP core, and strict DHCP reply
validation in the existing DHCP engine. Default caller behavior is retained.
Strict mode checks BOOTREPLY type/hardware fields, presence of server ID,
selected server and offered address match, and nonzero ACK lease; existing
transaction ID and MAC matching remain. Provenance and checksums are updated
in the pinned snapshot. No new protocol engine or MAC is introduced.

Admission records the lease state and a generation bit at whole-frame
commit, dropping queued stale frames and frames crossing a lease transition.
A packet already presented downstream is completed rather than truncated.
The optional lease bus gate denies new transactions while invalid and
allows an already admitted transaction to terminate through the bounded
router; reconfiguration readiness is also masked by address validity.

Verification: 20 tests passed in total. The full Ethernet simulation on the
laptop workspace candidate (113.221 s) exercised real native MAC preamble,
FCS, hardware DHCP DISCOVER/OFFER/REQUEST/ACK, ARP resolution, and Etherbone
multiword identity read; it rejected wrong MAC, wrong IP and bad FCS frames.
The fixture uses simulated PHY streams, not a physical board or network
socket. The 19 other tests passed from the canonical repository mount;
all candidate PMC Python source/test bytes and LiteEth snapshot bytes were
compared equal to the tested workspace, including the full Ethernet test
inputs. Regressions include wrong DHCP ACK server/address/XID, missing
server identifier, wrong BOOTP type, zero lease, lease expiry/retry,
receive overflow and queued-frame generation isolation, bus lease gating,
existing identity/bus behavior, pin integrity and actual connected Rev B
RTL elaboration.

This is a provisional B2a integration checkpoint, not Gate B acceptance.
Full-stack lease loss/reacquisition under outstanding Etherbone/ARP traffic
must still establish that no old request or reply crosses into a new lease;
the current FIFO generation and bus gate do not by themselves prove that
property for all downstream in-flight packets. Audit Etherbone byte-address
alignment at the native receive boundary before accepting command isolation.
The candidate explicitly enables native MAC store-and-forward to avoid PHY
TX underruns; the additional admission FIFO is an unoptimized full-frame
buffer. Review buffer sharing/depth and measure resources/timing rather than
assume the 2% target. B3 standalone project and all later gates remain open.
No hardware or ISE operation performed. Independent Codex audit and upstream
submission/review remain pending.

## Gate B2b — Address and DHCP retry boundary checkpoint

The existing LiteEth Etherbone receiver now supports opt-in strict_address.
PMC enables it. The existing whole-record FIFO rejects unaligned local
write/read byte addresses and write spans that overflow 32-bit address
space before issuing any Wishbone cycles; opaque return addresses are
unchanged. Mixed records with a malformed later read are rejected before
any write. Strict DHCP mode retains the acquisition transaction ID counter
across timeout resets. A delayed OFFER from an earlier acquisition is
rejected, and a later valid acquisition succeeds. The snapshot records
both local changes and updated file integrity metadata.

Canonical laptop regression recovered 2026-12-01: the combined invocation
returned an internal execution-interface error twice, without a test
verdict. A short normal-path command succeeded. All 20 discovered tests
then passed through the same dev_exec interface in two exhaustive batches:
19 non-network tests (12.824 s), including snapshot integrity and connected
Rev B elaboration, and the native Ethernet network test (113.876 s).
Combined duration suggests an execution-call duration limit; the exact
transport cause is not established. No test omitted, no alternate venue,
no access-control or service changes. For future regressions use the
existing pinned PYTHONPATH above, with separate invocations for the network
test and remaining test modules when necessary.

Elaborated management-only Rev B logical memory inventory: three 2048x12
frame memories (TX, RX, admission), 73,728 bits combined, and 1,929 other
bits, total 75,657. This is not vendor BRAM mapping. Buffers are deliberately
retained pending correctness-preserving consolidation and measured timing/
resource results. Full-stack lease turnover with outstanding traffic,
B3 project closure, ICAP, application Ethernet, ISE, physical qualification
and independent Codex audit remain open. No full Gate B2b acceptance claimed.

## Gate B2b — Management lease turnover isolation

The lease-restart controller in `core.py` now holds DHCP acquisition after
expiry until the already-forwarded bounded Wishbone transaction terminates
and the old management network state is cleared. The bus gate exposes its
forwarded-transaction drain state; the DHCP lease FSM exposes an acquisition
enable. Existing LiteEth MAC/ARP/IP/UDP and Etherbone are reused in three
reset-scoped clock domains tied to the original sys, eth_rx and eth_tx clocks.
The physical PHY is not reset, clocks are not gated, and the application,
common identity, bus router/quarantine and DHCP acquisition/XID FSM remain
outside that reset scope. DHCP RX/TX parser state is cleared separately
using native Migen reset decorators. No new third-party changes.

The reset handshake waits for both PHY clock domains to acknowledge eight
sampled cycles of assertion and release before reacquisition; the native MAC
CDC reset propagation remains in use. PHY boundary admission drains RX
through the end of any interrupted frame and suppresses stale TX during
cleanup. An in-progress wire frame may be interrupted/lost, not replayed as
part of the new lease. Missing PHY clocks prevent restart completion until
they resume. No promise of seamless network service during turnover.
A packet newly sent by a peer after a same-IP lease is valid cannot be
identified as an old request merely from its IP; the isolation guarantee
concerns retained internal state/queued packets, not external replay.

Regression evidence (2026-12-01): the unchanged published baseline
100eeea passed ordinary network traffic but failed the directed scenario
with IP TX waiting for ARP at expiry (no new DHCP DISCOVER within the 3500
cycle post-expiry fixture bound). The corrected candidate and canonical
repository pass the same directed scenario. They also prove reacquisition
at a different IP, same-IP reacquisition after a stalled app bus access,
quarantine persistence and late ACK isolation, discard of an old queued
reconfiguration command, rejection of old-IP commands during acquisition
and after a changed lease, and successful fresh identity/command access.
Separate tests exercise unequal PHY clock periods, reset assertion/release
acknowledgment, and partial RX/stale TX suppression. These are simulated
streams and finite directed tests; physical PHY modes, clock/reset CDC
constraints, placement, routed timing and link interruption/recovery
still require qualification. No physical programming or FPGA reconfiguration
performed. Command tests observe the logical request strobe only.

All 24 canonical tests passed in 18.196 s using the same pinned source paths.
The connected network fixtures now use the existing pinned LiteX simulator
instead of the slower Migen interpreter; component regressions remain
unchanged. The prior one-shot full regression duration issue no longer
occurred with this suite. Connected Rev B RTL elaboration and source
integrity passed. Buffer consolidation/resource review remains the next
Gate B2b increment; standalone B3 and later gates and independent Codex
review remain open. No vendor implementation or measured utilization.

## Gate B2b — Management-only packet buffer sizing

The management-only MAC retains native store-and-forward on TX and RX.
The longest supported transmitted frame is the fixed DHCP REQUEST: 268
UDP payload bytes + 42 L2/IPv4/UDP header bytes + 12 preamble/FCS bytes,
322 bytes total. ARP and bounded Etherbone responses are smaller. The
native TX PacketFIFO now has an optional independently sized depth in
PHY words, propagated through the existing MAC and UDP/IP constructors.
PMC selects 512 words at 8 bits; the default for other callers remains
full MTU. This is a sizing parameter, not a replacement packet engine.
The caller must ensure all TX frames fit. Gate D must restore full-size
TX capacity for application Ethernet; no application Ethernet is
implemented in this checkpoint. The two full-size RX buffers remain to
preserve whole-frame discard, CDC and DHCP receive compatibility.

Rev B elaboration memory inventory: TX 12 x 512 = 6,144 bits; RX and
admission each 12 x 2048 = 24,576 bits; other memories 1,929 bits.
Total 57,225 logical bits, down from 75,657 (18,432 bits / 24.4% saved).
This is not ISE BRAM utilization; further consolidation must be justified
by vendor results and Gate D requirements, not by reducing RX semantics.
The native 125 MHz PHY pipelining selection is now exercised in the
connected simulation fixture, including a 1472-byte UDP DHCP OFFER,
322-byte DHCP REQUEST, FCS and uninterrupted TX checks, and existing
lease turnover, bus isolation and malformed-frame tests. The full-size
OFFER requires a longer bounded fixture wait than short replies; the
DHCP acquisition timeout itself was not changed. The canonical suite
passed 25/25 in 18.857 s, including the new Rev B memory inventory guard
and pinned-source integrity. The initially malformed inserted comment
was corrected before the successful regression. No vendor build or
physical operation. Independent Codex review, B3, Gate D full-size TX,
resource/timing and physical qualification remain open.

## Gate B3 — Standalone project

Use the [PMC qualification project](../../projects/pmc/README.md) for the
manifest-driven CPU-less build and complete regression. The reusable core
remains here; board and project integration are not duplicated.


## Gate D — Optional application Ethernet

`PanoLabManagementCore(..., application_mac=None)` still elaborates no
application RX/TX endpoints, queues or arbitration; its memory inventory
is unchanged. A distinct, nonzero unicast application MAC enables exactly
the native 8-bit sys-domain `app_tx` and `app_rx` streams, carrying L2
frames without preamble/FCS. No application IP stack or additional MAC.
The application owns its source MAC usage; this is not a security or
authentication boundary.

The existing native MAC RX admission hook is shared with an application
copy filter (destination application MAC or any group/broadcast MAC).
Management admission remains unchanged and only accepts its supported
protocols. Application receive uses an independent PacketDropFIFO with
2048 byte-stream entries; overflow and errors discard a complete packet,
never backpressure management. Application transmit uses another native
PacketDropFIFO; only a complete validated frame can obtain MAC ownership.
Management has priority when selecting a new packet. A selected frame
finishes before the next grant, except on a network restart. Restore the
native full-size TX packet FIFO in this configuration. Frame limits use
the pinned LiteEth eth_mtu_default (1530 L2 bytes). The native MAC adds
padding/preamble/FCS and owns physical timing. The only new upstream
extension is an optional caller-owned TX L2 stream hook, analogous to
the existing RX admission hook; other callers' defaults are unchanged.

Application queues and selection FSM are in sys, not reset by the DHCP
lease restart. At flush, discard an unfinished RX copy and drain a
selected application TX suffix without passing it to the resetting MAC.
Previously committed application RX packets and later committed TX packets
remain queued. In-flight wire traffic may be lost during the shared
network restart; this does not reset application logic. Congestion may
drop application packets, as permitted by the PMC architecture. No
lossless or line-rate claim and no application traffic authentication.

Isolated laptop regression: 36/36 in 26.796 s. Directed full-stack tests
cover application unicast, broadcast DHCP, arbitrary multicast, foreign
unicast and bad FCS, full-size 1530-byte TX with FCS/no simulated underrun,
blocked RX overflow and recovery, incomplete TX, continuous TX concurrent
with management identity read, application-addressed Etherbone command
isolation, lease turnover with application Ethernet enabled, and queue
flush with oversized TX rejection. Both Rev B configurations elaborate.
Logical memory inventory: disabled 57,225 bits (unchanged), enabled
124,833 bits (five 12x2048 frame memories plus 1,953 other bits).
The enabled configuration is not resource-qualified: this inventory
indicates a significant risk of exceeding the five BRAM18 target.
Actual ISE mapping and safe buffer consolidation must be assessed at
Gate E. No upstream protocol engine changes, hardware operation, vendor
build or independent Codex audit in this milestone.
