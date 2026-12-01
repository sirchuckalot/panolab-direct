# SPDX-License-Identifier: GPL-3.0-or-later
"""Common PMC v1 register contract, independent of the application SoC."""
from migen import If, Signal
from litex.gen import LiteXModule
from litex.soc.interconnect import csr_bus, wishbone
from litex.soc.interconnect.csr import CSR, CSRStatus

# Byte addresses on the isolated Etherbone management bus.
CSR_BASE = 0x00000000
CSR_PAGE_BYTES = 0x800
INTERFACE_VERSION = 0x00010000
ETHERBONE_PORT = 1234


def _uint(value, bits, name):
    if type(value) is not int or not 0 <= value < (1 << bits):
        raise ValueError(f"{name} must be an unsigned {bits}-bit integer")
    return value


def validate_mac(value):
    _uint(value, 48, "MAC")
    if value == 0 or value & (1 << 40):
        raise ValueError("MAC must be a nonzero unicast address")
    return value


class PMCRegisters(LiteXModule):
    """Private, fixed-address CSR bank; board owns the slot allowlist.

    The single command is a full-word write of a qualified logical slot.
    Writing the current slot reloads it; writing zero selects recovery.
    No raw address or primitive command is visible.
    """
    def __init__(self, management_mac, board_id, image_id, image_slot,
                 qualified_slots):
        validate_mac(management_mac)
        _uint(board_id, 32, "board_id")
        _uint(image_id, 32, "image_id")
        _uint(image_slot, 32, "image_slot")
        slots = tuple(qualified_slots)
        for slot in slots:
            _uint(slot, 32, "qualified_slot")
        if len(slots) != len(set(slots)) or 0 not in slots or image_slot not in slots:
            raise ValueError("unique qualified slots must include recovery and running image")

        registers = []
        for name, width, value in (
            ("interface_version", 32, INTERFACE_VERSION),
            ("management_mac", 48, management_mac),
            ("board_id", 32, board_id),
            ("image_id", 32, image_id),
            ("image_slot", 32, image_slot),
        ):
            csr = CSRStatus(width, name=name)
            self.comb += csr.status.eq(value)
            registers.append(csr)

        command = CSR(32, name="reconfigure")
        registers.append(command)
        self.registers = registers
        self.request = Signal()
        self.request_slot = Signal(32)
        self.ready = Signal()  # Board asserts only when able to accept a request.
        allowed = Signal()
        from functools import reduce
        from operator import or_
        self.comb += [
            allowed.eq(reduce(or_, (command.wr_data == slot for slot in slots))),
            command.rd_data.eq(0),
            self.request_slot.eq(command.wr_data),
            self.request.eq(command.wr_stb & allowed & self.ready),
        ]

        self.bus = bus = wishbone.Interface(data_width=32, adr_width=30)
        internal = wishbone.Interface.like(bus)
        csr_if = csr_bus.Interface(data_width=32, address_width=14)
        self.bridge = wishbone.Wishbone2CSR(internal, csr_if)
        self.bank = csr_bus.CSRBank(registers, address=0, bus=csr_if,
                                    paging=CSR_PAGE_BYTES, ordering="big")
        # Full-width address and byte-select checks prevent command aliasing.
        # Etherbone master completes on ACK, not ERR: denied cycles ACK with
        # all-ones data and never reach the bank.
        words = sum((r.size + 31)//32 for r in registers)
        selected = Signal()
        self.comb += [
            selected.eq((bus.adr >= CSR_BASE//4) &
                        (bus.adr < CSR_BASE//4 + words) & (bus.sel == 0xf)),
            bus.connect(internal, omit={"cyc", "stb", "ack", "err", "dat_r"}),
            internal.cyc.eq(bus.cyc & selected),
            internal.stb.eq(bus.stb & selected),
            If(selected,
                bus.ack.eq(internal.ack),
                bus.dat_r.eq(internal.dat_r),
            ).Else(
                bus.ack.eq(bus.cyc & bus.stb),
                bus.dat_r.eq(0xffffffff),
            ),
        ]

    def csr_csv(self):
        """Export with the existing LiteX format, not a separate hand map."""
        from litex.soc.integration.soc import SoCCSRRegion
        from litex.soc.integration.export import get_csr_csv
        return get_csr_csv(csr_regions={"pmc": SoCCSRRegion(
            CSR_BASE, 32, self.registers)}, constants={
                "CONFIG_CSR_ALIGNMENT": 32,
                "CONFIG_CSR_DATA_WIDTH": 32,
                "CONFIG_BUS_ADDRESS_WIDTH": 32,
            })
