# SPDX-License-Identifier: GPL-3.0-or-later
"""Joins a viewer behind SSH to a target near this computer. The viewer starts it, nobody has to call it by hand.

relay.py simulation     the simulation that host/target.py runs on this computer
relay.py ADDRESS        a board on this computer's network

Input and output carry the same packets as the network, each with its length in front (2 bytes).
"""
import os
import select
import socket
import subprocess
import sys

from packets import PORT

READY = b"PANOLAB RELAY 1\n"
BOX = "panolab-target"                  # host/target.py starts it
SIMULATION = "10.75.0.2"                # Only exists inside that container


def frames(buffer):
    """Takes the complete packets out of the buffer"""
    found = []
    while len(buffer) >= 2 and len(buffer) >= 2 + int.from_bytes(buffer[:2], "big"):
        end = 2 + int.from_bytes(buffer[:2], "big")
        found.append(bytes(buffer[2:end]))
        del buffer[:end]
    return found


def frame(packet):
    return len(packet).to_bytes(2, "big") + packet


def main():
    target = sys.argv[1]
    if target == "simulation":
        os.environ.setdefault("DOCKER_HOST", f"unix://{os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')}/docker.sock")
        runs = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", BOX], capture_output=True, text=True,
                              stdin=subprocess.DEVNULL)
        if runs.stdout.strip() != "true":
            sys.exit("STOPPED: no simulation runs on that computer. Start it there with host/target.py")
        os.execvp("docker", ["docker", "exec", "-i", BOX, "python3", "/repo/shared/virtual_io/relay.py", SIMULATION])

    network = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    network.connect((target, PORT))
    os.write(1, READY)
    buffer = bytearray()
    while True:
        for source in select.select([0, network], [], [])[0]:
            try:
                if source == 0:
                    data = os.read(0, 1 << 16)
                    if not data:
                        return                          # The viewer has gone
                    buffer += data
                    for packet in frames(buffer):
                        network.send(packet)
                else:
                    os.write(1, frame(network.recv(1 << 16)))
            except BrokenPipeError:
                return
            except OSError:
                pass                                    # The target is not there, or not yet. The viewer keeps asking


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
