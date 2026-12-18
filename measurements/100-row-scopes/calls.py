"""Calls per course before and after item 100's row scopes. Counts only; no model is called.

Two modes.

``sample`` (the default), on the host, from the synthetic sample course:

    uv run python measurements/100-row-scopes/calls.py > measurements/100-row-scopes/calls.json

``pilot``, inside an image built from this branch, with the app's data volume mounted read-only
at /data, reading this file on stdin (the image carries no measurements/):

    docker run --rm -i ... sightline:candidate python - pilot < calls.py

BEFORE is the request set as the batch builds it with every scope removed (every routed row reads
every body, and the files its item 95 terms send it); AFTER is the same set with the shipped
scopes. Every check runs, as in the batch. A row's calls are the passages it is asked about
(``sightline.batch.pipeline.passages_by_row``); ``distinct`` also counts each row's passages with
identical text once, as item 81's sharing asks them.

THE PILOT REPORT IS COUNTS ONLY, by course ordinal (the cache directories in sorted order) and row
code: never a title, an id, a file name or a quote. A course whose composition is the one roadmap
item 100's entry gives for ENGL 4870 (90 pages, 19 assignments, 5 quizzes, 27 announcements) is
marked ``entry_course``. ``rsi_bodies_only`` counts each course with no file source, so no Word or
PDF text is read: the entry's 1,529 was taken before item 95 sent files to every row. Nothing is
written to the data volume.

SELF-TEST, BOTH DIRECTIONS, on every course measured before anything is reported: a scope naming
one kind present must ask fewer passages than no scope, and a scope naming every kind must ask
exactly as many bodies as no scope. The pilot report is checked for counts only before it is
printed.
"""

from __future__ import annotations

import dataclasses
import json
import sys
from pathlib import Path

from sightline.batch.pipeline import estimated_calls, passages_by_row
from sightline.detect import run_detectors
from sightline.extract.base import Corpus
from sightline.extract.runner import RowExtractor
from sightline.model import CourseDocument
from sightline.rubric.pack import SCOPE_KINDS, Scope
from sightline.rubric.project import project
from sightline.rubric.routing import manifest, questions_of
from sightline.rubric.shipped import shipped_pack

RSI = "uccs-oscqr-rsi"
REFERENCE = "uccs-oscqr-3-1-3"
ENTRY_COMPOSITION = {"page": 90, "assignment": 19, "quiz": 5, "announcement": 27}


def requests_for(pack_id: str, document: CourseDocument, files=None, *, scoped: bool):  # type: ignore[no-untyped-def]
    pack = shipped_pack(pack_id)
    rows = project(pack, run_detectors(document, files=files)).rows
    return list(
        manifest(
            rows,
            questions=questions_of(pack),
            guidance=pack.sent_guidance(),
            documents=pack.document_terms(),
            scopes=pack.scopes() if scoped else None,
        ).requests
    )


def distinct(document: CourseDocument, request, files=None) -> int:  # type: ignore[no-untyped-def]
    """The row's passages with identical text counted once (item 81 asks each text once)."""
    return len({p.text for p in Corpus(document, RowExtractor(request), files=files).passages()})


def measure_pack(pack_id: str, document: CourseDocument, files=None) -> dict[str, object]:  # type: ignore[no-untyped-def]
    before = requests_for(pack_id, document, files, scoped=False)
    after = requests_for(pack_id, document, files, scoped=True)
    rows = {}
    for b, a, nb, na in zip(
        before,
        after,
        passages_by_row(document, before, files=files),
        passages_by_row(document, after, files=files),
        strict=True,
    ):
        rows[a.criterion] = {
            "scope": a.scope.to_dict() if a.scope is not None else None,
            "calls_before": nb,
            "calls_after": na,
            "distinct_before": distinct(document, b, files),
            "distinct_after": distinct(document, a, files),
        }
    return {
        "routed_rows": len(after),
        "scoped_rows": sum(1 for a in after if a.scope is not None),
        "calls_before": estimated_calls(document, before, files=files),
        "calls_after": estimated_calls(document, after, files=files),
        "distinct_before": sum(r["distinct_before"] for r in rows.values()),
        "distinct_after": sum(r["distinct_after"] for r in rows.values()),
        "rows": rows,
    }


