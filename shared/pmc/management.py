# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded Etherbone management endpoint, independent of the application bus."""
from migen import If, Signal, FSM, NextState
from litex.gen import LiteXModule
from litex.soc.interconnect import wishbone
from liteeth.frontend.etherbone import LiteEthEtherbone
from .registers import PMCRegisters, CSR_BASE, CSR_PAGE_BYTES, ETHERBONE_PORT


class ManagementBus(LiteXModule):
    """Route one Etherbone master to PMC CSRs and an optional designated slave.

    App addresses are byte addresses relative to app_base on the remote side,
    translated to local word addresses on the app side. An application slave
    that times out is quarantined until PMC reset: a delayed ACK cannot satisfy
    a later access. ERR is translated to ACK/all-ones for the pinned Etherbone
    master (which does not terminate on ERR alone).
    """
    def __init__(self, master, common, *, app_bus=None, app_base=None,
                 app_size=None, timeout_cycles=1024):
        if master.data_width != 32 or master.adr_width != 30 or master.addressing != "word":
            raise ValueError("expected 32-bit word-addressed Etherbone master")
        if app_bus is None:
            if app_base is not None or app_size is not None:
                raise ValueError("app window requires a designated slave")
            self.comb += master.connect(common)
            return

        if (app_bus.data_width != 32 or app_bus.addressing != "word" or
            type(app_base) is not int or type(app_size) is not int or
            app_base < CSR_BASE + CSR_PAGE_BYTES or app_base % 4 or
            app_size <= 0 or app_size % 4 or app_base + app_size > 1 << 32 or
            app_size // 4 > 1 << app_bus.adr_width or
            type(timeout_cycles) is not int or timeout_cycles < 2):
            raise ValueError("invalid designated application window or timeout")

        common_sel = Signal()
        app_sel = Signal()
        self.app_quarantined = quarantined = Signal()
        access = wishbone.Interface.like(master)
        self.timeout = timeout = wishbone.Timeout(access, timeout_cycles)
        forward = {"adr", "dat_w", "sel", "we", "cti", "bte"}
        self.comb += [
            common_sel.eq((master.adr >= CSR_BASE//4) &
                          (master.adr < (CSR_BASE + CSR_PAGE_BYTES)//4)),
            app_sel.eq((master.adr >= app_base//4) &
                       (master.adr < (app_base + app_size)//4) & ~quarantined),
            master.connect(common, keep=forward),
            master.connect(access, keep=forward),
            common.cyc.eq(master.cyc & common_sel),
            common.stb.eq(master.stb & common_sel),
            access.cyc.eq(master.cyc & app_sel),
            access.stb.eq(master.stb & app_sel),
            access.connect(app_bus, keep=forward - {"adr"}),
            app_bus.adr.eq(access.adr - app_base//4),
            app_bus.cyc.eq(access.cyc),
            app_bus.stb.eq(access.stb),
            access.ack.eq((app_bus.ack | app_bus.err) & access.cyc & access.stb),
            access.dat_r.eq(app_bus.dat_r),
            If(app_bus.err, access.dat_r.eq(0xffffffff)),
            # Timeout's completion overrides slave response as needed.
            master.err.eq(0),
            If(common_sel,
                master.ack.eq(common.ack & master.cyc & master.stb),
                master.dat_r.eq(common.dat_r),
            ).Elif(app_sel,
                master.ack.eq(access.ack & master.cyc & master.stb),
                master.dat_r.eq(access.dat_r),
            ).Else(
                master.ack.eq(master.cyc & master.stb),
                master.dat_r.eq(0xffffffff),
            ),
        ]
        # Timeout is not a reset of application logic. Keep all later
        # application requests disconnected until a full PMC reset.
        self.sync += If(timeout.error, quarantined.eq(1))


class LeaseBusGate(LiteXModule):
    """Reject new management transactions while the lease is invalid.

    An already admitted bus transaction retains its routing until ACK.
    This avoids aborting an app cycle and misinterpreting a late ACK.
    The downstream router still bounds the app completion time.
    """
    def __init__(self, master, downstream, lease_valid):
        self.fsm = fsm = FSM(reset_state="IDLE")
        self.drained = Signal()
        self.comb += self.drained.eq(~fsm.ongoing("FORWARD"))
        fsm.act("IDLE",
            If(master.cyc & master.stb,
                If(lease_valid, NextState("FORWARD")).Else(NextState("DENY"))
            )
        )
        fsm.act("FORWARD",
            master.connect(downstream),
            If(~master.cyc | (master.stb & master.ack), NextState("IDLE"))
        )
        fsm.act("DENY",
            master.ack.eq(master.cyc & master.stb),
            master.dat_r.eq(0xffffffff),
            NextState("IDLE")
        )


class PMCManagementEndpoint(LiteXModule):
    """Bind the existing Etherbone engine to the isolated management bank.

    The caller MUST supply the management UDP crossbar with packet admission
    already enforced. This is a component, not the complete PMC network.
    """
    def __init__(self, udp, management_mac, board_id, image_id, image_slot,
                 qualified_slots, *, app_bus=None, app_base=None,
                 app_size=None, timeout_cycles=1024, lease_valid=None):
        self.identity = PMCRegisters(management_mac, board_id, image_id,
                                     image_slot, qualified_slots)
        self.etherbone = LiteEthEtherbone(udp, ETHERBONE_PORT, mode="master",
                                          buffer_depth=4, strict_address=True)
        master = self.etherbone.wishbone.bus
        if lease_valid is not None:
            gated = wishbone.Interface.like(master)
            self.lease_gate = LeaseBusGate(master, gated, lease_valid)
            master = gated
        self.router = ManagementBus(master, self.identity.bus,
                                    app_bus=app_bus, app_base=app_base,
                                    app_size=app_size, timeout_cycles=timeout_cycles)
