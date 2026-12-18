"""The review screen as data: what a designer sees for a course, in which channel (item 16).

Pure and testable, in the shape of item 14's report model (:mod:`sightline.report.model`), whose
pieces it reuses. It takes the course as :mod:`sightline.report.loader` reads it back — the review
file the run saved; nothing is re-run — and the latest override record per row, and arranges them.
It writes no sentence of its own: the sentences are :func:`sightline.voice.render_review`'s, the
fixed words are phrase-bank labels and formats, and the values somebody else wrote (a criterion, a
course title, a rating word, a reviewer's name or note) are verbatim spans. Every piece is linted by
item 15's register lint before a template sees it.

THE DECISIONS THIS IS BUILT TO (roadmap item 16; SPEC §02, §09)
---------------------------------------------------------------
- **Grouped by rubric category, in the instrument's own order** (decided 2026-09-08). Severity is a
  *sort* and a *filter* inside a category, never a second grouping. A view is its query parameters,
  so it is linkable.
- **Tier is visible on every row**, as the ink-density chip from ``docs/tokens.css``. A row's
  sentences are set in one block per register (:func:`sightline.report.model.blocks_of`), so a Tier
  A count and a Tier C question never share a channel.
- **A summary, the count lines, and up to five examples; no full list** (roadmap item 97, decided
  2026-12-17: the screen had become "a Charles Dickens novel"). Each row opens with its evidence
  summary: the model's draft, checked again here against the evidence before it is shown
  (:func:`sightline.summary.shown_summary`) and labelled as the model's, or the text the reviewer
  saved, labelled as theirs; a draft that fails the check is not shown and the row says why. The
  reviewer can edit it, and the saved text is what a report prints. Then the row's count lines: each
  check condensed to one line with its count and its top three Canvas items
  (:func:`sightline.voice.render.condensed_check_lines`), and the located-evidence count. Then **one
  expander holding at most** :data:`EXAMPLES` **examples**: passage groups first, most places first
  (item 73's order, :func:`sightline.extract.groups.group_passages`), each with every place's link;
  then located items and observations, most repeated item first. Every group, quote and observation
  is listed in the workbook, and the screen says so. A row's checklist (item 86) is still listed in
  full: the workbook's Checklist cell names this screen for the lines it cannot hold.
- **A Tier C row opens with nothing selected**, its evidence shown, and stays *unresolved* until a
  rating is recorded for it. Tier A, B and D rows open with the proposal selected, so recording one
  unchanged — with a note, say — records a confirmation, which item 12a counts as calibration data.
- **There is no bulk-accept of any kind.** Every rating is recorded by one form for one row.
- **The reviewer's rating never replaces the proposal.** Both are shown, each labelled.
- **No aggregate**, with one exception. Counts by category and reading, never added up; a count of
  unresolved questions is work remaining. No progress bar, no percentage, no course score, no run
  count. The exception is the **course colour** (roadmap item 96, decided 2026-12-17, operator):
  a stoplight on the index, computed by :func:`sightline.rubric.colour.course_colour` from the
  reviewer's recorded ratings only, printed with the counts it came from and the criteria the
  reviewer left out as Not Applicable, and shown not at all while a criterion is unrated. Every
  row proposed or recorded Not Applicable carries a warning saying what that does to the count.

HOW OFTEN HUMAN REVIEWERS AGREE, AND THE NEAR-BOUNDARY MARKER (roadmap item 24)
-------------------------------------------------------------------------------
Every row closes with :func:`sightline.voice.agreement.brief` — how often human reviewers rating the
same course independently chose the same rating, with its sample size and limits — collapsed under
its own heading, after the rating form rather than inside it, so it is available where a rating is
decided without being read as describing the rating a reviewer recorded. A row whose proposed effort
sits near a band threshold carries item 12a's persisted marker as a field after the proposal's
*Estimated effort*, rendered from the review file and never recomputed, and that row's collapsed
statement adds :func:`sightline.voice.agreement.near_boundary_legend`. Neither is a new grouping, a
filter or a sort: the rows, their order and their categories are exactly as before.

A ROW'S CHECKLIST, UNDER THE ROW (roadmap item 86)
--------------------------------------------------
A pack row may carry a checklist of observable facts. The screen shows it after the row's blocks
and before the rating form: each check's own words, the row's words it cites, what it reads (a
capability, or the question the row pass asked) and its evidence in this review, from
:func:`sightline.voice.checklist.render_checklist`. Each check is its own box in the register of its
kind, so a computed count and a quoted passage do not share one. **Nothing in it proposes a rating
or says a check is met**, and the rating form below it is unchanged.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from dataclasses import replace as _replace
from datetime import UTC, datetime
from fractions import Fraction
from typing import TYPE_CHECKING
from urllib.parse import quote, urlencode

from ..detect.base import Location, Tier
from ..report.loader import LoadedReview
from ..report.model import (
    Block,
    Field,
    Link,
    PassageEntry,
    Passages,
    Text,
    anchor_for,
    blocks_of,
    near_boundary_piece,
    passages_of,
)
from ..rubric.colour import (
    RED_MAJOR_SHARE,
    YELLOW_MODERATE_MAJOR_SHARE,
    Colour,
    CourseColour,
    course_colour,
)
from ..rubric.project import RowResult
from ..rubric.states import Coverage, Rating
from ..suggest import CriterionSuggestions
from ..suggest import Shown as ShownSuggestion
from ..summary import Refusal, RefusalNote, Shown, build_digest, rating_words, shown_summary
from ..summary.digest import PLACE, Source
from ..voice import agreement
from ..voice.checklist import RenderedCheck, render_checklist
from ..voice.lint import Register, Violation, default_register
from ..voice.render import (
    Piece,
    RenderedRow,
    Sentence,
    Voice,
    condensed_check_lines,
    plain,
    verbatim,
)
from ..workbook import WORKBOOK_FILENAME

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ..models import RatingOverride, ReviewMinutes, SummaryEdit

#: The two sorts inside a category: the instrument's own order, and SPEC §07's action-plan order
#: (priority crossed with band; a null priority sorts after every labelled one, never dropped).
SORTS: tuple[str, ...] = ("instrument", "severity")

#: The filter key a Tier C row reads under. It proposes no rating, so it is never filed under the
#: No Response its row carries.
QUESTION = "question"

#: The value a filter takes when it filters nothing.
ANY = "any"

#: The longest note stored with a recorded rating. A note is the reviewer's own words; this bounds
#: a pasted document, not a sentence.
NOTE_MAX = 4000

#: The most examples a row's expander holds (roadmap item 97, decided 2026-12-17: "up to five").
EXAMPLES = 5

#: The roles of a rendered sentence that list one located thing each — an observation, a located
#: objective, a quote. The screen lists none of them in full (item 97): they are counted in the
#: row's count lines, and the most repeated are its examples.
LISTED_ROLES = frozenset({"finding", "located", "quote"})

_TIER_LABEL = {Tier.A: "tier_A", Tier.B: "tier_B", Tier.C: "tier_C", Tier.D: "tier_D"}
_COVERAGE_LABEL = {
    Coverage.DETERMINISTIC: "coverage_deterministic",
    Coverage.NOT_YET_IMPLEMENTED: "coverage_not_yet_implemented",
    Coverage.NO_DETERMINISTIC_COVERAGE: "coverage_no_deterministic_coverage",
}

#: Every fixed label a review template prints, so each one is linted with the rest.
_LABELS: tuple[str, ...] = (
    "review_lede",
    "review_index_heading",
    "review_index_intro",
    "review_col_unresolved",
    "review_export_heading",
    "review_export_intro",
    "review_export_button",
    "review_exported",
    "review_export_files",
    "review_minutes_heading",
    "review_minutes_intro",
    "review_minutes_field",
    "review_minutes_submit",
    "review_minutes_none",
    "review_sort",
    "review_sort_instrument",
    "review_sort_severity",
    "review_filter_reading",
    "review_filter_tier",
    "review_filter_any",
    "review_filter_unresolved",
    "review_apply",
    "review_rows_none",
    "review_back",
    "review_form_rating",
    "review_form_note",
    "review_form_submit",
    "review_settings_link",
    "col_category",
    "col_reviewer_rating",
    "report_summary_question",
    "link_search",
    "agreement_heading",
    "checklist_heading",
    "checklist_intro",
    "summary_heading",
    "summary_edit",
    "summary_edit_hint",
    "summary_edit_submit",
    "summary_cites",
    "suggestions_heading",
    "suggestions_label",
    "suggestion_optional",
    "suggestion_concerns",
    "suggestion_accept",
    "suggestion_edit",
    "suggestion_edit_submit",
    "suggestion_delete",
    "suggestions_stale_heading",
    "suggestions_stale_hint",
)


# ---------------------------------------------------------------------------------------------
# The view: sort and filter, as query parameters
# ---------------------------------------------------------------------------------------------


def reading_key(row: RowResult) -> str:
    """What a row is filtered and counted under: its proposed rating, or "question" for Tier C."""
    return QUESTION if row.tier is Tier.C else row.rating.value


@dataclass(frozen=True, slots=True)
class View:
    """One way of looking at a category. Every field is a query parameter, so a view is a link."""

    sort: str = "instrument"
    reading: str = ANY
    tier: str = ANY
    unresolved: bool = False

    @classmethod
    def parse(
        cls,
        *,
        sort: str | None = None,
        reading: str | None = None,
        tier: str | None = None,
        only: str | None = None,
    ) -> View:
        """A view from request parameters. A value it does not know reads as the default."""
        readings = {rating.value for rating in Rating} | {QUESTION}
        return cls(
            sort=sort if sort in SORTS else "instrument",
            reading=reading if reading in readings else ANY,
            tier=tier if tier in {member.value for member in Tier} else ANY,
            unresolved=only == "unresolved",
        )

    def params(self) -> dict[str, str]:
        """The non-default parameters, in a fixed order, so equal views give equal links."""
        out: dict[str, str] = {}
        if self.sort != "instrument":
            out["sort"] = self.sort
        if self.reading != ANY:
            out["reading"] = self.reading
        if self.tier != ANY:
            out["tier"] = self.tier
        if self.unresolved:
            out["only"] = "unresolved"
        return out

    def query(self) -> str:
        params = self.params()
        return "?" + urlencode(params) if params else ""

    def keeps(self, row: RowResult, *, unresolved: bool) -> bool:
        if self.reading != ANY and reading_key(row) != self.reading:
            return False
        if self.tier != ANY and row.tier.value != self.tier:
            return False
        return not (self.unresolved and not unresolved)


def index_href(course_id: str) -> str:
    return f"/review/{quote(course_id, safe='')}"


def category_href(course_id: str, section: str, view: View | None = None) -> str:
    base = f"{index_href(course_id)}/category/{quote(section, safe='')}"
    return base + (view.query() if view else "")


# ---------------------------------------------------------------------------------------------
# The pieces
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Option:
    """One choice in a sort or filter control."""

    value: str
    label: Text
    selected: bool


@dataclass(frozen=True, slots=True)
class Choice:
    """One rating a reviewer can record. ``checked`` is never true on a Tier C row."""

    value: str
    label: Text
    checked: bool


@dataclass(frozen=True, slots=True)
class Recorded:
    """The latest rating recorded for a row: whose, when, and the note with it."""

    rating: Rating
    line: Text
    note: Text | None


@dataclass(frozen=True, slots=True)
class SummarySentence:
    """One sentence of a drafted summary: the model's words, and the places it cites as links."""

    #: Read in register B, with the course words in it (titles, quoted passages) as spans.
    text: Text
    cites: tuple[Link, ...]


