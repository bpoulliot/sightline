"""Item 59: per detector and extractor, what it reads, and whether export-only input carries it.

    uv run python measurements/59-export-only/analysis.py --aggregate <runs dir>/aggregate.json \
        --out measurements/59-export-only/results.json

Three measurements, all on synthetic input or on the survey's aggregate counts:

1. **Reads, from code.** Each registered detector and extractor is parsed (``ast``), with every
   function and class it reaches inside ``sightline`` followed by name, and the model fields it
   touches are collected. A field counts as read when it is an attribute access whose name is a
   field of a model class behind a collection the detector declares. Static, so it over-reads
   rather than under-reads: a field named on a branch that never runs still counts.
2. **Parity.** ``examples/sample-course`` is written as a Canvas-style export
   (``cc_export.build_export``), read back by the export-only reader, normalized by
   :func:`sightline.acquire.normalize`, and every detector is run on it and on the ``--bundle``
   document. Extractors are compared by what they would send: the exact prompt list for every
   passage. No model host is contacted; identical prompts are identical inputs for any transport,
   recorded or live.
3. **Verdict.** Reads (1) are joined with the survey's per-field coverage over the private sample to
   say, per detector, whether it would run on export-only input, run with a named gap, or report
   ``NOT_EXAMINED``.

The self-test (:func:`self_test`) must pass first or nothing is written: the reads collector has to
find a field a detector is known to read and must not find one it is known not to, and the parity
comparison has to report a planted difference and report none for a document against itself.
"""

from __future__ import annotations

import argparse
import ast
import dataclasses
import inspect
import json
import sys
import tempfile
import textwrap
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cc_export as cc  # noqa: E402 -- the path insert above is what makes it importable

from sightline import model  # noqa: E402
from sightline.acquire import load_bundle, normalize  # noqa: E402
from sightline.acquire.canvas_api import Collection, CourseBodies, CourseIndex  # noqa: E402
from sightline.detect import registry as detector_registry  # noqa: E402
from sightline.detect import run_detectors  # noqa: E402
from sightline.extract import registry as extractor_registry  # noqa: E402
from sightline.extract.base import Corpus, prompt_for  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
SAMPLE = REPO / "examples" / "sample-course"

#: Collection name -> the model classes a detector reading it can be handed.
MODELS: dict[str, tuple[type, ...]] = {
    "syllabus": (model.Syllabus,),
    "pages": (model.Page,),
    "assignments": (model.Assignment,),
    "quizzes": (model.Quiz,),
    "discussions": (model.Discussion,),
    "announcements": (model.Discussion,),
    "files": (model.CourseFile,),
    "modules": (model.Module, model.ModuleItem),
    "outcomes": (model.CourseOutcome,),
    "tabs": (model.NavigationTab,),
    "assignment_groups": (model.AssignmentGroup,),
    "rubrics": (model.RubricSummary,),
    "embeds": (model.Embed,),
}

#: ``(collection, model field) -> FIELD_MAP field`` where the names differ. Everything else maps
#: to itself. A model field mapped to ``None`` is derived by Sightline, not read from Canvas.
TO_EXPORT_FIELD: dict[tuple[str, str], str | None] = {
    ("pages", "body_html"): "body",
    ("pages", "slug"): "url",
    ("syllabus", "body_html"): "syllabus_body",
    ("assignments", "body_html"): "description",
    ("assignments", "title"): "name",
    ("assignments", "canvas_id"): "id",
    ("assignments", "has_rubric"): "rubric",
    ("assignments", "rubric_title"): "rubric_settings.title",
    ("quizzes", "body_html"): "description",
    ("quizzes", "canvas_id"): "id",
    ("discussions", "body_html"): "message",
    ("discussions", "canvas_id"): "id",
    ("discussions", "graded"): "assignment_id",
    ("discussions", "due_at"): "assignment.due_at",
    ("discussions", "reply_count"): "discussion_subentry_count",
    ("files", "title"): "display_name",
    ("files", "content_type"): "content-type",
    ("files", "local_path"): "bytes",
    ("files", "canvas_id"): "id",
    ("files", "extension"): "filename",
    ("modules", "title"): "name",
    ("modules", "canvas_id"): "id",
    ("modules", "item_type"): "items.type",
    ("modules", "target_id"): "items.content_id",
    ("modules", "external_url"): "items.external_url",
    ("modules", "completion_requirement"): "items.completion_requirement",
    ("modules", "indent"): "items.indent",
    ("modules", "module_id"): None,
    ("modules", "items"): "items.id",
    ("modules", "prerequisite_module_ids"): "prerequisite_module_ids",
    ("rubrics", "criteria_count"): "data",
    ("rubrics", "free_form_comments"): "free_form_criterion_comments",
    ("outcomes", "group"): "outcome_group.title",
    ("outcomes", "title"): "outcome.title",
    ("outcomes", "description"): "outcome.description",
    ("outcomes", "display_name"): "outcome.display_name",
    ("outcomes", "canvas_id"): "outcome.id",
    ("assignment_groups", "name"): "name",
    ("course", "end_at"): "end_at",
}

