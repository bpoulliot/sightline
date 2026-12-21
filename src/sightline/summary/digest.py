"""One criterion's evidence as the model drafting its summary sees it, with an id for each source.

A summary may say only what this digest holds, and every sentence must cite the ids of the sources
it comes from (roadmap item 97). The digest is built from the review's own records — the projected
row (its checks and their observations), the detection report (each check's title) and the row
pass's verified quotes — so it can be built again, identically, from a saved review file. That is
what lets the review screen check a stored summary against the evidence again before showing it.

**Two kinds of source.** ``P`` ids are **places**: Canvas items, the artifact a quote or an
observation sits in, never a spot inside it. ``C`` ids are **checks**: one computed check behind
the row, whose counts are :mod:`sightline.rubric.condense`'s — the same numbers the screen's
condensed line states. A computed count is cited by its check; a quote by the place it is in.

**Names in the evidence, ids beside it** (roadmap item 105). Every evidence line names its places
by their titles, and ends with the ids it may be cited by, labelled ``sources`` as the answer's
field is; the list of places gives each title first and its id after it. A model shown ``in P1,
P2`` writes ``in P1, P2`` into its sentences, which the check refuses, so the only place an id
stands where a name could is the ``sources`` label.

**Bounded.** A criterion on a real course can hold hundreds of quotes; a prompt holds the counts,
the most repeated :data:`GROUPS_SHOWN` passage groups with up to :data:`PLACES_PER_GROUP` places
each, and each check's top items. Every quote the row holds is still checked against, so a
summary quoting a passage outside the shown few is not refused for it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from ..detect.base import Location, Tier, registry
from ..detect.runner import DetectionReport
from ..extract.groups import group_passages
from ..extract.runner import RowExtraction
from ..rubric.condense import CheckCount, check_counts, item_of
from ..rubric.project import RowResult

#: Bumped when what the digest holds, or how it is written, changes: a summary drafted from one
#: version's digest is never shown against another's. 2: places named by title, ids apart (105).
DIGEST_VERSION = 2

#: The most repeated passage groups the model is shown, most places first.
GROUPS_SHOWN = 8

#: Places listed under one shown group; the rest are counted.
PLACES_PER_GROUP = 4

#: Located items (item 94) the model is shown.
LOCATED_SHOWN = 5

#: The longest quote the model is shown. A longer one is cut at a word, with the cut marked, so a
#: summary that quotes it still quotes the course's own words.
QUOTE_SHOWN = 320

#: What marks a quote cut at :data:`QUOTE_SHOWN`. A summary's quote that stops at it is matched
#: against the words shown before it (item 105).
CUT_MARK = "[cut]"

#: The two kinds of source a sentence may cite.
PLACE = "place"
CHECK = "check"


@dataclass(frozen=True, slots=True)
class Source:
    """One thing a summary sentence may cite: a Canvas item, or a computed check."""

    id: str
    kind: str
    #: A place's item title, or a check's title.
    title: str
    #: The item, for a place.
    location: Location | None = None
    #: The check's detector id, for a check.
    detector: str | None = None


@dataclass(frozen=True, slots=True)
class CheckLine:
    """A computed check, its counts, and the ids of its top items."""

    id: str
    title: str
    count: CheckCount
    top: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GroupLine:
    """One of the most repeated passage groups: its text, how many places, the first few ids."""

    quote: str
    places: int
    place_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LocatedLine:
    """Something a locating check found present (item 94): its place and the course's words."""

    place_id: str
    quote: str


