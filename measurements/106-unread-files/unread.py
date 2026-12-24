"""Item 106: the files Sightline read no text from, by reason, against D30's verdict on each.

Run in place, read-only, in the app's container (the image carries no measurements/)::

    docker exec -i sightline python - --run RUN_ID < measurements/106-unread-files/unread.py

For each course of the run with a review file, two readings:

*recorded*  what the run wrote: the distinct files its row passes recorded as unreadable, with the
            reason they gave, against D30's findings and undetermined records in the same file.
            A file outside every row's scope is not in it.
*reread*    every ``.pdf`` and ``.docx`` file of the cached course, read again from the export's
            bytes with the installed extractor and the installed D30. No row's scope applies.

D30's verdict on a file is one of :data:`VERDICTS`. A finding about something else (no tag tree, no
declared language) says nothing about the file's text, so it counts as ``nothing_about_text``. On a
build with item 106 the file is asked about instead, and counts as ``asked``; a file both reported
and asked about ends the run.

**Counts only**, by course ordinal, extension, reason code and verdict: never a file name, a title,
an id or a reason's words. :func:`counts_only` refuses anything else. Nothing is written.

SELF-TEST, BOTH DIRECTIONS, before anything is read: four synthetic PDFs (text, a scan, fonts with
no map, text the extractor does not reach) must each land in their own cell, and a reason no code
covers must come back as ``other``. A failure ends the run unreported.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from typing import Any

from sightline.config import get_settings
from sightline.detect.accessibility import DocumentAccessibility
from sightline.detect.base import DetectorResult
from sightline.detect.doctext import TEXT_EXTENSIONS, document_text
from sightline.detect.runner import run_detectors
from sightline.detect.sources import MappingFileSource, export_file_source
from sightline.model import CourseDocument, CourseFile
from sightline.paths import DataPaths

#: Reason code -> how the extractor's reason starts (``detect/doctext.py``, ``documents.py``).
REASONS: Mapping[str, str] = {
    "no_text_found": "no text was found on its pages",
    "fonts_without_a_map": "no text could be decoded",
    "encrypted": "the PDF is encrypted",
    "no_page_object": "no page object could be read",
    "not_a_pdf": "the file does not begin with a PDF header",
    "not_a_zip": "the file is not a zip container",
    "not_opened": "the file could not be opened",
    "not_word": "the archive holds no",
    "xml": "the XML inside the file",
    "word_body": "word/document.xml could not be read",
    "empty_file": "the file is empty",
    "not_acquired": "the file's bytes were not acquired",
}
VERDICTS = ("no_text_layer", "could_not_read", "nothing_about_text", "asked")


def reason_code(reason: str) -> str:
    return next((code for code, start in REASONS.items() if reason.startswith(start)), "other")


def verdicts(d30: Mapping[str, Any]) -> dict[str, str]:
    """File id -> D30's verdict on its text, from a result's ``to_dict`` shape."""
    out = {entry["location"]["artifact_id"]: "could_not_read" for entry in d30["undetermined"]}
    for entry in d30["findings"]:
        if entry["code"] == "pdf_without_a_text_layer":
            out[entry["location"]["artifact_id"]] = "no_text_layer"
    for entry in d30.get("questions", ()):
        key = entry["location"]["artifact_id"]
        if key in out:
            raise SystemExit("a file D30 already reports is also asked about")
        out[key] = "asked"
    return out


def table(files: Iterable[tuple[str, str, str]]) -> dict[str, int]:
    return dict(sorted(Counter("|".join(cell) for cell in files).items()))


def recorded(
    review: Mapping[str, Any], extensions: Mapping[str, str]
) -> list[tuple[str, str, str]]:
    d30 = next(item for item in review["detection"]["results"] if item["detector"] == "D30")
    said = verdicts(d30)
    unread: dict[str, str] = {}

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("kind") == "unreadable" and "artifact_id" in node:
                unread[node["artifact_id"]] = node["reason"]
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(review["extraction"])
    return [
        (extensions.get(key, "unknown"), reason_code(why), said.get(key, VERDICTS[2]))
        for key, why in unread.items()
    ]


def reread(document: CourseDocument, files: Any) -> tuple[int, list[tuple[str, str, str]]]:
    report = run_detectors(document, files=files, only=[DocumentAccessibility()])
    said = verdicts(report.results[0].to_dict())
    cells = []
    held = 0
    for item in document.files:
        if item.extension not in TEXT_EXTENSIONS:
            continue
        held += 1
        text = document_text(files.read(item), item.extension)
        if not text.readable:
            cells.append(
                (item.extension, reason_code(text.reason or ""), said.get(item.id, VERDICTS[2]))
            )
        elif said.get(item.id) == "no_text_layer":
            cells.append((item.extension, "text_was_read", "no_text_layer"))
    return held, cells


def _pdf(content: bytes, font: bytes = b"", extra: bytes = b"") -> bytes:
    fonts = b"/Resources << /Font << /F1 5 0 R >> >>" if font else b""
    return (
        b"%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        b"3 0 obj << /Type /Page /Parent 2 0 R /Contents 4 0 R " + fonts + b" >> endobj\n"
        b"4 0 obj << /Length 1 >>\nstream\n"
        + content
        + b"\nendstream endobj\n"
        + (b"5 0 obj << " + font + b" >> endobj\n" if font else b"")
        + extra
        + b"%%EOF\n"
    )


def self_test(base: CourseDocument) -> None:
    import dataclasses

    simple = b"/Type /Font /Subtype /Type1 /BaseFont /Helvetica"
    planted = {
        "file:text": _pdf(b"BT /F1 12 Tf (Plain words) Tj ET", simple),
        "file:scan": _pdf(b"q 1 0 0 1 0 0 cm /Im1 Do Q"),
        "file:glyph": _pdf(b"BT /F1 12 Tf <00010002> Tj ET", b"/Type /Font /Subtype /Type0"),
        # The page only invokes a form; the text is inside it, where the extractor does not look.
        "file:form": _pdf(
            b"/Fm1 Do",
            simple,
            b"6 0 obj << /Type /XObject /Subtype /Form /Length 1 >>\nstream\n"
            b"BT /F1 12 Tf (Inside a form) Tj ET\nendstream endobj\n",
        ),
    }
    files = tuple(
        CourseFile(id=key, title="x.pdf", canvas_path="/x", filename="x.pdf") for key in planted
    )
    held, cells = reread(dataclasses.replace(base, files=files), MappingFileSource(planted))
    # What D30 does with the two files it does not report: nothing before item 106, ask from it on.
    silent = "asked" if hasattr(DetectorResult, "questions") else "nothing_about_text"
    want = [
        (".pdf", "no_text_found", "no_text_layer"),
        (".pdf", "fonts_without_a_map", silent),
        (".pdf", "no_text_found", silent),
    ]
    if held != 4 or cells != want:
        raise SystemExit(f"self-test: planted files landed in {cells}, not {want}")
    if reason_code("a reason no code covers") != "other":
        raise SystemExit("self-test: an unknown reason was given a code")


def counts_only(value: Any) -> None:
    allowed = {*REASONS, "other", "unknown", "text_was_read", *VERDICTS, *TEXT_EXTENSIONS}
    keys = {"courses", "total", "recorded", "reread", "files", "course", "no_cached_document"}
    if isinstance(value, dict):
        for name, item in value.items():
            if name not in keys and not set(name.split("|")) <= allowed:
                raise SystemExit("counts-only: a key that is not a known code")
            counts_only(item)
    elif isinstance(value, list):
        for item in value:
            counts_only(item)
    elif not isinstance(value, int) or isinstance(value, bool):
        raise SystemExit("counts-only: a value that is not a count")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, help="the run's id, or how it starts")
    args = parser.parse_args()
    paths = DataPaths(get_settings().data_dir)
    root = paths.resolve("runs")
    runs = [item for item in root.iterdir() if item.is_dir() and item.name.startswith(args.run)]
    if len(runs) != 1:
        raise SystemExit(f"{len(runs)} runs start with that id")

    documents: dict[str, CourseDocument] = {}
    for path in sorted(paths.resolve("cache", "courses").glob("*/*.json"), key=_modified):
        document = CourseDocument.from_json(path.read_text(encoding="utf-8"))
        documents[str(document.course.id)] = document
    self_test(next(iter(documents.values())))

    courses: list[dict[str, Any]] = []
    totals: dict[str, Counter[str]] = {"recorded": Counter(), "reread": Counter()}
    files = 0
    missing = 0
    for number, path in enumerate(sorted(runs[0].glob("courses/*/review.json")), start=1):
        review = json.loads(path.read_text(encoding="utf-8"))
        cached = documents.get(str(review["course"]["id"]))
        if cached is None:
            missing += 1
            continue
        extensions = {item.id: item.extension for item in cached.files}
        was = table(recorded(review, extensions))
        held, cells = reread(cached, export_file_source(cached, paths))
        now = table(cells)
        files += held
        totals["recorded"].update(was)
        totals["reread"].update(now)
        courses.append({"course": number, "files": held, "recorded": was, "reread": now})
    report = {
        "courses": courses,
        "no_cached_document": missing,
        "total": {"files": files, **{key: dict(sorted(v.items())) for key, v in totals.items()}},
    }
    counts_only(report)
    json.dump(report, sys.stdout, indent=1)
    print()
    return 0


def _modified(path: Any) -> tuple[float, str]:
    return path.stat().st_mtime, path.name


if __name__ == "__main__":
    raise SystemExit(main())
