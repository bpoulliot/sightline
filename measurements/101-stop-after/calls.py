"""Calls per course before and after item 101's stops, through the real row loop and a fake host.

No model is called. Each row with a shipped stop is run twice through
``sightline.extract.runner.answer_requests``, against an in-process fake host:

* BEFORE, the row's request with its stop removed: every passage of its scope, in course order, each
  text asked once (item 81), which is what a pass costs today;
* AFTER, with the shipped stop, against a host that quotes the first line of every passage it is
  asked (a line of at least 21 characters, verbatim, so it always verifies). That is the most a stop
  can save: a real model quotes fewer passages, reaches five places later and asks more.

Only the rows with a stop are run; every other row asks exactly what it did (the suite checks it).

Two modes.

``sample`` (the default), on the host, from the synthetic sample course:

    uv run python measurements/101-stop-after/calls.py > measurements/101-stop-after/calls.json

``pilot``, inside an image built from this branch, with the app's data volume mounted read-only
at /data, reading this file on stdin (the image carries no measurements/, but carries tests/,
whose fake host this uses):

    docker run --rm -i ... sightline:candidate python - pilot < calls.py

THE PILOT REPORT IS COUNTS ONLY, by course ordinal (the cache directories in sorted order) and row
code: never a title, an id, a file name or a quote. Nothing is written to the data volume.

SELF-TEST, BOTH DIRECTIONS, before anything is reported: on a synthetic course of a syllabus and
eight quoting pages in the first module, the stop must ask five passages of nine (it can detect a
stop); and on every course measured, every stopping row run against a host that quotes nothing must
ask exactly what it asks with no stop (it cannot invent one). A failure ends the run unreported.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

# The repository's tests/ (on the host), or the image's /app/tests (read on stdin there, where
# ``__file__`` names no file).
_HERE = Path(__file__).resolve()
for candidate in (Path.cwd() / "tests", *(parent / "tests" for parent in _HERE.parents)):
    if candidate.is_dir():
        sys.path.insert(0, str(candidate))
        break

import ollama_recordings as recordings  # noqa: E402  (from tests/, found above)
from sightline.detect import run_detectors  # noqa: E402
from sightline.extract.runner import RowExtraction, answer_requests  # noqa: E402
from sightline.llm.client import OllamaClient  # noqa: E402
from sightline.model import CourseDocument  # noqa: E402
from sightline.rubric.pack import Stop  # noqa: E402
from sightline.rubric.project import project  # noqa: E402
from sightline.rubric.routing import ExtractionRequest, manifest, questions_of  # noqa: E402
from sightline.rubric.shipped import shipped_pack  # noqa: E402
from test_answer_store import MODEL, CountingHost  # noqa: E402

RSI = "uccs-oscqr-rsi"
REFERENCE = "uccs-oscqr-3-1-3"


def stopping_requests(
    pack_id: str, document: CourseDocument, files: Any = None
) -> list[ExtractionRequest]:
    """The batch's requests for the rows that carry a stop, with their shipped scopes."""
    pack = shipped_pack(pack_id)
    rows = project(pack, run_detectors(document, files=files)).rows
    plan = manifest(
        rows,
        questions=questions_of(pack),
        guidance=pack.sent_guidance(),
        documents=pack.document_terms(),
        scopes=pack.scopes(),
        stops=pack.stops(),
    )
    return [request for request in plan.requests if request.stop is not None]


def first_line(prompt: str) -> dict[str, Any]:
    body = prompt.split("---\n", 1)[1].split("\n---", 1)[0]
    lines = [line.strip() for line in body.splitlines() if len(line.strip()) > 20]
    found: list[dict[str, Any]] = [{"quote": lines[0], "location": "here"}] if lines else []
    if "These narrower questions" in prompt:
        for finding in found:
            finding["checks"] = []
    return recordings.chat_response(MODEL, json.dumps({"findings": found}))


def nothing(prompt: str) -> dict[str, Any]:
    return recordings.chat_response(MODEL, json.dumps({"findings": []}))


def run(
    requests: Sequence[ExtractionRequest],
    document: CourseDocument,
    reply: Callable[[str], dict[str, Any]],
    files: Any = None,
) -> tuple[RowExtraction, ...]:
    async def go() -> tuple[RowExtraction, ...]:
        host = CountingHost(digest=None, reply=reply)
        async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
            return await answer_requests(list(requests), document, client, MODEL, files=files)

    return asyncio.run(go())


