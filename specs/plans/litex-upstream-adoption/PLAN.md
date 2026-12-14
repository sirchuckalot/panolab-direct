# LiteX upstream adoption

Planning / Draft revision 1. December 14, 2026 discussion capture. Candidate directions and checks are open for review.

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

## Open decisions and candidate review checks

Decide whether new applications can follow standard setup and record resolved provenance outside the existing vendored closure. Compare equivalent artifact inputs and behavior before retiring anything. Identify a real task needing typed MCP or a small upstream fix. [Multi-target lab](../multi-target-lab/PLAN.md) owns target binding and UDP concurrency. [KV260 and x86 exploration](../kv260-x86-exploration/PLAN.md) provides a possible consumer.

## Exclusions

No dependency upgrades, specification edits, G2 migration, unrestricted raw network access, custom relay or framework in this draft.
