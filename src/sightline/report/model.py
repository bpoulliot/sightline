"""The PDF course report as data: what is said, in what order, in which visual channel.

Pure and testable. It takes what :func:`sightline.voice.render_review` produced and arranges it; it
writes no sentence of its own. Headings and fixed words are phrase-bank labels and formats, values
somebody else wrote (a criterion's text, a course title, a rating word, a URL) are verbatim spans,
and every one of them is linted by item 15's register lint before :mod:`sightline.report.pdf`
turns the model into a page.

THE STRUCTURE (decided 2026-09-08, not to be re-opened here)
------------------------------------------------------------
One document, addressed to the instructional designer and forwardable to the instructor unchanged,
in this order: (a) *what this document is*; (b) counts by category and reading, with no aggregate
of any shape; (b') *what the course already does* (roadmap item 92, below), only where a
reviewer rated a criterion Sufficiently Present; (c) the action plan, by Canvas item (roadmap
item 90, below); (d) the categories the pack marks ``full`` **in full** — every sentence the
voice layer gives those rows, with quotes, counts, locations and links; (e) every other row as
**one compact line**, with the statement that the workbook holds everything; (f) the closing
narrative.

WHICH CATEGORIES PRINT IN FULL IS THE PACK'S TO SAY (roadmap item 78)
---------------------------------------------------------------------
Each section of a pack carries a ``full`` flag (:class:`sightline.rubric.pack.Section`), false by
default. The reference instrument sets it on accessibility (ACD) and interaction (ENIN), decided
2026-09-08; the RSI pack on its sections 4 and 5, the same two subjects, decided 2026-12-16. A pack
that sets it nowhere — an uploaded one, or one written before the key — prints every criterion as
one compact line, and the report says the workbook holds everything.

THE ACTION PLAN LISTS CANVAS ITEMS (roadmap item 90, decided 2026-12-16)
------------------------------------------------------------------------
Faculty fix a page at a time, so the PDF's plan is by Canvas item: each item something was located
on, with every observation located there (its criterion's code and priority, and the voice layer's
sentence, which names the place), a link to the item and, where Canvas has one, a link to its edit
screen (:func:`sightline.model.edit_path`). Observations about the course as a whole form the first
group. Within an item: the pack's priority order, then the criterion's proposed band, then course
order. Items follow by the highest priority of any observation on them, then course order.
A *fix* is an observation a check located — the thing the band is priced from. Quotes are
evidence, not fixes, and questions are the reviewer's: both stay under their criterion below and in
the workbook. **The workbook keeps the rubric's shape** (item 13's Action Plan sheet, by criterion),
which is the review of record. Nothing here is a remediation step — nothing supplies remediation
wording, and SPEC §01 forbids composing it (roadmap item 35).

*Course order* is what the review file records of it, since it keeps no copy of the course: every
check's observations and every criterion's quotes, each in the order they were made, which is the
course document's own. :func:`course_order` merges those sequences into one.

TIER A AND TIER C NEVER SHARE A VISUAL CHANNEL (SPEC §02)
---------------------------------------------------------
A row in full is split into :class:`Block` s by the ``register`` each :class:`Sentence` carries —
never by reading its text. One block per register, each with its own heading from the bank and its
own treatment in the stylesheet, so a count and a question are never set in one paragraph.

THE REVIEWER'S RATING SITS BESIDE THE PROPOSAL, NEVER IN ITS PLACE
------------------------------------------------------------------
Operator decision Q2 (2026-10-29, roadmap item 16). Where a reviewer recorded a rating, the report
carries their latest one, labelled as the reviewer's: a field after *Proposed rating* in a row in
full, a fact in a compact line. (The action plan carried a column too until item 90 made it a list
of Canvas items, which prints no reading to sit beside.) In those places the proposal is labelled
as proposed, and it keeps its band, its effort estimate and its place in the action plan;
nothing is re-banded or back-computed from the human rating. A report for a course nobody
overrode is the report item 14 printed, byte for byte: every addition is conditional on a rating
having been recorded.

HOW OFTEN HUMAN REVIEWERS AGREE, AND THE NEAR-BOUNDARY MARKER (roadmap item 24)
-------------------------------------------------------------------------------
The *what this document is* block carries :func:`sightline.voice.agreement.brief`: how often human
reviewers rating the same course independently chose the same rating, with its sample size and its
limits — a fact about the difficulty of the task, never about Sightline. It is placed before the
reviewer's-rating paragraph, so it cannot be read as describing the rating a reviewer recorded.

A row whose proposed effort sits within a margin of a band threshold carries item 12a's persisted
marker, rendered from the review file and never recomputed: a *Near a band threshold* field after
the proposal's *Estimated effort* in a row in full, a fact after the proposed reading in a compact
line. It is a distance in hours from a threshold — never a percentage, a star, a colour or a word
about how sure anything is. :func:`sightline.voice.agreement.near_boundary_legend` explains it once,
in the *what this document is* block, and only in a report that carries a marker.

A CRITERION'S QUOTES ARE PRINTED AS PASSAGE GROUPS (roadmap item 73)
--------------------------------------------------------------------
Decided 2026-12-15 (operator), after one pilot course's Engagement and Interaction section printed
at 145 pages. A criterion in full prints its verified quotes as passage groups
(:func:`sightline.extract.groups.group_passages`, through
:func:`sightline.voice.render.render_passages`): one count line, then at most
:data:`PDF_PASSAGE_GROUPS` groups, each with how many places it is in and a link to every one, then
one line naming how many further groups there are and that the workbook lists every one. A
criterion with that many groups or fewer prints them all and no such line. The groups sit in the
located-evidence block, so the A and C blocks are as they were. Nothing is dropped: the workbook
carries every group, and the Action Plan sheet every place. (The review screen also listed every
group until item 97, which shows the first five as a row's examples.)

WHAT THE COURSE ALREADY DOES, FROM THE REVIEWER'S RECORD (roadmap item 92)
-------------------------------------------------------------------------
Decided 2026-12-16 (operator). After the summary, the criteria **the reviewer rated** Sufficiently
Present — the recorded rating, never the proposal: a row the pass proposed Sufficiently Present and
nobody rated is not listed — in the pack's order, each with its code, its criterion text and at most
:data:`DOES_PASSAGE_GROUPS` of its verified passage groups (item 73's, in item 73's order), every
place linked. Every word is the bank's (``report_does_*``, which ``register.yaml``'s ``praise``
list is read in) or the course's, quoted; nothing ranks the entries and nothing counts them. A
review with no such rating prints no section at all, so a report nobody rated reads as before. The
review screen does not carry it.

THE COVERAGE STATES STAY DISTINGUISHABLE IN ONE LINE
----------------------------------------------------
A compact line carries the row's coverage in the bank's words and a *located* cell that says what
ran: a count of observations only where a check ran, "no check ran" where none did, and whether
located evidence was gathered at all. A Tier C row reads "no rating proposed", never its default.
So a clean Tier A row, a row no check examines yet and a row no check is assigned to, and a Tier B
row left at No Response and a Tier C row, each read differently.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from dataclasses import field as _field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from ..detect.base import Location, Tier
from ..extract.runner import RowExtraction
from ..model import ArtifactKind, edit_path
from ..rubric.effort import NearBoundary
from ..rubric.project import RowResult, severity_rank
from ..rubric.states import Coverage, Rating
from ..voice import agreement
from ..voice.lint import Register, Violation, default_register
from ..voice.render import (
    CHECK_QUESTION_SHAPE,
    PASSAGE_REGISTER,
    Piece,
    RenderedRow,
    Sentence,
    Voice,
    plain,
    render_passages,
    verbatim,
)
from ..workbook import WORKBOOK_FILENAME
from .loader import LoadedReview

if TYPE_CHECKING:  # pragma: no cover - typing only; sightline.suggest imports this module
    from ..suggest import Accepted as AcceptedSuggestion

#: The order the four registers' blocks take inside a row: counts, then located evidence, then the
#: question, then the limits of the pass.
REGISTER_ORDER: tuple[str, ...] = ("A", "B", "C", "D")

_TIER_LABEL = {Tier.A: "tier_A", Tier.B: "tier_B", Tier.C: "tier_C", Tier.D: "tier_D"}
_COVERAGE_LABEL = {
    Coverage.DETERMINISTIC: "coverage_deterministic",
    Coverage.NOT_YET_IMPLEMENTED: "coverage_not_yet_implemented",
    Coverage.NO_DETERMINISTIC_COVERAGE: "coverage_no_deterministic_coverage",
}
#: The roles that locate something in the course. Only these carry a Canvas link.
LOCATED_ROLES = frozenset({"finding", "quote"})

#: How many of a criterion's passage groups the PDF prints in full (roadmap item 73, decided
#: 2026-12-15). The rest are counted in one line that says where every one of them is listed.
PDF_PASSAGE_GROUPS = 5

#: How many of a criterion's passage groups the *what the course already does* section prints
#: (roadmap item 92, decided 2026-12-16): at most two verified quotes, each with its links.
DOES_PASSAGE_GROUPS = 2


class ReportError(ValueError):
    """The report cannot be built as promised: no base URL, a lint violation, a broken contract."""


# ---------------------------------------------------------------------------------------------
# The pieces
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Text:
    """A piece of text and the register it is read in."""

    register: str
    piece: Piece

    @property
    def text(self) -> str:
        return self.piece.text

    def lint(self, rules: Register, *, where: str) -> list[Violation]:
        return rules.lint(
            self.piece.text, self.register, where=where, sentence=False, spans=self.piece.spans
        )


@dataclass(frozen=True, slots=True)
class Link:
    """A Canvas link, the words it is shown with, and whether it finds the item by id.

    ``url`` is ``None`` only on the review screen, for a review file that records no base URL; the
    report refuses such a file before it builds a link.
    """

    url: str | None
    label: Text
    exact: bool = True


@dataclass(frozen=True, slots=True)
class PassageEntry:
    """One passage group: its verbatim text and how many places it is in, then every place."""

    text: Text
    places: tuple[Link, ...]


@dataclass(frozen=True, slots=True)
class Passages:
    """A criterion's verified quotes as passage groups (roadmap item 73), in the B block."""

    #: How many distinct passages, in how many places, across how many Canvas items.
    count: Text
    groups: tuple[PassageEntry, ...]
    #: Every group there is, printed or not.
    total: int
    #: The pointer to the groups not printed here; ``None`` when every group is printed.
    more: Text | None = None

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield "passages count", self.count
        for index, entry in enumerate(self.groups, start=1):
            yield f"passage group {index}", entry.text
            for place in entry.places:
                yield f"passage group {index} place", place.label
        if self.more is not None:
            yield "passages more", self.more


