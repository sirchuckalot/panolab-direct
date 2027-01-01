# PanoLab Direct

A rootless Docker FPGA development laboratory on the owner's Linux laptop.
It provides a modern HDL and firmware environment, authenticated MCP, scoped
source and development operations, and an isolated licensed Xilinx ISE 14.7
worker. The reference target is the Pano Logic G2 Rev B (XC6SLX150-2-FGG484).

## What works today

- **A Pano G2 on the network:** the PMC identifies and watches the running design over Ethernet, without a CPU.
- **USB on the Pano G2:** keyboard, mouse, gamepad and drive, with [usb_hid_host](https://github.com/sirchuckalot/usb_hid_host).
- **[MiSTeward](https://github.com/sirchuckalot/misteward)**, the service core that runs MiSTer cores without an ARM. On the
  board it lists the files of a USB drive.
- **MiSTer's Pac-Man core**, [unchanged](projects/mister/README.md): MiSTeward loads it from a simulated USB drive through the
  real USB core. In simulation only so far.
- **Play it from another computer:** the [viewer](projects/virtual_io/README.md) shows the picture in a window and sends the
  keys back, over SSH. In simulation only so far.

**Now:** the same viewer with the Pano G2 instead of a simulation. See the [roadmap](ROADMAP.md).

**Branches:** `main` is the last finished step. `applications` is where the work happens. All other branches are history.

## Working laboratory

Agents use the existing authenticated development interface to compile,
simulate and test inside the single modern container. Work in `/repo`;
generated outputs and experiments belong in Git-ignored `/repo/build`.
The owner-selected Xilinx USB profile forwards the physical programmer
and private firmware into dev without disabling normal agent execution.
Stock openFPGALoader and fxload, LiteX/Migen, Yosys, Verilator, Icarus,
native C/C++ and RISC-V tools are available; the licensed ISE 14.7 worker
remains separate. See [USB operation](docs/GETTING_STARTED.md#modern-container-jtag-source-and-owner-local-qualification)
and [engineering policy](AGENTS.md#owner-directed-transparent-usb-access-2026-12-07-utc).
Routine development does not require a Docker rebuild or owner terminal
intervention. Physical recovery remains a separately verified capability.
The [native Pano G2 Rev B board-support development baseline](boards/pano_g2_rev_b/spi_bridge/README.md)
has completed operational qualification through Gate G, pending independent
review and unified-image installation; the currently installed loader remains stock.

| Start here | Purpose |
| --- | --- |
| [How the Pano G2's pins were fixed](boards/pano_g2_rev_b/PINS.md) | The timing problems of its Ethernet and USB pins, and what solved them |
| [Roadmap](ROADMAP.md) | Where PanoLab and MiSTeward are going. The only roadmap |
| [Architecture](docs/ARCHITECTURE.md) | Operating baseline, ownership, trust boundaries and open qualifications |
| [Installation and operations](docs/GETTING_STARTED.md) | Installation, development, verification, maintenance and recovery |
| [Engineering sessions](AGENTS.md) | Binding session, repository ownership and commit rules for ChatGPT and Codex |
| [Managed Codex execution](docs/GETTING_STARTED.md#managed-codex-execution) | Native instructions, execution and result retrieval |
| [Vendor API](docs/TOOLCHAIN_MCP_CONTRACT.md) | Five persistent worker operations and control-plane adapters |
| [Engineering milestone ledger](docs/EVIDENCE.md) | Chronological significant changes, exact commits, verified results and limits |
| [Source and project standard](specs/PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md) | Ownership, dependencies, source closure, provenance and licensing |

The [PMC qualification project](projects/pmc/README.md) is the CPU-less
source-build and single functional regression entry point for the reusable
[management core](shared/pmc/README.md), including the owner-approved R5
reference timing and R6 resource/performance disposition, R7 preliminary
engineering acceptance, and independent audit/physical qualification limits. The separate
[loopback qualification application](projects/pmc_loopback/README.md)
consumes the PMC without becoming a dependency of it.

The [PRP qualification project](projects/prp/README.md) is the canonical source, build and regression entry point for recovered PRP checkpoints; generated fixtures remain private outputs, not source trees.

The [PRP gate and revision execution plan](specs/PANOLAB_PRP_GATE_AND_REVISION_EXECUTION_PLAN_V1_0.txt)
was the roadmap for the nine PRP engineering gates. It is history now, see the [roadmap](ROADMAP.md).
The [PRP v1.0 specification](specs/PANOLAB_REFERENCE_PLATFORM_V1_0.txt) is the
owner-directed implementation and acceptance authority for the `prp` branch,
which inherits PMC revision `c1216032cc4bbb9a7807cdfcb8cb871548cd61d6`.
The unchanged owner inputs are available in `specs/`: [PanoLab Direct](specs/PANOLAB_DIRECT_owner_input_v1_0.txt),
[PMC](specs/PANOLAB_PMC_MINIMAL_HARDWARE_ARCHITECTURE_V1_0_FINAL.txt),
[Application](specs/PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt),
[Host Interface](specs/PANOLAB_HOST_INTERFACE_MINIMAL_SOFTWARE_ARCHITECTURE_V1_0_FINAL.txt),
[Virtual I/O](specs/PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt),
and [trusted-component rebaseline](specs/PANOLAB_PMC_TRUSTED_COMPONENT_REBASELINE_DIRECTIVE.txt).
The inherited [PMC implementation contract](specs/PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md)
governs its implemented interfaces, including the 32-bit application frame port.
PRP is implementation-only; the older owner inputs are retained as supplied,
not revised or used to reopen accepted PMC integration decisions.

The [system specification](specs/PANOLAB_DIRECT_v1_0.txt) is the existing
concise CPU-less laboratory baseline, distinct from the full owner input above. The [boot and recovery standard](specs/PANOLAB_RESCUE_V1.md)
is the normative specification for [Anchor](projects/anchor/README.md),
the active boot, recovery and deployment product.
[Rescue](projects/rescue/README.md) is frozen engineering history, and
[stock-device research](research/pano-stock/README.md) records a separate
physical investigation. The [license index](LICENSES/README.md) identifies
PanoLab and upstream terms.
