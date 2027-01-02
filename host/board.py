#!/usr/bin/env python3
"""Work with the Pano G2 (Rev B) on the Xilinx USB cable. Run it in a terminal on the PanoLab laptop.

  python3 host/board.py check      does the board answer?
  python3 host/board.py copy       save a copy of the whole flash
  python3 host/board.py identity   store the address and serial number from the board's label
  python3 host/board.py build      compile the PMC for that board
  python3 host/board.py build usb_hid_host   the same PMC with the USB test harness
  python3 host/board.py build misteward      the same, with MiSTeward on the USB drive
  python3 host/board.py build pacman         the same, with Pac-Man and virtual I/O for the viewer
                                   (add t1 to t4 for another placement, after a very close timing miss)
  python3 host/board.py load       run that PMC from the FPGA's memory

Nothing here writes the flash. Switching the board off and on always brings back the design in it.
Private files are kept in ~/panolab-private, which no container sees and uninstall leaves alone."""
import hashlib, importlib.util, ipaddress, json, os, re, shutil, socket, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path.home() / "panolab-private"
WORK = ROOT / "build/board"
DEV = "panolab-direct-dev-1"
MIB, FLASH = 1 << 20, 16 << 20
POWER = "Switch the Pano off and on, wait 30 seconds, and run this again."
# The flash of the first PanoLab board before PanoLab wrote to it (docs/EVIDENCE.md).
FIRST = "1773049f710e8bfa6f52f9ea2eb552345896285e1603ce8b90b32c5e029f7ec4"


class Stop(Exception):
    pass


def inside(*command, text=True, limit=300):
    """Run a command in the development container. Gives its exit code and output."""
    done = subprocess.run(["docker", "exec", DEV, "timeout", str(limit), *command], stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT if text else subprocess.DEVNULL)
    return done.returncode, done.stdout.decode(errors="replace") if text else done.stdout


def loader(*options, limit=300):
    return inside("openFPGALoader", "-b", "pano_g2_rev_b", "--cable", "xilinxPlatformCableUsb", "--pid", "0x000d",
                  "--probe-firmware", "/run/panolab-usb/xusb_emb.hex", "--freq", "750000", *options, limit=limit)


def must(what, *options):
    code, said = loader(*options)
    if code:
        raise Stop(f"{what} failed. {POWER}\n{said.strip()[-800:]}")
    return said


def cable():
    found = []
    for vendor in Path("/sys/bus/usb/devices").glob("*/idVendor"):
        try:
            if vendor.read_text().strip() == "03fd":
                found.append((vendor.parent / "idProduct").read_text().strip())
        except OSError:
            pass  # just unplugged
    if len(found) != 1:
        raise Stop(f"found {len(found)} Xilinx USB cables, need exactly one")
    if found[0] not in ("000d", "0008"):
        raise Stop(f"cable 03fd:{found[0]} has not been used with PanoLab")
    return found[0]


def status():
    """True when the FPGA runs a design without errors."""
    said = must("Reading the FPGA's status", "--read-register", "STAT")
    return "DONE=1 INIT_B=1 GWE=1" in said and "CRC_ERROR=0" in said


def ready():
    if cable() == "000d":
        # The cable gets its own program first and comes back as a new USB device. The loader that
        # did this cannot see the new one, so it never ends well. The next one can.
        print("Starting the USB cable", flush=True)
        loader("--detect", limit=25)
        for _ in range(20):
            time.sleep(1)
            try:
                if cable() == "0008":
                    break
            except Stop:
                pass  # between the two
        else:
            raise Stop("the USB cable did not start. Unplug it, plug it in and run this again.")
        time.sleep(2)
    if "idcode 0x401d093" not in must("Finding the FPGA", "--detect"):
        raise Stop(f"the board's FPGA did not answer. {POWER}")


def check():
    ready()
    if not status():
        raise Stop(f"the FPGA answers, but runs no design. {POWER}")
    print("BOARD OK: the FPGA answers and runs a design.")


