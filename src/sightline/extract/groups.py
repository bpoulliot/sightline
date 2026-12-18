"""Passage groups: a criterion's verified quotes, repeats gathered under one (roadmap item 73).

The row pass asks for *every passage bearing on the criterion*, and a course repeats itself: the
same contact line in every module, a weekly reminder with only the week number changed. Printed one
quote at a time, one pilot course's Engagement and Interaction section ran to 145 pages. This module
is the one grouping function the PDF, the workbook and the review screen share, so the three
surfaces cannot disagree about what counts as one passage.

WHAT MERGES, AND WHAT NEVER DOES
--------------------------------
Two verified quotes for one criterion are one :class:`PassageGroup` when their texts match after
three normalizations and no others (:func:`passage_key`):

* case-folding;
* collapsing every run of whitespace and punctuation to one separator;
* replacing every run of digits with one placeholder.

Nothing merges on containment (*email me* inside *email me or use Teams chat*) or on paraphrase.
That is roadmap item 74's measurement, and a merge it has not measured is a quote put where the
course did not write it.

WHAT A GROUP SAYS
-----------------
Its shown text is the verbatim quote at its first place in course order: :attr:`PassageGroup.shown`.
Its places are every location of every member, de-duplicated (two members at one location are one
place), in course order. Where the members' texts are not all the same string, the group records
how they differ (:attr:`PassageGroup.numbers_differ`, :attr:`PassageGroup.form_differs`), so a
surface can say so and the shown text is never passed off as verbatim at a place where it is not.

A place is the *verified* location — where the quote was string-matched in the course
(:mod:`sightline.extract.verify`). The model's own statement of where it looked
(``Evidence.stated_location``, persisted as ``model_stated_location_unverified``) is never read
here: it neither makes nor splits a place.

The same normalization, with a passage's own title removed (:func:`template_key`), is how a routed
row asks a templated page once (roadmap item 102, :mod:`sightline.extract.runner`). There it only
chooses which earlier answer to try: every quote is still verified verbatim in each place.

ORDER
-----
Most places first, then the first place in course order. "Course order" is the order of the evidence
as the extractor recorded it, which is the course document's own order (``Corpus.passages``). Equal
inputs give equal output: no hash, no clock, no set iteration reaches the result.

Grouping happens at render time. Nothing here is written to a review file, and a stored review file
loads exactly as it did before.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from ..detect.base import Location
from .base import Evidence

#: What every run of digits becomes in a :func:`passage_key`. Outside the separator class, so a
#: number never reads as punctuation.
DIGITS = "0"

_DIGIT_RUN = re.compile(r"\d+")


def passage_key(text: str) -> str:
    """``text`` with case, runs of whitespace and punctuation, and runs of digits normalized.

    Every run of whitespace or punctuation (Unicode category ``P*``) becomes one space, every run of
    decimal digits (``Nd``) becomes :data:`DIGITS`, the rest is case-folded, and the ends are
    stripped. A text that normalizes to nothing — punctuation only — is its own key, so two
    different runs of punctuation are never one passage.
    """
    out: list[str] = []
    previous = ""
    for char in text.casefold():
        category = unicodedata.category(char)
        if category == "Nd":
            if previous != "digit":
                out.append(DIGITS)
            previous = "digit"
        elif char.isspace() or category.startswith("P"):
            if previous != "separator":
                out.append(" ")
            previous = "separator"
        else:
            out.append(char)
            previous = "char"
    key = "".join(out).strip()
    return key if key else f"\x00{text}"


def template_key(text: str, title: str) -> str | None:
    """``text``'s :func:`passage_key` with every whole-word occurrence of ``title`` removed.

    Roadmap item 102: two module overview pages built from one template differ in their numbers
    and their titles, and read the same here. The title is removed in the normalized space, so a
    title written in the body with other capitals, spacing or numbers is removed too. ``None`` when
    nothing is left to compare, or the text is punctuation only: such a passage is never matched
    to another by this key.
    """
    key = passage_key(text)
    if key.startswith("\x00"):
        return None
    removed = passage_key(title) if title else ""
    if removed and not removed.startswith("\x00"):
        padded = f" {key} "
        needle = f" {removed} "
        while needle in padded:
            padded = padded.replace(needle, " ")
        key = padded.strip()
    return key or None


@dataclass(frozen=True, slots=True)
class PassageGroup:
    """Verified quotes for one criterion that read the same after :func:`passage_key`."""

    key: str
    #: Every member, in course order. Never empty.
    members: tuple[Evidence, ...]
    #: Every location of every member, de-duplicated, in course order. Never empty.
    places: tuple[Location, ...]
    #: Where the first member sits in the evidence it was grouped from: its course order.
    first: int

    @property
    def shown(self) -> Evidence:
        """The member whose text a surface prints: the first in course order, verbatim."""
        return self.members[0]

    @property
    def numbers_differ(self) -> bool:
        """Whether the members' digits differ — *the same wording, numbers aside*."""
        return len({tuple(_DIGIT_RUN.findall(m.quote)) for m in self.members}) > 1

    @property
    def form_differs(self) -> bool:
        """Whether the members differ in case, spacing or punctuation, numbers set aside."""
        return len({_DIGIT_RUN.sub(DIGITS, m.quote) for m in self.members}) > 1


def group_passages(evidence: Sequence[Evidence]) -> tuple[PassageGroup, ...]:
    """``evidence`` — one criterion's verified quotes, in course order — as passage groups.

    Pure and deterministic. Every quote is in exactly one group, and every location of every quote
    is a place of its group: nothing is dropped. Ordered by the number of places, most first, then
    by the first place in course order.
    """
    members: dict[str, list[Evidence]] = {}
    first: dict[str, int] = {}
    for index, item in enumerate(evidence):
        key = passage_key(item.quote)
        members.setdefault(key, []).append(item)
        first.setdefault(key, index)
    groups = []
    for key, items in members.items():
        places: dict[Location, None] = {}
        for item in items:
            places.setdefault(item.location, None)
        groups.append(
            PassageGroup(key=key, members=tuple(items), places=tuple(places), first=first[key])
        )
    groups.sort(key=lambda group: (-len(group.places), group.first))
    return tuple(groups)


__all__ = ["DIGITS", "PassageGroup", "group_passages", "passage_key"]
