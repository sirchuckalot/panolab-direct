# PanoLab Direct

A rootless Docker FPGA development laboratory on the owner's Linux laptop.
It provides a modern HDL and firmware environment, authenticated MCP, scoped
source and container operations, and an isolated licensed Xilinx ISE 14.7
worker. The reference target is the Pano Logic G2 Rev B (XC6SLX150-2-FGG484).

| Start here | Purpose |
| --- | --- |
| [Architecture](docs/ARCHITECTURE.md) | Operating baseline, ownership, trust boundaries and open qualifications |
| [Installation and operations](docs/GETTING_STARTED.md) | Installation, development, verification, maintenance and recovery |
| [Engineering sessions](AGENTS.md) | Binding session, repository ownership and commit rules for ChatGPT and Codex |
| [Managed launcher](agent/README.md) | Job admission, result records and activation |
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

The [system specification](specs/PANOLAB_DIRECT_v1_0.txt) covers the CPU-less
application. The [boot and recovery standard](specs/PANOLAB_RESCUE_V1.md)
is the normative specification for [Anchor](projects/anchor/README.md),
the active boot, recovery and deployment product.
[Rescue](projects/rescue/README.md) is frozen engineering history, and
[stock-device research](research/pano-stock/README.md) records a separate
physical investigation. The [license index](LICENSES/README.md) identifies
PanoLab and upstream terms.
