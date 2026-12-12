#!/usr/bin/env python3
"""Retired service and storage cutover entry point."""
import sys

if __name__ == "__main__":
    sys.exit(
        "The legacy service cutover is retired. See host/compose.consolidated-*.yaml "
        "and docs/GETTING_STARTED.md. For recorded rollback, use the reviewed revision "
        "identified by the existing recovery journal."
    )
