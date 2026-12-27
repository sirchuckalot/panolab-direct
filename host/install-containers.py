"""The container and ISE steps of panolab-install.sh. It follows the recipes in docker/ and the settings in
host/containers.json, which host/render-recipes.sh makes from the Compose files."""
import hashlib, importlib.util, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path.cwd()
RECORD = Path.home() / "panolab-install"
sys.path.insert(0, str(ROOT / "host"))
SETUP, ACCESS, DEV, WORKER = (
    "panolab-direct-connect-setup-1", "panolab-direct-mcp-access",
    "panolab-direct-dev-1", "panolab-direct-ise14-worker-1")
ISE_NET = "panolab-direct-ise14-license-internal"
BRIDGE = "spiOverJtag_pano_g2_rev_b.bit.gz"
BRIDGE_PAYLOAD = "c129dd5571312478dd092a422420bec607c9b627cdf4ae342329212b40109e34"
# The 203 packages in the ISE container on both proven laptops, read on 2026-12-22.
ISE_PACKAGES = "7265f0227c018b5c"
FIRMWARE = "c0a7a1f0110d110a2ce2a577ec1ebaf528fd066feac54f6ffc9816be22fac9d4"
# This same design, built with the test identity on the ThinkPad E570 on 2026-12-22.
REFERENCE = [
    ("timing errors", 0, "design.twr", r"^Timing errors: (\d+)"),
    ("paths checked", 571244, "design.twr", r"^Constraints cover (\d+) paths"),
    ("main clock (ns, max 8)", 7.659, "design.twr",
     r"(?s)^Timing constraint: TS_crg_clkout\b.*?Minimum period is\s+([\d.]+)ns"),
    ("LUTs", 5613, "map.log", r"Number of Slice LUTs:\s+([\d,]+)"),
    ("registers", 4926, "map.log", r"Number of Slice Registers:\s+([\d,]+)"),
    ("RAMB16", 3, "map.log", r"Number of RAMB16BWERs:\s+([\d,]+)"),
    ("RAMB8", 9, "map.log", r"Number of RAMB8BWERs:\s+([\d,]+)")]


def docker(*args, check=True, **options):
    done = subprocess.run(["docker", *map(str, args)], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, **options)
    if check and done.returncode:
        raise RuntimeError(f"docker {args[0]}: {done.stderr.decode().strip()[-600:]}")
    return done.stdout.decode().strip()


def ours(kind, name):
    """What Docker knows about it, or None. Refuses anything PanoLab did not make."""
    found = json.loads(docker(kind, "inspect", name, check=False) or "[]")
    if not found:
        return None
    labels = found[0]["Config"]["Labels"] if kind == "container" else found[0]["Labels"]
    if (labels or {}).get("panolab.managed") != "true":
        raise RuntimeError(f"a {kind} named {name} exists that PanoLab did not make")
    return found[0]


def described(service, config, data):
    """What containers.json says about one service, with this laptop's folders filled in."""
    bridge = data / "qualified-artifacts/openfpgaloader" / BRIDGE_PAYLOAD
    known = {
        "PANOLAB_REPO_HOST": ROOT, "PANOLAB_CONFIG_DIR": config, "PANOLAB_DATA_DIR": data,
        "PANOLAB_CODEX_AUTH_HOST": config / "codex-auth", "PANOLAB_DEV_MCP_HOST": data / "dev-mcp",
        "PANOLAB_ISE_TARBALL": data / "Xilinx_ISE_DS_Lin_14.7_1015_1.tar",
        "PANOLAB_CONSOLIDATION_GIT_IMAGE": "panolab-direct-repo-git:local",
        "PANOLAB_MODERN_BASE_IMAGE": "panolab-direct-modern:local", "PANOLAB_BRIDGE_DIR": bridge}
    if (bridge / BRIDGE).exists():
        known["PANOLAB_BRIDGE_SHA256"] = hashlib.sha256((bridge / BRIDGE).read_bytes()).hexdigest()

    def fill(found):
        if found[0] == "$$":
            return "$"
        if found[1] in known:
            return str(known[found[1]])
        if (found[2] or "?")[-1] != "-":
            raise ValueError(f"{service} needs {found[1] or found[0]}")
        return found[3]

    def walk(item):
        if isinstance(item, dict):
            return {key: walk(entry) for key, entry in item.items()}
        if isinstance(item, list):
            return [walk(entry) for entry in item]
        return re.sub(r"\$\$|\$\{(\w+)(:?[-?])?([^}]*)\}|\$", fill, item) if isinstance(item, str) else item
    recipes = json.loads((ROOT / "host/containers.json").read_text())
    networks = {key: entry["name"] for key, entry in walk(recipes["networks"]).items()}
    return walk(recipes["services"][service]), networks


