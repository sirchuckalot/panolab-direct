# A target that you watch over the network

Steps 1 and 2 of the [Virtual I/O plan](../../specs/VIRTUAL_IO_PLAN.md): the connection and the video. In simulation so far.

On the computer with the lab, in the top folder of this repository:

```sh
python3 host/target.py bars                     # LiteX's color bars, there at once
python3 host/target.py pacman                   # MiSTer's Pac-Man. --drive or --usb: loaded by MiSTeward
```

It compiles silently, then runs until you press Ctrl+C. On your own computer, `sudo apt install python3-sdl2` once. Then, and
again after each change of the viewer:

```sh
mkdir -p ~/panolab-viewer && scp 'USER@COMPUTER:panolab-direct/shared/virtual_io/*.py' ~/panolab-viewer/
python3 ~/panolab-viewer/viewer.py USER@COMPUTER
```

F9 changes the video (every picture, every second one, none), F10 turns it, F11 fills the screen. Escape ends the viewer. With
`--text` there is no window, only the numbers.

Each picture comes with its checksum. `right` counts the ones that arrived complete and agree with it.

| Part | File |
|---|---|
| What the packets look like, for hardware and software | `shared/virtual_io/packets.py` |
| For the FPGA: everything in one block, for the PMC's application port | `shared/virtual_io/target.py` |
| For the FPGA: ARP, IP, UDP, address, who is watching | `shared/virtual_io/network.py` |
| For the FPGA: the core's picture to packets | `shared/virtual_io/video.py` |
| Laptop: viewer, window with SDL, putting pictures together | `viewer.py`, `window.py`, `picture.py` in the same folder |
| Near the target: the relay behind SSH | `shared/virtual_io/relay.py` |
| Any core as a simulated target | `shared/virtual_io/simulation.py` |
| The color bars | `projects/virtual_io/target.py` |
| The container for it, which lives only while it runs | `host/target.py` |

ARP, IP, UDP, checksum and the buffer that drops whole packets are LiteEth's. The address comes through the PMC's
`DHCPAddress`. Video is RTP with the payload of RFC 4175. Not tried with the PMC or on a board yet.

What a run prints is also in `report.txt`, in `build/target-bars` or `build/mister-pacman-viewer/sim`.
