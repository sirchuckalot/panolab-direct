# A target that you watch and play over the network

Steps 1 to 3 of the [Virtual I/O plan](../../specs/VIRTUAL_IO_PLAN.md): the connection, the video and the input. In simulation
so far.

On the computer with the lab, in the top folder of this repository:

```sh
python3 host/target.py bars                     # LiteX's color bars, there at once
python3 host/target.py pacman                   # MiSTer's Pac-Man, loaded by MiSTeward. --usb: through the real USB core
```

It compiles silently, then runs until you press Ctrl+C. On your own computer, `sudo apt install python3-sdl2` once. Then, and
again after each change of the viewer:

```sh
mkdir -p ~/panolab-viewer && scp 'USER@COMPUTER:panolab-direct/shared/virtual_io/*.py' ~/panolab-viewer/
python3 ~/panolab-viewer/viewer.py USER@COMPUTER
```

Pac-Man: the arrows steer, 5 is a coin, 1 or Enter starts, 2 starts two players. Or use a gamepad: coin is the right shoulder
button. A short tap also works in a slow simulation, see [Keys](#keys). `--demo` lets the built-in player play too.

F8 catches the mouse and lets it go, F9 changes the video (every picture, every second one, none), F10 turns it, F11 fills the
screen. The X of the window ends the viewer, and with Pac-Man also Escape. With `--text` there is no window, only the numbers.

Each picture comes with its checksum. `right` counts the ones that arrived complete and agree with it.

## On the Pano G2

`python3 host/board.py build pacman`, then `load`, which also finds the second address, the one of virtual I/O. Then:

```sh
python3 projects/misteward/tools/files.py --core        # MiSTeward starts again, loads the game from the USB drive, says CORE READY
python3 ~/panolab-viewer/viewer.py ADDRESS              # on your own computer, in the same network. No SSH in between
```

MiSTeward waits when 2 KB of its text have not been read, so run `files.py` once after each `load`. The drive holds
`games/A.PACMAN/boot.rom` and `switches.dip`, see [projects/mister](../mister/README.md#roms). The picture comes at full speed, about
103 Mbit/s. If the Wi-Fi cannot follow, F9 takes every second picture.

## Keys

The viewer sends a key again until the target has confirmed it, and then keeps it down for at least 50 ms of the target's time. An
arrow that steers like a lever stays for at least 250 ms, because Pac-Man looks at the lever only where it can turn. The newest arrow
wins, the core sees to that.

| Part | File |
|---|---|
| What the packets look like, for hardware and software | `shared/virtual_io/packets.py` |
| For the FPGA: everything in one block, for the PMC's application port | `shared/virtual_io/target.py` |
| For the FPGA: ARP, IP, UDP, address, who is watching | `shared/virtual_io/network.py` |
| For the FPGA: the core's picture to packets | `shared/virtual_io/video.py` |
| For the FPGA: the viewer's input next to real USB devices, for MiSTeward | `shared/virtual_io/input.py` |
| Laptop: viewer, window with SDL, pictures, keys | `viewer.py`, `window.py`, `picture.py`, `keys.py` in the same folder |
| Near the target: the relay behind SSH | `shared/virtual_io/relay.py` |
| Any core as a simulated target | `shared/virtual_io/simulation.py` |
| The color bars | `projects/virtual_io/target.py` |
| The container for it, which lives only while it runs | `host/target.py` |

ARP, IP, UDP, checksum and the buffer that drops whole packets are LiteEth's. The address comes through the PMC's
`DHCPAddress`. Video is RTP with the payload of RFC 4175. On the Pano G2 it sits on the PMC's
application port, in `projects/mister/harness.py`. Not tried on the board yet.

What a run prints is also in `report.txt`, in `build/target-bars` or `build/mister-pacman-viewer/sim`.
