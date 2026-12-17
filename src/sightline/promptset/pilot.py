"""The pilot prompt test set: real passages, kept only in the data volume, by identifier and hash.

**The rule** (:data:`RULE`, committed here and recorded in the set file). For every course directory
under ``cache/courses/``, the newest cached document (by modification time, then by name). In it,
every artifact a routed row reads (:data:`~sightline.extract.base.BODY_KINDS`) that carries text,
ranked by ``sha256(<cache file path> NUL <artifact id>)``; the first :data:`PER_COURSE` are the
sample, and every passage of each is in the set. The rank is a hash of identifiers, never of text,
so it is fixed for a course however its pages read, and it is the same rank on every host.

**What the set file holds** (``runs/prompt-set/pilot/set.json`` under the data root): the rule, the
cache file of each course relative to the data root, each sampled artifact's id, and each passage's
part number and the SHA-256 of its text. Never the text. Loading the set re-reads the cached course,
rebuilds each passage the way the row pass builds it, and refuses the set if any hash differs: the
answers recorded against it were answers about other words.

**Nothing here prints an identifier.** What a command shows of the pilot set is counts, by course
ordinal (the order of the set file), as ``scripts/measure_same_text.py`` reports.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

from ..extract.base import BODY_KINDS
from ..extract.passages import passages_for
from ..model import Artifact, CourseDocument
from ..paths import DataPaths
from .core import Group, PromptSet, PromptSetError, ask_of, routed_requests, set_digest, text_hash

NAME = "pilot"
SET_FORMAT = "sightline-prompt-set/pilot/1"
RULE = "pilot-1"
#: Artifacts sampled per course. At 46 distinct prompts a passage costs 46 calls a run, so eight
#: courses at two artifacts each is about 800 calls a run, before identical text is shared.
PER_COURSE = 2
SET_PARTS: tuple[str, ...] = ("runs", "prompt-set", NAME, "set.json")


def rank(course_file: str, artifact_id: str) -> str:
    """The sample's order within a course: a hash of identifiers, never of text."""
    return hashlib.sha256(f"{course_file}\0{artifact_id}".encode()).hexdigest()


def course_files(paths: DataPaths) -> list[str]:
    """The newest cached document of each course, relative to the data root, in a fixed order."""
    root = paths.resolve("cache", "courses")
    if not root.is_dir():
        return []
    chosen = []
    for directory in sorted(item for item in root.iterdir() if item.is_dir()):
        files = sorted(directory.glob("*.json"), key=lambda path: (path.stat().st_mtime, path.name))
        if files:
            chosen.append(f"cache/courses/{directory.name}/{files[-1].name}")
    return chosen


def _readable(document: CourseDocument) -> list[Artifact]:
    return [item for item in document.bodies() if item.kind in BODY_KINDS and passages_for(item)]


def select(paths: DataPaths, *, per_course: int = PER_COURSE) -> dict[str, Any]:
    """Choose the sample by :data:`RULE` and return the set file's payload. Writes nothing."""
    if per_course < 1:
        raise PromptSetError("A pilot set samples at least one artifact a course.")
    files = course_files(paths)
    if not files:
        raise PromptSetError(
            "No cached course under cache/courses in the data root, so there is nothing to "
            "sample. Run the courses through Sightline first; this reads what acquisition cached."
        )
    courses = []
    for course_file in files:
        document = _document(paths, course_file)
        ranked = sorted(_readable(document), key=lambda item: rank(course_file, item.id))
        courses.append(
            {
                "file": course_file,
                "artifacts": [
                    {
                        "id": item.id,
                        "passages": [
                            {"part": passage.part, "sha256": text_hash(passage.text)}
                            for passage in passages_for(item)
                        ],
                    }
                    for item in ranked[:per_course]
                ],
            }
        )
    return {"format": SET_FORMAT, "rule": RULE, "per_course": per_course, "courses": courses}


def write(paths: DataPaths, payload: Mapping[str, Any], *, replace: bool = False) -> None:
    """Write the set file. A recorded set is replaced only when asked: its references go with it."""
    target = paths.resolve(*SET_PARTS)
    if target.exists() and not replace:
        raise PromptSetError(
            "A pilot set is already recorded, and every reference recorded against it would be "
            "orphaned by a new one. Pass --replace to choose again."
        )
    paths.save_text(*SET_PARTS, text=json.dumps(payload, indent=2, sort_keys=True) + "\n")