@dataclass(frozen=True, slots=True)
class Block:
    """One visual channel inside a row: every sentence of one register, under its own heading.

    The located-evidence block carries the row's quotes as :class:`Passages` rather than as one
    sentence per quote.
    """

    register: str
    heading: Text
    sentences: tuple[Sentence, ...]
    passages: Passages | None = None


@dataclass(frozen=True, slots=True)
class Field:
    """A labelled value in a row's header — ``Priority: Essential``."""

    name: Text
    value: Text


@dataclass(frozen=True, slots=True)
class RowDetail:
    """One criterion in full."""

    code: str
    anchor: str
    tier: str
    criterion: Text
    fields: tuple[Field, ...]
    blocks: tuple[Block, ...]
    #: The evidence summary the reviewer saved (roadmap item 97), labelled as theirs; ``None`` when
    #: nobody saved one. A draft nobody saved is never printed.
    summary: Text | None = None
    #: The revision suggestions the reviewer accepted (roadmap item 98), each labelled; a draft, a
    #: deleted suggestion and one drafted for an earlier rating are never printed.
    suggestions: tuple[Text, ...] = ()


@dataclass(frozen=True, slots=True)
class CompactLine:
    """One criterion in one line: code, criterion, reading, coverage, what was located, where."""

    code: str
    anchor: str
    tier: str
    criterion: Text
    determinacy: Text
    coverage: Text
    reading: Text
    located: Text
    links: tuple[Link, ...]
    #: Shown when there is no link, so the cell is never blank.
    no_link: Text
    #: The reviewer's recorded rating, labelled as theirs; ``None`` when none was recorded.
    reviewer: Text | None = None
    #: The near-boundary marker on the proposal's effort, labelled; ``None`` when there is none.
    near: Text | None = None
    #: The evidence summary the reviewer saved (roadmap item 97), labelled; ``None`` when none.
    summary: Text | None = None
    #: The revision suggestions the reviewer accepted (roadmap item 98), each labelled.
    suggestions: tuple[Text, ...] = ()
    #: What the row's checks ask the reviewer (roadmap item 106), one block in register C with a
    #: line per file, printed in full: a count alone would not name the file. ``None`` when none.
    questions: Block | None = None
    #: What the row's checks state beside being satisfied (roadmap item 109), one block in register
    #: A with a line per place, printed in full so the place is named. ``None`` when none.
    stated: Block | None = None


@dataclass(frozen=True, slots=True)
class Section:
    """One category of the instrument, rendered in full or compactly."""

    code: str
    anchor: str
    title: Text
    full: bool
    details: tuple[RowDetail, ...] = ()
    lines: tuple[CompactLine, ...] = ()


@dataclass(frozen=True, slots=True)
class PlanFix:
    """One observation located on a Canvas item, as the action plan lists it."""

    code: str
    #: The anchor of the criterion's entry below — in full or compact.
    target: str
    tier: str
    priority: Text
    #: The voice layer's sentence for the observation: what was located, and where.
    sentence: Sentence
    #: The check that located it; its how-to, if the bank holds one, is under :class:`HowTo`.
    detector: str = ""


