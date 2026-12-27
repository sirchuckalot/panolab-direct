# Watches the Pano while you type and use the mouse. It only reads.
import re, socket, sys, time; sys.path.insert(0, "projects/usb_hid_host/tools")
import usbscope as u
part, tag = "", 0
def read(*addresses, tries=5):
    """Like usbscope's read, but every question has a number, so a late answer is never taken for the next one."""
    global tag
    for _ in range(tries):
        tag += 1; end = time.time() + 0.5
        u.link.sendto(u.head + bytes([0, 15, 0, len(addresses)]) + u.word(tag) + b"".join(map(u.word, addresses)), (u.ip, 1234))
        while time.time() < end:
            try: got = u.link.recv(1500)
            except socket.timeout: break
            if got[12:16] == u.word(tag): return [int.from_bytes(got[16+4*i:20+4*i], "big") for i in range(len(addresses))]
def listen(seconds, quiet=1.5, most=60):
    """All complete lines: for so many seconds, then on until the core has said nothing for a moment."""
    global part
    lines, start = [], time.time(); last = start
    while time.time() - start < seconds or (time.time() - last < quiet and time.time() - start < most):
        got = read(0x11008, 0x11000, 0x11008, 0x11000, tries=1) or []
        for flag, char in zip(got[0::2], got[1::2]):
            if not flag & 1: part += chr(char & 127); last = time.time()
        while "\n" in part:
            line, part = part.split("\n", 1); lines.append(line.strip())
    return lines, time.time() - last >= quiet
u.link.settimeout(0.5)
state = (read(0x11800) or [None])[0]
if state is None: raise SystemExit("The Pano does not answer. Send me this.")
print(f"state at the start: {state:x}")
if state == 0xffffffff or not state & 0x1000: raise SystemExit("The USB design is not running on the Pano. Send me this.")
print("reading old text, up to a minute", flush=True)
old, calm = listen(1)
if not calm: raise SystemExit("The core is still busy with a device: " + repr(old[-3:]) + "\nIs the SanDisk stick unplugged? Send me this.")
state = (read(0x11800) or [0])[0]; print(f"device functions working: {state & 15:04b}")
NAMES = {40: "Enter", 79: "Right", 80: "Left", 81: "Down", 82: "Up", **{4 + i: chr(97 + i) for i in range(26)}}
def signed(x): return x - 256 if x > 127 else x
def keys(r): return {NAMES.get(k, f"key{k:02x}") for k in r[2:] if k}
def words(r):
    if len(r) == 8: return "keyboard: " + (" ".join((["Shift"] if r[0] & 0x22 else []) + sorted(keys(r))) or "all released")
    if len(r) == 4: return f"mouse: buttons {r[0]:03b}  x {signed(r[1])}  y {signed(r[2])}  wheel {signed(r[3])}"
    return "other"
def have(kb, *names): return set(names) <= set().union(*map(keys, kb))
STEPS = (("TYPE  a  b  c  slowly, one at a time", lambda kb, ms: have(kb, "a", "b", "c")),
    ("HOLD SHIFT and press  a, then let go of both", lambda kb, ms: any(r[0] & 0x22 and "a" in keys(r) for r in kb)),
    ("PRESS Up, Down, Left, Right, then Enter", lambda kb, ms: have(kb, "Up", "Down", "Left", "Right", "Enter")),
    ("HOLD  a  s  d  together, then let go", lambda kb, ms: any({"a", "s", "d"} <= keys(r) for r in kb) and not any(kb[-1])),
    ("CLICK left, then right, then press the wheel", lambda kb, ms: all(any(r[0] & b for r in ms) for b in (1, 2, 4))),
    ("TURN THE WHEEL up, then down", lambda kb, ms: any(signed(r[3]) > 0 for r in ms) and any(signed(r[3]) < 0 for r in ms)),
    ("MOVE THE MOUSE in one slow circle", lambda kb, ms: len(ms) > 20))
result = []
for text, good in STEPS:
    print(f"\n>>> {text}. Do it now, you have 10 seconds.", flush=True)
    lines, calm = listen(10); print("    stop, reading", flush=True)
    found = [bytes.fromhex(x[5:].replace(" ", "")) for x in lines if re.fullmatch(r"\[R..\]( [0-9a-f]{2})+", x)]
    kb, ms = [r for r in found if len(r) == 8], [r for r in found if len(r) == 4]
    for r in found[:14]: print("     ", r.hex(" "), " ", words(r))
    if len(found) > 14: print(f"      ... {len(found) - 14} more")
    for x in [x for x in lines if x and not x.startswith("[R")][:4]: print("      text:", x)
    try: ok = bool(good(kb, ms))
    except Exception: ok = False
    result.append((ok, text)); print("      ==> " + ("OK" if ok else "NOT ALL SEEN"), flush=True)
print("\n===== RESULT")
for ok, text in result: print("  ", "OK          " if ok else "NOT ALL SEEN", text)
print(f"state at the end: {(read(0x11800) or [0])[0]:x}\nDONE, send me all of this")
