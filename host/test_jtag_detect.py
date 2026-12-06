"""Offline regression tests. All USB observations and loader data are synthetic."""

from contextlib import ExitStack
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "jtag_detect", Path(__file__).with_name("jtag-detect.py")
)
jtag = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jtag)

CHAIN = [{"idcode": "0401d093", "ignore_revision": False}]
OUTPUT = (
    "FX2 version:    0404\nCPLD version:   1200\nConst0 version: b503\n"
    "Const1 version: 0400\nConst2 version: 0506\nstatus 43 connected: yes\n"
    "Jtag frequency : requested 750000 Hz -> real 750000 Hz\n"
    "index 0:\n\tidcode 0x401d093\n\tmanufacturer xilinx\n"
    "\tfamily spartan6\n\tmodel  xc6slx150\n\tirlength 6\n"
)


class DetectTest(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/repo/build")))
        lock = folder / "lock"
        lock.touch()
        cfg = {"uid": 42, "cold": "03fd:000d", "chain": CHAIN,
               "loader_sha256": "1" * 64, "firmware_sha256": "2" * 64}
        stack.enter_context(patch.object(jtag, "read_enrollment", return_value=cfg))
        stack.enter_context(patch.object(jtag.os, "getuid", return_value=42))
        stack.enter_context(patch.object(jtag.os, "geteuid", return_value=42))
        stack.enter_context(patch.object(jtag, "LOCK", lock))
        stack.enter_context(patch.object(jtag, "trusted_file", side_effect=lambda path: path))
        self.digest = stack.enter_context(patch.object(jtag, "require_digest"))
        self.device = stack.enter_context(patch.object(jtag, "enrolled_device"))
        self.device.side_effect = [("cold", 1), ("warm", 2)]
        self.loader = stack.enter_context(patch.object(jtag, "run_loader", return_value=OUTPUT))

    def test_detect(self):
        self.assertEqual(jtag.detect(), ["0401d093"])
        self.assertEqual([call.args[1] for call in self.device.call_args_list],
                         ["03fd:000d", jtag.WARM])
        self.assertEqual(self.loader.call_args.args, (
            jtag.INSTALL / "openFPGALoader", jtag.INSTALL / "cable.hex", "03fd:000d"
        ))

    def test_bad_digest_or_cold_observation_prevents_loader(self):
        for dependency in (self.digest, self.device):
            with self.subTest(dependency=dependency), patch.object(
                dependency, "side_effect", jtag.Rejected("bad_input")
            ):
                with self.assertRaisesRegex(jtag.Rejected, "bad_input"):
                    jtag.detect()
                self.loader.assert_not_called()

    def test_wrong_warm_observation(self):
        self.device.side_effect = [("cold", 1), jtag.Rejected("wrong_cable")]
        with self.assertRaisesRegex(jtag.Rejected, "wrong_cable"):
            jtag.detect()

    def test_stale_generation(self):
        self.device.side_effect = [("cold", 1), ("warm", 1)]
        with self.assertRaisesRegex(jtag.Rejected, "reenumeration_mismatch"):
            jtag.detect()

    def test_exclusive(self):
        with jtag.LOCK.open("rb") as lock:
            jtag.fcntl.flock(lock, jtag.fcntl.LOCK_EX)
            with self.assertRaisesRegex(jtag.Rejected, "busy"):
                jtag.detect()
        self.loader.assert_not_called()


class UsbObservationTest(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/repo/build")))
        self.sysfs = self.root / "devices"
        self.sysfs.mkdir()
        self.nodes = self.root / "usb"
        (self.nodes / "001").mkdir(parents=True)
        self.selected = self.add_device("1-2", 3, "000d")
        self.cfg = {"port": str(self.sysfs / "1-2"), "cold": "03fd:000d"}
        stack.enter_context(patch.object(jtag, "USB", self.sysfs))
        stack.enter_context(patch.object(jtag, "USB_NODES", self.nodes))
        stack.enter_context(patch.object(jtag.stat, "S_ISCHR", return_value=True))
        self.allowed = {self.selected}
        stack.enter_context(patch.object(jtag.os, "access",
                                         side_effect=lambda node, mode: node in self.allowed))

    def add_device(self, port, number, pid):
        device = self.sysfs / port
        device.mkdir()
        for key, value in {"idVendor": "03fd", "idProduct": pid,
                           "busnum": "1", "devnum": str(number)}.items():
            (device / key).write_text(value + "\n")
        node = self.nodes / "001" / f"{number:03d}"
        node.touch()
        return node

    def test_only_enrolled_cold_device(self):
        self.assertEqual(jtag.enrolled_device(self.cfg, self.cfg["cold"])[0], self.selected)

    def test_ambiguous_even_when_second_device_has_no_permission(self):
        self.add_device("1-3", 4, "0008")
        with self.assertRaisesRegex(jtag.Rejected, "missing_ambiguous_or_wrong_cable"):
            jtag.enrolled_device(self.cfg, self.cfg["cold"])

    def test_wrong_port_or_wrong_phase(self):
        for cfg, phase in (({**self.cfg, "port": "wrong"}, self.cfg["cold"]),
                           (self.cfg, jtag.WARM)):
            with self.subTest(cfg=cfg, phase=phase), self.assertRaisesRegex(
                jtag.Rejected, "missing_ambiguous_or_wrong_cable"
            ):
                jtag.enrolled_device(cfg, phase)

    def test_unrelated_writable_usb_node(self):
        self.allowed.add(self.add_device("1-3", 4, "1234"))
        with self.assertRaisesRegex(jtag.Rejected, "usb_permissions"):
            jtag.enrolled_device(self.cfg, self.cfg["cold"])


class ChainTest(unittest.TestCase):
    def test_reject_bad_output_and_wrong_chain(self):
        for output in ("", "index 0:\n", "idcode 0x1401d093\n",
                       OUTPUT.replace("index 0", "index 1"),
                       OUTPUT.replace("401d093", "401d091"), OUTPUT * 2):
            with self.subTest(output=output), self.assertRaises(jtag.Rejected):
                jtag.verify_chain(output, CHAIN)

    def test_order_and_revision(self):
        second = {"idcode": "12345679", "ignore_revision": False}
        first = {**CHAIN[0], "ignore_revision": True}
        output = (
            OUTPUT.replace("0x401d093", "0x3401d093") + "index 1:\n idcode 0x12345679\n"
        )
        self.assertEqual(jtag.verify_chain(output, [first, second]), ["3401d093", "12345679"])
        for expected in (
            [second, first],
            [first, {**second, "idcode": "22345679"}],
            CHAIN + [second],
        ):
            with self.assertRaisesRegex(jtag.Rejected, "unexpected_chain"):
                jtag.verify_chain(output, expected)


class LoaderTest(unittest.TestCase):
    def test_bounded_subprocess_and_fixed_arguments(self):
        real_popen = subprocess.Popen
        tests = [
            ("print('synthetic')", "synthetic\n"),
            ("raise SystemExit(2)", "loader_failed"),
            ("print('x' * 20000)", "loader_output_limit"),
            ("import time; time.sleep(5)", "loader_timeout"),
        ]
        for script, expected in tests:
            def fake_popen(args, **kwargs):
                self.assertEqual(args, ["/loader", "--cable", "xilinxPlatformCableUsb",
                                        "--pid", "0x000d", "--probe-firmware",
                                        "/cable.hex", "--freq", "750000", "--detect"])
                return real_popen([sys.executable, "-c", script], **kwargs)

            with self.subTest(script=script), patch.object(
                jtag.subprocess, "Popen", side_effect=fake_popen
            ), patch.object(jtag, "TIMEOUT", 1):
                if expected.endswith("\n"):
                    self.assertEqual(jtag.run_loader("/loader", "/cable.hex", "03fd:000d"), expected)
                else:
                    with self.assertRaisesRegex(jtag.Rejected, expected):
                        jtag.run_loader("/loader", "/cable.hex", "03fd:000d")


if __name__ == "__main__":
    unittest.main()