@dataclass(frozen=True, slots=True)
class PlanItem:
    """One Canvas item and every observation located on it; first, those on the whole course."""

    title: Text
    #: The item in Canvas, item-level (SPEC §08); for the course-level group, the course.
    link: Link
    #: The item's edit screen, where Canvas has one and the link finds the item by id.
    edit: Link | None
    fixes: tuple[PlanFix, ...]
    #: True for the group of observations located on no single item.
    course: bool = False


@dataclass(frozen=True, slots=True)
class HowTo:
    """How to make one check's kind of fix in Canvas, printed once in the plan (roadmap item 91).

    The bank's words (:class:`sightline.voice.bank.FixHowTo`), written by a person from the pages
    it cites; never composed at review time. Only a check the plan lists a fix for, and only one
    the bank holds an entry for: a check with none prints nothing.
    """

    detector: str
    anchor: str
    #: The check's own title, as the review file records it.
    title: Text
    #: The criteria the plan lists this check's fixes under, in the order first met.
    codes: tuple[str, ...]
    text: Text
    sources: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DoesEntry:
    """One criterion the reviewer rated Sufficiently Present, and up to two of its passages."""

    code: str
    #: The anchor of the criterion's entry below — in full or compact.
    target: str
    criterion: Text
    #: At most :data:`DOES_PASSAGE_GROUPS` verified passage groups, each with every place linked.
    quotes: tuple[PassageEntry, ...]
    #: Printed in place of the quotes when the row has no verified quote; ``None`` when it has.
    no_quote: Text | None = None


@dataclass(frozen=True, slots=True)
class Does:
    """*What the course already does* (roadmap item 92): only built when it has an entry."""

    heading: Text
    intro: Text
    entries: tuple[DoesEntry, ...]

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield "does heading", self.heading
        yield "does intro", self.intro
        for entry in self.entries:
            yield f"does {entry.code} criterion", entry.criterion
            if entry.no_quote is not None:
                yield f"does {entry.code} no quote", entry.no_quote
            for index, quote in enumerate(entry.quotes, start=1):
                yield f"does {entry.code} passage {index}", quote.text
                for place in quote.places:
                    yield f"does {entry.code} passage {index} place", place.label


@dataclass(frozen=True, slots=True)
class SummaryRow:
    category: Text
    counts: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Summary:
    columns: tuple[Text, ...]
    rows: tuple[SummaryRow, ...]


@dataclass(frozen=True, slots=True)
class NarrativeSlot:
    register: str
    heading: Sentence
    sentences: tuple[Sentence, ...]


@dataclass(frozen=True, slots=True)
class ReportModel:
    """The whole report. :func:`sightline.report.pdf.to_pdf` is the only thing that prints it."""

    created: datetime
    title: Text
    course: Text
    course_link: str
    instrument: Text
    opened: Text
    running: Text
    labels: Mapping[str, Text]
    about: Text
    summary: Summary
    plan: tuple[PlanItem, ...]
    full: tuple[Section, ...]
    compact: tuple[Section, ...]
    compact_intro: Text
    narrative: tuple[NarrativeSlot, ...]
    #: Whether any reviewer's rating is carried. Every Q2 addition to the page is gated on it.
    reviewed: bool = False
    #: How often human reviewers choose the same rating: :func:`sightline.voice.agreement.brief`.
    agreement: tuple[Sentence, ...] = ()
    #: The near-boundary marker's one explanation; ``None`` when no row carries a marker.
    legend: Sentence | None = None
    #: *What the course already does* (item 92); ``None`` when the reviewer rated no row
    #: Sufficiently Present.
    does: Does | None = None
    #: One how-to per check the plan lists a fix for and the bank holds an entry for (item 91).
    howto: tuple[HowTo, ...] = ()
    #: Which of the two PDFs this is (roadmap item 99): *Evidence report*, above the course name.
    kind: Text | None = None

    # -- reading it back ------------------------------------------------------------------------

    def texts(self) -> Iterator[tuple[str, Text]]:
        """Every fixed or verbatim piece of text with a location, for the lint."""
        yield "title", self.title
        if self.kind is not None:
            yield "kind", self.kind
        yield "course", self.course
        yield "instrument", self.instrument
        yield "opened", self.opened
        yield "running", self.running
        yield "about", self.about
        yield "compact intro", self.compact_intro
        for name, label in self.labels.items():
            yield f"label {name}", label
        for index, column in enumerate(self.summary.columns):
            yield f"summary column {index + 1}", column
        for row in self.summary.rows:
            yield f"summary row {row.category.text}", row.category
        if self.does is not None:
            yield from self.does.texts()
        for item in self.plan:
            yield f"plan item {item.title.text}", item.title
            if item.edit is not None:
                yield f"plan item {item.title.text} edit", item.edit.label
            for fix in item.fixes:
                yield f"plan {fix.code} priority", fix.priority
        for entry in self.howto:
            yield f"howto {entry.detector} title", entry.title
            yield f"howto {entry.detector} id", Text("A", verbatim(entry.detector))
            yield f"howto {entry.detector}", entry.text
            for url in entry.sources:
                # A URL, printed as it is: verbatim, so a guide page's slug is not read as ours.
                yield f"howto {entry.detector} source", Text("A", verbatim(url))
        for section in (*self.full, *self.compact):
            yield f"section {section.code} title", section.title
            for detail in section.details:
                yield f"{detail.code} criterion", detail.criterion
                for field in detail.fields:
                    yield f"{detail.code} field name", field.name
                    yield f"{detail.code} field {field.name.text}", field.value
                for block in detail.blocks:
                    yield f"{detail.code} block {block.register}", block.heading
                    if block.passages is not None:
                        for where, text in block.passages.texts():
                            yield f"{detail.code} {where}", text
                if detail.summary is not None:
                    yield f"{detail.code} summary", detail.summary
                for index, text in enumerate(detail.suggestions, start=1):
                    yield f"{detail.code} suggestion {index}", text
            for line in section.lines:
                for name in ("criterion", "determinacy", "coverage", "reading", "located"):
                    yield f"{line.code} {name}", getattr(line, name)
                yield f"{line.code} no link", line.no_link
                if line.reviewer is not None:
                    yield f"{line.code} reviewer", line.reviewer
                if line.near is not None:
                    yield f"{line.code} near", line.near
                if line.summary is not None:
                    yield f"{line.code} summary", line.summary
                for index, text in enumerate(line.suggestions, start=1):
                    yield f"{line.code} suggestion {index}", text
                for link in line.links:
                    yield f"{line.code} link", link.label
                if line.questions is not None:
                    yield f"{line.code} questions", line.questions.heading
                if line.stated is not None:
                    yield f"{line.code} stated", line.stated.heading

    def sentences(self) -> Iterator[tuple[str, Sentence]]:
        """Every rendered sentence the report prints, with a location."""
        for sentence in self.agreement:
            yield f"about {sentence.shape}", sentence
        if self.legend is not None:
            yield f"about {self.legend.shape}", self.legend
        for item in self.plan:
            for fix in item.fixes:
                yield f"plan {fix.code} {fix.sentence.shape}", fix.sentence
        for section in self.full:
            for detail in section.details:
                for block in detail.blocks:
                    for sentence in block.sentences:
                        yield f"{detail.code} {sentence.shape}", sentence
        for section in self.compact:
            for line in section.lines:
                for block in (line.stated, line.questions):
                    for sentence in block.sentences if block else ():
                        yield f"{line.code} {sentence.shape}", sentence
        for slot in self.narrative:
            yield f"narrative {slot.heading.shape}", slot.heading
            for sentence in slot.sentences:
                yield f"narrative {sentence.shape}", sentence

    def violations(self, register: Register | None = None) -> list[Violation]:
        rules = register or default_register()
        found = [v for where, text in self.texts() for v in text.lint(rules, where=where)]
        found.extend(v for where, s in self.sentences() for v in s.lint(rules, where=where))
        return found

    def sources(self) -> Iterator[tuple[str, str]]:
        """Every source a how-to cites (item 91): the only links that are not Canvas links."""
        for entry in self.howto:
            for url in entry.sources:
                yield f"howto {entry.detector}", url

    def links(self) -> Iterator[tuple[str, str]]:
        """Every Canvas link the report carries, with where it is. Sources are :meth:`sources`."""
        yield "course", self.course_link
        if self.does is not None:
            for entry in self.does.entries:
                for quote in entry.quotes:
                    for place in quote.places:
                        if place.url:
                            yield f"does {entry.code}", place.url
        for item in self.plan:
            if item.link.url:
                yield "plan", item.link.url
            if item.edit is not None and item.edit.url:
                yield "plan edit", item.edit.url
        for section in self.full:
            for detail in section.details:
                for block in detail.blocks:
                    for sentence in block.sentences:
                        if sentence.link:
                            yield detail.code, sentence.link
                    if block.passages is not None:
                        for entry in block.passages.groups:
                            for place in entry.places:
                                if place.url:
                                    yield detail.code, place.url
        for section in self.compact:
            for line in section.lines:
                for link in line.links:
                    yield line.code, link.url
                for block in (line.stated, line.questions):
                    for sentence in block.sentences if block else ():
                        if sentence.link:
                            yield line.code, sentence.link


