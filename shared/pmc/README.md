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