@dataclass(frozen=True, slots=True)
class SummaryPanel:
    """A row's evidence summary (roadmap item 97): the model's checked draft, the reviewer's saved
    text, or the reason neither is shown.

    ``state`` is :class:`sightline.summary.Shown`'s value, or ``saved`` for the reviewer's text.
    """

    state: str
    #: The model's draft, checked again here; empty unless ``state`` is ``drafted``.
    sentences: tuple[SummarySentence, ...] = ()
    #: The label on a draft: drafted by the model, checked, proposes no rating, edit it.
    drafted: Text | None = None
    #: The reviewer's saved text, verbatim, and who saved it and when.
    saved: Text | None = None
    saved_by: Text | None = None
    #: Why no summary is shown: refused, unreadable, nothing to summarise, or none in the file.
    note: Text | None = None
    #: What the edit box opens holding: the saved text, else the draft, else nothing.
    text: str = ""

    def texts(self, code: str) -> Iterator[tuple[str, Text]]:
        for index, sentence in enumerate(self.sentences, start=1):
            yield f"{code} summary sentence {index}", sentence.text
            for link in sentence.cites:
                yield f"{code} summary cite", link.label
        for name in ("drafted", "saved", "saved_by", "note"):
            value = getattr(self, name)
            if value is not None:
                yield f"{code} summary {name}", value


@dataclass(frozen=True, slots=True)
class SuggestionItem:
    """One revision suggestion on the screen (roadmap item 98), with what the reviewer did."""

    id: int
    #: ``draft``, ``accepted``, ``edited`` or ``deleted``.
    state: str
    #: The approved text, else the model's; verbatim, as a reviewer's words and a checked draft are.
    text: Text
    #: What the edit box opens holding.
    raw: str
    concerns: tuple[Link, ...]
    optional: bool
    #: Who accepted, edited or deleted it, and when; ``None`` for a draft.
    status: Text | None = None


