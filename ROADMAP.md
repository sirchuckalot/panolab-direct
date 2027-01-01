# Roadmap

**This is the only roadmap**, for PanoLab and for [MiSTeward](https://github.com/sirchuckalot/misteward). Started January 1,
2027, on the `applications` branch. Earlier plans are [history](specs/README.md#historical-roadmaps-and-plans).

**Where we are going:** put a core on an FPGA quickly and use it from anywhere. The FPGA sits on a network. A simulation looks
the same as the board, apart from speed. MiSTer cores run unchanged, without an ARM.

**MiSTeward** is the service core: drive, input and menu for any board. **PanoLab** joins it to the PMC, the boards and the
simulator, and tests it. PanoLab uses MiSTeward, never the other way around.

## Done

| What | Where it ran | Commit |
|---|---|---|
| MiSTeward lists the files of a real USB drive | Pano G2 | PanoLab `76f83c8` |
| A core's picture in a window over SSH | Simulation | PanoLab `bec919c` |
| Keyboard, mouse and four gamepads in MiSTeward | Simulation | MiSTeward `bc4d8fc` |
| Pac-Man, MiSTer's own core, plays | Simulation | PanoLab `5a8988b` |
| MiSTeward loads Pac-Man from a drive through the real USB core | Simulation | PanoLab `69f21bd` |
| A viewer reaches a target over SSH, Virtual I/O step 1 | Simulation | PanoLab `4e36bc0` |
| Pac-Man's picture in the viewer, every one proven, Virtual I/O step 2 | Simulation | PanoLab `dd910c6` |
| Pac-Man played from the viewer's keyboard, Virtual I/O step 3 | Simulation | PanoLab `bbeb1a6` |

## Now

**Virtual I/O:** one viewer on the laptop, for a simulation and for the board. Five steps, in the
[plan](specs/VIRTUAL_IO_PLAN.md). Step 4 puts Pac-Man on the Pano: 4a builds it, 4b plays it.

## Next

In this order, as planned so far. Each one is talked through before it starts.

1. MiSTeward's menu on the screen
2. Writing to drives, by the [drive rules](https://github.com/sirchuckalot/misteward/blob/main/docs/DRIVE_RULES.md)
3. Choosing a core from the menu: cores in flash, switched through the PMC
4. The Pano's DDR2 memory
5. A 486 core
6. A first core that needs an SDRAM chip

## Staying on it

- Work that is not on this page gets added here first, or it waits.
- When something is finished, it moves to Done with its commit.
- The specifications of the PMC, application port, host interface and Virtual I/O stay in force. They say how parts fit
  together, not what comes next.
- PRP, Anchor and the openFPGALoader work are paused. They come back only if the owner puts them on this page.
