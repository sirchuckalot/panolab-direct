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
