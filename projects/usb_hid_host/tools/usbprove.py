"""USB drive on the Pano, three proofs: writing, sharing the bus with the mouse and keyboard, being pulled out.

This OVERWRITES about 80 KB in the middle of the drive. Run it only with a drive that holds nothing you need.
"""
import os, sys, time; sys.path.insert(0, "projects/usb_hid_host/tools")
from collections import Counter
import usbdrive as d
from usbstart import follow, judge
u, get, say = d.u, d.get, lambda *x: print(*x, flush=True)
def ready(seconds):
    """Waits for a drive that answers. Returns its number of sectors."""
    end = time.time() + seconds; remind = time.time() + 15
    while time.time() < end:
        if time.time() > remind: say("    still waiting for the drive, take your time"); remind += 15
        if get(d.STATE)[0] & 1:
            if d.scsi([0]*6)[0] == 0:
                status, data, count, _ = d.scsi([0x25] + [0]*9, 8)
                if status == 0 and count == 8:
                    if data[4:] != b"\0\0\x02\0": raise SystemExit("this test wants 512-byte sectors")
                    return int.from_bytes(data[:4], "big") + 1
            else: d.sense()
        time.sleep(0.2)
def fill(data):
    """Puts 2 KB into the board, checked."""
    words = [int.from_bytes(data[i:i + 4], "little") for i in range(0, 2048, 4)]
    for i in range(0, 512, 4):
        for _ in range(20):
            for k in range(i, i + 4): u.write(d.SEND + 4*k, words[k], check=False)
            if get(*(d.SEND + 4*k for k in range(i, i + 4))) == words[i:i + 4]: break
        else: raise RuntimeError("the board's memory does not take the data")
def cdb(op, lba, sectors): return bytes([op, 0]) + lba.to_bytes(4, "big") + b"\0" + sectors.to_bytes(2, "big") + b"\0"
def write(lba, sectors): return d.scsi(cdb(0x2a, lba, sectors), sectors*512, wait=30, write=True)
def read(lba, sectors=4): return d.scsi(cdb(0x28, lba, sectors), sectors*512, wait=30)
def writing(middle):
    parts = [os.urandom(2048) for _ in range(6)]
    for n, part in enumerate(parts):
        fill(part); status = write(middle + 4*n, 4)[0]
        if status != 0: say(f"  write {n + 1} failed: {status}, {d.sense()}"); return False
    good = sum(read(middle + 4*n)[1] == part for n, part in enumerate(parts))
    say(f"  6 different pieces of 2 KB written, {good} of 6 read back exactly")
    status, _, count, seconds = write(middle + 100, 128)                        # 64 KB: the last piece, 32 times
    say(f"  last four bytes handed to the USB core: {get(d.M + 0x2c)[0]:08x}, meant: {parts[-1][-4:].hex()}")
    if status != 0: say(f"  64 KB write failed: {status}, {d.sense()}"); return False
    say(f"  64 KB in one go at {count/seconds/1000:.0f} KB/s")
    spots = (0, 4, 8, 36, 64, 92, 120, 124)
    big = sum(read(middle + 100 + s)[1] == parts[-1] for s in spots)
    again = sum(read(middle + 4*n)[1] == part for n, part in enumerate(parts))
    say(f"  {big} of {len(spots)} places in it read back exactly, and {again} of 6 earlier pieces are untouched")
    status = d.scsi([0x35] + [0]*9, wait=30)[0]
    say("  the drive says it has stored everything" if status == 0 else f"  flush: {d.sense()} (many sticks do not know this command)")
    globals()["kept"] = (middle, parts[0])
    return good == 6 and big == len(spots) and again == 6
def sharing():
    S = u.S
    say("\n\a>>> GET READY: in 10 seconds, move the mouse and type at the same time."); time.sleep(10)
    say("\a>>> NOW: MOVE THE MOUSE in circles and TYPE, without stopping, until I say stop."); time.sleep(3)
    d.start(cdb(0x28, 0, 8192), 8192*512)                                       # 4 MB, about 6 seconds
    u.write(S + 0x04, 0)
    for r, v in ((0x00, 1), (0x20, 1), (0x10, 0), (0x14, 0), (0x30, 0), (0x2c, 32000)): u.write(S + r, v)
    u.write(S + 0x0c, 1, check=False); time.sleep(0.05)
    u.write(S + 0x24, 0); u.write(S + 0x24, 1); u.write(S + 0x04, 1); time.sleep(0.2)
    during = not get(d.STATE)[0] & 2; end = time.time() + 40
    while not get(d.STATE)[0] & 2 and time.time() < end: time.sleep(0.1)
    state, residue, clocks = get(d.STATE, d.RESIDUE, d.RESIDUE + 4); u.write(d.GO, 0)
    ok = state >> 2 & 3 == 0 and state & 2 and residue == 0
    say("\a>>> STOP, you can let go. Fetching the recording, one to three minutes.")
    say(f"  4 MB read with everything in use: " + (f"good, {8192*512/(clocks/d.MHZ/1e6)/1000:.0f} KB/s" if ok else f"FAILED, state {state:x}"))
    if get(S + 0x28) != [1]: u.write(S + 0x2c, 4); time.sleep(0.1)
    level, words = get(S + 0x34)[0], []
    while len(words) < level: words += u.read(*[S + 0x38]*4, tries=1) or [-1]*4
    got, ms = follow(words)
    real = [e for e in got if "token" in e and not e["gap"] and e["res"] is not None and len(e["token"]) == 3 and e["token"][0] == 0x49]
    at = lambda e: (e["token"][1] & 127, e["token"][1] >> 7 | (e["token"][2] & 7) << 1)
    drive = {at(e) for e in real if len(e["reply"]) == 67}
    packets = [e["t"] for e in real if at(e) in drive]
    say(f"  recorded {ms:.0f} ms of the bus while the drive was busy: {during}. {len(packets)} drive packets in it")
    others = {}
    for e in real:
        if at(e)[1] and at(e) not in drive and packets and packets[0] < e["t"] < packets[-1]: others.setdefault(at(e), []).append(e)
    for (address, ep), es in sorted(others.items()):
        times = [e["t"] for e in es]; gap = max((b - a for a, b in zip(times, times[1:])), default=0)
        kinds = Counter(judge(e)[0] for e in es)
        say(f"  device {address}.{ep}: asked {len(es)} times in between, longest pause {gap:.1f} ms, " + ", ".join(f"{k} {n}" for k, n in kinds.items()))
    moved = sum(judge(e)[0] == "data" for es in others.values() for e in es)
    say(f"  {moved} mouse or keyboard reports came through in the middle of the drive's data")
    return bool(ok and during and others)
