# MiSTeward

Say "mi-steward". A small service core for FPGAs: it will run MiSTer cores without the ARM. Files from a USB drive, menu
and input, on any FPGA.

**Today:** it lists the files of a USB drive, FAT32 or exFAT, **in simulation only**. It reads and never writes. No MiSTer core can
be connected yet.

## What it is

A LiteX system, imported as Python or generated as plain Verilog. It names no board and needs no lab.

| Part | From |
|---|---|
| CPU (VexRiscv), memory, bus, console, timer | LiteX |
| FAT and exFAT file systems (FatFs) | LiteX, with exFAT switched on |
| Data from the drive into memory | LiteX width converter and DMA writer |
| Registers that join them to the drive | `misteward/drive.py` |
| Firmware: SCSI commands, file list | `misteward/firmware` |

USB itself is done by [usb_hid_host](https://github.com/sirchuckalot/usb_hid_host) with `ENABLE_MSC=1`. The `msc_*` ports
here have the same names and meaning. Its `app_clk` is the `clk` of this core.

## Use

```sh
python3 sim/run.py                              # simulation with model USB drives
python3 -m misteward.gen --clk-freq 62.5e6      # Verilog and firmware in build/
```

It needs LiteX with VexRiscv and picolibc, a RISC-V GCC, and Verilator for the simulation. The simulation refuses the
first commands and one read, as real drives do, and pulls the drive out once. The files, one of them in pieces, have to
come out right both times.

## Limits

- FAT12, FAT16, FAT32 and exFAT, the last two tested in simulation. Not NTFS.
- Drives up to 2 TB with sectors of 512 bytes.

## Size

1,675 LUTs and 20 block RAMs of 18 Kbit on a Xilinx Spartan-6, estimated by Yosys, not placed or routed. 16 of the block
RAMs are the 32 KB for the firmware, which takes 18 KB today.

## License

GPL-3.0-or-later. `misteward/firmware/linker.ld` is from LiteX, BSD-2-Clause.
