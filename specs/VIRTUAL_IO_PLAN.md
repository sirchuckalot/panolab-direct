# Virtual I/O: plan

**Status, January 1, 2027:** steps 1 to 3 are done. Step 4a is done: 21 % of the LUTs, 38 % of the large
block RAMs, 0 timing errors. Step 4b runs on the board, in the right speed and over the network, but showed red only. That is fixed
and has to be seen. This is the current work on the [roadmap](../ROADMAP.md).

**Goal:** see and play a core from a laptop, over the network, with nothing else plugged in. It makes no difference whether
the core runs in a simulation or on an FPGA, apart from speed.

It carries out the [Virtual I/O specification](PANOLAB_VIRTUAL_IO_MINIMAL_PERIPHERAL_INTEGRATION_ARCHITECTURE_V1_0_FINAL.txt).

## Words

| Word | Meaning |
|---|---|
| **Core** | The RTL that does the job: color bars, Pac-Man, a 486. MiSTer's word |
| **Target** | Where the core runs: a simulation or an FPGA board |
| **Viewer** | The window program on the laptop |
| **Relay** | The small program near the target that joins it to the viewer over SSH |

"Application" stays only in fixed names, such as the PMC's application port.

## Scope

**In:** video to the viewer, keyboard, mouse and gamepad back, later a virtual drive. Three small blocks in the target, one
viewer, one relay.

**Not in:** a frame buffer, scaling or compression in the FPGA, a new network stack, changes to the PMC, to usb_hid_host or
to a core, and sound.

**Reused as it is:** LiteX, LiteEth, the PMC, usb_hid_host, MiSTeward, the cores, SDL.

## The rule

The target only talks plain UDP to a computer near it. Distance, encryption and compression are handled by software outside
the target.

```
Same network:  target <── UDP ──> viewer
Elsewhere:     target <── UDP ──> relay <══ SSH ══> viewer
```

- The viewer starts the relay over SSH. The packets inside are the same.
- The relay throws away old pictures, so delay does not build up. Compression would go here later.
- The target has no password, so it is never put on the internet. SSH guards it.
- Simulations are reached over SSH. Direct UDP is the short path to a board on the same network.

## In the target

```
core ──video──┬────────────────> DVI on the board
              └─> capture ──┐
                            app network <──> PMC application port, or simulated Ethernet
MiSTeward <──── input <─────┘
    ^
    └── USB core (real keyboard, mouse, gamepad)
```

The path is 32 bits wide up to the PMC's application port, as its
[implementation contract](PANOLAB_PMC_IMPLEMENTATION_CONTRACT.md) and the specifications say. Only LiteX's simulated
Ethernet is 8 bits wide, and it is never in the FPGA.

1. **Capture.** Takes LiteX's `video_data_layout`, before any scaling or rotation.
   - Marks the start of a picture, measures its size, numbers the lines. About 4 KB of buffer.
   - Sends RFC 4175, the open standard for uncompressed video: RTP over UDP, 24 bits per dot, 20 bytes of header per packet.
     Long lines are split so a packet also fits through a tunnel.
   - After the last line comes a packet of our own with the size of the picture and its CRC-32. So the viewer can prove every
     complete picture, on the board as well.
   - If the network is too slow, whole lines are dropped. The core's video is never stopped.
   - Holds nothing specific to PanoLab, so it can go upstream to LiteX.
2. **App network.** LiteEth's ARP, IP and UDP, with a MAC address of its own. The PMC's `DHCPAddress` gets its IP address.
3. **Input.** Turns a UDP message into the HID reports that usb_hid_host gives MiSTeward.
   - Real USB and the laptop work at the same time. The laptop uses the last of the four device slots.
   - The viewer repeats the state of all keys several times a second. If that stops, only the laptop's keys are released.
     When the viewer disappears, for whatever reason, the relay says goodbye for it, and that happens at once.
   - One viewer at a time. A new one from the same computer takes over, one from another computer has to wait.

The DVI output always runs and does not know about the network. The viewer turns its own stream on, off, or down to every
second picture. Input does not depend on that.

## Viewer

SDL does the window, scaling, rotation, keyboard, mouse and gamepad. Plain network code does the packets. Their layout is
written once, in a file that hardware, relay and viewer all use.

