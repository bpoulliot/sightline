"""Calls per course before and after item 95, on the synthetic sample course. Counts only.

    uv run python measurements/95-documents/calls.py > measurements/95-documents/calls.json

Before: the requests as origin/main built them before item 95 (only the rows bound to a locating
capability read Word and PDF files, and read all of them). After: every routed row reads the files
its pack terms send it. Two runs of the sample course: as the bundle (which carries no bytes, as no
bundle does) and with the synthetic text ``tests/test_row_documents.py`` gives its three files.
Per row: the passages it is asked about, and the files it reads and does not ask. Every check runs,
as in the batch. No model is called; the count is ``sightline.batch.pipeline.estimated_calls``.

Self-test, both directions, before anything is reported: the bundle must show no change (no bytes,
so no file can be read), and with files the after count must differ from the before count.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tests"))

from sightline.acquire.bundle import load_bundle  # noqa: E402
from sightline.batch.pipeline import estimated_calls, passages_by_row  # noqa: E402
from sightline.detect.sources import MappingFileSource  # noqa: E402
from sightline.extract.base import Corpus  # noqa: E402
from sightline.extract.runner import RowExtractor  # noqa: E402
from test_row_documents import REFERENCE, RSI, SAMPLE_FILES, _requests  # noqa: E402


def measure() -> dict[str, object]:
    document = load_bundle(REPO / "examples" / "sample-course")
    out: dict[str, object] = {"course": "examples/sample-course", "packs": {}}
    for pack_id in (RSI, REFERENCE):
        report: dict[str, object] = {}
        for label, files in (("bundle", None), ("with_files", MappingFileSource(SAMPLE_FILES))):
            before = list(
                _requests(pack_id, document, files=files, terms=False, every_check=True).values()
            )
            after = list(_requests(pack_id, document, files=files, every_check=True).values())
            rows = {}
            for _b, a, nb, na in zip(
                before,
                after,
                passages_by_row(document, before, files=files),
                passages_by_row(document, after, files=files),
                strict=True,
            ):
                corpus = Corpus(document, RowExtractor(a), files=files)
                read = sorted(
                    {p.artifact.title for p in corpus.passages() if p.artifact.kind.value == "file"}
                )
                rows[a.criterion] = {
                    "passages_before": nb,
                    "passages_after": na,
                    "files_read": read,
                    "files_not_asked": sorted(item.title for item, _ in corpus.not_asked),
                    "files_unreadable": len(corpus.unreadable),
                }
            report[label] = {
                "calls_before": estimated_calls(document, before, files=files),
                "calls_after": estimated_calls(document, after, files=files),
                "routed_rows": len(after),
                "rows": rows,
            }
        out["packs"][pack_id] = report
    return out


def self_test(result: dict[str, object]) -> None:
    for pack_id, report in result["packs"].items():
        bundle, with_files = report["bundle"], report["with_files"]
        if bundle["calls_before"] != bundle["calls_after"]:
            raise SystemExit(f"self-test: {pack_id} bundle changed with no bytes to read")
        if with_files["calls_before"] == with_files["calls_after"]:
            raise SystemExit(f"self-test: {pack_id} with files shows no change; the probe is blind")


if __name__ == "__main__":
    measured = measure()
    self_test(measured)
    print(json.dumps(measured, indent=2, sort_keys=True))
