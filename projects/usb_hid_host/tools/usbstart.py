import json, sys, time; sys.path.insert(0, "projects/usb_hid_host/tools")
from collections import Counter
MARK, RES = 1 << 26, ("ACK", "NAK", "STALL", "TIMEOUT", "CRC ERROR", "BAD PACKET", "?", "?")
def crc16(b):
    c = 0xffff
    for x in b:
        c ^= x
        for _ in range(8): c = c >> 1 ^ (0xa001 if c & 1 else 0)
    return c ^ 0xffff
def crc5(v):
    c = 31
    for i in range(11): c = c >> 1 ^ (0x14 if (c ^ v >> i) & 1 else 0)
    return c ^ 31
def follow(words):
    """The recording as a list of exchanges: what we sent, what came back on the wires, what the core made of it."""
    t, last, out, own, host, gap = 0, 0, [], None, None, 0
    for w in words:
        if w < 0: gap = 1; continue
        if w & MARK: t += w & 0xfffff; continue
        t += 1; new = (w ^ last) >> 9 & 1; st, ph, busy = w >> 14 & 7, w >> 17 & 7, w >> 20 & 1
        if gap and own: own["gap"] = 1
        if new and not w >> 8 & 1:
            if host is None:
                host = []
                if ph == 2:
                    own = {"t": t/60000, "token": host, "data": [], "reply": [], "ack": 0, "err": 0, "stir": 0, "rx": 0, "res": None, "gap": gap}; out.append(own)
                elif ph == 3 and own: own["data"] = host
                elif ph == 4 and own: own["ack"] = 1
                elif ph == 1: out.append({"t": t/60000, "mode": host})
            host.append(w & 255); gap = 0
        elif new and own and ph == 5: own["reply"].append(w & 255)
        if st in (0, 4): host = None
        if own and ph == 5:
            own["err"] |= w >> 11 & 1; own["stir"] |= w >> 12 & 1; own["rx"] |= w >> 10 & 1
        if own and last >> 20 & 1 and not busy: own["res"] = w >> 21 & 7; own = None
        last = w
    return out, t/60000
def judge(e):
    """What the wires say the answer was, and which result the core should report."""
    r = e["reply"]
    if not r: return ("nothing", 3) if not (e["stir"] or e["err"]) else ("GARBLED", None)
    if e["err"]: return "GARBLED", 4
    if len(r) == 1 and r[0] in (0xd2, 0x5a, 0x1e): return {0xd2: ("ACK", 0), 0x5a: ("NAK", 1), 0x1e: ("STALL", 2)}[r[0]]
    if r[0] in (0xc3, 0x4b) and len(r) >= 3: return ("data", 0) if crc16(r[1:-2]) == r[-2] | r[-1] << 8 else ("BAD CRC", 4)
    return "GARBLED", 5
def sent_well(e):
    k, d = e["token"], e["data"]
    good = len(k) == 3 and crc5(k[1] | (k[2] & 7) << 8) == k[2] >> 3
    return good and (k[0] == 0x49 or (len(d) >= 3 and crc16(d[1:-2]) == d[-2] | d[-1] << 8))
def meaning(b):
    if len(b) != 8: return "request " + " ".join(f"{x:02x}" for x in b), None
    p = b[4]; k = (b[0], b[1], b[2])
    table = {(0x23, 3, 4): f"RESET port {p}", (0x23, 3, 8): f"power port {p}", (0x23, 1, 20): f"reset done, port {p}",
             (0x23, 1, 16): f"clear change, port {p}", (0xa3, 0, 0): f"status of port {p}"}
    if k in table: return table[k], p
    if b[:4] == [0x80, 6, 0, 1]: return f"what are you? ({b[6]} bytes)", None
    if b[:4] == [0x80, 6, 0, 2]: return f"configuration ({b[6]} bytes)", None
    if b[:2] == [0, 5]: return f"SET ADDRESS {b[2]}", None
    if b[:2] == [0, 9]: return "set configuration", None
    return "request " + " ".join(f"{x:02x}" for x in b), None
