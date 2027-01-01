# A target that you reach over the network

Step 1 of the [Virtual I/O plan](../../specs/VIRTUAL_IO_PLAN.md): the connection. No picture yet.

On the computer with the lab, in the top folder of this repository:

```sh
python3 host/target.py
```

It compiles silently, then runs a simulated target until you press Ctrl+C. On your own computer, once, and again after each
change of the viewer:

```sh
mkdir -p ~/panolab-viewer && scp 'USER@COMPUTER:panolab-direct/shared/virtual_io/*.py' ~/panolab-viewer/
python3 ~/panolab-viewer/viewer.py USER@COMPUTER
```

The viewer logs in with SSH, starts the relay there, and says hello to the target four times a second. It shows the target's
address, how long an answer takes, and the target's own time, which goes slower in a simulation.

| Part | File |
|---|---|
| What the packets look like, for hardware and software | `shared/virtual_io/packets.py` |
| ARP, IP, UDP, address, and the answer to a hello. For the FPGA as well | `shared/virtual_io/network.py` |
| Relay and viewer | `shared/virtual_io/relay.py`, `viewer.py` |
| The simulated target and its network | `projects/virtual_io/target.py` |
| The container for it, which lives only while it runs | `host/target.py` |

ARP, IP, UDP and the MAC of the simulation are LiteEth's. The address comes through the PMC's `DHCPAddress`. The stream of
frames is the one of the PMC's application port, 32 bits wide. Not tried with the PMC or on a board yet.

Everything that a run prints is also in `build/virtual-io/report.txt`.
