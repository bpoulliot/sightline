"""A row's computed findings condensed to counts: one line per check, with its top items (item 97).

The review screen used to list every observation a check recorded on a row, one sentence each, and
on a real course that is hundreds of lines (roadmap item 97, decided 2026-12-17: "a Charles Dickens
novel"). The screen now states each check as **one line**: what it examined, how many observations
it recorded, across how many Canvas items, and the **top three items by count** — *38 images
without alt text across 12 pages; Module 3 holds 21*. Every observation is still in the workbook,
one line per place, and in the PDF's action plan.

This module is the arithmetic and nothing else. It writes no English: :mod:`sightline.voice.render`
puts these counts in the phrase bank's words, and :mod:`sightline.summary` hands the same counts to
the model that drafts a criterion's summary, so the line on the screen and the number a summary
may state are one computation and cannot disagree.

**An item is a Canvas item**, the artifact an observation sits in, never the spot inside it: three
images on one page are three observations in one item. Items are ranked by how many observations
they hold, most first, then by where their first observation sits in the check's own order, which
is course order as the detector recorded it. Equal inputs give equal output.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..detect.base import Finding, Location, ResultState
from .project import Contribution, RowResult

#: How many items a condensed line names (decided 2026-12-17, operator: "the top three items").
TOP_ITEMS = 3


@dataclass(frozen=True, slots=True)
class ItemCount:
    """One Canvas item and how many of a check's observations sit in it."""

    #: The item itself: its id, kind, title and Canvas path. Never a spot inside it.
    location: Location
    count: int


@dataclass(frozen=True, slots=True)
class CheckCount:
    """One check's share of one row, as counts: the condensed line's whole content."""

    detector: str
    state: ResultState
    #: Artifacts the check opened.
    examined: int
    #: Observations it recorded on this row.
    observations: int
    #: Distinct Canvas items those observations sit in.
    items: int
    #: The items holding the most observations, at most :data:`TOP_ITEMS`, most first.
    top: tuple[ItemCount, ...]
    #: Things it opened and could not read.
    undetermined: int = 0
    #: What a locating check found present (item 94): evidence, counted apart from observations.
    located: int = 0

    @property
    def counted(self) -> bool:
        """Whether there is anything to condense: the check ran and recorded an observation."""
        return self.state is ResultState.EXAMINED and self.observations > 0

    def numbers(self) -> frozenset[int]:
        """Every figure this check's line states. A summary may state these and no others."""
        values = {self.examined, self.observations, self.items, self.undetermined, self.located}
        values.update(entry.count for entry in self.top)
        return frozenset(values)


def item_of(location: Location) -> Location:
    """The Canvas item a location sits in: the same item, with no spot or line inside it."""
    return Location(
        artifact_id=location.artifact_id,
        artifact_kind=location.artifact_kind,
        title=location.title,
        canvas_path=location.canvas_path,
        link_exact=location.link_exact,
    )


def top_items(findings: Sequence[Finding], *, top: int = TOP_ITEMS) -> tuple[ItemCount, ...]:
    """The items holding the most of ``findings``, most first, then in the order first met."""
    counts: dict[str, int] = {}
    first: dict[str, tuple[int, Location]] = {}
    for index, finding in enumerate(findings):
        key = finding.location.artifact_id
        counts[key] = counts.get(key, 0) + 1
        first.setdefault(key, (index, item_of(finding.location)))
    ranked = sorted(counts, key=lambda key: (-counts[key], first[key][0]))
    return tuple(ItemCount(location=first[key][1], count=counts[key]) for key in ranked[:top])


def check_count(contribution: Contribution, *, top: int = TOP_ITEMS) -> CheckCount:
    """One contribution condensed."""
    findings = contribution.findings
    return CheckCount(
        detector=contribution.detector,
        state=contribution.state,
        examined=contribution.examined,
        observations=len(findings),
        items=len({finding.location.artifact_id for finding in findings}),
        top=top_items(findings, top=top),
        undetermined=contribution.undetermined,
        located=len(contribution.located),
    )


def check_counts(row: RowResult, *, top: int = TOP_ITEMS) -> tuple[CheckCount, ...]:
    """Every check behind ``row``, condensed, in the row's own contribution order."""
    return tuple(check_count(contribution, top=top) for contribution in row.contributions)


__all__ = [
    "TOP_ITEMS",
    "CheckCount",
    "ItemCount",
    "check_count",
    "check_counts",
    "item_of",
    "top_items",
]
