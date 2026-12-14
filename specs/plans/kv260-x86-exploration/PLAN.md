# KV260 and x86 exploration

Planning / Draft revision 1. December 14, 2026 discussion capture. Candidate directions and checks are open for review.

## Motivation and candidate direction

Treat KV260 as a second platform alongside G2. The first candidate experiment is an unmodified [z86_pc v0.2](https://github.com/nand2mario/z86_pc/releases/tag/v0.2) image using the KV260 LITE profile, with an actual x86 guest prompt or interaction as the observation. Pick one boot path for that objective.

## Findings and alternatives

- [z86_pc source](https://github.com/nand2mario/z86_pc/tree/v0.2) describes board-specific PL profiles and ARM Linux support. The [Linux image documentation](https://github.com/nand2mario/z86_pc/blob/main/linux/README.md) describes ARM-side loading, UIO, disk, input and display services. Distinguish ARM PS firmware/Linux and host services from the x86 CPU and guest in PL. A CPU-less PL management profile is a separate architectural option.
- Compare the experimental [z486_XL release](https://github.com/nand2mario/z486_XL/releases/tag/20260906) with the [current z486 CPU source](https://github.com/nand2mario/z486). A newer CPU rewrite does not establish that the older integrated image contains it. Resolve core and submodule revisions before comparing. The December 14 reviewed XL source was `57c74b0da8f7ce61eed1105434b9d802792cd2ae`, using the older z486 core `53dc450e01302c174f75fc9280417a4dc5884863`; the reviewed modern z486 was `f150aef371fbfbf1698af876e3a943dc4212e2ef`, while z86_pc v0.2 source `5b24ff1188fcc758da0a3ca02475111f95c7cae9` uses z86 `60982e7bed6ce1dfcb6a918d2163f7cbfa8a2d73`. Preserve the distinction between z486's newer pipelined 486-class core and z86's out-of-order Pentium-Pro-class ambition, and between the XL Voodoo/ARM-assisted platform and the LITE configuration. The prior comparison found upstream reports of roughly 95k LUTs for both the XL and z86 LITE KV260 configurations; clock rates and benchmark differences are not matched CPU-only measurements. Published resources, clock rates and benchmarks describe upstream configurations, with no PanoLab qualification inferred.
- The [pinned LiteX KV260 target](https://github.com/litex-hub/litex-boards/blob/2ccda1274d9a00088af3407bc93f0c7dd4892981/litex_boards/targets/xilinx_kv260.py) supplies A53 BIOS/JTAG, PS clocking, UART and DDR. Use that path if the question is bare-metal bring-up. Prefer the application Linux image if the question requires its services. ZCU104 is a useful source comparison for the larger z86 profile. [KR260](https://docs.amd.com/r/en-US/ug1092-kr260-starter-kit/Interfaces) adds PL Ethernet for a different network ownership question. Neither comparison mandates acquiring another board.

## Open decisions and candidate review checks

Identify the exact board, image digest, guest media provenance, boot and recovery boundaries, and the first meaningful user observation. Check upstream resource/timing claims against the selected release and profile. If the stock image meets the objective, stop platform research and discuss the actual application. [LiteX upstream adoption](../litex-upstream-adoption/PLAN.md) is related context.

## Exclusions

No G2 replacement, platform migration, parallel BIOS/Linux qualification, mandatory PMC, purchases, programming or source integration under this draft.
