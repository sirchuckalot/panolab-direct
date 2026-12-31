# SPDX-License-Identifier: GPL-3.0-or-later
"""A MiSTer core to plain Verilog, by its recipe in cores/. The core's own files are never changed.

VHDL goes through GHDL, SystemVerilog through sv2v. Intel's memory and the clock part come from intel/ and clock.v.
"""
import re
import shutil
import subprocess
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def recipe(core):
    return tomllib.loads((HERE/"cores"/f"{core}.toml").read_text())


# Places in MiSTer's frame that only Quartus understands: names from inside an unnamed block, used outside of it
QUARTUS_ONLY = {"sys/video_mixer.sv": [(re.compile(
    r"generate\s+if\(GAMMA && HALF_DEPTH\) begin\s+wire \[7:0\] R_in .*?endgenerate", re.S),
    "\n".join(f"wire [((GAMMA && HALF_DEPTH) ? 7 : DWIDTH):0] {c}_in = frz ? 1'd0 : (GAMMA && HALF_DEPTH) ? {{{c},{c}}} : {c};"
              for c in "RGB"))]}


def once(text, name):
    """In "always ... begin reg x = 0;" the zero counts once, at power-up. sv2v would do it in every clock. Every FPGA and
    the simulator begin with zero anyway, so it can go"""
    lines, inside = text.splitlines(), False
    for i, line in enumerate(lines):
        if re.match(r"\s*(always|always_ff)\b.*\bbegin\b(\s*:\s*\w+)?\s*(//.*)?$", line):
            inside = True
        elif inside and re.match(r"\s*(reg|logic|integer)\b", line):
            for value in re.findall(r"=\s*([^,;]+)", line.split("//")[0]):
                if not re.fullmatch(r"(\d*'[bdhBDH])?0+", value.strip()):
                    raise SystemExit(f"STOPPED: {name} line {i + 1} begins with {value}, not with zero")
            lines[i] = re.sub(r"\s*=\s*[^,;]+", "", line.split("//")[0])
        elif inside and line.strip() and not line.strip().startswith("//"):
            inside = False
    return "\n".join(lines) + "\n"


