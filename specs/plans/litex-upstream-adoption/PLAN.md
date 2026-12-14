# LiteX upstream adoption

Planning / Draft revision 2. December 14, 2026 discussion capture. Candidate directions and checks are open for review.

## Motivation and candidate direction

Use stock LiteX for new applications when the native entry points suffice. Keep stable G2 pinned products on their demonstrated baselines. Make PMC a candidate hardware profile rather than a universal component, while preserving the existing G2 v1 wire and seven-word CSR ABI. Other targets can use native generated maps and trusted artifact binding without claiming v1 identity.

## Findings and alternatives

- [Source standard](../../PANOLAB_SOURCE_AND_PROJECT_ARCHITECTURE.md), [registry](../../../third_party/registry.toml), and [resolver](../../../shared/source_registry.py) govern current imports. PMC and PRP select pristine LiteX/LiteEth and official Migen. Historical Rescue overlays remain with their provenance and licenses. The five-file Boards import contains G2 only. The exact upstream pin contains KV260. The earlier source review found the relevant bench files unchanged between LiteX [pin afed6623](https://github.com/enjoy-digital/litex/tree/afed66238638fac1d1e13c3edd6568cdccea5356) and [reviewed HEAD 4d39044](https://github.com/enjoy-digital/litex/tree/4d39044c2398ce36c4dda8f281cfe66615d8fe0a).
- At that HEAD, [setup](https://github.com/enjoy-digital/litex/blob/4d39044c2398ce36c4dda8f281cfe66615d8fe0a/litex_setup.py) supports update, tag and freeze. Its [repository selection](https://github.com/enjoy-digital/litex/blob/4d39044c2398ce36c4dda8f281cfe66615d8fe0a/litex_repos.py) pins official Migen to `4c2ae8dfeea37f235b52acb8166f12acaaae4f7c`, older than G2 PMC's `22514969d921d4d9fc22ff9fb1497ca2a11eda37` and reviewed official tip `bffbdd59d869107f1a6fa3ac1874d08ede1adbc5`. Compare full official checkout plus resolved build inputs with the existing selective importer. Capture dirty state, Python/tool versions and artifact digests for replay. Keep an offline source cache and one active development environment. Avoid permanent branch-tip qualification or another resolver.
- Reuse native CLI, MCP, [HW CI](https://github.com/enjoy-digital/litex_hw_ci/tree/4087f10ac66e08bdb1a12f963647db2f2e49cf17), build reports and bundles where they fit. Importable MCP source alone did not establish SDK or command availability in the reviewed environment. Native MCP can execute target scripts and state-changing captures. The Manager registers explicit routes. The existing [lab architecture](../../../docs/ARCHITECTURE.md) still owns authenticated execution, job evidence, isolated ISE, artifact handoff and programming authority. Trusted-host SSH replay does not replace those controls.
- Compare native tools alone, optional PMC with documented host bindings, and universal PMC. The [PMC contract](../../PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) protects G2 admission, application isolation, lease lifecycle and reload semantics. Reuse proven pieces where valuable. Require evidence before replacing any path or preserving it as a requirement for all targets.

**LXA-01 · Illustrative.** Native tools within lab boundaries.

```mermaid
flowchart LR
  A["Authorized bench session"] --> B["Native LiteX tools"]
  A --> C["Manager and isolated ISE worker"]
```

Native tools serve the bench. Managed execution and licensed work retain their existing authority boundaries.

### Reviewed upstream deltas and setup policy

December 14 comparisons count commits reachable only upstream from the selected pin. They are historical observations, with no proposed automatic upgrades.

| Component | Reviewed upstream point and relevant delta |
| --- | --- |
| LiteX | [4d39044](https://github.com/enjoy-digital/litex/commit/4d39044c2398ce36c4dda8f281cfe66615d8fe0a), 48 ahead of afed6623, no pin-only commits. Zynq BIOS/libxil and timing changes. MCP, client/server, CSR builder, DevMem, simulator and bundle/remote-build paths compared unchanged. |
| LiteEth | [2530a2e](https://github.com/enjoy-digital/liteeth/commit/2530a2e31fcf79269d2abed1b3888d3ab5413b3a), 12 ahead of a54c730c, no pin-only commits. IPv4 Don't Fragment, PHY changes and RoCEv2. Etherbone reply source unchanged. |
| Migen | Official [bffbdd59](https://git.m-labs.hk/M-Labs/migen/commit/bffbdd59d869107f1a6fa3ac1874d08ede1adbc5) is 44 ahead of setup's pin, and 11 ahead of PMC's pin. The PMC pin is 33 ahead of setup. Rescue's GitHub move-marker pin is a distinct legacy reference. |
| LiteX-Boards | [1a13586](https://github.com/litex-hub/litex-boards/commit/1a13586e8e176ef6edc3e1830a2f31e0e764a0b1), 20 ahead of 2ccda127, no pin-only commits. Both G2 and KV260 target and platform files compare byte-identical. |
| LiteScope / LiteSPI | [1ed85cb](https://github.com/enjoy-digital/litescope/commit/1ed85cb16d9a4c2d1f682d2654a6a4762e2ce308) and [195be99](https://github.com/litex-hub/litespi/commit/195be99b09bb9bf9fbadc49c899cd12762a770ec), one README-only commit ahead each. |
| LiteDRAM | [17c5b51](https://github.com/enjoy-digital/litedram/commit/17c5b519091b4b13e53b3df00c9be17f70139ecd). No PMC dependency or registry pin. KV260's stock target uses PS DDR. |

Candidate policy is standard LiteX setup and ordinary `project.toml` ownership for new apps, with resolved origin/SHAs, dirty state, interpreter/tool versions, output digests and equivalent replay captured for qualification. `--update` follows repository selection, `--tag` applies where supported, and `--freeze` records origins and SHAs. This would need a scoped change to the current import policy. Retain the resolver for products using its reviewed closure. Rescue overlays include revision reporting in [LiteX build tools](../../../third_party/litex/afed6623/src/litex/build/tools.py), [LiteEth protocol/FIFO changes](../../../third_party/liteeth/a54c730c/upstream.toml), and [Migen write-only memory lowering](../../../third_party/migen/e19524c9/upstream.toml). An actual dependency checkout already supplies its own Git revision. The enclosing-repository SHA issue in exported trees is a low-priority upstream candidate without an active reproducer.

### PMC compatibility and native bench composition

The [register bank](../../../shared/pmc/registers.py) has version at `0x00`, MAC high/low at `0x04/0x08`, board/image/slot at `0x0c/0x10/0x14`, and reconfigure at `0x18`. Full-word qualified writes only, with slot zero recovery and current-slot reload. The reserved page is `0x800` bytes. The default app timeout is 1,024 cycles (about 8.2 µs at 125 MHz) with quarantine until PMC reset. Optional 32-bit L2 grants management priority at frame boundaries. A seven-word ABI does not supply a boot epoch or equivalent network lifecycle. Keep G2 v1 DHCP, discovery, isolation and reconfiguration behavior where relied on. Use generated maps and trusted image provenance for other targets. A synthetic v1 MAC or inert reconfigure CSR would misstate support.

Compare stock KV260 tools through AXI/Wishbone and a narrow PS MMIO aperture, a PS UDP implementation only if a real legacy client needs one, and native hardware PMC on a platform with a PL PHY. Full PL reload invalidates PL-backed state even with a surviving PS network service. Upstream HPM0 default CSR base is `0xa0000000`. [DevMem](../../../third_party/litex/afed6623-pristine/src/litex/tools/remote/comm_devmem.py) takes native 32-bit physical offsets and incrementing reads. Its TCP greeting does not negotiate that base, and pinned MCP omits `RemoteClient.base_address`. Verify the physical map or bind an explicit client adapter. UIO map selection differs from physical mmap and would require a small backend if needed. LiteScope needs fixed-address reads. The server can issue repeated singles for DevMem. CSV mode and aperture checks alone provide no per-register policy.

- [Native MCP](../../../third_party/litex/afed6623-pristine/src/litex/tools/litex_mcp.py) registers typed stdio tools through the SDK. A register call flows through `LiteXMCPTools`, CSRBuilder and RemoteClient to TCP RemoteServer, then the selected backend. CSR CSV maps bus words; analyzer CSV maps captured signal layouts. `litex_check` reads identifier memory and times eight reads, using scratch if present. It supplies neither freshness nor authorization. G2 common CSV lacks identifier memory. The inspected dev Python imported LiteX MCP from the full checkout under `/opt/panolab/litex/upstream` (LiteX afed6623, Migen e19524c9, unlike the selected PMC Migen pin), but lacked the MCP SDK and both MCP/server commands on PATH. The full Boards checkout contains KV260. No MCP server or physical bench connection was started. The [upstream bench study](https://enjoy-digital.github.io/posts/litex-agents-bench/) reports agent experiments with existing shell and MCP tooling; local agent MCP is optional, not a prerequisite for using native tools.
- `LiteXMCPTools` methods can run without the SDK and accept a client factory. The [Manager](../../../docker/control/mcp/main.go) has explicitly registered tools and no inspected general MCP pass-through. Use approved `dev_exec` with native tools for ChatGPT and CLI or bound stdio for Codex. Consider a typed projection only for repeated needs. Bind endpoint, map and operation. Capture configures and drains CSRs, console reads consume bytes, and sequences batch operations without atomicity. `--allow-write` gates selected calls and explicit load/flash arguments. Arbitrary target/job/connect paths require process-level confinement.
- Native MCP jobs keep process handles and logs, with polling, wait and stop. The [managed launcher](../../../agent/launcher.py) persists scoped job status and native session results across requests. No automatic wake event was demonstrated. Native [bundles](../../../third_party/litex/afed6623-pristine/src/litex/build/bundle.py) and [remote build](../../../third_party/litex/afed6623-pristine/src/litex/tools/litex_remote_build.py) support trusted-host SSH/SCP replay. They do not supply [ISE worker](../../../docker/ise14/mcp/main.go) admission, isolated licensing or separate programming authority.

The reciprocal review withdrew a common host library and cross-target counter suite as prerequisites. Existing BIOS, counter and analyzer fixtures can answer narrow bring-up questions. A real application and demonstrated gap should justify new shared code. Retain active G2 pins, and run only affected existing ABI, functional, staging and routed checks when their inputs change.

## Open decisions and candidate review checks

Decide whether new applications can follow standard setup and record resolved provenance outside the existing vendored closure. Compare equivalent artifact inputs and behavior before retiring anything. Identify a real task needing typed MCP or a small upstream fix. [Multi-target lab](../multi-target-lab/PLAN.md) owns target binding and UDP concurrency. [KV260 and x86 exploration](../kv260-x86-exploration/PLAN.md) provides a possible consumer.

## Exclusions

No dependency upgrades, specification edits, G2 migration, unrestricted raw network access, custom relay or framework in this draft.