# ---------------------------------------------------------------------------------------------
# Building it
# ---------------------------------------------------------------------------------------------


def anchor_for(code: str) -> str:
    """An element id for a criterion code. ``ASFE 7`` -> ``row-ASFE-7``; codes are unique."""
    return "row-" + re.sub(r"[^A-Za-z0-9]+", "-", code).strip("-")


def build_report(
    review: LoadedReview,
    *,
    created: datetime,
    overrides: Mapping[str, Rating] | None = None,
    summaries: Mapping[str, str] | None = None,
    suggestions: Mapping[str, Sequence[AcceptedSuggestion]] | None = None,
    voice: Voice | None = None,
    register: Register | None = None,
) -> ReportModel:
    """The report model for one loaded review, linted, or :class:`ReportError`.

    ``created`` is the one timestamp the document carries — the moment a person opened the review
    (:meth:`sightline.batch.gate.ExportGate.require_open`), never the clock. ``overrides`` is the
    reviewer's latest rating per row code (:func:`sightline.rubric.overrides.reviewer_ratings`);
    empty or ``None`` prints the report exactly as it was before item 16. ``summaries`` is the
    evidence summary the reviewer saved per row code (:func:`sightline.summary.approved_summaries`,
    roadmap item 97), printed with the criterion and labelled as the reviewer's; empty or ``None``
    prints none, so a report nobody saved a summary for is unchanged. ``suggestions`` is the
    revision suggestions the reviewer accepted per row code
    (:func:`sightline.suggest.accepted_suggestions`, roadmap item 98), printed with the criterion
    and labelled as accepted by the reviewer; empty or ``None`` prints none.
    """
    if not review.base_url:
        raise ReportError(
            "The review file records no Canvas base URL, and every located item in the report "
            "carries a link built from it."
        )
    if created.tzinfo is None:
        raise ReportError("created must be timezone-aware; the report records UTC")
    voice = voice or Voice()
    rules = register or default_register()
    projection = review.projection
    rendered = review.render(voice)
    if [row.code for row in projection.rows] != [row.code for row in rendered.rows]:
        raise ReportError("the rendered review does not follow the projection's row order")
    by_code = {row.code: row for row in rendered.rows}
    reviewed = dict(overrides or {})
    unknown = sorted(set(reviewed) - set(by_code))
    if unknown:
        raise ReportError(
            f"a reviewer's rating was given for {unknown}, which this review has no row for"
        )
    saved = {code: text for code, text in (summaries or {}).items() if text and text.strip()}
    stray = sorted(set(saved) - set(by_code))
    if stray:
        raise ReportError(
            f"a saved summary was given for {stray}, which this review has no row for"
        )
    accepted = {code: tuple(items) for code, items in (suggestions or {}).items() if items}
    stray = sorted(set(accepted) - set(by_code))
    if stray:
        raise ReportError(
            f"an accepted suggestion was given for {stray}, which this review has no row for"
        )
    ctx = _Builder(
        voice=voice, review=review, overrides=reviewed, summaries=saved, suggestions=accepted
    )

    titles = {section.code: section.title for section in review.pack.sections}
    order = [section.code for section in review.pack.sections]
    rows_by_section: dict[str, list[RowResult]] = {}
    for row in projection.rows:
        rows_by_section.setdefault(row.section, []).append(row)
    order.extend(code for code in rows_by_section if code not in order)

    # Which categories print in full is the pack's to say, section by section (roadmap item 78).
    # A section the review holds rows for but the pack does not declare prints compactly.
    in_full = {section.code for section in review.pack.sections if section.full}
    full: list[Section] = []
    compact: list[Section] = []
    for code in order:
        members = rows_by_section.get(code)
        if not members:
            continue
        title = Text("A", verbatim(titles.get(code, code)))
        if code in in_full:
            full.append(
                Section(
                    code=code,
                    anchor=f"section-{anchor_for(code)}",
                    title=ctx.fragment("report_full_heading", title=verbatim(title.text)),
                    full=True,
                    details=tuple(ctx.detail(row, by_code[row.code]) for row in members),
                )
            )
        else:
            compact.append(
                Section(
                    code=code,
                    anchor=f"section-{anchor_for(code)}",
                    title=title,
                    full=False,
                    lines=tuple(ctx.compact(row, by_code[row.code]) for row in members),
                )
            )

    plan = ctx.plan(by_code)
    howto = ctx.howto(plan)
    does = ctx.does(by_code)

    marked = any(row.near_boundary is not None for row in projection.rows)
    course_name = review.course_name or review.course_id or ""
    instrument = verbatim(review.pack.name)
    stamp = created.astimezone(UTC)
    model = ReportModel(
        created=stamp,
        # Retitled when the course report was split from it (roadmap item 99): the title block is
        # all that differs from the PDF before, and the review screen keeps report_title.
        title=ctx.fragment(
            "evidence_report_title", course=verbatim(course_name), instrument=instrument
        ),
        kind=ctx.label("evidence_report_kind"),
        course=Text("A", verbatim(course_name)),
        course_link=(
            f"{review.base_url.rstrip('/')}/courses/{review.course_id}"
            if review.course_id
            else review.base_url
        ),
        instrument=ctx.fragment(
            "report_instrument", instrument=instrument, version=verbatim(review.pack.version)
        ),
        opened=ctx.fragment("report_opened", date=plain(f"{stamp:%Y-%m-%d %H:%M} UTC")),
        running=ctx.fragment("report_running", course=verbatim(course_name), instrument=instrument),
        labels={name: ctx.label(name) for name in _LABELS},
        about=ctx.fragment("report_about", instrument=instrument),
        summary=ctx.summary(),
        plan=plan,
        full=tuple(full),
        compact=tuple(compact),
        compact_intro=ctx.fragment("report_compact_intro", workbook=verbatim(WORKBOOK_FILENAME)),
        narrative=tuple(
            NarrativeSlot(
                register=slot.heading.register, heading=slot.heading, sentences=slot.sentences
            )
            for slot in rendered.narrative.slots
        ),
        reviewed=bool(reviewed),
        agreement=agreement.brief(voice=voice),
        legend=(agreement.near_boundary_legend(projection.effort, voice=voice) if marked else None),
        does=does,
        howto=howto,
    )
    _check(model, rules)
    return model


