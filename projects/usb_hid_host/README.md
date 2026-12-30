# USB HID host on the Pano G2

Test harness for the `usb_hid_host` core with its ULPI engine, on the Pano G2 Rev B's own USB3300 and hub.

**Working on hardware since December 27, 2026:** keyboard, mouse and gamepad through the hub, swapping a
receiver while it runs, and 144 of 144 starts. Since December 29: a USB drive at High-Speed, read at 10 MB/s with
keyboard and mouse in use, written, pulled out and put back. What the core can do and what has not been tried yet is
in its `doc/usb_hid_host.md` and `doc/usb_sie_ulpi.md`.

The board's 24 MHz USB clock comes from a PLL. If the USB3300's 60 MHz is ever lost, the whole USB start-up runs
again by itself.

The core comes from its `main` branch, with the drive port and High-Speed on (`ENABLE_MSC=1`, `ENABLE_HS=1`). The hub
then runs at High-Speed, and mouse, keyboard and gamepad are reached through split transactions. The core's debug text
is off, because the firmware has no room for it.

## Tools

They talk to the running board over the network. Run them from the top folder of this repository, for example
`python3 projects/usb_hid_host/tools/usblive.py`.

| Tool | Use |
|---|---|
| `usbscope.py` | Reads registers and LiteScope recordings. The others build on it |
| `usbnow.py` | What the core says and does right now |
| `usbstart.py`, `usbask.py` | Restart the core many times, record and explain a bad start |
| `usblive.py` | Keyboard and mouse test, step by step |
| `usbpad.py`, `usbpad2.py` | Gamepad test, step by step |
| `usbdrive.py` | USB drive: name, size, first sector and speed over the network. It never writes |
| `usbprove.py --erase` | USB drive: writing, sharing the bus with mouse and keyboard, being pulled out. Overwrites part of the drive |
| `usbapp.py` | An application with everything at once: keyboard, mouse and gamepad live in a browser, while the drive gets a FAT32 workout in its folder PANOTEST. Every byte is checked, other files are only read |
