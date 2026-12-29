import importlib.util, socket, time
spec = importlib.util.spec_from_file_location("board", "host/board.py")
board = importlib.util.module_from_spec(spec); spec.loader.exec_module(board)
ip = board.find(board.stored()["management_mac"])
link = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); link.settimeout(1)
head = bytes.fromhex("4e6f1044 00000000")
word = lambda v: v.to_bytes(4, "big")
number = 0
def read(*addresses, tries=25):
    """The board repeats a question's number in its answer. Over Wi-Fi an answer can be seconds late, so it is matched."""
    global number
    number = (number + 4) % (1 << 24)
    ask = head + bytes([0, 15, 0, len(addresses)]) + word(number) + b"".join(map(word, addresses))
    for _ in range(tries):
        link.sendto(ask, (ip, 1234)); end = time.time() + 1
        while time.time() < end:
            try: got = link.recv(1500)
            except (socket.timeout, BlockingIOError): break
            if got[12:16] == word(number) and len(got) >= 16 + 4*len(addresses):
                return [int.from_bytes(got[16 + 4*i:20 + 4*i], "big") for i in range(len(addresses))]
    return None
def write(address, value, check=True):
    for _ in range(5):
        link.sendto(head + bytes([0, 15, 1, 0]) + word(address) + word(value), (ip, 1234))
        if not check or read(address) == [value]:
            return
    raise SystemExit(f"register {address:x} did not take its value")
S = 0x12000
def capture(mask, value, length=600, before=8, wait=5):
    write(S+0x04, 0); time.sleep(0.05)
    for a, v in ((0x00, 0), (0x10, mask), (0x14, value), (0x20, 1), (0x30, before), (0x2c, length)):
        write(S+a, v)
    for _ in range(5):
        write(S+0x0c, 1, check=False)
        if read(S+0x08) == [0]: break
    write(S+0x24, 0); write(S+0x24, 1); write(S+0x04, 1)
    end = time.time() + wait
    while read(S+0x28) != [1]:
        if time.time() > end: return None
        time.sleep(0.05)
    words = []
    while len(words) < length:
        got = read(*[S+0x38]*4, tries=1)
        if got is None: return "lost"
        words += got
    return words
def events(words):
    t, now, last, said = -1, 0, 1, None
    for w in words:
        if w >> 20 & 1: t += w & 0xfffff; continue
        t += 1; now = w
        d, n, s, o, di, do = now & 1, now >> 1 & 1, now >> 2 & 1, now >> 3 & 1, now >> 4 & 255, now >> 12 & 255
        if o and n and not d: yield t, f">{do:02x}"
        if s: yield t, "STP"
        if d and last and n: yield t, f"<{di:02x}"
        if d and last and not n and di != said: yield t, f"(line {di:02x})"; said = di
        last = d
def show(words, most=70):
    out, at = "", None
    for t, what in list(events(words))[:most]:
        if at is None or t - at > 120: out += f"\n{t/60:9.2f} us:"
        out += " " + what; at = t
    print(out)
if __name__ == "__main__":
    print("state", hex((read(0x11800) or [0])[0]))
    for _ in range(4):
        words = capture(0xff008, 0x45008)
        if words != "lost": break
    if words is None: print("no SOF seen in 5 seconds: the core is not sending any")
    elif words == "lost": print("Wi-Fi kept losing packets, run it again")
    else: show(words)
