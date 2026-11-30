"""Item 59: what a directory of Canvas exports carries, per collection and per field.

    python -I survey.py --bundle <examples/sample-course> --exports <dir> --out <dir>

**Standard library only**, like ``cc_export.py``: it runs in a bare container over a private sample
mounted read-only. It writes one JSON record per course (``course-NN.json``, numbered 1..N in
sorted filename order) and one ``aggregate.json``. A record holds counts only: no course name, no
title, no identifier, no body. The aggregate is the only file meant to leave the run directory.

**It refuses to report unless its self-test passes in both directions** (:func:`self_test`): a
synthetic export carrying every collection must read every collection present, and the same export
with one collection's carrier removed must read that collection as not present while the others
stay present. A reader that reports "present" for everything, or "absent" for everything, fails
one half or the other.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cc_export as cc  # noqa: E402 -- the path insert above is what makes it importable

#: Collections whose carrier lives inside another's, so dropping the outer one drops them too.
DEPENDENT: dict[str, set[str]] = {"course": {"tabs"}, "pages": {"front_page"}}


class SelfTestFailed(RuntimeError):
    """The reader did not tell present from absent. Nothing it says about the sample counts."""


def self_test(bundle: Path) -> list[str]:
    """Both directions, over the synthetic sample course. Returns the lines it checked."""
    checked: list[str] = []
    with tempfile.TemporaryDirectory() as scratch:
        full = cc.read_export(cc.build_export(bundle, Path(scratch) / "full.imscc"))
        missing = [name for name in cc.COLLECTIONS if full.state(name) != "present"]
        if missing:
            raise SelfTestFailed(f"a full synthetic export read these as not present: {missing}")
        checked.append(f"full synthetic export: {len(cc.COLLECTIONS)} of 14 collections present")

        for name in cc.COLLECTIONS:
            path = cc.build_export(bundle, Path(scratch) / f"no-{name}.imscc", drop={name})
            read = cc.read_export(path)
            if read.state(name) == "present":
                raise SelfTestFailed(f"dropping {name} still read it as present")
            collateral = {name} | DEPENDENT.get(name, set())
            others = [
                other
                for other in cc.COLLECTIONS
                if other not in collateral and read.state(other) != "present"
            ]
            if others:
                raise SelfTestFailed(f"dropping {name} also lost {others}")
            checked.append(f"drop {name}: read {read.state(name)}, the rest present")

        empty_zip = Path(scratch) / "empty.imscc"
        with zipfile.ZipFile(empty_zip, "w"):
            pass
        nothing = cc.read_export(empty_zip)
        present = [name for name in cc.COLLECTIONS if nothing.state(name) == "present"]
        if present:
            raise SelfTestFailed(f"an empty archive read these as present: {present}")
        checked.append("empty archive: every collection not present")

        # A field the format does not carry must count zero, and one it carries must not.
        coverage = field_coverage(full)
        if coverage["discussions"]["posted_at"][0] != 0:
            raise SelfTestFailed("posted_at is not in an export, yet the reader counted it")
        if coverage["assignments"]["due_at"][0] == 0:
            raise SelfTestFailed("due_at is in the export, yet the reader counted none")
        checked.append("field coverage: absent field reads 0, carried field reads > 0")
    return checked


def _get(payload: Any, dotted: str) -> Any:
    value = payload
    for part in dotted.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def _has(value: Any) -> bool:
    return value is not None and value != "" and value != []


def field_coverage(read: cc.ExportRead) -> dict[str, dict[str, tuple[int, int]]]:
    """``collection -> field -> (items with a value, items)`` for every field in FIELD_MAP."""
    result: dict[str, dict[str, tuple[int, int]]] = {}
    for name, fields in cc.FIELD_MAP.items():
        if name == "course":
            items = [read.course] if read.course else []
        elif name == "syllabus":
            items = [read.course] if "syllabus_body" in read.course else []
        else:
            items = read.collections[name].items
        if name == "discussions":
            items = items + read.collections["announcements"].items
        per_field: dict[str, tuple[int, int]] = {}
        for dotted in fields:
            if name == "modules" and dotted.startswith("items."):
                rows = [row for module in items for row in module.get("items") or ()]
                hits = sum(1 for row in rows if _has(_get(row, dotted[len("items.") :])))
                per_field[dotted] = (hits, len(rows))
            elif name == "pages" and dotted == "body":
                hits = sum(1 for body in read.page_bodies.values() if body.strip())
                per_field[dotted] = (hits, len(read.page_bodies))
            elif name == "files" and dotted == "bytes":
                hits = sum(1 for size in read.documents.values() if size)
                per_field[dotted] = (hits, len(read.documents))
            else:
                hits = sum(1 for item in items if _has(_get(item, dotted)))
                per_field[dotted] = (hits, len(items))
        result[name] = per_field
    return result


def record(index: int, path: Path) -> dict[str, Any]:
    """Counts only. Never a name, a title, an identifier or a body."""
    with zipfile.ZipFile(path) as archive:
        members = [info for info in archive.infolist() if not info.is_dir()]
        read = cc.read_export(archive)
        return {
            "course": index,
            "members": len(members),
            "uncompressed_bytes": sum(info.file_size for info in members),
            "has_course_id": bool(read.course.get("id")),
            "states": {name: read.state(name) for name in cc.COLLECTIONS},
            "counts": {name: len(read.collections[name].items) for name in cc.COLLECTIONS},
            "fields": field_coverage(read),
            "module_item_types": dict(
                Counter(
                    row.get("type") or "?"
                    for module in read.collections["modules"].items
                    for row in module.get("items") or ()
                )
            ),
            "tab_ids_unmapped": sum(
                1 for tab in read.collections["tabs"].items if tab["label"] is None
            ),
            "tabs_external": sum(
                1 for tab in read.collections["tabs"].items if tab["type"] == "external"
            ),
            "extras": dict(read.extras),
        }


def aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    collections: dict[str, Any] = {}
    for name in cc.COLLECTIONS:
        states = Counter(entry["states"][name] for entry in records)
        collections[name] = {
            "carrier": cc.CARRIER[name],
            "courses_present": states.get("present", 0),
            "courses_empty": states.get("empty", 0),
            "courses_absent": states.get("absent", 0),
            "items": sum(entry["counts"][name] for entry in records),
        }
    fields: dict[str, Any] = {}
    for name, mapping in cc.FIELD_MAP.items():
        fields[name] = {}
        for dotted, (relation, where) in mapping.items():
            hits = sum(entry["fields"][name][dotted][0] for entry in records)
            total = sum(entry["fields"][name][dotted][1] for entry in records)
            courses = sum(1 for entry in records if entry["fields"][name][dotted][0])
            fields[name][dotted] = {
                "relation": relation,
                "export_carrier": where,
                "items_with_value": hits,
                "items": total,
                "courses_with_value": courses,
            }
    extras: Counter[str] = Counter()
    extra_courses: Counter[str] = Counter()
    for entry in records:
        for key, value in entry["extras"].items():
            extras[key] += value
            if value:
                extra_courses[key] += 1
    item_types: Counter[str] = Counter()
    for entry in records:
        item_types.update(entry["module_item_types"])
    return {
        "courses": len(records),
        "courses_with_course_id": sum(1 for entry in records if entry["has_course_id"]),
        "members": sum(entry["members"] for entry in records),
        "uncompressed_bytes": sum(entry["uncompressed_bytes"] for entry in records),
        "collections": collections,
        "fields": fields,
        "module_item_types": dict(sorted(item_types.items())),
        "tabs_without_label": sum(entry["tab_ids_unmapped"] for entry in records),
        "tabs_external": sum(entry["tabs_external"] for entry in records),
        "extras": {
            key: {"total": extras[key], "courses": extra_courses[key]} for key in sorted(extras)
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--exports", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--self-test-only", action="store_true")
    args = parser.parse_args(argv)

    try:
        checked = self_test(args.bundle)
    except SelfTestFailed as failure:
        print(f"SELF-TEST FAILED, refusing to report: {failure}", file=sys.stderr)
        return 2
    for line in checked:
        print(f"self-test ok: {line}")
    if args.self_test_only:
        return 0
    if args.exports is None or args.out is None:
        parser.error("--exports and --out are required unless --self-test-only")

    archives = sorted(path for path in args.exports.iterdir() if path.suffix in {".zip", ".imscc"})
    args.out.mkdir(parents=True, exist_ok=True)
    records = []
    for index, path in enumerate(archives, start=1):
        entry = record(index, path)
        (args.out / f"course-{index:02d}.json").write_text(json.dumps(entry, indent=1) + "\n")
        records.append(entry)
        print(f"course {index:02d}: {entry['members']} members read", flush=True)
    summary = aggregate(records)
    summary["self_test"] = checked
    (args.out / "aggregate.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"wrote {len(records)} course records and aggregate.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