#: The labels a template prints as headings or column names.
_LABELS: tuple[str, ...] = (
    "report_about_heading",
    "report_summary_heading",
    "report_summary_intro",
    "report_plan_heading",
    "report_plan_intro",
    "report_plan_none",
    "report_plan_course",
    "report_plan_edit",
    "report_compact_heading",
    "report_narrative_heading",
    "report_col_located",
    "report_col_where",
    "col_code",
    "col_criterion",
    "col_priority",
    "col_rating",
    "col_determinacy",
    "col_coverage",
    "link_search",
    "col_reviewer_rating",
    "reviewer_none",
    "report_reviewer_intro",
    "report_howto_heading",
    "report_howto_intro",
    "report_howto_source",
    "report_howto_codes",
)


@dataclass(frozen=True, slots=True)
class _Builder:
    voice: Voice
    review: LoadedReview
    overrides: Mapping[str, Rating]
    summaries: Mapping[str, str] = _field(default_factory=dict)
    suggestions: Mapping[str, tuple[AcceptedSuggestion, ...]] = _field(default_factory=dict)

    def label(self, name: str) -> Text:
        register, piece = self.voice.label(name)
        return Text(register, piece)

    def fragment(self, name: str, **values: Piece | str | int) -> Text:
        register, _ = self.voice.bank.fmt(name)
        return Text(register, self.voice.fragment(name, **values))

    # -- shared cells ---------------------------------------------------------------------------

    def reading(self, row: RowResult) -> Text:
        """A Tier C row proposes nothing, so it never shows the default as its reading."""
        if row.tier is Tier.C:
            return self.label("report_reading_question")
        return Text("A", verbatim(row.label))

    def labelled_reading(self, row: RowResult) -> Text:
        """The proposal where it stands unlabelled beside a reviewer's rating: called proposed."""
        if row.code not in self.overrides or row.tier is Tier.C:
            return self.reading(row)
        return self.fragment("report_proposed_reading", label=verbatim(row.label))

    def human_label(self, row: RowResult) -> Text | None:
        """The instrument's word for the reviewer's rating on this row, or ``None``."""
        human = self.overrides.get(row.code)
        if human is None:
            return None
        return Text("A", verbatim(_rating_word(self.review, human)))

    def reviewer_fact(self, row: RowResult) -> Text | None:
        """The reviewer's rating as a labelled fact, for a compact line. ``None`` if none."""
        human = self.overrides.get(row.code)
        if human is None:
            return None
        return self.fragment(
            "report_reviewer_reading", label=verbatim(_rating_word(self.review, human))
        )

    def saved_summary(self, row: RowResult) -> Text | None:
        """The summary the reviewer saved for this row, labelled as theirs (item 97), or None."""
        text = self.summaries.get(row.code)
        if text is None:
            return None
        return self.fragment("report_summary_saved", text=verbatim(" ".join(text.split())))

    def accepted_suggestions(self, row: RowResult) -> tuple[Text, ...]:
        """The revision suggestions the reviewer accepted for this row (item 98), each labelled
        as accepted, an optional enhancement as optional; empty when none was accepted."""
        return tuple(
            self.fragment(
                "report_suggestion_optional" if item.optional else "report_suggestion",
                text=verbatim(" ".join(item.text.split())),
            )
            for item in self.suggestions.get(row.code, ())
        )

    def near(self, near: NearBoundary) -> Text:
        """Item 12a's persisted marker, as the run recorded it: hours, a distance, a threshold."""
        return Text("A", near_boundary_piece(self.voice, near, _rating_words(self.review)))

    def priority(self, row: RowResult) -> Text:
        if row.priority is None:
            return self.fragment("no_priority")
        return Text("A", verbatim(row.priority))

    def located(self, row: RowResult, rendered: RenderedRow) -> Text:
        """What ran and what it located. Never a bare zero where nothing ran."""
        parts: list[tuple[str, Piece]] = []
        if row.contributions:
            parts.append(("A", self.voice.count(len(row.findings), "observation")))
        else:
            parts.append(self.voice.label("report_no_check_ran"))
        if row.needs_extraction:
            if row.code in self.review.extractions:
                quotes = len(rendered.by_role("quote"))
                parts.append(("B", self.voice.count(quotes, "quote")))
            else:
                parts.append(self.voice.label("report_not_gathered"))
        questions = len(rendered.by_role("question"))
        if questions:
            parts.append(("C", self.voice.count(questions, "question")))
        # The cell is read in its weakest register: a C part makes the whole cell C, so the lint
        # holds it to the stricter list rather than excusing the question inside an A cell.
        register = max((register for register, _ in parts), key=REGISTER_ORDER.index)
        return Text(register, self.voice.listing([piece for _, piece in parts]))

    # -- the three row forms --------------------------------------------------------------------

    def detail(self, row: RowResult, rendered: RenderedRow) -> RowDetail:
        fields = [
            Field(self.label("col_priority"), self.priority(row)),
            Field(self.label("col_determinacy"), self.label(_TIER_LABEL[row.tier])),
            Field(self.label("col_coverage"), self.label(_COVERAGE_LABEL[row.coverage])),
            Field(self.label("col_rating"), self.reading(row)),
        ]
        human = self.human_label(row)
        if human is not None:
            fields.append(Field(self.label("col_reviewer_rating"), human))
        if row.rating.is_band and row.hours is not None:
            name = (
                "effort_calibrated"
                if self.review.projection.effort.calibrated
                else "effort_placeholder"
            )
            fields.append(
                Field(
                    self.label("col_effort"),
                    self.fragment(name, hours=plain(f"{row.hours:g} h")),
                )
            )
        if row.near_boundary is not None:
            fields.append(Field(self.label("col_near_boundary"), self.near(row.near_boundary)))
        return RowDetail(
            code=row.code,
            anchor=anchor_for(row.code),
            tier=row.tier.value,
            criterion=Text("A", verbatim(row.text)),
            fields=tuple(fields),
            blocks=blocks_of(
                rendered.sentences,
                self.voice,
                passages_of(
                    rendered,
                    self.review.extractions.get(row.code),
                    self.voice,
                    base_url=self.review.base_url,
                    shown=PDF_PASSAGE_GROUPS,
                ),
            ),
            summary=self.saved_summary(row),
            suggestions=self.accepted_suggestions(row),
        )

    def compact(self, row: RowResult, rendered: RenderedRow) -> CompactLine:
        return CompactLine(
            code=row.code,
            anchor=anchor_for(row.code),
            tier=row.tier.value,
            criterion=Text("A", verbatim(row.text)),
            determinacy=self.label(_TIER_LABEL[row.tier]),
            coverage=self.label(_COVERAGE_LABEL[row.coverage]),
            reading=self.labelled_reading(row),
            located=self.located(row, rendered),
            links=_artifact_links(rendered, self.voice),
            no_link=self.label("report_nothing_to_link"),
            reviewer=self.reviewer_fact(row),
            near=(
                self.fragment("near_boundary_fact", marker=self.near(row.near_boundary).piece)
                if row.near_boundary is not None
                else None
            ),
            summary=self.saved_summary(row),
            suggestions=self.accepted_suggestions(row),
            questions=self.check_questions(row, rendered),
            stated=self.stated_facts(row, rendered),
        )

    def stated_facts(self, row: RowResult, rendered: RenderedRow) -> Block | None:
        """What the row's checks state beside being satisfied (item 109), as one block, or None."""
        stated = rendered.by_role("stated")
        if len(stated) != len(row.stated):
            raise ReportError(
                f"{row.code}: the renderer stated {len(stated)} fact(s) and the checks hold "
                f"{len(row.stated)}"
            )
        return blocks_of(stated, self.voice)[0] if stated else None

    def check_questions(self, row: RowResult, rendered: RenderedRow) -> Block | None:
        """The files the row's checks ask the reviewer about (item 106), as one block, or None."""
        asked = tuple(s for s in rendered.sentences if s.shape == CHECK_QUESTION_SHAPE)
        if len(asked) != len(row.questions):
            raise ReportError(
                f"{row.code}: the renderer asked {len(asked)} question(s) about files and the "
                f"checks hold {len(row.questions)}"
            )
        if not asked:
            return None
        blocks = blocks_of(asked, self.voice)
        return blocks[0]

    # -- the action plan, by Canvas item (roadmap item 90) ---------------------------------------

    def plan(self, by_code: Mapping[str, RenderedRow]) -> tuple[PlanItem, ...]:
        """Every observation, grouped by the Canvas item it is located on, in the decided order."""
        projection = self.review.projection
        position = {row.code: index for index, row in enumerate(projection.rows)}
        groups: dict[str, list[tuple[tuple[int, ...], PlanFix, Location, Sentence]]] = {}
        for row in projection.rows:
            sentences = by_code[row.code].by_role("finding")
            if len(sentences) != len(row.findings):
                raise ReportError(
                    f"{row.code}: the renderer gave {len(sentences)} observation line(s) for "
                    f"{len(row.findings)} observation(s); the plan would not stand for them"
                )
            for index, (finding, sentence) in enumerate(zip(row.findings, sentences, strict=True)):
                location = finding.location
                key = (
                    projection.priority_rank(row.priority),
                    severity_rank(row.rating),
                    location.line is None,
                    location.line or 0,
                    position[row.code],
                    index,
                )
                fix = PlanFix(
                    code=row.code,
                    target=anchor_for(row.code),
                    tier=row.tier.value,
                    priority=self.priority(row),
                    sentence=sentence,
                    detector=finding.detector,
                )
                groups.setdefault(location.artifact_id, []).append((key, fix, location, sentence))

        order = course_order(_course_sequences(self.review))
        items: list[tuple[tuple[int, int, int, str], PlanItem]] = []
        for artifact_id, members in groups.items():
            members.sort(key=lambda member: member[0])
            _, _, location, sentence = members[0]
            course = location.artifact_kind is ArtifactKind.COURSE
            rank = (
                0 if course else 1,
                members[0][0][0],
                order.get(artifact_id, len(order)),
                artifact_id,
            )
            fixes = tuple(fix for _, fix, _, _ in members)
            items.append((rank, self.plan_item(location, sentence, fixes, course=course)))
        items.sort(key=lambda item: item[0])
        return tuple(item for _, item in items)

    def plan_item(
        self, location: Location, sentence: Sentence, fixes: tuple[PlanFix, ...], *, course: bool
    ) -> PlanItem:
        title = self.label("report_plan_course") if course else Text("A", verbatim(location.title))
        link = Link(url=sentence.link, label=title, exact=sentence.link_exact)
        edit = None
        path = edit_path(location.canvas_path) if location.link_exact and not course else None
        if path is not None and self.review.base_url:
            edit = Link(
                url=f"{self.review.base_url.rstrip('/')}{path}",
                label=self.label("report_plan_edit"),
            )
        return PlanItem(title=title, link=link, edit=edit, fixes=fixes, course=course)

    # -- how to make each check's fixes (roadmap item 91) ---------------------------------------

    def howto(self, plan: Sequence[PlanItem]) -> tuple[HowTo, ...]:
        """One entry per check the plan lists a fix for, in the order the plan first lists it.

        Only checks the bank holds a how-to for. Nothing stands in for a missing one: a generic
        line would read as advice about a fix nobody wrote advice for.
        """
        codes: dict[str, list[str]] = {}
        for item in plan:
            for fix in item.fixes:
                seen = codes.setdefault(fix.detector, [])
                if fix.code not in seen:
                    seen.append(fix.code)
        out: list[HowTo] = []
        for detector, under in codes.items():
            entry = self.voice.bank.fix(detector)
            if entry is None:
                continue
            result = self.review.report.by_detector(detector)
            out.append(
                HowTo(
                    detector=detector,
                    anchor=f"howto-{detector}",
                    title=Text("A", verbatim(result.title if result is not None else detector)),
                    codes=tuple(under),
                    text=Text(entry.register, plain(entry.text)),
                    sources=entry.sources,
                )
            )
        return tuple(out)

    # -- what the course already does (roadmap item 92) -----------------------------------------

    def does(self, by_code: Mapping[str, RenderedRow]) -> Does | None:
        """The rows the reviewer rated Sufficiently Present, in the pack's order, or ``None``.

        Read from the reviewer's record alone: a row the pass proposed Sufficiently Present that no
        reviewer rated is not listed, and a row the reviewer rated otherwise is not either.
        """
        entries: list[DoesEntry] = []
        for row in self.review.projection.rows:
            if self.overrides.get(row.code) is not Rating.SUFFICIENTLY_PRESENT:
                continue
            passages = passages_of(
                by_code[row.code],
                self.review.extractions.get(row.code),
                self.voice,
                base_url=self.review.base_url,
                shown=DOES_PASSAGE_GROUPS,
            )
            quotes = passages.groups if passages is not None else ()
            entries.append(
                DoesEntry(
                    code=row.code,
                    target=anchor_for(row.code),
                    criterion=Text("A", verbatim(row.text)),
                    quotes=quotes,
                    no_quote=None if quotes else self.label("report_does_no_quote"),
                )
            )
        if not entries:
            return None
        return Does(
            heading=self.label("report_does_heading"),
            intro=self.fragment(
                "report_does_intro",
                label=verbatim(_rating_word(self.review, Rating.SUFFICIENTLY_PRESENT)),
                workbook=verbatim(WORKBOOK_FILENAME),
            ),
            entries=tuple(entries),
        )

    # -- the summary ----------------------------------------------------------------------------

    def summary(self) -> Summary:
        """Counts of rows per category and reading. Counts only: nothing is added up."""
        projection = self.review.projection
        scale = projection.rating_scale or self.review.pack.rating_scale
        columns: list[tuple[str, Text]] = [
            (Rating.SUFFICIENTLY_PRESENT.value, Text("A", verbatim(scale.sufficiently_present)))
        ]
        columns.extend((band.rating, Text("A", verbatim(band.label))) for band in scale.bands)
        columns.append((Rating.NO_RESPONSE.value, Text("A", verbatim(scale.no_response))))
        columns.append((Rating.NOT_APPLICABLE.value, Text("A", verbatim(scale.not_applicable))))
        columns.append(("question", self.label("report_summary_question")))
        keys = [key for key, _ in columns]

        titles = {section.code: section.title for section in self.review.pack.sections}
        seen: dict[str, dict[str, int]] = {}
        for row in projection.rows:
            key = "question" if row.tier is Tier.C else row.rating.value
            seen.setdefault(row.section, dict.fromkeys(keys, 0))[key] += 1
        return Summary(
            columns=tuple(text for _, text in columns),
            rows=tuple(
                SummaryRow(
                    category=Text("A", verbatim(titles.get(section, section))),
                    counts=tuple(str(counts[key]) for key in keys),
                )
                for section, counts in seen.items()
            ),
        )


