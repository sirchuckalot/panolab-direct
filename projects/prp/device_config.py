# SPDX-License-Identifier: GPL-3.0-or-later
"""PRP build-time MAC allocation, independent of hardware access.

Inputs are unsigned 48-bit integers. This function does not discover or
authenticate a device or certify that the laboratory network is conflict-free.
The caller must reconcile factory identity and verify the isolated LAN before
using the resulting configuration for a physical image.
"""

def _unicast(value):
    if type(value) is not int or not 0 < value < (1 << 48) or value & (1 << 40):
        raise ValueError("expected nonzero unicast 48-bit MAC")
    return value


def allocate_macs(factory, *, app_a_override=None, app_b_override=None):
    """Return (management, application A, application B), preserving factory.

    Overrides are explicit build inputs for resolving local address conflicts.
    The caller must establish and record the conflict; no automatic override.
    """
    base = _unicast(factory)
    defaults = (base, _unicast(base + 1), _unicast(base + 2))
    result = (base,
              defaults[1] if app_a_override is None else _unicast(app_a_override),
              defaults[2] if app_b_override is None else _unicast(app_b_override))
    if len(set(result)) != 3:
        raise ValueError("duplicate PRP MAC allocation")
    return result


def check_conflicts(allocation, other_macs):
    """Reject conflict with explicitly supplied other-device LAN identities.

    Absence of a conflict in the supplied inventory is not proof of a complete
    live inventory. The selected device's own factory MAC is excluded by the
    caller only after identity reconciliation.
    """
    if set(allocation).intersection(_unicast(mac) for mac in other_macs):
        raise ValueError("PRP MAC allocation conflicts with another device")
