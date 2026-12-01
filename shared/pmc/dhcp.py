"""CPU-independent DHCP address ownership for PMC v1.0.

Uses the pinned LiteEth engine; no DHCP packet processing is duplicated.
A lease is relinquished at expiry before a new acquisition.
The management datapath must gate non-DHCP traffic with address_valid.
"""
from migen import FSM, If, NextState, NextValue, Signal
from litex.gen import LiteXModule
from litex.gen.genlib.misc import WaitTimer
from liteeth.core.dhcp import LiteEthDHCP


class DHCPLease(LiteXModule):
    """Control the existing start/done/timeout transaction interface.

    LiteEth's done means idle, not success. Timeout resets its FSM but
    does not necessarily clear the previous IP or lease outputs.
    """
    def __init__(self, engine, sys_clk_freq):
        if not isinstance(sys_clk_freq, int) or sys_clk_freq < 1:
            raise ValueError("system frequency must be a positive integer")
        self.acquire_enable = Signal(reset=1)
        self.address_valid = valid = Signal()
        self.ip_address = address = Signal(32)
        remaining = Signal(32)
        ticks = Signal(max=max(2, sys_clk_freq))
        timed_out = Signal()
        self.retry = retry = WaitTimer(sys_clk_freq)
        self.fsm = fsm = FSM(reset_state="START")
        fsm.act("START",
            If(self.acquire_enable & engine.done & ~engine.timeout,
                engine.start.eq(1),
                NextValue(timed_out, 0),
                NextState("BUSY")
            )
        )
        fsm.act("BUSY",
            If(engine.timeout, NextValue(timed_out, 1)),
            If(~engine.done, NextState("COMPLETE"))
        )
        fsm.act("COMPLETE",
            If(engine.timeout, NextValue(timed_out, 1)),
            If(engine.done,
                If(~timed_out & ~engine.timeout &
                   (engine.ip_address != 0) &
                   (engine.ip_address[24:32] != 127) &
                   (engine.ip_address[24:32] != 0) &
                   (engine.ip_address[28:32] < 14) &
                   (engine.lease_time != 0),
                    NextValue(address, engine.ip_address),
                    NextValue(valid, 1),
                    NextValue(remaining, engine.lease_time),
                    NextValue(ticks, 0),
                    NextState("LEASED")
                ).Else(NextState("RETRY"))
            )
        )
        fsm.act("RETRY",
            retry.wait.eq(1),
            If(retry.done, NextState("START"))
        )
        fsm.act("LEASED",
            If(ticks == sys_clk_freq - 1,
                NextValue(ticks, 0),
                If(remaining == 1,
                    NextValue(remaining, 0),
                    NextValue(valid, 0),
                    NextValue(address, 0),
                    NextState("START")
                ).Else(NextValue(remaining, remaining - 1))
            ).Else(NextValue(ticks, ticks + 1))
        )


class DHCPAddress(LiteXModule):
    """Bind the lease controller to LiteEth's existing 32-bit UDP port."""
    def __init__(self, udp, management_mac, sys_clk_freq):
        self.engine = LiteEthDHCP(udp.crossbar.get_port(68, dw=32), sys_clk_freq,
                                   strict_reply=True)
        self.comb += self.engine.mac_address.eq(management_mac)
        self.lease = DHCPLease(self.engine, sys_clk_freq)
        self.address_valid = self.lease.address_valid
        self.ip_address = self.lease.ip_address