@dataclass(frozen=True, slots=True)
class SuggestionsPanel:
    """A row's revision suggestions (roadmap item 98): drafts to act on, or what the job is doing.

    ``state`` is the latest job's status (``pending``, ``running``, ``drafted``, ``refused``,
    ``failed``), or ``stale`` when the rating has changed since and no fresh job is queued, or
    ``none`` when none is drafted for the current rating (Not Applicable).
    """

    state: str
    items: tuple[SuggestionItem, ...] = ()
    #: The label on drafts: drafted by the model, nothing exported until accepted.
    label: Text | None = None
    #: What the job is doing, why it was refused or failed, or that it drafted none.
    note: Text | None = None
    #: Suggestions drafted for an earlier rating: listed, never exported, not acted on.
    stale: tuple[SuggestionItem, ...] = ()

    def texts(self, code: str) -> Iterator[tuple[str, Text]]:
        for name in ("label", "note"):
            value = getattr(self, name)
            if value is not None:
                yield f"{code} suggestions {name}", value
        for group, items in (("", self.items), ("stale ", self.stale)):
            for item in items:
                yield f"{code} {group}suggestion {item.id}", item.text
                if item.status is not None:
                    yield f"{code} {group}suggestion {item.id} status", item.status
                for link in item.concerns:
                    yield f"{code} {group}suggestion {item.id} concerns", link.label


@dataclass(frozen=True, slots=True)
class Example:
    """One of a row's examples (roadmap item 97): a passage group with its places, or a sentence
    naming one located thing, with its link."""

    register: str
    text: Text
    #: Every place of a passage group, as links. Empty for a sentence, which carries ``link``.
    places: tuple[Link, ...] = ()
    link: str | None = None
    link_exact: bool = True


@dataclass(frozen=True, slots=True)
class ReviewRow:
    """One criterion on a category page."""

    code: str
    anchor: str
    tier: str
    #: The coverage state's value, for a ``data-`` attribute a test or a stylesheet can read.
    coverage: str
    criterion: Text
    fields: tuple[Field, ...]
    blocks: tuple[Block, ...]
    recorded: Recorded | None
    #: Set on a Tier C row nobody has recorded a rating for — work remaining, not a judgement.
    unresolved: Text | None
    choices: tuple[Choice, ...]
    hint: Text
    #: Whether the proposal carries a near-boundary marker, so the row's legend is shown.
    near: bool = False
    #: The pack row's checklist with its evidence (item 86). Empty for a row without one.
    checklist: tuple[RenderedCheck, ...] = ()
    #: Set on a row proposed or recorded Not Applicable (item 96): what that does to the colour.
    na_warning: Text | None = None
    #: The row's evidence summary (item 97).
    summary: SummaryPanel | None = None
    #: The row's revision suggestions (item 98); ``None`` until a rating has queued a draft.
    suggestions: SuggestionsPanel | None = None
    #: At most :data:`EXAMPLES`, the most repeated first, under :attr:`examples_heading` (item 97).
    examples: tuple[Example, ...] = ()
    examples_heading: Text | None = None
    #: Where every located thing is listed in full: the workbook.
    examples_full: Text | None = None

    @property
    def question(self) -> bool:
        return self.tier == Tier.C.value


@dataclass(frozen=True, slots=True)
class CategoryLine:
    """One category on the index: its counts by proposed reading, and its unresolved questions."""

    code: str
    title: Text
    href: str
    counts: tuple[str, ...]
    unresolved: int


@dataclass(frozen=True, slots=True)
class Lamp:
    """One lamp of the stoplight. Only the lit lamp carries its word, so colour is never the only
    signal (RSI 9's own rule)."""

    colour: str
    lit: bool
    word: Text | None


@dataclass(frozen=True, slots=True)
class ColourBlock:
    """The course colour on the index (item 96): the lamps, the rule, and the counts behind it.

    ``lamps`` is empty and ``colour`` ``None`` while the colour is withheld; ``pending`` then says
    why. The counts and the exclusions are printed whenever there is a colour to check them by.
    """

    heading: Text
    intro: Text
    rule: Text
    colour: str | None = None
    lamps: tuple[Lamp, ...] = ()
    counts: Text | None = None
    excluded: Text | None = None
    pending: Text | None = None

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield "colour heading", self.heading
        yield "colour intro", self.intro
        yield "colour rule", self.rule
        for lamp in self.lamps:
            if lamp.word is not None:
                yield f"colour lamp {lamp.colour}", lamp.word
        for name, text in (
            ("counts", self.counts),
            ("excluded", self.excluded),
            ("pending", self.pending),
        ):
            if text is not None:
                yield f"colour {name}", text


@dataclass(frozen=True, slots=True)
class Nav:
    label: Text
    href: str


@dataclass(frozen=True, slots=True)
class Header:
    """What every review page opens with: the course, the instrument, when the review was opened."""

    course_id: str
    title: Text
    instrument: Text
    opened: Text
    lede: Text
    #: Who a recorded rating is recorded as, or the refusal that names Settings.
    reviewer: Text
    reviewer_set: bool


@dataclass(frozen=True, slots=True)
class ExportFile:
    name: str
    href: str


@dataclass(frozen=True, slots=True)
class _Page:
    header: Header
    labels: Mapping[str, Text]

    def _base_texts(self) -> Iterator[tuple[str, Text]]:
        yield "title", self.header.title
        yield "instrument", self.header.instrument
        yield "opened", self.header.opened
        yield "lede", self.header.lede
        yield "reviewer", self.header.reviewer
        for name, label in self.labels.items():
            yield f"label {name}", label

    def texts(self) -> Iterator[tuple[str, Text]]:  # pragma: no cover - overridden
        yield from self._base_texts()

    def sentences(self) -> Iterator[tuple[str, Sentence]]:
        return iter(())

    def violations(self, register: Register | None = None) -> list[Violation]:
        rules = register or default_register()
        found = [v for where, text in self.texts() for v in text.lint(rules, where=where)]
        found.extend(v for where, s in self.sentences() for v in s.lint(rules, where=where))
        return found

    def verbatim(self) -> list[str]:
        """Every verbatim value the page prints: what the lint masks, and nothing else."""
        values = [
            text.text[start:end]
            for _, text in self.texts()
            for start, end in text.piece.spans
            if end > start
        ]
        values.extend(value for _, s in self.sentences() for value in s.verbatim)
        return values


