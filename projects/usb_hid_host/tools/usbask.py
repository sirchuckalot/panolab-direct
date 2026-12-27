import json, subprocess, sys, time; sys.path.insert(0, "projects/usb_hid_host/tools")
from collections import Counter
usb = {"__name__": "analysis"}; exec(open("projects/usb_hid_host/tools/usbstart.py").read(), usb)
MARK = 1 << 26
FAIL = (7 << 17 | 1 << 20 | 7 << 21, 5 << 17 | 3 << 21)     # The core just reported: no usable answer
def verdict(words):
    got, _ = usb["follow"](words); real = [e for e in got if "token" in e and not e["gap"] and e["res"] is not None and len(e["token"]) == 3]
    bad = [e for e in real if not usb["sent_well"](e)]
    wrong = [e for e in real if usb["judge"](e)[1] is not None and usb["judge"](e)[1] != e["res"]]
    zero = Counter(usb["judge"](e)[0] for e in real if e["token"][1] & 127 == 0); on, port = {}, None
    for e in real:
        d = e["data"][1:-2]
        if e["token"][0] == 0x4d: port = d[4] if d[:2] == [0xa3, 0] else None
        elif port and len(e["reply"]) >= 7: on[port] = bool(e["reply"][1] & 2); port = None
    print(f"    exchanges {len(real)}, sent wrong {len(bad)}, misread {len(wrong)}")
    print(f"    answers at address 0: " + (", ".join(f"{k} {n}" for k, n in zero.items()) or "none asked"))
    print(f"    ports switched on at the same time: {sorted(p for p, v in on.items() if v)}")
    if not real: print("    VERDICT: nothing usable in this recording")
    elif bad or wrong: print("    VERDICT: OUR RTL. It sent or read something wrong.")
    elif zero["GARBLED"] or zero["BAD CRC"]: print("    VERDICT: our RTL sent and read everything right. The answers are already garbled when the USB3300 gives them to us.")
    elif zero["nothing"]: print("    VERDICT: our RTL sent everything right. No device answers.")
    else: print("    VERDICT: no failed question in this recording.")
def wires(words):
    """What the USB3300 told us after our question ended, clock by clock."""
    now, last, sent, out, t = 0, 1, None, [], 0
    for w in words:
        same = w & MARK; steps = min(w & 0xfffff, 2) if same else 1
        if not same: now = w
        for k in range(steps):
            d, n, s = now & 1, now >> 1 & 1, now >> 2 & 1; di = now >> 4 & 255
            if s and sent is None: sent = t + k
            elif sent is not None and (now >> 3 & 1) and n and not d: return out
            elif sent is not None and d and last: out.append(((t + k - sent)/60, f"byte {di:02x}" if n else f"status {di:02x}"))
            last = d
        t += w & 0xfffff if same else 1
    return out
def after_ours(seen):
    end = next((i for i, (_, x) in enumerate(seen) if x[0] == "s" and int(x[7:], 16) & 3 == 0), None)
    return seen[end + 1:] if end is not None else [x for x in seen if x[0] > 3]
