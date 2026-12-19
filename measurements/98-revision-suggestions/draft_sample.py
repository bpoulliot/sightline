"""Item 98: draft revision suggestions for the sample review on a real model host; count the check.

Reads ``examples/sample-report/review.json`` (the synthetic sample course's committed review) and,
for each chosen criterion, builds the brief a saved rating would queue
(:func:`sightline.suggest.brief.build_brief`) with the given rating and a fixed comment, and drafts
it exactly as the suggestion queue does (:func:`sightline.suggest.draft.draft_suggestions`). Prints
what the check made of each draft (drafted, refused and why, unreadable) and the call times; with
``--drafts`` it also writes every draft and its refusals to a JSON file (the course is synthetic,
so a draft holds no real course text).

No Canvas, nothing written to the data directory: every call goes to the host, one at a time. The
model host is an argument, never a committed value.

    uv run python measurements/98-revision-suggestions/draft_sample.py \
        --endpoint http://model-host.example.lan:11434 --model MODEL \
        [--codes "ENIN 7" ...] [--rating minor] [--drafts out.json]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import time
from collections import Counter
from pathlib import Path

from sightline.llm.client import OllamaClient
from sightline.report import parse_review
from sightline.report.model import rating_word
from sightline.rubric.states import Rating
from sightline.suggest.brief import build_brief
from sightline.suggest.draft import draft_suggestions
from sightline.summary import rating_words

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "examples" / "sample-report" / "review.json"
#: The comment every brief carries: a reviewer's short note, the same for every criterion.
NOTE = "Learners need clearer directions here."


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--codes", nargs="+", required=True, help="the criteria to draft")
    parser.add_argument("--rating", default="minor", choices=[r.value for r in Rating])
    parser.add_argument("--drafts", type=Path, default=None)
    args = parser.parse_args()

    loaded = parse_review(SAMPLE.read_text(encoding="utf-8"))
    words = rating_words(loaded.projection.rating_scale or loaded.pack.rating_scale)
    rating = Rating(args.rating)
    outcomes: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    counts: Counter[int] = Counter()
    seconds: list[float] = []
    records = []
    async with OllamaClient(args.endpoint, concurrency=1) as client:
        card = await client.card(args.model)
        for code in args.codes:
            row = loaded.projection.row(code)
            if row is None:
                raise SystemExit(f"the sample review has no criterion {code}")
            brief = build_brief(
                row,
                loaded.projection.rows,
                report=loaded.report,
                extractions=loaded.extractions,
                rating=rating,
                rating_word=rating_word(loaded, rating),
                note=NOTE,
                summary=None,
            )
            started = time.monotonic()
            drafted = await draft_suggestions(brief, client=client, card=card, words=words)
            elapsed = time.monotonic() - started
            seconds.append(elapsed)
            outcomes[drafted.outcome.value] += 1
            counts[len(drafted.suggestions)] += 1
            for note in drafted.refusals:
                reasons[note.reason.value] += 1
            print(
                f"{code}: {drafted.outcome.value}, {len(drafted.suggestions)} suggestions, "
                f"{elapsed:.1f} s",
                flush=True,
            )
            records.append(
                {
                    "code": code,
                    "rating": rating.value,
                    "outcome": drafted.outcome.value,
                    "seconds": round(elapsed, 1),
                    "suggestions": [
                        {"text": item.text, "places": list(item.places)}
                        for item in drafted.suggestions
                    ],
                    "refusals": [note.to_dict() for note in drafted.refusals],
                    "detail": drafted.detail,
                }
            )
    print(f"model {args.model}; {len(args.codes)} criteria at {rating.value}")
    print("outcomes:", dict(outcomes))
    print("suggestions per draft:", dict(sorted(counts.items())))
    print("refusal reasons:", dict(reasons))
    if seconds:
        print(f"seconds per call: median {statistics.median(seconds):.1f}, max {max(seconds):.1f}")
    if args.drafts is not None:
        args.drafts.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
