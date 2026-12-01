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
is deliberately disabled (ready held low) pending Gate C. Application
Ethernet and the optional application bus are absent from this target.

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
Gate C logical-slot-to-ICAP integration, Gate D optional Ethernet,
Gate E licensed implementation and worker staging, Gate F physical tests
and independent Codex review remain required. No hardware programming
or vendor implementation is part of this project entry point.