def load(paths: DataPaths, *, guidance: str = "shipped") -> PromptSet:
    """The pilot set, its passages rebuilt from the cache and checked against their hashes.

    A missing set file is an error that says how to make one, never an empty set: an empty set
    compared with an empty reference reports nothing lost, which is the silent pass SPEC §11
    exists to prevent.
    """
    target = paths.resolve(*SET_PARTS)
    if not target.is_file():
        raise PromptSetError(
            f"No pilot set at {'/'.join(SET_PARTS)} under the data root. Choose one first, on the "
            "host that holds the pilot courses: python -m sightline.promptset select"
        )
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise PromptSetError(f"The pilot set file is not JSON ({type(exc).__name__}).") from exc
    if not isinstance(payload, Mapping) or payload.get("format") != SET_FORMAT:
        raise PromptSetError("The pilot set file is not a pilot prompt set.")
    if payload.get("rule") != RULE:
        raise PromptSetError(
            f"The pilot set was chosen by rule {payload.get('rule')!r}, and this build's rule is "
            f"{RULE!r}. Choose it again (select --replace) and record its reference again."
        )
    courses: Sequence[Mapping[str, Any]] = payload.get("courses") or []
    if not any(course.get("artifacts") for course in courses):
        raise PromptSetError("The pilot set file holds no passages; choose it again.")

    documents: list[CourseDocument] = []
    passages: dict[str, Any] = {}
    placed: dict[tuple[int, str], tuple[str, ...]] = {}
    for ordinal, course in enumerate(courses, start=1):
        document = _document(paths, str(course["file"]), ordinal=ordinal)
        by_id = {item.id: item for item in _readable(document)}
        wanted = [str(entry["id"]) for entry in course["artifacts"]]
        index = len(documents)
        for entry in course["artifacts"]:
            item = by_id.get(str(entry["id"]))
            if item is None:
                raise PromptSetError(
                    f"Course {ordinal} of the pilot set no longer holds a sampled artifact with "
                    "text. The cache changed under the set; choose it again."
                )
            built = passages_for(item)
            recorded = [(int(p["part"]), str(p["sha256"])) for p in entry["passages"]]
            if [(p.part, text_hash(p.text)) for p in built] != recorded:
                raise PromptSetError(
                    f"A passage of course {ordinal} no longer matches the hash the pilot set "
                    "recorded. Its answers were about other words; choose the set again."
                )
            keys = []
            for passage in built:
                key = f"{ordinal}:{item.id}#{passage.part}"
                passages[key] = passage
                keys.append(key)
            placed[(index, item.id)] = tuple(keys)
        documents.append(_only(document, set(wanted)))

    grouped: dict[str, list[str]] = {}
    requests = routed_requests(guidance=guidance)
    for row, request in requests.items():
        grouped.setdefault(ask_of(request), []).append(row)
    every = tuple(range(len(documents)))
    groups = tuple(
        Group(rows=tuple(rows), request=requests[rows[0]], documents=every)
        for rows in grouped.values()
    )
    digest = set_digest(NAME, [payload["rule"], payload["per_course"], payload["courses"]])
    return PromptSet(
        name=NAME,
        digest=digest,
        documents=tuple(documents),
        groups=groups,
        passages=passages,
        placed=placed,
        expected=None,
    )


def _document(paths: DataPaths, course_file: str, *, ordinal: int | None = None) -> CourseDocument:
    target = paths.resolve(course_file)
    name = f"course {ordinal}" if ordinal is not None else "a cached course"
    if not target.is_file():
        raise PromptSetError(
            f"The cached document for {name} of the pilot set is gone from the data root; "
            "choose the set again."
        )
    try:
        return CourseDocument.from_json(target.read_text(encoding="utf-8"))
    except (ValueError, KeyError) as exc:
        raise PromptSetError(f"The cached document for {name} could not be read.") from exc


def _only(document: CourseDocument, ids: set[str]) -> CourseDocument:
    """The course reduced to the sampled artifacts, so the row pass reads those and nothing else."""

    def keep(items: Sequence[Artifact]) -> tuple[Any, ...]:
        return tuple(item for item in items if item.id in ids)

    syllabus = document.syllabus if document.syllabus and document.syllabus.id in ids else None
    return dataclasses.replace(
        document,
        syllabus=syllabus,
        modules=(),
        pages=keep(document.pages),
        assignments=keep(document.assignments),
        quizzes=keep(document.quizzes),
        discussions=keep(document.discussions),
        announcements=keep(document.announcements),
        files=(),
        embeds=(),
        outcomes=(),
    )


def summary(payload: Mapping[str, Any]) -> str:
    """What a set file holds, as counts by course ordinal. No identifier."""
    lines = [f"Rule {payload['rule']}, {payload['per_course']} artifact(s) a course."]
    total = 0
    for ordinal, course in enumerate(payload["courses"], start=1):
        count = sum(len(entry["passages"]) for entry in course["artifacts"])
        total += count
        lines.append(
            f"course {ordinal}: {len(course['artifacts'])} artifact(s), {count} passage(s)"
        )
    lines.append(f"all: {total} passage(s)")
    return "\n".join(lines)


__all__ = [
    "NAME",
    "PER_COURSE",
    "RULE",
    "SET_FORMAT",
    "SET_PARTS",
    "course_files",
    "load",
    "rank",
    "select",
    "summary",
    "write",
]
