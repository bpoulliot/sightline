"""Quotes the keyword filter keeps and loses, on the pilot courses' Word and PDF files (item 95).

Run inside an image built from this branch, with the app's data volume mounted read-only at /data
and ``OLLAMA_BASE_URL`` set, by reading this file on stdin (the image carries no measurements/):

    docker run --rm -i ... sightline:candidate \
        python - --model <model> [--dry-run] < pilot_documents.py

THE SAMPLE (rule ``docs-1``). The courses of item 89's pilot set
(``runs/prompt-set/pilot/set.json``, in its order). In each, every passage of every Word and PDF
file whose text is readable, ranked by ``sha256(<cache file path> NUL <file id> NUL <part>)``, a
hash of identifiers and never of text; the first :data:`PER_COURSE`. Each sampled passage is asked
of every routed RSI row, alone: the row pass's corpus is restricted to it on the read side
(:class:`OnePassage`), so its prompt is the one the batch sends for that passage. The filter decides
per file, from the file's whole name and text.

WHAT IS ASKED, AND WHY BOTH. Each (row, file) pair is asked with the filter **off**, through the
shipped row pass (``answer_request``: thinking pinned by capability, no kept answers). The filter's
decision for the pair is computed apart, by the shipped rule, from the row's terms. A quote verified
in a pair the filter sends is **kept**; one in a pair it skips is **lost**. The filter's decision is
deterministic, so one run classifies every quote; run-to-run variation moves how many quotes there
are, not which side of the filter they fall on.

THE REPORT IS COUNTS ONLY, by course ordinal and row code: never a file name, a title or a quote.
Nothing is written to the data volume.

SELF-TEST, BOTH DIRECTIONS, before any call: a synthetic file named for a row's term is sent to
that row, one matching no term is not, and with the filter off both are sent. The report is
checked for counts only by :func:`counts_only` before it is printed.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import hashlib
import io
import json
import sys
import time
import zipfile

from sightline.config import get_settings
from sightline.detect.doctext import TEXT_EXTENSIONS
from sightline.detect.sources import MappingFileSource, export_file_source
from sightline.extract import runner
from sightline.extract.base import Corpus, file_text
from sightline.extract.runner import RowExtractor, answer_request
from sightline.llm.client import OllamaClient
from sightline.model import CourseDocument, CourseFile
from sightline.paths import DataPaths
from sightline.promptset.core import routed_requests

RULE = "docs-1"
PER_COURSE = 3

#: The one passage the row pass may read, as ``(file id, part)``; set before each call.
CHOSEN: list[tuple[str, int]] = []


class OnePassage(Corpus):
    """The shipped corpus, yielding only the chosen passage. A read-side patch, writing nothing."""

    def passages(self):  # type: ignore[no-untyped-def]
        for passage in super().passages():
            if (passage.artifact.id, passage.part) in CHOSEN:
                yield passage


PACK = "uccs-oscqr-rsi"
SET_FILE = ("runs", "prompt-set", "pilot", "set.json")


def rank(course_file: str, file_id: str) -> str:
    return hashlib.sha256(f"{course_file}\0{file_id}".encode()).hexdigest()


def only_file(document: CourseDocument, item: CourseFile) -> CourseDocument:
    """The course reduced to one file: the row pass reads that file and nothing else."""
    return dataclasses.replace(
        document,
        syllabus=None,
        modules=(),
        pages=(),
        assignments=(),
        quizzes=(),
        discussions=(),
        announcements=(),
        files=(item,),
        embeds=(),
        outcomes=(),
    )


def sent(request, document: CourseDocument, files) -> bool:  # type: ignore[no-untyped-def]
    """Whether the shipped filter sends the document's one file to this row."""
    corpus = Corpus(document, RowExtractor(request), files=files)
    return any(True for _ in corpus.passages())


def self_test(requests, base: CourseDocument) -> None:  # type: ignore[no-untyped-def]
    """The filter decision, both directions, on synthetic files in a reduced real course."""
    request = requests["1"]
    named = CourseFile(id="file:st1", title="Syllabus.docx", canvas_path="/x", filename="S.docx")
    other = CourseFile(id="file:st2", title="Chapter.docx", canvas_path="/x", filename="C.docx")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
            'wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Plain words.</w:t></w:r></w:p>'
            "</w:body></w:document>",
        )
    files = MappingFileSource({"file:st1": buffer.getvalue(), "file:st2": buffer.getvalue()})
    if not sent(request, only_file(base, named), files):
        raise SystemExit("self-test: a file named for a term was not sent")
    if sent(request, only_file(base, other), files):
        raise SystemExit("self-test: a file matching no term was sent")
    if not sent(dataclasses.replace(request, terms=()), only_file(base, other), files):
        raise SystemExit("self-test: with the filter off a file was not sent")


