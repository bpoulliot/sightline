"""Item 97: draft the sample review's evidence summaries on a real model host and count the check.

Reads ``examples/sample-report/review.json`` (the synthetic sample course's committed review),
builds each criterion's evidence digest, and drafts its summary with the given model exactly as the
summarize stage does (:func:`sightline.summary.draft_summaries`), then counts what the check made of
each draft: shown, refused (and why), unreadable, or nothing to summarise. Prints counts, refusal
reasons and call times; with ``--drafts`` it also writes every draft and its refusals to a JSON file
(the course is synthetic, so a draft holds no real course text).

No Canvas, nothing written to the data directory, no answer store: every call goes to the host.
Concurrency is one call at a time. The model host is an argument, never a committed value.

    uv run python measurements/97-evidence-summary/draft_sample.py \
        --endpoint http://model-host.example.lan:11434 --model MODEL [--limit N] [--drafts out.json]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from collections import Counter
from pathlib import Path

from sightline.acquire.bundle import load_bundle
from sightline.llm.client import OllamaClient
from sightline.report import parse_review
from sightline.summary import build_digest, draft_summary, rating_words

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "examples" / "sample-report" / "review.json"
BUNDLE = REPO / "examples" / "sample-course"


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--limit", type=int, default=0, help="rows with evidence to draft; 0 = all")
    parser.add_argument("--drafts", type=Path, default=None)
    parser.add_argument("--codes", nargs="*", default=(), help="only these criteria")
    args = parser.parse_args()

    loaded = parse_review(SAMPLE.read_text(encoding="utf-8"))
    words = rating_words(loaded.projection.rating_scale or loaded.pack.rating_scale)
    titles = tuple(artifact.title for artifact in load_bundle(BUNDLE).artifacts())
    rows = []
    for row in loaded.projection.rows:
        digest = build_digest(
            row, report=loaded.report, extraction=loaded.extractions.get(row.code)
        )
        if digest.has_evidence:
            rows.append((row, digest))
    print(f"{len(loaded.projection.rows)} rows; {len(rows)} with something to summarise")
    if args.codes:
        rows = [(row, digest) for row, digest in rows if row.code in set(args.codes)]
    if args.limit:
        rows = rows[: args.limit]

    states: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    latencies: list[float] = []
    records = []
    async with OllamaClient(args.endpoint) as client:
        card = await client.card(args.model)
        for row, digest in rows:
            started = time.perf_counter()
            summary = await draft_summary(
                row, digest, client=client, card=card, words=words, course_titles=titles
            )
            latencies.append(time.perf_counter() - started)
            states[summary.state.value] += 1
            for note in summary.refusals:
                reasons[note.reason.value] += 1
            print(
                f"{row.code}: {summary.state.value} "
                f"{sorted({n.reason.value for n in summary.refusals})} {latencies[-1]:.1f}s",
                flush=True,
            )
            records.append(summary.to_dict())

    print("states:", dict(sorted(states.items())))
    print("refusal reasons (every note, a draft may carry several):", dict(sorted(reasons.items())))
    if latencies:
        print(
            f"calls: {len(latencies)}; median {statistics.median(latencies):.1f}s; "
            f"min {min(latencies):.1f}s; max {max(latencies):.1f}s"
        )
    if args.drafts is not None:
        args.drafts.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
