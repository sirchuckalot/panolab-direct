#!/usr/bin/python3 -I
"""Owner-local, cold-start XPCU initialization and ordered IDCODE detection."""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import sys
import time

INSTALL = Path("/usr/local/libexec/panolab-jtag")
CONFIG = Path("/etc/panolab-jtag/enrollment.json")
LOCK = Path("/etc/panolab-jtag/detect.lock")
USB = Path("/sys/bus/usb/devices")
USB_NODES = Path("/dev/bus/usb")
WARM = "03fd:0008"  # Hardcoded in the v1.2.0 XPCU driver.
JTAG_FREQUENCY_HZ = "750000"
TIMEOUT = 20
OUTPUT_LIMIT = 16384
MAX_CHAIN = 16


class Rejected(Exception):
    """A bounded result code safe to return to the operator."""


def trusted_file(path):
    for component in reversed([path, *path.parents]):
        info = component.lstat()
        expected = stat.S_ISREG if component == path else stat.S_ISDIR
        if not expected(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise Rejected("untrusted_installation")
    return path


def require_digest(path, expected):
    with trusted_file(path).open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise Rejected("enrollment_digest_mismatch")


def read_enrollment():
    with trusted_file(CONFIG).open("rb") as stream:
        data = stream.read(4097)
    if len(data) > 4096:
        raise Rejected("invalid_enrollment")
    try:
        cfg = json.loads(data)
        if set(cfg) != {
            "uid", "port", "cold", "loader_sha256", "firmware_sha256", "chain"
        }:
            raise ValueError()
        port = Path(cfg["port"])
        if (
            type(cfg["uid"]) is not int or cfg["uid"] <= 0
            or not port.is_relative_to("/sys/devices") or ".." in port.parts
            or not re.fullmatch(r"[1-9][0-9]*-[1-9][0-9]*(?:\.[1-9][0-9]*)*", port.name)
            or not re.fullmatch(r"03fd:[0-9a-f]{4}", cfg["cold"])
            or cfg["cold"] in {"03fd:0000", WARM}
            or not all(re.fullmatch(r"[0-9a-f]{64}", cfg[key])
                       for key in ("loader_sha256", "firmware_sha256"))
            or type(cfg["chain"]) is not list
            or not 1 <= len(cfg["chain"]) <= MAX_CHAIN
        ):
            raise ValueError()
        for entry in cfg["chain"]:
            if (
                set(entry) != {"idcode", "ignore_revision"}
                or not re.fullmatch(r"[0-9a-f]{8}", entry["idcode"])
                or int(entry["idcode"], 16) & 1 != 1
                or type(entry["ignore_revision"]) is not bool
            ):
                raise ValueError()
        return cfg
    except (ValueError, TypeError, KeyError) as exc:
        raise Rejected("invalid_enrollment") from exc


def enrolled_device(cfg, expected):
    """Observe only USB identities and check permissions without opening USB."""
    matches = []
    for path in USB.iterdir():
        try:
            real = path.resolve(strict=True)
            vid = (real / "idVendor").read_text().strip()
            pid = (real / "idProduct").read_text().strip()
            bus = int((real / "busnum").read_text())
            number = int((real / "devnum").read_text())
            generation = real.stat().st_ino
        except FileNotFoundError:
            continue  # USB interfaces and devices concurrently removed.
        identity = f"{vid}:{pid}"
        node = USB_NODES / f"{bus:03d}" / f"{number:03d}"
        selected = str(real) == cfg["port"] and identity == expected
        if selected or identity in (cfg["cold"], WARM):
            matches.append((selected, node, generation))
    if len(matches) != 1 or not matches[0][0]:
        raise Rejected("missing_ambiguous_or_wrong_cable")
    _, node, generation = matches[0]
    if not stat.S_ISCHR(node.lstat().st_mode) or not os.access(node, os.R_OK | os.W_OK):
        raise Rejected("usb_permissions")
    for other in USB_NODES.glob("*/*"):
        if other != node and os.access(other, os.W_OK):
            raise Rejected("usb_permissions")
    return node, generation


def run_loader(loader, firmware, cold):
    args = [
        str(loader), "--cable", "xilinxPlatformCableUsb",
        "--pid", "0x" + cold.split(":")[1],
        "--probe-firmware", str(firmware), "--freq", JTAG_FREQUENCY_HZ, "--detect",
    ]
    deadline = time.monotonic() + TIMEOUT
    output = bytearray()
    with subprocess.Popen(
        args, cwd="/", env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        start_new_session=True,
    ) as child:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(child.stdout, selectors.EVENT_READ)
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise Rejected("loader_timeout")
                    chunk = os.read(child.stdout.fileno(), 4096)
                    if not chunk:
                        break
                    output.extend(chunk)
                    if len(output) > OUTPUT_LIMIT:
                        raise Rejected("loader_output_limit")
            if child.wait(timeout=max(0, deadline - time.monotonic())):
                raise Rejected("loader_failed")
        except subprocess.TimeoutExpired as exc:
            raise Rejected("loader_timeout") from exc
        finally:
            if child.returncode is None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    return output.decode("ascii", errors="replace")


def verify_chain(output, expected):
    """Compare the loader's reported words, which may already be normalized."""
    chain = []
    index = None
    for line in output.splitlines():
        line = line.strip()
        if line.startswith("index"):
            match = re.fullmatch(r"index ([0-9]{1,2}):", line)
            if index is not None or not match or int(match[1]) != len(chain):
                raise Rejected("invalid_chain_output")
            index = int(match[1])
        elif line.startswith("idcode"):
            match = re.fullmatch(r"idcode\s+0x([0-9a-fA-F]{1,8})", line)
            if index is None or not match or len(chain) >= MAX_CHAIN:
                raise Rejected("invalid_chain_output")
            chain.append(int(match[1], 16))
            index = None
    if index is not None or len(chain) != len(expected):
        raise Rejected("unexpected_chain")
    for actual, entry in zip(chain, expected):
        mask = 0x0FFFFFFF if entry["ignore_revision"] else 0xFFFFFFFF
        if actual & mask != int(entry["idcode"], 16) & mask:
            raise Rejected("unexpected_chain")
    return [f"{code:08x}" for code in chain]


def detect():
    cfg = read_enrollment()
    if os.getuid() != cfg["uid"] or os.geteuid() != cfg["uid"]:
        raise Rejected("wrong_runtime_identity")
    with trusted_file(LOCK).open("rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise Rejected("busy") from exc
        loader = INSTALL / "openFPGALoader"
        firmware = INSTALL / "cable.hex"
        require_digest(loader, cfg["loader_sha256"])
        require_digest(firmware, cfg["firmware_sha256"])
        cold_node, cold_generation = enrolled_device(cfg, cfg["cold"])
        output = run_loader(loader, firmware, cfg["cold"])
        warm_node, warm_generation = enrolled_device(cfg, WARM)
        if cold_node == warm_node or cold_generation == warm_generation:
            raise Rejected("reenumeration_mismatch")
        return verify_chain(output, cfg["chain"])


def main():
    try:
        if len(sys.argv) != 1:
            raise Rejected("arguments_forbidden")
        result = {"status": "detected", "idcodes": detect()}
    except Rejected as exc:
        result = {"status": "rejected", "reason": str(exc)}
    except OSError:
        result = {"status": "rejected", "reason": "host_io_failure"}
    print(json.dumps(result))
    return 0 if result["status"] == "detected" else 1


if __name__ == "__main__":
    sys.exit(main())