def course_order(sequences: Iterable[Sequence[str]]) -> dict[str, int]:
    """One order for every id the sequences name, keeping each sequence's own order where it can.

    Each sequence is a run of artifact ids in the order something walked the course. An id is
    placed once everything that came before it in any sequence is placed; where nothing constrains
    the choice, or two sequences disagree (a cycle), the id first seen in the input goes first.
    Deterministic: equal input, equal output.
    """
    first: dict[str, int] = {}
    after: dict[str, set[str]] = {}
    for sequence in sequences:
        previous: str | None = None
        for node in sequence:
            first.setdefault(node, len(first))
            after.setdefault(node, set())
            if previous is not None and previous != node:
                after[previous].add(node)
            previous = node
    waiting = dict.fromkeys(first, 0)
    for successors in after.values():
        for node in successors:
            waiting[node] += 1
    placed: dict[str, int] = {}
    remaining = sorted(first, key=first.__getitem__)
    while remaining:
        node = next((n for n in remaining if waiting[n] == 0), remaining[0])
        placed[node] = len(placed)
        remaining.remove(node)
        for successor in after[node]:
            waiting[successor] -= 1
    return placed


def _course_sequences(review: LoadedReview) -> Iterator[tuple[str, ...]]:
    """What the review file records of course order: each check's observations, then each
    criterion's verified quotes, each in the order they were made."""
    for result in review.report.results:
        yield tuple(finding.location.artifact_id for finding in result.findings)
    for row in review.projection.rows:
        extraction = review.extractions.get(row.code)
        if extraction is not None:
            yield tuple(evidence.location.artifact_id for evidence in extraction.result.evidence)


