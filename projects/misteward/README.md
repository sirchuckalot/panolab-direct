# MiSTeward in the lab

[MiSTeward](https://github.com/sirchuckalot/misteward) is the service core, `usb_hid_host` is the USB core. Both are
snapshots in `third_party`. This project joins them.

## On the Pano G2

```sh
python3 host/board.py build misteward           # about 8 minutes in ISE
python3 host/board.py load                      # into the FPGA's memory, not the flash
python3 projects/misteward/tools/files.py       # restarts MiSTeward and shows the files of the USB drive
```

The design is the USB test harness with MiSTeward on the drive port instead of the laptop. What it prints goes into 2 KB
of memory that `files.py` reads over the PMC. MiSTeward waits when that memory is full. The drive is never written.
The drive tools of `projects/usb_hid_host` do not work with this design.

## Simulation

In the modern dev container, from the top folder of this repository:

```sh
python3 projects/misteward/joint.py --short     # FAT32 drive, plugged in once
python3 projects/misteward/joint.py             # FAT32 and exFAT, each plugged in three times
```

Real in this simulation: the USB core with its firmware, MiSTeward with its firmware, both clocks. A model: the USB3300
and the drive (`sim/usb_drive.v`), which answers in High-Speed USB packets, is not ready at first, says NAK and NYET now
and then and loses some handshakes. No hub, keyboard or mouse yet.
