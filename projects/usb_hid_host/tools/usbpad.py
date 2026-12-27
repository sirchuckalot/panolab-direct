# Watches the Pano while you use the gamepad. It only reads. The start is the same as in usblive.py.
exec(open("projects/usb_hid_host/tools/usblive.py").read().split("STEPS = (")[0])
def pads(lines):
    found = [bytes.fromhex(x[5:].replace(" ", "")) for x in lines if re.fullmatch(r"\[R..\]( [0-9a-f]{2})+", x)]
    return [r for r in found if len(r) >= 9]
def show(lines, sticks=False):
    """One line for each change of a button or the D-pad. Sticks and triggers: how far they went."""
    got = [r for r in pads(lines) if len(r) == 9]; other = [r for r in pads(lines) if len(r) != 9]; last = None; shown = 0
    for r in got:
        if r[:3] != last and shown < 24: print(f"      {r.hex(' ')}   buttons {r[1] << 8 | r[0]:04x}  D-pad {r[2]:x}"); shown += 1
        last = r[:3]
    if got: print("      lowest and highest:", "  ".join(f"{n} {min(r[i] for r in got):02x}-{max(r[i] for r in got):02x}"
                  for i, n in enumerate(("stick1", "stick2", "stick3", "stick4", "trigger1", "trigger2"), 3)))
    for r in other[:10]: print("      other size:", r.hex(" "))
    for x in [x for x in lines if x and not re.match(r"\[R", x)][:8]: print("      text:", x)
    print(f"      ({len(got)} gamepad reports)"); return got
def bits(got):
    seen = 0
    for r in got: seen |= r[0] | r[1] << 8
    return bin(seen).count("1")
def far(got, *which): return got and all(min(r[i] for r in got) < 0x20 and max(r[i] for r in got) > 0xd0 for i in which)
print("\n>>> SWITCH THE GAMEPAD ON and connect it to its adapter. You have 25 seconds.", flush=True)
show(listen(25)[0]); print(f"      device functions working: {(read(0x11800) or [0])[0] & 15:04b}", flush=True)
STEPS = (("PRESS  A  B  X  Y,  one at a time", lambda g: bits(g) >= 4),
    ("PRESS the D-pad  up, down, left, right", lambda g: {0, 2, 4, 6} <= {r[2] & 15 for r in g}),
    ("PRESS the four shoulder buttons  L  R  L2  R2,  one at a time", lambda g: bits(g) >= 4 or (bits(g) >= 2 and all(max(r[i] for r in g) > 0x80 for i in (7, 8)))),
    ("PRESS  Select,  Start,  then push the LEFT stick in, then the RIGHT stick in", lambda g: bits(g) >= 4),
    ("LEFT STICK: two slow full circles at the edge", lambda g: far(g, 3, 4)),
    ("RIGHT STICK: two slow full circles at the edge", lambda g: far(g, 5, 6)),
    ("HOLD  A  and press D-pad right, then let go of both", lambda g: any(r[2] & 15 == 2 and (r[0] or r[1]) for r in g) and g[-1][:3] == b"\0\0\x0f"))
result = []
for text, good in STEPS:
    print(f"\n>>> {text}. Do it now, you have 15 seconds.", flush=True)
    lines, calm = listen(15); print("    stop, reading", flush=True); got = show(lines)
    try: ok = bool(good(got))
    except Exception: ok = False
    result.append((ok, text)); print("      ==> " + ("OK" if ok else "NOT ALL SEEN"), flush=True)
print("\n===== RESULT")
for ok, text in result: print("  ", "OK          " if ok else "NOT ALL SEEN", text)
print(f"state at the end: {(read(0x11800) or [0])[0]:x}\nDONE, send me all of this")
