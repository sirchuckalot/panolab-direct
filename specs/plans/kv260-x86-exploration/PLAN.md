# KV260 and x86 exploration

Planning / Draft revision 2. December 14, 2026 discussion capture. Candidate directions and checks are open for review.

## Motivation and candidate direction

Treat KV260 as a second platform alongside G2. The first candidate experiment is an unmodified [z86_pc v0.2](https://github.com/nand2mario/z86_pc/releases/tag/v0.2) image using the KV260 LITE profile, with an actual x86 guest prompt or interaction as the observation. Pick one boot path for that objective.

## Findings and alternatives

- [z86_pc source](https://github.com/nand2mario/z86_pc/tree/5b24ff1188fcc758da0a3ca02475111f95c7cae9) describes board-specific PL profiles and ARM Linux support. The [Linux image documentation](https://github.com/nand2mario/z86_pc/blob/5b24ff1188fcc758da0a3ca02475111f95c7cae9/linux/README.md) describes ARM-side loading, UIO, disk, input and display services. Distinguish ARM PS firmware/Linux and host services from the x86 CPU and guest in PL. A CPU-less PL management profile is a separate architectural option.
- Compare the experimental [z486_XL release](https://github.com/nand2mario/z486_XL/releases/tag/z486_XL_20260906) with the [current z486 CPU source](https://github.com/nand2mario/z486/tree/f150aef371fbfbf1698af876e3a943dc4212e2ef). A newer CPU rewrite does not establish that the older integrated image contains it. Resolve core and submodule revisions before comparing. The December 14 reviewed XL source was `57c74b0da8f7ce61eed1105434b9d802792cd2ae`, using the older z486 core `53dc450e01302c174f75fc9280417a4dc5884863`; the reviewed modern z486 was `f150aef371fbfbf1698af876e3a943dc4212e2ef`, while z86_pc v0.2 source `5b24ff1188fcc758da0a3ca02475111f95c7cae9` uses z86 `60982e7bed6ce1dfcb6a918d2163f7cbfa8a2d73`. Preserve the distinction between z486's newer pipelined 486-class core and z86's out-of-order Pentium-Pro-class ambition, and between the XL Voodoo/ARM-assisted platform and the LITE configuration. The prior comparison found upstream reports of roughly 95k LUTs for both the XL and z86 LITE KV260 configurations; clock rates and benchmark differences are not matched CPU-only measurements. Published resources, clock rates and benchmarks describe upstream configurations, with no PanoLab qualification inferred.
- The [pinned LiteX KV260 target](https://github.com/litex-hub/litex-boards/blob/2ccda1274d9a00088af3407bc93f0c7dd4892981/litex_boards/targets/xilinx_kv260.py) supplies A53 BIOS/JTAG, PS clocking, UART and DDR. Use that path if the question is bare-metal bring-up. Prefer the application Linux image if the question requires its services. ZCU104 is a useful source comparison for the larger z86 profile. [KR260](https://docs.amd.com/r/en-US/ug1092-kr260-starter-kit/Interfaces) adds PL Ethernet for a different network ownership question. Neither comparison mandates acquiring another board.

### Revision, lineage and platform boundaries

- [XL source](https://github.com/nand2mario/z486_XL/tree/57c74b0da8f7ce61eed1105434b9d802792cd2ae) pins [MiSTer ce3d753](https://github.com/nand2mario/z486_MiSTer/tree/ce3d7538b647297db31fb508b883d228ca07e925), which pins legacy [CPU 53dc450](https://github.com/nand2mario/z486/tree/53dc450e01302c174f75fc9280417a4dc5884863). XL also pins [zSST 11895ca](https://github.com/nand2mario/zSST/tree/11895cad65757e0a4a08c57015ca57b780171793). The newer [MiSTer 26631b2](https://github.com/nand2mario/z486_MiSTer/tree/26631b26457060b4db86c14bb972589bbfea4dd7) uses the December CPU. That rewrite uses source-generated ROMs and an in-order 486-class pipeline. A transplant into XL needs wrapper control wiring and `dispatch_op.hex`/`dispatch_grp.hex` changes in place of the legacy PLA images. Verify L2, DMA snooping and Voodoo MMIO. See the [XL build manifest](https://github.com/nand2mario/z486_XL/blob/57c74b0da8f7ce61eed1105434b9d802792cd2ae/platform/kv260/scripts/build.tcl#L108) and [December ROM RTL](https://github.com/nand2mario/z486/blob/f150aef371fbfbf1698af876e3a943dc4212e2ef/z486_roms.sv).
- Legacy CPU licensing excludes recovered ROM material from its Apache grant. The December source has a different [ROM license scope](https://github.com/nand2mario/z486/blob/f150aef371fbfbf1698af876e3a943dc4212e2ef/LICENSE-SCOPE.md). z86's [CPU notice](https://github.com/nand2mario/z86/blob/60982e7bed6ce1dfcb6a918d2163f7cbfa8a2d73/NOTICE) describes independently authored RTL and microcode. Its [platform notice](https://github.com/nand2mario/z86_pc/blob/5b24ff1188fcc758da0a3ca02475111f95c7cae9/NOTICE) traces PC peripherals to ao486/z486 MiSTer and the PS shell and services to XL. The prior review found no direct Zet CPU RTL ancestry. Keep inherited BIOS, audio, peripheral and Linux terms with their sources.
- XL places PC and zSST in PL. ARM Linux loads the image and services IDE, USB input and DRM, with a 256 MiB coherent CMA buffer in PS DDR. HPM0 provides control, and HP0/HP2/HP3 carry PC, renderer and scanout traffic. Its 512 KiB write-back UltraRAM cache and PS display path are K26-specific. KV260 Ethernet is PS GEM/MIO. A PL PHY or PS-dependent management is a separate profile question, owned by [LiteX adoption](../litex-upstream-adoption/PLAN.md). [XL architecture](https://github.com/nand2mario/z486_XL/blob/57c74b0da8f7ce61eed1105434b9d802792cd2ae/doc/kv260/architecture.md) · [AMD Ethernet notes](https://xilinx.github.io/kria-apps-docs/faq/build/html/docs/faq.html)

### CPU architecture findings from the source review

| Core | Distinction relevant to selection |
| --- | --- |
| [ao486](https://github.com/alfikpl/ao486/tree/df6eba123654fdf3e3058c6129d605ce1393e0db) | Bochs-modelled 486SX, four main pipeline stages, generated control, 32-entry TLB and no x87. A mature PC peripheral lineage, not the same CPU as z486. |
| [December z486](https://github.com/nand2mario/z486/tree/f150aef371fbfbf1698af876e3a943dc4212e2ef) | Evolved from z386; author-described clean-room replacement of recovered microcode ([9b5bdff](https://github.com/nand2mario/z486/commit/9b5bdff5b585b514ebe4d6538213aacb2ee0e66d), [b5f5656](https://github.com/nand2mario/z486/commit/b5f56561417e5407111d5272da9263108f89eab5)), with adapted existing bus/cache/paging logic. In-order F/D1/AG/M/E/W, forwarding, multiply/divide sidecar, split 8 KiB L1 and 128-entry DTLB in MiSTer; its 32 KiB two-way write-through L2 differs from XL. x87 extended exponent and 53-bit internal significand, with 80-bit memory formats. Real/protected/V86 modes, paging, reported DOS/Win95/NT4/Quake and regression suites are evidence, not full conformance. |
| [z86](https://github.com/nand2mario/z86/tree/60982e7bed6ce1dfcb6a918d2163f7cbfa8a2d73) | Independently authored P6-inspired i686 CPU, register renaming, reorder retirement, out-of-order execution and 80-bit x87; LITE and FULL profiles trade decode/issue width and cache size for fit. PC peripherals and ZynqMP host shell inherit prior ao486/z486/XL work. |

The earlier investigation distinguished CPU reuse from the best first board workload. A December z486 transplant into XL is not a pin-only update: legacy two-bit speed selector versus newer `fast_off_req`, `cache_off_req`, `x87_off_req`, `x87_ignne`; replace PLA ROM manifests with dispatch ROMs alongside `ucode.hex`. The unmodified XL remains an option for Voodoo; the stock z86_pc LITE image remains the recommended first board experiment.

### Reported comparisons and limits

| Configuration | Upstream evidence and qualification limits |
| --- | --- |
| z86 LITE, KV260 | One-decode/two-issue, 8/8/256 KiB caches. 95,617 whole-PC LUTs, about 79.5k CPU+L2. Reported 114.7 MHz worst-case routed Fmax and 150 MHz live room-temperature operation. |
| z86 FULL, ZCU104 | Three-wide, 16/16/512 KiB caches. 184,958 whole-PC LUTs, about 168.8k CPU+L2. These profiles do not isolate CPU-only area. |
| XL, KV260 | 94,503 LUTs, 45 RAMB36 + 18 RAMB18, 8 UltraRAM, 105 DSPs, +0.073 ns WNS. Reported Doom/Quake 38.5/8.1 FPS at 100 MHz compared with 31.3/6.8 on the August MiSTer build. CPU, cache, memory and display differ. The reviewed XL report identified Tomb Raider as its tested 3dfx title. |
| Current z486 MiSTer vs ao486 MiSTer | Published Doom 42.4 FPS at 85 MHz vs 21.0 at 90 MHz; z486 Quake 11.7 FPS. System comparisons, not matched current CPU-only efficiency. See [December README](https://github.com/nand2mario/z486/blob/f150aef371fbfbf1698af876e3a943dc4212e2ef/README.md). |
| Legacy z486 vs ao486 | Same-device, seed-one Dhrystone reports 0.330 vs 0.194 DMIPS/MHz at 21,906 vs 15,190 ALMs, about 18% higher normalized efficiency in that comparison. Cache and x87 configurations differ. FPU-off area lacks paired throughput. Current December z486 is outside that matched comparison. |

[Exact z86 implementation report](https://github.com/nand2mario/z86/blob/60982e7bed6ce1dfcb6a918d2163f7cbfa8a2d73/README.md) · [XL implementation report](https://github.com/nand2mario/z486_XL/blob/57c74b0da8f7ce61eed1105434b9d802792cd2ae/doc/kv260/architecture.md#implementation-results) · [Legacy benchmark method](https://github.com/nand2mario/z486/blob/53dc450e01302c174f75fc9280417a4dc5884863/README.md)

Device capacities add context. K26 has 117,120 LUTs, 5,184 Kibit BRAM, 1,248 DSPs and 64 UltraRAM blocks. LX150 has 92,152 LUTs, 4,824 Kibit BRAM, 180 DSPs and no UltraRAM. Packing, block granularity and routing differ. These counts cannot establish a G2 fit or performance. [AMD K26](https://www.amd.com/content/dam/xilinx/support/documents/data_sheets/ds987-k26-som.pdf#page=9) · [Spartan-6 data](https://docs.amd.com/v/u/en-US/ds160)

## Open decisions and candidate review checks

Identify the exact board, image digest, guest media provenance, boot and recovery boundaries, and the first meaningful user observation. Check upstream resource/timing claims against the selected release and profile. If the stock image meets the objective, stop platform research and discuss the actual application. [LiteX upstream adoption](../litex-upstream-adoption/PLAN.md) is related context.

## Exclusions

No G2 replacement, platform migration, parallel BIOS/Linux qualification, mandatory PMC, purchases, programming or source integration under this draft.