def _rating_words(review: LoadedReview) -> dict[str, str]:
    """The instrument's own word for every rating, keyed on its value, from the review's scale."""
    scale = review.projection.rating_scale or review.pack.rating_scale
    words = {
        Rating.SUFFICIENTLY_PRESENT.value: scale.sufficiently_present,
        Rating.NO_RESPONSE.value: scale.no_response,
        Rating.NOT_APPLICABLE.value: scale.not_applicable,
    }
    words.update({band.rating: band.label for band in scale.bands})
    return words


def _rating_word(review: LoadedReview, rating: Rating) -> str:
    """The instrument's own word for ``rating``, from the scale the review was made with."""
    return _rating_words(review)[rating.value]


#: The public name: revision suggestions (roadmap item 98) give the model the reviewer's rating in
#: the instrument's own word.
rating_word = _rating_word


def near_boundary_piece(voice: Voice, near: NearBoundary, words: Mapping[str, str]) -> Piece:
    """Item 12a's near-boundary marker in the bank's words: the proposal's estimated hours, their
    distance from the threshold between two named bands, and the margin applied. ``words`` maps a
    rating value to the instrument's word for it. A distance, never a percentage or a likelihood.
    """
    return voice.fragment(
        "near_boundary",
        hours=plain(f"{near.hours:g} h"),
        distance=plain(f"{near.distance_hours:g} h"),
        below=verbatim(words.get(near.below, near.below)),
        above=verbatim(words.get(near.above, near.above)),
        threshold=plain(f"{near.threshold_hours:g} h"),
        margin=plain(f"{near.margin_hours:g} h"),
    )


