# SPDX-License-Identifier: GPL-3.0-or-later
"""Restarts MiSTeward on the Pano G2 and shows what it prints: the files of the USB drive. Nothing is written to the drive.

--core  for a design with a MiSTer core: goes on until the core has its files from the drive and runs"""
import sys
import time

sys.path.insert(0, "projects/usb_hid_host/tools")
import usbscope as u

RESTART, TAKEN, STATE, PRINTED, DATA = 0x12800, 0x12804, 0x12808, 0x1280c, 0x13000


GOOD, BAD = "CORE READY", ("No MiSTer core", "has stopped answering", "does not deliver the file", "too many pieces")


def main():
    core = "--core" in sys.argv[1:]
    u.write(RESTART, 1)
    u.write(TAKEN, 0)
    u.write(RESTART, 0)
    taken, text, quiet, told = 0, "", time.time(), False
    while True:
        got = u.read(STATE, PRINTED)
        if got is None:
            raise SystemExit("\nSTOPPED: the board does not answer")
        state, printed = got
        if printed > taken:
            first, last = taken//4, (min(printed, taken + 1024) + 3)//4
            data = b""
            for i in range(first, last, 4):
                part = u.read(*[DATA + n % 512*4 for n in range(i, min(i + 4, last))])
                if part is None:
                    raise SystemExit("\nSTOPPED: the board does not answer")
                data += b"".join(w.to_bytes(4, "little") for w in part)
            end = min(printed, taken + 1024)
            new = data[taken - first*4:end - first*4].decode("latin-1").replace("\r", "")
            print(new, end="", flush=True)
            text, taken, quiet = text + new, end, time.time()
            u.write(TAKEN, taken)
        elif text.rstrip().endswith((GOOD if core else "LIST DONE", "as expected", "found")) or "FatFs error" in text:
            break
        elif core and time.time() - quiet > 3 and any(word in text for word in BAD):
            break
        elif time.time() - quiet > 60:
            raise SystemExit(f"\nSTOPPED: nothing new for a minute. Drive there: {state & 1}, command running: {state >> 1 & 1}")
        elif not state & 1 and not told and time.time() - quiet > 5:
            told = True
            print("(plug a USB drive into the Pano)", flush=True)
        time.sleep(0.05)
    if core and "There is no " in text:
        raise SystemExit("\nSTOPPED: the core runs, but without its game. The file above is missing on the drive")
    if not text.rstrip().endswith(GOOD if core else "LIST DONE"):
        raise SystemExit("\nSTOPPED: MiSTeward runs on the Pano, but " + ("the core does not" if core else "there is no list"))
    print("\nMISTEWARD ON THE PANO: OK")


if __name__ == "__main__":
    main()