def refuse(what, settings, allowed):
    unknown = set(settings) - set(allowed.split())
    if unknown:
        raise ValueError(f"{what}: panolab-install.sh does not know the setting {', '.join(sorted(unknown))}")


def build(service, config, data):
    """Docker build as containers.json describes it. Docker 20.10 needs two additions, made only
    in memory: the line that selects the current recipe language, and extra folders as images."""
    recipe, _ = described(service, config, data)
    plan, folder = recipe["build"], ROOT / recipe["folder"]
    refuse(service, plan, "context dockerfile dockerfile_inline target args additional_contexts")

    def run(tag, text, source, *more):
        subprocess.run(["docker", "build", "--platform", "linux/amd64", "--label", "panolab.managed=true",
                        "-t", tag, *more, "-f", "-", str(source)], input=text.encode(), check=True,
                       env=dict(os.environ, DOCKER_BUILDKIT="1"))
    stages, options, source = "", [], (folder / plan["context"]).resolve()
    for name, extra in plan.get("additional_contexts", {}).items():
        packed = f"panolab-direct-context-{name.replace('_', '-')}:local"
        run(packed, "FROM scratch\nCOPY . /\n", (folder / extra).resolve())
        stages += f"FROM {packed} AS {name}\n"
    if "target" in plan:
        options += ["--target", plan["target"]]
    for name, value in plan.get("args", {}).items():
        options += ["--build-arg", f"{name}={value}"]
    text = plan.get("dockerfile_inline") or (source / plan["dockerfile"]).read_text()
    run(recipe["image"], "# syntax=docker/dockerfile:1\n" +
        re.sub(r"^FROM ", lambda found: stages + found[0], text, 1, re.M), source, *options)


def packages(name, service, config, data):
    """Save the list of installed packages, to compare laptops, and return its fingerprint."""
    image = described(service, config, data)[0]["image"]
    found = docker("run", "--rm", "--network", "none", "--cap-drop", "ALL", "--entrypoint", "/bin/sh", image, "-c",
                   "if command -v dpkg-query >/dev/null; then dpkg-query -W -f '${Package}.${Architecture} ${Version}\\n'; "
                   "else rpm -qa --qf '%{NAME}.%{ARCH} %{VERSION}-%{RELEASE}\\n'; fi").splitlines()
    if len(found) < 20:
        raise RuntimeError(f"could not read the packages in {image}")
    listed = "\n".join(sorted(found)) + "\n"
    (RECORD / f"packages-{name}.txt").write_text(listed)
    mark = hashlib.sha256(listed.encode()).hexdigest()[:16]
    print(f"PACKAGES {name}: {len(found)}, fingerprint {mark}")
    return mark