#: Model fields every artifact has that are Sightline's own bookkeeping, or the deep link (which
#: item 59's third question answers separately), rather than something read from Canvas.
BOOKKEEPING = {
    "kind",
    "id",
    "canvas_path",
    "link_exact",
    "body_source",
    "module_path",
    "container_id",
    "sha256",
}
#: Collections whose artifacts carry a body a survey's ``bodies()`` can hand out.
BODY_COLLECTIONS = {"syllabus", "pages", "assignments", "quizzes", "discussions", "announcements"}
#: Embeds are derived from bodies, so what an embed detector reads is the bodies.
DERIVED_COLLECTIONS = {"embeds"}

COURSE_FIELDS = {field.name for field in dataclasses.fields(model.CourseInfo)}


# ---------------------------------------------------------------------------------------------
# 1. Reads, from code
# ---------------------------------------------------------------------------------------------


def _source_tree(obj: Any) -> ast.AST | None:
    try:
        return ast.parse(textwrap.dedent(inspect.getsource(obj)))
    except (OSError, TypeError, SyntaxError):
        return None


def _followable(value: Any) -> bool:
    module = getattr(value, "__module__", "") or ""
    if not module.startswith(("sightline.detect", "sightline.extract")):
        return False
    if module in {"sightline.detect.base", "sightline.extract.base"} and value.__name__ in {
        "Detector",
        "Extractor",
        "Survey",
        "Corpus",
        "Finding",
        "Location",
        "DetectorResult",
    }:
        return False
    return inspect.isfunction(value) or inspect.isclass(value)


def code_reads(cls: type, *, extra: Iterable[Any] = ()) -> tuple[set[str], set[str]]:
    """``(attribute names, survey/corpus accessors)`` reachable from ``cls``'s own code."""
    attributes: set[str] = set()
    accessors: set[str] = set()
    queue: list[Any] = [cls, *extra]
    queue += [base for base in cls.__mro__[1:] if _followable(base)]
    seen: set[int] = set()
    while queue:
        obj = queue.pop()
        if id(obj) in seen:
            continue
        seen.add(id(obj))
        tree = _source_tree(obj)
        if tree is None:
            continue
        namespace = vars(sys.modules[obj.__module__])
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute):
                attributes.add(node.attr)
                if isinstance(node.value, ast.Name) and node.value.id in {"survey", "corpus"}:
                    accessors.add(node.attr)
            elif isinstance(node, ast.Name):
                value = namespace.get(node.id)
                if value is not None and _followable(value):
                    queue.append(value)
    return attributes, accessors


def fields_read(collections: Iterable[str], attributes: set[str], accessors: set[str]) -> dict:
    """``collection -> sorted FIELD_MAP fields`` this code reads, plus course-level fields."""
    result: dict[str, list[str]] = {}
    body_accessors = {"bodies", "parse", "passages"}
    for collection in collections:
        if collection in DERIVED_COLLECTIONS:
            result[collection] = ["(derived from bodies)"]
            continue
        names: set[str] = set()
        for cls in MODELS.get(collection, ()):
            for field in dataclasses.fields(cls):
                if field.name in BOOKKEEPING:
                    continue
                # Files and modules carry no body; the name is read for another collection.
                if field.name == "body_html" and collection in {"files", "modules"}:
                    continue
                if field.name in attributes:
                    names.add(field.name)
        if collection == "files" and "extension" in attributes:
            names.add("extension")
        if collection == "files" and "read" in accessors:
            names.add("local_path")
        if collection in BODY_COLLECTIONS and accessors & body_accessors:
            names.add("body_html")
        mapped = set()
        for name in names:
            target = TO_EXPORT_FIELD.get((collection, name), name)
            if target is None:
                continue
            if collection == "modules" and name in {"position", "published", "title"}:
                mapped.add(target)
                mapped.add(f"items.{name}")
                continue
            if collection == "announcements":
                target = TO_EXPORT_FIELD.get(("discussions", name), name)
            mapped.add(target)
        result[collection] = sorted(mapped)
    if "course" in accessors or "course_location" in accessors:
        # ``id`` and ``name`` are also every tab's and group's, so they say nothing on their own.
        course = sorted(name for name in COURSE_FIELDS & attributes - {"id", "name"})
        if course:
            result["course"] = course
    return result