def read(start, size):
    """Read part of the flash. The helper design must be loaded."""
    path = "/tmp/panolab-flash-part"
    inside("rm", "-f", path)
    try:
        must("Reading the flash", "--dump-flash", "--offset", hex(start), "--file-size", str(size),
             "--skip-load-bridge", "--skip-reset", path)
        code, data = inside("cat", path, text=False)
    finally:
        inside("rm", "-f", path)
    if code or len(data) != size:
        raise Stop(f"the flash gave {len(data)} bytes instead of {size}. {POWER}")
    return data


def whole(title, edges):
    parts = []
    for number, (start, end) in enumerate(zip(edges, edges[1:]), 1):
        parts.append(read(start, end - start))
        if number % 4 == 0 or end == FLASH:
            print(f"{title}: {end // MIB} of 16 MB", flush=True)
    return b"".join(parts)


def agree(one, two):
    """One copy both reads agree on. Where they differ, read again until a third read confirms one."""
    result = bytearray(one)
    for start in range(0, FLASH, MIB):
        spot = slice(start, start + MIB)
        if one[spot] == two[spot]:
            continue
        print(f"The two reads differ at {start // MIB} MB. Reading that part again.", flush=True)
        for _ in range(3):
            again = read(start, MIB)
            if again in (one[spot], two[spot]):
                result[spot] = again
                break
        else:
            raise Stop(f"the flash reads differently each time. Nothing was saved. {POWER}")
    return bytes(result)


