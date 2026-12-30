"""An application on the USB core: keyboard, mouse, gamepads and a USB drive, all at the same time, live in a browser.

    python3 projects/usb_hid_host/tools/usbapp.py [--minutes 5] [--port 8000]

Inputs come from the core's own output ports. The board keeps every report, none is sampled. The drive gets a real FAT32
file system workout inside one folder, PANOTEST: large and small files, full folders, appends, overwrites, deletes. Every
byte is checked. Files outside PANOTEST are only read, before and after, to show that they stayed as they were.
"""
import http.server, json, os, random, socket, struct, sys, threading, time, traceback, webbrowser, zlib
from collections import Counter, OrderedDict, deque
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)

MSC, DATA, SEND, EVENTS, MHZ = 0x12800, 0x13000, 0x13800, 0x18000, 62.5
SETUP, LENGTH, GO, STATE, RESIDUE, START, WRONG = (MSC + x for x in (0x10, 0x14, 0x18, 0x1c, 0x20, 0x30, 0x34))
USB_STATE, WRITTEN = 0x11800, 0x1180c
STEP = 0x9E3779B1
SECTOR = 512

class Failure(Exception): pass

# ------------------------------------------------------------------------------------------------ the network
class Link:
    """Registers of the board. Many questions are on the way at once, each has a number, a lost one is asked again."""
    def __init__(self):
        import usbscope as u
        self.sock, self.ip, self.head = u.link, u.ip, u.head
        self.number, self.burst, self.window, self.again = 0, 4, 4.0, 0     # window grows while nothing gets lost
        self.sock.setblocking(True)
    def _ask(self, packets):
        """packets: bytes after the number. Returns their answers in order."""
        out, waiting, todo, heard = [None]*len(packets), {}, deque(range(len(packets))), time.time()
        while todo or waiting:
            while todo and len(waiting) < int(self.window):
                k = todo.popleft(); self.number = (self.number + 4) % (1 << 24)
                self.sock.sendto(self.head + packets[k][0] + struct.pack(">I", self.number) + packets[k][1], (self.ip, 1234))
                waiting[self.number] = (k, time.time())
            self.sock.settimeout(0.05)
            try:
                got = self.sock.recv(1500); n = struct.unpack(">I", got[12:16])[0] if len(got) >= 16 else None
                if n in waiting: out[waiting.pop(n)[0]] = got[16:]; heard = time.time(); self.window = min(16, self.window + (0.0003 if self.again else 0.01))
            except socket.timeout: pass
            late = [n for n, (_, t) in waiting.items() if time.time() - t > 0.15]
            for n in late: todo.append(waiting.pop(n)[0]); self.again += 1
            if late: self.window = max(3, self.window - 1)
            if time.time() - heard > 15: raise Failure("the board does not answer any more")
        return out
    def read(self, *addresses):
        parts = [addresses[i:i + 4] for i in range(0, len(addresses), 4)]
        got = self._ask([(bytes([0, 15, 0, len(p)]), struct.pack(f">{len(p)}I", *p)) for p in parts])
        return [x for p, g in zip(parts, got) for x in struct.unpack(f">{len(p)}I", g[:4*len(p)])]
    def _send(self, address, values):
        self.number = (self.number + 4) % (1 << 24)
        self.sock.sendto(self.head + bytes([0, 15, len(values), 0]) + struct.pack(f">I{len(values)}I", address, *values), (self.ip, 1234))
    def write(self, address, value):
        for _ in range(60):
            self._send(address, [value])
            if self.read(address) == [value]: return
        raise Failure(f"register {address:x} does not take its value")
    def fill(self, address, words):
        """Memory: written, read back, and what is missing once more."""
        want = {address + 4*i: w for i, w in enumerate(words)}; left = list(range(0, len(words), 4))
        for turn in range(60):
            for n, i in enumerate(left):
                for k in range(i, min(i + 4, len(words)), self.burst):
                    self._send(address + 4*k, words[k:min(i + 4, k + self.burst)])
                    if self.burst == 1 and k % 2: self.read(USB_STATE)
                if n % 3 == 2: self.read(USB_STATE)                          # Never more on the way than the board can hold
            where = [address + 4*(i + k) for i in left for k in range(4) if i + k < len(words)]
            got = dict(zip(where, self.read(*where)))
            left = [i for i in left if any(got.get(address + 4*(i + k), 0) != want.get(address + 4*(i + k), 0) for k in range(4) if i + k < len(words))]
            if not left: return
            if turn == 5: self.burst = 1                                        # This board takes one word at a time
        raise Failure("the board's memory does not take the data")

# ------------------------------------------------------------------------------------------------ the inputs
KEYS = {40: "Enter", 41: "Esc", 42: "Back", 43: "Tab", 44: "Space", 57: "Caps", 70: "PrtSc", 71: "ScrLk", 72: "Pause", 73: "Ins", 74: "Home", 75: "PgUp",
        76: "Del", 77: "End", 78: "PgDn", 79: "Right", 80: "Left", 81: "Down", 82: "Up", 83: "Num", 101: "Menu", **{58 + i: f"F{i + 1}" for i in range(12)}}
PLAIN = {**{4 + i: chr(97 + i) for i in range(26)}, **{30 + i: "1234567890"[i] for i in range(10)}, 44: " ", 45: "-", 46: "=", 47: "[", 48: "]", 49: "\\",
         51: ";", 52: "'", 53: "`", 54: ",", 55: ".", 56: "/", 84: "/", 85: "*", 86: "-", 87: "+", **{89 + i: "1234567890."[i] for i in range(11)}}
