# USB HID host on the Pano G2

Test harness for the `usb_hid_host` core with its ULPI engine, on the Pano G2 Rev B's own USB3300 and hub.

**Working on hardware since December 27, 2026:** keyboard, mouse and gamepad through the hub, swapping a
receiver while it runs, and 144 of 144 starts. The full list, and what has not been tried yet, is in the core's
`doc/usb_sie_ulpi.md`, branch `ulpi-phy`.

The board's 24 MHz USB clock comes from a PLL. If the USB3300's 60 MHz is ever lost, the whole USB start-up runs
again by itself.

The core comes from its `high-speed` branch, with the drive port and High-Speed on (`ENABLE_MSC=1`, `ENABLE_HS=1`). At
High-Speed, mouse, keyboard and gamepad do not work yet: behind a High-Speed hub they need split transactions. Its debug text is off, because the
firmware has no room for both.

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