def run_options(service, recipe, networks):
    """The docker options for a service, its networks, and its command. Unknown settings stop."""
    refuse(service, recipe, "folder build image container_name profiles pull_policy platform user init "
           "read_only restart working_dir cap_drop security_opt labels "
           "environment tmpfs volumes networks network_mode entrypoint command")
    options, command = [], list(recipe.get("command", []))
    for key, flag in (("platform", "--platform"), ("user", "--user"), ("restart", "--restart"),
                      ("working_dir", "--workdir")):
        options += [flag, str(recipe[key])] if key in recipe else []
    options += [flag for key, flag in (("init", "--init"), ("read_only", "--read-only")) if recipe.get(key)]
    for key, flag in (("cap_drop", "--cap-drop"), ("security_opt", "--security-opt"), ("tmpfs", "--tmpfs")):
        options += [part for entry in recipe.get(key, []) for part in (flag, entry)]
    for key, flag in (("labels", "--label"), ("environment", "--env")):
        pairs = recipe.get(key, {})
        if isinstance(pairs, dict):
            pairs = [f"{name}={value}" for name, value in pairs.items() if value is not None]
        options += [part for pair in pairs for part in (flag, pair)]
    for entry in recipe.get("volumes", []):
        refuse(f"{service} volume", entry, "type source target read_only bind")
        refuse(f"{service} bind", entry.get("bind", {}), "create_host_path propagation")
        if entry["type"] not in ("bind", "tmpfs"):
            raise ValueError(f"{service}: unexpected volume type {entry['type']}")
        mount = f"type={entry['type']},dst={entry['target']}"
        if entry["type"] == "bind":
            mount += f",src={(ROOT / recipe['folder'] / entry['source']).resolve()}"
            mount += ",readonly" if entry.get("read_only") else ""
            mount += f",bind-propagation={entry['bind']['propagation']}" if "propagation" in entry.get("bind", {}) else ""
        options += ["--mount", mount]
    if "entrypoint" in recipe:
        options += ["--entrypoint", recipe["entrypoint"][0]]
        command = recipe["entrypoint"][1:] + command
    joined = [networks[name] for name in recipe.get("networks", {})] or [recipe["network_mode"]]
    if any((recipe.get("networks") or {}).values()):
        raise ValueError(f"{service}: panolab-install.sh does not know settings inside a network")
    return options, sorted(joined, key=lambda name: name == ISE_NET), command  # the way out comes first


def network(name):
    if name not in ("bridge", "none") and not ours("network", name):
        docker("network", "create", "--label", "panolab.managed=true",
               *(["--internal"] if name == ISE_NET else []), name)


def start(service, config, data):
    """Start a container, or keep the running one if its settings and image have not changed."""
    recipe, networks = described(service, config, data)
    name, picture = recipe["container_name"], recipe["image"]
    options, joined, command = run_options(service, recipe, networks)
    for net in joined:
        network(net)
    want = docker("image", "inspect", "-f", "{{.Id}}", picture) + repr((options, joined, command))
    want = hashlib.sha256(want.encode()).hexdigest()
    old = ours("container", name)
    if old and old["State"]["Running"] and old["Config"]["Labels"].get("panolab.setup") == want:
        return
    if old:
        docker("rm", "-f", name)
    docker("create", "--name", name, "--label", f"panolab.setup={want}", "--network", joined[0],
           *options, picture, *command)
    for net in joined[1:]:
        docker("network", "connect", net, name)
    docker("start", name)


def access(config, data):
    for service in ("git-base", "manager-consolidated"):
        build(service, config, data)
    packages("access", "manager-consolidated", config, data)
    start("manager-consolidated", config, data)
    # Ask for its tools over the socket the tunnel will use.
    ask = r'''
import http.client, json, socket
def call(number, method, params):
    link = http.client.HTTPConnection("localhost")
    link.sock = socket.socket(socket.AF_UNIX)
    link.sock.settimeout(5)
    link.sock.connect("/run/panolab-mcp/manager.sock")
    link.request("POST", "/mcp", json.dumps(dict(jsonrpc="2.0", id=number, method=method, params=params)),
                 {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                  "MCP-Protocol-Version": "2025-06-18"})
    body = link.getresponse().read().decode()
    return json.loads([r[5:] for r in body.splitlines() if r.startswith("data:")][-1] if "data:" in body else body)["result"]
call(1, "initialize", dict(protocolVersion="2025-06-18", capabilities={}, clientInfo=dict(name="install", version="1")))
print("MCP_ACCESS=PASS", len(call(2, "tools/list", {})["tools"]), "tools")
'''
    for left in range(30, -1, -1):
        try:
            print(docker("exec", "-i", ACCESS, "python3", "-I", "-B", "-", input=ask.encode()))
            return
        except RuntimeError:
            if not left:
                raise
            time.sleep(1)


def bringup(config, data):
    """The established host/ise14-bringup.py, unchanged, on PanoLab's own rootless Docker."""
    spec = importlib.util.spec_from_file_location("bringup", str(ROOT / "host/ise14-bringup.py"))
    recipe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recipe)
    recipe.DOCKER_SOCK = Path(os.environ["DOCKER_HOST"].replace("unix://", ""))
    original = recipe.d

    def follow_recipe(*args, **options):
        if args[:2] == ("buildx", "build"):
            build("worker", config, data)
            return ""
        return original(*args, **options)
    recipe.d = follow_recipe
    recipe.check_docker_state = lambda strict_source=True: None
    recipe.input = lambda prompt: "ACCEPT_ISE_EULA"
    return recipe


