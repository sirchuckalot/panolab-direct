# USB HID host on the Pano G2

Test harness for the `usb_hid_host` core with its ULPI engine, on the Pano G2 Rev B's own USB3300 and hub.

**Working on hardware since December 27, 2026:** keyboard, mouse and gamepad through the hub, swapping a
receiver while it runs, and 144 of 144 starts. The full list, and what has not been tried yet, is in the core's
`doc/usb_sie_ulpi.md`, branch `ulpi-phy`.

The board's 24 MHz USB clock comes from a PLL. If the USB3300's 60 MHz is ever lost, the whole USB start-up runs
again by itself.
