# SPDX-License-Identifier: GPL-3.0-or-later
"""Two-pass USB procedure assembler. One instruction per line."""
from pathlib import Path

BRANCH = "jump matched retry failed more empty".split()
# Opcode 2 onwards. Limits are inclusive, most significant operand first.
OPS = {
    "call": (2047,), "ret": (), "claim": (), "kind": (2,),
    "byte": (7, 255), "setup": (), "in": (), "status": (),
    "out": (), "publish": (), "reject": (), "yield": (), "put": (7, 255),
}
ILLEGAL = 30 << 13


def assemble(source, *, adapter_services=False):
    labels, lines = {}, []
    for raw in source.splitlines():
        line = raw.partition("#")[0].strip()
        if line.endswith(":"):
            name = line[:-1]
            if not name.isidentifier() or name in labels or len(lines) >= 2048:
                raise ValueError(line)
            labels[name] = len(lines)
        elif line:
            lines.append(line)
    if not 0 < len(lines) <= 2048:
        raise ValueError("invalid program size")
    words, listing = [], []
    for pc, line in enumerate(lines):
        op, *args = line.split()
        if op in BRANCH or op == "call":
            if len(args) != 1 or args[0] not in labels or labels[args[0]] >= len(lines):
                raise ValueError(line)
            prefix = 2 << 13 if op == "call" else BRANCH.index(op) << 11
            word = prefix | labels[args[0]]
        elif op == "escape" and adapter_services:
            if len(args) != 2:
                raise ValueError(line)
            service, argument = (int(a, 0) for a in args)
            if not 0 <= service < 32 or not 0 <= argument < 256:
                raise ValueError(line)
            word = (31 << 13) | (service << 8) | argument
        else:
            if op not in OPS or len(args) != len(OPS[op]):
                raise ValueError(line)
            word = (list(OPS).index(op) + 2) << 13
            for arg, limit in zip(args, OPS[op]):
                value = int(arg, 0)
                if not 0 <= value <= limit:
                    raise ValueError(line)
                word |= value << (8 if limit == 7 else 0)
        words.append(word)
        listing.append(f"{pc:03x} {word:05x}  {line}")
    pad = 2048 - len(words)
    listing.append(f"instructions={len(words)} extensions=0 literals=0 tables=0 padding={pad} x {ILLEGAL:05x}")
    return words + [ILLEGAL] * pad, "\n".join(listing)


def image(profile):
    if profile not in ("native", "bridge"):
        raise ValueError(profile)
    root = Path(__file__).parent
    return assemble((root / (profile + ".usb")).read_text() + "\n" +
                    (root / "common.usb").read_text())
