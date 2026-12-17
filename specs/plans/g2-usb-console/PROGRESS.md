# G2 USB Console progress

## Status and provenance

Execution — Gate 1, R1.4 blocked on first volatile SRAM configuration (R1.1–R1.3 accepted for progression; no M1 physical acceptance). Owner approved the exact published R6 directive and directed ChatGPT and Codex to execute on 2026-12-16. R1.1 accepted as executable baseline only: archived and independent simulations, abstract PMC diagnostic and actual licensed ISE vendor path verified; known register ambiguity and clean PMC MAP failure retained as required later corrections. M1 is NOT accepted; no physical qualification. The [PLAN](PLAN.md) controls architecture, requirements, acceptance and execution sequence.

## Authority and evidence

**Current approved directive — 2026-12-17 (owner-authorized process-only revision).** Branch `platform`, commit `5f080861d9d13105ad660eca78c2348719cfad22`, path `specs/plans/g2-usb-console/PLAN.md`, SHA-256 `07e1284f4f58715211de0660f3bd9e56952d0f84e7d24baa89940d63e94b8cc1`. Owner decision: “STEP 1 — Owner-authorized process change set (no design, engineering or requirement changes)” and “Owner approval for that PLAN.md edit: record the new commit, path and SHA-256 in PROGRESS.md.” Execution remains authorized but explicitly paused after publication until owner confirms board power cycle. All existing physical authorization limits remain; no flash, ICAP, unauthorized media writes or engineering progression during this change set.

Original execution baseline `0a5abc74f028230720557bbbb28b3ab5dddaca19` (2026-12-16); original planning branch baseline `ecab23698804db33457661d9e05d3518df672e80`. Previous approval and evidence provenance are preserved in [HISTORY.md](HISTORY.md). Last assessed HEAD `5f080861d9d13105ad660eca78c2348719cfad22` (parent `f310b0dafa6d492e1b619f110230b452a5698084`): six intervening commits since R1.3 exit `db18e731ef52284ce2dd365001396a4d1c48d5a3` changed only host access-refresh recipe/tests, operations/evidence and roadmap/progress; the new PLAN change is process-only. No product input, retained route, design, acceptance or physical authorization changed. Tooling/deployment evidence belongs to [docs/EVIDENCE.md](../../../docs/EVIDENCE.md).

The three original USB archive members are identified by exact hashes in PLAN.md §4. They remain owner-supplied ChatGPT Project inputs, not files in Git. ChatGPT directly verified the hashes and relevant clauses; Codex could not independently reopen the attachment. The original R1 limitation has been resolved for R2 through verified artifact import and independent Codex access (see HISTORY.md). Historical parent/final/draft precedence is retained for traceability; owner reopened implementation assumptions in R4 and proposed dispositions are explicit in PLAN §4.1. GitHub diagram rendering not yet independently verified. No other initiative's authority changes.

## Accepted rung evidence

Dated entries are preserved in [HISTORY.md](HISTORY.md).

- R1.1 — executable baseline accepted, with known register ambiguity and dependent MAP finding recorded.
- R1.2 — source-based electrical/startup design accepted for progression; physical evidence pending.
- R1.3a — register-stage functional simulation accepted.
- R1.3b — diagnostic and CDC functional simulation accepted.
- R1.3c — retained deskew route `1797511467916322771` and hazard evidence accepted for volatile R1.4 entry; non-hazard margins deferred to R7/M6, no board acceptance. See [HISTORY.md](HISTORY.md#r13-exit--accepted-for-volatile-r14-entry-2026-12-17).

## R1.4 session 1 — configuration failure, 2026-12-17

- Plan basis: “verify the selected bitstream hash, use the existing documented native OpenFPGALoader path for read-only detect and SRAM load.” Entry checkpoint published `db18e731ef52284ce2dd365001396a4d1c48d5a3` (R1.3 accepted). Exported ISE 1797511467916322771 via standard design.bit:export, 4,222,241 bytes, verified development SHA-256 `f2470fd0473e3ab20a83ec4bb04806c3c23dbfcaf0723bfcccd46b882f87cfc3`. Native installed OpenFPGALoader v1.2.0, 750 kHz, detect PASS XC6SLX150 normalized 0x0401d093, IR6. Bounded 254-address native Etherbone probe of previously authorized candidate subnet returned one PMC responder, existing Slot 0; no diagnostic MAC conflict observed among responding PMCs (not comprehensive LAN MAC inventory). Private addresses remain in ignored logs.
- At 13:37:06 UTC, exactly one authorized `openFPGALoader -b pano_g2_rev_b --cable xilinxPlatformCableUsb --pid 0x000d --probe-firmware /run/panolab-usb/xusb_emb.hex --freq 750000 --write-sram build/ise-artifacts/1797511467916322771.bit` attempt. Transfer reached 100%, but reported `ir: 1 isc_done 0 isc_ena 0 init 1 done 0`, `Error: Failed to program FPGA: Pano G2 SRAM configuration INIT/DONE/IR check failed`, exit 1. A separate read-only STAT at 13:38:27 UTC returned 0x0301, DONE=0, INIT_B=0, GWE=0, GTS_CFG_B=0, GHIGH_B=0, ID_ERROR=0, CRC_ERROR=1, DEC_ERROR=0, SWWD=0. This is an actual configuration CRC failure, not evidence of a USB register/logic defect. Consistent with previously documented intermittent Spartan-6 configuration failure; root cause unproven. No subsequent load, flash write, ICAP, hub release, USB register operation or physical session acceptance. Running FPGA application unavailable at observed STAT; flash untouched.
- Private evidence under `build/g2usb-execution/r1.4/`: session1-load.log SHA-256 `7e37c45a8837674ae77360936adaa53114742f088f80917ee5cc22023f33c8b8`; session1-status.log `21bf3c5c7e765cfc6d2e9c64632c74cd5a7d5964aed2d7e3950958cff0819590`; preload-discovery.json `efc8cfba94e3d409f1b711b8e40e9ad2203babc8d48cf49daaa4b62c6c690984`. Discovery script `f2813f9e0bf7666fb2201358855ab0760b99066c8eae40d968f9a7312479b4ff`. R1.3 offline acceptance unchanged. First physical attempt failed; zero completed hardware sessions.
- Decision: stop affected R1.4 and retain evidence. Do not blindly replay SRAM load, change design, alter timing constraints or reopen vendor interface. Established recovery for this observed configuration failure is owner-local board power cycle; remote agents cannot physically perform it. After owner confirms power cycle, verify normal boot/status before any further bounded SRAM attempt under existing authorization. Preserve all failed attempts. No intervening design changes at that checkpoint.

## Next action

Owner power-cycles the Pano G2 and confirms. Stop until confirmation; then verify normal boot/status and continue R1.4 under the approved PLAN and recorded SRAM-only authorization using the exact accepted bitstream. No flash, ICAP, rebuild or unrelated operation.
