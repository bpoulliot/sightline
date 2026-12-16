"""Roadmap item 64's instrument: what E11's topic pass adds over the row pass for the same rows.

    .venv/bin/python scripts/measure_topic_vs_row.py selftest
    .venv/bin/python scripts/measure_topic_vs_row.py run --model M --out A.json
    .venv/bin/python scripts/measure_topic_vs_row.py compare A.json [B.json ...]

Everything runs over the SYNTHETIC sample course (``examples/sample-course``). Nothing here reaches
Canvas, and nothing writes anywhere but the ``--out`` path. The model host is ``OLLAMA_BASE_URL``
(or ``--endpoint``); the model's digest is read from ``/api/tags`` and recorded beside the numbers.

**The three subjects of one run**, each exactly as shipped code runs it:

* ``E11`` — :func:`sightline.extract.runner.run_extractors` with ``only=["E11"]``: one call per
  passage of the course's assignment and quiz bodies.
* ``ASFE 1`` — :func:`sightline.extract.runner.answer_request` for the 3.1.3 pack's routed row,
  as the batch's extract stage serves it: one call per passage of every body kind.
* ``RSI 2`` — the same for the RSI pack's row 2.

**What "recalled" means.** A quote is (artifact, passage, source span), the span re-located by
:func:`~sightline.extract.verify.verify` against the passage text; the model's stated location is
never read. Quote *q* is recalled by subject *S* when *S* returned a verified quote in the same
passage whose span overlaps *q*'s.

**What ``compare`` reports**, per run: for each subject the verified quotes, discards, failed
calls, calls and seconds (the sum of the calls' own latencies, and the subject's wall time); then
E11's quotes recalled by each row pass (what the row pass already had), and each row pass's quotes
that sit in an assignment or a quiz recalled by E11 (what E11 missed on its own ground). A row
quote outside an assessment is counted apart: E11 does not read those by design, so it is not a
miss. With two runs or more, each subject's run-to-run recall is the noise floor a difference has to
exceed to mean anything.

**Self-test, both directions** (``selftest``, and before every ``compare``): a subject scored
against itself recalls everything; against an empty subject, nothing; a quote moved to another
artifact is not recalled; two spans that touch without overlapping are not recalled. Any failure
refuses the report.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from sightline.acquire.bundle import load_bundle
from sightline.detect.runner import run_detectors
from sightline.extract.base import Corpus, ExtractorResult
from sightline.extract.passages import Passage
from sightline.extract.runner import RowExtractor, answer_request, run_extractors, thinking_for
from sightline.extract.verify import verify
from sightline.llm.client import OllamaClient
from sightline.model import ArtifactKind
from sightline.rubric.project import project
from sightline.rubric.routing import ExtractionRequest, manifest
from sightline.rubric.shipped import shipped_pack

REPO = Path(__file__).resolve().parent.parent
BUNDLE = REPO / "examples" / "sample-course"

#: The rows the item names, by pack. Each must be routed on the sample course, or the run refuses.
ROWS: tuple[tuple[str, str], ...] = (("uccs-oscqr-3-1-3", "ASFE 1"), ("uccs-oscqr-rsi", "2"))

ASSESSMENT_KINDS = {ArtifactKind.ASSIGNMENT.value, ArtifactKind.QUIZ.value}


def request_for(document: Any, pack_id: str, code: str) -> ExtractionRequest:
    projection = project(shipped_pack(pack_id), run_detectors(document))
    for request in manifest(projection.rows).requests:
        if request.criterion == code:
            return request
    raise SystemExit(f"{pack_id} does not route {code} on the sample course.")


def passage_key(passage: Passage) -> str:
    return f"{passage.artifact.id}#{passage.part}"


def locate(quote: str, artifact_id: str, passages: Sequence[Passage]) -> dict[str, Any] | None:
    for passage in passages:
        if passage.artifact.id != artifact_id:
            continue
        match = verify(quote, passage.text, normalized_source=passage.normalized)
        if match is not None:
            return {"passage": passage_key(passage), "start": match.start, "end": match.end}
    return None


def subject(result: ExtractorResult, passages: Sequence[Passage], wall: float) -> dict[str, Any]:
    evidence = []
    for item in result.evidence:
        span = locate(item.quote, item.location.artifact_id, passages)
        if span is None:
            raise SystemExit(f"A verified quote could not be re-located: {item.quote[:60]!r}")
        evidence.append(
            {
                "quote": item.quote,
                "artifact": item.location.artifact_id,
                "kind": item.location.artifact_kind.value,
                "title": item.location.title,
                **span,
            }
        )
    calls = list(result.calls)
    return {
        "evidence": evidence,
        "discarded": [item.excerpt for item in result.discarded],
        "failures": len(result.failures),
        "examined": result.examined,
        "calls": len(calls),
        "failed_calls": sum(1 for call in calls if not call.ok),
        "call_seconds": round(sum(call.latency_ms for call in calls) / 1000, 1),
        "completion_tokens": sum(call.completion_tokens or 0 for call in calls),
        "wall_s": round(wall, 1),
    }


def digest_of(endpoint: str, model: str) -> str | None:
    with urllib.request.urlopen(f"{endpoint.rstrip('/')}/api/tags", timeout=15) as response:
        for entry in json.load(response).get("models", []):
            if entry.get("name") == model or entry.get("model") == model:
                return entry.get("digest")
    return None


async def command_run(args: argparse.Namespace) -> None:
    endpoint = args.endpoint or os.environ.get("OLLAMA_BASE_URL")
    if not endpoint:
        raise SystemExit("Name the model host with --endpoint or OLLAMA_BASE_URL.")
    document = load_bundle(BUNDLE)
    requests = {code: request_for(document, pack, code) for pack, code in ROWS}
    every = list(Corpus(document, RowExtractor(next(iter(requests.values())))).passages())
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    subjects: dict[str, Any] = {}
    async with OllamaClient(endpoint) as client:
        card = await client.card(args.model)
        clock = time.perf_counter()
        report = await run_extractors(document, client, card, only=["E11"])
        e11 = report.by_extractor("E11")
        assert e11 is not None
        subjects["E11"] = subject(e11, every, time.perf_counter() - clock)
        print(f"E11: {subjects['E11']['calls']} call(s)", file=sys.stderr, flush=True)
        for code, request in requests.items():
            clock = time.perf_counter()
            row = await answer_request(request, document, client, card)
            subjects[code] = subject(row.result, every, time.perf_counter() - clock)
            print(f"{code}: {subjects[code]['calls']} call(s)", file=sys.stderr, flush=True)
    payload = {
        "model": card.name,
        "digest": digest_of(endpoint, args.model),
        "thinking_pinned": thinking_for(card).value if card.supports_thinking else None,
        "started_utc": started,
        "passages": [passage_key(passage) for passage in every],
        "subjects": subjects,
    }
    Path(args.out).write_text(json.dumps(payload, indent=1))
    print(f"-> {args.out}")


# ---------------------------------------------------------------------------------------------


def overlaps(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return a["passage"] == b["passage"] and a["start"] < b["end"] and b["start"] < a["end"]


def recalled(quotes: Sequence[dict[str, Any]], by: Sequence[dict[str, Any]]) -> int:
    return sum(1 for quote in quotes if any(overlaps(quote, other) for other in by))


def self_test() -> None:
    a = {"passage": "assignment:1#1", "start": 0, "end": 40, "kind": "assignment"}
    b = {"passage": "assignment:1#1", "start": 50, "end": 90, "kind": "assignment"}
    touching = {"passage": "assignment:1#1", "start": 40, "end": 50, "kind": "assignment"}
    moved = {**a, "passage": "quiz:2#1"}
    checks = {
        "itself recalls everything": recalled([a, b], [a, b]) == 2,
        "empty recalls nothing": recalled([a, b], []) == 0,
        "a moved quote is not recalled": recalled([a], [moved]) == 0,
        "touching spans do not overlap": recalled([a, b], [touching]) == 0,
        "a partial overlap is recalled": recalled([a], [{**a, "start": 30, "end": 45}]) == 1,
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise SystemExit(f"Self-test failed, report refused: {failed}")


def command_compare(args: argparse.Namespace) -> None:
    self_test()
    runs = [json.loads(Path(path).read_text()) for path in args.runs]
    names = list(runs[0]["subjects"])
    print("| run | subject | calls | failed calls | call s | wall s | verified | discarded |")
    print("|---|---|---|---|---|---|---|---|")
    for index, run in enumerate(runs, start=1):
        for name in names:
            s = run["subjects"][name]
            print(
                f"| {index} | {name} | {s['calls']} | {s['failed_calls']} | {s['call_seconds']} | "
                f"{s['wall_s']} | {len(s['evidence'])} | {len(s['discarded'])} |"
            )
    print()
    print(
        "| run | row | E11 quotes the row pass also has | row quotes in an assessment "
        "| of those, E11 also has | row quotes outside an assessment |"
    )
    print("|---|---|---|---|---|---|")
    for index, run in enumerate(runs, start=1):
        e11 = run["subjects"]["E11"]["evidence"]
        for name in names[1:]:
            row = run["subjects"][name]["evidence"]
            inside = [q for q in row if q["kind"] in ASSESSMENT_KINDS]
            print(
                f"| {index} | {name} | {recalled(e11, row)} / {len(e11)} | {len(inside)} | "
                f"{recalled(inside, e11)} / {len(inside)} | {len(row) - len(inside)} |"
            )
    if len(runs) > 1:
        print()
        print("| subject | run 2's quotes in run 1 | run 1's quotes in run 2 |")
        print("|---|---|---|")
        first, second = runs[0]["subjects"], runs[1]["subjects"]
        for name in names:
            a, b = first[name]["evidence"], second[name]["evidence"]
            print(f"| {name} | {recalled(b, a)} / {len(b)} | {recalled(a, b)} / {len(a)} |")
    if args.quotes:
        for index, run in enumerate(runs, start=1):
            for name in names:
                for q in run["subjects"][name]["evidence"]:
                    print(f"run {index} {name} [{q['kind']}: {q['title']}] {q['quote']}")
                for excerpt in run["subjects"][name]["discarded"]:
                    print(f"run {index} {name} DISCARDED {excerpt}")


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("selftest")
    run = commands.add_parser("run")
    run.add_argument("--model", required=True)
    run.add_argument("--endpoint")
    run.add_argument("--out", required=True)
    compare = commands.add_parser("compare")
    compare.add_argument("runs", nargs="+")
    compare.add_argument("--quotes", action="store_true", help="Print every quote and discard.")
    args = parser.parse_args(argv)
    if args.command == "selftest":
        self_test()
        print("self-test passed")
    elif args.command == "run":
        asyncio.run(command_run(args))
    else:
        command_compare(args)


if __name__ == "__main__":
    main()