def self_test(document: CourseDocument) -> bool:
    """A one-kind scope asks fewer passages; a scope of every kind asks every body, no more.

    Run on each course measured; ``False`` (not tested) for a course with bodies of fewer than two
    kinds, where a one-kind scope cannot ask fewer. The caller requires at least one test to run.
    """
    request = requests_for(RSI, document, scoped=False)[0]
    base = dataclasses.replace(request, documents=False, terms=(), scope=None)
    every = len(list(Corpus(document, RowExtractor(base)).passages()))
    present = sorted({a.kind.value for a in document.bodies()} & set(SCOPE_KINDS))
    if len(present) < 2:
        return False
    one = dataclasses.replace(base, scope=Scope(kinds=(present[0],)))
    narrow = len(list(Corpus(document, RowExtractor(one)).passages()))
    wide = dataclasses.replace(base, scope=Scope(kinds=SCOPE_KINDS))
    full = len(list(Corpus(document, RowExtractor(wide)).passages()))
    if not 0 < narrow < every:
        raise SystemExit(
            f"self-test: a one-kind scope asked {narrow} of {every}; the probe is blind"
        )
    if full != every:
        raise SystemExit(f"self-test: a scope of every kind asked {full} of {every} bodies")
    return True


def counts_only(value, key: str = "") -> None:  # type: ignore[no-untyped-def]
    """Refuse a report holding any string but a row code, a scope name or a fixed label."""
    if isinstance(value, dict):
        for k, v in value.items():
            counts_only(v, k)
    elif isinstance(value, list):
        for v in value:
            counts_only(v, key)
    elif isinstance(value, str):
        allowed = {"kinds", "positions"}
        if key not in allowed and value not in {"examples/sample-course"}:
            raise SystemExit(f"counts-only check: a string under {key!r} would be reported")


def sample() -> dict[str, object]:
    from sightline.acquire.bundle import load_bundle

    repo = Path(__file__).resolve().parents[2]
    document = load_bundle(repo / "examples" / "sample-course")
    if not self_test(document):
        raise SystemExit("self-test: the sample course has bodies of fewer than two kinds")
    return {
        "course": "examples/sample-course",
        "packs": {pack_id: measure_pack(pack_id, document) for pack_id in (RSI, REFERENCE)},
    }


def pilot() -> dict[str, object]:
    from sightline.config import get_settings
    from sightline.detect.sources import export_file_source

    paths = get_settings().paths
    root = paths.resolve("cache", "courses")
    courses = []
    tested = 0
    for ordinal, folder in enumerate(sorted(p for p in root.iterdir() if p.is_dir()), start=1):
        for cached in sorted(folder.glob("*.json")):
            document = CourseDocument.from_json(cached.read_text(encoding="utf-8"))
            files = export_file_source(document, paths)
            tested += self_test(document)
            kinds: dict[str, int] = {}
            for artifact in document.bodies():
                kinds[artifact.kind.value] = kinds.get(artifact.kind.value, 0) + 1
            kinds["module"] = len(document.modules)
            kinds["file"] = len(document.files)
            entry = all(kinds.get(k, 0) == n for k, n in ENTRY_COMPOSITION.items())
            courses.append(
                {
                    "ordinal": ordinal,
                    "entry_course": entry,
                    "composition": kinds,
                    "rsi": measure_pack(RSI, document, files),
                    # No file source: no Word or PDF text can be read, so the bodies alone, as
                    # the entry's figure (taken before item 95) counted them.
                    "rsi_bodies_only": measure_pack(RSI, document),
                }
            )
    if not tested:
        raise SystemExit("self-test: no course had bodies of two kinds; nothing was tested")
    report = {"courses": courses, "self_tested_courses": tested}
    counts_only(report)
    return report


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "sample"
    measured = pilot() if mode == "pilot" else sample()
    print(json.dumps(measured, indent=2, sort_keys=True))
