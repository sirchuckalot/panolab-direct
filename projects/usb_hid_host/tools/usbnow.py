import sys, time; sys.path.insert(0, "projects/usb_hid_host/tools")
import usbscope as u
from collections import Counter
NAMES = {0x5: "SOF", 0xd: "SETUP", 0x9: "IN", 0x1: "OUT", 0x3: "DATA0", 0xb: "DATA1", 0x2: "ACK", 0xa: "NAK", 0xe: "STALL"}
def packets(words):
    t, now, last, out, host, dev = 0, 0, 1, [], [], []
    for w in words:
        if w >> 20 & 1:
            count = w & 0xfffff; t += count
            if host and now & 11 == 10 and count < 4: host += [now >> 12 & 255]*count
            continue
        t += 1; now = w; d, n, s, o = (w >> i & 1 for i in range(4))
        if o and n and not d: host.append(w >> 12 & 255); start = start if len(host) > 1 else t
        if s and host: out.append((start/60, "core", host)); host = []
        if d and last and n: dev.append(w >> 4 & 255); begin = begin if len(dev) > 1 else t
        if not d and dev: out.append((begin/60, "device", dev)); dev = []
        last = d
    return out, t/60000, now
def name(who, b):
    if who == "core" and b[0] >> 6 == 2: return "MODE"
    n = NAMES.get(b[0] & 15, "?")
    if n in ("SETUP", "IN", "OUT") and len(b) == 3: n += f" to {b[1] & 127}.{(b[1] >> 7) + (b[2] & 7)*2}"
    return n
def main():
    text, quiet = "", time.time()
    while time.time() - quiet < 6 and len(text) < 3000:
        got = u.read(0x11008, 0x11000, tries=1)
        if got and not got[0] & 1: text += chr(got[1] & 255); quiet = time.time()
    print("NEW TEXT:", repr(text[-600:]) if text else "none in 6 seconds")
    print("STATE", hex((u.read(0x11800) or [0])[0]))
    for _ in range(8):
        words = u.capture(0, 0, length=2400, wait=10)
        if words != "lost": break
        time.sleep(1.2); u.link.setblocking(False)
        try:
            while True: u.link.recv(1500)
        except OSError: pass
        u.link.settimeout(1)
    if words is None: raise SystemExit("the recorder did not finish")
    if words == "lost": raise SystemExit("Wi-Fi lost part of every recording, run it again")
    got, ms, now = packets(words)
    print(f"RECORDED {ms:.1f} ms, {len(got)} packets. Bus at the end: dir={now & 1} nxt={now >> 1 & 1} stp={now >> 2 & 1} out={now >> 12 & 255:02x}")
    for (who, n), c in sorted(Counter((w, name(w, b)) for _, w, b in got).items()): print(f"  {who:6} {n:14} {c}")
    print("LAST PACKETS WITHOUT SOF:")
    for t, who, b in [p for p in got if name(p[1], p[2]) != "SOF"][-40:]:
        print(f"{t:10.1f} us  {who:6} {name(who, b):14}", " ".join(f"{x:02x}" for x in b[:14]))
if __name__ == "__main__": main()
