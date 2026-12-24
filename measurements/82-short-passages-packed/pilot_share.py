"""How much of a shipped RSI pass its short passages take (item 82). No model is called.

Run as ``packed.py`` is, no network, the app's data volume read-only:

    docker run --rm --network none ... python /h/pilot_share.py <run id>

Reads the call records the batch run's reviews keep and joins each call to its passage's word count
in the cached course, by artifact id and passage label. Shipped as they ran: scopes, stops and
answer sharing applied. ``timed`` leaves out answers shared or reused, which cost no host time.
Packing can save at most the short calls' time, whatever ``k`` is. ``short_silent`` is the short
calls that returned no quote. A call that joins to no passage, or to passages of different lengths,
is counted ``unjoined``. Self-test: the parts must add up to the whole, and a word limit above the
longest passage must make every joined call short. Counts only.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

from packed import SHORT, counts_only, read_course

from sightline.config import get_settings
from sightline.promptset.pilot import course_files


def words_of(file: str) -> dict[tuple[str, str], set[int]]:
    found = defaultdict(set)
    for passages in read_course(file).values():
        for p in passages:
            found[(p.artifact.id, p.label)].add((p.words, p.artifact.kind.value))
    return dict(found)


def tally(reviews: list[list[dict]], courses: list[dict], limit: int) -> dict:
    total: Counter = Counter()
    kinds: dict[str, Counter] = defaultdict(Counter)
    for calls in reviews:
        keys = [(c["artifact_id"], c["passage"]) for c in calls]
        # The review's course is the cached one holding most of its passages.
        course = max(courses, key=lambda held: sum(key in held for key in keys))
        for call, key in zip(calls, keys, strict=True):
            if call["latency_ms"] is None:
                total["shared_or_reused"] += 1
                continue
            total["timed"] += 1
            total["timed_ms"] += round(call["latency_ms"])
            held = course.get(key, set())
            if len(held) != 1:
                total["unjoined"] += 1
                total["unjoined_ms"] += round(call["latency_ms"])
                continue
            [(words, kind)] = held
            size = "short" if words <= limit else "long"
            total[size] += 1
            total[f"{size}_ms"] += round(call["latency_ms"])
            if size == "short":
                total["short_silent"] += not call["returned"]
                kinds[kind]["calls"] += 1
                kinds[kind]["ms"] += round(call["latency_ms"])
    for unit in ("", "_ms"):
        if total[f"timed{unit}"] != sum(total[f"{p}{unit}"] for p in ("short", "long", "unjoined")):
            raise SystemExit("self-test: the parts do not add up to the whole")
    return {"total": dict(total), "short_by_kind": {k: dict(v) for k, v in sorted(kinds.items())}}


def main() -> None:
    paths = get_settings().paths
    files = sorted(paths.resolve("runs", sys.argv[1]).glob("**/review.json"))
    reviews = []
    for file in files:
        rows = json.loads(file.read_text(encoding="utf-8"))["extraction"]["rows"]
        reviews.append([call for row in rows for call in (row["result"] or {}).get("calls", ())])
    with ProcessPoolExecutor(max_workers=3) as pool:
        courses = list(pool.map(words_of, course_files(paths)))
    if tally(reviews, courses, 10**6)["total"].get("long"):
        raise SystemExit("self-test: a passage is longer than any limit")
    report = {"reviews": len(reviews), "short_words": SHORT} | tally(reviews, courses, SHORT)
    counts_only(report)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
