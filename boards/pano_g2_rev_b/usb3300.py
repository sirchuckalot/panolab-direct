# SPDX-License-Identifier: GPL-3.0-or-later
"""Pins and timing of the Pano G2's USB3300 and hub chip. The logic is in usb3300.v."""
from migen import Instance, Signal
from litex.build.generic_platform import IOStandard, Pins

PINS = dict(data="A7 B8 A8 D6 C6 B6 A6 A4", dir="C7", nxt="C5", stp="A5", clkout="C12", phy_reset="C9",
            hub_n="W11", ref_pad="W12")


def attach_usb3300(top, platform, link, sys_clk, watch=None):
    """link has dir, nxt, stp, di, do, oe, clk and rst_n, all in the USB clock. watch shows lock24, phy_reset, hub_n."""
    seen = {name: getattr(watch, name) if watch else Signal() for name in ("lock24", "phy_reset", "hub_n")}
    platform.add_extension([("usb_" + name, 0, Pins(pins), IOStandard("LVCMOS33")) for name, pins in PINS.items()])
    pads = {name: platform.request("usb_" + name) for name in PINS}
    top.specials += Instance("g2_usb3300", name="g2_usb3300",
        i_ref125=platform.lookup_request("clk125"),
        o_ref24_pad=pads["ref_pad"], o_phy_reset=seen["phy_reset"], o_hub_reset_n=seen["hub_n"],
        o_watch24=seen["lock24"], o_stp=pads["stp"],
        i_clkout=pads["clkout"], i_dir=pads["dir"], i_nxt=pads["nxt"], io_data=pads["data"],
        o_clk60=link.clk, o_rst_n=link.rst_n, o_core_dir=link.dir, o_core_nxt=link.nxt, o_core_di=link.di,
        i_core_stp=link.stp, i_core_do=link.do)
    top.comb += [pads["phy_reset"].eq(seen["phy_reset"]), pads["hub_n"].eq(seen["hub_n"])]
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
    # The ULPI engine of usb_hid_host answers the USB3300 within one clock, so it stays near these pins. Left alone, ISE once
    # spread it over 76 columns. It needs about a quarter of this region, and ISE is free inside of it. See PINS.md.
    platform.add_platform_command('''
INST "usb_hid_host/gen_advanced.gen_phy_ulpi.u_sie_ulpi/*" AREA_GROUP = "usb_engine";
AREA_GROUP "usb_engine" RANGE = SLICE_X0Y168:SLICE_X23Y189;''')