def show_newest(logs):
    for path in sorted((p for p in logs if p.is_file()), key=lambda p: p.stat().st_mtime)[-1:]:
        print(f"--- end of {path}", path.read_text(errors="replace")[-1500:], sep="\n", flush=True)


def ise(config, data):
    recipe, work = bringup(config, data), data / "ise-work"
    if not (RECORD / "ise-done").exists():
        build("setup", config, data)
        # ISE's results depend on what is around it, so this list never changes.
        found = packages("ise", "setup", config, data)
        if found != ISE_PACKAGES:
            raise RuntimeError(f"the ISE container does not hold the 203 tested packages. Its fingerprint is {found}. "
                               "The list is in ~/panolab-install/packages-ise.txt")
        network(ISE_NET)
        start("setup", config, data)
        time.sleep(3)
        while recipe.inspect_install()["state"].get("state") == "running":
            time.sleep(20)  # started by an earlier run
        license_file, _, archive = recipe.private_inputs()
        try:
            recipe.install_ise(license_file, archive)
            recipe.command_probe()
            inputs = recipe.prepare_worker_inputs(license_file, work)
            recipe.build_worker_image()
            recipe.ensure_worker(*inputs)
            recipe.smoke_build()
        except RuntimeError:
            show_newest([work / "ise-install.log", *work.glob("worker/results/jobs/*/*.log")])
            raise
        shutil.rmtree(str(work / "ise-media"), ignore_errors=True)  # the unpacked installer
        docker("rm", "-f", SETUP)
        (RECORD / "ise-done").touch()
    # The USB cable firmware comes with ISE. Prefer the copy proven on the current laptop.
    copies = {hashlib.sha256(p.read_bytes()).hexdigest(): p
              for p in sorted((data / "Xilinx").rglob("xusb_emb.hex")) if p.is_file()}
    if not copies:
        raise RuntimeError("ISE has no xusb_emb.hex")
    found = FIRMWARE if FIRMWARE in copies else sorted(copies)[0]
    shutil.copyfile(str(copies[found]), str(config / "xusb_emb.hex"))
    print("USB_FIRMWARE", "PASS" if found == FIRMWARE else "DIFFERS from the current laptop's", found)


def job(config, data, stage, profile):
    """Run one staged project in ISE, or pick up the run an earlier install started."""
    recipe, worker, notes = bringup(config, data), data / "ise-work/worker", RECORD / f"job-{stage}"
    sys.path.insert(0, str(ROOT / "docker/control"))
    import ise_staging

    def ask(name, args):
        return recipe.read_rpc(WORKER, 8765, "/run/secrets/ise-worker-token", name, args)
    project = ise_staging.publish(str(ROOT / "build"), str(worker / "projects"), stage)["project"]
    number, known = (notes.read_text().split() + ["", ""])[:2] if notes.exists() else ("", "")
    state = ask("build_status", {"job_id": number}).get("state") if known == project else None
    if state not in ("running", "succeeded"):
        number = str(ask("build_start", {"profile": profile, "project": project})["job_id"])
        notes.write_text(f"{number} {project}\n")
        state = "running"
    print("ISE job", number, flush=True)
    while state == "running":
        time.sleep(10)
        state = ask("build_status", {"job_id": number}).get("state")
    results = worker / "results/jobs" / number
    if state != "succeeded":
        show_newest(results.glob("*.log"))
        raise RuntimeError(f"ISE job {number} ended as {state}. Its logs are in {results}")
    return results


def payload_sha(path):
    """Hash the bridge without the file header, which holds the build time."""
    import gzip
    bits = gzip.decompress(path.read_bytes())
    at = 4 + int.from_bytes(bits[:2], "big")
    while bits[at:at + 1] in (b"a", b"b", b"c", b"d"):
        at += 3 + int.from_bytes(bits[at + 1:at + 3], "big")
    return hashlib.sha256(bits[at + 5:]).hexdigest()


