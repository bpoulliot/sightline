"""The course report: the short PDF addressed to the faculty member (roadmap item 99).

Decided 2026-12-17 (operator). An export gives two PDFs. The **evidence report** is the PDF item 14
built for the instructional designer (:mod:`sightline.report.model`), retitled and otherwise
unchanged. The **course report**, built here, is what the faculty member reads, in this order:

1. the course, the rubric and the course colour (item 96), with the counts it came from and the
   criteria the reviewer left out as Not Applicable;
2. **criterion by criterion**, in the instrument's order, one compact entry each: the automated
   proposal, the reviewer's rating, the reviewer's comment and the summary the reviewer approved
   (item 97). A criterion with no approved summary prints the comment alone;
3. **a summary of revisions**: the revision suggestions the reviewer accepted (item 98), by
   criterion, in the instrument's priority and then by the reviewer's rating, the largest band
   first, then in the instrument's order;
4. **strengths**: each criterion the reviewer rated Sufficiently Present, with any optional
   enhancement the reviewer accepted.

It carries no methodology preamble, no tier, coverage, near-boundary or effort-hours vocabulary, and
no quote list. Every word is either the reviewer's (their comment, the summary they saved, the
suggestions they accepted), the instrument's (a criterion's text, a rating word, a section title),
the course's name, or a phrase-bank entry; each bank entry it prints is named in ``register.yaml``'s
``course_report`` list, which refuses that vocabulary at load, and :func:`build_course_report`
refuses to print an entry the list does not name.

**Nothing is printed until every criterion is rated.** The colour is computed from the reviewer's
ratings only, and a report addressed to a faculty member with a criterion nobody rated would carry
the machine's proposal as the only word on it. :func:`unrated_criteria` names what is missing, and
the export refuses with that list (:class:`UnratedCriteriaError`) before it writes anything.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from dataclasses import field as _field
from datetime import UTC, datetime
from fractions import Fraction
from typing import TYPE_CHECKING

from ..detect.base import Tier
from ..rubric.colour import (
    RED_MAJOR_SHARE,
    YELLOW_MODERATE_MAJOR_SHARE,
    Colour,
    course_colour,
)
from ..rubric.project import RowResult, severity_rank
from ..rubric.states import Rating
from ..voice.lint import Register, Violation, default_register
from ..voice.render import Piece, Voice, plain, verbatim
from .loader import LoadedReview
from .model import ReportError, Text, anchor_for, rating_word

if TYPE_CHECKING:  # pragma: no cover - typing only; sightline.suggest imports the report package
    from ..suggest import Accepted as AcceptedSuggestion


class UnratedCriteriaError(ReportError):
    """An export was asked for while a criterion has no rating recorded by the reviewer."""

    def __init__(self, codes: Sequence[str]) -> None:
        self.codes = tuple(codes)
        noun = "criterion has" if len(self.codes) == 1 else "criteria have"
        super().__init__(
            f"{len(self.codes)} {noun} no rating recorded by the reviewer: "
            f"{', '.join(self.codes)}. The course report and the evidence report are written "
            "only once every criterion has one; Not Applicable and No Response are ratings too."
        )


def unrated_criteria(review: LoadedReview, ratings: Mapping[str, Rating]) -> tuple[str, ...]:
    """The review's criteria with no rating recorded by the reviewer, in the instrument's order."""
    return tuple(row.code for row in review.projection.rows if row.code not in ratings)


# ---------------------------------------------------------------------------------------------
# The pieces
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Lamp:
    """One lamp of the stoplight; only the lit one carries its word (RSI 9's own rule)."""

    colour: str
    lit: bool
    word: Text | None


@dataclass(frozen=True, slots=True)
class ColourBlock:
    """The course colour (item 96), the counts it came from and the criteria left out."""

    heading: Text
    intro: Text
    rule: Text
    #: ``None`` only when the reviewer recorded every criterion Not Applicable.
    colour: str | None
    lamps: tuple[Lamp, ...]
    counts: Text | None
    excluded: Text | None
    #: Why there is no colour, when there is none.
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
class CourseEntry:
    """One criterion, compactly: proposal, the reviewer's rating, comment and approved summary."""

    code: str
    anchor: str
    criterion: Text
    proposal: Text
    rating: Text
    #: The reviewer's comment, labelled; ``None`` when they wrote none.
    comment: Text | None = None
    #: The summary the reviewer approved (item 97), labelled; ``None`` when none was approved.
    summary: Text | None = None


@dataclass(frozen=True, slots=True)
class CourseSection:
    """One category of the instrument and its criteria."""

    code: str
    title: Text
    entries: tuple[CourseEntry, ...]


@dataclass(frozen=True, slots=True)
class Revision:
    """One criterion's accepted revision suggestions (item 98), under its code and rating."""

    code: str
    #: The anchor of the criterion's entry above.
    target: str
    head: Text
    suggestions: tuple[Text, ...]


@dataclass(frozen=True, slots=True)
class Strength:
    """One criterion the reviewer rated Sufficiently Present, with any accepted enhancement."""

    code: str
    target: str
    criterion: Text
    enhancements: tuple[Text, ...] = ()


@dataclass(frozen=True, slots=True)
class CourseReport:
    """The whole course report. :func:`sightline.report.pdf.to_course_pdf` prints it."""

    created: datetime
    title: Text
    kind: Text
    course: Text
    course_link: str
    instrument: Text
    opened: Text
    running: Text
    colour: ColourBlock
    criteria_heading: Text
    criteria: tuple[CourseSection, ...]
    revisions_heading: Text
    revisions_intro: Text
    revisions: tuple[Revision, ...]
    #: Printed in place of the revisions when the reviewer accepted none.
    revisions_none: Text | None
    strengths_heading: Text
    strengths_intro: Text
    strengths: tuple[Strength, ...]
    #: Printed in place of the strengths when the reviewer rated no criterion Sufficiently Present.
    strengths_none: Text | None
    #: Every bank entry the report prints, as the lint names it (``formats.<name>``,
    #: ``labels.<name>``): each must be in ``register.yaml``'s ``course_report`` list.
    entries: frozenset[str] = _field(default_factory=frozenset)

    def texts(self) -> Iterator[tuple[str, Text]]:
        """Every fixed or verbatim piece of text with a location, for the lint."""
        yield "title", self.title
        yield "kind", self.kind
        yield "course", self.course
        yield "instrument", self.instrument
        yield "opened", self.opened
        yield "running", self.running
        yield from self.colour.texts()
        yield "criteria heading", self.criteria_heading
        for section in self.criteria:
            yield f"section {section.code} title", section.title
            for entry in section.entries:
                yield f"{entry.code} criterion", entry.criterion
                yield f"{entry.code} proposal", entry.proposal
                yield f"{entry.code} rating", entry.rating
                if entry.comment is not None:
                    yield f"{entry.code} comment", entry.comment
                if entry.summary is not None:
                    yield f"{entry.code} summary", entry.summary
        yield "revisions heading", self.revisions_heading
        yield "revisions intro", self.revisions_intro
        if self.revisions_none is not None:
            yield "revisions none", self.revisions_none
        for revision in self.revisions:
            yield f"revision {revision.code} head", revision.head
            for index, text in enumerate(revision.suggestions, start=1):
                yield f"revision {revision.code} suggestion {index}", text
        yield "strengths heading", self.strengths_heading
        yield "strengths intro", self.strengths_intro
        if self.strengths_none is not None:
            yield "strengths none", self.strengths_none
        for strength in self.strengths:
            yield f"strength {strength.code} criterion", strength.criterion
            for index, text in enumerate(strength.enhancements, start=1):
                yield f"strength {strength.code} enhancement {index}", text

    def violations(self, register: Register | None = None) -> list[Violation]:
        rules = register or default_register()
        return [v for where, text in self.texts() for v in text.lint(rules, where=where)]

    def links(self) -> Iterator[tuple[str, str]]:
        """The one Canvas link the course report carries: the course itself."""
        yield "course", self.course_link


# ---------------------------------------------------------------------------------------------
# Building it
# ---------------------------------------------------------------------------------------------


def build_course_report(
    review: LoadedReview,
    *,
    created: datetime,
    ratings: Mapping[str, Rating],
    comments: Mapping[str, str] | None = None,
    summaries: Mapping[str, str] | None = None,
    suggestions: Mapping[str, Sequence[AcceptedSuggestion]] | None = None,
    voice: Voice | None = None,
    register: Register | None = None,
) -> CourseReport:
    """The course report for one loaded review, linted, or :class:`ReportError`.

    ``ratings`` is the reviewer's latest rating per row code
    (:func:`sightline.rubric.overrides.reviewer_ratings`) and must hold every criterion, or
    :class:`UnratedCriteriaError` names the ones it lacks. ``comments`` is the note the reviewer
    recorded with that rating, ``summaries`` the summary text the reviewer saved (item 97) and
    ``suggestions`` the suggestions the reviewer accepted for the current rating (item 98), each by
    row code. ``created`` is the moment the review was opened, never the clock.
    """
    if not review.base_url:
        raise ReportError(
            "The review file records no Canvas base URL, and the course report links the course "
            "from it."
        )
    if created.tzinfo is None:
        raise ReportError("created must be timezone-aware; the report records UTC")
    rows = review.projection.rows
    codes = {row.code for row in rows}
    missing = unrated_criteria(review, ratings)
    if missing:
        raise UnratedCriteriaError(missing)
    for name, given in (
        ("a reviewer's rating", ratings),
        ("a comment", comments or {}),
        ("a saved summary", summaries or {}),
        ("an accepted suggestion", suggestions or {}),
    ):
        stray = sorted(set(given) - codes)
        if stray:
            raise ReportError(f"{name} was given for {stray}, which this review has no row for")
    ctx = _Builder(voice=voice or Voice(), review=review)
    rules = register or default_register()

    comment = {code: _one_line(text) for code, text in (comments or {}).items() if _one_line(text)}
    saved = {code: _one_line(text) for code, text in (summaries or {}).items() if _one_line(text)}
    accepted = {code: tuple(items) for code, items in (suggestions or {}).items() if items}

    titles = {section.code: section.title for section in review.pack.sections}
    order = [section.code for section in review.pack.sections]
    by_section: dict[str, list[RowResult]] = {}
    for row in rows:
        by_section.setdefault(row.section, []).append(row)
    order.extend(code for code in by_section if code not in order)
    criteria = tuple(
        CourseSection(
            code=code,
            title=Text("A", verbatim(titles.get(code, code))),
            entries=tuple(
                ctx.entry(row, ratings[row.code], comment.get(row.code), saved.get(row.code))
                for row in by_section[code]
            ),
        )
        for code in order
        if by_section.get(code)
    )

    revisions = ctx.revisions(ratings, accepted)
    strengths = ctx.strengths(ratings, accepted)
    sufficiently_present = verbatim(rating_word(review, Rating.SUFFICIENTLY_PRESENT))
    course_name = review.course_name or review.course_id or ""
    instrument = verbatim(review.pack.name)
    stamp = created.astimezone(UTC)
    model = CourseReport(
        created=stamp,
        title=ctx.fragment(
            "course_report_title", course=verbatim(course_name), instrument=instrument
        ),
        kind=ctx.label("course_report_kind"),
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
        running=ctx.fragment(
            "course_report_running", course=verbatim(course_name), instrument=instrument
        ),
        colour=ctx.colour(ratings),
        criteria_heading=ctx.label("course_report_criteria_heading"),
        criteria=criteria,
        revisions_heading=ctx.label("course_report_revisions_heading"),
        revisions_intro=ctx.fragment(
            "course_report_revisions_intro", label=verbatim(rating_word(review, Rating.MAJOR))
        ),
        revisions=revisions,
        revisions_none=None if revisions else ctx.label("course_report_revisions_none"),
        strengths_heading=ctx.label("course_report_strengths_heading"),
        strengths_intro=ctx.fragment("course_report_strengths_intro", label=sufficiently_present),
        strengths=strengths,
        strengths_none=(
            None
            if strengths
            else ctx.fragment("course_report_strengths_none", label=sufficiently_present)
        ),
        entries=frozenset(ctx.used),
    )
    _check(model, rules)
    return model


def _one_line(text: str | None) -> str:
    return " ".join((text or "").split())


@dataclass(slots=True)
class _Builder:
    voice: Voice
    review: LoadedReview
    #: Every bank entry handed out, as the lint names it.
    used: set[str] = _field(default_factory=set)

    def label(self, name: str) -> Text:
        self.used.add(f"labels.{name}")
        register, piece = self.voice.label(name)
        return Text(register, piece)

    def fragment(self, name: str, **values: Piece | str | int) -> Text:
        self.used.add(f"formats.{name}")
        register, _ = self.voice.bank.fmt(name)
        return Text(register, self.voice.fragment(name, **values))

    def word(self, rating: Rating) -> Piece:
        return verbatim(rating_word(self.review, rating))

    # -- the colour (roadmap item 96) -----------------------------------------------------------

    def colour(self, ratings: Mapping[str, Rating]) -> ColourBlock:
        result = course_colour([row.code for row in self.review.projection.rows], ratings)
        not_applicable = self.word(Rating.NOT_APPLICABLE)
        major = self.word(Rating.MAJOR)
        moderate = self.word(Rating.MODERATE)
        heading = self.label("colour_heading")
        intro = self.fragment("course_report_colour_intro", not_applicable=not_applicable)
        # The shares are the operator's thresholds, put in as spans, as on the review screen.
        rule = self.fragment(
            "colour_rule",
            major=major,
            moderate=moderate,
            red_share=verbatim(_share(RED_MAJOR_SHARE)),
            yellow_share=verbatim(_share(YELLOW_MODERATE_MAJOR_SHARE)),
        )
        if result.unrated:  # pragma: no cover - build_course_report refuses this first
            raise UnratedCriteriaError(result.unrated)
        if result.colour is None:
            return ColourBlock(
                heading=heading,
                intro=intro,
                rule=rule,
                colour=None,
                lamps=(),
                counts=None,
                excluded=None,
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
        return ColourBlock(
            heading=heading,
            intro=intro,
            rule=rule,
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

    # -- criterion by criterion -----------------------------------------------------------------

    def entry(
        self, row: RowResult, rating: Rating, comment: str | None, summary: str | None
    ) -> CourseEntry:
        if row.tier is Tier.C:
            proposal = self.label("course_report_no_proposal")
        else:
            proposal = self.fragment("course_report_proposal", label=verbatim(row.label))
        return CourseEntry(
            code=row.code,
            anchor=anchor_for(row.code),
            criterion=Text("A", verbatim(row.text)),
            proposal=proposal,
            rating=self.fragment("course_report_rating", label=self.word(rating)),
            comment=(
                self.fragment("course_report_comment", text=verbatim(comment)) if comment else None
            ),
            summary=(
                self.fragment("course_report_summary", text=verbatim(summary)) if summary else None
            ),
        )

    # -- the summary of revisions (roadmap item 98's accepted suggestions) ---------------------

    def revisions(
        self,
        ratings: Mapping[str, Rating],
        accepted: Mapping[str, tuple[AcceptedSuggestion, ...]],
    ) -> tuple[Revision, ...]:
        """Accepted suggestions that are not optional enhancements, by criterion, in the decided
        order: the instrument's priority, then the reviewer's rating (the largest band first),
        then the instrument's order."""
        projection = self.review.projection
        keyed: list[tuple[tuple[int, int, int], Revision]] = []
        for position, row in enumerate(projection.rows):
            items = [item for item in accepted.get(row.code, ()) if not item.optional]
            if not items:
                continue
            rating = ratings[row.code]
            keyed.append(
                (
                    (projection.priority_rank(row.priority), severity_rank(rating), position),
                    Revision(
                        code=row.code,
                        target=anchor_for(row.code),
                        head=self.fragment(
                            "course_report_revision_head",
                            code=verbatim(row.code),
                            label=self.word(rating),
                        ),
                        suggestions=tuple(
                            Text("A", verbatim(_one_line(item.text))) for item in items
                        ),
                    ),
                )
            )
        keyed.sort(key=lambda pair: pair[0])
        return tuple(revision for _, revision in keyed)

    # -- strengths ------------------------------------------------------------------------------

    def strengths(
        self,
        ratings: Mapping[str, Rating],
        accepted: Mapping[str, tuple[AcceptedSuggestion, ...]],
    ) -> tuple[Strength, ...]:
        """The criteria the reviewer rated Sufficiently Present, in the instrument's order, each
        with the optional enhancements the reviewer accepted."""
        out: list[Strength] = []
        for row in self.review.projection.rows:
            if ratings.get(row.code) is not Rating.SUFFICIENTLY_PRESENT:
                continue
            out.append(
                Strength(
                    code=row.code,
                    target=anchor_for(row.code),
                    criterion=Text("A", verbatim(row.text)),
                    enhancements=tuple(
                        self.fragment(
                            "course_report_enhancement", text=verbatim(_one_line(item.text))
                        )
                        for item in accepted.get(row.code, ())
                        if item.optional
                    ),
                )
            )
        return tuple(out)


def _share(share: Fraction) -> str:
    """A threshold as the colour block prints it, as the review screen does: ``15%``."""
    return f"{float(share * 100):g}%"


def _check(model: CourseReport, rules: Register) -> None:
    problems = [violation.line() for violation in model.violations(rules)]
    for where, text in model.texts():
        if not text.text.strip():
            problems.append(f"{where} is empty")
    unlisted = sorted(model.entries - rules.course_report_forbidden_in)
    if unlisted:
        problems.append(
            "the course report prints bank entries register.yaml's course_report list does not "
            f"read: {unlisted}"
        )
    if not model.course_link:
        problems.append("the course has no Canvas link")
    if problems:
        raise ReportError("the course report breaks its contract:\n  " + "\n  ".join(problems))


__all__ = [
    "ColourBlock",
    "CourseEntry",
    "CourseReport",
    "CourseSection",
    "Lamp",
    "Revision",
    "Strength",
    "UnratedCriteriaError",
    "build_course_report",
    "unrated_criteria",
]