@dataclass(frozen=True, slots=True)
class ReviewIndex(_Page):
    """The index: categories in the instrument's order, with counts, and the export control."""

    columns: tuple[Text, ...] = ()
    categories: tuple[CategoryLine, ...] = ()
    jump: Text | None = None
    jump_href: str | None = None
    exported: bool = False
    files: tuple[ExportFile, ...] = ()
    #: The latest minutes recorded for this review (roadmap item 88), or the words for none.
    minutes: Text | None = None
    #: The banner after recording minutes, or ``None``.
    minutes_saved: Text | None = None
    #: The course colour (roadmap item 96).
    colour: ColourBlock | None = None

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield from self._base_texts()
        if self.colour is not None:
            yield from self.colour.texts()
        for index, column in enumerate(self.columns):
            yield f"column {index + 1}", column
        for line in self.categories:
            yield f"category {line.code}", line.title
        if self.jump is not None:
            yield "jump", self.jump
        if self.minutes is not None:
            yield "minutes", self.minutes
        if self.minutes_saved is not None:
            yield "minutes saved", self.minutes_saved


@dataclass(frozen=True, slots=True)
class ReviewCategory(_Page):
    """One category's page: its rows in the chosen view, and a form per row."""

    section: str = ""
    #: The category's own address, with no view: where the sort and filter form submits.
    href: str = ""
    category: Text | None = None
    view: View = field(default_factory=View)
    sorts: tuple[Option, ...] = ()
    readings: tuple[Option, ...] = ()
    tiers: tuple[Option, ...] = ()
    rows: tuple[ReviewRow, ...] = ()
    shown: Text | None = None
    back: Nav | None = None
    previous: Nav | None = None
    next: Nav | None = None
    #: The banner after a rating was recorded, or the reason one was not.
    saved: Text | None = None
    refused: Text | None = None
    #: The banner after a summary was saved (item 97).
    summary_saved: Text | None = None
    #: The banner after a suggestion was accepted, edited or deleted (item 98).
    suggested: Text | None = None
    #: How often human reviewers choose the same rating: :func:`sightline.voice.agreement.brief`.
    agreement: tuple[Sentence, ...] = ()
    #: The near-boundary marker's explanation, shown on the rows that carry one.
    legend: Sentence | None = None

    def texts(self) -> Iterator[tuple[str, Text]]:
        yield from self._base_texts()
        if self.category is not None:
            yield "category", self.category
        for group, options in (("sort", self.sorts), ("reading", self.readings)):
            for option in options:
                yield f"{group} {option.value}", option.label
        for option in self.tiers:
            yield f"tier {option.value}", option.label
        if self.shown is not None:
            yield "shown", self.shown
        for nav in (self.back, self.previous, self.next):
            if nav is not None:
                yield f"nav {nav.href}", nav.label
        for name, banner in (
            ("saved", self.saved),
            ("refused", self.refused),
            ("summary saved", self.summary_saved),
            ("suggested", self.suggested),
        ):
            if banner is not None:
                yield name, banner
        for row in self.rows:
            yield f"{row.code} criterion", row.criterion
            for item in row.fields:
                yield f"{row.code} field name", item.name
                yield f"{row.code} field {item.name.text}", item.value
            for block in row.blocks:
                yield f"{row.code} block {block.register}", block.heading
                if block.passages is not None:
                    for where, text in block.passages.texts():
                        yield f"{row.code} {where}", text
            if row.recorded is not None:
                yield f"{row.code} recorded", row.recorded.line
                if row.recorded.note is not None:
                    yield f"{row.code} note", row.recorded.note
            if row.unresolved is not None:
                yield f"{row.code} unresolved", row.unresolved
            if row.na_warning is not None:
                yield f"{row.code} not applicable", row.na_warning
            if row.summary is not None:
                yield from row.summary.texts(row.code)
            if row.suggestions is not None:
                yield from row.suggestions.texts(row.code)
            for index, example in enumerate(row.examples, start=1):
                yield f"{row.code} example {index}", example.text
                for place in example.places:
                    yield f"{row.code} example {index} place", place.label
            for name, value in (
                ("examples heading", row.examples_heading),
                ("examples full", row.examples_full),
            ):
                if value is not None:
                    yield f"{row.code} {name}", value
            for check in row.checklist:
                for name, register, piece in check.texts():
                    yield f"{check.label} {name}", Text(register, piece)
            for choice in row.choices:
                yield f"{row.code} choice {choice.value}", choice.label
            yield f"{row.code} hint", row.hint

    def sentences(self) -> Iterator[tuple[str, Sentence]]:
        for sentence in self.agreement:
            yield f"agreement {sentence.shape}", sentence
        if self.legend is not None:
            yield f"legend {self.legend.shape}", self.legend
        for row in self.rows:
            for block in row.blocks:
                for sentence in block.sentences:
                    yield f"{row.code} {sentence.shape}", sentence
            for check in row.checklist:
                for sentence in check.sentences:
                    yield f"{check.label} {sentence.shape}", sentence


class ReviewScreenError(ValueError):
    """A review page breaks its contract: a lint violation, an empty piece of text."""


