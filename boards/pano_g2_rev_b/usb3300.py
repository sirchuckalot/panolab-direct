# SPDX-License-Identifier: GPL-3.0-or-later
"""Pins and timing of the Pano G2's USB3300 and hub chip. The logic is in usb3300.v."""
from migen import Instance, ResetSignal
from litex.build.generic_platform import IOStandard, Pins

PINS = dict(data="A7 B8 A8 D6 C6 B6 A6 A4", dir="C7", nxt="C5", stp="A5", clkout="C12", phy_reset="C9",
            hub_n="W11", ref_pad="W12")


def attach_usb3300(top, platform, link, sys_clk):
    """link has dir, nxt, stp, di, do, oe, clk and rst_n, all in the USB clock."""
    platform.add_extension([("usb_" + name, 0, Pins(pins), IOStandard("LVCMOS33")) for name, pins in PINS.items()])
    pads = {name: platform.request("usb_" + name) for name in PINS}
    top.specials += Instance("g2_usb3300", name="g2_usb3300",
        i_ref125=platform.lookup_request("clk125"), i_rst=ResetSignal(),
        o_ref24_pad=pads["ref_pad"], o_phy_reset=pads["phy_reset"], o_hub_reset_n=pads["hub_n"], o_stp=pads["stp"],
        i_clkout=pads["clkout"], i_dir=pads["dir"], i_nxt=pads["nxt"], io_data=pads["data"],
        o_clk60=link.clk, o_rst_n=link.rst_n, o_core_dir=link.dir, o_core_nxt=link.nxt, o_core_di=link.di,
        i_core_stp=link.stp, i_core_oe=link.oe, i_core_do=link.do)
    link.clk.attr.add("keep")
    platform.add_period_constraint(pads["clkout"], 16.658)
    platform.add_false_path_constraints(sys_clk, link.clk)
    # Budgets proven with the register test: USB3300 output 2 to 5 ns, its setup 6 ns, plus the board.
    for i in range(8):
        platform.add_platform_command(f'NET "usb_data({i})" TNM = "usb_data_pads" | SLEW = FAST;')
    platform.add_platform_command('''
NET "usb_dir" TNM = "usb_takeover";
NET "usb_nxt" TNM = "usb_next_pad";
NET "usb_stp" TNM = "usb_stop_pad" | SLEW = FAST;
TIMEGRP "usb_inputs" = "usb_takeover" OR "usb_next_pad" OR "usb_data_pads";
TIMEGRP "usb_inputs" OFFSET = IN 10.658 ns VALID 11.658 ns BEFORE "usb_clkout" RISING;
TIMEGRP "usb_data_pads" OFFSET = OUT 8.158 ns AFTER "usb_clkout" RISING;
TIMEGRP "usb_stop_pad" OFFSET = OUT 8.158 ns AFTER "usb_clkout" RISING;
TIMESPEC "TS_usb_veto" = FROM "usb_takeover" TO "usb_data_pads" 9.158 ns;''')
