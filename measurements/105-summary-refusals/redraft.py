"""Item 105 (b): draft the frozen summary evidence with the old prompt and the new, on a model host.

Extends item 97's ``measurements/97-evidence-summary/draft_sample.py``: the same evidence (the
committed synthetic sample review, ``examples/sample-report/review.json``, every criterion with
something located or counted), the same call (the summarize stage's model parameters, thinking
pinned by capability, constrained to the summary schema, no answer store, one call at a time), but
each criterion is drafted with **two prompts**:

* **old**: item 97's prompt exactly as it stood before item 105 (the system prompt and the digest's
  presentation, frozen below; a self-test proves the copy against hashes taken on origin/main
  before the change, so nothing here can drift into measuring the wrong prompt);
* **new**: the installed prompt (:data:`sightline.summary.draft.SYSTEM_PROMPT` and
  :func:`sightline.summary.draft.user_turn`), which names places by title and keeps the ids apart.

The old prompt is drafted **twice** (``--old-runs``, default 2), so a difference between old and new
is read beside the old prompt's disagreement with itself: the host is not deterministic at
temperature 0 (SPEC §06, *The frozen prompt test sets*). Every draft of every prompt is judged by
the **same, installed check**, so the comparison isolates the prompt.

It reports, per run: drafts, refused, refused for ``id_in_text`` (the cause item 105 fixes in the
prompt), and refusal notes per code; and per criterion each run's state and ``id_in_text`` count.
The course is synthetic, so ``--drafts`` may also write every draft to a JSON file.

**Not run by item 105's session**: the model host's one slot was taken by the RSI batch. It is the
operator's to run when the host is quiet. ``--self-test`` checks the frozen prompt and the counting
without a host::

    uv run python measurements/105-summary-refusals/redraft.py --self-test
    uv run python measurements/105-summary-refusals/redraft.py \\
        --endpoint http://model-host.example.lan:11434 --model MODEL [--codes ...] [--limit N] \\
        [--old-runs 2] [--new-runs 1] [--json out.json] [--drafts drafts.json]
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import statistics
import time
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from sightline.acquire.bundle import load_bundle
from sightline.extract.runner import thinking_for
from sightline.report import parse_review
from sightline.summary import build_digest, check_draft, parse_draft, rating_words
from sightline.summary.check import MAX_SENTENCES, MIN_SENTENCES, SUMMARY_SCHEMA, Refusal
from sightline.summary.digest import PLACE, EvidenceDigest
from sightline.summary.draft import OPERATION, SYSTEM_PROMPT, user_turn

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "examples" / "sample-report" / "review.json"
BUNDLE = REPO / "examples" / "sample-course"

# -- item 97's prompt, frozen --------------------------------------------------------------------

#: Item 97's system prompt, verbatim from origin/main before item 105.
OLD_SYSTEM_PROMPT = f"""\
You draft a short summary of the evidence located for one criterion of a course review rubric. An \
instructional designer reads it and checks every claim against the course, so it must be exact.

Use only the evidence given. It is everything that was located or counted for this criterion.

Write {MIN_SENTENCES} to {MAX_SENTENCES} plain sentences. Each sentence states what was located \
or counted, and where. Give each sentence the ids of the evidence it comes from in "sources": P \
ids for Canvas items, C ids for computed checks. Every sentence needs at least one id. Do not \
write the ids in the sentence itself.

State counts exactly as they are given, in digits. Name a Canvas item only if it is listed under \
Places. To quote the course, copy its words exactly from a quoted passage and put them in double \
quotation marks; never shorten a quote with an ellipsis.

Do not rate, grade or judge the course or the criterion, and do not say whether the criterion is \
met. Do not praise or criticise anything, do not recommend changes, and do not say how sure you \
are. Do not mention anything that is not in the evidence.

