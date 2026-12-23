"""host/board.py with a pretend board. No Docker, USB or network."""
import contextlib, hashlib, importlib.util, io, json, os, re, socket, tempfile, threading, unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("board", str(HERE / "board.py"))
board = importlib.util.module_from_spec(spec)
spec.loader.exec_module(board)
GOOD = "DONE=1 INIT_B=1 GWE=1 GTS_CFG_B=1 GHIGH_B=1 ID_ERROR=0 CRC_ERROR=0"


class Pretend:
    """A cold cable and a board whose flash can give a wrong bit on chosen reads."""
    def __init__(self, wrong=()):
        self.flash = bytearray(hashlib.sha512(b"flash").digest() * (board.FLASH // 64))
        self.flash[0x40000:0x40014] = b"\xff" * 16 + b"\xaa\x99\x55\x66"
        self.pid, self.bridge, self.reads, self.wrong, self.calls = "000d", False, 0, wrong, []

    def loader(self, *options, limit=300):
        self.calls.append(options)
        if self.pid == "000d":
            self.pid = "0008"
            return 1, "FX2: fail to open device"
        if options == ("--detect",):
            return 0, "\tidcode 0x401d093\n"
        if "-f" in options:
            self.bridge = True
        if options == ("--reset",):
            self.bridge = False
        if "--dump-flash" in options:
            assert self.bridge
            start, size = int(options[2], 16), int(options[4])
            self.part = bytearray(self.flash[start:start + size])
            if self.reads in self.wrong:
                self.part[5] ^= 1
            self.reads += 1
        return 0, GOOD if "STAT" in options else ""

    def inside(self, *command, text=True, limit=300):
        return 0, bytes(self.part) if command[0] == "cat" else ""


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name, value in dict(PRIVATE=self.folder / "private", WORK=self.folder / "work").items():
            self.enterContext(mock.patch.object(board, name, value))
        self.enterContext(mock.patch.object(board.time, "sleep"))

    def run_with(self, device, step):
        with mock.patch.multiple(board, loader=device.loader, inside=device.inside, cable=lambda: device.pid), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            step()
        return out.getvalue()

    def test_copy_is_exact_and_private_and_never_writes(self):
        device = Pretend()
        said = self.run_with(device, board.copy)
        [saved] = board.PRIVATE.glob("flash-*/flash.bin")
        self.assertEqual(saved.read_bytes(), bytes(device.flash))
        self.assertEqual(saved.stat().st_mode & 0o777, 0o400)
        self.assertIn("start at: 0x40000\n", said)
        self.assertIn("runs its own design again", said)
        self.assertFalse(device.bridge)
        self.assertFalse([c for c in device.calls if "--write-flash" in c or "--write-sram" in c])

    def test_one_wrong_bit_in_either_read_is_settled_by_a_third(self):
        for wrong in (3, 20):
            device = Pretend(wrong=(wrong,))
            self.run_with(device, board.copy)
            for saved in board.PRIVATE.glob("flash-*/flash.bin"):
                self.assertEqual(saved.read_bytes(), bytes(device.flash))
                saved.unlink()
                saved.with_name("flash.bin.sha256").unlink()
                saved.parent.rmdir()

    def test_unreliable_reads_save_nothing_and_restore_the_board(self):
        device = Pretend(wrong=(3, *range(33, 40)))
        with mock.patch.object(Pretend, "inside", lambda self, *c, **o: (0, os.urandom(len(self.part)) if c[0] == "cat" and self.reads > 32 else bytes(self.part) if c[0] == "cat" else "")):
            with self.assertRaises(board.Stop):
                self.run_with(device, board.copy)
        self.assertFalse(board.PRIVATE.exists())
        self.assertEqual(device.calls[-2], ("--reset",))

    def test_identity(self):
        answers = iter(["01:00:00:00:00:01", "02-00-00-00-00-1F", "n", "02 00 00 00 00 10", "y", "AB-12", "y"])
        with mock.patch("builtins.input", lambda _: next(answers)), contextlib.redirect_stdout(io.StringIO()):
            board.identity()
        kept = board.PRIVATE / "board.json"
        self.assertEqual(kept.stat().st_mode & 0o777, 0o600)
        found = json.loads(kept.read_text())
        self.assertEqual([found[k] for k in ("serial", "factory_mac", "application_b_mac")],
                         ["AB-12", "02:00:00:00:00:10", "02:00:00:00:00:12"])

    def test_registers(self):
        server = self.enterContext(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        server.bind(("127.0.0.1", 1234))

        def answer():
            asked, sender = server.recvfrom(1500)
            self.assertEqual(asked.hex(), "4e6f104400000000" "000f0003" "00000000" "0000000c0000001000000014")
            server.sendto(bytes.fromhex("4e6f104400000000" "000f0300" "00000000" "080100000000000000000002"), sender)
        thread = threading.Thread(target=answer)
        thread.start()
        self.assertEqual(board.registers("127.0.0.1", 3, 3), [0x08010000, 0, 2])
        thread.join()


if __name__ == "__main__":
    unittest.main()