def _field_map_entry(collection: str, field: str) -> tuple[str, str] | None:
    key = "discussions" if collection == "announcements" else collection
    return cc.FIELD_MAP.get(key, {}).get(field)


# ---------------------------------------------------------------------------------------------
# 2. Parity on the synthetic course
# ---------------------------------------------------------------------------------------------


def export_document(
    archive: Path, *, rewrite: bool, embedded_assignments: bool = False
) -> model.CourseDocument:
    """The throwaway ``--export`` path: archive -> API-shaped payloads -> the real normalizer."""
    read = cc.read_export(archive, embedded_assignments=embedded_assignments)
    course = dict(read.course)
    course_id = str(course.get("id") or "")
    if rewrite:
        course["syllabus_body"] = cc.rewrite_links(course.get("syllabus_body"), course_id)
    collections: dict[str, Collection] = {}
    for name in (
        "tabs",
        "assignment_groups",
        "rubrics",
        "modules",
        "pages",
        "assignments",
        "quizzes",
        "discussions",
        "announcements",
        "files",
        "outcomes",
    ):
        collected = read.collections[name]
        items = []
        for item in collected.items:
            item = dict(item)
            for key in ("description", "message"):
                if rewrite and item.get(key):
                    item[key] = cc.rewrite_links(item[key], course_id)
            items.append(item)
        if name == "discussions":
            items += [dict(item) for item in read.collections["announcements"].items]
        if not collected.carrier and name != "discussions":
            state = model.ExaminationState.ABSENT
        else:
            state = model.ExaminationState.OK if items else model.ExaminationState.EMPTY
        collections[name] = Collection(
            name=name,
            items=tuple(items),
            examination=model.Examination(
                collection=name,
                state=state,
                examined=len(items),
                source=model.Source.EXPORT,
                endpoint=cc.CARRIER.get(name, name),
                detail="Read from the export file alone.",
            ),
        )
    bodies = {
        slug: (cc.rewrite_links(body, course_id) if rewrite else body) or ""
        for slug, body in read.page_bodies.items()
    }
    index = CourseIndex(course=course, collections=collections)
    return normalize(
        index,
        base_url="https://canvas.example.edu",
        bodies=CourseBodies(page_bodies=bodies),
        provenance={"acquired_from": "export-only (item 59 harness)"},
    )


def _finding_keys(result: Any) -> list[tuple[str, str, str, str]]:
    return sorted(
        (
            finding.code,
            finding.location.artifact_kind.value,
            finding.location.title,
            finding.location.within or "",
        )
        for finding in result.findings
    )


def detector_parity(left: model.CourseDocument, right: model.CourseDocument) -> dict[str, Any]:
    """Per detector: state, examined, subjects and findings (by code/kind/title/within)."""
    ours = {result.detector: result for result in run_detectors(left).results}
    theirs = {result.detector: result for result in run_detectors(right).results}
    report: dict[str, Any] = {}
    for detector in sorted(ours):
        a, b = ours[detector], theirs[detector]
        a_keys, b_keys = _finding_keys(a), _finding_keys(b)
        same = (
            a.state == b.state
            and a.examined == b.examined
            and a.subjects == b.subjects
            and a_keys == b_keys
            and len(a.undetermined) == len(b.undetermined)
        )
        entry: dict[str, Any] = {"same": same}
        if not same:
            entry.update(
                bundle={
                    "state": a.state.value,
                    "examined": a.examined,
                    "subjects": a.subjects,
                    "findings": len(a.findings),
                    "undetermined": len(a.undetermined),
                },
                export={
                    "state": b.state.value,
                    "examined": b.examined,
                    "subjects": b.subjects,
                    "findings": len(b.findings),
                    "undetermined": len(b.undetermined),
                },
                only_bundle=sorted({key[0] for key in a_keys} - {key[0] for key in b_keys}),
                only_export=sorted({key[0] for key in b_keys} - {key[0] for key in a_keys}),
                finding_delta=[
                    list(key) for key in sorted(set(a_keys) ^ set(b_keys))
                ][:12],
            )
        report[detector] = entry
    return report