def main(most=36):
    import usbscope as u
    S, tally, saved, slow, loads = u.S, {}, {}, [], 0
    state = lambda: (u.read(0x11800) or [0])[0]
    def record(group, term, length, before=0):
        u.write(S + 0x04, 0); time.sleep(0.03)
        for r, v in ((0x00, group), (0x20, 1), (0x10, term[0]), (0x14, term[1]), (0x30, before), (0x2c, length)): u.write(S + r, v)
        for _ in range(5):
            u.write(S + 0x0c, 1, check=False)
            if u.read(S + 0x08) == [0]: break
        u.write(S + 0x24, 0); u.write(S + 0x24, 1)
    def take():
        if u.read(S + 0x28) != [1]: u.write(S + 0x2c, 4); time.sleep(0.1)
        if u.read(S + 0x28) != [1]: return []
        level, words = u.read(S + 0x34)[0], []
        while len(words) < level:
            got = u.read(*[S + 0x38]*4, tries=1); words += got or [-1]*4
        return words
    def alive():
        nonlocal loads
        t0 = time.time()
        while time.time() - t0 < 20:
            if state() == 0xffffffff: break                 # The Pano was switched off: our design is not in it
            if state() >> 12 & 1: return time.time() - t0
            time.sleep(0.02)
        if loads == 2: raise SystemExit("The USB section stays down, also after loading twice. Paste this.")
        loads += 1; print("  the USB section stays down, loading the same design again", flush=True)
        subprocess.run([sys.executable, "host/board.py", "load"], check=True, stdout=subprocess.DEVNULL); time.sleep(3); return None
    alive(); modes = ("recorder off", "recorder waits for the first failure", "recorder runs from 0.5 s")
    for n in range(most):
        mode = modes[n % 3]; count = tally.setdefault(mode, Counter())
        u.write(S + 0x04, 0); u.write(0x11804, 1)
        if mode == modes[0]: record(1, (0, 0), 4); u.write(S + 0x04, 1); time.sleep(0.02)     # Ends any recording
        if mode == modes[1]: record(1, FAIL, 32000); u.write(S + 0x04, 1)
        if mode == modes[2]: record(1, (0, 0), 32000)
        u.write(0x11804, 0); t0, best, down, now = time.time(), 0, None, 0
        while time.time() - t0 < 5:
            if mode == modes[2] and time.time() - t0 > 0.5 and best >= 0 and not count["armed"]: u.write(S + 0x04, 1); count["armed"] = 1
            got = u.read(0x11800, tries=1)
            if not got: continue
            now = got[0]
            if not now >> 12 & 1 or (best and not now & 15):
                down = time.time() - t0; break
            best = max(best, now & 15)
        count["armed"] = 0
        what = "clock dropped" if down is not None else "working" if now & 7 == 7 else "stuck"; count[what] += 1
        print(f"start {n + 1:2}  {mode:38} state {now:04x}  {what}" + (f" after {down:.2f} s" if down is not None else ""), flush=True)
        if down is not None:
            back = alive()
            if back is not None: slow.append(back)
        if what == "stuck":
            if mode != modes[0] and mode not in saved: saved[mode] = take()
            if "while stuck" not in saved:
                record(1, (0, 0), 32000); u.write(S + 0x04, 1); time.sleep(2.5); saved["while stuck"] = take(); saved["wires"] = []
                for _ in range(4):
                    record(0, (0xff000, 0xeb000), 900, 8); u.write(S + 0x04, 1); time.sleep(0.6); saved["wires"].append(take())
            open("/tmp/usb_ask.json", "w").write(json.dumps(saved))
        if n >= 17 and all(m in saved for m in modes[1:]): break
    print("\n===== HOW THE STARTS WENT")
    for mode, count in tally.items(): print(f"  {mode:38} working {count['working']:2}  stuck {count['stuck']:2}  clock dropped {count['clock dropped']:2}")
    if slow: print("  clock back after (s):", " ".join(f"{x:.2f}" for x in slow), f"  reloads: {loads}")
    if not saved: print("  no stuck start this time")
    for key in modes[1:] + ("while stuck",):
        if saved.get(key): print(f"\n===== STUCK START, {key}"); verdict(saved[key])
    if saved.get("wires"):
        print("\n===== WHAT THE USB3300 TOLD US AFTER THE UNANSWERED QUESTION")
        for w in saved["wires"]: print("   ", "  ".join(f"{t:.2f}us {x}" for t, x in after_ours(wires(w)))[:260] or "nothing at all")
    for key in modes[1:]:
        if saved.get(key): print(f"\n===== STEP BY STEP, {key}"); usb["story"](usb["follow"](saved[key])[0], 45)
if __name__ == "__main__": main()
