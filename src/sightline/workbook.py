"""The XLSX workbook: every row of the selected rubric, exhaustively (roadmap item 13, SPEC §08).

The PDF (item 14) is action-plan-led and says it is not exhaustive; this is the artifact it points
at. So everything a row carries is here — the proposed rating, the evidence, the action plan, and a
Canvas link for every located item.

A CLEAN WORKBOOK, NOT A COPY OF THE INSTRUMENT
----------------------------------------------
The reference instrument is a macro workbook with whole-row merged ranges, five hidden sheets and a
column of formulas; one of its two files will not open in the standard Python toolchain at all
(SPEC §03). The output of a review is none of that: ``.xlsx``, one header row per sheet, no merged
cells, no hidden sheets, no formulas, and **every cell text**. Text is what survives a round-trip
through CSV unchanged — a float does not, reliably — and a column of numbers is a column somebody
will ``=AVERAGE()``. The instrument's own ``timeToFix`` VALUE encoding (Major 1 … SP 4) exists to be
averaged; nothing here is a number, so nothing here is an aggregate waiting to happen (SPEC §11).

Two sheets, driven by the pack rather than by 3.1.3's layout:

``Criteria``
    One row per rendered criterion, in the instrument's own category order.
``Action Plan``
    Regenerated from the findings, never carried across (SPEC §03). One line per located item —
    an observation, a quote, a question — with its Canvas link, in SPEC §07's order: the priority
    flag crossed with the band, through ``Projection.action_plan_order``, where a null priority
    sorts after every labelled one and is never dropped. A row with nothing
    located still gets one line, so every criterion appears.

THE THREE COVERAGE STATES ARE THREE CELLS' WORTH OF DIFFERENCE
--------------------------------------------------------------
A narrow cell is the easiest place in the product to collapse ``NOT_YET_IMPLEMENTED``,
``NO_DETERMINISTIC_COVERAGE`` and ``SUFFICIENTLY_PRESENT`` into one reassuring blank. The Coverage
column states which of the first two a row is in, in words from the bank that are never clean
wording; only the Proposed rating column can say Sufficiently Present; and **no cell is ever
empty** — :func:`build_workbook` refuses to emit one.

TIER IS A COLUMN, NOT A COLOUR
------------------------------
SPEC §02: Tier A findings and Tier C questions never share a visual channel. In a spreadsheet the
channel that survives CSV, a screen reader and a forwarded copy is the column, so determinacy is
data in a column of its own. A fill would be lost in exactly the round-trip this file must survive.

EVERY WORD IS THE VOICE LAYER'S
-------------------------------
Sentences come from :func:`sightline.voice.render_review`; headers, sheet names and categorical
values are bank labels; values somebody else wrote — the criterion text, codes, the instrument's
rating words, a URL — are verbatim spans. Every cell is linted by item 15's register lint before a
byte is written, and a violation raises. The fix for a failing cell is the words in the bank, never
an exemption here.

A CRITERION'S QUOTES ARE LISTED AS PASSAGE GROUPS (roadmap item 73)
-------------------------------------------------------------------
The Criteria sheet's Evidence cell lists a row's verified quotes as passage groups, every one of
them (:func:`sightline.extract.groups.group_passages`, through
:func:`sightline.voice.render.render_passages`, the grouping the PDF and the review screen use): a
count line, then one line per group with every place it is in. A sentence repeated in twelve modules
is one line naming twelve places rather than twelve lines. The Action plan column and the Action
Plan sheet are unchanged: one line per located item, each with its own Canvas link.

A ROW'S CHECKLIST IS A COLUMN OF ITS OWN (roadmap item 86)
---------------------------------------------------------
A pack row may carry a checklist of observable facts. Where the pack has one on any rendered row,
the Criteria sheet carries a ``Checklist`` column after Evidence: per check, its id and words, the
row's words it cites, what it reads, then its evidence in this review
(:func:`sightline.voice.checklist.render_checklist`). A row without a checklist says so in the
cell. A pack with none, the 3.1.3 pack among them, gets no column, so its workbook is unchanged.
Nothing in the column proposes a rating or says a check is met.

WHY THE HUMAN AGREEMENT FIGURES ARE NOT HERE
--------------------------------------------
The PDF and the review screen state how often independent human reviewers choose the same rating
(roadmap item 24, :mod:`sightline.voice.agreement`). This workbook deliberately does not. It is one
header row per sheet, no merged cells and a lossless CSV round-trip, so a paragraph of prose has no
honest place in it — a note row would be a row that is not a criterion, and a merged banner is
exactly what the format refuses. It is also the designer's working artifact, not the one forwarded
to faculty. **Do not add the statement here to make the surfaces match**; the omission is the
decision. The per-row near-boundary marker *is* here, in its own column.

THE REVIEWER'S RATING IS A COLUMN OF ITS OWN
-------------------------------------------
Operator decision Q2 (2026-10-29, roadmap item 16): where a reviewer recorded a rating on the review
screen, the workbook carries their latest one, in a ``Reviewer's rating`` column beside ``Proposed
rating``. The proposal, its effort estimate and its near-boundary marker are left exactly as the run
made them — never re-banded, never back-computed — so the two can be read side by side and neither
as the other. A row nobody overrode says so in that column. **The column exists only when at least
one rating was recorded**, so a workbook for a course nobody overrode is the workbook item 13 wrote,
cell for cell, and the committed sample does not move.

WHAT IS AND IS NOT EMBEDDED
---------------------------
The document properties are written by this module, not left to the library: no creator, no
last-modified-by, no application name, no company, and one timestamp the caller supplies. The
workbook gets forwarded to faculty; it must not name the operator or the machine. It does carry the
configured Canvas base URL, in every link, because that is its job — which is also why no test
fixture or example may carry a real one.

DETERMINISM
-----------
The same projection and evidence produce the same cells, sheet order and column order. That — cell
by cell — is the bar, rather than byte-identity of the file: an ``.xlsx`` is a zip container whose
bytes depend on the zip and XML writers' versions, and a byte test would fail on a library upgrade
that changed nothing a reader sees. Zip entry timestamps are pinned anyway, so the bytes do not
drift with the clock.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Alignment, Font

from .detect.base import Tier
from .detect.runner import DetectionReport
from .extract.runner import RowExtraction
from .rubric.pack import RubricPack
from .rubric.project import Projection, RowResult
from .rubric.states import Coverage, Rating
from .voice.checklist import RenderedCheck, render_checklists
from .voice.lint import Register, Violation, default_register
from .voice.render import (
    PASSAGE_REGISTER,
    Piece,
    RenderedRow,
    Sentence,
    Voice,
    plain,
    render_passages,
    render_review,
    verbatim,
)

if TYPE_CHECKING:
    from .batch.gate import ExportGate

#: The exported file's name inside the course's export directory.
WORKBOOK_FILENAME = "review.xlsx"

#: Excel refuses more characters than this in one cell. Nothing is truncated to fit: a Criteria
#: cell that would overflow says how many further lines are on the Action Plan sheet, which carries
#: every line.
CELL_LIMIT = 32_767

#: Room a shortened Criteria cell leaves under :data:`CELL_LIMIT` for its closing line, which names
#: how many further lines or passages are on the Action Plan sheet.
_CELL_MARGIN = 200

#: What an XML-illegal control character becomes. XML 1.0 cannot carry them, so no ``.xlsx`` can;
#: the replacement is visible rather than silent.
REPLACEMENT = "�"

#: The sentence roles that name something to act on or decide: a located observation, a quote, a
#: question. Everything else a row says is evidence of what was examined.
ACTION_ROLES = frozenset({"finding", "quote", "question"})

#: Roles left out of the Evidence cell. A detector can record hundreds of observations; they are
#: listed once each on the Action Plan sheet and in the Action plan column, not twice in a row.
_NOT_EVIDENCE = frozenset({"finding"})

_TIER_LABEL = {Tier.A: "tier_A", Tier.B: "tier_B", Tier.C: "tier_C", Tier.D: "tier_D"}
_COVERAGE_LABEL = {
    Coverage.DETERMINISTIC: "coverage_deterministic",
    Coverage.NOT_YET_IMPLEMENTED: "coverage_not_yet_implemented",
    Coverage.NO_DETERMINISTIC_COVERAGE: "coverage_no_deterministic_coverage",
}

_CRITERIA_COLUMNS = (
    "col_category",
    "col_code",
    "col_criterion",
    "col_priority",
    "col_determinacy",
    "col_coverage",
    "col_rating",
    "col_effort",
    "col_near_boundary",
    "col_evidence",
    "col_action_plan",
)
_ACTION_COLUMNS = (
    "col_category",
    "col_code",
    "col_priority",
    "col_rating",
    "col_near_boundary",
    "col_determinacy",
    "col_action_plan",
    "col_how_to_fix",
    "col_link",
    "col_link_kind",
)

#: Column widths, by header label. Presentation only; nothing here reaches a CSV.
_WIDTHS = {
    "col_category": 22,
    "col_code": 10,
    "col_criterion": 50,
    "col_priority": 14,
    "col_determinacy": 26,
    "col_coverage": 30,
    "col_rating": 18,
    "col_reviewer_rating": 18,
    "col_effort": 30,
    "col_near_boundary": 30,
    "col_evidence": 80,
    "col_checklist": 80,
    "col_action_plan": 80,
    "col_how_to_fix": 80,
    "col_link": 45,
    "col_link_kind": 22,
}


class WorkbookError(ValueError):
    """The workbook cannot be built as promised: an empty cell, a lint violation, no base URL."""


# ---------------------------------------------------------------------------------------------
# The table model — what is written, before any library sees it
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Cell:
    """One cell: one or more pieces of text, one per line, each read in its own register.

    A row's Evidence cell can hold a Tier D coverage line above its own tier's lines, so a cell is
    linted piece by piece, each in the register its words were written in, never as one blob in a
    register chosen for it.
    """

    #: ``(register, piece)``, already made safe for a cell by :func:`clean_text`.
    parts: tuple[tuple[str, Piece], ...]
    #: A hyperlink target. Only ever the same URL the cell's text shows.
    link: str | None = None

    @property
    def text(self) -> str:
        return "\n".join(piece.text for _, piece in self.parts)

    def lint(self, register: Register, *, where: str) -> list[Violation]:
        return [
            violation
            for tier, piece in self.parts
            for violation in register.lint(
                piece.text, tier, where=where, sentence=False, spans=piece.spans
            )
        ]


@dataclass(frozen=True, slots=True)
class Sheet:
    name: Cell
    #: The bank label names of the columns, in order.
    columns: tuple[str, ...]
    header: tuple[Cell, ...]
    rows: tuple[tuple[Cell, ...], ...]

    def values(self) -> list[list[str]]:
        """Header row, then data rows, as the strings a reader of the file will see."""
        header = [cell.text for cell in self.header]
        return [header, *([cell.text for cell in row] for row in self.rows)]


@dataclass(frozen=True, slots=True)
class WorkbookModel:
    """The whole workbook as text. :func:`to_xlsx` is the only thing that turns it into a file."""

    sheets: tuple[Sheet, ...]
    created: datetime

    def values(self) -> list[tuple[str, list[list[str]]]]:
        return [(sheet.name.text, sheet.values()) for sheet in self.sheets]

    def cells(self) -> list[tuple[str, Cell]]:
        """Every cell with a location, sheet names included."""
        out: list[tuple[str, Cell]] = []
        for sheet in self.sheets:
            name = sheet.name.text
            out.append((f"sheet name {name!r}", sheet.name))
            out.extend((f"{name} header {i + 1}", c) for i, c in enumerate(sheet.header))
            for r, row in enumerate(sheet.rows, start=2):
                out.extend((f"{name} row {r} column {i + 1}", c) for i, c in enumerate(row))
        return out

    def violations(self, register: Register | None = None) -> list[Violation]:
        rules = register or default_register()
        return [v for where, cell in self.cells() for v in cell.lint(rules, where=where)]


def clean_text(piece: Piece) -> Piece:
    """``piece`` as a cell can hold it, with its verbatim spans moved to match.

    Two changes and no others. A carriage return becomes a line feed, because XML parsing turns
    ``\\r\\n`` into ``\\n`` on the way back in, so a CR could never survive the file anyway — better
    it is normalised here, where the round-trip test can see it, than lost inside the zip. And a
    control character XML 1.0 cannot carry becomes :data:`REPLACEMENT`, visibly.
    """
    text = piece.text
    out: list[str] = []
    # new position of every old position, plus one for the end
    moved: list[int] = []
    index = 0
    while index < len(text):
        moved.append(len(out))
        char = text[index]
        if char == "\r":
            out.append("\n")
            if index + 1 < len(text) and text[index + 1] == "\n":
                index += 1
                moved.append(len(out) - 1)
        elif ILLEGAL_CHARACTERS_RE.match(char):
            out.append(REPLACEMENT)
        else:
            out.append(char)
        index += 1
    moved.append(len(out))
    spans = tuple((moved[start], moved[end]) for start, end in piece.spans)
    return Piece("".join(out), spans)


def _cell(register: str, piece: Piece, link: str | None = None) -> Cell:
    return Cell(parts=((register, clean_text(piece)),), link=link)


def _verbatim_cell(text: str, link: str | None = None) -> Cell:
    return _cell("A", verbatim(text), link)


def _sentences_cell(sentences: Sequence[Sentence], *more: tuple[str, Piece]) -> Cell:
    """Sentences one per line, each keeping its own register, then any further pieces."""
    parts = [
        (sentence.register, clean_text(Piece(sentence.text, sentence.spans)))
        for sentence in sentences
    ]
    parts.extend((register, clean_text(piece)) for register, piece in more)
    return Cell(parts=tuple(parts))


# ---------------------------------------------------------------------------------------------
# Building it
# ---------------------------------------------------------------------------------------------


def build_workbook(
    projection: Projection,
    pack: RubricPack,
    *,
    base_url: str,
    created: datetime,
    report: DetectionReport | None = None,
    extractions: Sequence[RowExtraction] | Mapping[str, RowExtraction] | None = None,
    course_id: str | None = None,
    overrides: Mapping[str, Rating] | None = None,
    voice: Voice | None = None,
    register: Register | None = None,
) -> WorkbookModel:
    """Every row of ``projection`` as a workbook model, linted, with no empty cell.

    ``pack`` supplies the category titles, and must be the pack the projection was made from.
    ``base_url`` is the configured Canvas URL every link is built from; without one there would be
    findings without links, so it is required. ``created`` is the timestamp the document properties
    carry — the caller's, never the clock's. ``overrides`` is the reviewer's latest rating per row
    code (:func:`sightline.rubric.overrides.reviewer_ratings`); empty or ``None`` adds nothing.
    """
    if not base_url:
        raise WorkbookError(
            "A Canvas base URL is required: every located item in the workbook carries a link."
        )
    if pack.id != projection.pack_id:
        raise WorkbookError(
            f"the projection is of pack {projection.pack_id!r} and the pack given is {pack.id!r}"
        )
    if created.tzinfo is None:
        raise WorkbookError("created must be timezone-aware; the workbook records UTC")
    voice = voice or Voice()
    rules = register or default_register()
    review = render_review(
        projection,
        report=report,
        extractions=extractions,
        base_url=base_url,
        course_id=course_id,
        voice=voice,
    )
    rendered = {row.code: row for row in review.rows}
    if [row.code for row in projection.rows] != [row.code for row in review.rows]:
        raise WorkbookError("the rendered review does not follow the projection's row order")

    problems = [
        violation.line()
        for row in review.rows
        for sentence in row.sentences
        for violation in sentence.lint(rules, where=f"{row.code} {sentence.shape}")
    ]
    if problems:
        raise WorkbookError("rendered sentences break the register:\n  " + "\n  ".join(problems))

    checklists = render_checklists(
        pack, report=report, extractions=_by_code(extractions), voice=voice, base_url=base_url
    )
    reviewed = dict(overrides or {})
    unknown = sorted(set(reviewed) - set(rendered))
    if unknown:
        raise WorkbookError(
            f"a reviewer's rating was given for {unknown}, which this projection has no row for"
        )
    titles = {section.code: section.title for section in pack.sections}
    labels = _rating_labels(projection, pack)
    by_code: Mapping[str, RowExtraction]
    if extractions is None:
        by_code = {}
    elif isinstance(extractions, Mapping):
        by_code = extractions
    else:
        by_code = {entry.criterion: entry for entry in extractions}
    ctx = _Builder(
        voice=voice,
        titles=titles,
        labels=labels,
        projection=projection,
        overrides=reviewed,
        extractions=by_code,
        base_url=base_url,
        checklists=checklists,
    )
    criteria_columns = _with_checklist(_with_reviewer(_CRITERIA_COLUMNS, reviewed), checklists)
    action_columns = _with_reviewer(_ACTION_COLUMNS, reviewed)

    criteria = Sheet(
        name=ctx.label("sheet_criteria"),
        columns=criteria_columns,
        header=tuple(ctx.label(name) for name in criteria_columns),
        rows=tuple(ctx.criteria_row(row, rendered[row.code]) for row in projection.rows),
    )
    action_rows: list[tuple[Cell, ...]] = []
    for row in projection.action_plan_order():
        action_rows.extend(ctx.action_lines(row, rendered[row.code]))
    action = Sheet(
        name=ctx.label("sheet_action_plan"),
        columns=action_columns,
        header=tuple(ctx.label(name) for name in action_columns),
        rows=tuple(action_rows),
    )
    model = WorkbookModel(sheets=(criteria, action), created=created.astimezone(UTC))
    _check(model, rules)
    return model


def _with_reviewer(columns: tuple[str, ...], overrides: Mapping[str, Rating]) -> tuple[str, ...]:
    """``columns`` with the reviewer's column after the proposal's, if any rating was recorded."""
    if not overrides:
        return columns
    at = columns.index("col_rating") + 1
    return (*columns[:at], "col_reviewer_rating", *columns[at:])


def _with_checklist(
    columns: tuple[str, ...], checklists: Mapping[str, tuple[RenderedCheck, ...]]
) -> tuple[str, ...]:
    """``columns`` with the Checklist column after Evidence, if any row carries a checklist."""
    if not checklists:
        return columns
    at = columns.index("col_evidence") + 1
    return (*columns[:at], "col_checklist", *columns[at:])


def _by_code(
    extractions: Sequence[RowExtraction] | Mapping[str, RowExtraction] | None,
) -> Mapping[str, RowExtraction]:
    if extractions is None:
        return {}
    if isinstance(extractions, Mapping):
        return extractions
    return {entry.criterion: entry for entry in extractions}


def _rating_labels(projection: Projection, pack: RubricPack) -> Mapping[str, str]:
    scale = projection.rating_scale or pack.rating_scale
    out = {
        Rating.SUFFICIENTLY_PRESENT.value: scale.sufficiently_present,
        Rating.NOT_APPLICABLE.value: scale.not_applicable,
        Rating.NO_RESPONSE.value: scale.no_response,
    }
    out.update({band.rating: band.label for band in scale.bands})
    return out


@dataclass(frozen=True, slots=True)
class _Builder:
    voice: Voice
    titles: Mapping[str, str]
    labels: Mapping[str, str]
    projection: Projection
    overrides: Mapping[str, Rating]
    extractions: Mapping[str, RowExtraction]
    base_url: str
    #: Each row's rendered checklist (item 86). Empty when the pack has none: then no column.
    checklists: Mapping[str, tuple[RenderedCheck, ...]] = field(default_factory=dict)

    def label(self, name: str) -> Cell:
        register, piece = self.voice.label(name)
        return _cell(register, piece)

    def fragment(self, name: str, **values: Piece | str | int) -> Cell:
        register, _ = self.voice.bank.fmt(name)
        return _cell(register, self.voice.fragment(name, **values))

    # -- the shared columns -------------------------------------------------------------------

    def category(self, row: RowResult) -> Cell:
        return _verbatim_cell(self.titles.get(row.section, row.section))

    def priority(self, row: RowResult) -> Cell:
        if row.priority is None:
            return self.fragment("no_priority")
        return _verbatim_cell(row.priority)

    def determinacy(self, row: RowResult) -> Cell:
        return self.label(_TIER_LABEL[row.tier])

    def rating(self, row: RowResult) -> Cell:
        return _verbatim_cell(row.label)

    def ratings(self, row: RowResult) -> tuple[Cell, ...]:
        """The proposal's cell, then — when any rating was recorded — the reviewer's.

        The reviewer's cell names the instrument's own word for their rating, or says none was
        recorded for this row. It never falls back to the proposal: a blank reviewer column
        filled with the machine's words is exactly the confusion Q2 rules out.
        """
        if not self.overrides:
            return (self.rating(row),)
        human = self.overrides.get(row.code)
        if human is None:
            return (self.rating(row), self.label("reviewer_none"))
        return (self.rating(row), _verbatim_cell(self.labels[human.value]))

    def near(self, row: RowResult) -> Cell:
        near = row.near_boundary
        if near is not None:
            return self.fragment(
                "near_boundary",
                hours=plain(f"{near.hours:g} h"),
                distance=plain(f"{near.distance_hours:g} h"),
                below=verbatim(self.labels.get(near.below, near.below)),
                above=verbatim(self.labels.get(near.above, near.above)),
                threshold=plain(f"{near.threshold_hours:g} h"),
                margin=plain(f"{near.margin_hours:g} h"),
            )
        if row.rating.is_band and row.hours is not None:
            return self.label("near_none")
        return self.label("near_not_banded")

    # -- Criteria -----------------------------------------------------------------------------

    def criteria_row(self, row: RowResult, rendered: RenderedRow) -> tuple[Cell, ...]:
        return (
            self.category(row),
            _verbatim_cell(row.code),
            _verbatim_cell(row.text),
            self.priority(row),
            self.determinacy(row),
            self.label(_COVERAGE_LABEL[row.coverage]),
            *self.ratings(row),
            self.effort_cell(row),
            self.near(row),
            self.evidence_cell(row, rendered),
            *((self.checklist_cell(row),) if self.checklists else ()),
            self.action_cell(row, rendered),
        )

    def checklist_cell(self, row: RowResult) -> Cell:
        """A row's checklist, one check after another: its words, then its evidence (item 86)."""
        checks = self.checklists.get(row.code, ())
        if not checks:
            return self.label("checklist_none")
        lines: list[tuple[str, Piece]] = []
        for check in checks:
            lines.append((check.register, verbatim(check.label) + plain(" ") + check.check))
            lines.append((check.register, check.cites))
            lines.append((check.register, check.source))
            lines.extend((s.register, Piece(s.text, s.spans)) for s in check.sentences)
        cell = _sentences_cell((), *lines)
        if len(cell.text) <= CELL_LIMIT:
            return cell
        # Whole lines under the limit, then how many more there are and where every one is: a
        # computed check over a large course can list hundreds of observations. Nothing is cut
        # mid-line, and the review screen lists them all.
        size = 0
        kept = 0
        for _, piece in lines:
            size += 1 + len(clean_text(piece).text)
            if size > CELL_LIMIT - _CELL_MARGIN:
                break
            kept += 1
        register, _ = self.voice.bank.fmt("checklist_more")
        more = self.voice.fragment(
            "checklist_more",
            lines=self.voice.count(len(lines) - kept, "further_line"),
            code=verbatim(row.code),
        )
        return _sentences_cell((), *lines[:kept], (register, more))

    def evidence_cell(self, row: RowResult, rendered: RenderedRow) -> Cell:
        """What was examined and located; a row's quotes as passage groups, every one listed."""
        evidence = [s for s in rendered.sentences if s.role not in _NOT_EVIDENCE]
        quotes = [s for s in evidence if s.role == "quote"]
        if not quotes:
            return _sentences_cell(evidence)
        extraction = self.extractions.get(row.code)
        items = extraction.result.evidence if extraction is not None else ()
        grouped = render_passages(items, voice=self.voice, base_url=self.base_url)
        if grouped is None or grouped.quotes != len(quotes):
            raise WorkbookError(
                f"{row.code}: the renderer quoted {len(quotes)} passage(s) and the extraction "
                f"holds {len(items)} verified quote(s); the groups would not stand for the quotes"
            )
        head = [s for s in evidence if s.role != "quote"]
        lines = [entry.line(self.voice) for entry in grouped.groups]
        cell = _sentences_cell(
            head,
            (PASSAGE_REGISTER, grouped.count),
            *((PASSAGE_REGISTER, line) for line in lines),
        )
        if len(cell.text) <= CELL_LIMIT:
            return cell
        # Keep the sentences, the count line and whole group lines under the limit, then say how
        # many further groups there are and where every place is listed (roadmap item 77). Nothing
        # is cut mid-line and nothing is dropped: the Action Plan sheet has a line for each place.
        size = len(_sentences_cell(head, (PASSAGE_REGISTER, grouped.count)).text)
        kept = 0
        for line in lines:
            size += 1 + len(clean_text(line).text)
            if size > CELL_LIMIT - _CELL_MARGIN:
                break
            kept += 1
        rest = grouped.groups[kept:]
        places = {place for entry in rest for place in entry.group.places}
        register, _ = self.voice.bank.fmt("evidence_more")
        more = self.voice.fragment(
            "evidence_more",
            passages=self.voice.count(len(rest), "further_passage"),
            code=verbatim(row.code),
            places=self.voice.count(len(places), "place"),
        )
        return _sentences_cell(
            head,
            (PASSAGE_REGISTER, grouped.count),
            *((PASSAGE_REGISTER, line) for line in lines[:kept]),
            (register, more),
        )

    def effort_cell(self, row: RowResult) -> Cell:
        if not (row.rating.is_band and row.hours is not None):
            return self.label("effort_none")
        name = "effort_calibrated" if self.projection.effort.calibrated else "effort_placeholder"
        return self.fragment(name, hours=plain(f"{row.hours:g} h"))

    def action_cell(self, row: RowResult, rendered: RenderedRow) -> Cell:
        actions = [s for s in rendered.sentences if s.role in ACTION_ROLES]
        if not actions:
            return self.label("action_none")
        cell = _sentences_cell(actions)
        if len(cell.text) <= CELL_LIMIT:
            return cell
        # Keep whole sentences, then say how many more there are and where. Nothing is cut.
        kept: list[Sentence] = []
        for sentence in actions:
            trial = _sentences_cell([*kept, sentence])
            if len(trial.text) > CELL_LIMIT - _CELL_MARGIN:
                break
            kept.append(sentence)
        register, _ = self.voice.bank.fmt("action_plan_more")
        more = self.voice.fragment(
            "action_plan_more",
            lines=plain(str(len(actions) - len(kept))),
            code=verbatim(row.code),
        )
        return _sentences_cell(kept, (register, more))

    # -- Action Plan --------------------------------------------------------------------------

    def action_lines(self, row: RowResult, rendered: RenderedRow) -> list[tuple[Cell, ...]]:
        actions = [s for s in rendered.sentences if s.role in ACTION_ROLES]
        # A row with nothing located still gets a line — its own first sentence, which says what
        # it examined or why nothing did — so the sheet lists every criterion and none silently.
        lines = actions or list(rendered.sentences[:1])
        shared = (
            self.category(row),
            _verbatim_cell(row.code),
            self.priority(row),
            *self.ratings(row),
            self.near(row),
            self.determinacy(row),
        )
        findings = iter(row.findings)
        out = []
        for sentence in lines:
            # A finding line is the next of the row's findings: the renderer states them in order,
            # one sentence each (the PDF's plan holds it to that, and so does this zip).
            detector = None
            if sentence.role == "finding":
                finding = next(findings, None)
                if finding is None:
                    raise WorkbookError(
                        f"{row.code}: more observation lines than observations; the how-to "
                        "column would not stand beside the line it is about"
                    )
                detector = finding.detector
            if sentence.link:
                link = _verbatim_cell(sentence.link, link=sentence.link)
                kind = self.label("link_item" if sentence.link_exact else "link_search")
            else:
                link = self.label("link_none")
                kind = self.label("link_none")
            out.append((*shared, _sentences_cell([sentence]), self.howto(detector), link, kind))
        if next(findings, None) is not None:
            raise WorkbookError(
                f"{row.code}: more observations than observation lines; the how-to column "
                "would not stand beside the line it is about"
            )
        return out

    def howto(self, detector: str | None) -> Cell:
        """How to make this line's fix in Canvas (roadmap item 91), with the source it cites.

        The bank's words, written by a person from the cited page; a line with no check behind it,
        or from a check the bank holds no entry for, says that none is written — never a generic
        instruction in its place.
        """
        entry = self.voice.bank.fix(detector) if detector is not None else None
        if entry is None:
            return self.label("howto_none")
        register, _ = self.voice.bank.fmt("howto_source")
        sources = [
            (register, clean_text(self.voice.fragment("howto_source", url=verbatim(url))))
            for url in entry.sources
        ]
        return Cell(parts=((entry.register, clean_text(plain(entry.text))), *sources))


