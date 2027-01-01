#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs a simulated target that viewers can reach: python3 host/target.py CORE [OPTIONS]

bars      LiteX's color bars, at once
pacman    MiSTer's Pac-Man, loaded by MiSTeward from a simulated USB drive. With --usb through the real USB core, with
          --demo the built-in player plays

A simulated network needs a permission that the development container does not have and should not get. So this starts a
container of its own from the same image. It lives only while the simulation runs, and has no way out to any real network.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEVELOPMENT, BOX = "panolab-direct-dev-1", "panolab-target"         # BOX is also in shared/virtual_io/relay.py
CORES = {"bars": ["projects/virtual_io/target.py"], "pacman": ["projects/mister/watch.py", "pacman", "--viewer"]}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in CORES:
        sys.exit(__doc__)
    os.environ.setdefault("DOCKER_HOST", f"unix://{os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')}/docker.sock")
    found = subprocess.run(["docker", "inspect", DEVELOPMENT], capture_output=True, text=True)
    if found.returncode:
        sys.exit(f"STOPPED: there is no container {DEVELOPMENT} to take the image from")
    if not Path("/dev/net/tun").exists():
        sys.exit("STOPPED: this computer has no /dev/net/tun. Try: sudo modprobe tun")
    if subprocess.run(["docker", "inspect", BOX], capture_output=True).returncode == 0:
        sys.exit(f"STOPPED: a target runs already. To end it: docker stop {BOX}")
    commit = subprocess.run(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    (ROOT/"build").mkdir(exist_ok=True)
    return subprocess.run([
        "docker", "run", "--rm", "--init", "-it" if sys.stdin.isatty() else "-i", "--name", BOX, "--pull", "never",
        "--network", "none", "--device", "/dev/net/tun",
        "--cap-drop", "ALL", "--cap-add", "NET_ADMIN", "--cap-add", "NET_RAW", "--cap-add", "NET_BIND_SERVICE",
        "--security-opt", "no-new-privileges:true",
        "--read-only", "--tmpfs", "/tmp", "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1", "-e", f"PANOLAB_COMMIT={commit}",
        "--user", "0:0", "-v", f"{ROOT}:/repo:ro", "-v", f"{ROOT}/build:/repo/build", "-w", "/repo",
        "--entrypoint", "python3", json.loads(found.stdout)[0]["Image"], *CORES[sys.argv[1]], *sys.argv[2:]]).returncode


if __name__ == "__main__":
    sys.exit(main())