SHIFTED = {**{4 + i: chr(65 + i) for i in range(26)}, **{30 + i: "!@#$%^&*()"[i] for i in range(10)}, 44: " ", 45: "_", 46: "+", 47: "{", 48: "}", 49: "|",
           51: ":", 52: '"', 53: "~", 54: "<", 55: ">", 56: "?"}
MODS = ("Ctrl", "Shift", "Alt", "Win", "RCtrl", "RShift", "RAlt", "RWin")
PADS = ("extra", "A", "B", "X", "Y", "L1", "R1", "Select", "Start", "Home", "L3", "R3")
s8, s16 = lambda x: x - 256 if x > 127 else x, lambda x: x - 65536 if x > 32767 else x
class Inputs:
    """What the core said, event by event, and the state that an application would keep from it."""
    def __init__(self, link):
        self.link = link; self.next = link.read(WRITTEN)[0]; self.missed = 0; self.dropped0 = link.read(WRITTEN + 8)[0]; self.dropped = 0
        self.same0 = link.read(WRITTEN + 4)[0]; self.same = 0
        self.count = Counter(); self.text = ""; self.keys = []; self.mods = []; self.pressed = Counter(); self.log = deque(maxlen=14)
        self.x, self.y, self.wheel, self.buttons, self.path, self.clicks = 500, 500, 0, 0, 0, Counter()
        self.pads, self.padseen, self.sweep = {}, Counter(), {}
        self.last, self.gap, self.rate, self.bad = {}, {}, deque(maxlen=4000), 0
        self.trail = deque(maxlen=60); self.sticks = {}
    def poll(self):
        written, same, lost = self.link.read(WRITTEN, WRITTEN + 4, WRITTEN + 8); self.dropped = lost - self.dropped0 & 0xffff; self.same = same - self.same0 & 0xffffffff
        fresh = written - self.next & 0xffffffff
        if not fresh: return 0
        if fresh > 1000: self.missed += fresh - 1000; self.next = written - 1000 & 0xffffffff; fresh = 1000
        take = min(fresh, 96); words = self.link.read(*(EVENTS + 16*((self.next + i) % 1024) + 4*k for i in range(take) for k in range(4)))
        for i in range(take):
            w = words[4*i:4*i + 4]
            if w[0] >> 16 != self.next & 0xffff: self.bad += 1
            else: self.event(w)
            self.next = self.next + 1 & 0xffffffff
        return fresh - take
    def event(self, w):
        kind, slot, t = w[0] & 3, w[0] >> 4 & 3, w[1]; b = struct.pack("<II", w[2], w[3]); name = ("", "keyboard", "mouse", "gamepad")[kind]
        self.count[name] += 1; self.rate.append((time.time(), kind))
        if kind == 1:
            keys, mods = [k for k in b[1:7] if k], [MODS[i] for i in range(8) if b[0] >> i & 1]
            if any(k < 4 for k in keys): keys = []                              # More keys than the keyboard can tell
            for k in keys:
                if k in self.raw_keys(): continue
                shift = b[0] & 0x22; ch = (SHIFTED if shift else PLAIN).get(k, PLAIN.get(k)); label = ch if ch and ch != " " else KEYS.get(k, f"key {k:02x}")
                self.pressed[label] += 1; self.say("+".join(m for m in mods if "Shift" not in m or not ch) + ("+" if [m for m in mods if "Shift" not in m or not ch] else "") + label)
                if ch and not b[0] & 0xdd: self.text += ch
                elif k == 40: self.text += "\n"
                elif k == 42: self.text = self.text[:-1]
            self.text = self.text[-600:]; self.now_keys = keys; self.mods = mods
            self.keys = [PLAIN.get(k, "") .upper().strip() or KEYS.get(k, f"{k:02x}") for k in keys]
        elif kind == 2:
            dx, dy = s16(w[3] & 0xffff), s16(w[3] >> 16); self.path += abs(dx) + abs(dy); self.wheel += s8(b[1])
            self.x, self.y = min(1000, max(0, self.x + dx)), min(1000, max(0, self.y + dy)); self.trail.append((self.x, self.y))
            for i, n in enumerate(("left", "right", "middle", "back", "forward")):
                if b[0] >> i & 1 and not self.buttons >> i & 1: self.clicks[n] += 1; self.say(f"{n} click")
            if s8(b[1]): self.clicks["wheel up" if s8(b[1]) > 0 else "wheel down"] += 1
            self.buttons = b[0]
        elif kind == 3:
            old = self.pads.get(slot, {"buttons": 0, "dpad": 0}); axes = [s8(x) for x in b[:4]]; buttons, dpad = w[3] >> 16 & 0xfff, w[3] >> 28
            for i in range(12):
                if buttons >> i & 1 and not old["buttons"] >> i & 1: self.padseen[PADS[i]] += 1; self.say(f"gamepad {PADS[i]}")
            for i, n in enumerate(("right", "left", "down", "up")):
                if dpad >> i & 1 and not old["dpad"] >> i & 1: self.padseen["D-pad " + n] += 1; self.say(f"gamepad D-pad {n}")
            for i, n in enumerate(("L2", "R2")):
                if b[4 + i] > 127 and old.get("triggers", [0, 0])[i] <= 127: self.padseen[n] += 1; self.say(f"gamepad {n}")
            low, high = self.sweep.get(slot, (axes, axes)); self.sweep[slot] = [min(p) for p in zip(low, axes)], [max(p) for p in zip(high, axes)]
            self.pads[slot] = {"axes": axes, "triggers": [b[4], b[5]], "buttons": buttons, "dpad": dpad}
        if (kind, slot) in self.last:
            self.gap[(kind, slot)] = min(self.gap.get((kind, slot), 1 << 30), t - self.last[(kind, slot)] & 0xffffffff)
        self.last[(kind, slot)] = t
    now_keys = []
    def raw_keys(self): return self.now_keys
    def say(self, text): self.log.append(text)
    def per_second(self):
        now = time.time(); c = Counter(k for t, k in list(self.rate) if now - t < 1); return [c[1], c[2], c[3]]