def counts_only(value, key: str = "") -> None:  # type: ignore[no-untyped-def]
    """Refuse anything but counts, row codes and the run's identity (no file name, no text)."""
    if isinstance(value, dict):
        for name, item in value.items():
            if not (name.isdigit() or name.replace("_", "").isalpha()):
                raise SystemExit(f"counts-only: key {name!r}")
            counts_only(item, name)
    elif isinstance(value, list):
        for item in value:
            counts_only(item, key)
    elif isinstance(value, str):
        if key not in {"rule", "pack", "model", "model_digest"}:
            raise SystemExit(f"counts-only: a string under {key!r}")
    elif not isinstance(value, int | float) or isinstance(value, bool):
        raise SystemExit(f"counts-only: {type(value).__name__} under {key!r}")


def sample(paths: DataPaths) -> list[tuple[int, CourseDocument, CourseFile, int]]:
    """Per pilot-set course, the first :data:`PER_COURSE` document passages by rule ``docs-1``."""
    payload = json.loads(paths.resolve(*SET_FILE).read_text(encoding="utf-8"))
    probe = RowExtractor(dataclasses.replace(next(iter(_requests().values())), terms=()))
    chosen = []
    for ordinal, course in enumerate(payload["courses"], start=1):
        course_file = course["file"]
        document = CourseDocument.from_json(paths.resolve(course_file).read_text(encoding="utf-8"))
        source = export_file_source(document, paths)
        keyed = []
        for item in document.files:
            if item.extension not in TEXT_EXTENSIONS or not file_text(source, item).readable:
                continue
            for passage in Corpus(only_file(document, item), probe, files=source).passages():
                keyed.append((rank(course_file, f"{item.id}\0{passage.part}"), item, passage.part))
        for _, item, part in sorted(keyed, key=lambda entry: entry[0])[:PER_COURSE]:
            chosen.append((ordinal, document, item, part))
    return chosen


def _requests():  # type: ignore[no-untyped-def]
    return {
        key.split(":", 1)[1]: request
        for key, request in routed_requests([PACK]).items()
        if key.startswith(f"{PACK}:")
    }


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    paths = settings.paths
    requests = _requests()
    chosen = sample(paths)
    self_test(requests, chosen[0][1])
    calls = len(chosen) * len(requests)
    print(
        f"rule {RULE}: {len(chosen)} passage(s) in {len({(o, i.id) for o, _, i, _ in chosen})} "
        f"file(s), {len(requests)} rows, {calls} calls at most",
        file=sys.stderr,
        flush=True,
    )
    if args.dry_run:
        return 0
    runner.Corpus = OnePassage  # the read side only; the row pass is otherwise the shipped one
    rows: dict[str, dict[str, int]] = {
        code: {
            "pairs_sent": 0,
            "pairs_skipped": 0,
            "kept": 0,
            "lost": 0,
            "discarded": 0,
            "unanswered": 0,
        }
        for code in requests
    }
    async with OllamaClient(
        settings.ollama_base_url,
        concurrency=1,
        context_tokens=settings.ollama_context_tokens,
        timeout=settings.ollama_timeout_seconds,
    ) as client:
        card = await client.card(args.model)
        digest = await client.digest(args.model)
        started = time.time()
        made = 0
        by_course: dict[int, dict[str, int]] = {}
        for number, (ordinal, document, item, part) in enumerate(chosen, start=1):
            reduced = only_file(document, item)
            source = export_file_source(document, paths)
            per_course = by_course.setdefault(
                ordinal, {"course": ordinal, "passages": 0, "sent_to_rows": 0, "kept": 0, "lost": 0}
            )
            per_course["passages"] += 1
            CHOSEN[:] = [(item.id, part)]
            for code, request in requests.items():
                goes = sent(request, reduced, source)
                off = dataclasses.replace(request, terms=())
                answered = await answer_request(off, reduced, client, card, files=source)
                result = answered.result
                made += result.made
                quotes = len(result.evidence)
                row = rows[code]
                row["pairs_sent" if goes else "pairs_skipped"] += 1
                row["kept" if goes else "lost"] += quotes
                row["discarded"] += len(result.discarded)
                row["unanswered"] += result.passages - result.answered
                per_course["sent_to_rows"] += int(goes)
                per_course["kept" if goes else "lost"] += quotes
            print(
                f"{time.strftime('%H:%M:%S')} passage {number} of {len(chosen)} done, {made} "
                f"calls made, {round(time.time() - started)} s",
                file=sys.stderr,
                flush=True,
            )
        courses = list(by_course.values())
    report = {
        "rule": RULE,
        "per_course": PER_COURSE,
        "pack": PACK,
        "model": card.name,
        "model_digest": digest,
        "context_tokens": settings.ollama_context_tokens,
        "calls_made": made,
        "seconds": round(time.time() - started),
        "rows": rows,
        "courses": courses,
        "totals": {
            "kept": sum(row["kept"] for row in rows.values()),
            "lost": sum(row["lost"] for row in rows.values()),
            "pairs_sent": sum(row["pairs_sent"] for row in rows.values()),
            "pairs_skipped": sum(row["pairs_skipped"] for row in rows.values()),
        },
    }
    counts_only(report)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
