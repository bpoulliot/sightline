"""Calls per course before and after item 102's templated sharing, through the real row loop.

No model is called. Every routed row of a pack, with its shipped scope, documents and stop, is run
through ``sightline.extract.runner.answer_requests`` against an in-process fake host:

* BEFORE, with :func:`sightline.extract.groups.template_key` switched off in the runner: item 81's
  exact-text sharing alone, which is what a pass cost before item 102;
* AFTER, as shipped.

Each is run against two hosts, which bound what a real model does:

* ``nothing`` quotes nothing. Every templated match then shares (an empty answer verifies the same
  everywhere): **the most item 102 can save**;
* ``first_line`` quotes the first line of every passage (at least 21 characters, verbatim), as item
  101's measurement does. A templated page's first line is often its heading, which holds its
  number or its title, so the quote does not verify at the other page and that page is asked:
  a model that quotes the numbered or titled sentence saves this little.

Two modes, as item 101's harness:

    uv run python measurements/102-templated-once/calls.py > measurements/102-templated-once/calls.json
    docker run --rm -i ... sightline:candidate python - pilot < calls.py

THE PILOT REPORT IS COUNTS ONLY, by course ordinal (the cache directories in sorted order) and row
code: never a title, an id, a file name or a quote. Nothing is written to the data volume.

SELF-TEST, BOTH DIRECTIONS, before anything is reported: on a synthetic course of two overview pages
from one template, the ``nothing`` host must save one call and a host quoting the numbered sentence
must save none (it can see a templated share, and cannot carry a quote to a page it is not on); on
every course measured, the ``first_line`` host's evidence must be the same before and after, quote
for quote and place for place (nothing is dropped or moved). A failure ends the run unreported.
"""

from __future__ import annotations

import asyncio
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
from sightline.extract import runner  # noqa: E402
from sightline.extract.groups import template_key  # noqa: E402
from sightline.extract.runner import RowExtraction, answer_requests  # noqa: E402
from sightline.llm.client import OllamaClient  # noqa: E402
from sightline.model import CourseDocument  # noqa: E402
from sightline.rubric.project import project  # noqa: E402
from sightline.rubric.routing import ExtractionRequest, manifest, questions_of  # noqa: E402
from sightline.rubric.shipped import shipped_pack  # noqa: E402
from test_answer_store import MODEL, CountingHost  # noqa: E402

RSI = "uccs-oscqr-rsi"
REFERENCE = "uccs-oscqr-3-1-3"
Reply = Callable[[str], dict[str, Any]]


def routed_requests(
    pack_id: str, document: CourseDocument, files: Any = None
) -> list[ExtractionRequest]:
    """The batch's requests for every routed row, with its shipped scope, documents and stop."""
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
    return list(plan.requests)


def _body(prompt: str) -> str:
    return prompt.split("---\n", 1)[1].split("\n---", 1)[0]


def _answer(prompt: str, found: list[dict[str, Any]]) -> dict[str, Any]:
    if "These narrower questions" in prompt:
        for finding in found:
            finding["checks"] = []
    return recordings.chat_response(MODEL, json.dumps({"findings": found}))


def first_line(prompt: str) -> dict[str, Any]:
    lines = [line.strip() for line in _body(prompt).splitlines() if len(line.strip()) > 20]
    return _answer(prompt, [{"quote": lines[0], "location": "here"}] if lines else [])


def nothing(prompt: str) -> dict[str, Any]:
    return _answer(prompt, [])


def run(
    requests: Sequence[ExtractionRequest],
    document: CourseDocument,
    reply: Reply,
    files: Any = None,
    *,
    templates: bool,
) -> tuple[RowExtraction, ...]:
    async def go() -> tuple[RowExtraction, ...]:
        host = CountingHost(digest=None, reply=reply)
        async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
            return await answer_requests(list(requests), document, client, MODEL, files=files)

    # BEFORE is the runner with the key switched off; restored whatever happens.
    runner.template_key = template_key if templates else (lambda text, title: None)
    try:
        return asyncio.run(go())
    finally:
        runner.template_key = template_key


def _evidence(answered: Sequence[RowExtraction]) -> list[Any]:
    return [[e.to_dict() for e in each.result.evidence] for each in answered]


def measure_pack(pack_id: str, document: CourseDocument, files: Any = None) -> dict[str, Any]:
    requests = routed_requests(pack_id, document, files)
    out: dict[str, Any] = {"routed_rows": len(requests)}
    rows: dict[str, dict[str, int]] = {}
    for name, reply in (("nothing", nothing), ("first_line", first_line)):
        before = run(requests, document, reply, files, templates=False)
        after = run(requests, document, reply, files, templates=True)
        if name == "first_line" and _evidence(before) != _evidence(after):
            raise SystemExit(f"self-test: {pack_id} evidence moved with templated sharing")
        out[name] = {
            "calls_before": sum(each.result.made for each in before),
            "calls_after": sum(each.result.made for each in after),
            "templated": sum(each.result.templated for each in after),
        }
        for request, b, a in zip(requests, before, after, strict=True):
            if a.result.templated:
                rows.setdefault(request.criterion, {})[f"{name}_saved"] = (
                    b.result.made - a.result.made
                )
    out["rows_saving"] = rows
    return out


def self_test() -> None:
    import dataclasses

    import detector_fixtures as fx  # from tests/, found at the top

    def overview(n: int, topic: str) -> Any:
        title = f"Module {n} Overview: {topic}"
        body = f"<h2>{title}</h2><p>Module {n} runs for two weeks and ends with a quiz.</p>"
        return dataclasses.replace(
            fx.page(f"m{n}", body, title=title), module_path=(f"Module {n}",)
        )

    document = fx.course([overview(1, "Cells"), overview(2, "Energy")])
    request = routed_requests(RSI, document)[0]
    request = dataclasses.replace(request, scope=None, documents=False, stop=None)

    def numbered(prompt: str) -> dict[str, Any]:
        lines = [line for line in _body(prompt).splitlines() if "runs for" in line]
        return _answer(prompt, [{"quote": line.strip(), "location": "here"} for line in lines])

    made = {
        (name, templates): run([request], document, reply, templates=templates)[0].result.made
        for name, reply in (("nothing", nothing), ("numbered", numbered))
        for templates in (False, True)
    }
    expected = {
        ("nothing", False): 2,
        ("nothing", True): 1,
        ("numbered", False): 2,
        ("numbered", True): 2,
    }
    if made != expected:
        raise SystemExit(f"self-test: calls {made}, expected {expected}")


def counts_only(value: Any, key: str = "") -> None:
    """Refuse a report holding any string but a row code (a key) or the sample's path."""
    if isinstance(value, dict):
        for k, v in value.items():
            counts_only(v, k)
    elif isinstance(value, list):
        for v in value:
            counts_only(v, key)
    elif isinstance(value, str) and value != "examples/sample-course":
        raise SystemExit(f"counts-only check: a string under {key!r} would be reported")


def sample() -> dict[str, Any]:
    from sightline.acquire.bundle import load_bundle

    repo = Path(__file__).resolve().parents[2]
    document = load_bundle(repo / "examples" / "sample-course")
    report = {
        "course": "examples/sample-course",
        "packs": {pack_id: measure_pack(pack_id, document) for pack_id in (RSI, REFERENCE)},
    }
    counts_only(report)
    return report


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
