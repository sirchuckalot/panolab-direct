# SPDX-License-Identifier: GPL-3.0-or-later
from litex.build.generic_platform import Pins, IOStandard
from migen import ClockSignal, Instance, Mux, ResetSignal, Signal
from migen.genlib.cdc import MultiReg


def bind_usb(top, platform, diag, hub, sys_clk, reference, source_ok, operational=None):
    pins = dict(data="A7 B8 A8 D6 C6 B6 A6 A4", dir="C7", nxt="C5", stp="A5",
                clkout="C12", phy_reset="C9", hub_n="W11", ref_pad="W12")
    platform.add_extension([("usb_" + k, 0, Pins(v), IOStandard("LVCMOS33"))
                            for k, v in pins.items()])
    pads = {k: platform.request("usb_" + k) for k in pins}
    link = diag.slice
    tx, oe, stp = link.tx, link.oe, link.stp
    if operational is not None:
        active = operational.active
        tx = Mux(active, operational.drive, tx)
        oe = active | oe
        stp = Mux(active, operational.stop, stp)
    ready = Signal()
    top.specials += [
        MultiReg(ready, diag.guard_ready, n=3),
        Instance("g2_usb_board", name="usb_board",
            i_sys=ClockSignal(), i_sys_rst=ResetSignal(),
            i_reference=reference, i_reset_hold=diag.reset_hold,
            i_caught=diag.cd_catch.rst, o_pad_clear=diag.pad_clear,
            i_source_ok=source_ok,
            i_restart=diag.restart, i_busy=diag.busy, i_failed=diag.fault,
            i_command_fire=link.valid & link.ready, i_command_write=link.write,
            i_observe_addr=hub.bus.adr[:7], o_observe_data=hub.observe_data,
            i_permit=hub.permit, i_clkout=pads["clkout"], i_dir=link.dir, i_nxt=link.nxt,
            i_link_reset=ResetSignal("ulpi"), i_link_oe=oe, i_link_stp=stp,
            i_tx=tx, io_data=pads["data"], o_rx=link.data,
            o_ulpi=diag.cd_ulpi.clk, o_ref_pad=pads["ref_pad"],
            o_phy_reset=pads["phy_reset"], o_hub_n=pads["hub_n"], o_stp=pads["stp"],
            o_healthy=diag.healthy, o_ready=ready, o_fault=diag.guard_fault),
    ]
    top.comb += [link.dir.eq(pads["dir"]), link.nxt.eq(pads["nxt"]),
                 diag.peer_reset.eq(~ready)]
    sys_clk.attr.add("keep")
    diag.cd_ulpi.clk.attr.add("keep")
    platform.add_period_constraint(pads["clkout"], 16.658)
    # TNM on the external nets selects pads. Use one group per pad,
    # then union the inputs so DIR and DATA retain their output-path groups.
    for i in range(8):
        platform.add_platform_command(f'NET "usb_data({i})" TNM = "usb_data_pads" | SLEW = FAST;')
    platform.add_platform_command('''
NET "usb_dir" TNM = "usb_takeover";
NET "usb_nxt" TNM = "usb_next_pad";
TIMEGRP "usb_inputs" = "usb_takeover" OR "usb_next_pad" OR "usb_data_pads";
# R1.2 ns. PHY tCO 2..5, differential flight +/-0.5, reserve 0.5.
TIMEGRP "usb_inputs" OFFSET = IN 10.658 ns VALID 11.658 ns BEFORE "usb_clkout" RISING;
# 6 setup, 0 hold, clock and outbound flight each 0..1, reserve 0.5.
# Fast corner minimum DATA/STP and clocked T >=0.500 ns requires TRACE review.
NET "usb_stp" TNM = "usb_stop_pad" | SLEW = FAST;
TIMEGRP "usb_data_pads" OFFSET = OUT 8.158 ns AFTER "usb_clkout" RISING;
TIMEGRP "usb_stop_pad" OFFSET = OUT 8.158 ns AFTER "usb_clkout" RISING;
# Direct T veto. Verify tDIS + relative flight + 0.5 < 16.658 + min enable.
TIMESPEC "TS_usb_veto" = FROM "usb_takeover" TO "usb_data_pads" 9.158 ns;
TIMESPEC "TS_usb_dir_stp" = FROM "usb_takeover" TO "usb_stop_pad" 8.158 ns;
NET "{sys}" TNM_NET = "usb_sys";
NET "{link_clk}" TNM_NET = "usb_link";
NET "usb_board/raw_return" TNM_NET = "usb_raw";
TIMESPEC "TS_usb_dll_reset" = FROM "usb_sys" TO "usb_raw" 8 ns DATAPATHONLY;
TIMESPEC "TS_usb_raw_heartbeat" = FROM "usb_raw" TO "usb_sys" 8 ns DATAPATHONLY;
TIMESPEC "TS_usb_request" = FROM "usb_sys" TO "usb_link" 8 ns DATAPATHONLY;
TIMESPEC "TS_usb_response" = FROM "usb_link" TO "usb_sys" 8 ns DATAPATHONLY;
# CLKFX period derived from Y13 by ISE. Check propagation and ref heartbeat.
NET "usb_board/ref24" TNM_NET = "usb_ref";
TIMESPEC "TS_usb_heartbeat" = FROM "usb_ref" TO "usb_sys" 8 ns DATAPATHONLY;
TIMESPEC "TS_usb_start" = FROM "usb_sys" TO "usb_ref" 8 ns DATAPATHONLY;
''', sys=sys_clk, link_clk=diag.cd_ulpi.clk)
