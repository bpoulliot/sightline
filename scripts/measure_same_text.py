"""Roadmap item 81: the model calls asking each passage text once per routed row saves, per course.

Read-only and counts only. Run inside the app container, against the data root it mounts, so the
course documents never leave it::

    docker exec -i sightline python - < scripts/measure_same_text.py

For every cached course document under ``cache/courses/`` it reports, by ordinal (never a course
id, title or URL): the passages one routed row reads, how many of them repeat an earlier passage's
text exactly (the passages item 81 does not ask again), the routed rows of the RSI pack, and the
calls saved per extract pass (repeats x routed rows). The passages are the runner's own
(``Corpus.passages`` over a ``RowExtractor``); the rows are the pipeline's own routing
(``run_detectors`` -> ``project`` -> ``manifest``).

A self-test runs first and refuses to report if the counting is wrong in either direction: a list
with repeats must count them, and a list without any must count none.
"""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from sightline.detect import run_detectors
from sightline.extract.base import Corpus
from sightline.extract.runner import RowExtractor
from sightline.model import CourseDocument
from sightline.rubric import project, shipped_packs
from sightline.rubric.routing import manifest

PACK = "uccs-oscqr-rsi"


def repeats(texts: Sequence[str]) -> int:
    """Passages whose text is identical (exactly) to an earlier one: the ones not asked again."""
    seen: set[str] = set()
    count = 0
    for text in texts:
        if text in seen:
            count += 1
        seen.add(text)
    return count


def self_test() -> None:
    assert repeats(["a", "b", "a", "a", "c"]) == 2, "missed a repeat"
    assert repeats(["a", "b", "c"]) == 0, "counted a repeat where there is none"
    assert repeats(["a", "a "]) == 0, "normalized text it must compare exactly"


def main() -> int:
    self_test()
    root = Path(os.environ.get("SIGHTLINE_DATA_DIR", "/data")) / "cache" / "courses"
    files = sorted(root.glob("*/*.json"))
    pack = shipped_packs()[PACK]
    totals = [0, 0, 0, 0]
    print("course  passages  repeats  routed_rows  calls_before  calls_saved")
    for ordinal, path in enumerate(files, start=1):
        document = CourseDocument.from_dict(json.loads(path.read_text(encoding="utf-8")))
        requests = manifest(project(pack, run_detectors(document)).rows).requests
        if not requests:
            print(f"{ordinal:>6}  no routed rows")
            continue
        texts = [p.text for p in Corpus(document, RowExtractor(requests[0])).passages()]
        n, r, rows = len(texts), repeats(texts), len(requests)
        print(f"{ordinal:>6}  {n:>8}  {r:>7}  {rows:>11}  {n * rows:>12}  {r * rows:>11}")
        for i, value in enumerate((n, r, n * rows, r * rows)):
            totals[i] += value
    n, r, before, saved = totals
    print(f"{'all':>6}  {n:>8}  {r:>7}  {'':>11}  {before:>12}  {saved:>11}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
