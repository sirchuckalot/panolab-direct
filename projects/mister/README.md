# MiSTer cores in the lab

A core comes from MiSTer's own repository, as a snapshot in `third_party`, and is never changed. What it needs to run
somewhere else is here. So far Pac-Man: plays **in simulation**, built for the
Pano G2 but not loaded yet.

```sh
python3 host/window.py python3 projects/mister/watch.py pacman --big
```

With `--drive` MiSTeward does the work: it finds `boot.rom` on a simulated USB drive, loads it and passes on a gamepad. Without
it a prepared list of words does that, which is quicker.

With `--usb` the real USB core and its firmware sit between the drive and MiSTeward, and the drive talks in USB packets.
Everything has one clock there, the different clocks were proven in `projects/misteward`. The gamepad stays a model.

To watch it with the [viewer](../virtual_io/README.md) on another computer instead: `python3 host/target.py
pacman`. That always works as with `--drive`, or with `--usb`. The viewer plays, with `--demo` the built-in player as well.

Log in with `ssh -X` for the window. Escape in the window or Ctrl+C in the terminal stops it. `--test` runs a small program
of our own instead of the game. The simulation is much slower than the machine, and the game needs a few seconds of its own
time before it shows anything useful, so give it some minutes.

## For the Pano G2

```sh
python3 host/board.py build pacman
```

One file for the FPGA: PMC, USB core, MiSTeward, Pac-Man and [virtual I/O](../virtual_io/README.md) for the viewer. It ends with
how full the FPGA is and what each clock needs. Loading it is step 4b of the [plan](../../specs/VIRTUAL_IO_PLAN.md).

## ROMs

They are yours and stay out of this repository. Put `puckman.zip` or `pacman.zip` into `build/mister-roms`. The parts are found by
their checksums and put together as `build/mister-roms/A.PACMAN/boot.rom`, the file that MiSTeward will load from a USB drive.

## Parts

| File | What it does |
|---|---|
| `cores/pacman.toml` | The recipe: files, picture, ROMs, switches, buttons |
| `convert.py` | VHDL and SystemVerilog to plain Verilog, with GHDL and sv2v |
| `intel/` | Intel's memory for any FPGA |
| `clock.v` | In place of the core's PLL, for the simulation |
| `arm.py`, `arm.v` | What MiSTer's ARM says to the core, played into its `hps_io`. With `--drive` MiSTeward takes this place |
| `usb_side.v` | For `--usb`: the real USB core, the USB3300 and the drive |
| `thumbdrive.py`, `gamepad.v`, `console.v` | For `--drive`: the USB drive, the gamepad, and what MiSTeward prints |
| `harness.py` | The core on the Pano G2 |
| `netlist.py` | For the Pano G2: the core as a netlist by Yosys, and a PLL with the clocks that the core asks for |
| `core.v`, `watch.py` | The core, the picture and LiteX's window joined together |
| `../../shared/video/screen.py` | Turns the picture upright and makes it larger. Not used with the viewer, which does that itself |

## What the converter has to know

- `reg x = 0` at the beginning of an `always` block counts once, at power-up. sv2v would do it in every clock.
- GHDL can give an instance's output the name of another signal. The instances get names of their own, and a name that is used
  twice stops the build.
- sv2v does not know the length of a text in a parameter without a type. The menu text is counted here.
- Quartus accepts names that are not visible in that place. Such a name stops the build, `QUARTUS_ONLY` corrects the known one.