def measure_pack(pack_id: str, document: CourseDocument, files: Any = None) -> dict[str, Any]:
    after_requests = stopping_requests(pack_id, document, files)
    before_requests = [dataclasses.replace(r, stop=None) for r in after_requests]
    before = run(before_requests, document, first_line, files)
    after = run(after_requests, document, first_line, files)
    blind = run(after_requests, document, nothing, files)
    unstopped_blind = run(before_requests, document, nothing, files)
    rows = {}
    for request, b, a, n, nb in zip(
        after_requests, before, after, blind, unstopped_blind, strict=True
    ):
        # Self-test, the second direction: with nothing quoted, no stop is reached.
        if n.result.stopped is not None or n.result.made != nb.result.made:
            raise SystemExit(f"self-test: {request.criterion} stopped with nothing quoted")
        stopped = a.result.stopped
        rows[request.criterion] = {
            "stop_after": request.stop.to_dict() if request.stop else None,
            "passages": b.result.passages,
            "calls_before": b.result.made,
            "calls_after": a.result.made,
            "not_asked": stopped.not_asked if stopped else 0,
            "modules_stopped": stopped.modules if stopped else 0,
        }
    return {
        "stopping_rows": len(rows),
        "calls_before": sum(r["calls_before"] for r in rows.values()),
        "calls_after": sum(r["calls_after"] for r in rows.values()),
        "rows": rows,
    }


def self_test() -> None:
    """The first direction: a course with nine quoting passages stops at five."""
    import detector_fixtures as fx  # from tests/, found at the top

    pages = [fx.page(f"p{n}", f"<p>Office hours are on day {n} of the week.</p>") for n in range(8)]
    module = fx.module(
        "11",
        "Start here",
        *(
            fx.module_item(f"11{n:02}", p.title, module_id="11", position=n + 1, target_id=p.id)
            for n, p in enumerate(pages)
        ),
        position=1,
    )
    document = fx.course(
        pages, syllabus=fx.syllabus("<p>I am your instructor this term.</p>"), modules=[module]
    )
    request = stopping_requests(RSI, document)[0]
    request = dataclasses.replace(request, scope=None, documents=False, stop=Stop(places=5))
    (stopped,) = run([request], document, first_line)
    (whole,) = run([dataclasses.replace(request, stop=None)], document, first_line)
    if (stopped.result.made, whole.result.made) != (5, 9):
        raise SystemExit(
            f"self-test: the stop asked {stopped.result.made} of {whole.result.made}, not 5 of 9"
        )


def counts_only(value: Any, key: str = "") -> None:
    """Refuse a report holding any string but a row code, a stop or a fixed label."""
    if isinstance(value, dict):
        for k, v in value.items():
            counts_only(v, k)
    elif isinstance(value, list):
        for v in value:
            counts_only(v, key)
    elif isinstance(value, str) and key != "per" and value != "examples/sample-course":
        raise SystemExit(f"counts-only check: a string under {key!r} would be reported")


def sample() -> dict[str, Any]:
    from sightline.acquire.bundle import load_bundle

    repo = Path(__file__).resolve().parents[2]
    document = load_bundle(repo / "examples" / "sample-course")
    return {
        "course": "examples/sample-course",
        "packs": {pack_id: measure_pack(pack_id, document) for pack_id in (RSI, REFERENCE)},
    }


def pilot() -> dict[str, Any]:
    from sightline.config import get_settings
    from sightline.detect.sources import export_file_source

    paths = get_settings().paths
    root = paths.resolve("cache", "courses")
    courses = []
    for ordinal, folder in enumerate(sorted(p for p in root.iterdir() if p.is_dir()), start=1):
        for cached in sorted(folder.glob("*.json")):
            document = CourseDocument.from_json(cached.read_text(encoding="utf-8"))
            files = export_file_source(document, paths)
            courses.append({"ordinal": ordinal, "rsi": measure_pack(RSI, document, files)})
    report = {"courses": courses}
    counts_only(report)
    return report


if __name__ == "__main__":
    from sightline.logging import configure_logging

    # The loop logs every call; to stderr, so stdout carries the report alone.
    configure_logging(level="WARNING", stream=sys.stderr)
    self_test()
    mode = sys.argv[1] if len(sys.argv) > 1 else "sample"
    measured = pilot() if mode == "pilot" else sample()
    print(json.dumps(measured, indent=2, sort_keys=True))
