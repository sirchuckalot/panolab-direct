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
