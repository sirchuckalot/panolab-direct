"""Supervise the installed access processes and wait for their RPC sockets."""
import os
import signal
import socket
import subprocess
import sys
import time

GIT_SOCKET = "/repo-rpc/panolab-git.sock"
GATEWAY = ["python3", "-u", "/usr/local/bin/panolab-repo-gateway.py"]
MANAGER = ["/usr/local/bin/panolab-manager"]
STARTUP_TIMEOUT = 15
SHUTDOWN_TIMEOUT = 5


def socket_ready(path):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(0.1)
        try:
            client.connect(path)
        except (FileNotFoundError, ConnectionRefusedError, TimeoutError):
            return False
    return True


def signal_group(child, signum):
    try:
        os.killpg(child.pid, signum)
    except ProcessLookupError:
        pass


def main():
    stopping = False

    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    children = []
    try:
        services = [("Git gateway", GATEWAY, GIT_SOCKET, STARTUP_TIMEOUT)]
        for name, command, _, _ in services:
            children.append((name, subprocess.Popen(command, start_new_session=True)))

        started = time.monotonic()
        while not stopping:
            for name, child in children:
                if child.poll() is not None:
                    print(f"{name} exited during startup ({child.returncode})", file=sys.stderr)
                    return 1
            pending = [(name, timeout) for name, _, path, timeout in services
                       if not socket_ready(path)]
            if not pending:
                break
            for name, timeout in pending:
                if time.monotonic() - started >= timeout:
                    print(f"{name} socket did not become ready", file=sys.stderr)
                    return 1
            time.sleep(0.1)
        if stopping:
            return 0

        manager = subprocess.Popen(
            MANAGER, env=dict(os.environ, HOME="/tmp"), start_new_session=True
        )
        children.append(("Manager", manager))
        while not stopping:
            for name, child in children:
                if child.poll() is not None:
                    print(f"{name} exited ({child.returncode})", file=sys.stderr)
                    return 1
            time.sleep(0.2)
        return 0
    finally:
        for _, child in reversed(children):
            signal_group(child, signal.SIGTERM)
        deadline = time.monotonic() + SHUTDOWN_TIMEOUT
        for _, child in reversed(children):
            try:
                child.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                pass
        for _, child in reversed(children):
            # A gateway subprocess can still be alive after its parent exits.
            signal_group(child, signal.SIGKILL)
            child.wait()


if __name__ == "__main__":
    raise SystemExit(main())
