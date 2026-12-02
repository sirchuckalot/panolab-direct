# PMC standalone qualification project — Pano G2 Rev B

This CPU-less source-only target instantiates the reusable
[PanoLab Management Core](../../shared/pmc/README.md) with the existing
Rev B clock/PHY support. The target is not an application framework,
Anchor, a BIOS SoC, or a deployable release.

[project.toml](project.toml) selects the exact four upstream snapshots,
board/part, owned sources, shared/BSP inputs, test/build entry point,
fixture identity and artifact set. The central source registry verifies
all snapshot file bytes and licenses before launching the project.
The fixture MAC, board/image IDs and logical slot are development
values only, not allocated production identities. Physical reconfiguration
is deliberately disabled in the ordinary source build (ready held low). Application
Ethernet is absent by default; the optional application bus remains absent.

From the repository root in the existing modern development container:

```sh
python3 -B shared/source_registry.py verify --project projects/pmc/project.toml
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py test
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py build --output /workspace/panolab-projects/pmc-g2b
```

Use a fresh output directory under /workspace, outside the source tree.
The native platform build runs with run=False: it generates Verilog,
UCF, native ISE project/XST/build inputs and the common CSR CSV, not
a bitstream. Do not invoke the generated vendor script in the modern
container; later vendor execution uses the approved persistent worker.
The generated PRJ refers to the local generation directory. Transfer
into the worker and validation of the immutable worker staging contract
are later qualification work. The source evidence JSON contains the
fixture, source file digests, pinned upstream manifest hashes, and
generated artifact hashes. Match it to the exact reviewed Git revision
for qualification; no bit-for-bit reproducibility claim is made
(the native exporter includes a generation timestamp).

The isolated source tree test contains only this project, shared PMC,
Rev B BSP, registry, four snapshots and applicable license files.
Rescue, Anchor, firmware, CPU data and other source snapshots are absent.
All 28 tests passed (25 component tests, 3 project admission checks).
Native source generation succeeded; explicit reference and PHY input
clock periods are checked in the generated UCF. The reference/GMII RX
targets are 8 ns, MII TX 40 ns. Full generated clock and CDC constraints,
vendor synthesis/resource/timing and physical recovery remain unqualified.

This is the provisional Gate B3 source-level checkpoint under
the [PMC implementation contract](../../specs/PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md).
Gate C source-level ICAP adaptation is described below; Gate D optional Ethernet source qualification is described below;
Gate E licensed implementation and worker staging, Gate F physical tests
and independent Codex review remain required. No hardware programming
or vendor implementation is part of this project entry point.

## Gate C — Spartan-6 ICAP source qualification

The board-specific `Spartan6ICAP` adapter in `boards/pano_g2_rev_b/bsp.py`
uses the architectural template of
[upstream LiteX ICAP](https://github.com/enjoy-digital/litex/blob/afed66238638fac1d1e13c3edd6568cdccea5356/litex/soc/cores/icap.py)
and Xilinx [UG380](https://docs.amd.com/v/u/en-US/ug380), v2.5 tables 4-2
and 7-1. At the owner's direction this adaptation does not use the earlier
Rescue ICAP implementation. No upstream source changes. The target is
XC6SLX150-2-FGG484. Native ICAP_SPARTAN6 is 16-bit; the sequencer writes
GENERAL1/2, GENERAL3/4 and CMD/IPROG, with LiteX-style per-byte bit reversal.
A 125 MHz sys clock divided by 16 produces 7.8125 MHz (128 ns). The
single sys-domain FSM registers CE and data at the falling phase of the
divided clock, avoiding asynchronous command crossing. No TIG is added
to exempt ICAP command paths from timing. A one-shot command latches the
qualified destination, uses slot 0 as fallback, and never auto-retries.
The terminal done state means words were emitted, not that reboot succeeded.
Only the existing PMC logical command is exposed.

The actual board flash slot allocation and read opcode remain unqualified.
The explicit source-only test flag uses synthetic fixture addresses and
must never be treated as a deployable image:

```sh
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py build --icap-fixture --output /workspace/panolab-projects/pmc-icap-fixture
```

The ordinary source build still holds reconfiguration ready low and
does not instantiate ICAP. No physical address zero assumption is made.
The adapter accepts only a compile-time map of distinct 24-bit destinations
including recovery, and an explicitly supplied SPI read opcode. Slot 0,
current slot and another slot were simulated through the real CSR bank;
tests verify exact wire words, bit reversal, invalid and partial writes,
one-shot behavior, direct adapter validation and divider phase. An isolated
source tree containing only declared project/shared/BSP/registry/snapshots
passed all 31 tests in 19.051 s. The source fixture generated ICAP_SPARTAN6
and its explicit 128 ns UCF constraint. The initial check expected an
unprefixed signal name and was corrected to match the generated net.
No ISE execution or FPGA programming. Reset interruption of a command,
primitive startup behavior, implementation timing and real recovery need
vendor/physical qualification. Independent Codex audit remains mandatory.


## Gate D — Application Ethernet source qualification

The default source build retains management-only behavior. To keep both
application paths live for source and later vendor resource measurement,
use the explicit source-only fixture with the ICAP fixture:

```sh
python3 -B shared/source_registry.py run --project projects/pmc/project.toml -- python3 projects/pmc/qualification.py build --application-fixture --icap-fixture --output /workspace/panolab-projects/pmc-app-fixture
```

The synthetic fixture simply connects the native application RX stream to
TX. It is not a functional application or safe deployable network image;
it exists to prevent optimizing away the optional frame paths. Do not
program it. The shared PMC contains no loopback when used by a real
application. Source evidence records the selected fixture options.
Independent declared-source build succeeded and 36/36 tests passed.
See [PMC component evidence](../../shared/pmc/README.md) for traffic
isolation tests and memory inventory. Gate E must measure and optimize
both variants with ISE before acceptance; no timing or resource acceptance
is implied by this source-only result.