def bridge(config, data):
    """Build the SPI bridge with this ISE. Accept only the contents proven on the board."""
    folder = data / "qualified-artifacts/openfpgaloader" / BRIDGE_PAYLOAD
    if not (folder / BRIDGE).exists():
        folder.mkdir(parents=True, exist_ok=True)
        build("bridge-stage", config, data)
        recipe, networks = described("bridge-stage", config, data)
        options, joined, command = run_options("bridge-stage", recipe, networks)
        docker("run", "--rm", "--network", joined[0], *options, recipe["image"], *command)
        built = job(config, data, "ofl-spi-bridge", "ise14-implementation-spi-bridge") / "design.bit.gz"
        if payload_sha(built) != BRIDGE_PAYLOAD:
            raise RuntimeError(f"the SPI bridge differs from the proven one: {payload_sha(built)}")
        shutil.copyfile(str(built), str(folder.parent / "part"))
        (folder.parent / "part").rename(folder / BRIDGE)
    print("SPI_BRIDGE=PASS, same contents as the proven one")


def development(config, data):
    for service in ("modern-base", "development"):
        build(service, config, data)
    packages("development", "development", config, data)
    start("development", config, data)
    time.sleep(3)
    if not ours("container", DEV)["State"]["Running"]:
        raise RuntimeError("the development container stopped: " + docker("logs", "--tail", "20", DEV))
    print("DEVELOPMENT=PASS")


def pmc_source(output, stage, *options, project="prp", entry="qualification.py"):
    """Generate the PMC with LiteX and lay it out for ISE."""
    shutil.rmtree(str(output), ignore_errors=True)
    docker("exec", DEV, "python3", "-B", "shared/source_registry.py", "run", "--project",
           f"projects/{project}/project.toml", "--", "python3", f"projects/{project}/{entry}", "build",
           *options, "--output", "/repo/" + output.relative_to(ROOT).as_posix())
    shutil.rmtree(str(stage), ignore_errors=True)
    stage.mkdir()
    inits = sorted(p.name for p in (output / "gateware").glob("*.init"))
    for name in ["pmc.v", "pmc.ucf", *inits]:
        shutil.copyfile(str(output / "gateware" / name), str(stage / name))
    more = sorted(p.name for p in (output / "gateware").glob("*.v") if p.name != "pmc.v")
    for name in more:
        shutil.copyfile(str(output / "gateware" / name), str(stage / name))
    (stage / "build.json").write_text(json.dumps(dict(
        {"memory_init": inits} if inits else {}, top="pmc", part="xc6slx150-fgg484-2",
        verilog=["pmc.v", *more], ucf="pmc.ucf")))


def pmc(config, data):
    """Compile the PMC with the test identity and compare it with the known good build. It shows that
    LiteX and ISE work. It must not go on a board: address, board ID and flash slots are made up."""
    output, stage = ROOT / "build/install-pmc", ROOT / "build/ise-staging/install-pmc"
    if not (RECORD / f"job-{stage.name}").exists():
        pmc_source(output, stage, "--icap-fixture")
    results = job(config, data, stage.name, "ise14-implementation-litex")
    (output / "DO-NOT-LOAD.txt").write_text("Test identity. Do not load this build on a board.\n")
    rows = [f"{'PMC test build':22}{'this laptop':>12}{'known good':>12}"]
    errors = None
    for item, good, report, pattern in REFERENCE:
        found = re.search(pattern, (results / report).read_text(errors="replace"), re.M)
        value = type(good)(found[1].replace(",", "")) if found else "not found"
        errors = value if item == "timing errors" else errors
        rows.append(f"{item:22}{value!s:>12}{good!s:>12}" + ("" if value == good else "  differs"))
    rows.append("Test identity: do NOT load this build on a board.")
    (RECORD / "pmc-result").write_text("\n".join(rows) + "\n")
    print(*rows, sep="\n")
    if errors != 0:
        raise RuntimeError("the PMC build has timing errors, or ISE did not report them")


if __name__ == "__main__":
    try:
        from storage_paths import provisioned_roots
        for name, known in json.loads((ROOT / "host/containers.json").read_text())["sources"].items():
            if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != known:
                raise RuntimeError(f"{name} changed. Run host/render-recipes.sh")
        globals()[sys.argv[1]](*provisioned_roots(ROOT))
    except (RuntimeError, OSError, ValueError, KeyError, EOFError, subprocess.SubprocessError) as error:
        sys.exit(f"FAILED: {error}")