@dataclass(frozen=True, slots=True)
class EvidenceDigest:
    """Everything a summary of one criterion may draw on, and the ids it must cite."""

    code: str
    criterion: str
    tier: Tier
    checks: tuple[CheckLine, ...]
    groups: tuple[GroupLine, ...]
    #: Passage groups in all, quotes, distinct places and distinct items: the row pass's counts.
    groups_total: int
    quotes_total: int
    places_total: int
    items_total: int
    #: What the row pass read, when it ran: items examined and passages asked.
    examined: int | None
    passages: int | None
    located: tuple[LocatedLine, ...]
    sources: tuple[Source, ...]
    #: Every verified quote of the row and every located item's words: what a quoted phrase in a
    #: summary is checked against. Never sent whole; see the module docstring.
    quotes: tuple[str, ...]

    @property
    def has_evidence(self) -> bool:
        """Whether there is anything located or counted to summarise."""
        return bool(
            self.quotes_total or self.located or any(line.count.counted for line in self.checks)
        )

    def source(self, source_id: str) -> Source | None:
        for source in self.sources:
            if source.id == source_id:
                return source
        return None

    def titles(self) -> tuple[str, ...]:
        """Every source's title: course words a summary may name."""
        return tuple(dict.fromkeys(source.title for source in self.sources if source.title))

    def numbers(self) -> frozenset[int]:
        """Every figure the digest states. A summary may state these and no other."""
        values: set[int] = {
            self.groups_total,
            self.quotes_total,
            self.places_total,
            self.items_total,
            len(self.located),
            len(self.checks),
        }
        for number in (self.examined, self.passages):
            if number is not None:
                values.add(number)
        for line in self.checks:
            values |= line.count.numbers()
        values.update(group.places for group in self.groups)
        return frozenset(values)

    def prompt(self) -> str:
        """The digest as the model reads it."""
        out = [f"Criterion {self.code}: {self.criterion}", ""]
        if self.checks:
            out.append("Computed by checks (every count is exact):")
            for line in self.checks:
                out.append(self._check_text(line))
            out.append("")
        if self.located:
            out.append("Located as stated in the course by a check:")
            for item in self.located:
                where = self._title(item.place_id)
                out.append(
                    f'- "{shown_quote(item.quote)}" in {where}.' + _cite((item.place_id,))
                )
            out.append("")
        if self.examined is not None:
            read = (
                f"Read by the row pass: {self.passages} passages in {self.examined} Canvas "
                f"items. It verified {self.quotes_total} quotes, which are {self.groups_total} "
                f"distinct passages in {self.places_total} places across {self.items_total} "
                "Canvas items."
            )
            out.append(read)
            if self.groups:
                out.append("The most repeated, quoted exactly:")
                for group in self.groups:
                    more = group.places - len(group.place_ids)
                    where = "; ".join(self._title(place_id) for place_id in group.place_ids)
                    if more:
                        where += f" and {more} more"
                    noun = "place" if group.places == 1 else "places"
                    out.append(
                        f'- "{shown_quote(group.quote)}" in {group.places} {noun}: {where}.'
                        + _cite(group.place_ids)
                    )
            out.append("")
        places = [source for source in self.sources if source.kind == PLACE]
        if places:
            out.append(PLACES_HEADING)
            for source in places:
                out.append(place_line(source))
        return "\n".join(out).rstrip() + "\n"

    def _title(self, place_id: str) -> str:
        source = self.source(place_id)
        return source.title if source is not None and source.title else "an untitled item"

    def _check_text(self, line: CheckLine) -> str:
        count = line.count
        head = f"- {line.title} ({count.detector}): "
        if count.state.value != "examined":
            return head + "examined nothing in this review." + _cite((line.id,))
        text = (
            head
            + f"examined {count.examined} Canvas items; recorded {count.observations} "
            + ("observation" if count.observations == 1 else "observations")
        )
        if count.observations:
            text += f" across {count.items} Canvas " + ("item" if count.items == 1 else "items")
            text += ". Most: " + "; ".join(
                f"{self._title(place)} ({entry.count})"
                for place, entry in zip(line.top, count.top, strict=True)
            )
        if count.undetermined:
            text += f"; {count.undetermined} could not be read"
        if count.located:
            text += f"; located {count.located} as stated"
        return text + "." + _cite((line.id, *line.top))

    def fingerprint(self) -> str:
        """A hash of the digest: a summary is shown only against the evidence it came from."""
        canonical = f"{DIGEST_VERSION}\x1f{self.prompt()}\x1f" + "\x1e".join(self.quotes)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def check_title(report: DetectionReport | None, detector: str) -> str:
    """A check's title as the report recorded it, else as this build registers it."""
    result = report.by_detector(detector) if report is not None else None
    if result is not None:
        return result.title
    cls = registry().get(detector)
    return cls.title if cls is not None else detector


class _Places:
    """Place ids, one per Canvas item, in the order the digest first meets each."""

    def __init__(self) -> None:
        self.by_item: dict[str, Source] = {}

    def id_for(self, location: Location) -> str:
        item = item_of(location)
        source = self.by_item.get(item.artifact_id)
        if source is None:
            source = Source(
                id=f"P{len(self.by_item) + 1}", kind=PLACE, title=item.title, location=item
            )
            self.by_item[item.artifact_id] = source
        return source.id

    def sources(self) -> tuple[Source, ...]:
        return tuple(self.by_item.values())