The viewer repeats a key press until the target has confirmed it. From then on it is held for at least 50 ms of the target's own
time, and an arrow that steers like a lever for 250 ms. Otherwise a quick tap would be lost with a packet or in a slow simulation.
The rule is the same for every target.

Its own keys are F8 (catch the mouse, let it go), F9 (video every picture, every second one, none), F10 (turn) and F11 (full
screen). Everything else goes to the core. For a core without a keyboard, like Pac-Man, some keys work as a gamepad, and
Escape ends the viewer. The target tells the viewer which kind it is. The target says how its picture has to be turned, the viewer does it.

## Choosing a core

A build option. Every core connects at the same points: a video stream, and MiSTeward if it needs input or files.

## Virtual drive

Read-only at first. Writing and eject follow MiSTeward's
[drive rules](https://github.com/sirchuckalot/misteward/blob/main/docs/DRIVE_RULES.md). They are kept there and only there.

## On the Pano G2

`projects/mister/harness.py` joins the parts. It starts from the board harness of MiSTeward, which is proven.

- Four clocks: 62.5 MHz for the PMC, MiSTeward and the network, 60 MHz for USB, and the core's two, 48.611 and 24.306 MHz. The
  core asks for 48.648 and 24.324. The Pano comes within 0.08 %.
- Yosys turns the core into a netlist, because ISE's Verilog reader is too old for the converted files.
- LiteScope stays out, for its memory.
- No picture on the DVI output yet. Monitors do not take the core's own picture, that needs the line doubler.

## Steps

| Step | Done when | Main risk |
|---|---|---|
| 1. Connection. **Done**, `4e36bc0` | The viewer reaches the simulated target over SSH and shows its address and status. No picture yet | The container's network permission |
| 2. Video. **Done**, `dd910c6` | Bars, then Pac-Man, in the viewer. Every complete picture matches its checksum | Lost lines, speed |
| 3. Input. **Done**, `bbeb1a6` | Pac-Man is played from the laptop, in simulation | Short key presses |
| 4a. Pano G2, building. **Done**, `94226b2` | ISE builds PMC, USB core, MiSTeward, Pac-Man and virtual I/O as one, with 0 timing errors. Nothing is loaded | Size, timing. Never built as one |
| 4b. Pano G2, playing. Written | The same viewer plays Pac-Man on the board. MiSTeward loads it from a real USB drive | Everything that only a board shows |
| 5. Virtual drive, reading | Pac-Man loads its ROM from an image on the laptop | Lost packets |

**Later, when needed:** compression in the relay, writing and eject, a line doubler for the DVI monitor, 8-bit color to save
bandwidth.

The simulation gets its network permission in a container of its own that lives only while it runs. The development container
stays as it is. Step 1 has to prove this. How to run it: [projects/virtual_io](../projects/virtual_io/README.md).

## How a step is done

- GitHub is the truth, not a chat. What was agreed goes into this plan in the same commit as the code.
- A finished step is marked here with its commit. A change of the plan itself needs the owner's yes first.
- One paste-in block: it writes the files, commits and pushes, compiles silently, then runs with live output. Escape or
  Ctrl+C stops it.
- Before handing it over, Claude compiles the same files and runs them for at most 10 seconds, until the first expected output.
- Simulations run on the owner's laptop or a server.

So that nobody has to simulate twice, a run reports:

- One line for each stage reached: address received, viewer connected, picture size, first complete picture, first key,
  first sector. The last line shows where it stopped.
- Every few pictures: pictures sent and received, lines dropped, requests open, speed.
- In simulation, a checksum of each picture at the source, compared by the viewer.
- On a failure, the last packets and what was expected.
- All of it in one report file, with the versions used.

## Numbers

| Picture | On the wire |
|---|---|
| Pac-Man, 288x224 at 60.6 Hz, 24 bits | about 103 Mbit/s |
| Pac-Man with 8 bits, all the color its core has | about 41 Mbit/s |
| 640x480 at 60 Hz, 24 bits | about 480 Mbit/s |

Calculated, not measured. Measured with X11 over SSH on the owner's Wi-Fi: about 108 Mbit/s.
