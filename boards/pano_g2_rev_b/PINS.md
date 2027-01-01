# How the Pano G2's pins were fixed

Three times a design for the Pano G2 was logically right and still failed at the pins. All three were found and pushed to a real
fix by [sirchuckalot](https://github.com/sirchuckalot). This page says what was wrong, how it was found and what fixed it.

| Problem | How it showed | Fix | Commit |
|---|---|---|---|
| Ethernet, sending | The board received, but its answers never arrived | The clock we send moved by half a period | `32b0cd6` |
| Ethernet, receiving | Timing passed or failed by chance, build after build | Flip-flops in the pins and a fixed delay | `d8ce502` |
| USB | Same again: 2 of 28 builds failed, the others passed narrowly | `DIR` goes from pin to pin, the clock moved by 0.586 ns | The commit that added this page |

## The lesson

If the time at a pin depends on a wire or on logic inside the FPGA, ISE decides it anew in every build. Any change, even far
away, can break it. Trying other placements, or nailing a part to one spot, only hides that.

1. Take out everything that can move between a pin and its flip-flop, or between two pins.
2. Then place the clock in the middle of the time that is left.

## Ethernet, sending

December 10, 2026. The network chip takes the data on the clock that we send along. Both changed at the same moment, so it could
not. No simulation shows that. The clock now leaves half a period later, 4 ns. The details are in the
[board README](README.md#production-gmii-forwarded-clock-phase-correction-2026-12-10).

## Ethernet, receiving

December 26, 2026. Gigabit data is steady for only 3 ns: from 2.5 ns before the clock edge to 0.5 ns after it. The ten signals ran
through ordinary wires to ordinary flip-flops, and a part was held in one spot to make it pass.

The fix is the way Xilinx does it on the Spartan-6, in `gmii_if` of its own Ethernet core (UG138):

```
clock pin -> BUFIO2 -> the flip-flops in the pins
data pin  -> IODELAY2, fixed -> flip-flop in the pin
```

No ordinary wire takes part any more. Then the delay was set: with 10 steps ISE found that the pins need the data 0.954 ns before
and 0.742 ns after the edge, which is too late for 0.5. So it became 32 steps. It is `PanoG2ReceiveCapture` in [bsp.py](bsp.py).

## USB

January 1, 2027. Found when Pac-Man was first built for the board: 8 timing errors, none of them in Pac-Man. All were the same
path. When the USB3300 raises `DIR`, the FPGA has to let go of the eight data pins within 9.158 ns.

**What was wrong.** One LUT sat between the `DIR` pin and the data pins. The reports of all 28 USB builds so far:

| Where ISE put that LUT | Builds | Time it took |
|---|---|---|
| Next to the pins, `SLICE_X3Y189` or `SLICE_X5Y189` | 26 | 8.99 to 9.12 ns, passed |
| About 15 rows lower | 2 | 10.53 and 10.63 ns, failed |

The other pins never failed, but the data going out came close:

| USB pins | Limit | Worst in 28 builds | Room |
|---|---|---|---|
| Coming in | 10.658 | 9.483 | 1.175 ns |
| Data going out | 8.158 | 8.108 | 0.050 ns |
| `STP` going out | 8.158 | 7.649 | 0.509 ns |

**What fixed it**, in [usb3300.v](usb3300.v), for every design with USB on this board. The USB core itself is unchanged:

1. **The LUT is gone.** `DIR` goes from its pin straight to the data pins. It alone says who owns the bus. The LUT only waited one
   more clock after `DIR` falls, and in that clock both sides ignore the data.
2. **The clock runs 9/256 of a period earlier**, 0.586 ns. That takes time from the way in and gives it to the way out. The same
   28 builds would have had at least 0.589 ns on the way in, 0.636 for the data and 1.095 for `STP`.

**Why not flip-flops in the pins, as for Ethernet?** Ethernet only listens, so one more clock does no harm. USB has to answer: when
the USB3300 raises `NXT`, the next byte has to be there one clock later. In that one clock the FPGA reads the pin, decides, and
gets the byte ready. Flip-flops in the pins coming in would answer a clock too late. In the pins going out, they would make the
way from `NXT` longer.

**What still depends on ISE:** the pins other than `DIR`. They now have more than half a nanosecond to spare.

**Proof.** The numbers after the fix are calculated from the 28 reports. They get replaced by ISE's own, and by a test with a real
drive on the board, as soon as both are there.

## Looking for yourself

`python3 host/board.py build ...` ends with a list "At the pins": the limit and what the design needs.