def convert(core, source, out):
    """Returns the Verilog files in out. Everything the tools say is in out/convert.log"""
    plan, out = recipe(core), Path(out)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)

    def run(*command, to):
        with (out/to).open("w") as output:
            done = subprocess.run([str(c) for c in command], cwd=out, stdout=output, stderr=subprocess.PIPE, text=True)
        with (out/"convert.log").open("a") as log:
            log.write(f"\n--- {' '.join(map(str, command))}\n{done.stderr}")
        if done.returncode:
            raise SystemExit(f"STOPPED: {command[0]} could not convert {core}:\n{done.stderr[-1500:]}\nSee {out/'convert.log'}")

    files = [out/"altsyncram.v", out/"clock.v"]
    shutil.copy(HERE/"intel/altsyncram.v", out)
    shutil.copy(HERE/"clock.v", out)
    if plan.get("vhdl"):
        # Quartus takes "x : work.y" for "x : entity work.y", GHDL does not. And GHDL calls output q of an instance alu
        # "alu_q", also if the core has a signal of that name. So the instances get names of their own
        texts = {Path(name).name: (source/name).read_text(encoding="latin-1") for name in plan["vhdl"]}
        parts = "|".join({m for text in texts.values() for m in re.findall(r"^\s*entity\s+(\w+)\s+is", text, re.M | re.I)})
        for name, text in texts.items():
            text = re.sub(r"(:\s*)work\.", r"\1entity work.", text)
            text = re.sub(rf"^(\s*\w+)(\s*:\s*(?:entity\s+work\.)?(?:{parts})\b)", r"\1_part\2", text, flags=re.M | re.I)
            (out/name).write_text(text, encoding="latin-1")
        rules = ["--std=08", "-fsynopsys", "-frelaxed", "-P."]
        run("ghdl", "-a", *rules, "--work=altera_mf", HERE/"intel/altera_mf.vhd", to="ghdl.txt")
        run("ghdl", "-a", *rules, "--work=unisim", HERE/"intel/unisim.vhd", to="ghdl.txt")
        run("ghdl", "-a", *rules, *(Path(name).name for name in plan["vhdl"]), to="ghdl.txt")
        run("ghdl", "--synth", *rules, "--out=verilog", plan["vhdl_top"], to="from_vhdl.v")
        # VHDL may call a port "do". SystemVerilog may not, so Verilator has to read this as plain Verilog
        text = (out/"from_vhdl.v").read_text()
        # VHDL does not care about capitals, Verilog does
        text = re.sub(rf"^module {plan['vhdl_top']}$", f"module {plan['vhdl_top']}", text, flags=re.M | re.I)
        for module in re.finditer(r"^module (\w+)(.*?)^endmodule", text, re.M | re.S):
            names = re.findall(r"^\s*(?:wire|reg)\s*(?:\[[^\]]*\])?\s*(\w+);", module[2], re.M)
            if len(names) != len(set(names)):
                raise SystemExit(f"STOPPED: GHDL used a name twice in {module[1]}: {sorted({n for n in names if names.count(n) > 1})}")
        (out/"from_vhdl.v").write_text('`ifdef VERILATOR\n`begin_keywords "1364-2005"\n`endif\n' + text
                                       + "\n`ifdef VERILATOR\n`end_keywords\n`endif\n")
        files.append(out/"from_vhdl.v")
    (out/"build_id.v").write_text('`define BUILD_DATE "panolab"\n')
    pieces = []
    for name, modules in plan.get("modules", {}).items():
        text = (source/name).read_text(encoding="latin-1")
        for module in modules:
            pieces.append(re.search(rf"^module {module}\b.*?^endmodule", text, re.M | re.S)[0])
    (out/"pieces.sv").write_text(once("\n\n".join(pieces) + "\n", "pieces.sv"))
    frame = []
    for name in plan["verilog"]:
        text = (source/name).read_text(encoding="latin-1")
        for old, new in QUARTUS_ONLY.get(name, []):
            text, found = old.subn(lambda _: new, text)
            if found != 1:
                raise SystemExit(f"STOPPED: {name} has changed, look at QUARTUS_ONLY in convert.py")
        frame.append(out/Path(name).name)
        frame[-1].write_text(once(text, name), encoding="latin-1")
    run("sv2v", f"-I{out}", *frame, out/"pieces.sv", to="from_sv.v")
    # MiSTer's hps_io leaves out some declarations where a core does not use them. Everywhere else a name that is not
    # declared stops the build
    text = "`default_nettype none\n" + re.sub(
        r"^module hps_io\b.*?^endmodule$",
        lambda m: "`default_nettype wire\n/* verilator lint_off PROCASSWIRE */\n/* verilator lint_off IMPLICIT */\n" + m[0]
        + "\n/* verilator lint_on PROCASSWIRE */\n/* verilator lint_on IMPLICIT */\n`default_nettype none",
        (out/"from_sv.v").read_text(), flags=re.M | re.S) + "`default_nettype wire\n"
    # hps_io asks for the length of the core's menu text. sv2v takes the parameter for a number of 4 bytes, so we count
    menu = re.search(r"localparam (?:\[[^\]]*\] )?CONF_STR = \{(.*)\};", text)
    length = sum(len(part) for part in re.findall(r'"((?:[^"\\]|\\.)*)"', menu[1])) if menu else 0
    text, found = re.subn(r"parameter STRLEN = 4;", f"parameter STRLEN = {length};", text)
    if not length or found != 1:
        raise SystemExit(f"STOPPED: cannot find the menu text of {core}")
    (out/"from_sv.v").write_text(text)
    files.append(out/"from_sv.v")
    return files
