#!/usr/bin/env python3
"""Fail when two roadmap items share a number (roadmap item 53, ``~/docker`` I295).

``docs/ROADMAP.md`` is the only number registry: a session files a new item under the next free
number it reads from ``main``. Two sessions that read the same ``main`` file the same number, and
nothing else notices. CI runs this in both lanes, docs-only included, because a docs-only pull
request is exactly where a new number arrives.

THE REGISTRY IS THE ``## Status`` TABLE. Each item is one row, and its first cell is the number:
two digits and an optional lower-case sub-letter (``12a``, ``12b``). ``12a`` and ``12b`` are two
items; ``12a`` twice is a duplicate. The notes further down repeat numbers on purpose (one item
can carry a FILED note and a DONE note), so they are not read. There is no archive file.

A file with no item rows in its ``## Status`` table is refused rather than passed: a check that
finds nothing to compare would pass for ever after the table's format changed under it.

Standard library only and Python 3.11-safe: the docs lane runs it on the runner's ``python3``,
before any install.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path

#: Duplicates on ``main`` when this check landed, allowed by number with the reason. None existed,
#: so this is empty; an entry here is never a substitute for filing the collision.
ALLOWED_DUPLICATES: dict[str, str] = {}

STATUS_HEADING = "## Status"
_ROW = re.compile(r"^\|\s*([0-9]+[a-z]?)\s*\|")


def item_rows(text: str) -> list[tuple[int, str]]:
    """``(line number, item number)`` for every row of the ``## Status`` table."""
    rows: list[tuple[int, str]] = []
    inside = False
    for lineno, line in enumerate(text.splitlines(), start=1):
        if line.startswith("## "):
            inside = line.rstrip() == STATUS_HEADING
            continue
        if inside:
            match = _ROW.match(line)
            if match:
                rows.append((lineno, match.group(1)))
    return rows


def problems(text: str) -> list[str]:
    """Every reason the file fails the check, or an empty list."""
    rows = item_rows(text)
    if not rows:
        return [f"no item rows found under {STATUS_HEADING!r}: has the table's format changed?"]
    lines: dict[str, list[int]] = {}
    for lineno, number in rows:
        lines.setdefault(number, []).append(lineno)
    found = []
    for number, at in sorted(lines.items()):
        if len(at) > 1 and number not in ALLOWED_DUPLICATES:
            where = ", ".join(str(n) for n in at)
            found.append(f"item {number} is used by {len(at)} rows (lines {where})")
    return found


def main(argv: Sequence[str]) -> int:
    path = Path(argv[0]) if argv else Path("docs/ROADMAP.md")
    text = path.read_text(encoding="utf-8")
    found = problems(text)
    for problem in found:
        print(f"{path}: {problem}", file=sys.stderr)
    if found:
        return 1
    print(f"{path}: {len(item_rows(text))} item rows, no number used twice")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
