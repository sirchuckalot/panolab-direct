# A simulation that you can watch

The laptop with the lab runs the simulation and stands in for an FPGA on the network. The window opens on the computer
that you log in from. Log in with `ssh -X`, then in the top folder of this repository:

```sh
python3 host/window.py python3 projects/video/bars.py
```

It shows LiteX's color bars with a square that bounces across them. Compiling is silent. After that the pictures are
counted live. To stop it, click in the window and press Escape, or press Ctrl+C in the terminal. Escape and the X of the
window count at the end of a picture, so a slow simulation takes a moment.

| Part | From |
|---|---|
| Timing, color bars, video output, window | LiteX, unchanged |
| Compiling a design and running it with a window | `shared/video/simulation.py`, for any design with a picture |
| The way from the container to your screen | `host/window.py`, for any program |

A design only sends its picture to LiteX's video output. It does not know who is watching.
