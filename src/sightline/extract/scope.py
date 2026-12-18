"""Which passages a routed row reads: its scope, resolved against one course (roadmap item 100).

Decided 2026-12-17 (operator). On a real course, 11 routed RSI rows each asked every one of 142
items, 1,529 calls. A routed row's pack map entry may name a **scope**: the kinds of item and the
places in the course its evidence lives in (:class:`sightline.rubric.pack.Scope`). The row pass
asks only passages inside it. A row with no scope reads every passage, as before.

WHAT EACH PART HOLDS, stated once
---------------------------------

A **kind** is the item's own kind: ``syllabus``, ``page``, ``assignment``, ``quiz``,
``discussion``, ``announcement``, or ``document``, a Word or PDF file (read only where the row
reads files at all, items 94 and 95, and then only where its terms send it). ``syllabus`` is the
course's syllabus and also any Word or PDF file whose name says it is one (the word *syllabus*, by
item 95's matching rule): a course that posts its syllabus as a Word file has a syllabus all the
same, and items 94 and 95 exist because one did.

A **position** is a place in the course, whatever the item's kind:

* ``course_home``: the page the course marks as its front page, and the syllabus when the course's
  home view is the syllabus;
* ``first_module``: every item of the course's first module (the module with the lowest position)
  that points at an item of the course;
* ``module_overview``: in each module, the first item that points at an item of the course, and
  every item whose title reads as an overview by D03's words (:data:`OVERVIEW_TITLE`), so the row
  and the detector agree on what an overview is.

A module item that points at nothing in the course (a sub-heading, an external link or tool) holds
no passage and is passed over. An item is counted once, under the first part of the scope that
holds it, kinds before positions, so the parts' counts add up to the items searched.

OUT OF SCOPE IS NEVER ABSENCE. A passage outside a row's scope was not asked about. The row's
result carries a count for every part of its scope (:attr:`ExtractorResult.scope`), zeros
included, and every sentence that says nothing was found names that scope. Nothing here calls a
model: whether an item is in scope is a fact anyone can check by opening the course.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from ..detect.doctext import TEXT_EXTENSIONS
from ..detect.structure import OVERVIEW_TITLE
from ..model import Artifact, ArtifactKind, CourseDocument, CourseFile, Module, ModuleItem
from .terms import matches

#: What each part of a scope is called in a plain statement of counts (the extract stage's line
#: and the log), singular and plural. The review's sentences take theirs from the phrase bank.
PART_NOUNS: Mapping[str, tuple[str, str]] = {
    "syllabus": ("syllabus", "syllabuses"),
    "page": ("page", "pages"),
    "assignment": ("assignment", "assignments"),
    "quiz": ("quiz", "quizzes"),
    "discussion": ("discussion", "discussions"),
    "announcement": ("announcement", "announcements"),
    "document": ("Word or PDF file", "Word or PDF files"),
    "course_home": ("course home page", "course home pages"),
    "first_module": ("item in the first module", "items in the first module"),
    "module_overview": ("first or overview item of a module", "first or overview items of modules"),
}


def kind_of(artifact: Artifact) -> str | None:
    """The scope kind ``artifact`` is, or ``None`` for a kind no scope names."""
    if isinstance(artifact, CourseFile):
        return "document" if artifact.extension in TEXT_EXTENSIONS else None
    if artifact.kind is ArtifactKind.FILE:
        return None
    return artifact.kind.value


def named_syllabus(artifact: Artifact) -> bool:
    """Whether ``artifact`` is a Word or PDF file whose name says it is a syllabus."""
    return kind_of(artifact) == "document" and matches(
        ("syllabus",), artifact.title, getattr(artifact, "filename", "")
    )


def _ordered(modules: Iterable[Module]) -> list[Module]:
    indexed = list(enumerate(modules))
    return [module for _, module in sorted(indexed, key=lambda pair: (pair[1].position, pair[0]))]


def _targets(items: Iterable[ModuleItem], known: set[str]) -> list[tuple[ModuleItem, str]]:
    """A module's items in position order that point at an item of the course, with its id."""
    indexed = list(enumerate(items))
    ordered = [item for _, item in sorted(indexed, key=lambda pair: (pair[1].position, pair[0]))]
    return [(item, item.target_id) for item in ordered if item.target_id in known]


class Placement:
    """Which items of one course sit at each scope position. Built once per course and row pass."""

    def __init__(self, document: CourseDocument) -> None:
        index = {artifact.id: artifact for artifact in document.artifacts()}
        known = set(index)
        home: set[str] = {page.id for page in document.pages if page.front_page}
        if document.syllabus is not None and (document.course.default_view or "") == "syllabus":
            home.add(document.syllabus.id)
        first: set[str] = set()
        overview: set[str] = set()
        #: Item 101: the module each item sits in, the first by position where several hold it.
        self.module: dict[str, str] = {}
        for position, module in enumerate(_ordered(document.modules)):
            targets = _targets(module.items, known)
            for _, target in targets:
                self.module.setdefault(target, module.id)
            if position == 0:
                first.update(target for _, target in targets)
            if targets:
                overview.add(targets[0][1])
            for item, target in targets:
                if OVERVIEW_TITLE.search(item.title or "") or OVERVIEW_TITLE.search(
                    index[target].title or ""
                ):
                    overview.add(target)
        self.positions: dict[str, frozenset[str]] = {
            "course_home": frozenset(home),
            "first_module": frozenset(first),
            "module_overview": frozenset(overview),
        }

    def part(self, artifact: Artifact, scope: Any) -> str | None:
        """The part of ``scope`` that holds ``artifact``, or ``None`` when it is out of scope.

        Kinds are tried before positions, each in the scope's own order, so an item that two parts
        hold is counted once, under the first.
        """
        kind = kind_of(artifact)
        if kind == "document" and "syllabus" in scope.kinds and named_syllabus(artifact):
            return "syllabus"
        if kind is not None and kind in scope.kinds:
            return kind
        for position in scope.positions:
            if artifact.id in self.positions.get(position, frozenset()):
                return position
        return None


#: The likely-first order a row with a stop asks in (roadmap item 101): the syllabus, Word and PDF
#: files, the first module, module overview items, then everything else. Course order within each.
LIKELY_FIRST: tuple[str, ...] = ("syllabus", "document", "first_module", "module_overview")


def likely_first(artifact: Artifact, placement: Placement) -> int:
    """Where ``artifact`` falls in :data:`LIKELY_FIRST`; ``len(LIKELY_FIRST)`` for the rest.

    An item two places hold takes the earlier: a syllabus posted in the first module is the
    syllabus. A Word or PDF file named as a syllabus is the syllabus, as a scope reads it.
    """
    kind = kind_of(artifact)
    if kind == "syllabus" or named_syllabus(artifact):
        return 0
    if kind == "document":
        return 1
    if artifact.id in placement.positions["first_module"]:
        return 2
    if artifact.id in placement.positions["module_overview"]:
        return 3
    return len(LIKELY_FIRST)


def describe(searched: Iterable[tuple[str, int]]) -> str:
    """A plain statement of what a scope held: ``1 syllabus, 0 Word or PDF files and 4 ...``."""
    parts = [f"{count} {PART_NOUNS[part][0 if count == 1 else 1]}" for part, count in searched]
    if len(parts) < 2:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


__all__ = [
    "LIKELY_FIRST",
    "PART_NOUNS",
    "Placement",
    "describe",
    "kind_of",
    "likely_first",
    "named_syllabus",
]
