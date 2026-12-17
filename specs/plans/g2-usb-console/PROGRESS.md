# G2 USB Console progress

## Status and provenance

Execution — Gate 2, R2 entry authorized; Gate 1 functional checkpoint passed with outstanding evidence deferred, not accepted as passed. Owner approved the exact published R6 directive and directed ChatGPT and Codex to execute on 2026-12-16. R1.1 accepted as executable baseline only: archived and independent simulations, abstract PMC diagnostic and actual licensed ISE vendor path verified; known register ambiguity and clean PMC MAP failure retained as required later corrections. M1 is not fully accepted; two physical functional sessions passed. The [PLAN](PLAN.md) controls architecture, requirements, acceptance and execution sequence.

## Authority and evidence

**Current approved directive — 2026-12-17.** Branch platform, commit 509c1441dfd60389c0e2550ece02e4a5ef07d397, path specs/plans/g2-usb-console/PLAN.md, SHA-256 1602a9ffe9bd44767cc52b4359537c1f00416a2a25ce490e8def4ca91fb5f369. Owner explicitly authorized writable RAM, no build-time microprogram initialization, plan revision publication and Gate 2 execution. Owner additionally directs remote application qualification through production interfaces with shared simulation/live test sequences. Prior Gate 1 evidence limitations deferred for progression, not passed. Previous approved plan 5f080861d9d13105ad660eca78c2348719cfad22, SHA-256 07e1284f4f58715211de0660f3bd9e56952d0f84e7d24baa89940d63e94b8cc1.

Original execution baseline `0a5abc74f028230720557bbbb28b3ab5dddaca19` (2026-12-16); original planning branch baseline `ecab23698804db33457661d9e05d3518df672e80`. Previous approval and evidence provenance are preserved in [HISTORY.md](HISTORY.md). Last assessed HEAD `3361abafb82b43cb9f18eb1e2d0b84b8b8eda755` (parent `f310b0dafa6d492e1b619f110230b452a5698084`): six intervening commits since R1.3 exit `db18e731ef52284ce2dd365001396a4d1c48d5a3` changed only host access-refresh recipe/tests, operations/evidence and roadmap/progress; the new PLAN change and subsequent policy/history/roadmap checkpoint are process-only. No product input, retained route, design, acceptance or physical authorization changed. Tooling/deployment evidence belongs to [docs/EVIDENCE.md](../../../docs/EVIDENCE.md).

The three original USB archive members are identified by exact hashes in PLAN.md §4. They remain owner-supplied ChatGPT Project inputs, not files in Git. ChatGPT directly verified the hashes and relevant clauses; Codex could not independently reopen the attachment. The original R1 limitation has been resolved for R2 through verified artifact import and independent Codex access (see HISTORY.md). Historical parent/final/draft precedence is retained for traceability; owner reopened implementation assumptions in R4 and proposed dispositions are explicit in PLAN §4.1. GitHub diagram rendering not yet independently verified. No other initiative's authority changes.

## Accepted rung evidence

Dated entries are preserved in [HISTORY.md](HISTORY.md).

- R1.1 — executable baseline accepted, with known register ambiguity and dependent MAP finding recorded.
- R1.2 — source-based electrical/startup design accepted for progression; physical evidence pending.
- R1.3a — register-stage functional simulation accepted.
- R1.3b — diagnostic and CDC functional simulation accepted.
- R1.3c — retained deskew route `1797511467916322771` and hazard evidence accepted for volatile R1.4 entry; non-hazard margins deferred to R7/M6, no board acceptance. See [HISTORY.md](HISTORY.md#r13-exit--accepted-for-volatile-r14-entry-2026-12-17).

## R1.4 functional checkpoint — 2026-12-17

Two independently initialized sessions on identical SRAM artifact 8dd7760ba78782a22b588c7e69428ca6ce79983aea94fdbb820c6057de1fb7a3 passed hub-held and released ID/Scratch, restart, relative clock counts and digital trace capture. All 27 simulation checks passed. Original failures and corrective routes preserved in HISTORY.md; raw physical evidence and candidate manifests retained locally in build/g2usb-execution/r1.4/publication-evidence/; repository commit interface refused generated evidence paths (PROTECTED_OR_GENERATED_PATH). Published HISTORY contains hashes and results; raw logs not published. Owner authorized SRAM test and hub release despite incomplete timing/electrical evidence, then directed publication and Gate 2 progression. Outstanding: complete hazard coverage, independent clock/analog/electrical evidence, strictly bracketed PMC response during unavailable interval. No hub enumeration. No full M1 acceptance claimed. Board remains live with hub permit asserted.

## R2 component checkpoint — 2026-12-17

Writable store source 22d1d8cb07139b42a4310976d9eac7e1d94df128 published. Independent test: python3 -B projects/g2-usb-console/tests/test_microcode_store.py PASS two 2048x18 readback/compare/fetch passes, running rejection, interruptions, mismatch, release interlocks, halt, stopped clock, reset and generation saturation. Component only; integration, physical RAM mapping, actual application aperture and USB engine pending. Loader generation saturates at 16383 uploads; no wrap. No FPGA change.

Owner directs functional completion before resource optimization. Concurrent direct foundation reports four regression PASS; preliminary Yosys 4369 LUT, 2085 FF, 3 RAMB16BWER, 9 RAM32M; not vendor fit or resource acceptance. Source candidate uncommitted; publication pending review.

## Next action

R2: implement split/Single-TT scheduling, SOF and speed-aware admission, PING/NYET, then operational adapter and remaining M2 qualification. Resource excess is recorded, not a functional development stop. No vendor route before functional simulation.