Answer with JSON only, in this shape:
{{"sentences": [{{"text": "One sentence.", "sources": ["P1"]}}]}}
"""

#: SHA-256 of :data:`OLD_SYSTEM_PROMPT`, and of the sample's 55 old user turns (each followed by
#: ``\\x1e``, in the review's row order), both taken on origin/main at 9bfe2fa before item 105.
OLD_SYSTEM_SHA = "a030ef63757a00ab8b3ed3bf7890ed13f2718ddca5fa8154517db22f5a716745"
OLD_TURNS_SHA = "0f010b8080823cec5a0e6991c269eda10669b54f656484b07e24e9638d5f9290"
OLD_TURNS = 55


def _old_shown(quote: str) -> str:
    text = " ".join(quote.split())
    if len(text) <= 320:
        return text
    return f"{text[:320].rsplit(' ', 1)[0]} [cut]"


def _old_check_text(line: Any) -> str:
    count = line.count
    head = f"{line.id}. {line.title} ({count.detector}): "
    if count.state.value != "examined":
        return head + "examined nothing in this review."
    text = (
        head
        + f"examined {count.examined} Canvas items; recorded {count.observations} "
        + ("observation" if count.observations == 1 else "observations")
    )
    if count.observations:
        text += f" across {count.items} Canvas " + ("item" if count.items == 1 else "items")
        text += ". Most: " + ", ".join(
            f"{place} ({entry.count})" for place, entry in zip(line.top, count.top, strict=True)
        )
    if count.undetermined:
        text += f"; {count.undetermined} could not be read"
    if count.located:
        text += f"; located {count.located} as stated"
    return text + "."


def old_user_turn(digest: EvidenceDigest) -> str:
    """Item 97's ``EvidenceDigest.prompt()``, verbatim, over the digest's fields."""
    out = [f"Criterion {digest.code}: {digest.criterion}", ""]
    if digest.checks:
        out.append("Computed by checks (every count is exact):")
        for line in digest.checks:
            out.append(_old_check_text(line))
        out.append("")
    if digest.located:
        out.append("Located as stated in the course by a check:")
        for item in digest.located:
            out.append(f'- "{_old_shown(item.quote)}" in {item.place_id}')
        out.append("")
    if digest.examined is not None:
        out.append(
            f"Read by the row pass: {digest.passages} passages in {digest.examined} Canvas "
            f"items. It verified {digest.quotes_total} quotes, which are {digest.groups_total} "
            f"distinct passages in {digest.places_total} places across {digest.items_total} "
            "Canvas items."
        )
        if digest.groups:
            out.append("The most repeated, quoted exactly:")
            for group in digest.groups:
                more = group.places - len(group.place_ids)
                where = ", ".join(group.place_ids)
                if more:
                    where += f" and {more} more"
                noun = "place" if group.places == 1 else "places"
                out.append(f'- "{_old_shown(group.quote)}" in {group.places} {noun}: {where}')
        out.append("")
    places = [source for source in digest.sources if source.kind == PLACE]
    if places:
        out.append("Places (Canvas items):")
        for source in places:
            kind = source.location.artifact_kind.value if source.location else "item"
            out.append(f"{source.id}. {source.title} ({kind})")
    return "\n".join(out).rstrip() + "\n"


PROMPTS: dict[str, tuple[str, Callable[[EvidenceDigest], str]]] = {
    "old": (OLD_SYSTEM_PROMPT, old_user_turn),
    "new": (SYSTEM_PROMPT, user_turn),
}


# -- the sample ----------------------------------------------------------------------------------


def sample_rows() -> tuple[Any, list[tuple[Any, EvidenceDigest]]]:
    loaded = parse_review(SAMPLE.read_text(encoding="utf-8"))
    rows = []
    for row in loaded.projection.rows:
        digest = build_digest(
            row, report=loaded.report, extraction=loaded.extractions.get(row.code)
        )
        if digest.has_evidence:
            rows.append((row, digest))
    return loaded, rows


def judge(content: str, digest: EvidenceDigest, *, words: Sequence[str], titles: Sequence[str]):
    """One answer as the stage reads it: parsed, then checked. ``None`` when it does not parse."""
    try:
        sentences = parse_draft(content)
    except Exception:  # noqa: BLE001 - an unreadable answer is counted, never raised
        return None, ()
    notes = check_draft(sentences, digest, rating_words=words, course_titles=titles)
    return sentences, notes


def tally(records: Sequence[dict[str, Any]]) -> dict[str, Any]:
    codes: Counter[str] = Counter()
    for record in records:
        codes.update(record["codes"])
    return {
        "drafts": len(records),
        "unreadable": sum(1 for r in records if r["state"] == "failed"),
        "refused": sum(1 for r in records if r["state"] == "refused"),
        "refused_id_in_text": sum(1 for r in records if r["id_in_text"]),
        "notes": dict(sorted(codes.items())),
    }


# -- the self-test -------------------------------------------------------------------------------


def self_test() -> None:
    """The frozen old prompt is origin/main's, and the counting sees an id both ways."""
    if hashlib.sha256(OLD_SYSTEM_PROMPT.encode()).hexdigest() != OLD_SYSTEM_SHA:
        raise SystemExit("self-test: the frozen old system prompt is not origin/main's")
    loaded, rows = sample_rows()
    digest_hash = hashlib.sha256()
    for _, digest in rows:
        digest_hash.update(old_user_turn(digest).encode())
        digest_hash.update(b"\x1e")
    if len(rows) != OLD_TURNS or digest_hash.hexdigest() != OLD_TURNS_SHA:
        raise SystemExit("self-test: the frozen old user turns are not origin/main's")
    for _, digest in rows:
        if old_user_turn(digest) == user_turn(digest):
            raise SystemExit("self-test: the old and new prompts do not differ")

    words = rating_words(loaded.projection.rating_scale or loaded.pack.rating_scale)
    _, digest = next((row, d) for row, d in rows if any(s.kind == PLACE for s in d.sources))
    place = next(source for source in digest.sources if source.kind == PLACE)
    clean = f"{place.title} is one of the places. {place.title} holds {digest.quotes_total} quotes."
    sentences = [s.strip() + "." for s in clean.split(".") if s.strip()]
    good = json.dumps({"sentences": [{"text": s, "sources": [place.id]} for s in sentences]})
    bad = json.dumps(
        {
            "sentences": [
                {"text": s.replace(place.title, place.id), "sources": [place.id]} for s in sentences
            ]
        }
    )
    _, notes = judge(good, digest, words=words, titles=())
    if notes:
        raise SystemExit(f"self-test: a clean draft is refused: {[n.reason for n in notes]}")
    _, notes = judge(bad, digest, words=words, titles=())
    if sum(1 for n in notes if n.reason is Refusal.ID_IN_TEXT) != len(sentences):
        raise SystemExit("self-test: ids written in the sentences are not counted")
    if judge("not json", digest, words=words, titles=())[0] is not None:
        raise SystemExit("self-test: an unreadable answer is not counted as unreadable")
    print(f"self-test passed: {len(rows)} criteria; the frozen old prompt is origin/main's")


