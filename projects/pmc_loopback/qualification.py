# SPDX-License-Identifier: GPL-3.0-or-later
"""Non-deployable L2 loopback qualification consumer of the PMC."""
from pathlib import Path
from projects.pmc.qualification import main

def connect_loopback(top):
    """Keep both application frame paths live for routed qualification."""
    top.comb += top.pmc.app_rx.connect(top.pmc.app_tx)

if __name__ == "__main__":
    raise SystemExit(main(Path("projects/pmc_loopback/project.toml"),
                          application_hook=connect_loopback))
