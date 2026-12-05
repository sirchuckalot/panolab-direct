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
