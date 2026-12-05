# PanoLab Reference Platform (PRP)

The [PRP v1.0 specification](../../specs/PANOLAB_REFERENCE_PLATFORM_V1_0.txt) and [gate/revision plan](../../specs/PANOLAB_PRP_GATE_AND_REVISION_EXECUTION_PLAN_V1_0.txt) govern this project. PRP inherits the PMC baseline at `c1216032cc4bbb9a7807cdfcb8cb871548cd61d6`.

## PRP-2/R2 — offline configuration source checkpoint

The build-time MAC allocation helper preserves the factory management address, validates 48-bit unicast arithmetic and explicit overrides, and checks supplied network inventory for conflicts. It has no hardware access and does not discover or authenticate a device. Run the standalone regression on the laptop:

```sh
cd projects/prp
python3 -B -m unittest -v test_device_config
```

Ten tests passed on the laptop before publication, covering normal allocation, carry, invalid and duplicate addresses, explicit overrides and conflict detection. Source SHA-256: `bc614a9f712e29ee65f1783c20637fafbfc53ea8a3bd6fc87633a989c13a74ea`; test SHA-256: `307297d22afcc2002aa3285647d2b912560a120c05c54274a177c55ae4c7c9dc`.

This owner-directed revision recovery checkpoint is authoritative for the offline helper only, not PRP-2 gate acceptance. Device identity reconciliation (R1), actual factory address and isolated LAN verification (R2), JTAG/recovery, flash geometry and backup (R3–R5) remain open. No device-specific data or programming authority is included. The product build manifest and native integration are PRP-3/R1 deliverables; no FPGA build is represented by this checkpoint. Independent Codex review remains required. Later private candidates are not authoritative until reconciled and published.

## PRP-3/R1–R4 — recovered common integration and offline Slot 0

The canonical source tree owns the common management attachment in `boards/pano_g2_rev_b/bsp.py` and the PRP fixture generator and manifest here. Shared PMC production and all four inherited upstream snapshots remain unchanged. The rejected exact RX placement and later Slot 1/2 application modifications are excluded. The recovered BSP SHA-256 is `e1d95773d5c012ab04e9ad1946d3825f436ce011a073d73b9c0c1191a3e109cd`, identical to the historical common-integration record.

From the repository root in the normal modern laptop container:

```sh
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py test
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py build --output /workspace/prp-slot0-build
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py build --output /workspace/prp-slot0-icap-build --icap-fixture
```

Use fresh output directories; no generated files belong in the source tree. Four pinned dependencies verified and 50/50 functional/admission regressions passed on the laptop in 35.706 s. Both source builds passed, and their complete Verilog, UCF and CSR maps matched the earlier RX-region builds after excluding only exact LiteX timestamp lines (UCF byte-identical). The earlier routed fixtures are jobs `1796420010578787834` (ICAP disabled) and `1796419721011194879` (ICAP enabled). Their retained reference timing evidence passed the four-view checker, as recorded in the existing board documentation and ledger; no new vendor routing was performed and no bitstream equivalence is claimed for a new route.

This is an owner-authorized offline source checkpoint, not physical acceptance of PRP-2 or PRP-3. Both configurations are synthetic and non-deployable. Actual identity, physical programming/recovery, PHY behavior, complete routed qualification for an actual deployment image, and independent Codex review remain open. PRP-4 and later sources are not included in this checkpoint.

## PRP-4/R1–R3 — recovered offline video reference (Slot 1)

The board video adaptation is the exact earlier pre-terminal implementation (SHA-256 `3926101b128d77e69b4378637349f60b5ca13406b333ce9d9eb6736e52b36e28`), excluding Slot 2-only terminal CDC. Native LiteX timing generator and color bars remain unchanged. The 800x600@60 Hz mode uses 40 MHz video and 90-degree forwarded clock, with provisional transmitter identity and startup settings. From the repository root:

```sh
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py video-test
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py video-build --output /workspace/prp-board-video
python3 -B shared/source_registry.py run --project projects/prp/project.toml -- python3 projects/prp/qualification.py build --slot 1 --output /workspace/prp-slot1-build
```

The laptop passed 8/8 video tests (2.510 s), 50/50 management and admission regressions (36.276 s), standalone video elaboration and combined Slot 1 source generation. Combined Verilog and CSR match the retained packaged Slot 1 source excluding exact generated timestamp lines; UCF is byte-identical. The standalone video build has generated hierarchy differences from the earlier standalone fixture; its historical routed evidence applies only to that earlier exact artifact. Retained original routed Slot 1 job `1796421782491892885` passed all four applicable PMC reference views; mapped DDR/reset scope evidence is retained. No newly routed or physical acceptance is inferred. Receiver falling-edge timing, electrical and physical display checks, device-specific identity, PRP-2/3 physical dependencies and independent Codex review remain open. No Slot 2 source included. All fixtures are non-deployable.