# ---------------------------------------------------------------------------------------------
# Building it
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ReviewScreen:
    """Everything the pages are built from, for one course: read once per request."""

    course_id: str
    review: LoadedReview
    opened: datetime
    records: Mapping[str, RatingOverride]
    reviewer: str | None
    voice: Voice = field(default_factory=Voice)
    #: The latest minutes record for this course's review (roadmap item 88), or ``None``.
    minutes: ReviewMinutes | None = None
    #: The latest summary text the reviewer saved per row code (roadmap item 97).
    summaries: Mapping[str, SummaryEdit] = field(default_factory=dict)
    #: Each row's revision suggestions against the current rating (roadmap item 98).
    suggestions: Mapping[str, CriterionSuggestions] = field(default_factory=dict)

    # -- the shared pieces ---------------------------------------------------------------------

    def label(self, name: str) -> Text:
        register, piece = self.voice.label(name)
        return Text(register, piece)

    def fragment(self, name: str, **values: Piece | str | int) -> Text:
        register, _ = self.voice.bank.fmt(name)
        return Text(register, self.voice.fragment(name, **values))

    @property
    def rows(self) -> tuple[RowResult, ...]:
        """The projection's rows. A switched-off optional section's rows are not among them
        (``Projection.omitted``), so they are neither shown nor counted as unresolved."""
        return self.review.projection.rows

    def sections(self) -> list[tuple[str, str]]:
        """``(code, title)`` of every category with a row, in the instrument's own order."""
        present = {row.section for row in self.rows}
        ordered = [(s.code, s.title) for s in self.review.pack.sections if s.code in present]
        known = {code for code, _ in ordered}
        for row in self.rows:
            if row.section not in known:
                known.add(row.section)
                ordered.append((row.section, row.section))
        return ordered

    def rating_words(self) -> list[tuple[str, str]]:
        """``(rating, the instrument's word)`` in the instrument's order: clean, bands, defaults."""
        scale = self.review.projection.rating_scale or self.review.pack.rating_scale
        words = [(Rating.SUFFICIENTLY_PRESENT.value, scale.sufficiently_present)]
        words.extend((band.rating, band.label) for band in scale.bands)
        words.append((Rating.NO_RESPONSE.value, scale.no_response))
        words.append((Rating.NOT_APPLICABLE.value, scale.not_applicable))
        return words

    def word(self, rating: Rating) -> str:
        return dict(self.rating_words())[rating.value]

    def unresolved(self, row: RowResult) -> bool:
        """A Tier C row nobody has recorded a rating for."""
        return row.tier is Tier.C and row.code not in self.records

    def header(self) -> Header:
        course = self.review.course_name or self.review.course_id or ""
        instrument = verbatim(self.review.pack.name)
        stamp = self.opened.astimezone(UTC)
        if self.reviewer:
            reviewer = self.fragment("review_records_as", reviewer=verbatim(self.reviewer))
        else:
            reviewer = self.label("review_needs_reviewer")
        return Header(
            course_id=self.course_id,
            title=self.fragment("report_title", course=verbatim(course), instrument=instrument),
            instrument=self.fragment(
                "report_instrument",
                instrument=instrument,
                version=verbatim(self.review.pack.version),
            ),
            opened=self.fragment("report_opened", date=plain(f"{stamp:%Y-%m-%d %H:%M} UTC")),
            lede=self.label("review_lede"),
            reviewer=reviewer,
            reviewer_set=bool(self.reviewer),
        )

    def labels(self) -> dict[str, Text]:
        return {name: self.label(name) for name in _LABELS}

    # -- the index -----------------------------------------------------------------------------

    def index(
        self,
        *,
        exported: bool = False,
        files: Sequence[ExportFile] = (),
        minutes_saved: bool = False,
    ) -> ReviewIndex:
        keys = [rating for rating, _ in self.rating_words()] + [QUESTION]
        columns = [Text("A", verbatim(word)) for _, word in self.rating_words()]
        columns.append(self.label("report_summary_question"))
        lines = []
        for code, title in self.sections():
            members = [row for row in self.rows if row.section == code]
            counts = dict.fromkeys(keys, 0)
            for row in members:
                counts[reading_key(row)] += 1
            lines.append(
                CategoryLine(
                    code=code,
                    title=Text("A", verbatim(title)),
                    href=category_href(self.course_id, code),
                    counts=tuple(str(counts[key]) for key in keys),
                    unresolved=sum(self.unresolved(row) for row in members),
                )
            )
        first = self._first_unresolved()
        if first is None:
            jump, jump_href = self.label("review_jump_none"), None
        else:
            titles = dict(self.sections())
            jump = self.fragment(
                "review_jump",
                code=verbatim(first.code),
                title=verbatim(titles.get(first.section, first.section)),
            )
            jump_href = category_href(self.course_id, first.section) + "#" + anchor_for(first.code)
        page = ReviewIndex(
            header=self.header(),
            labels=self.labels(),
            columns=tuple(columns),
            categories=tuple(lines),
            jump=jump,
            jump_href=jump_href,
            exported=exported,
            files=tuple(files),
            minutes=self.minutes_line(),
            minutes_saved=(
                self.fragment("review_minutes_saved", minutes=self._minutes_words())
                if minutes_saved and self.minutes is not None
                else None
            ),
            colour=self.colour_block(),
        )
        _check(page)
        return page

    # -- the course colour (roadmap item 96) ---------------------------------------------------

    def reviewer_ratings(self) -> dict[str, Rating]:
        """The reviewer's latest rating per row code; never a proposal."""
        return {code: Rating(record.human_rating) for code, record in self.records.items()}

    def course_colour(self) -> CourseColour:
        return course_colour([row.code for row in self.rows], self.reviewer_ratings())

    def colour_block(self) -> ColourBlock:
        """The stoplight, the rule it follows and the counts it came from; or why it is dark."""
        result = self.course_colour()
        not_applicable = verbatim(self.word(Rating.NOT_APPLICABLE))
        major = verbatim(self.word(Rating.MAJOR))
        moderate = verbatim(self.word(Rating.MODERATE))
        block = ColourBlock(
            heading=self.label("colour_heading"),
            intro=self.fragment("colour_intro", not_applicable=not_applicable),
            # The shares are the operator's thresholds, not Sightline's words: put in as spans, so
            # the aggregate rule still reads every word around them.
            rule=self.fragment(
                "colour_rule",
                major=major,
                moderate=moderate,
                red_share=verbatim(_share(RED_MAJOR_SHARE)),
                yellow_share=verbatim(_share(YELLOW_MODERATE_MAJOR_SHARE)),
            ),
        )
        if result.unrated:
            return _replace(
                block,
                pending=self.fragment(
                    "colour_pending",
                    unrated=self.voice.count(len(result.unrated), "criterion"),
                    codes=self.voice.codes(result.unrated),
                ),
            )
        if result.colour is None:
            return _replace(
                block,
                pending=self.fragment("colour_all_excluded", not_applicable=not_applicable),
            )
        lamps = tuple(
            Lamp(
                colour=colour.value,
                lit=colour is result.colour,
                word=self.label(f"colour_{colour.value}") if colour is result.colour else None,
            )
            for colour in Colour
        )
        if result.excluded:
            excluded = self.fragment(
                "colour_excluded",
                not_applicable=not_applicable,
                codes=self.voice.codes(result.excluded),
            )
        else:
            excluded = self.fragment("colour_excluded_none", not_applicable=not_applicable)
        return _replace(
            block,
            colour=result.colour.value,
            lamps=lamps,
            counts=self.fragment(
                "colour_counts",
                major_count=plain(str(result.major)),
                rated=self.voice.count(result.rated, "rated_criterion"),
                major=major,
                moderate_count=plain(str(result.moderate)),
                moderate=moderate,
            ),
            excluded=excluded,
        )

    def na_warning(self, row: RowResult) -> Text | None:
        """The warning on a row proposed or recorded Not Applicable (item 96), or ``None``."""
        record = self.records.get(row.code)
        not_applicable = verbatim(self.word(Rating.NOT_APPLICABLE))
        if record is not None and Rating(record.human_rating) is Rating.NOT_APPLICABLE:
            return self.fragment("review_na_recorded", not_applicable=not_applicable)
        if row.rating is Rating.NOT_APPLICABLE:
            return self.fragment("review_na_proposed", not_applicable=not_applicable)
        return None

    def _minutes_words(self) -> Piece:
        count = self.minutes.minutes if self.minutes is not None else 0
        return plain(f"{count} minute{'' if count == 1 else 's'}")

    def minutes_line(self) -> Text:
        """The latest minutes recorded for this review, with who and when; or that none are."""
        if self.minutes is None:
            return self.label("review_minutes_none")
        when = self.minutes.created_at.astimezone(UTC) if self.minutes.created_at else None
        return self.fragment(
            "review_minutes_recorded",
            minutes=self._minutes_words(),
            reviewer=verbatim(self.minutes.reviewer),
            date=plain(f"{when:%Y-%m-%d %H:%M} UTC" if when else ""),
        )

    def _first_unresolved(self) -> RowResult | None:
        """The first unresolved question, in the instrument's category order then row order."""
        order = {code: position for position, (code, _) in enumerate(self.sections())}
        pending = [row for row in self.rows if self.unresolved(row)]
        pending.sort(key=lambda row: order.get(row.section, len(order)))
        return pending[0] if pending else None

    # -- a category ----------------------------------------------------------------------------

    def category(
        self,
        section: str,
        view: View,
        *,
        saved: Text | None = None,
        refused: Text | None = None,
        summary_saved: Text | None = None,
        suggested: Text | None = None,
    ) -> ReviewCategory:
        sections = self.sections()
        codes = [code for code, _ in sections]
        if section not in codes:
            raise KeyError(section)
        position = codes.index(section)
        titles = dict(sections)
        members = self._ordered(section, view)
        rendered = {row.code: row for row in self.review.render(self.voice).rows}
        rows = tuple(self._row(row, rendered[row.code]) for row in members)

        def nav(offset: int, name: str) -> Nav | None:
            target = position + offset
            if not 0 <= target < len(codes):
                return None
            code = codes[target]
            return Nav(
                label=self.fragment(name, title=verbatim(titles[code])),
                href=category_href(self.course_id, code),
            )

        page = ReviewCategory(
            header=self.header(),
            labels=self.labels(),
            section=section,
            href=category_href(self.course_id, section),
            category=Text("A", verbatim(titles[section])),
            view=view,
            sorts=tuple(
                Option(name, self.label(f"review_sort_{name}"), view.sort == name) for name in SORTS
            ),
            readings=(
                Option(ANY, self.label("review_filter_any"), view.reading == ANY),
                *(
                    Option(value, Text("A", verbatim(word)), view.reading == value)
                    for value, word in self.rating_words()
                ),
                Option(QUESTION, self.label("report_summary_question"), view.reading == QUESTION),
            ),
            tiers=(
                Option(ANY, self.label("review_filter_any"), view.tier == ANY),
                *(
                    Option(tier.value, self.label(_TIER_LABEL[tier]), view.tier == tier.value)
                    for tier in Tier
                ),
            ),
            rows=rows,
            shown=self.fragment("review_shown", rows=self.voice.count(len(rows), "row")),
            back=Nav(self.label("review_back"), index_href(self.course_id)),
            previous=nav(-1, "review_previous"),
            next=nav(1, "review_next"),
            saved=saved,
            refused=refused,
            summary_saved=summary_saved,
            suggested=suggested,
            agreement=agreement.brief(voice=self.voice),
            legend=(
                agreement.near_boundary_legend(self.review.projection.effort, voice=self.voice)
                if any(row.near for row in rows)
                else None
            ),
        )
        _check(page)
        return page

    def _ordered(self, section: str, view: View) -> list[RowResult]:
        """The category's rows in the view's order, filtered. Nothing is dropped for a null."""
        if view.sort == "severity":
            source: Sequence[RowResult] = self.review.projection.action_plan_order()
        else:
            source = self.rows
        return [
            row
            for row in source
            if row.section == section and view.keeps(row, unresolved=self.unresolved(row))
        ]

    def _row(self, row: RowResult, rendered: RenderedRow) -> ReviewRow:
        fields = [
            Field(self.label("col_priority"), self._priority(row)),
            Field(self.label("col_determinacy"), self.label(_TIER_LABEL[row.tier])),
            Field(self.label("col_coverage"), self.label(_COVERAGE_LABEL[row.coverage])),
            Field(self.label("col_rating"), self._reading(row)),
        ]
        if row.rating.is_band and row.hours is not None:
            name = (
                "effort_calibrated"
                if self.review.projection.effort.calibrated
                else "effort_placeholder"
            )
            fields.append(
                Field(
                    self.label("col_effort"), self.fragment(name, hours=plain(f"{row.hours:g} h"))
                )
            )
        if row.near_boundary is not None:
            words = dict(self.rating_words())
            fields.append(
                Field(
                    self.label("col_near_boundary"),
                    Text("A", near_boundary_piece(self.voice, row.near_boundary, words)),
                )
            )
        record = self.records.get(row.code)
        recorded = self._recorded(record) if record is not None else None
        question = row.tier is Tier.C
        if question:
            # Nothing is pre-selected on a question, recorded or not: the record is shown above
            # the form, and a second rating is chosen afresh.
            selected = None
        elif recorded is not None:
            selected = recorded.rating.value
        else:
            selected = row.rating.value
        visible, listed = self._condensed(row, rendered)
        passages = passages_of(
            rendered,
            self.review.extractions.get(row.code),
            self.voice,
            base_url=self.review.base_url,
            shown=EXAMPLES,
        )
        examples = self._examples(passages, listed)
        return ReviewRow(
            code=row.code,
            anchor=anchor_for(row.code),
            tier=row.tier.value,
            coverage=row.coverage.value,
            criterion=Text("A", verbatim(row.text)),
            fields=tuple(fields),
            # The located-evidence block keeps its count line and the pointer to the workbook; the
            # groups themselves are the examples, below.
            blocks=blocks_of(
                visible,
                self.voice,
                None if passages is None else _replace(passages, groups=()),
            ),
            recorded=recorded,
            unresolved=self.label("review_unresolved") if self.unresolved(row) else None,
            choices=tuple(
                Choice(value, Text("A", verbatim(word)), value == selected)
                for value, word in self.rating_words()
            ),
            hint=self.label(
                "review_form_hint_question" if question else "review_form_hint_proposal"
            ),
            near=row.near_boundary is not None,
            checklist=self._checklist(row),
            na_warning=self.na_warning(row),
            summary=self._summary(row),
            suggestions=self._suggestions(row),
            examples=examples,
            examples_heading=(
                self.fragment("review_examples", shown=plain(str(len(examples))))
                if examples
                else None
            ),
            examples_full=(
                self.fragment("review_examples_full", workbook=verbatim(WORKBOOK_FILENAME))
                if examples
                else None
            ),
        )

    # -- the condensed row (roadmap item 97) ---------------------------------------------------

    def _condensed(
        self, row: RowResult, rendered: RenderedRow
    ) -> tuple[list[Sentence], list[Sentence]]:
        """The row's sentences as the screen shows them, and the ones it lists only as examples.

        Each check's line is its condensed line (one per check, in the same place); a sentence
        naming one located thing — an observation, a located objective, a quote — is not shown in
        the row. Quotes are shown as passage groups (:func:`passages_of`); the others come back
        as the second list, from which the examples are drawn.
        """
        condensed = condensed_check_lines(row, voice=self.voice, report=self.review.report)
        checks = [sentence for sentence in rendered.sentences if sentence.role == "check"]
        if len(checks) != len(condensed):
            raise ReviewScreenError(
                f"{row.code}: the renderer wrote {len(checks)} check line(s) and the condensed "
                f"lines number {len(condensed)}; one would not stand for the other"
            )
        visible: list[Sentence] = []
        listed: list[Sentence] = []
        placed = False
        for sentence in rendered.sentences:
            if sentence.role == "check":
                if not placed:
                    visible.extend(condensed)
                    placed = True
                continue
            if sentence.role in LISTED_ROLES:
                if sentence.role != "quote":
                    listed.append(sentence)
                continue
            visible.append(sentence)
        return visible, listed

    def _examples(
        self, passages: Passages | None, listed: Sequence[Sentence]
    ) -> tuple[Example, ...]:
        """At most :data:`EXAMPLES`: passage groups first (most places first), then located items
        and observations, the item holding the most first, in reading order within a count."""
        out: list[Example] = []
        groups: Sequence[PassageEntry] = passages.groups if passages is not None else ()
        for entry in groups[:EXAMPLES]:
            out.append(Example(register=entry.text.register, text=entry.text, places=entry.places))
        if len(out) < EXAMPLES and listed:
            counts: dict[str, int] = {}
            for sentence in listed:
                key = _item_key(sentence)
                counts[key] = counts.get(key, 0) + 1
            ranked = sorted(
                enumerate(listed),
                key=lambda pair: (
                    pair[1].role != "located",
                    -counts[_item_key(pair[1])],
                    pair[0],
                ),
            )
            for _, sentence in ranked[: EXAMPLES - len(out)]:
                out.append(
                    Example(
                        register=sentence.register,
                        text=Text(sentence.register, Piece(sentence.text, sentence.spans)),
                        link=sentence.link,
                        link_exact=sentence.link_exact,
                    )
                )
        return tuple(out)

    # -- the evidence summary (roadmap item 97) ------------------------------------------------

    def summary_words(self) -> tuple[str, ...]:
        """The instrument's rating words: a summary carrying one is refused (item 97)."""
        return rating_words(self.review.projection.rating_scale or self.review.pack.rating_scale)

    def _summary(self, row: RowResult) -> SummaryPanel:
        """The row's summary: the reviewer's saved text, else the model's draft if it passes the
        check again here, else why neither is shown."""
        edit = self.summaries.get(row.code)
        record = self.review.summaries.get(row.code)
        digest = build_digest(
            row, report=self.review.report, extraction=self.review.extractions.get(row.code)
        )
        shown = shown_summary(record, digest, words=self.summary_words())
        if edit is not None:
            when = edit.created_at.astimezone(UTC) if edit.created_at else None
            return SummaryPanel(
                state="saved",
                saved=Text("A", verbatim(edit.text)),
                saved_by=self.fragment(
                    "summary_saved_by",
                    reviewer=verbatim(edit.reviewer),
                    date=plain(f"{when:%Y-%m-%d %H:%M} UTC" if when else ""),
                ),
                text=edit.text,
            )
        code = verbatim(row.code)
        if shown.state is Shown.DRAFTED:
            sentences = tuple(
                SummarySentence(
                    text=Text("B", Piece(sentence.text, sentence.spans)),
                    cites=tuple(self._cite(source) for source in sentence.sources),
                )
                for sentence in shown.sentences
            )
            return SummaryPanel(
                state=shown.state.value,
                sentences=sentences,
                drafted=self.label("summary_drafted"),
                text=" ".join(sentence.text for sentence in shown.sentences),
            )
        if shown.state is Shown.REFUSED:
            note = self.fragment(
                "summary_refused", code=code, reason=self._reason(shown.refusal).piece
            )
        elif shown.state is Shown.FAILED:
            note = self.fragment("summary_failed", code=code)
        elif shown.state is Shown.NOT_DRAFTED:
            note = self.label("summary_not_drafted")
        else:
            note = self.label("summary_none")
        return SummaryPanel(state=shown.state.value, note=note)

    def _cite(self, source: Source) -> Link:
        """One source a summary sentence cites: a Canvas item as its link, a check by its name."""
        if source.kind == PLACE and source.location is not None:
            base = self.review.base_url
            return Link(
                url=source.location.deep_link(base) if base else None,
                label=Text("A", verbatim(source.title)),
                exact=source.location.link_exact,
            )
        return Link(url=None, label=Text("A", verbatim(f"{source.title} ({source.detector})")))

    def _reason(self, note: RefusalNote | None) -> Text:
        """Why a draft is not shown, in the bank's words."""
        if note is None:
            return self.fragment("summary_reason_count", value=plain("0"))
        name = f"summary_reason_{note.reason.value}"
        values: dict[str, Piece | str | int] = {}
        fields = self.voice.bank.fmt(name)[1]
        if "{sentence}" in fields:
            values["sentence"] = plain(str(note.sentence or 0))
        if "{value}" in fields:
            # A source id, a figure, a title or a rating word: never the model's own words.
            safe = note.reason in {
                Refusal.COUNT,
                Refusal.LONG,
                Refusal.UNKNOWN_SOURCE,
                Refusal.ID_IN_TEXT,
                Refusal.NUMBER,
            }
            values["value"] = plain(note.value) if safe else verbatim(note.value)
        return self.fragment(name, **values)

    # -- revision suggestions (roadmap item 98) -------------------------------------------------

    def _suggestions(self, row: RowResult) -> SuggestionsPanel | None:
        """The row's suggestions: drafts to act on, what the job is doing, or none."""
        entry = self.suggestions.get(row.code)
        if entry is None or entry.job is None:
            return None
        code = verbatim(row.code)
        stale = tuple(self._suggestion_item(item) for item in entry.stale)
        job = entry.job
        if not entry.current:
            # The rating changed since, to one no suggestion is drafted for (Not Applicable).
            return SuggestionsPanel(
                state="none", note=self.fragment("suggestions_not_drafted", code=code), stale=stale
            )
        if job.status in ("pending", "running"):
            name = "suggestions_pending" if job.status == "pending" else "suggestions_running"
            return SuggestionsPanel(
                state=job.status, note=self.fragment(name, code=code), stale=stale
            )
        if job.status == "refused":
            refusals = (job.detail or {}).get("refusals") or []
            reason = str(refusals[0].get("reason")) if refusals else "count"
            known = {"count", "long", "empty", "no_place", "unknown_place", "unnamed"}
            known |= {"id_in_text", "number", "quote", "rating", "register"}
            piece = self.label(
                f"suggestion_reason_{reason if reason in known else 'count'}"
            ).piece
            return SuggestionsPanel(
                state="refused",
                note=self.fragment("suggestions_refused", code=code, reason=piece),
                stale=stale,
            )
        if job.status == "failed":
            detail = str((job.detail or {}).get("summary") or "")
            return SuggestionsPanel(
                state="failed",
                note=self.fragment("suggestions_failed", code=code, detail=verbatim(detail)),
                stale=stale,
            )
        items = tuple(
            self._suggestion_item(item) for item in entry.shown if item.state != "deleted"
        )
        deleted = sum(1 for item in entry.shown if item.state == "deleted")
        note = None
        if not entry.shown:
            note = self.fragment("suggestions_none_drafted", code=code)
        elif deleted:
            note = self.fragment(
                "suggestions_deleted", count=self.voice.count(deleted, "suggestion")
            )
        return SuggestionsPanel(
            state="drafted",
            items=items,
            label=self.label("suggestions_label") if items else None,
            note=note,
            stale=stale,
        )

    def _suggestion_item(self, item: ShownSuggestion) -> SuggestionItem:
        base = self.review.base_url
        concerns = []
        for payload in item.suggestion.places or ():
            location = Location.from_dict(payload)
            concerns.append(
                Link(
                    url=location.deep_link(base) if base else None,
                    label=Text("A", verbatim(location.title)),
                    exact=location.link_exact,
                )
            )
        status = None
        if item.action is not None:
            when = item.action.created_at.astimezone(UTC) if item.action.created_at else None
            status = self.fragment(
                f"suggestion_{item.state}_by",
                reviewer=verbatim(item.action.reviewer),
                date=plain(f"{when:%Y-%m-%d %H:%M} UTC" if when else ""),
            )
        return SuggestionItem(
            id=item.suggestion.id,
            state=item.state,
            text=Text("A", verbatim(item.text)),
            raw=item.text,
            concerns=tuple(concerns),
            optional=item.suggestion.optional,
            status=status,
        )

    def suggestion_saved(self, code: str) -> Text | None:
        """The banner after a suggestion was acted on, or ``None`` for a code with none."""
        if code not in self.suggestions:
            return None
        return self.fragment("suggestion_saved", code=verbatim(code))

    def summary_saved(self, code: str) -> Text | None:
        """The banner after a summary was saved, or ``None`` if none is recorded for ``code``."""
        if code not in self.summaries:
            return None
        return self.fragment("summary_saved", code=verbatim(code))

    def _checklist(self, row: RowResult) -> tuple[RenderedCheck, ...]:
        """The pack row's checklist and its evidence (item 86), from the file the run saved."""
        criterion = self.review.pack.criterion(row.code)
        if criterion is None:
            return ()
        return render_checklist(
            criterion,
            report=self.review.report,
            extraction=self.review.extractions.get(row.code),
            voice=self.voice,
            base_url=self.review.base_url,
        )

    def _priority(self, row: RowResult) -> Text:
        if row.priority is None:
            return self.fragment("no_priority")
        return Text("A", verbatim(row.priority))

    def _reading(self, row: RowResult) -> Text:
        """A Tier C row proposes nothing, so it never shows its default as a reading."""
        if row.tier is Tier.C:
            return self.label("report_reading_question")
        return Text("A", verbatim(row.label))

    def _recorded(self, record: RatingOverride) -> Recorded:
        rating = Rating(record.human_rating)
        when = record.created_at.astimezone(UTC) if record.created_at else None
        line = self.fragment(
            "review_recorded",
            rating=verbatim(self.word(rating)),
            reviewer=verbatim(record.reviewer),
            date=plain(f"{when:%Y-%m-%d %H:%M} UTC" if when else ""),
        )
        note = (
            self.fragment("review_note", note=verbatim(record.note))
            if record.note and record.note.strip()
            else None
        )
        return Recorded(rating=rating, line=line, note=note)

    # -- banners -------------------------------------------------------------------------------

    def saved(self, code: str) -> Text | None:
        record = self.records.get(code)
        if record is None:
            return None
        return self.fragment(
            "review_saved",
            code=verbatim(code),
            rating=verbatim(self.word(Rating(record.human_rating))),
        )

    def choose_question(self, code: str) -> Text:
        return self.fragment("review_choose_question", code=verbatim(code))


