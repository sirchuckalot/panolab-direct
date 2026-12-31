# MiSTeward

Say "mi-steward". A small service core for FPGAs: it will run MiSTer cores without the ARM. Files from a USB drive, menu
and input, on any FPGA.

**Today:**

- It lists the files of a USB drive, FAT32 or exFAT. The FAT32 list also works on a real board, a Pano Logic G2 with a
  SanDisk drive.
- It loads `games/<name of the core>/boot.rom` into a MiSTer core and starts it. **In simulation only**, with MiSTer's own `hps_io`.
- It passes on keyboard, mouse and up to four gamepads. **In simulation only** as well.
- It reads and never writes. No menu or disk images yet.

## What it is

A LiteX system, imported as Python or generated as plain Verilog. It names no board and needs no lab.

| Part | From |
|---|---|
| CPU (VexRiscv), memory, bus, console, timer | LiteX |
| FAT and exFAT file systems (FatFs) | LiteX, with exFAT and fast seek switched on |
| Data from the drive into memory | LiteX width converter and DMA writer |
| Registers that join them to the drive | `misteward/drive.py` |
| Data from the drive to the core, and MiSTer's bus | `misteward/mister.py`, with LiteX clock domain crossings |
| Reports of keyboard, mouse and gamepads | `misteward/input.py`, with a LiteX clock domain crossing |
| Firmware: SCSI commands, file list, loading, input | `misteward/firmware` |

USB itself is done by [usb_hid_host](https://github.com/sirchuckalot/usb_hid_host) with `ENABLE_MSC=1`. The `msc_*` ports
here have the same names and meaning. Its `app_clk` is the `clk` of this core.

## How a file gets into a core

The CPU finds out where the pieces of the file lie on the drive, and tells the core that a file comes. The bytes then go
from the drive straight to the core, 8 or 16 bits per word as the core wants them. The CPU never touches them.

The `hps_*` ports stand in for the ARM. They belong to the clock of the core, `hps_clk`, which may be any clock:

| Port | `HPS_BUS` of the core |
|---|---|
| `hps_din` | `[15:0]`, from the core |
| `hps_dout` | `[31:16]`, to the core |
| `hps_wide` | `[32]`, from the core |
| `hps_strobe` | `[33]` |
| `hps_select[1]` | `[34]`, commands |
| `hps_select[0]` | `[35]`, files |
| `hps_clk` | `[36]`, from the core |
| `hps_wait` | `[37]`, from the core |
| `hps_select[2]` | `io_osd`, for `osd.v`. Not used yet |

The core is held in reset (bit 0 of its settings) from before the first file until after the last one.

Arcade machines have switches, for lives or coins per game. `games/<name of the core>/switches.dip` holds them, up to 8
bytes, the `switches default` of MiSTer's .mra file. Without this file nothing is sent, and some cores then see no buttons.

A file in more than 63 pieces is refused.

## Keyboard, mouse and gamepads

The ports `usbclk`, `dev_type`, `dev_idx`, `kbd_*`, `mouse_*` and `pad_*` have the names and meaning of usb_hid_host and
belong to its `usbclk`. The core gets what MiSTer would send:

- Keys as PS/2 codes, from MiSTer's own table. F12 is held back, it belongs to the menu.
- Mouse as PS/2 packets with wheel.
- Gamepads as joysticks. The d-pad and the left stick both give directions. The first gamepad that is used is player 1, the
  next one player 2.
- Which button does what comes from the core's menu text (`J` and `jn`), with MiSTer's rules and names. A is the right button,
  B the lower one, X the upper one, Y the left one, as on a SNES gamepad.
- What comes while a file is loading waits until the file is in.

Not there yet: other button layouts, analog sticks, rumble, and input before a USB drive was plugged in for the first time.
Gamepads with few buttons have no fixed order, theirs may come out mixed up.

## Use

```sh
python3 sim/run.py --short                      # FAT32 and a core with 8 bits
python3 sim/run.py                              # FAT32 and exFAT, cores with 8 and 16 bits
python3 -m misteward.gen --clk-freq 62.5e6      # Verilog and firmware in build/
```

It needs LiteX with VexRiscv and picolibc, a RISC-V GCC, and Verilator for the simulation. The model drive refuses the
first commands and one read, breaks off a long read in the middle, and is plugged in three times, the last time with no
core. The core has a clock of its own and says wait at random. It checks every byte of a file that lies in pieces. A model
of the USB core's outputs presses keys, moves the mouse and uses two gamepads, also while the file is loading.

## Limits

- FAT12, FAT16, FAT32 and exFAT, the last two tested in simulation, FAT32 also on a board. Not NTFS.
- Drives up to 2 TB with sectors of 512 bytes.

## Size

The firmware takes 26 KB of its 32 KB. Before the MiSTer bus came in, the core took 1,675 LUTs and 20 block RAMs of 18 Kbit
on a Xilinx Spartan-6, estimated by Yosys. It has not been measured since.

## License

GPL-3.0-or-later. `misteward/firmware/linker.ld` is from LiteX, BSD-2-Clause. `sim/mister/hps_io.sv` is from
[Template_MiSTer](https://github.com/MiSTer-devel/Template_MiSTer) at `811fc6e5`, unchanged, with its own notice. Only the
simulation uses it.