def copy():
    print("The board stops working for about 15 minutes: no network, no picture. Its flash is only read.")
    ready()
    try:
        print("Loading the helper design into the FPGA's memory", flush=True)
        must("Loading the helper design", "--detect", "-f", "--skip-reset")
        one = whole("First read", list(range(0, FLASH + 1, MIB)))
        two = whole("Second read", [0, *range(MIB // 2, FLASH, MIB), FLASH])
        flash = agree(one, two)
        if len(set(flash)) == 1:
            raise Stop(f"the flash reads as empty, which cannot be right. Nothing was saved. {POWER}")
        folder = PRIVATE / time.strftime("flash-%Y%m%d-%H%M%S")
        folder.mkdir(parents=True)
        digest = hashlib.sha256(flash).hexdigest()
        (folder / "flash.bin").write_bytes(flash)
        (folder / "flash.bin.sha256").write_text(f"{digest}  flash.bin\n")
        for path in folder.iterdir():
            path.chmod(0o400)
        if hashlib.sha256((folder / "flash.bin").read_bytes()).hexdigest() != digest:
            raise Stop("the saved copy cannot be read back. Is the disk full?")
        starts = [hex(at) for at in range(0, FLASH, 256 << 10) if b"\xaa\x99\x55\x66" in flash[at:at + 64]]
        print(f"FLASH COPY OK: {folder}/flash.bin\nSHA-256: {digest}")
        print("FPGA designs start at:", ", ".join(starts) or "none found")
        if digest == FIRST:
            print("This is what the first board held before PanoLab wrote to it.")
    finally:
        code, _ = loader("--reset")
        time.sleep(3)
        try:
            back = code == 0 and status()
        except Stop:
            back = False
        print("The board runs its own design again." if back else
              "The board did not restart by itself. Switch the Pano off and on.")


def ask(question, good, tidy):
    while True:
        answer = tidy(input(question))
        lines = 1
        if good(answer):
            lines += 1
            if input(f"You typed {answer}. Is that what the label says? (y/n) ").strip().lower() == "y":
                # Take it off the screen, so it is not in anything copied from this window.
                print("\033[1A\033[2K" * lines, end="")
                return answer
        else:
            print("That does not look right. Please type it again.")


def identity():
    target = PRIVATE / "board.json"
    if target.exists() and input("A board is already stored. Replace it? (y/n) ").strip().lower() != "y":
        raise Stop("nothing was changed")
    print("Both are on the label of the Pano. They stay on this laptop. Do not send them in a chat.")
    address = ask("Network address (MAC), 12 digits and letters A to F: ",
                  lambda v: re.fullmatch("[0-9a-f]{12}", v) and 0 < int(v, 16) and not int(v[1], 16) & 1,
                  lambda v: re.sub(r"[\s:.-]", "", v).lower())
    serial = ask("Serial number: ", lambda v: re.fullmatch("[A-Za-z0-9-]{1,64}", v), str.strip)
    sys.path.insert(0, str(ROOT))
    from projects.prp.device_config import allocate_macs
    macs = [":".join(re.findall("..", f"{mac:012x}")) for mac in allocate_macs(int(address, 16))]
    PRIVATE.mkdir(exist_ok=True)
    target.write_text(json.dumps({
        "schema": 1, "target": "pano_g2_rev_b", "serial": serial, "factory_mac": macs[0],
        "management_mac": macs[0], "application_a_mac": macs[1], "application_b_mac": macs[2],
        "label_derived_stock_register_fields": {"board_id_from_rev_b_mapping": "0x08010000"},
        "physical_observation": {"fpga_normalized_idcode": "0x0401d093"}}, indent=1) + "\n")
    target.chmod(0o600)
    print(f"BOARD STORED in {target}")


def stored():
    if not (PRIVATE / "board.json").exists():
        raise Stop("no board is stored yet. Run: python3 host/board.py identity")
    return json.loads((PRIVATE / "board.json").read_text())


def timing(report):
    """The worst path of every failing constraint, and by how much the worst of all fails."""
    worst = 0.0
    for part in re.split(r"(?m)^Timing constraint: ", report)[1:]:
        paths = [(float(m[1]), m.start()) for m in re.finditer(r"(?m)^Slack[^:\n]*:\s*(-[\d.]+)ns", part)]
        if not paths:
            continue
        slack, at = min(paths)
        worst = min(worst, slack)
        ends = [m[1] for m in re.finditer(r"(?m)^\s+(?:Source|Destination):\s+(\S+)", part[at:])][:2]
        print(f"  {slack} ns  {' -> '.join(ends)}\n      {part.split(';')[0][:110]}", flush=True)
    return worst


def complaints(results):
    """ISE's errors. They are often far from the end of its logs"""
    found = [line for log in sorted(results.glob("*.log")) for line in log.read_text(errors="replace").splitlines()
             if line.startswith("ERROR")]
    print(f"\nISE's errors, {len(found)}:", *found[:20], sep="\n", flush=True)


def sizes(results):
    """How full the FPGA is, and what each clock needs"""
    full, rest = (results / "map.log").read_text(errors="replace"), (results / "design.twr").read_text(errors="replace")
    print("How full the FPGA is:", flush=True)
    for name, title in (("Slice LUTs", "LUTs"), ("Slice Registers", "registers"), ("occupied Slices", "slices"),
                        ("RAMB16BWERs", "16 Kbit memories"), ("RAMB8BWERs", "8 Kbit memories"), ("BUFG/BUFGMUXs", "global clocks")):
        found = re.search(rf"Number of {name}:\s+([\d,]+) out of\s+([\d,]+)\s+(\d+)%", full)
        print(f"  {title:18}{found[1]:>8} of {found[2]:>8}  {found[3]:>3}%" if found else f"  {title:18}not in the report")
    print("Clocks, in ns: what one period gives, and what the design needs:")
    for part in re.split(r"(?m)^Timing constraint: ", rest)[1:]:
        needs = re.search(r"Minimum period is\s+([\d.]+)ns", part)
        gives = re.search(r"(?m)^\s+Requirement:\s+([\d.]+)ns", part)
        if needs:
            print(f"  {part.split(' = ')[0][:40]:42}{gives[1] if gives else '?':>8}{needs[1]:>9}")
    print("At the pins, in ns: the limit, and what the design needs:")
    for part in re.split(r"(?m)^Timing constraint: ", rest)[1:]:
        needs = re.search(r"(?:Maximum delay|Minimum allowable offset) is\s+([\d.]+)ns", part)
        limit = re.search(r"([\d.]+) ns", part)
        if needs and limit:
            print(f"  {' '.join(part.split(limit[0])[0].split())[:58]:60}{limit[1]:>8}{needs[1]:>9}")


# What can be built: the project, its options, the name for ISE
BUILDS = {None: (None, (), "board-pmc"), "usb_hid_host": ("usb_hid_host", (), "board-usb-hid"),
          "misteward": ("misteward", (), "board-misteward"), "pacman": ("mister", ("--core", "pacman"), "board-pacman")}


def build(*options):
    what = next((name for name in BUILDS if name in options), None)
    project, more, name = BUILDS[what]
    # Same design, another starting point for the placer. The harness does best with the second.
    place = options[-1] if options and options[-1] != what else "t2" if project else "t1"
    stored()
    spec = importlib.util.spec_from_file_location("steps", str(ROOT / "host/install-containers.py"))
    steps = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(steps)
    from storage_paths import provisioned_roots
    folders = provisioned_roots(ROOT)
    shutil.rmtree(str(WORK), ignore_errors=True)
    WORK.mkdir(parents=True)
    # The generator only takes files under build/.
    shutil.copy2(str(PRIVATE / "board.json"), str(WORK / "board.json"))
    print("Generating the design" + (", about 3 minutes" if what == "pacman" else ""), flush=True)
    stage = ROOT / "build/ise-staging" / name
    source = {"project": project, "entry": "harness.py"} if project else {}
    stage.parent.mkdir(exist_ok=True)
    steps.pmc_source(WORK / "source", stage, "--device-config", "/repo/build/board/board.json", *more, **source)
    # One try only. A real timing problem fails in every placement, so say what fails and stop.
    minutes = 20 if what == "pacman" else 8
    print(f"Compiling it with ISE, about {minutes} minutes (placement {place})", flush=True)
    try:
        results = steps.job(*folders, stage.name, "ise14-implementation-litex" + ("" if place == "t1" else "-" + place))
    except RuntimeError:
        complaints(folders[1] / "ise-work/worker/results/jobs" / (steps.RECORD / f"job-{stage.name}").read_text().split()[0])
        raise
    report = (results / "design.twr").read_text(errors="replace")
    errors = re.search(r"^Timing errors: (\d+)", report, re.M)
    if not errors:
        raise Stop("ISE did not report the timing. Do not load this design.")
    sizes(results)
    if errors[1] != "0":
        # Or the next build would pick up this finished job again.
        (steps.RECORD / f"job-{stage.name}").unlink()
        print(f"{errors[1]} timing errors. The worst path of each kind:", flush=True)
        close = -0.1 < timing(report) < 0
        raise Stop("do not load this design. " + ("It is a very close miss: another placement may do, t1 to t4."
                                                  if close else "Fix the design, another placement will not help."))
    shutil.copyfile(str(results / "design.bit"), str(WORK / "part"))
    (WORK / "part").rename(WORK / "pmc-memory-only.bit")
    print("BOARD BUILD OK: 0 timing errors. Next: python3 host/board.py load")


def find(address):
    """The board's IP address, from this laptop's own list of neighbours."""
    lines = subprocess.run(["ip", "-j", "-4", "addr", "show", "scope", "global", "up"],
                           stdout=subprocess.PIPE, check=True).stdout
    nets = [ipaddress.ip_interface(f"{a['local']}/{max(a['prefixlen'], 24)}").network
            for link in json.loads(lines) if not link.get("ifname", "br-").startswith(("docker", "br-", "veth", "virbr"))
            for a in link.get("addr_info", [])]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as out:
        for _ in range(20):
            for net in nets:
                for host in net.hosts():
                    try:
                        out.sendto(b"", (str(host), 9))  # makes Linux ask who has this address
                    except OSError:
                        pass
            time.sleep(3)
            # Only who has answered just now. After a load the board can have a new address, and Linux still knows the old one
            seen = subprocess.run(["ip", "-j", "-4", "neigh", "show", "nud", "reachable"], stdout=subprocess.PIPE, check=True).stdout
            for neighbour in json.loads(seen or b"[]"):
                if neighbour.get("lladdr", "").lower() == address:
                    return neighbour["dst"]
    return None


def registers(ip, first, count):
    """Read PMC registers over Etherbone (read only). The PMC takes at most four in one request."""
    addresses = b"".join((4 * n).to_bytes(4, "big") for n in range(first, first + count))
    packet = bytes.fromhex("4e6f1044 00000000 000f00") + bytes([count]) + bytes(4) + addresses
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as link:
        link.settimeout(2)
        for _ in range(5):
            link.sendto(packet, (ip, 1234))
            try:
                words = link.recv(1500)[16:]
            except socket.timeout:
                continue
            if len(words) >= 4 * count:
                return [int.from_bytes(words[4 * n:4 * n + 4], "big") for n in range(count)]
    raise Stop("the board is on the network, but its PMC does not answer")


def load():
    board, design = stored(), WORK / "pmc-memory-only.bit"
    if not design.exists():
        raise Stop("nothing is built yet. Run: python3 host/board.py build")
    if (WORK / "board.json").read_text() != (PRIVATE / "board.json").read_text():
        raise Stop("the stored board changed after the build. Run: python3 host/board.py build")
    ready()
    print("Loading the PMC into the FPGA's memory, about a minute. The flash is not touched.", flush=True)
    must("Loading the design", "--write-sram", "/repo/" + design.relative_to(ROOT).as_posix())
    time.sleep(3)
    if not status():
        raise Stop(f"the design was loaded but does not run. {POWER}")
    print("LOADED. Looking for the board on the network", flush=True)
    ip = find(board["management_mac"])
    if not ip:
        raise Stop("the design runs, but the board did not appear on the network within a minute or two. Check "
                   "its network cable, and that this laptop is on the same network.")
    version, high, low = registers(ip, 0, 3)
    kind, image, slot = registers(ip, 3, 3)
    if (version, high << 32 | low, kind) != (0x10000, int(board["management_mac"].replace(":", ""), 16), 0x08010000):
        raise Stop("the PMC answers, but not with this board's identity")
    print(f"BOARD LOAD OK: the PMC runs and answers at {ip}, slot {slot}.")
    if (WORK / "source/core").is_dir():
        own = find(board["application_a_mac"])
        if not own:
            raise Stop("the PMC is there, but virtual I/O got no address of its own from the router")
        print(f"VIRTUAL I/O OK: it has its own address, {own}. Next, in this order:\n"
              "  here:            python3 projects/misteward/tools/files.py --core\n"
              f"  on your laptop:  python3 ~/panolab-viewer/viewer.py {own}")
    print("Switching the Pano off and on brings back the design in its flash.")


def main():
    commands = {f.__name__: f for f in (check, copy, identity, build, load)}
    if not re.fullmatch(r"check|copy|identity|load|build( usb_hid_host| misteward| pacman)?( t[1-4])?", " ".join(sys.argv[1:])):
        sys.exit(__doc__)
    if os.getuid() == 0:
        sys.exit("STOP: run this as your own user, not with sudo")
    os.umask(0o077)
    os.chdir(str(ROOT))
    os.environ["DOCKER_HOST"] = f"unix:///run/user/{os.getuid()}/docker.sock"
    os.environ.pop("DOCKER_CONTEXT", None)
    try:
        commands[sys.argv[1]](*sys.argv[2:])
    except (Stop, RuntimeError, OSError, ValueError, KeyError, EOFError, subprocess.SubprocessError) as error:
        sys.exit(f"STOP: {error}")
    except KeyboardInterrupt:
        sys.exit("STOP: cancelled")


if __name__ == "__main__":
    main()
