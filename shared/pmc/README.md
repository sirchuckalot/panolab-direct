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
source mount (all three imports selected from the registered snapshots):

```sh
PYTHONPATH=/repo:/repo/third_party/migen/e19524c9/src:/repo/third_party/litex/afed6623/src:/repo/third_party/liteeth/a54c730c/src \
  python3 -B -m unittest discover -s /repo/shared/pmc/tests -v
```

Five tests pass: mocked idle/timeout/invalid lease handling, acquisition and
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
before management-network acceptance. Gate A remains open for common CSR
contract, board-specific ICAP adoption and complete integration/source closure.
This draft must be independently audited by Codex when capacity returns;
no PMC gate or product qualification is claimed.