# ------------------------------------------------------------------------------------------------ the drive
def pattern_words(start, count): return [start + i*STEP & 0xffffffff for i in range(count)]
def pattern(start, size):
    words = pattern_words(start, (size + 3)//4); return struct.pack(f"<{len(words)}I", *words)[:size]
class Drive:
    """SCSI commands. While one runs, idle() is called, so the inputs keep going."""
    def __init__(self, link, idle):
        self.link, self.idle = link, idle
        self.commands = self.bytes_in = self.bytes_out = 0; self.speed = {"read": [0, 0.0], "write": [0, 0.0]}; self.best = {"read": 0, "write": 0}; self.loaded = None
    def command(self, cdb, length=0, write=False, start=None, wait=40):
        """start: the first word of the pattern, for long data. Returns the board's registers when it is done."""
        r = self.link; words = struct.unpack("<4I", bytes(cdb).ljust(16, b"\0")); r.write(GO, 0)
        r.fill(MSC, [words[3], words[2], words[1], words[0]])                   # LiteX: top word first
        r.write(SETUP, len(cdb) | (0 if write else 1 << 12) | (1 << 13 if start is not None and write else 0)); r.write(LENGTH, length)
        if start is not None: r.write(START, start)
        r.write(GO, 1); end = time.time() + wait; self.commands += 1
        while True:
            self.idle(); state = r.read(STATE)[0]
            if state & 2: break
            if time.time() > end: r.write(GO, 0); raise Failure(f"command {cdb[0]:02x} never ended")
        state, residue, clocks, moved, _, _, wrong, first, crc = r.read(*(STATE + 4*i for i in range(9)))
        r.write(GO, 0); seconds = clocks/MHZ/1e6; status = state >> 2 & 3
        if status == 0 and length >= 65536:
            k = "write" if write else "read"; self.speed[k][0] += length; self.speed[k][1] += seconds; self.best[k] = max(self.best[k], length/seconds)
        if status == 0: 
            if write: self.bytes_out += length
            else: self.bytes_in += length
        return {"status": status, "residue": residue, "seconds": seconds, "wrong": wrong, "first": first, "crc": crc}
    def sense(self):
        a = self.command([3, 0, 0, 0, 18, 0], 18); b = struct.pack("<5I", *self.link.read(*(DATA + 4*i for i in range(5))))
        return f"sense {b[2] & 15:x} code {b[12]:02x}/{b[13]:02x}" if a["status"] == 0 else "no reason given"
    def ready(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if self.link.read(STATE)[0] & 1:
                if self.command([0]*6)["status"] == 0:
                    if self.command([0x25] + [0]*9, 8)["status"] == 0:
                        last, size = struct.unpack(">2I", struct.pack("<2I", *self.link.read(DATA, DATA + 4)))
                        if size != SECTOR: raise Failure(f"sectors of {size} bytes")
                        return last + 1
                else: self.sense()
            self.idle(); time.sleep(0.05)
        raise Failure("no drive that answers")
    def rw(self, op, lba, sectors, **how):
        cdb = bytes([op, 0]) + struct.pack(">IBH", lba, 0, sectors) + b"\0"
        for attempt in range(2):
            got = self.command(cdb, sectors*SECTOR, write=op == 0x2a, **how)
            if got["status"] == 0 and got["residue"] == 0: return got
            why = self.sense() if got["status"] == 1 else "USB failure"; ERRORS.append(f"{'write' if op == 0x2a else 'read'} of {sectors} sectors at {lba}: status {got['status']}, {why}")
            if got["status"] == 2: self.ready(20)
        raise Failure(ERRORS[-1])
    def read(self, lba, sectors):
        out = b""
        while sectors:
            n = min(4, sectors); got = self.rw(0x28, lba, n); words = self.link.read(*(DATA + 4*i for i in range(n*128))); part = struct.pack(f"<{n*128}I", *words)
            if zlib.crc32(part) != got["crc"]: ERRORS.append(f"sectors at {lba}: the board's CRC32 does not fit what came over the network"); raise Failure(ERRORS[-1])
            out += part; lba += n; sectors -= n
        return out
    def write(self, lba, data):
        for i in range(0, len(data), 2048):
            part = data[i:i + 2048]; words = list(struct.unpack(f"<{len(part)//4}I", part))
            if self.loaded != part: self.link.fill(SEND, words); self.loaded = part
            got = self.rw(0x2a, lba + i//SECTOR, len(part)//SECTOR)
            if got["crc"] != zlib.crc32(part): ERRORS.append(f"sectors at {lba}: the core took other bytes than we had"); raise Failure(ERRORS[-1])
    def flush(self): self.command([0x35] + [0]*9)
ERRORS = []

# ------------------------------------------------------------------------------------------------ FAT32
le = lambda b, at, n: int.from_bytes(b[at:at + n], "little")
END = 0x0fffffff
class Fat32:
    """An ordinary FAT32 driver. Sectors of the FAT and of folders stay in memory and are written back by sync()."""
    def __init__(self, drive):
        self.drive = drive; mbr = drive.read(0, 1); part = mbr[446:462]
        if mbr[510:] != b"\x55\xaa" or part[4] not in (0x0b, 0x0c): raise Failure(f"the drive has no FAT32 partition (type {part[4]:02x})")
        self.base = le(part, 8, 4); b = drive.read(self.base, 1)
        if le(b, 11, 2) != SECTOR or le(b, 17, 2) or le(b, 22, 2) or not le(b, 36, 4) or b[13] not in (1, 2, 4, 8, 16, 32, 64, 128) or b[16] != 2: raise Failure("this boot sector is not FAT32 with two FATs")
        self.spc, self.fatsize, self.root = b[13], le(b, 36, 4), le(b, 44, 4); self.info = self.base + le(b, 48, 2); self.fat = self.base + le(b, 14, 2)
        self.data = self.fat + 2*self.fatsize; self.clusters = (le(b, 32, 4) - (self.data - self.base))//self.spc; self.size = self.spc*SECTOR; self.last = self.clusters + 2
        i = drive.read(self.info, 1); self.info_ok = i[:4] == b"RRaA" and i[484:488] == b"rrAa"; self.free, self.hint = le(i, 488, 4), le(i, 492, 4)
        if not 2 <= self.hint < self.last: self.hint = 2
        self.cache, self.dirty, self.touched, self.used = OrderedDict(), set(), set(), 0
    def lba(self, c): return self.data + (c - 2)*self.spc
    def sector(self, lba):
        if lba not in self.cache:
            at = lba & ~3 if lba >= self.data or lba < self.fat + 2*self.fatsize else lba; n = 4
            if at < self.fat: at, n = lba, 1
            block = self.drive.read(at, n)
            for k in range(n):
                if at + k not in self.cache: self.cache[at + k] = bytearray(block[k*SECTOR:(k + 1)*SECTOR])
        return self.cache[lba]
    def get(self, c): return le(self.sector(self.fat + c//128), c % 128*4, 4) & END
    def put(self, c, value):
        lba = self.fat + c//128; s = self.sector(lba); at = c % 128*4; s[at:at + 4] = (le(s, at, 4) & 0xf0000000 | value).to_bytes(4, "little"); self.dirty.add(lba); self.touched.add(lba)
    def chain(self, c):
        seen = 0
        while 2 <= c < self.last:
            yield c; c = self.get(c); seen += 1
            if seen > self.clusters: raise Failure("a chain in the FAT has a loop")
        if c < END - 7 and seen: raise Failure(f"a chain in the FAT ends in {c:x}")
    def runs(self, c, size=None):
        """(sector, sectors) of a file, neighbours joined."""
        out, left = [], 1 << 60 if size is None else -(-size//SECTOR)
        for k in self.chain(c):
            n = min(self.spc, left)
            if n <= 0: break
            if out and out[-1][0] + out[-1][1] == self.lba(k): out[-1][1] += n
            else: out.append([self.lba(k), n])
            left -= n
        return out
    def sync(self):
        todo = sorted(self.dirty); groups = []
        for lba in todo:
            if groups and groups[-1][-1] == lba - 1 and len(groups[-1]) < 4: groups[-1].append(lba)
            else: groups.append([lba])
        for g in groups:
            block = b"".join(bytes(self.cache[x]) for x in g); self.drive.write(g[0], block)
            if self.fat <= g[0] < self.fat + self.fatsize: self.drive.write(g[0] + self.fatsize, block)
        self.dirty.clear()
        if self.info_ok and self.free <= self.clusters:
            i = self.sector(self.info); new = self.free.to_bytes(4, "little") + self.hint.to_bytes(4, "little")
            if i[488:496] != new: i[488:496] = new; self.drive.write(self.info, bytes(i))
        while len(self.cache) > 4000: self.cache.popitem(last=False)
    def allocate(self, count, after=None):
        """count free clusters, linked. Large files get long runs where there are any."""
        got, c, looked = [], self.hint, 0
        while len(got) < count:
            if c >= self.last: c = 2
            if self.get(c) == 0: got.append(c)
            c += 1; looked += 1
            if looked > self.clusters: raise Failure("the drive is full")
        for a, b in zip(got, got[1:] + [END]): self.put(a, b)
        if after: self.put(after, got[0])
        self.hint = c if c < self.last else 2; self.free -= count; return got
    def release(self, c):
        for k in list(self.chain(c)): self.put(k, 0); self.free += 1; self.hint = min(self.hint, k) if random.random() < 0.3 else self.hint
    # folders
    def entries(self, folder):
        """(place, 32 bytes) of every used entry."""
        for c in self.chain(folder):
            for s in range(self.spc):
                b = self.sector(self.lba(c) + s)
                for i in range(0, SECTOR, 32):
                    if b[i] == 0: return
                    if b[i] != 0xe5: yield (self.lba(c) + s, i), bytes(b[i:i + 32])
    def list(self, folder):
        long = {}
        for place, e in self.entries(folder):
            if e[11] == 15: long[e[0] & 31] = e[1:11] + e[14:26] + e[28:32]; continue
            if e[11] & 8: long = {}; continue
            short = e[:8].decode("cp437").rstrip() + ("." + e[8:11].decode("cp437").rstrip() if e[8:11].strip() else "")
            name = b"".join(long[k] for k in sorted(long)).decode("utf-16-le", "replace").split("\0")[0] if long else short; long = {}
            yield name, e[11] & 16 != 0, le(e, 20, 2) << 16 | le(e, 26, 2), le(e, 28, 4), place
    def find(self, folder, name): return next((x for x in self.list(folder) if x[0] == name), None)
    def add(self, folder, name, cluster, size, isdir=False):
        spot = None
        for c in self.chain(folder):
            for s in range(self.spc):
                b = self.sector(self.lba(c) + s); spot = next(((self.lba(c) + s, i) for i in range(0, SECTOR, 32) if b[i] in (0, 0xe5)), None)
                if spot: break
            if spot: break
            tail = c
        if not spot: new = self.allocate(1, tail)[0]; self.clear(new); spot = (self.lba(new), 0)
        stem, _, ext = name.partition("."); self.entry(spot, stem.ljust(8).encode() + ext.ljust(3).encode() + bytes([16 if isdir else 32]), cluster, size); return spot
    def entry(self, spot, head, cluster, size):
        n = time.localtime(); t, day = n.tm_hour << 11 | n.tm_min << 5 | n.tm_sec//2, n.tm_year - 1980 << 9 | n.tm_mon << 5 | n.tm_mday
        e = head + struct.pack("<BBHHHHHHHI", 0, 0, t, day, day, cluster >> 16, t, day, cluster & 0xffff, size); b = self.sector(spot[0]); b[spot[1]:spot[1] + 32] = e; self.dirty.add(spot[0])
    def update(self, spot, cluster, size): self.entry(spot, bytes(self.sector(spot[0])[spot[1]:spot[1] + 12]), cluster, size)
    def erase(self, spot): self.sector(spot[0])[spot[1]] = 0xe5; self.dirty.add(spot[0])
    def clear(self, c):
        for s in range(self.spc): self.cache[self.lba(c) + s] = bytearray(SECTOR); self.dirty.add(self.lba(c) + s)
    def mkdir(self, folder, name):
        c = self.allocate(1)[0]; self.clear(c); up = 0 if folder == self.root else folder
        self.entry((self.lba(c), 0), b".          \x10", c, 0); self.entry((self.lba(c), 32), b"..         \x10", up, 0); self.add(folder, name, c, 0, True); return c

# ------------------------------------------------------------------------------------------------ the workout
class File:
    """One file as it has to be. small: its bytes. Else parts of (sectors, start of the pattern)."""
    def __init__(self, folder, name): self.folder, self.name, self.small, self.parts, self.cluster, self.size, self.spot = folder, name, None, [], 0, 0, None
class Workout:
    def __init__(self, app): self.app, self.drive, self.done = app, app.drive, Counter(); self.files, self.folders, self.busy = [], {}, "starting"
    def note(self, text): self.busy = text; self.app.log(text)
    def write_run(self, runs, parts):
        """A pattern over a file's sectors. parts: (sectors, start), in order."""
        runs = [list(r) for r in runs]
        for sectors, start in parts:
            at = 0
            while at < sectors:
                n = min(runs[0][1], sectors - at, 32768); self.drive.rw(0x2a, runs[0][0], n, start=start + at*128*STEP & 0xffffffff)
                at += n; runs[0][0] += n; runs[0][1] -= n
                if not runs[0][1]: runs.pop(0)
    def create(self, folder, name, size, large=False):
        fs = self.fs; f = File(folder, name); f.size = size
        got = fs.allocate(-(-size//fs.size)) if size else []; f.cluster = got[0] if got else 0
        if large: f.parts = [(size//SECTOR, random.getrandbits(32))]; self.write_run(fs.runs(f.cluster, size), f.parts)
        else:
            f.small = os.urandom(size)
            if size: self.write_small(f)
        f.spot = fs.add(folder, name, f.cluster, size); fs.sync(); self.files.append(f); self.done["files made"] += 1; self.done["bytes written"] += size; return f
    def write_small(self, f):
        data = f.small.ljust(-(-f.size//SECTOR)*SECTOR, b"\0"); at = 0
        for lba, n in self.fs.runs(f.cluster, f.size): self.drive.write(lba, data[at:at + n*SECTOR]); at += n*SECTOR
    def verify(self, f, fs=None):
        fs = fs or self.fs; e = fs.find(f.folder, f.name) if fs is not self.fs or random.random() < 0.2 else (f.name, False, f.cluster, f.size, f.spot)
        if not e or e[3] != f.size or e[2] != f.cluster: return self.wrong(f, f"the folder says {e}")
        runs = fs.runs(f.cluster, f.size) if f.size else []
        if sum(n for _, n in runs) != -(-f.size//SECTOR): return self.wrong(f, "its chain has the wrong length")
        if f.small is not None:
            got = b"".join(self.drive.read(lba, n) for lba, n in runs)[:f.size]
            if got != f.small: return self.wrong(f, f"{sum(a != b for a, b in zip(got, f.small))} of {f.size} bytes")
        else:
            runs = [list(r) for r in runs]
            for sectors, start in f.parts:
                at = 0
                while at < sectors:
                    n = min(runs[0][1], sectors - at, 32768); got = self.drive.rw(0x28, runs[0][0], n, start=start + at*128*STEP & 0xffffffff)
                    if got["wrong"]: return self.wrong(f, f"{got['wrong']} bytes, the first {got['first']} after sector {runs[0][0]}")
                    at += n; runs[0][0] += n; runs[0][1] -= n
                    if not runs[0][1]: runs.pop(0)
        self.done["files checked"] += 1; self.done["bytes checked"] += f.size; return True
    def wrong(self, f, why): ERRORS.append(f"{f.name}: {why}"); self.app.log(f"WRONG: {ERRORS[-1]}"); self.done["files wrong"] += 1; return False
    def delete(self, f):
        if f.cluster: self.fs.release(f.cluster)
        self.fs.erase(f.spot); self.fs.sync(); self.files.remove(f); self.done["files deleted"] += 1
    def append(self, f, sectors):
        fs = self.fs; start = random.getrandbits(32); old = f.size//SECTOR; have = len(list(fs.chain(f.cluster))); need = -(-(old + sectors)//fs.spc)
        if need > have: tail = list(fs.chain(f.cluster))[-1]; fs.allocate(need - have, tail)
        f.size += sectors*SECTOR; f.parts.append((sectors, start)); runs = [list(r) for r in fs.runs(f.cluster, f.size)]; skip = old
        while skip: n = min(skip, runs[0][1]); runs[0][0] += n; runs[0][1] -= n; skip -= n; runs = runs[1:] if not runs[0][1] else runs
        self.write_run(runs, [(sectors, start)]); fs.update(f.spot, f.cluster, f.size); fs.sync(); self.done["appends"] += 1; self.done["bytes written"] += sectors*SECTOR
    def overwrite(self, f):
        """New data in the middle, the rest has to stay."""
        k = random.randrange(len(f.parts)); sectors, start = f.parts[k]
        if sectors < 3: return
        a = random.randrange(1, sectors - 1); n = random.randrange(1, min(sectors - a, 4000) + 1); new = random.getrandbits(32); before = sum(s for s, _ in f.parts[:k]) + a
        runs = [list(r) for r in self.fs.runs(f.cluster, f.size)]
        while before: m = min(before, runs[0][1]); runs[0][0] += m; runs[0][1] -= m; before -= m; runs = runs[1:] if not runs[0][1] else runs
        self.write_run(runs, [(n, new)]); f.parts[k:k + 1] = [p for p in ((a, start), (n, new), (sectors - a - n, start + (a + n)*128*STEP & 0xffffffff)) if p[0]]; self.done["overwrites"] += 1; self.done["bytes written"] += n*SECTOR
    def remove_tree(self, folder, entry):
        for name, isdir, c, size, spot in list(self.fs.list(folder)):
            if name in (".", ".."): continue
            if isdir: self.remove_tree(c, spot)
            else:
                if c: self.fs.release(c)
                self.fs.erase(spot); self.done["files deleted"] += 1
        self.fs.release(folder); self.fs.erase(entry); self.done["folders deleted"] += 1
    def others(self, folder, path="", depth=0):
        out = []
        for name, isdir, c, size, _ in self.fs.list(folder):
            if name in (".", "..", "PANOTEST"): continue
            if isdir: out += self.others(c, path + name + "/", depth + 1) if depth < 4 and len(out) < 400 else []
            elif size: out.append((path + name, c, size))
        return out
    def fingerprint(self, files):
        out = {}
        for name, c, size in files:
            crc = [got["crc"] for lba, n in self.fs.runs(c, size) for got in [self.drive.rw(0x28, lba, m, start=0) for lba, m in self.split(lba, n)]]; out[name] = crc
        return out
    @staticmethod
    def split(lba, n): return [(lba + i, min(32768, n - i)) for i in range(0, n, 32768)]
    def run(self, seconds):
        begin = time.time(); self.drive.ready(30); fs = self.fs = Fat32(self.drive); app = self.app
        self.note("reading the files that are not ours"); every = self.others(fs.root); random.Random(1).shuffle(every)
        mine, total = [], 0
        for x in every:
            if total + x[2] < 150e6 and len(mine) < 120: mine.append(x); total += x[2]
        before = self.fingerprint(mine); self.note(f"{len(mine)} of {len(every)} files that are not ours read, {total/1e6:.0f} MB")
        old = fs.find(fs.root, "PANOTEST")
        if old: self.note("deleting PANOTEST from last time"); self.remove_tree(old[2], old[4]); fs.sync()
        free0 = fs.free; top = fs.mkdir(fs.root, "PANOTEST"); large, small, full = (fs.mkdir(top, n) for n in ("LARGE", "SMALL", "FULL")); fs.sync(); self.done["folders made"] += 4
        for mb in (1, 4, 16, 64):
            self.note(f"writing LARGE/{mb}MB.BIN"); f = self.create(large, f"{mb}MB.BIN", mb << 20, True); self.note(f"checking LARGE/{mb}MB.BIN"); self.verify(f)
        self.note("small files of odd sizes")
        for size in (0, 1, 511, 512, 513, 2047, 2048, 2049, 4095, 4096, 4097, 12345, 30000): self.verify(self.create(small, f"S{size}.BIN", size))
        self.note("filling the folder FULL with 300 files")
        many = []
        for i in range(300):
            many.append(self.create(full, f"F{i:04}.TXT", random.choice((0, 7, 100, 600, 1500))))
            if i % 50 == 49: self.note(f"FULL has {i + 1} files")
        names = [x[0] for x in fs.list(full) if x[0][0] != "."]
        if sorted(names) != sorted(f.name for f in many): ERRORS.append(f"FULL lists {len(names)} files, not 300")
        self.note(f"checking them, the folder takes {len(list(fs.chain(full)))} clusters"); [self.verify(f) for f in many]
        self.note("deleting every second one, then new ones into the holes"); [self.delete(f) for f in many[::2]]
        for i in range(60): self.verify(self.create(full, f"N{i:04}.DAT", random.randrange(0, 5000)))
        [self.verify(f) for f in many[1::20]]
        self.note("deleting the folder FULL with everything in it"); e = fs.find(top, "FULL"); self.files = [f for f in self.files if f.folder != full]; self.remove_tree(full, e[4]); fs.sync()
        n = 0
        while time.time() - begin < seconds - 25:
            n += 1; big = [f for f in self.files if f.parts]; what = random.random()
            if what < 0.25 and len(self.files) < 60: size = random.choice((1, 3, 200, 2000, 9000))*SECTOR; self.note(f"new file R{n}.BIN, {size//1024} KB"); self.verify(self.create(large, f"R{n}.BIN", size, True))
            elif what < 0.45: self.note(f"new small file T{n}.DAT"); self.verify(self.create(small, f"T{n}.DAT", random.randrange(0, 20000)))
            elif what < 0.60: f = random.choice(big); k = random.choice((1, 7, 64, 3000)); self.note(f"{f.name}: {k*SECTOR//1024 or 0.5} KB more at the end"); self.append(f, k); self.verify(f)
            elif what < 0.75: f = random.choice(big); self.note(f"{f.name}: new data in the middle"); self.overwrite(f); self.verify(f)
            elif what < 0.88: f = random.choice(self.files); self.note(f"checking {f.name} again"); self.verify(f)
            elif len(self.files) > 12: f = random.choice([f for f in self.files if f.name != "64MB.BIN"]); self.note(f"deleting {f.name}"); self.delete(f)
            if n % 12 == 0: d = fs.mkdir(small, f"D{n}"); fs.sync(); self.done["folders made"] += 1; self.verify(self.create(d, "DEEP.DAT", 3000))
        self.note("a list and a checker for a normal computer"); listing = []
        place = {large: "LARGE/", small: "SMALL/"}; place.update({x[2]: "SMALL/" + x[0] + "/" for x in fs.list(small) if x[1] and x[0][0] != "."})
        for f in self.files:
            crc = zlib.crc32(f.small) if f.small is not None else self.crc(f); listing.append(f"{crc:08x} {f.size} {place[f.folder]}{f.name}")
        for name, text in (("LIST.TXT", "\n".join(listing) + "\n"), ("CHECK.PY", CHECKER)):
            f = self.create(top, name, 0); self.files.remove(f); data = text.encode(); f.small, f.size = data, len(data); f.cluster = fs.allocate(-(-len(data)//fs.size))[0]; self.write_small(f); fs.update(f.spot, f.cluster, f.size); fs.sync(); self.files.append(f)
        self.drive.flush(); self.note("starting over: everything from the drive again, nothing from memory"); again = Fat32(self.drive); [self.verify(f, again) for f in list(self.files)]
        for lba in random.sample(sorted(fs.touched), min(40, len(fs.touched))):
            if self.drive.read(lba, 1) != self.drive.read(lba + fs.fatsize, 1): ERRORS.append("the two copies of the FAT differ")
        used = sum(len(list(again.chain(f.cluster))) for f in self.files if f.cluster) + sum(len(list(again.chain(c))) for c in (top, *place))
        if free0 - used != again.free: ERRORS.append(f"free clusters: {again.free}, expected {free0 - used}")
        self.fs = again; after = self.fingerprint(mine); changed = [n for n in before if before[n] != after[n]]
        if changed: ERRORS.append(f"files that are not ours changed: {', '.join(changed[:5])}")
        self.others_ok = f"{len(mine) - len(changed)} of {len(mine)}"; self.note("done")
    others_ok = "not looked at"
    def crc(self, f):
        """CRC32 of a large file, from its patterns."""
        c = 0
        for sectors, start in f.parts:
            for at in range(0, sectors, 512): c = zlib.crc32(pattern(start + at*128*STEP & 0xffffffff, min(512, sectors - at)*SECTOR), c); self.app.idle() if not at % 2048 else None
        return c
CHECKER = '''import os, zlib
os.chdir(os.path.dirname(os.path.abspath(__file__)))
good = bad = 0
for line in open("LIST.TXT"):
    crc, size, name = line.split(); c = n = 0
    with open(name, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): c = zlib.crc32(b, c); n += len(b)
    if c == int(crc, 16) and n == int(size): good += 1
    else: bad += 1; print("WRONG:", name)
print(good, "files right,", bad, "wrong")
'''

# ------------------------------------------------------------------------------------------------ all together
class App:
    def __init__(self, seconds, port):
        self.start, self.seconds, self.lines, self.quiet = time.time(), seconds, deque(maxlen=12), 0
        self.link = Link(); self.inputs = Inputs(self.link); self.drive = Drive(self.link, self.idle); self.work = Workout(self); self.view = "{}"; self.last, self.worst, self.over = 0, 0, False
        state = self.link.read(USB_STATE)[0]; self.speed = "High-Speed" if state >> 13 & 1 else "Full-Speed"; self.serve(port)
    def log(self, text):
        line = f"{time.time() - self.start:6.1f} s  {text}"; self.lines.append(line); print(line, flush=True)
    def idle(self):
        """Called all the time, also in the middle of drive commands."""
        now = time.time()
        if now - self.last < 0.012: return
        if self.last: self.worst = max(self.worst, now - self.last)
        self.last = now
        while self.inputs.poll(): pass
        i, w, d = self.inputs, self.work, self.drive
        rate = lambda k: d.speed[k][0]/d.speed[k][1]/1e6 if d.speed[k][1] else 0
        self.view = json.dumps({"t": round(now - self.start, 1), "of": self.seconds, "over": self.over, "speed": self.speed, "x": i.x, "y": i.y, "buttons": i.buttons, "wheel": i.wheel, "trail": list(i.trail),
            "keys": i.keys, "mods": i.mods, "text": i.text[-220:], "pads": i.pads, "count": i.count, "same": i.same, "rate": i.per_second(), "lost": i.missed + i.dropped + i.bad, "log": list(i.log),
            "busy": w.busy, "done": w.done, "read": round(rate("read"), 1), "write": round(rate("write"), 1), "out": d.bytes_out, "in": d.bytes_in, "commands": d.commands, "errors": ERRORS[-6:], "lines": list(self.lines)})
    def serve(self, port):
        app, page = self, open(os.path.join(HERE, "usbapp.html"), "rb").read()
        class Page(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self):
                try:
                    if self.path != "/live": self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(page); return
                    self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.send_header("Cache-Control", "no-store"); self.end_headers(); old = ""
                    while True:
                        if app.view != old: old = app.view; self.wfile.write(b"data: " + old.encode() + b"\n\n"); self.wfile.flush()
                        time.sleep(0.03)
                except OSError: pass
        for p in range(port, port + 20):
            try: self.server = http.server.ThreadingHTTPServer(("0.0.0.0", p), Page); break
            except OSError: continue
        self.server.daemon_threads = True; threading.Thread(target=self.server.serve_forever, daemon=True).start()
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect((self.link.ip, 9)); mine = s.getsockname()[0]
        except OSError: mine = "127.0.0.1"
        print(f"\n\a>>> OPEN THIS IN A BROWSER:   http://localhost:{p}   on this computer, or   http://{mine}:{p}   on any other in your network\n>>> Then type, use the mouse and the gamepad, whatever you like. The drive works at the same time.\n", flush=True)
        if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"): webbrowser.open(f"http://localhost:{p}")
    def run(self):
        try: self.work.run(self.seconds)
        except KeyboardInterrupt: self.log("stopped by you"); ERRORS.append("stopped before the end")
        except Exception as e: ERRORS.append(f"{type(e).__name__}: {e}"); self.log(ERRORS[-1]); traceback.print_exc()
        self.over = True; self.log("the drive is finished. 15 more seconds for the inputs")
        end = time.time() + 15
        while time.time() < end: self.idle(); time.sleep(0.005)
        self.report()
    def report(self):
        i, w, d = self.inputs, self.work, self.drive; c = i.count; seconds = time.time() - self.start
        print("\n===== RESULT"); print(f"  {seconds:.0f} seconds, {self.speed}, state {self.link.read(USB_STATE)[0]:#x}")
        print(f"\n  INPUTS, from the core's own outputs: {c['keyboard']} keyboard, {c['mouse']} mouse, {c['gamepad']} gamepad events and {i.same} gamepad reports without a change")
        print(f"    lost in the board {i.dropped}, lost on the way here {i.missed}, damaged {i.bad}")
        if c["keyboard"]: print(f"    keys: {', '.join(f'{k} x{n}' for k, n in i.pressed.most_common(40))}\n    typed: {i.text!r}")
        if c["mouse"]: print(f"    mouse: moved {i.path} steps, {', '.join(f'{k} x{n}' for k, n in i.clicks.most_common()) or 'no clicks'}")
        for slot, (low, high) in i.sweep.items(): print(f"    gamepad in slot {slot}: left stick x {low[0]}..{high[0]} y {low[1]}..{high[1]}, right stick x {low[2]}..{high[2]} y {low[3]}..{high[3]}")
        if i.padseen: print(f"    gamepad: {', '.join(f'{k} x{n}' for k, n in i.padseen.most_common())}")
        for (kind, slot), g in sorted(i.gap.items()): print(f"    slot {slot}, {('', 'keyboard', 'mouse', 'gamepad')[kind]}: shortest time between two events {g/1000:.2f} ms")
        print(f"\n  DRIVE: {d.commands} SCSI commands, {d.bytes_out/1e6:.0f} MB written, {d.bytes_in/1e6:.0f} MB read")
        for k in ("write", "read"):
            if d.speed[k][1]: print(f"    long {k}s: {d.speed[k][0]/d.speed[k][1]/1e6:.1f} MB/s on average, {d.best[k]/1e6:.1f} at best, with the inputs in use")
        print("    " + ", ".join(f"{k} {n:,}" for k, n in w.done.items())); print(f"    files that are not ours, unchanged: {w.others_ok}"); print(f"    network packets asked for again: {self.link.again}, longest time without looking at the inputs {self.worst*1000:.0f} ms")
        print("\n  " + (f"{len(ERRORS)} PROBLEMS:\n    " + "\n    ".join(ERRORS[:20]) if ERRORS else "NO PROBLEMS"))
        for name in ("keyboard", "mouse", "gamepad"):
            if not c[name]: print(f"  NOT TESTED: nothing came from a {name}")
def main():
    value = lambda name, other: type(other)(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else other
    print("=== USB APP"); app = App(value("--minutes", 5.0)*60, value("--port", 8000)); app.run(); print("\n=== END", flush=True)
if __name__ == "__main__": main()
