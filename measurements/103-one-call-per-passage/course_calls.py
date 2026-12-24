"""Calls a course costs, one row at a time and one call per passage (item 103). No model is called.

Run inside an image built from this branch, the app's data volume mounted read-only, no network:

    docker run --rm -i --network none ... sightline-item103:dev python - 1 < course_calls.py

The argument is a course's ordinal (the cache directories in sorted order); without one, how many
there are. Each course's newest cached document, with the scopes and keyword terms the packs ship.
``per_row`` is each row's distinct passage texts (item 81 asks a text once), before any stop (item
101) or template sharing (102). ``per_passage`` is the distinct texts any row reads: one combined
call each. ``bodies`` reads no Word or PDF file, ``files`` reads them as the batch does.

Self-test, both directions, on each course: one row alone costs the same either way, and a row
asked twice doubles ``per_row`` and leaves ``per_passage`` alone. Counts only.
"""

from __future__ import annotations

import dataclasses
import json
import sys

from sightline.config import get_settings
from sightline.detect.sources import export_file_source
from sightline.extract.base import Corpus
from sightline.extract.runner import RowExtractor
from sightline.model import CourseDocument
from sightline.promptset.core import PACKS, routed_requests
from sightline.promptset.pilot import course_files
from sightline.rubric.shipped import shipped_pack


def scoped_requests(pack_id: str) -> list:
    scope = {item.code: item.scope for item in shipped_pack(pack_id).rendered_criteria()}
    return [
        dataclasses.replace(request, scope=scope[request.criterion])
        for request in routed_requests((pack_id,)).values()
    ]


def count(document: CourseDocument, requests: list, files) -> dict[str, int]:
    read = [
        {p.text for p in Corpus(document, RowExtractor(request), files=files).passages()}
        for request in requests
    ]
    return {"per_row": sum(map(len, read)), "per_passage": len(set().union(*read))}


def main() -> None:
    paths = get_settings().paths
    found = course_files(paths)
    if len(sys.argv) < 2:
        print(len(found))
        return
    ordinal = int(sys.argv[1])
    document = CourseDocument.from_json(paths.resolve(found[ordinal - 1]).read_text("utf-8"))
    requests = scoped_requests(PACKS[0])
    alone, twice = count(document, requests[:1], None), count(document, requests[:1] * 2, None)
    if alone["per_row"] != alone["per_passage"]:
        raise SystemExit("self-test: one row alone must cost the same either way")
    if twice != {"per_row": 2 * alone["per_row"], "per_passage": alone["per_passage"]}:
        raise SystemExit("self-test: a row asked twice was not counted twice, once")
    source = export_file_source(document, paths)
    report: dict[str, object] = {"course": ordinal, "self_test_rows_read": alone["per_row"]}
    for pack_id in PACKS:
        wanted = scoped_requests(pack_id)
        report[pack_id] = {
            "bodies": count(document, wanted, None),
            "files": count(document, wanted, source),
        }
    print(json.dumps(report))


if __name__ == "__main__":
    main()