# -- drafting ------------------------------------------------------------------------------------


async def draft_all(args: argparse.Namespace) -> None:
    from sightline.llm.client import OllamaClient

    loaded, rows = sample_rows()
    words = rating_words(loaded.projection.rating_scale or loaded.pack.rating_scale)
    titles = tuple(artifact.title for artifact in load_bundle(BUNDLE).artifacts())
    if args.codes:
        rows = [(row, digest) for row, digest in rows if row.code in set(args.codes)]
    if args.limit:
        rows = rows[: args.limit]
    plan = [("old", n) for n in range(1, args.old_runs + 1)]
    plan += [("new", n) for n in range(1, args.new_runs + 1)]
    print(f"{len(rows)} criteria x {len(plan)} runs = {len(rows) * len(plan)} calls", flush=True)

    runs: dict[str, list[dict[str, Any]]] = {}
    drafts: list[dict[str, Any]] = []
    latencies: list[float] = []
    async with OllamaClient(args.endpoint) as client:
        card = await client.card(args.model)
        for prompt, number in plan:
            system, turn = PROMPTS[prompt]
            name = f"{prompt}-{number}"
            records = runs.setdefault(name, [])
            for row, digest in rows:
                started = time.perf_counter()
                completion = await client.chat(
                    card,
                    [
                        {"role": "system", "content": system},
                        {"role": "user", "content": turn(digest)},
                    ],
                    thinking=thinking_for(card),
                    operation=OPERATION,
                    response_format=SUMMARY_SCHEMA,
                )
                latencies.append(time.perf_counter() - started)
                sentences, notes = judge(completion.content, digest, words=words, titles=titles)
                state = "failed" if sentences is None else ("refused" if notes else "drafted")
                codes = [note.reason.value for note in notes]
                records.append(
                    {
                        "criterion": row.code,
                        "state": state,
                        "codes": codes,
                        "id_in_text": codes.count(Refusal.ID_IN_TEXT.value),
                    }
                )
                print(
                    f"{name} {row.code}: {state} {sorted(set(codes))} " f"{latencies[-1]:.1f}s",
                    flush=True,
                )
                if sentences is not None:
                    drafts.append(
                        {
                            "run": name,
                            "criterion": row.code,
                            "sentences": [s.to_dict() for s in sentences],
                            "refusals": [n.to_dict() for n in notes],
                        }
                    )

    report = {
        "model": card.name,
        "criteria": len(rows),
        "runs": {name: tally(records) for name, records in runs.items()},
        "per_criterion": {
            row.code: {
                name: {
                    "state": records[index]["state"],
                    "id_in_text": records[index]["id_in_text"],
                }
                for name, records in runs.items()
            }
            for index, (row, _) in enumerate(rows)
        },
        "seconds_per_call": {
            "median": round(statistics.median(latencies), 1) if latencies else None,
            "min": round(min(latencies), 1) if latencies else None,
            "max": round(max(latencies), 1) if latencies else None,
        },
    }
    print(json.dumps(report["runs"], indent=2))
    if args.json is not None:
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.drafts is not None:
        args.drafts.write_text(json.dumps(drafts, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Draft the sample's summaries, old prompt and new."
    )
    parser.add_argument("--self-test", action="store_true", help="no host: check and stop")
    parser.add_argument("--endpoint")
    parser.add_argument("--model")
    parser.add_argument("--codes", nargs="*", default=(), help="only these criteria")
    parser.add_argument("--limit", type=int, default=0, help="criteria to draft; 0 = all")
    parser.add_argument("--old-runs", type=int, default=2)
    parser.add_argument("--new-runs", type=int, default=1)
    parser.add_argument("--json", type=Path, default=None, help="write the counts here")
    parser.add_argument("--drafts", type=Path, default=None, help="write every draft here")
    args = parser.parse_args()
    self_test()
    if args.self_test:
        return
    if not args.endpoint or not args.model:
        parser.error("--endpoint and --model are required to draft")
    asyncio.run(draft_all(args))


if __name__ == "__main__":
    main()