def _prompts(document: model.CourseDocument, extractor: Any) -> list[str]:
    corpus = Corpus(document, extractor)
    return [
        "\n".join(message["content"] for message in prompt_for(extractor, passage))
        for passage in corpus.passages()
    ]


def extractor_parity(left: model.CourseDocument, right: model.CourseDocument) -> dict[str, Any]:
    report: dict[str, Any] = {}
    for identifier, cls in sorted(extractor_registry().items()):
        extractor = cls()
        a, b = _prompts(left, extractor), _prompts(right, extractor)
        # Compared as multisets: a passage is one independent model call, and the document's order
        # of artifacts follows their ids, which are CC identifiers on one side and Canvas ids on the
        # other. Whether the order also matched is recorded beside it.
        entry: dict[str, Any] = {
            "same": sorted(a) == sorted(b),
            "same_order": a == b,
            "prompts_bundle": len(a),
            "prompts_export": len(b),
        }
        if sorted(a) != sorted(b):
            entry["prompts_only_bundle"] = len(set(a) - set(b))
            entry["prompts_only_export"] = len(set(b) - set(a))
        report[identifier] = entry
    return report


# ---------------------------------------------------------------------------------------------
# Self-test, both directions
# ---------------------------------------------------------------------------------------------


class SelfTestFailed(RuntimeError):
    pass


def self_test() -> list[str]:
    checked = []
    detectors = detector_registry()
    # Reads: D10 reads due dates and D06 reads navigation; D06 does not read due dates.
    d10 = fields_read(detectors["D10"].collections, *code_reads(detectors["D10"]))
    if "due_at" not in d10.get("assignments", []):
        raise SelfTestFailed(f"D10 is a due-date detector and no due_at was found: {d10}")
    d06 = fields_read(detectors["D06"].collections, *code_reads(detectors["D06"]))
    if "hidden" not in d06.get("tabs", []) or "due_at" in json.dumps(d06):
        raise SelfTestFailed(f"D06's reads are wrong: {d06}")
    checked.append("reads: D10 reads assignments.due_at; D06 reads tabs.hidden and no due_at")

    bundle = load_bundle(SAMPLE)
    itself = detector_parity(bundle, bundle)
    if not all(entry["same"] for entry in itself.values()):
        raise SelfTestFailed("the bundle compared with itself reported a difference")
    planted = dataclasses.replace(
        bundle,
        assignments=tuple(
            dataclasses.replace(item, due_at=None) for item in bundle.assignments
        ),
    )
    differs = detector_parity(bundle, planted)
    if differs["D10"]["same"]:
        raise SelfTestFailed("removing every due date did not change D10's result")
    checked.append("parity: bundle vs itself identical; bundle vs no-due-dates differs on D10")
    prompts = extractor_parity(bundle, bundle)
    if not all(entry["same"] for entry in prompts.values()):
        raise SelfTestFailed("extractor prompts differ for a document against itself")
    blank = dataclasses.replace(
        bundle, pages=tuple(dataclasses.replace(page, body_html="") for page in bundle.pages)
    )
    if all(entry["same"] for entry in extractor_parity(bundle, blank).values()):
        raise SelfTestFailed("blanking every page body did not change any extractor's prompts")
    checked.append("prompts: identical for a document against itself; differ when pages blanked")
    return checked


# ---------------------------------------------------------------------------------------------
# 3. Verdicts
# ---------------------------------------------------------------------------------------------


