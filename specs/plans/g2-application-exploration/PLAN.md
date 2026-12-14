# G2 application exploration

Planning / Draft revision 1. December 14, 2026 discussion capture. Candidate directions and checks are open for review.

## Motivation and candidate direction

Return to an ambitious application on the existing G2 lab. The first useful result should be a real hello-world, working prompt, or small interactive toy on the intended application path. A PC/XT-class design with a BRAM-only 128 KiB starting point and a 256 KiB option is the leading candidate. These are memory budgets to check against the complete design, including ROM, video and buffers. Fit and timing are unverified.

## Findings and alternatives

- The December 14 owner and peer discussion favored a direct application result over another counter suite or infrastructure campaign. Existing G2 and licensed ISE paths provide a starting point. The [BSP diagnostic evidence](../../../boards/pano_g2_rev_b/README.md#production-gmii-forwarded-clock-phase-correction-2026-12-10) covers PMC communication and clock phase on an exercised image. It provides no resource or timing result for these application candidates.
- For PC/XT, compare BIOS provenance and licensing, a ROM or console-first prompt, and an XTIDE or equivalent host-backed disk path if the chosen workload actually needs disk. Compare local video/input with virtual display, HID and host disk. A tiny interactive ROM workload could defer disk and richer BIOS integration. The prior review identified [PCXT-EGA MiSTer](https://github.com/MiSTer-devel/PCXT-EGA_MiSTer), [XTIDE Universal BIOS](https://www.xtideuniversalbios.org/) and its [serial drive option](https://xtideuniversalbios.org/wiki/SerialDrives) as reuse candidates, not proven G2 integrations. The LX150 has about 603 KiB total BRAM; a full 640 KiB conventional RAM design cannot fit entirely in BRAM even before video, ROM and other needs. A reduced 128/256 KiB profile needs a compatible BIOS/workload and synthesis confirmation; do not assume normal FreeDOS compatibility. Study text-mode CGA memory readback before full video streaming. Existing [Application architecture](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) and the [Virtual I/O discussion](../virtual-io-exploration/PLAN.md) provide context.
- MSX1 and Next186 are alternatives if upstream reuse, fit or a usable boot path is clearer. Amiga/Minimig, Mac Plus, PC-98, X68000 and PDP-11 remain exploration candidates. Their memory, peripheral, licensing and timing implications need separate evidence before selection.

**G2APP-01 · Illustrative.** A first visible application result.

```mermaid
flowchart LR
  A["Existing G2 lab"] --> B["Selected application and minimal I/O"] --> C["Usable prompt or interaction"]
```

The existing lab supports a selected application with only the I/O necessary for the first interaction.

## Open decisions and candidate review checks

Select the exact core and first interaction. Compare measured or documented BRAM needs against the selected device and state remaining fit risks. Identify legal firmware inputs, the shortest observable startup path and what would prove the interaction works. Any later volatile JTAG load requires separate hardware authorization.

## Exclusions

Slot 0 work, flash writes, and assumptions about DDR2, flash or ICAP are outside this first milestone. The other four discussions and existing infrastructure initiatives are independent. Add a prerequisite only if evidence for the selected application establishes one. This is the recommended first return point for discussion. The roadmap does not select an active initiative.