def _item_key(sentence: Sentence) -> str:
    """The Canvas item a sentence names one located thing in: its link, else the place it names."""
    if sentence.link:
        return sentence.link
    return sentence.verbatim[0] if sentence.verbatim else sentence.text


def _share(share: Fraction) -> str:
    """A threshold as the colour block prints it: ``15%``."""
    return f"{float(share * 100):g}%"


def _check(page: _Page) -> None:
    problems = [violation.line() for violation in page.violations()]
    for where, text in page.texts():
        if not text.text.strip():
            problems.append(f"{where} is empty")
    if isinstance(page, ReviewCategory):
        for row in page.rows:
            if row.question and any(choice.checked for choice in row.choices):
                problems.append(f"{row.code}: a Tier C row ships a pre-selected rating")
            for block in row.blocks:
                registers = {sentence.register for sentence in block.sentences}
                if block.passages is not None:
                    registers |= {block.passages.count.register}
                    registers |= {entry.text.register for entry in block.passages.groups}
                    if block.passages.more is not None:
                        registers.add(block.passages.more.register)
                if registers != {block.register}:
                    problems.append(
                        f"{row.code}: a block for register {block.register} holds "
                        f"{sorted(registers)}"
                    )
    if problems:
        raise ReviewScreenError("the review page breaks its contract:\n  " + "\n  ".join(problems))


__all__ = [
    "ANY",
    "EXAMPLES",
    "LISTED_ROLES",
    "NOTE_MAX",
    "QUESTION",
    "SORTS",
    "CategoryLine",
    "Choice",
    "ColourBlock",
    "Example",
    "ExportFile",
    "Header",
    "Lamp",
    "Nav",
    "Option",
    "Recorded",
    "ReviewCategory",
    "ReviewIndex",
    "ReviewRow",
    "ReviewScreen",
    "ReviewScreenError",
    "SummaryPanel",
    "SummarySentence",
    "View",
    "category_href",
    "index_href",
    "reading_key",
]