def blocks_of(
    sentences: Sequence[Sentence], voice: Voice, passages: Passages | None = None
) -> tuple[Block, ...]:
    """A row's sentences split into one block per register, in :data:`REGISTER_ORDER`.

    Chosen from ``Sentence.register`` alone. Reading order inside a block is the renderer's. With
    ``passages`` (:func:`passages_of`), the row's quote sentences are left out and the passage
    groups that stand for them close the located-evidence block instead.
    """
    if passages is not None:
        sentences = [sentence for sentence in sentences if sentence.role != "quote"]
    blocks = []
    for register in REGISTER_ORDER:
        members = tuple(sentence for sentence in sentences if sentence.register == register)
        grouped = passages if register == PASSAGE_REGISTER else None
        if members or grouped is not None:
            label_register, piece = voice.label(f"report_block_{register}")
            blocks.append(
                Block(
                    register=register,
                    heading=Text(label_register, piece),
                    sentences=members,
                    passages=grouped,
                )
            )
    return tuple(blocks)


def passages_of(
    rendered: RenderedRow,
    extraction: RowExtraction | None,
    voice: Voice,
    *,
    base_url: str | None,
    shown: int | None = None,
) -> Passages | None:
    """The row's quotes as passage groups, or ``None`` when the row renders no quote.

    ``shown`` is how many groups to print, the rest counted in a pointer line (the PDF passes
    :data:`PDF_PASSAGE_GROUPS`, the review screen :data:`sightline.review.screen.EXAMPLES`);
    ``None`` prints every group. The groups are
    made from the same evidence the renderer quoted, one quote sentence per verified quote, and a
    row whose two disagree is refused rather than printed short.
    """
    quotes = rendered.by_role("quote")
    if not quotes:
        return None
    evidence = extraction.result.evidence if extraction is not None else ()
    if len(evidence) != len(quotes):
        raise ReportError(
            f"{rendered.code}: the renderer quoted {len(quotes)} passage(s) and the review file "
            f"holds {len(evidence)} verified quote(s); the groups would not stand for the quotes"
        )
    grouped = render_passages(evidence, voice=voice, base_url=base_url)
    assert grouped is not None  # evidence is not empty: it matches a non-empty run of quotes
    printed = grouped.groups if shown is None else grouped.groups[:shown]
    more = None if shown is None else grouped.more(voice, shown, workbook=WORKBOOK_FILENAME)
    place_register, _ = voice.bank.fmt("place")
    return Passages(
        count=Text(PASSAGE_REGISTER, grouped.count),
        groups=tuple(
            PassageEntry(
                text=Text(PASSAGE_REGISTER, entry.head),
                places=tuple(
                    Link(
                        url=place.link,
                        label=Text(place_register, place.piece),
                        exact=place.link_exact,
                    )
                    for place in entry.places
                ),
            )
            for entry in printed
        ),
        total=len(grouped.groups),
        more=None if more is None else Text(PASSAGE_REGISTER, more),
    )


def _artifact_links(rendered: RenderedRow, voice: Voice) -> tuple[Link, ...]:
    """One link per distinct Canvas item something was located in, in first-seen order."""
    seen: dict[str, Link] = {}
    for sentence in rendered.sentences:
        if sentence.role not in LOCATED_ROLES or not sentence.link or sentence.link in seen:
            continue
        title = _place_title(sentence)
        seen[sentence.link] = Link(
            url=sentence.link, label=Text("A", verbatim(title)), exact=sentence.link_exact
        )
    return tuple(seen.values())


def _place_title(sentence: Sentence) -> str:
    """The artifact title the sentence names: its first verbatim span, which is the place."""
    return sentence.verbatim[0] if sentence.verbatim else sentence.link or ""


def _check(model: ReportModel, rules: Register) -> None:
    problems = [violation.line() for violation in model.violations(rules)]
    for where, text in model.texts():
        if not text.text.strip():
            problems.append(f"{where} is empty")
    for item in model.plan:
        if not item.link.url:
            problems.append(f"plan item {item.title.text} has no Canvas link")
        if not item.fixes:
            problems.append(f"plan item {item.title.text} lists nothing")
        problems.extend(
            f"plan {fix.code}: {fix.sentence.shape} is not an observation in register A"
            for fix in item.fixes
            if fix.sentence.role != "finding" or fix.sentence.register != "A"
        )
    planned = {fix.detector for item in model.plan for fix in item.fixes}
    detectors = [entry.detector for entry in model.howto]
    if len(set(detectors)) != len(detectors):
        problems.append("a check's how-to is printed more than once")
    for entry in model.howto:
        if entry.detector not in planned:
            problems.append(f"howto {entry.detector}: the plan lists no fix from this check")
        if not entry.sources:
            problems.append(f"howto {entry.detector}: cites no source")
    if model.does is not None:
        if not model.does.entries:
            problems.append("the already-does section is built with no entry")
        for entry in model.does.entries:
            if len(entry.quotes) > DOES_PASSAGE_GROUPS:
                problems.append(f"does {entry.code}: more than {DOES_PASSAGE_GROUPS} passages")
            if (entry.no_quote is None) != bool(entry.quotes):
                problems.append(f"does {entry.code}: prints both or neither of quotes and no-quote")
            problems.extend(
                f"does {entry.code}: passage {index} has a place with no Canvas link"
                for index, quote in enumerate(entry.quotes, start=1)
                if not quote.places or any(not place.url for place in quote.places)
            )
    if any(item.course for item in model.plan[1:]):
        problems.append("the course-level observations are not one group at the top of the plan")
    for section in model.full:
        for detail in section.details:
            for block in detail.blocks:
                registers = {sentence.register for sentence in block.sentences}
                if block.passages is not None:
                    registers |= {block.passages.count.register}
                    registers |= {entry.text.register for entry in block.passages.groups}
                    if block.passages.more is not None:
                        registers.add(block.passages.more.register)
                if registers != {block.register}:
                    problems.append(
                        f"{detail.code}: a block for register {block.register} holds "
                        f"{sorted(registers)}"
                    )
                problems.extend(
                    f"{detail.code}: {sentence.shape} locates something and has no Canvas link"
                    for sentence in block.sentences
                    if sentence.role in LOCATED_ROLES and not sentence.link
                )
                if block.passages is not None:
                    problems.extend(
                        f"{detail.code}: passage group {index} has a place with no Canvas link"
                        for index, entry in enumerate(block.passages.groups, start=1)
                        if not entry.places or any(not place.url for place in entry.places)
                    )
    if problems:
        raise ReportError("the report breaks its contract:\n  " + "\n  ".join(problems))


__all__ = [
    "LOCATED_ROLES",
    "REGISTER_ORDER",
    "Block",
    "CompactLine",
    "DOES_PASSAGE_GROUPS",
    "Does",
    "DoesEntry",
    "Field",
    "Link",
    "NarrativeSlot",
    "PDF_PASSAGE_GROUPS",
    "PassageEntry",
    "Passages",
    "HowTo",
    "PlanFix",
    "PlanItem",
    "ReportError",
    "ReportModel",
    "RowDetail",
    "Section",
    "Summary",
    "SummaryRow",
    "Text",
    "anchor_for",
    "blocks_of",
    "build_report",
    "course_order",
    "near_boundary_piece",
    "passages_of",
]
