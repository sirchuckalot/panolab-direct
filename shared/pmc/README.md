# PanoLab Management Core (PMC)

The PMC is the CPU-less, reusable management and optional application Ethernet
component. The production source here is Python/Migen/LiteX integration around
pinned, unmodified native LiteEth components. It is not a standalone application
or an FPGA programming tool.

**Baseline:** owner-approved R5 hardware and R6 disposition; R7 preliminary
engineering acceptance, December 2026. Independent Codex audit and physical
qualification remain pending.
See [qualification and measured results](../../projects/pmc/README.md) for the
single regression command, source build, timing evidence and limitations.
See the [implementation contract](../../specs/PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md)
for the authoritative interface and requirements.

## Ownership

| File | Responsibility |
| --- | --- |
| core.py | Compose the single MAC and native ARP/IPv4/UDP stack, lease reset and PHY boundary, optional application frame queues and management-priority frame arbitration |
| admission.py | Complete-frame L2/IP admission, malformed-frame and invalid-lease rejection |
| dhcp.py | Native DHCP integration, transaction/offer/ACK validation, address validity and expiry/reacquisition |
| management.py | Native Etherbone endpoint, datagram validation, lease isolation and bounded designated Wishbone access |
| registers.py | Immutable identity, private common CSR bank, exact full-word command decode and native CSV export |
| tests/ | All reusable PMC regression modules and simulation benches |

Board-specific clocks, PHY receive-error alignment, pin timing, transmit
I/O placement and ICAP belong to the [Rev B BSP](../../boards/pano_g2_rev_b/README.md).
The [PMC project](../../projects/pmc/README.md) owns the one source-build and
functional qualification entry point. It does not depend on a concrete
application project.

## Integrating the core

Instantiate `shared.pmc.core.PanoLabManagementCore` with an appropriate
native PHY, system clock frequency, nonzero unicast management MAC,
32-bit board/image/slot identities and a qualified logical slot list that
contains both recovery (0) and the running image. The verified G2
configuration uses 125 MHz sys, a native 32-bit system-side frame stream,
8-bit PHY-side MAC processing, one ARP entry and UDP 1234 for Etherbone.
No CPU, BIOS, ICMP, IGMP, independent application network stack, or
runtime PHY/MDIO register exposure is introduced.

The board owns clock/reset, physical PHY, approved slot mapping and the
reconfiguration handshake. Connect `reconfigure_request` and
`reconfigure_slot` to the board adapter; drive `reconfigure_ready` only
when it can accept a request. Do not treat the slot value alone as a command.
Synthetic qualification MACs and flash addresses are not deployment values.
The common interface does not expose raw flash or ICAP commands.

When `application_mac=None`, the optional L2 application path is absent.
A separate nonzero unicast application MAC enables `app_tx` and `app_rx`
in the system domain. Both are native
`stream.Endpoint(eth_phy_description(32))` streams: low byte first, contiguous
low-lane byte enable on the final beat, all four lanes on non-final beats,
valid/ready/first/last/error framing. Frames exclude preamble and FCS.
Receive delivery is bounded and cannot backpressure management; transmit
frames are committed before arbitration, and management receives priority at
frame boundaries. A new first beat abandons an incomplete prior transmit
frame. Application reset does not reset the PMC. A designated optional
`app_bus` window is independent of L2; it must supply a bounded address range
and finite completion, never whole-SoC access. See the contract for the
complete isolation and command semantics.

## Common host interface

The management bus is byte-addressed externally, native 32-bit Wishbone
internally, with a private 0x800-byte common page at zero.

| Byte address | Register | Access |
| --- | --- | --- |
| 0x00 | interface_version = 0x00010000 | read |
| 0x04, 0x08 | management_mac (high then low word) | read |
| 0x0c | board_id | read |
| 0x10 | image_id | read |
| 0x14 | image_slot | read |
| 0x18 | reconfigure (qualified logical slot) | full-word write |

Use `csr_csv()` to produce the native LiteX map consumed by CommUDP/CSRBuilder;
do not hand-maintain a second register map. Denied accesses acknowledge with
all-ones data, without side effects. Reconfiguration is not an authenticated
or confirmed operation response; check identity/version before a command and
verify reconnect and expected identity afterward. No blind retry.

## Regression contract

The seven test modules under `tests/` are discovered by the PMC project
qualification entry point. The complete suite includes 47 component tests
and three project-admission tests. Run the [single supported command](../../projects/pmc/README.md#one-command-functional-qualification)
before accepting changes. Do not substitute the successful simulation for
routed timing or physical acceptance. Application interface tests remain
PMC-owned even though a concrete qualification application is separate.