def sharing_fast():
    """High-Speed: the bus is too fast for a recording, so the board counts the reports of mouse and keyboard."""
    reports = lambda: (lambda n: (n & 0xffff, n >> 16))(get(0x11808)[0])
    say(f"  other devices working: {bin(get(0x11800)[0] & 15).count('1')}")
    say("\n\a>>> GET READY: in 10 seconds, move the mouse and type at the same time."); time.sleep(10)
    say("\a>>> NOW: MOVE THE MOUSE in circles and TYPE, without stopping, until I say stop."); time.sleep(3)
    before = reports(); total = good = 0; seconds = 0.0
    for _ in range(6):                                                          # 16 MB each
        status, _, count, took = d.scsi(cdb(0x28, 0, 32768), 32768*512, wait=60)
        good += status == 0 and count == 32768*512; total += count; seconds += took
    after = reports(); keys, moves = ((b - a) & 0xffff for a, b in zip(before, after))
    say("\a>>> STOP, you can let go.")
    if not seconds: say("  every read failed"); return False
    say(f"  {good} of 6 reads of 16 MB were good, {total/seconds/1000:.0f} KB/s with everything in use, {seconds:.0f} seconds")
    say(f"  meanwhile {keys} reports from the keyboard and {moves} from the mouse")
    return bool(good == 6 and keys and moves)
def pulling():
    before = get(0x11800)[0] & 15
    say("\n\a>>> PULL THE USB DRIVE OUT NOW. The test waits for you, up to 5 minutes.")
    limit = time.time() + 300
    while time.time() < limit:                                                  # 32 MB each, until it is pulled
        d.start(cdb(0x28, 0, 65535), 65535*512); end = time.time() + 120
        while not get(d.STATE)[0] & 2:
            if time.time() > end: u.write(d.GO, 0); say("  the command never ended"); return False
            time.sleep(0.1)
        if get(d.STATE)[0] >> 2 & 3: break
        if d.speed() == "Full-Speed": say("    still in, reading on")
    status = get(d.STATE)[0] >> 2 & 3; u.write(d.GO, 0); was = d.speed()
    if status == 0: say("  the drive was not pulled"); return False
    end = time.time() + 5
    while get(d.STATE)[0] & 1 and time.time() < end: time.sleep(0.1)
    after = get(0x11800)[0] & 15; gone = not get(d.STATE)[0] & 1
    say(f"  the read ended with status {status} (2 = USB failure), drive gone: {gone}")
    say(f"  other devices working: {bin(before).count('1')} before, {bin(after).count('1')} after")
    say("\n\a>>> PLUG THE SAME DRIVE BACK IN NOW. The test waits for you, up to 2 minutes.")
    if not ready(120): say("  the drive did not come back"); return False
    say(f"  the drive is back, {was}, other devices working: {bin(get(0x11800)[0] & 15).count('1')}")
    same = "kept" in globals() and read(kept[0])[1] == kept[1]
    say(f"  what we wrote before is still on it: {same}")
    return bool(status == 2 and gone and same)
def restarting():
    """Only the core starts again, the drive stays in: every start has to find it."""
    good, times = 0, []
    for _ in range(5):
        u.write(0x11804, 1); time.sleep(0.5); u.write(0x11804, 0); start = time.time()
        while time.time() < start + 15 and not get(d.STATE)[0] & 1: time.sleep(0.05)
        if get(d.STATE)[0] & 1: good += 1; times.append(f"{time.time() - start:.1f}")
    say(f"  {good} of 5 starts found the drive, after {', '.join(times) or 'no'} seconds")
    return good == 5
def main():
    if not get(d.STATE)[0] & 1: say("\a>>> PLUG THE USB DRIVE INTO THE PANO NOW. The test waits for you, up to 5 minutes.")
    sectors = ready(300)
    if not sectors: raise SystemExit("no drive that answers")
    say(f"drive with {sectors} sectors, USB state {get(0x11800)[0]:#x}, {d.speed()}")
    if "--erase" not in sys.argv: raise SystemExit("This test overwrites part of the drive. Add --erase if that is fine.")
    result = []
    for name, test in (("WRITING", lambda: writing(sectors // 2)), ("SHARING THE BUS", sharing), ("PULLING IT OUT", pulling), ("PULLING IT OUT AGAIN", pulling), ("RESTARTING THE CORE", restarting)):
        say(f"\n===== {name}")
        if test is sharing and d.speed() == "High-Speed": test = sharing_fast
        try: ok = test()
        except Exception as e: say(f"  stopped: {type(e).__name__} {e}"); ok = False
        result.append((name, ok))
    say("\n===== RESULT")
    for name, ok in result: say(f"  {'OK    ' if ok else 'FAILED'}  {name}")
if __name__ == "__main__": main()
