# MiSTeward in the lab

[MiSTeward](https://github.com/sirchuckalot/misteward) is the service core, `usb_hid_host` is the USB core. Both are
snapshots in `third_party`. This project joins them. **Simulation only so far, nothing on the board yet.**

In the modern dev container, from the top folder of this repository:

```sh
python3 projects/misteward/joint.py --short     # FAT32 drive, plugged in once
python3 projects/misteward/joint.py             # FAT32 and exFAT, each plugged in three times
```

Real in this simulation: the USB core with its firmware, MiSTeward with its firmware, both clocks. A model: the USB3300
and the drive (`sim/usb_drive.v`), which answers in High-Speed USB packets, is not ready at first, says NAK and NYET now
and then and loses some handshakes. No hub, keyboard or mouse yet.