def _check(model: WorkbookModel, rules: Register) -> None:
    """Refuse the model rather than write a cell that breaks a promise."""
    problems: list[str] = []
    for where, cell in model.cells():
        if not cell.text.strip():
            problems.append(f"{where} is empty; no cell may be blank")
        if len(cell.text) > CELL_LIMIT:
            problems.append(f"{where} holds {len(cell.text)} characters; the limit is {CELL_LIMIT}")
    problems.extend(violation.line() for violation in model.violations(rules))
    for sheet in model.sheets:
        width = len(sheet.header)
        problems.extend(
            f"{sheet.name.text} row {index} has {len(row)} cells for {width} columns"
            for index, row in enumerate(sheet.rows, start=2)
            if len(row) != width
        )
    if problems:
        raise WorkbookError("the workbook breaks its contract:\n  " + "\n  ".join(problems))


# ---------------------------------------------------------------------------------------------
# Writing it
# ---------------------------------------------------------------------------------------------

#: Every zip entry carries this timestamp, so the container does not drift with the clock.
_ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)

_CORE = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/'
    'core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" '
    'xmlns:dcterms="http://purl.org/dc/terms/" '
    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
    '<dcterms:created xsi:type="dcterms:W3CDTF">{created}</dcterms:created>'
    '<dcterms:modified xsi:type="dcterms:W3CDTF">{created}</dcterms:modified>'
    "</cp:coreProperties>"
)
_APP = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
    '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"'
    "/>"
)


