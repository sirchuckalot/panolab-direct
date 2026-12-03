"""CPU-independent DHCP address ownership for PMC v1.0.

Uses the pinned LiteEth engine; no DHCP packet processing is duplicated.
A lease is relinquished at expiry before a new acquisition.
The management datapath must gate non-DHCP traffic with address_valid.
"""
from migen import FSM, If, NextState, NextValue, Signal, ResetInserter, Mux
from litex.gen import LiteXModule
from litex.gen.genlib.misc import WaitTimer
from liteeth.core.dhcp import (LiteEthDHCPTX, LiteEthDHCPRX, DHCP_TX_DISCOVER,
    DHCP_TX_REQUEST, DHCP_RX_OFFER, DHCP_RX_ACK)
from liteeth.core.udp import LiteEthUDPUserPort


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


class DHCPExchange(LiteXModule):
    """Native DHCP encoders/decoders with bounded PMC transaction ownership.

    The upstream combined engine accepts mismatched ACKs and loses its
    XID sequence on timeout. Keep the small transaction controller here,
    not an alternate packet parser or modified upstream source.
    """
    def __init__(self, port, sys_clk_freq):
        self.start = Signal()
        self.done = Signal()
        self.timeout = Signal()
        self.flush = Signal()
        self.mac_address = Signal(48)
        self.ip_address = Signal(32)
        self.lease_time = Signal(32)

        # BOOTP siaddr describes the next bootstrap server, not DHCP
        # server identifier (option 54). Present zero to the native
        # decoder at that field so a nonzero decoded server identifier
        # can only originate in option 54. Reject non-BOOTREPLY first
        # words and drain the packet without delivering any prefix.
        view = LiteEthUDPUserPort(32)
        source = port.source
        sink = view.source
        word = Signal(max=513)
        dropping = Signal()
        reject = Signal()
        self.comb += [
            reject.eq(dropping | self.flush | self.timeout |
                ((word == 0) & ((source.data[:24] != 0x060102) |
                                (source.be != 15) | (source.error != 0) |
                                source.last))),
            source.connect(sink, omit={"data", "valid", "ready"}),
            sink.data.eq(Mux(word == 5, 0, source.data)),
            sink.valid.eq(source.valid & ~reject),
            source.ready.eq(reject | sink.ready),
        ]
        self.sync += If(self.flush, word.eq(0), dropping.eq(0)).Else(
            If(self.timeout & (word != 0), dropping.eq(1)),
            If(source.valid & source.ready,
                If(source.last, word.eq(0), dropping.eq(0)).Else(
                    If(word < 512, word.eq(word+1)),
                    dropping.eq(reject)
                )
            )
        )

        xid = Signal(32)
        offered = Signal(32)
        server = Signal(32)
        self.tx = tx = ResetInserter()(LiteEthDHCPTX(port))
        self.rx = rx = ResetInserter()(LiteEthDHCPRX(view))
        self.timer = timer = WaitTimer(sys_clk_freq)
        self.comb += [
            timer.wait.eq(~self.done & ~self.flush),
            self.timeout.eq(timer.done),
            tx.reset.eq(self.timeout | self.flush),
            rx.reset.eq(self.timeout | self.flush),
            tx.mac_address.eq(self.mac_address), rx.mac_address.eq(self.mac_address),
            tx.transaction_id.eq(xid), rx.transaction_id.eq(xid),
            rx.ack.eq(1),
        ]
        # Persistent acquisition counter is outside the timeout-reset FSM.
        self.sync += If(self.start & self.done & ~self.timeout & ~self.flush,
                        xid.eq(xid+1))
        self.fsm = fsm = ResetInserter()(FSM(reset_state="IDLE"))
        self.comb += fsm.reset.eq(self.timeout | self.flush)
        fsm.act("IDLE", self.done.eq(1),
            If(self.start & ~self.timeout & ~self.flush, NextState("DISCOVER")))
        fsm.act("DISCOVER", tx.start.eq(1), tx.type.eq(DHCP_TX_DISCOVER),
            If(tx.done, NextState("OFFER")))
        fsm.act("OFFER",
            If(rx.present & ~rx.error & (rx.type == DHCP_RX_OFFER) &
                (rx.server_ip_address != 0) & (rx.offered_ip_address != 0),
                NextValue(offered, rx.offered_ip_address),
                NextValue(server, rx.server_ip_address),
                NextState("REQUEST")))
        fsm.act("REQUEST", tx.start.eq(1), tx.type.eq(DHCP_TX_REQUEST),
            tx.offered_ip_address.eq(offered), tx.server_ip_address.eq(server),
            If(tx.done, NextState("ACK")))
        fsm.act("ACK",
            If(rx.present & ~rx.error & (rx.type == DHCP_RX_ACK) &
                (rx.server_ip_address == server) &
                (rx.offered_ip_address == offered) & (rx.lease_time != 0),
                NextValue(self.ip_address, offered),
                NextValue(self.lease_time, rx.lease_time),
                NextState("IDLE")))


class DHCPAddress(LiteXModule):
    """Bind the lease controller to the native 32-bit UDP port."""
    def __init__(self, udp, management_mac, sys_clk_freq):
        self.engine = DHCPExchange(udp.crossbar.get_port(68, dw=32), sys_clk_freq)
        self.comb += self.engine.mac_address.eq(management_mac)
        self.lease = DHCPLease(self.engine, sys_clk_freq)
        self.address_valid = self.lease.address_valid
        self.ip_address = self.lease.ip_address
