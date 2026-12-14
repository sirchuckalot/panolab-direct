# Multi-target lab

Planning / Draft revision 1. December 14, 2026 discussion capture. Candidate directions and checks are open for review.

## Motivation and candidate direction

Use explicit per-target bindings and native clients. A small lab-private dict or TOML inventory can enroll stable physical aliases. Keep runtime endpoint and simulator bindings ephemeral. One source checkout and source writer can coexist with independent runtime processes. There is no global active target.

## Findings and alternatives

- Distinguish alias, board type, endpoint, design/project, build and artifact digest, live image, CSR map, run, generation, session and job. Enroll expected management MAC and network locator plus the JTAG host/cable serial or approved physical port and chain position, or the PS loader binding. Two units loaded with the exact same compiled PMC MAC need unique per-unit images or isolated network domains. MAC and IP do not authenticate a device. Correlate target/run and generation with image/map digests and existing job records. See [Host Interface](../../PANOLAB_HOST_INTERFACE_MINIMAL_SOFTWARE_ARCHITECTURE_V1_0_FINAL.txt), [PMC registers](../../../shared/pmc/registers.py), [JTAG enrollment](../../../host/jtag-detect.py), and [launcher](../../../agent/launcher.py).
- Pinned [LiteX MCP](https://github.com/enjoy-digital/litex/blob/afed66238638fac1d1e13c3edd6568cdccea5356/litex/tools/litex_mcp.py) holds one current bus/map. Separate sessions can share a source build, while simulators need distinct run IDs, writable output directories and UART TCP ports. [Stock simulation](../../../third_party/litex/afed6623-pristine/src/litex/tools/litex_sim.py) hardcodes TAP0 for Ethernet. Separate network contexts matter if concurrent Ethernet simulation needs that name. Upstream [HW CI](https://github.com/enjoy-digital/litex_hw_ci/blob/4087f10ac66e08bdb1a12f963647db2f2e49cf17/AGENTS.md) leaves inventory local. Keep [labgrid](https://labgrid.readthedocs.io/en/stable/overview.html) as an option if distributed resource allocation becomes necessary.
- Source inspection confirms [LiteEth PR 220](https://github.com/enjoy-digital/liteeth/pull/220) is in the [pinned Etherbone path](https://github.com/enjoy-digital/liteeth/blob/a54c730c323f271e5b5a33d48df54f6ce2d58c0a/liteeth/frontend/etherbone.py). It replies to the requester's port, and [PMC admission](../../../shared/pmc/admission.py) checks Etherbone's destination port without requiring a fixed source port. [CommUDP](../../../third_party/litex/afed6623-pristine/src/litex/tools/remote/comm_udp.py) still binds the service port locally and discards reply peer information. Consider an upstream optional ephemeral local port, peer and correlation validation, and a legacy default for pre-fix images. This is unimplemented in the reviewed host client. Serialize stock access until concurrency is needed. Use the existing local TCP bridge for TCP clients. UDP/IP can route with a return path. Generic LiteEth supports gateway/netmask, while current PMC omits routing. Consider a gateway only for a demonstrated need.
- Host validation can reject mismatches before dispatch. It does not make a subsequent write atomic or detect arbitrary same-image reloads. Follow trusted routes, bind the live peer and authorized image/map before mutation, fence known reloads, and withhold writes when freshness is uncertain. Raw Etherbone provides no authentication. Avoid blind mutation retries and retries of destructive reads.
- The [G2 BSP evidence](../../../boards/pano_g2_rev_b/README.md#production-gmii-forwarded-clock-phase-correction-2026-12-10) records 52 digital simulation tests, a nominal 4 ns Rev B GTX phase correction, and 1,000 randomized physical reads without retries on the diagnostic image. These are different evidence levels. The phase result is not full timing closure.

**MTL-01 · Illustrative.** Explicit session binding.

```mermaid
flowchart LR
  A["Alias or simulator run ID"] --> B["Endpoint and expected image/map"] --> C["Bound native session"]
  D["Reload or run replacement"] --> E["Invalidate old binding"]
```

Each session has an explicit endpoint and expected image/map. Reload or run replacement invalidates stale bindings when observed.

## Open decisions and candidate review checks

Compare one serialized owner, independent client sockets, and explicit Manager bindings only if direct multi-target use warrants them. Check two simultaneous same-design simulators, then two same-profile boards when available. Include swapped binding rejection before requested reads/writes, same-endpoint simulator restart, and independent UDP source ports with wrong-peer and delayed-reply checks. Compare one common workload by logical outcomes and sequence timing in local cycles. Allow different transports and ABIs. Report STA and physical phase evidence separately. [LiteX upstream adoption](../litex-upstream-adoption/PLAN.md) owns tooling policy, while this discussion owns target and run selection.

## Exclusions

No mandatory inventory service, lease coordinator, database, custom protocol, wire target ID, FPGA TCP stack, hardware action, or prerequisite for the first G2 app.