def verdict(reads: Mapping[str, list[str]], aggregate: Mapping[str, Any]) -> dict[str, Any]:
    gaps: list[str] = []
    mapped: list[str] = []
    absent_collections: list[str] = []
    for collection, fields in reads.items():
        if collection == "course":
            key = "course"
        else:
            key = collection
        state = aggregate["collections"].get(key)
        if state is not None and state["courses_present"] == 0 and state["courses_empty"] == 0:
            absent_collections.append(collection)
        for field in fields:
            entry = _field_map_entry(key, field)
            if entry is None:
                continue
            relation, _ = entry
            if relation == cc.ABSENT:
                gaps.append(f"{collection}.{field}")
            elif relation == cc.MAPPED:
                mapped.append(f"{collection}.{field}")
    collections = [name for name in reads if name != "course"]
    if collections and all(name in absent_collections for name in collections):
        outcome = "NOT_EXAMINED"
    elif gaps or absent_collections:
        outcome = "runs, named gap"
    else:
        outcome = "runs"
    return {
        "outcome": outcome,
        "gaps": sorted(gaps),
        "collections_absent_in_sample": absent_collections,
        "mapped_fields": sorted(mapped),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--aggregate", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    try:
        checked = self_test()
    except SelfTestFailed as failure:
        print(f"SELF-TEST FAILED, refusing to report: {failure}", file=sys.stderr)
        return 2
    for line in checked:
        print(f"self-test ok: {line}")

    aggregate = json.loads(args.aggregate.read_text(encoding="utf-8"))

    # The FIELD_MAP must name every payload key the normalizer reads, or the survey under-counts.
    source = (REPO / "src" / "sightline" / "acquire" / "normalize.py").read_text(encoding="utf-8")
    import re

    read_keys = set(re.findall(r'(?:payload|raw|item|outcome|group|value)\.get\("([^"]+)"', source))
    known = {field.split(".")[-1] for fields in cc.FIELD_MAP.values() for field in fields}
    known |= {"items", "items_count", "outcome", "outcome_group", "body", "type", "data"}
    # ``assignment`` is the topic's attached assignment (``assignment.due_at``), and
    # ``content_type`` is the normalizer's fallback spelling of ``content-type``.
    known |= {"assignment", "content_type"}
    unmapped = sorted(read_keys - known - {"syllabus_body", "is_announcement", "rubric_settings"})
    if unmapped:
        print(f"FIELD_MAP misses keys the normalizer reads: {unmapped}", file=sys.stderr)
        return 2

    detectors = {}
    for identifier, cls in sorted(detector_registry().items()):
        reads = fields_read(cls.collections, *code_reads(cls))
        detectors[identifier] = {
            "tier": cls.tier.value,
            "collections": list(cls.collections),
            "reads": reads,
            **verdict(reads, aggregate),
        }
    extractors = {}
    for identifier, cls in sorted(extractor_registry().items()):
        reads = fields_read(
            cls.collections, *code_reads(cls, extra=(Corpus.passages, prompt_for))
        )
        extractors[identifier] = {
            "tier": cls.tier.value,
            "collections": list(cls.collections),
            "reads": reads,
            **verdict(reads, aggregate),
        }

    bundle = load_bundle(SAMPLE)
    parity: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as scratch:
        archive = cc.build_export(SAMPLE, Path(scratch) / "sample.imscc")
        for label, rewrite in (("tokens_as_exported", False), ("tokens_rewritten", True)):
            document = export_document(archive, rewrite=rewrite)
            parity[label] = {
                "detectors": detector_parity(bundle, document),
                "extractors": extractor_parity(bundle, document),
            }
        api_like = export_document(archive, rewrite=True, embedded_assignments=True)
        parity["tokens_rewritten_with_embedded_assignments"] = {
            "detectors": detector_parity(bundle, api_like),
        }

    result = {
        "self_test": {"survey": aggregate.get("self_test", []), "analysis": checked},
        "sample": {
            key: aggregate[key]
            for key in (
                "courses",
                "courses_with_course_id",
                "members",
                "uncompressed_bytes",
                "collections",
                "fields",
                "module_item_types",
                "tabs_without_label",
                "tabs_external",
                "extras",
            )
        },
        "detectors": detectors,
        "extractors": extractors,
        "parity": parity,
    }
    args.out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    tables = args.out.with_name("tables.md")
    tables.write_text(render(result), encoding="utf-8")
    print(f"wrote {args.out} and {tables}")
    return 0


def render(result: Mapping[str, Any]) -> str:
    """The tables README.md and the roadmap quote, generated so they cannot drift from the JSON."""
    sample = result["sample"]
    out = [
        "<!-- Generated by analysis.py from results.json. Do not edit by hand. -->",
        "",
        f"Sample: {sample['courses']} exports, {sample['members']:,} members, "
        f"{sample['uncompressed_bytes'] / 2**30:.2f} GiB uncompressed; the Canvas course id is "
        f"in {sample['courses_with_course_id']} of {sample['courses']}.",
        "",
        "### Per collection",
        "",
        "| Collection | Export carrier | Courses present / empty / absent | Items |",
        "|---|---|---|---|",
    ]
    for name, entry in sample["collections"].items():
        out.append(
            f"| {name} | {entry['carrier']} | {entry['courses_present']} / "
            f"{entry['courses_empty']} / {entry['courses_absent']} | {entry['items']:,} |"
        )
    out += [
        "",
        "### Per field the normalizer reads",
        "",
        "`direct` = same value from another file; `mapped` = carried in another shape (the "
        "mapping is named); `absent` = the export format does not carry it. Items with a value "
        "are over the sample's items of that collection.",
        "",
        "| Collection | Field | Relation | Items with a value | Export carrier |",
        "|---|---|---|---|---|",
    ]
    for name, fields in sample["fields"].items():
        for field, entry in fields.items():
            out.append(
                f"| {name} | `{field}` | {entry['relation']} | "
                f"{entry['items_with_value']:,} / {entry['items']:,} | {entry['export_carrier']} |"
            )
    out += [
        "",
        "### Per detector",
        "",
        "Reads are from code (static). Parity is the synthetic sample course read from its own "
        "export with link tokens rewritten, against the `--bundle` run.",
        "",
        "| Detector | Tier | Fields read | Export-only | Gap | Parity |",
        "|---|---|---|---|---|---|",
    ]
    parity = result["parity"]["tokens_rewritten"]["detectors"]
    for identifier, entry in result["detectors"].items():
        reads = "; ".join(
            f"{collection}: {', '.join(fields)}" for collection, fields in entry["reads"].items()
        )
        gap = ", ".join(entry["gaps"] + entry["collections_absent_in_sample"]) or "—"
        same = parity[identifier]
        if same["same"]:
            check = "identical"
        else:
            check = (
                f"differs: findings {same['bundle']['findings']} → {same['export']['findings']}, "
                f"subjects {same['bundle']['subjects']} → {same['export']['subjects']}"
            )
        out.append(
            f"| {identifier} | {entry['tier']} | {reads} | {entry['outcome']} | {gap} | {check} |"
        )
    out += [
        "",
        "### Per extractor",
        "",
        "Compared by the exact prompt for every passage (multiset; order follows artifact ids).",
        "",
        "| Extractor | Tier | Collections | Export-only | Prompts bundle / export | Parity |",
        "|---|---|---|---|---|---|",
    ]
    prompts = result["parity"]["tokens_rewritten"]["extractors"]
    for identifier, entry in result["extractors"].items():
        same = prompts[identifier]
        check = "identical" if same["same"] else "differs"
        if same["same"] and not same["same_order"]:
            check += " (order differs)"
        out.append(
            f"| {identifier} | {entry['tier']} | {', '.join(entry['collections'])} | "
            f"{entry['outcome']} | {same['prompts_bundle']} / {same['prompts_export']} | {check} |"
        )
    raw = result["parity"]["tokens_as_exported"]["detectors"]
    embedded = result["parity"]["tokens_rewritten_with_embedded_assignments"]["detectors"]
    out += [
        "",
        "### Parity variants",
        "",
        "| Variant | Detectors identical | Differing |",
        "|---|---|---|",
    ]
    for label, report in (
        ("link tokens left as exported", raw),
        ("link tokens rewritten", parity),
        ("rewritten, plus the quiz and topic assignments the API lists", embedded),
    ):
        differing = [name for name, entry in report.items() if not entry["same"]]
        out.append(
            f"| {label} | {len(report) - len(differing)} of {len(report)} | "
            f"{', '.join(differing) or '—'} |"
        )
    extras = sample["extras"]
    out += ["", "### Link tokens in bodies", "", "| Count | Bodies | Courses |", "|---|---|---|"]
    for key in sorted(extras):
        if key.startswith(("bodies", "embedded", "lti")):
            out.append(f"| {key} | {extras[key]['total']:,} | {extras[key]['courses']} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
