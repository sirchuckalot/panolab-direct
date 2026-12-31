#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs a program in the development container and shows its window where you are: python3 host/window.py COMMAND...

Log in to this computer with ssh -X. The container has no way to the display, and gets none: its window goes through a
private file in build/window to this script, and from here to the display of your login. Ctrl+C reaches the program.
"""
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOX = "panolab-direct-dev-1"


def stop(text):
    sys.exit(f"STOPPED: {text}")


def connect(host, number):
    """To the display of this login. Through SSH it is a port of this computer"""
    if host in ("", "unix"):
        x = socket.socket(socket.AF_UNIX)
        x.connect(f"/tmp/.X11-unix/X{number}")
    else:
        x = socket.create_connection((host, 6000 + number), 10)
        x.settimeout(None)
        x.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    return x


def pump(source, target, start=0):
    """start: so many bytes at the beginning in which a program asks what the display can do. Shared memory works only
    inside one computer, but a display behind SSH offers it as well. So the question gets a name that nobody knows"""
    try:
        while data := source.recv(1 << 16):
            if start > 0:
                start -= len(data)
                data = data.replace(b"MIT-SHM", b"NOT-SHM")
            target.sendall(data)
    except OSError:
        pass
    for end in (source, target):
        try:
            end.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def relay(server, display):
    while True:
        try:
            program = server.accept()[0]
        except OSError:
            return
        try:
            screen = connect(*display)
        except OSError as error:
            print(f"The display does not answer: {error}", file=sys.stderr)
            program.close()
            continue
        for pair in ((program, screen, 1 << 16), (screen, program)):
            threading.Thread(target=pump, args=pair, daemon=True).start()


def main():
    command = sys.argv[1:]
    if not command:
        sys.exit(__doc__)
    display = re.fullmatch(r"(.*):(\d+)(?:\.\d+)?", os.environ.get("DISPLAY", ""))
    if not display:
        stop("this login carries no windows. Log in with ssh -X.")
    os.umask(0o077)
    number = 100 + os.getpid() % 800
    folder = ROOT/"build/window"/str(number)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    os.environ.setdefault("DOCKER_HOST", f"unix://{os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}')}/docker.sock")
    try:
        # The key of this login's display, for the number it has inside and any name of a computer (ffff)
        keys = subprocess.run(["xauth", "nlist", os.environ["DISPLAY"]], capture_output=True, text=True).stdout
        named = str(number).encode().hex()
        keys = "".join(" ".join(["ffff", *part[1:3], f"{len(named)//2:04x}", named, *part[5:]]) + "\n"
                       for part in map(str.split, keys.splitlines()[:1]))
        subprocess.run(["xauth", "-q", "-f", folder/"key", "nmerge", "-"], input=keys, text=True, check=True,
                       stderr=subprocess.DEVNULL)
        with socket.socket(socket.AF_UNIX) as server:
            here = os.getcwd()
            os.chdir(folder)                    # A socket's name may only have 107 letters
            server.bind("X")
            os.chdir(here)
            server.listen()
            threading.Thread(target=relay, args=(server, (display[1], int(display[2]))), daemon=True).start()
            inside = f"/repo/build/window/{number}"
            place = f"mkdir -p /tmp/.X11-unix && ln -sfn {inside}/X /tmp/.X11-unix/X{number} && exec \"$@\""
            signal.signal(signal.SIGINT, lambda *_: None)
            with open("/dev/tty") as terminal:
                # With a terminal of its own the program gets Ctrl+C itself
                return subprocess.run(["docker", "exec", "-it", "-w", "/repo", "-e", f"DISPLAY=:{number}",
                                       "-e", f"XAUTHORITY={inside}/key", BOX, "sh", "-c", place, "sh", *command],
                                      stdin=terminal).returncode
    except subprocess.CalledProcessError:
        stop("xauth could not pass on the key of the display")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
