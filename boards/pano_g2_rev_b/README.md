# Pano Logic G2 Rev B — Board Support

Hardware: Spartan-6 XC6SLX150-2-FGG484. The exact upstream
[platform](../../third_party/litex-boards/2ccda127/src/litex_boards/platforms/pano_logic_g2.py)
and [reference target](../../third_party/litex-boards/2ccda127/src/litex_boards/targets/pano_logic_g2.py)
retain their original BSD license and provenance.

`bsp.py` owns physical board adaptation: PHY-reference clock and reset
(`RescueClock` is the existing clock helper, not a Rescue project dependency),
synchronized recovery button, aligned ten-pin receive capture and RX_ER
propagation, historical Ethernet timing groups, existing transmit I/O
register packing, and Spartan-6 ICAP adaptation. The board owns the logical
slot lookup and approved physical mapping. The shared PMC contains no
Spartan-6-specific primitives.

The [PMC qualification project](../../projects/pmc/README.md) records the
verified routed reference baseline. Physical startup, link transitions,
external electrical margins, flash and recovery are not qualified. The
frozen [Rescue project](../../projects/rescue/README.md) remains unchanged.

## Reusable board engineering baseline

The owner-directed [reusable BSP policy](../../AGENTS.md#owner-directed-reusable-board-engineering-baseline-2026-12-04)
applies before application elaboration. The BSP owns the physical integration
of the unchanged shared PMC, including clock/reset, Ethernet capture,
placement, ICAP and applicable timing checks. Image/slot identity, factory
management MAC, optional application MAC and verified physical slot mapping
are explicit build inputs, not hardcoded board data. Reuse the common
integration rather than duplicating it in applications. Each new routed image
still needs the applicable mandatory PMC timing and path coverage.

### PRP experimental knowledge (2026-12-04)

The following findings are from the private, non-deployable PRP candidate
derived from the published PMC baseline. They are not a claim that the
candidate code is already in this published tree or physically accepted.
Retain the implementation and exact evidence in the private engineering
workspace until the applicable gate publication boundary.

* Target: Rev B, XC6SLX150-2-FGG484, ISE 14.7, 125 MHz reference/system
  clocks; preserve inherited 2 ns RX input setup/valid window, 8 ns fastest
  TX clock, GMII/MII output analyses and historical duty-cycle checks.
  The RX_ER capture region SLICE_X26Y20:SLICE_X27Y22 is the provisional
  reusable solution. A single fixed LOC at X27Y22 fixed RX but introduced
  three 125 MHz management setup violations; do not repeat that trial
  without new evidence.
* With the region applied from the outset, both Slot 0 fixtures
  (jobs 1796420010578787834 and 1796419721011194879) and the first combined
  Slot 1 fixture (1796421782491892885) passed all four reference timing
  views. RX setup margins were +0.003, +0.002 and +0.004 ns respectively;
  all ten RX inputs and five MII outputs were covered in the applicable
  views. These narrow margins are not measured physical operating margins.
  Slot 0 ICAP fixture also covered all 17 2 ns launch-route constraints
  (maximum 1.926 ns); the Slot 1 fixture had ICAP inhibited.
* The private common management attachment is
  `attach_g2_management` in `bsp.py`; it applies the board-level
  constraints and instantiates the unchanged shared PMC. Its packaging
  refactor regenerated both Slot 0 fixtures equivalently apart from
  timestamps; Slot 1 also changed only the generated hierarchy prefix
  (verified by exact prefix normalization). That is source equivalence,
  not proof that a newly routed image has the same placement or slack.
* The video adaptation uses **G2 main DVI**, not SP605 physical pinout or
  the G2 micro-HDMI connector. Reference: owner-provided
  [Tom Verbeure G2 source archive](https://github.com/tomverbeure/panologic-g2),
  `spinal/Pano.ucf`, `spinal/src/main/scala/pano/ChrontelPads.scala`
  and `spinal/sw/dvi.c`. All 20 used pins match the reference:
  reset C15, clock E14/F15, V/H/DE C16/F12/F14, D[0:11]
  D17 A14 A15 A16 A17 A18 D14 B14 B16 B18 E16 D15,
  common I2C SCL/SDA E8/D9. Reference LVCMOS33, FAST and DRIVE=24
  apply to DVI outputs; I2C is open drain.
* Reuse native LiteX video streams, timing generator, color bars,
  PLL and DDR primitives. The SP605 target is a component-integration
  reference only. The G2-specific 12-bit DDR packing and quadrature
  forwarded clock follow the G2 reference. The candidate's single
  800x600@60Hz mode uses 40 MHz; the low-frequency CH7301 settings are
  adapted for native active-high sync. Historical software writes both
  0x75 and 0x76; the candidate's 0x75 is a synthetic qualification input,
  not verified actual main-DVI transmitter identity. Actual chip variant,
  address, reset/pull-up behavior, electrical timing including both DDR
  edges and receiver/PCB margins remain unqualified.
* The board-only video fixture (1796421447445875206) passed reported
  static timing with all 17 DDR cells verified in the routed netlist.
  The only new timing exception is the named asynchronous video PLL
  reset preset net feeding the two native reset synchronizer registers;
  do not exempt ordinary clocked paths. The rising-source view does
  not establish independent falling-edge pad timing.

Reuse exact evidence for unchanged artifacts, apply the established board
constraints to new designs and perform the relevant combined routed checks.
Do not rerun broad standalone PMC closure or board discovery without a
material change or actual failure. Maintain a compact repeatable verification
procedure and retain full reports privately. A source-identical design is
not necessarily a bit-identical or physically equivalent implementation.