def build_digest(
    row: RowResult,
    *,
    report: DetectionReport | None,
    extraction: RowExtraction | None,
) -> EvidenceDigest:
    """``row``'s evidence as a :class:`EvidenceDigest`. Pure: equal inputs give equal digests."""
    places = _Places()
    checks: list[CheckLine] = []
    check_sources: list[Source] = []
    for index, count in enumerate(check_counts(row), start=1):
        title = check_title(report, count.detector)
        top = tuple(places.id_for(entry.location) for entry in count.top)
        checks.append(CheckLine(id=f"C{index}", title=title, count=count, top=top))
        check_sources.append(
            Source(id=f"C{index}", kind=CHECK, title=title, detector=count.detector)
        )

    located = []
    located_quotes = []
    for finding in row.located:
        if finding.evidence:
            located_quotes.append(finding.evidence)
        if len(located) < LOCATED_SHOWN and finding.evidence:
            located.append(
                LocatedLine(place_id=places.id_for(finding.location), quote=finding.evidence)
            )

    evidence = extraction.result.evidence if extraction is not None else ()
    groups = group_passages(evidence)
    shown = []
    for group in groups[:GROUPS_SHOWN]:
        ids: list[str] = []
        for location in group.places:
            place_id = places.id_for(location)
            if place_id not in ids:
                ids.append(place_id)
        shown.append(
            GroupLine(
                quote=group.shown.quote,
                places=len(group.places),
                place_ids=tuple(ids[:PLACES_PER_GROUP]),
            )
        )
    locations = {item.location for item in evidence}
    result = extraction.result if extraction is not None else None
    ran = result is not None and result.crashed is None and result.examined > 0
    return EvidenceDigest(
        code=row.code,
        criterion=row.text,
        tier=row.tier,
        checks=tuple(checks),
        groups=tuple(shown),
        groups_total=len(groups),
        quotes_total=len(evidence),
        places_total=len(locations),
        items_total=len({location.artifact_id for location in locations}),
        examined=result.examined if ran and result is not None else None,
        passages=result.passages if ran and result is not None else None,
        located=tuple(located),
        sources=places.sources() + tuple(check_sources),
        quotes=tuple(dict.fromkeys([*(item.quote for item in evidence), *located_quotes])),
    )


def build_digests(
    rows: Iterable[RowResult],
    *,
    report: DetectionReport | None,
    extractions: Mapping[str, RowExtraction],
) -> dict[str, EvidenceDigest]:
    """A digest for each row, keyed on its code."""
    return {
        row.code: build_digest(row, report=report, extraction=extractions.get(row.code))
        for row in rows
    }


#: Heads the list of places: the one list that pairs each title with its id.
PLACES_HEADING = (
    'Places (Canvas items), each by its title and then its id. Write the title in a sentence; '
    'the id goes only in "sources":'
)


def place_line(source: Source) -> str:
    """One place as a digest lists it: the title and kind first, the id apart after them."""
    kind = source.location.artifact_kind.value if source.location else "item"
    return f"- {source.title} ({kind}); id {source.id}"


def _cite(ids: Iterable[str]) -> str:
    """The ids an evidence line may be cited by, apart from its words and labelled as the field."""
    listed = list(dict.fromkeys(ids))
    return f" [sources: {', '.join(listed)}]" if listed else ""


def shown_quote(quote: str) -> str:
    """A quote as the model is shown it: whole, or cut at a word with :data:`CUT_MARK`."""
    text = " ".join(quote.split())
    if len(text) <= QUOTE_SHOWN:
        return text
    cut = text[:QUOTE_SHOWN].rsplit(" ", 1)[0]
    return f"{cut} {CUT_MARK}"


def place_titles(sources: Sequence[Source]) -> tuple[str, ...]:
    return tuple(source.title for source in sources if source.kind == PLACE)


__all__ = [
    "CHECK",
    "CUT_MARK",
    "DIGEST_VERSION",
    "GROUPS_SHOWN",
    "PLACE",
    "PLACES_HEADING",
    "PLACES_PER_GROUP",
    "QUOTE_SHOWN",
    "CheckLine",
    "EvidenceDigest",
    "GroupLine",
    "LocatedLine",
    "Source",
    "build_digest",
    "build_digests",
    "check_title",
    "place_line",
    "place_titles",
    "shown_quote",
]
