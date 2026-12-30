"""Ask a USB drive on the Pano for its name, size and first sector, and measure its speed. Never writes to it."""
import sys, time; sys.path.insert(0, "projects/usb_hid_host/tools")
import usbscope as u
M, DATA, SEND, MHZ = 0x12800, 0x13000, 0x13800, 62.5         # DATA from the drive, SEND to it
SETUP, LENGTH, GO, STATE, RESIDUE = (M + 4*i for i in range(4, 9))
def get(*addresses):
    got = u.read(*addresses)
    if got is None: raise SystemExit("the board does not answer")
    return got
def speed(): return "High-Speed" if get(0x11800)[0] >> 13 & 1 else "Full-Speed"
def start(cdb, length=0, write=False):
    u.write(GO, 0)
    cdb = bytes(cdb); words = cdb.ljust(16, b"\0")
    for i in range(4): u.write(M + 4*i, int.from_bytes(words[12 - 4*i:16 - 4*i], "little"))  # LiteX: top word first
    u.write(SETUP, len(cdb) | (0 if write else 1 << 12)); u.write(LENGTH, length); u.write(GO, 1)
def scsi(cdb, length=0, wait=10, write=False):
    """One command. A write sends what is in the board's 2 KB, again and again if it is longer. Returns status (0 good, 1 refused, 2 USB failure), its data (2 KB at most), bytes, seconds."""
    start(cdb, length, write)
    end = time.time() + wait
    while not get(STATE)[0] & 2:
        if time.time() > end:
            u.write(GO, 0)                                                      # Cancels it
            return "no answer", b"", 0, 0
    state, residue, clocks, moved = get(STATE, RESIDUE, RESIDUE + 4, RESIDUE + 8)
    status = state >> 2 & 3
    count = 0 if status == 2 else length - residue
    want, data = [DATA + i for i in range(0, 0 if write else min(count, 2048), 4)], b""
    for i in range(0, len(want), 4): data += b"".join(w.to_bytes(4, "little") for w in get(*want[i:i + 4]))
    u.write(GO, 0)
    return status, data[:count], count, clocks/MHZ/1e6
def sense():
    status, data, count, _ = scsi([3, 0, 0, 0, 18, 0], 18)
    return f"sense {data[2] & 15:x}, code {data[12]:02x} {data[13]:02x}" if status == 0 and count >= 14 else "no reason given"
def read10(lba, sectors, size): return scsi(b"\x28\0" + lba.to_bytes(4, "big") + b"\0" + sectors.to_bytes(2, "big") + b"\0", sectors*size)
def main():
    if not get(STATE)[0] & 1: print("Plug a USB drive into the Pano now.", flush=True)
    end = time.time() + 60
    while not get(STATE)[0] & 1:
        if time.time() > end: raise SystemExit(f"NO DRIVE after a minute. USB state {get(0x11800)[0]:#x}")
        time.sleep(0.2)
    print(f"DRIVE FOUND. USB state {get(0x11800)[0]:#x}, {speed()}")
    status, data, count, _ = scsi([0x12, 0, 0, 0, 36, 0], 36)
    if status != 0: raise SystemExit(f"INQUIRY failed: {status}, {sense()}")
    print("NAME     ", " ".join(data[8:36].decode("ascii", "replace").split()))
    for n in range(40):
        status = scsi([0]*6)[0]
        if status == 0: break
        why = sense(); time.sleep(0.25)
    else: raise SystemExit(f"NOT READY: {status}, {why}")
    print(f"READY     after {n + 1} tries")
    status, data, count, _ = scsi([0x25] + [0]*9, 8)
    if status != 0 or count != 8: raise SystemExit(f"READ CAPACITY failed: {status}, {count} bytes, {sense()}")
    last, size = int.from_bytes(data[:4], "big"), int.from_bytes(data[4:], "big")
    print(f"SIZE      {last + 1} sectors of {size} bytes, {(last + 1)*size/1e9:.2f} GB")
    status, first, count, _ = read10(0, 1, size)
    if status != 0: raise SystemExit(f"READ failed: {status}, {sense()}")
    print(f"SECTOR 0  {count} bytes, " + ("ends in 55 aa as it should" if first[510:512] == b"\x55\xaa" else "no 55 aa at the end"))
    for i in (0, 16, 448, 464, 496): print(f"  {i:03x}  {first[i:i + 16].hex(' ')}")
    same = 0
    for n in range(10):
        status, again, _, _ = read10(0, 4, size)
        same += status == 0 and again[:512] == first[:512]
    print(f"AGAIN     {same} of 10 reads gave the same sector")
    for sectors in (1, 8, 128, 8192):
        status, _, count, seconds = read10(0, sectors, size)
        print(f"SPEED     {sectors:4} sectors at once: " + (f"{count/seconds/1000:.0f} KB/s" if status == 0 else f"failed: {status}, {sense()}"))
    print("USB DRIVE TEST " + ("OK" if same == 10 and status == 0 else "FAILED"))
if __name__ == "__main__": main()
