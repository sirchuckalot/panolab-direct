# G2 application exploration

Planning / Draft revision 2. December 14, 2026 discussion capture. Candidate directions and checks are open for review.

## Motivation and candidate direction

Return to an ambitious application on the existing G2 lab. The first useful result should be a real hello-world, working prompt, or small interactive toy on the intended application path. A PC/XT-class design with a BRAM-only 256 KiB starting point and a 128 KiB fallback is the leading candidate. These are memory budgets to check against the complete design, including ROM, video and buffers. Fit and timing are unverified. The candidate application milestone requires actual G2 hardware. Prefer Verilator for simulation over Icarus, with virtual I/O first and physical USB deferred. The proposed PC/XT result is a DOS prompt from a known small replaceable image, followed by a typed `DIR` and the resulting display. POST is an intermediate diagnostic. An application CPU is inherent to these retro designs. No extra soft processor is assumed for supporting infrastructure.

## Findings and alternatives

- The December 14 owner and peer discussion favored a direct application result over another counter suite or infrastructure campaign. Existing G2 and licensed ISE paths provide a starting point. The [BSP diagnostic evidence](../../../boards/pano_g2_rev_b/README.md#production-gmii-forwarded-clock-phase-correction-2026-12-10) covers PMC communication and clock phase on an exercised image. It provides no resource or timing result for these application candidates.
- For PC/XT, compare BIOS provenance and licensing, a ROM or console-first prompt, and an XTIDE or equivalent host-backed disk path if the chosen workload actually needs disk. Compare local video/input with virtual display, HID and host disk. A tiny interactive ROM workload could defer disk and richer BIOS integration. The prior review identified [PCXT-EGA MiSTer](https://github.com/MiSTer-devel/PCXT-EGA_MiSTer), [XTIDE Universal BIOS](https://www.xtideuniversalbios.org/) and its [serial drive option](https://xtideuniversalbios.org/wiki/SerialDrives) as reuse candidates, not proven G2 integrations. The LX150 has about 603 KiB total BRAM; a full 640 KiB conventional RAM design cannot fit entirely in BRAM even before video, ROM and other needs. A reduced 128/256 KiB profile needs a compatible BIOS/workload and synthesis confirmation; do not assume normal FreeDOS compatibility. Study text-mode CGA memory readback before full video streaming. Existing [Application architecture](../../PANOLAB_APPLICATION_MINIMAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt) and the [Virtual I/O discussion](../virtual-io-exploration/PLAN.md) provide context.
- MSX1 and Next186 are alternatives if upstream reuse, fit or a usable boot path is clearer. Amiga/Minimig, Mac Plus, PC-98, X68000 and PDP-11 remain exploration candidates. Their memory, peripheral, licensing and timing implications need separate evidence before selection.

### Candidate evidence and implementation seams

| Candidate | Useful evidence and next question |
| --- | --- |
| PC/XT | [Current PCXT](https://github.com/aitorgomez-net/PCXT_MiSTer) uses 640 KiB conventional SDRAM. The 128–640 KiB setting applies to PCjr. The LX150 has 4,824 Kibit, about 603 KiB total BRAM before PMC, ROM, video and buffers. [Pocket PCXT](https://github.com/desaster/openfpga-PCXT) demonstrates a different CGA host wrapper, with SDRAM still in its design. Keep guest `B8000h` text, attributes and cursor semantics for host rendering. Check BIOS POST segment probing and `INT 12h`, high-address aliasing, reset and option ROM decoding, chipset memory handshakes and the exact DOS image. [BIOS POST source](https://github.com/MiSTer-devel/PCXT-EGA_MiSTer/blob/main/SW/8088_bios/src/bios.asm) |
| Existing LiteX/VexRiscv BIOS | Existing console and `help` are a reference for the connection, with integrated ROM/SRAM shown in the [Rescue SoC](../../../projects/rescue/soc/rescue_soc.py). The reciprocal review withdrew it as the new toy. |
| MSX1 or Z80 | [MSX1](https://github.com/MiSTer-devel/MSX1_MiSTer) ROM BASIC `PRINT 2+2` exercises input and display without a disk. MiSTer SystemVerilog and memory assumptions still need ISE review. Z80 CP/M adds guest disk and BIOS mapping. |
| Next186 | [Original SoC](https://opencores.org/projects/next186_soc_pc) reports Spartan-6 ports and approximately 5,000 LUT6 on those builds. Its 8250 and [matched BIOS](https://github.com/ManuFerHi/SidewinderFPGA/blob/master/Cores/Next186/Next186_SoC/186Code/BIOS/BIOS_Next186.asm) are useful references. The BIOS expects SPI SD and the reference design uses external RAM. G2 fit and either compatible storage or a BIOS adaptation remain open. |
| ao486, z486 and other machines | [ao486 MiSTer](https://github.com/MiSTer-devel/ao486_MiSTer) offers Verilator and guest peripherals but brings DDR and HPS integration. Its inspected system/video ROM pair has Bochs and Tseng signatures. SeaBIOS would require chipset, ROM and peripheral validation. The [December z486 source](https://github.com/nand2mario/z486/tree/f150aef371fbfbf1698af876e3a943dc4212e2ef) and full-system simulation are longer-term 486 references. [PC98-486](https://github.com/Elrinth/Zet98_486_MiSTer) uses a distinct NEC machine/BIOS model, with published z486 and alternate ao486 paths. Amiga/Minimig, Mac Plus, X68000 and PDP-11 remain unranked ideas. |

**Disk reuse.** Use the existing [XTIDE Universal BIOS serial module and SerDrive](https://xtideuniversalbios.org/wiki/SerialDrives) as the leading disk option. A guest COM stream can carry BIOS `INT 13h` sector traffic to a replaceable host image, with LBA28/CHS and read-only support. Check serial/pipe behavior and reset on image changes. Guest software accessing ATA registers directly still needs an ATA controller. Host-mounted removable media can hold the image. MiSTer's Linux/OSD image mounting, including ao486's raw MBR content under a VHD suffix, is a host precedent with its own conventions.

**DDR2 evidence.** The pinned G2 platform declares both banks, while the [stock target](../../../third_party/litex-boards/2ccda127/src/litex_boards/targets/pano_logic_g2.py) instantiates no memory controller. [MIG bring-up source](https://github.com/tomverbeure/panologic-g2/tree/ddr/ddr2_bringup) and a [reported Rev C RAM test](https://github.com/timvideos/litex-buildenv/issues/444) support later investigation. Rev B calibration, usable banks, ISE timing and PMC coexistence remain open. A later backend should preserve guest memory and peripheral behavior.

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
