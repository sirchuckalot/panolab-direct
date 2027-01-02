# SPDX-License-Identifier: GPL-3.0-or-later
"""A converted MiSTer core as a netlist for the Spartan-6, and the clocks it asks for.

ISE's own Verilog reader is from 2013 and stumbles over converted code. Yosys reads all of it, so ISE only gets the finished
LUTs, registers and memories in one module. Nothing in here belongs to one core.
"""
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SLOWEST, FASTEST = 400, 1000            # MHz inside a PLL of speed grade -2, UG382 and DS162


def clocks(source):
    """What the core wants from its PLL in MHz, out of Quartus's own file"""
    files = sorted(source.glob("rtl/pll/pll_*.v"))
    if len(files) != 1:
        raise SystemExit(f"STOPPED: expected one PLL in {source}, found {len(files)}")
    text = files[0].read_text(encoding="latin-1")
    count = int(re.search(r"\.number_of_clocks\((\d+)\)", text)[1])
    return [float(re.search(rf'\.output_clock_frequency{i}\("([\d.]+) MHz"\)', text)[1]) for i in range(count)]


def pll(wanted, given):
    """A PLL that makes the clocks from `given` MHz, as close as it can. Returns its Verilog and the clocks it really makes"""
    choices = []
    for divide in range(1, 4):
        for multiply in range(1, 65):
            inside = given*multiply/divide
            if SLOWEST <= inside <= FASTEST and given/divide >= 19:
                parts = [min(max(round(inside/f), 1), 128) for f in wanted]
                made = [inside/p for p in parts]
                choices.append((max(round(abs(m/f - 1), 6) for m, f in zip(made, wanted)), -inside, divide, multiply, parts, made))
    _, _, divide, multiply, parts, made = min(choices)
    n = range(len(wanted))
    return f"""// Made by projects/mister/netlist.py. Wanted: {wanted} MHz. Made: {[round(m, 3) for m in made]} MHz
module pll (input refclk, input rst, {', '.join(f'output outclk_{i}' for i in n)}, output locked);
    wire back; wire [{len(wanted) - 1}:0] out;
    PLL_BASE #(.CLKIN_PERIOD({1000/given:.3f}), .DIVCLK_DIVIDE({divide}), .CLKFBOUT_MULT({multiply}),
               {', '.join(f'.CLKOUT{i}_DIVIDE({p})' for i, p in enumerate(parts))},
               .BANDWIDTH("OPTIMIZED"), .COMPENSATION("INTERNAL"))
        part (.CLKIN(refclk), .RST(rst), .CLKFBIN(back), .CLKFBOUT(back), .LOCKED(locked),
              {', '.join(f'.CLKOUT{i}(out[{i}])' for i in n)});
    {' '.join(f'BUFG buffer{i} (.I(out[{i}]), .O(outclk_{i}));' for i in n)}
endmodule
""", made


def netlist(files, clock, out, name="core"):
    """Writes out/core_netlist.v from the files of convert.py, and out/core_pll.v with `clock` in place of the simulation's PLL"""
    work = Path(files[0]).parent
    (Path(out)/f"{name}_pll.v").write_text(clock)
    (work/"pll.v").write_text("(* blackbox *) " + re.search(r"^module pll .*?;", clock, re.M)[0] + " endmodule\n")
    (work/"cfgstr.hex").touch()         # hps_io names it for cores without a menu text. Yosys wants to see it anyway
    shutil.copy(HERE/"core.v", work)
    sources = ["pll.v", *(Path(f).name for f in files if Path(f).name != "clock.v"), "core.v"]
    (work/"netlist.ys").write_text(f"""read_verilog -sv -DSYNTHESIS {' '.join(sources)}
hierarchy -check -top {name}
proc
flatten
opt
memory -nomap
setundef -undriven -zero
synth_xilinx -family xc6s -flatten -top {name} -noclkbuf -noiopad -nodsp
setundef -zero
clean
check
stat
write_verilog -noattr {name}_netlist.v
""")
    # setundef: MiSTer cores leave inputs open, and Quartus makes those 0. Yosys would choose. For Pac-Man's HDMI_FREEZE it chose 0 for
    # red and 1 for green and blue, so the board showed red only
    with (work/"netlist.log").open("w") as log:
        if subprocess.run(["yosys", "netlist.ys"], cwd=work, stdout=log, stderr=log).returncode:
            raise SystemExit("STOPPED: Yosys could not read the core:\n" + "\n".join((work/"netlist.log").read_text().splitlines()[-12:])
                             + f"\nSee {work/'netlist.log'}")
    text = (work/f"{name}_netlist.v").read_text()
    # Yosys writes this for newer chips as well. ISE does not know it, and 0 is what the Spartan-6 does anyway
    text = re.sub(r",\s*\.IS_\w+_INVERTED\(1'h0\)", "", text)
    left = sorted(set(re.findall(r"^  (\\?\$\S+|initial|always|\s*\.IS_\w+_INVERTED)", text, re.M)))
    if left:
        raise SystemExit(f"STOPPED: the netlist of {name} still holds {left[:5]}")
    # Nobody said how these bits start. The FPGA starts with zero, so that is what ISE gets to read
    (Path(out)/f"{name}_netlist.v").write_text(re.sub(r"(\d'[bh])([0-9a-fx]*x[0-9a-fx]*)", lambda m: m[1] + m[2].replace("x", "0"), text))