def to_xlsx(model: WorkbookModel) -> bytes:
    """The workbook as ``.xlsx`` bytes. Never a path: the export gate does the writing."""
    book = Workbook()
    book.remove(book.active)
    bold = Font(bold=True)
    wrap = Alignment(wrap_text=True, vertical="top")
    for sheet in model.sheets:
        ws = book.create_sheet(title=sheet.name.text)
        for column, cell in enumerate(sheet.header, start=1):
            target = ws.cell(row=1, column=column)
            _set_text(target, cell.text)
            target.font = bold
        for r, row in enumerate(sheet.rows, start=2):
            for column, cell in enumerate(row, start=1):
                target = ws.cell(row=r, column=column)
                _set_text(target, cell.text)
                target.alignment = wrap
                if cell.link:
                    target.hyperlink = cell.link
        ws.freeze_panes = "A2"
        for column, name in enumerate(sheet.columns, start=1):
            letter = ws.cell(row=1, column=column).column_letter
            ws.column_dimensions[letter].width = _WIDTHS.get(name, 20)
    buffer = io.BytesIO()
    book.save(buffer)
    return _pin_properties(buffer.getvalue(), model.created)


def _set_text(target, text: str) -> None:  # type: ignore[no-untyped-def]
    # openpyxl reads a string starting with "=" as a formula. Course text can start with anything,
    # and a quote must never become a formula, so every cell is pinned to the string type.
    target.value = text
    target.data_type = "s"