def story(got, most=75):
    lines, waiting, port, now = [], set(), 0, None
    def finish():
        if now is None: return
        text, p, addr = now["text"], now["port"], now["addr"]
        ok = now["out"][-1:] == ["ok"]
        if text.startswith("RESET") and ok: waiting.add(p)
        if text.startswith("SET ADDRESS") and ok: waiting.discard(port)
        others = sorted(waiting - {port}) if addr == 0 and port else []
        say = f"addr {addr}  {text}" + (f"  [port {port}" + (f", but ports {others} also wait at address 0]" if others else "]") if addr == 0 and port else "")
        tries = Counter(now["tries"]); how = ", ".join(f"{k} x{n}" for k, n in tries.items())
        data = " ".join(f"{x:02x}" for x in now["bytes"][:18])
        lines.append((now["t"], say, f"SETUP: {how}" + (f" | {data}" if data else "") + (f" | later: {', '.join(now['bad'])}" if now["bad"] else "")))
    for e in got:
        if "mode" in e:
            if e["mode"][:2] and e["mode"][0] == 0x84 and e["mode"][-1] & 3 == 0: finish(); now = None; waiting.clear(); port = 0; lines.append((e["t"], "BUS RESET", ""))
            continue
        k = e["token"]
        if len(k) < 3: continue
        addr, ep, (word, _) = k[1] & 127, k[1] >> 7 | (k[2] & 7) << 1, judge(e)
        if k[0] == 0x4d:
            b = e["data"][1:-2]
            if now and now["raw"] == b and now["addr"] == addr and now["out"] != ["ok"] and not now["stage"]: pass
            else:
                finish(); text, p = meaning(b)
                now = {"raw": b, "addr": addr, "text": text, "port": p, "t": e["t"], "tries": [], "out": [], "bytes": [], "bad": [], "stage": 0}
                if text.startswith("RESET"): port = p
            now["tries"].append(word + ("" if RES[e["res"] or 0] in (word, "ACK" if word == "data" else "") or word == "nothing" else f" (core: {RES[e['res'] or 0]})"))
        elif ep == 0 and now and addr == now["addr"]:
            now["stage"] = 1
            if word == "data": now["bytes"] += e["reply"][1:-2]
            elif word not in ("ACK", "NAK"): now["bad"].append(word)
            if word in ("ACK", "data"): now["out"] = ["ok"]
        else:
            finish(); now = None; lines.append((e["t"], f"addr {addr}.{ep} poll", word))
    finish(); shown = 0; before = None; same = 0
    for t, say, how in lines:
        if (say, how) == before: same += 1; continue
        if same: print(f"            ... {same} more like that")
        same = 0; before = (say, how); shown += 1
        if shown > most: print("            ... the rest is saved"); break
        print(f"{t:9.1f} ms  {say:62} {how}")
def report(words, title):
    got, ms = follow(words); real = [e for e in got if "token" in e and not e["gap"] and e["res"] is not None]
    print(f"\n===== {title}: {len(words)} words, {ms:.0f} ms, {len(real)} exchanges")
    wrong = [e for e in real if judge(e)[1] is not None and judge(e)[1] != e["res"]]
    print(f"  packets we sent with a mistake in them:          {sum(not sent_well(e) for e in real)}")
    print(f"  answers the core read differently from the wires: {len(wrong)}")
    for e in wrong[:6]: print("     ", f"{e['t']:.2f} ms", "sent", bytes(e["token"] + e["data"]).hex(" "), "| wires", bytes(e["reply"]).hex(" ") or "nothing", "| core", RES[e["res"]])
    for a in sorted({e["token"][1] & 127 for e in real if len(e["token"]) > 1}):
        print(f"  address {a}: ", ", ".join(f"{k} {n}" for k, n in Counter(judge(e)[0] for e in real if e["token"][1] & 127 == a).most_common()))
    story(got)
def main():
    import usbscope as u
    S, kept, count = u.S, {}, Counter()
    u.write(S + 0x04, 0); u.write(S + 0x00, 1); u.write(S + 0x20, 1); u.write(S + 0x10, 0); u.write(S + 0x14, 0); u.write(S + 0x30, 0)
    for n in range(10):
        u.write(0x11804, 1); u.write(S + 0x04, 0); time.sleep(0.1); u.write(S + 0x2c, 32000)
        u.write(S + 0x0c, 1, check=False); time.sleep(0.05)
        u.write(S + 0x24, 0); u.write(S + 0x24, 1); u.write(S + 0x04, 1); time.sleep(0.1)
        u.write(0x11804, 0); time.sleep(6)
        slots = (u.read(0x11800) or [0])[0] & 15; kind = "GOOD START" if slots & 7 == 7 else "BAD START"; count[kind] += 1
        print(f"start {n + 1}: {bin(slots).count('1')} device functions working, {kind}", flush=True)
        if kind in kept: continue
        if u.read(S + 0x28) != [1]: u.write(S + 0x2c, 4); time.sleep(0.1)
        level = u.read(S + 0x34)[0]; words = []
        while len(words) < level:
            got = u.read(*[S + 0x38]*4, tries=1); words += got or [-1]*4
        print(f"         read {level} words, {words.count(-1)//4} lost on Wi-Fi", flush=True)
        kept[kind] = words; open("/tmp/usb_starts.json", "w").write(json.dumps(kept))
        if len(kept) == 2: break
    print("COUNT:", dict(count))
    for kind, words in kept.items(): report(words, kind)
if __name__ == "__main__":
    if len(sys.argv) > 1: [report(w, k) for k, w in json.load(open(sys.argv[1])).items()]
    else: main()