def _pin_properties(data: bytes, created: datetime) -> bytes:
    """Replace the library's document properties with ours, and pin every entry's timestamp.

    openpyxl stamps ``modified`` with the clock on every save and names itself as the application;
    neither is a fact about the review. Rewriting the two parts is the only way to control both.
    """
    stamp = escape(created.strftime("%Y-%m-%dT%H:%M:%SZ"))
    replaced = {
        "docProps/core.xml": _CORE.replace("{created}", stamp).encode("utf-8"),
        "docProps/app.xml": _APP.encode("utf-8"),
    }
    out = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(data)) as source,
        zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target,
    ):
        for info in source.infolist():
            body = replaced.get(info.filename, source.read(info.filename))
            entry = zipfile.ZipInfo(info.filename, date_time=_ZIP_EPOCH)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            target.writestr(entry, body)
    return out.getvalue()


def export_workbook(gate: ExportGate, course_id: str, data: bytes) -> Path:
    """Write the workbook for one course through the export gate (SPEC §09).

    Refused, by the gate, for a course whose review nobody has opened.
    """
    return gate.save(course_id, WORKBOOK_FILENAME, data)


__all__ = [
    "ACTION_ROLES",
    "CELL_LIMIT",
    "REPLACEMENT",
    "WORKBOOK_FILENAME",
    "Cell",
    "Sheet",
    "WorkbookError",
    "WorkbookModel",
    "build_workbook",
    "clean_text",
    "export_workbook",
    "to_xlsx",
]
