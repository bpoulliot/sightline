"""The finding renderer: typed findings in, sentences out. THE ONLY PLACE A FINDING BECOMES ENGLISH.

The XLSX writer, the PDF report and the review screen (roadmap items 13, 14 and 16) all render
text, and all three call this. If a later item writes a second function that turns a finding into a
sentence, that is the bug item 15 exists to prevent: three surfaces, three voices, and a rewrite.

WHAT THIS DOES NOT DO
---------------------
It makes no model call and writes no prose of its own. Every sentence is a variant from the phrase
bank with computed facts put into it. The quotes are item 10's — model-*located*, string-matched
against the course before they were accepted, and inserted here exactly as the course wrote them.
What is never allowed is a model composing the sentence around them.

Nor does it decide anything. The rating, the band, the coverage state and the hours were computed by
:mod:`sightline.rubric.project`; the renderer reads them and says them in the register of the row's
tier (SPEC §08). A Tier C row is never worded with a rating. A row nothing examined is never worded
like a clean one.

THE THREE COVERAGE STATES STAY THREE SENTENCES
----------------------------------------------
``NOT_YET_IMPLEMENTED`` names the capability no check examines yet; ``NO_DETERMINISTIC_COVERAGE``
says the rubric assigns no check to the row; ``SUFFICIENTLY_PRESENT`` says what was examined and
that it found none of the conditions checked. The first two come from shapes the register lint
forbids clean wording in. Collapsing them into one reassuring sentence at the last step before a
person reads the report is exactly how silent under-detection (SPEC §11) would come back.

VERBATIM SPANS
--------------
Every value the course, a detector or the instrument wrote — a quote, a title, a measured value, a
criterion code, a rating label — is inserted as a verbatim span, and its position is recorded on
the :class:`Sentence`. The register lint masks exactly those positions, so a page titled "Grading
Policy" is quoted without being mistaken for Sightline's own vocabulary, and nothing else is ever
excused.
"""

from __future__ import annotations

import string
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ..detect.base import DetectorResult, Finding, Location, ResultState, Tier, registry
from ..detect.runner import DetectionReport
from ..extract.base import Evidence, ExtractorResult
from ..extract.groups import PassageGroup, group_passages
from ..extract.runner import RowExtraction
from ..model import ArtifactKind
from ..rubric.effort import EffortModel
from ..rubric.project import Contribution, Projection, RowResult
from ..rubric.routing import locates
from ..rubric.states import Coverage, Rating
from .bank import PhraseBank, default_bank, placeholders, register_of
from .lint import Register, Violation, default_register

_FORMATTER = string.Formatter()

# ---------------------------------------------------------------------------------------------
# Pieces of text, with the verbatim spans inside them
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Piece:
    """Text plus the positions inside it that are verbatim rather than Sightline's own words."""

    text: str
    spans: tuple[tuple[int, int], ...] = ()

    def __add__(self, other: Piece) -> Piece:
        offset = len(self.text)
        shifted = tuple((start + offset, end + offset) for start, end in other.spans)
        return Piece(self.text + other.text, self.spans + shifted)


def verbatim(text: str) -> Piece:
    """A value somebody other than Sightline wrote: the course, a detector, the instrument."""
    return Piece(text, ((0, len(text)),) if text else ())


def plain(text: str) -> Piece:
    """Sightline's own words. Linted."""
    return Piece(text)


def join(pieces: Sequence[Piece], separator: Piece) -> Piece:
    out = Piece("")
    for index, piece in enumerate(pieces):
        if index:
            out = out + separator
        out = out + piece
    return out


def fill(template: str, values: Mapping[str, Piece | str | int]) -> Piece:
    """Put ``values`` into ``template``, carrying every verbatim span to its final position."""
    out = Piece("")
    for literal, name, _, _ in _FORMATTER.parse(template):
        out = out + plain(literal)
        if name is None:
            continue
        value = values[name]
        out = out + (value if isinstance(value, Piece) else plain(str(value)))
    return out


# ---------------------------------------------------------------------------------------------
# What the renderer hands back
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, kw_only=True, slots=True)
class Sentence:
    """One rendered sentence, and everything a surface needs to lay it out and to check it.

    ``role`` is what the sentence is doing in the row — ``coverage``, ``headline``, ``check``,
    ``stated``, ``finding``, ``reading``, ``evidence``, ``quote``, ``question`` or ``narrative`` —
    so a surface can give Tier A findings and Tier C questions different visual channels (SPEC §02)
    without parsing text. ``register`` is the tier whose register the words are in.
    """

    role: str
    shape: str
    register: str
    text: str
    spans: tuple[tuple[int, int], ...] = ()
    #: The Canvas page or item the sentence is about, item-level (SPEC §08). ``None`` without a
    #: base URL, or for a sentence about the whole row.
    link: str | None = None
    #: False when the link finds the artifact by search rather than by id.
    link_exact: bool = True

    @property
    def verbatim(self) -> tuple[str, ...]:
        return tuple(self.text[start:end] for start, end in self.spans)

    def lint(self, register: Register | None = None, *, where: str = "") -> list[Violation]:
        rules = register or default_register()
        return rules.lint(
            self.text,
            self.register,
            where=where or self.shape,
            shape=self.shape,
            sentence=True,
            spans=self.spans,
        )

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "role": self.role,
            "shape": self.shape,
            "register": self.register,
            "text": self.text,
            "verbatim": list(self.verbatim),
        }
        if self.link is not None:
            payload["link"] = self.link
            payload["link_exact"] = self.link_exact
        return payload


@dataclass(frozen=True, kw_only=True, slots=True)
class RenderedRow:
    """Every sentence for one rubric row, in reading order."""

    code: str
    section: str
    tier: Tier
    rating: Rating
    label: str
    priority: str | None
    sentences: tuple[Sentence, ...]

    def by_role(self, role: str) -> tuple[Sentence, ...]:
        return tuple(sentence for sentence in self.sentences if sentence.role == role)

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "section": self.section,
            "tier": self.tier.value,
            "rating": self.rating.value,
            "label": self.label,
            "priority": self.priority,
            "sentences": [sentence.to_dict() for sentence in self.sentences],
        }


# ---------------------------------------------------------------------------------------------
# The voice: the bank, and the two operations everything else is built from
# ---------------------------------------------------------------------------------------------


class Voice:
    """The bank, wrapped in the operations the renderer needs. Holds no state that changes."""

    def __init__(self, bank: PhraseBank | None = None) -> None:
        self.bank = bank or default_bank()

    def say(
        self,
        shape: str,
        key: str,
        role: str,
        *,
        location: Location | None = None,
        base_url: str | None = None,
        **values: Piece | str | int,
    ) -> Sentence:
        """One sentence: the variant ``key`` selects, filled with ``values``."""
        template = self.bank.variant(shape, key)
        piece = fill(template, values)
        link = None
        exact = True
        if location is not None and base_url:
            link = location.deep_link(base_url)
            exact = location.link_exact
        return Sentence(
            role=role,
            shape=shape,
            register=register_of(shape),
            text=piece.text,
            spans=piece.spans,
            link=link,
            link_exact=exact,
        )

    def fragment(self, name: str, **values: Piece | str | int) -> Piece:
        _, template = self.bank.fmt(name)
        return fill(template, values)

    def label(self, name: str) -> tuple[str, Piece]:
        """A fixed label from the bank — a header, a sheet name — and the register it is read in."""
        register, text = self.bank.label(name)
        return register, plain(text)

    def count(self, n: int, noun: str) -> Piece:
        return plain(f"{n} {self.bank.noun(noun, n)}")

    def kind_count(self, n: int, kind: str) -> Piece:
        return plain(f"{n} {self.bank.kind(kind, n)}")

    def listing(self, pieces: Sequence[Piece]) -> Piece:
        return join(pieces, self.fragment("list_separator"))

    def codes(self, codes: Sequence[str]) -> Piece:
        return self.listing([verbatim(code) for code in codes])

    def place(self, location: Location) -> Piece:
        title = verbatim(location.title)
        # A detector often names the line inside ``within`` already ("h5 at line 5", "line 8");
        # saying it twice reads as two places.
        line = location.line
        if line is not None and location.within and f"line {line}" in location.within:
            line = None
        if location.within and line is not None:
            return self.fragment(
                "place_within_line", title=title, within=verbatim(location.within), line=line
            )
        if location.within:
            return self.fragment("place_within", title=title, within=verbatim(location.within))
        if line is not None:
            return self.fragment("place_line", title=title, line=line)
        return self.fragment("place", title=title)


# ---------------------------------------------------------------------------------------------
# Stable identities — what rotation is keyed on
# ---------------------------------------------------------------------------------------------


def finding_id(finding: Finding) -> str:
    """A finding's identity, from what it *is* — never from where it sits in a list."""
    loc = finding.location
    return "|".join(
        (
            finding.detector,
            finding.code,
            loc.artifact_kind.value,
            loc.artifact_id,
            loc.within or "",
            "" if loc.line is None else str(loc.line),
            finding.observed,
        )
    )


def evidence_id(evidence: Evidence) -> str:
    loc = evidence.location
    return "|".join(
        (
            evidence.extractor,
            loc.artifact_id,
            loc.within or "",
            "" if loc.line is None else str(loc.line),
            evidence.quote,
        )
    )


def _key(code: str, stable: str = "") -> str:
    """The rotation key: the criterion's code, plus the thing described. Nothing positional."""
    return f"{code}\x1f{stable}"


# ---------------------------------------------------------------------------------------------
# One row
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, kw_only=True, slots=True)
class _Context:
    voice: Voice
    effort: EffortModel
    report: DetectionReport | None
    base_url: str | None

    def result(self, detector: str) -> DetectorResult | None:
        return self.report.by_detector(detector) if self.report else None

    def title(self, detector: str) -> str:
        result = self.result(detector)
        if result is not None:
            return result.title
        cls = registry().get(detector)
        return cls.title if cls is not None else detector


def examined_phrase(voice: Voice, contributions: Sequence[Contribution]) -> Piece:
    """What the checks examined, never summed across checks.

    Two checks over the same fifteen pages examined fifteen pages, not thirty, and a headline
    saying thirty is a number a reviewer can falsify in seconds — the wrong way. So one check reads
    "15 artifacts", and several read "15 and 21 artifacts": each count as its check reported it.
    """
    counts = [entry.examined for entry in contributions]
    if len(counts) == 1:
        return voice.count(counts[0], "artifact")
    head = ", ".join(str(n) for n in counts[:-1])
    noun = voice.bank.noun("artifact", 2)
    return plain(f"{head} and {counts[-1]} {noun}")


def _artifacts_with(voice: Voice, findings: Sequence[Finding]) -> Piece:
    return voice.count(len({finding.location.artifact_id for finding in findings}), "artifact")


def render_row(
    row: RowResult,
    *,
    voice: Voice | None = None,
    effort: EffortModel | None = None,
    report: DetectionReport | None = None,
    extraction: RowExtraction | None = None,
    base_url: str | None = None,
) -> RenderedRow:
    """Every sentence for one row.

    ``extraction`` is the row's located evidence, if the extraction layer answered it. A routed row
    without one reads "was not gathered in this run", which is a different fact from "searched and
    located nothing" and is worded differently.
    """
    from ..rubric.effort import default_effort_model

    if row.rating is Rating.SUFFICIENTLY_PRESENT and not _may_read_clean(row):
        # The projection never produces this; a hand-built or deserialised row could. Refused here
        # rather than worded, because the clean sentence is the one wording that must never be
        # reachable from a row nothing examined.
        raise ValueError(
            f"{row.code} reads {row.label} but is Tier {row.tier.value}, "
            f"{row.coverage.value}, with {len(row.contributions)} contribution(s): only a Tier A "
            "row whose checks all examined something and recorded nothing may be worded as clean"
        )
    context = _Context(
        voice=voice or Voice(),
        effort=effort or default_effort_model(),
        report=report,
        base_url=base_url,
    )
    return RenderedRow(
        code=row.code,
        section=row.section,
        tier=row.tier,
        rating=row.rating,
        label=row.label,
        priority=row.priority,
        sentences=tuple(_row_sentences(row, context, extraction)),
    )


def _row_sentences(
    row: RowResult, ctx: _Context, extraction: RowExtraction | None
) -> Iterable[Sentence]:
    voice = ctx.voice
    code = verbatim(row.code)
    label = verbatim(row.label)
    key = _key(row.code)

    if row.tier is Tier.D:
        yield voice.say("D.limit", key, "headline", code=code, label=label)
        return

    # -- the coverage state, stated first when nothing computed the row ------------------------
    if row.coverage is Coverage.NOT_YET_IMPLEMENTED:
        yield voice.say(
            "D.not_yet_implemented", key, "coverage", code=code, tags=voice.codes(row.pending_tags)
        )
    elif row.coverage is Coverage.NO_DETERMINISTIC_COVERAGE:
        if row.bindings:
            yield voice.say(
                "D.unresolved", key, "coverage", code=code, tags=voice.codes(row.bindings)
            )
        else:
            yield voice.say("D.no_deterministic_coverage", key, "coverage", code=code)

    if row.tier is Tier.C:
        # A question and its context. No reading, no label, no band — ever (SPEC §02).
        if row.contributions:
            found = row.findings
            unreadable = sum(entry.undetermined for entry in row.contributions)
            yield voice.say(
                "C.question_checks",
                key,
                "question",
                code=code,
                checks=voice.count(len(row.contributions), "check"),
                examined=examined_phrase(voice, row.contributions),
                found=voice.count(len(found), "observation"),
                unreadable_count=voice.count(unreadable, "item"),
            )
            yield from _check_lines(row, ctx)
            yield from _stated_lines(row, ctx)
            yield from _finding_lines(row, ctx)
            yield from _question_lines(row, ctx)
        yield from _evidence(row, ctx, extraction, tier=Tier.C)
        return

    # -- Tier A and B: what the checks did ----------------------------------------------------
    if row.contributions:
        yield from _headline(row, ctx)
        yield from _check_lines(row, ctx)
        yield from _stated_lines(row, ctx)
        yield from _located_lines(row, ctx)
        yield from _finding_lines(row, ctx)
        yield from _question_lines(row, ctx)
        yield from _reading(row, ctx)
    else:
        yield voice.say("D.held", key, "reading", label=label)

    if row.needs_extraction:
        yield from _evidence(row, ctx, extraction, tier=Tier.B)


def _may_read_clean(row: RowResult) -> bool:
    if locates(row.tier, row.bindings):
        # Items 94 and 104: a locating row reads clean on what it located, once nothing bound
        # beside the locating check recorded an observation or went unexamined.
        return (
            row.coverage is Coverage.DETERMINISTIC
            and bool(row.contributions)
            and all(entry.state is ResultState.EXAMINED for entry in row.contributions)
            and any(entry.located for entry in row.contributions)
            and not row.findings
            and not _unexamined(row)
        )
    return (
        row.tier is Tier.A
        and row.coverage is Coverage.DETERMINISTIC
        and bool(row.contributions)
        and all(entry.clean for entry in row.contributions)
    )


def _unexamined(row: RowResult) -> tuple[str, ...]:
    """Bound tags that contributed nothing: no detector yet, unknown, or absent from the report."""
    return tuple(tag for tag in row.bindings if tag not in row.resolved_tags)


def _headline(row: RowResult, ctx: _Context) -> Iterable[Sentence]:
    voice = ctx.voice
    key = _key(row.code)
    code = verbatim(row.code)
    label = verbatim(row.label)
    checks = voice.count(len(row.contributions), "check")
    examined = examined_phrase(voice, row.contributions)
    findings = row.findings

    not_run = [entry for entry in row.contributions if entry.state is not ResultState.EXAMINED]
    if row.rating is Rating.SUFFICIENTLY_PRESENT and row.tier is Tier.B:
        # Item 94: what was located is the evidence, listed below; the wording is the reviewer's.
        located = row.located
        yield voice.say(
            "B.located",
            key,
            "headline",
            code=code,
            checks=checks,
            examined=examined,
            located=voice.count(len(located), "objective"),
            places=voice.count(len({entry.location.artifact_id for entry in located}), "place"),
        )
        return
    if row.rating is Rating.SUFFICIENTLY_PRESENT:
        yield voice.say("A.clean", key, "headline", code=code, checks=checks, examined=examined)
        return
    if row.rating.is_band:
        shape = "A.findings" if row.tier is Tier.A else "B.findings"
        yield voice.say(
            shape,
            key,
            "headline",
            code=code,
            checks=checks,
            examined=examined,
            found=voice.count(len(findings), "observation"),
            artifacts=_artifacts_with(voice, findings),
        )
        unexamined = _unexamined(row)
        if unexamined and row.tier is Tier.A:
            yield voice.say("A.findings_partial", key, "headline", tags=voice.codes(unexamined))
        return
    # No Response on a Tier A or B row with checks behind it: say which reason.
    if not not_run and any(entry.withheld for entry in row.contributions):
        # Item 94: the locating check found none, and that alone is not an absence.
        yield voice.say(
            "B.not_located",
            key,
            "headline",
            code=code,
            checks=checks,
            examined=examined,
            label=label,
        )
        return
    if not_run:
        yield voice.say(
            "A.not_examined",
            key,
            "headline",
            code=code,
            names=voice.codes([entry.detector for entry in not_run]),
            label=label,
        )
        return
    unreadable = sum(entry.undetermined for entry in row.contributions)
    if unreadable and not findings:
        yield voice.say(
            "A.unreadable",
            key,
            "headline",
            code=code,
            checks=checks,
            examined=examined,
            unreadable=voice.count(unreadable, "unreadable"),
            label=label,
        )
        return
    if row.tier is Tier.A and row.questions and not _unexamined(row):
        yield voice.say(
            "A.text_not_read",
            key,
            "headline",
            code=code,
            checks=checks,
            examined=examined,
            files=voice.count(len(row.questions), "file"),
            label=label,
        )
        return
    if row.tier is Tier.A:
        yield voice.say(
            "A.partial", key, "headline", code=code, tags=voice.codes(_unexamined(row)), label=label
        )
        return
    yield voice.say(
        "B.clean_checks", key, "headline", code=code, checks=checks, examined=examined, label=label
    )


def condensed_check_lines(
    row: RowResult, *, voice: Voice | None = None, report: DetectionReport | None = None
) -> tuple[Sentence, ...]:
    """One line per check behind ``row``, condensed for the review screen (roadmap item 97).

    A check that recorded observations is one line: its count, how many Canvas items hold them,
    and the :data:`~sightline.rubric.condense.TOP_ITEMS` items holding the most, each with its own
    count (:mod:`sightline.rubric.condense`). Any other check reads as its ordinary check line.
    The observations themselves are not listed: the workbook and the PDF's action plan list each.
    """
    from ..rubric.effort import default_effort_model

    context = _Context(
        voice=voice or Voice(), effort=default_effort_model(), report=report, base_url=None
    )
    return tuple(_check_lines(row, context, condensed=True))


def _check_lines(row: RowResult, ctx: _Context, *, condensed: bool = False) -> Iterable[Sentence]:
    from ..rubric.condense import check_count

    voice = ctx.voice
    for entry in row.contributions:
        key = _key(row.code, f"check|{entry.detector}")
        result = ctx.result(entry.detector)
        title = verbatim(ctx.title(entry.detector))
        detector = verbatim(entry.detector)
        if condensed and entry.state is ResultState.EXAMINED and entry.findings:
            count = check_count(entry)
            top = voice.listing(
                [
                    voice.fragment(
                        "condensed_item", title=verbatim(item.location.title), count=item.count
                    )
                    for item in count.top
                ]
            )
            values: dict[str, Piece | str | int] = {
                "title": title,
                "detector": detector,
                "examined": voice.count(entry.examined, "artifact"),
                "found": voice.count(count.observations, "observation"),
                "items": voice.count(count.items, "canvas_item"),
                "top": top,
            }
            if entry.undetermined:
                values["unreadable"] = voice.count(entry.undetermined, "unreadable")
                yield voice.say("A.check_condensed_unreadable", key, "check", **values)
            else:
                yield voice.say("A.check_condensed", key, "check", **values)
            continue
        if result is not None and result.crashed is not None:
            yield voice.say("A.check_crashed", key, "check", title=title, detector=detector)
            continue
        if entry.state is not ResultState.EXAMINED:
            reason = (result.not_examined_because if result else None) or ""
            yield voice.say(
                "A.check_not_examined",
                key,
                "check",
                title=title,
                detector=detector,
                reason=verbatim(reason),
            )
            continue
        subjects = voice.count(result.subjects if result else 0, "item_of_interest")
        values = {
            "title": title,
            "detector": detector,
            "examined": voice.count(entry.examined, "artifact"),
            "subjects": subjects,
            "found": voice.count(len(entry.findings), "observation"),
        }
        if entry.undetermined:
            values["unreadable"] = voice.count(entry.undetermined, "unreadable")
            yield voice.say("A.check_unreadable", key, "check", **values)
        else:
            yield voice.say("A.check", key, "check", **values)


def _stated_lines(row: RowResult, ctx: _Context) -> Iterable[Sentence]:
    """Each fact a check states beside being satisfied (item 109): the place, and the fact.

    Its own role, so no surface lists it as an observation, a fix or a question.
    """
    voice = ctx.voice
    for entry in row.stated:
        yield voice.say(
            "A.stated",
            _key(row.code, f"stated|{finding_id(entry)}"),
            "stated",
            location=entry.location,
            base_url=ctx.base_url,
            place=voice.place(entry.location),
            observed=verbatim(entry.observed),
        )


def _located_lines(row: RowResult, ctx: _Context) -> Iterable[Sentence]:
    """Each thing a locating check found present (item 94), with its place, as written."""
    voice = ctx.voice
    for entry in row.located:
        level = str(entry.context.get("level") or "")
        yield voice.say(
            "B.located_item",
            _key(row.code, f"located|{finding_id(entry)}"),
            "located",
            location=entry.location,
            base_url=ctx.base_url,
            place=voice.place(entry.location),
            level=plain(f"{level} level" if level else "level not named"),
            quote=verbatim(entry.evidence or ""),
        )


def _finding_lines(row: RowResult, ctx: _Context) -> Iterable[Sentence]:
    voice = ctx.voice
    for finding in row.findings:
        key = _key(row.code, finding_id(finding))
        values: dict[str, Piece | str | int] = {
            "place": voice.place(finding.location),
            "observed": verbatim(finding.observed),
        }
        shape = "A.finding"
        if finding.evidence:
            values["evidence"] = verbatim(finding.evidence)
            shape = "A.finding_source"
        yield voice.say(
            shape, key, "finding", location=finding.location, base_url=ctx.base_url, **values
        )


#: The shape of a question a check asks about one file (item 106), so a surface can tell it from a
#: Tier C row's own question.
CHECK_QUESTION_SHAPE = "C.question_file_text"


def _question_lines(row: RowResult, ctx: _Context) -> Iterable[Sentence]:
    """Each thing a check asks the reviewer (item 106): the file, and why its text was not read.

    Register C on a row of any tier, so a surface never sets it among the computed observations.
    """
    voice = ctx.voice
    for entry in row.questions:
        yield voice.say(
            CHECK_QUESTION_SHAPE,
            _key(row.code, finding_id(entry)),
            "question",
            location=entry.location,
            base_url=ctx.base_url,
            place=voice.place(entry.location),
            reason=verbatim(entry.observed),
        )


def _reading(row: RowResult, ctx: _Context) -> Iterable[Sentence]:
    voice = ctx.voice
    key = _key(row.code, "reading")
    label = verbatim(row.label)
    if row.rating is Rating.SUFFICIENTLY_PRESENT:
        yield voice.say("A.reading_clean", key, "reading", label=label)
    elif row.rating.is_band and row.hours is not None:
        shape = "A.reading_calibrated" if ctx.effort.calibrated else "A.reading_placeholder"
        yield voice.say(shape, key, "reading", label=label, hours=plain(f"{row.hours:g} h"))


def _evidence(
    row: RowResult,
    ctx: _Context,
    extraction: RowExtraction | None,
    *,
    tier: Tier,
) -> Iterable[Sentence]:
    """Located evidence for a routed row, in the register of Tier B, or of Tier C for a question."""
    voice = ctx.voice
    key = _key(row.code, "evidence")
    code = verbatim(row.code)
    head = "C.question" if tier is Tier.C else "B.quotes"
    role = "question" if tier is Tier.C else "evidence"

    if extraction is None:
        yield voice.say(f"{head}_not_run", key, role, code=code)
        return
    result: ExtractorResult = extraction.result
    if result.crashed is not None:
        # Before the not-examined branch, whose sentence says the *course* held nothing: a crashed
        # search says nothing about the course at all (item 56).
        yield voice.say(f"{head}_crashed", key, role, code=code)
        return
    if result.state is ResultState.NOT_EXAMINED:
        if result.scope:
            # Item 100: the row's scope held nothing. Named, part by part, and never worded as
            # the course holding nothing: what lies outside the scope was not searched.
            yield voice.say(
                f"{head}_nothing_in_scope", key, role, code=code, scope=scope_parts(voice, result)
            )
            yield from _not_asked(row, voice, result)
            return
        yield voice.say(f"{head}_nothing_examined", key, role, code=code)
        # A file the filter held back is named here too (item 95): "nothing of the kinds
        # searched" must not hide a file that was not searched.
        yield from _not_asked(row, voice, result)
        return
    examined = examined_piece(voice, result)
    if result.passages == 0:
        yield voice.say(f"{head}_no_text", key, role, code=code, examined=examined)
        yield from _not_asked(row, voice, result)
        return
    passages = voice.count(result.passages, "passage")
    unread = result.passages - result.answered

    if not result.evidence:
        if unread:
            yield voice.say(
                f"{head}_none_incomplete",
                key,
                role,
                code=code,
                unread=unread,
                passages=passages,
                examined=examined,
            )
        else:
            yield voice.say(
                f"{head}_none", key, role, code=code, passages=passages, examined=examined
            )
        yield from _shared(row, voice, result)
        yield from _stopped(row, voice, result)
        yield from _not_asked(row, voice, result)
        return

    quotes = voice.count(len(result.evidence), "quote")
    if tier is Tier.C:
        yield voice.say(
            "C.question",
            key,
            role,
            code=code,
            quotes=quotes,
            artifacts=voice.count(
                len({item.location.artifact_id for item in result.evidence}), "artifact"
            ),
            distribution=_distribution(voice, result.evidence),
        )
    else:
        yield voice.say(
            "B.quotes", key, role, code=code, passages=passages, examined=examined, quotes=quotes
        )
    if unread:
        shape = "C.question_incomplete" if tier is Tier.C else "B.quotes_incomplete"
        yield voice.say(shape, _key(row.code, "incomplete"), role, unread=unread, passages=passages)
    yield from _shared(row, voice, result)
    yield from _stopped(row, voice, result)
    yield from _not_asked(row, voice, result)
    for item in result.evidence:
        yield voice.say(
            "B.quote",
            _key(row.code, evidence_id(item)),
            "quote",
            location=item.location,
            base_url=ctx.base_url,
            place=voice.place(item.location),
            quote=verbatim(item.quote),
        )


def _shared(row: RowResult, voice: Voice, result: ExtractorResult) -> Iterable[Sentence]:
    """How many passages were asked once for the same text (item 81), and for a text reading the
    same with numbers and titles aside (item 102). Nothing when none were.

    Role ``evidence`` and register B in a Tier C row too, as its quotes are: it says how the
    passages were read, so it is never counted as a question nor listed as an action line.
    """
    if result.shared:
        yield voice.say(
            "B.quotes_shared",
            _key(row.code, "shared"),
            "evidence",
            reusing=result.shared,
            holding=voice.count(result.shared + result.shared_texts, "passage"),
        )
    if result.templated:
        yield voice.say(
            "B.quotes_shared_template",
            _key(row.code, "shared_template"),
            "evidence",
            reusing=result.templated,
            holding=voice.count(result.templated + result.templated_texts, "passage"),
        )


def _stopped(row: RowResult, voice: Voice, result: ExtractorResult) -> Iterable[Sentence]:
    """How many passages a row with a stop did not ask (item 101). Nothing when it asked all.

    Role ``evidence`` and register B, as :func:`_shared`: it says how much of the course was read,
    so it is never counted as a question nor listed as an action line. It never says what the
    passages not asked hold.
    """
    stopped = result.stopped
    if stopped is None:
        return
    places = voice.count(stopped.places, "place")
    not_asked = voice.count(stopped.not_asked, "passage")
    if stopped.per_module:
        yield voice.say(
            "B.quotes_stopped_per_module",
            _key(row.code, "stopped"),
            "evidence",
            places=places,
            modules=voice.count(stopped.modules, "module"),
            not_asked=not_asked,
        )
        return
    yield voice.say(
        "B.quotes_stopped",
        _key(row.code, "stopped"),
        "evidence",
        places=places,
        not_asked=not_asked,
    )


#: The noun each part of a routed row's scope is counted with (item 100) that is not a kind.
_SCOPE_NOUNS: Mapping[str, str] = {
    "document": "document_file",
    "course_home": "course_home",
    "first_module": "first_module_item",
    "module_overview": "module_overview_item",
}


def scope_parts(voice: Voice, result: ExtractorResult) -> Piece:
    """Each part of a scoped row's scope with what it held: ``1 syllabus, 3 Word or PDF files``."""
    pieces = []
    for part, count in result.scope:
        noun = _SCOPE_NOUNS.get(part)
        pieces.append(voice.count(count, noun) if noun else voice.kind_count(count, part))
    return voice.listing(pieces)


def examined_piece(voice: Voice, result: ExtractorResult) -> Piece:
    """What a row's search examined: a count, and for a scoped row the scope it searched (item 100).

    Put where ``{examined}`` goes, so every statement of what a scoped row searched, and every one
    that it found nothing, names the scope. An unscoped row's piece is the count alone, as before.
    """
    examined = voice.count(result.examined, "artifact")
    if not result.scope:
        return examined
    return voice.fragment("scope_examined", examined=examined, parts=scope_parts(voice, result))


def _not_asked(row: RowResult, voice: Voice, result: ExtractorResult) -> Iterable[Sentence]:
    """The Word and PDF files the row's keyword filter did not send (item 95). Nothing when none.

    One sentence naming every file, so a reviewer can see what the search did not read and open
    any of them. Role ``evidence``, register B, as :func:`_shared`: it states how the course was
    read and proposes nothing, and it never says what a file holds.
    """
    if not result.not_asked:
        return
    yield voice.say(
        "B.files_not_asked",
        _key(row.code, "not_asked"),
        "evidence",
        files=voice.count(len(result.not_asked), "file"),
        names=voice.listing([verbatim(item.location.title) for item in result.not_asked]),
    )


def _distribution(voice: Voice, evidence: Sequence[Evidence]) -> Piece:
    """How the located quotes spread across kinds of artifact, in a fixed kind order."""
    quotes: dict[str, int] = {}
    artifacts: dict[str, set[str]] = {}
    for item in evidence:
        kind = item.location.artifact_kind.value
        quotes[kind] = quotes.get(kind, 0) + 1
        artifacts.setdefault(kind, set()).add(item.location.artifact_id)
    order = [member.value for member in ArtifactKind]
    parts = [
        voice.fragment(
            "kind_count",
            quotes=voice.count(quotes[kind], "quote"),
            artifacts=voice.kind_count(len(artifacts[kind]), kind),
        )
        for kind in order
        if kind in quotes
    ]
    return voice.listing(parts)


# ---------------------------------------------------------------------------------------------
# Passage groups (roadmap item 73)
# ---------------------------------------------------------------------------------------------

#: The register every piece of a criterion's passage groups is read in: located evidence.
PASSAGE_REGISTER = "B"


@dataclass(frozen=True, slots=True)
class RenderedPlace:
    """One place a passage group is in: its words, and its Canvas link."""

    piece: Piece
    link: str | None
    #: False when the link finds the artifact by search rather than by id.
    link_exact: bool = True


@dataclass(frozen=True, slots=True)
class RenderedGroup:
    """One passage group in the bank's words: the verbatim text, how many places, and each place."""

    group: PassageGroup
    #: ``“…” appears in 12 places``, with how the members differ where they do.
    head: Piece
    places: tuple[RenderedPlace, ...]

    def line(self, voice: Voice) -> Piece:
        """The group and every place it is in, on one line: the workbook's form."""
        return voice.fragment(
            "passage_line", group=self.head, places=voice.listing([p.piece for p in self.places])
        )


@dataclass(frozen=True, slots=True)
class RenderedPassages:
    """A criterion's verified quotes as passage groups, every one of them, in group order."""

    #: ``31 distinct passages in 42 places across 14 Canvas items``: this criterion's, never summed.
    count: Piece
    groups: tuple[RenderedGroup, ...]
    #: How many verified quotes were grouped; every one is a member of exactly one group.
    quotes: int

    def more(self, voice: Voice, shown: int, *, workbook: str) -> Piece | None:
        """The line naming the groups after the first ``shown``, and where they are all listed.

        ``None`` when every group is shown: a criterion with that many groups or fewer prints no
        pointer line.
        """
        rest = self.groups[shown:]
        if not rest:
            return None
        places = {place for entry in rest for place in entry.group.places}
        return voice.fragment(
            "passage_more",
            passages=voice.count(len(rest), "further_passage"),
            places=voice.count(len(places), "place"),
            workbook=verbatim(workbook),
        )


_ASIDE = {
    (True, False): "passage_aside_numbers",
    (False, True): "passage_aside_form",
    (True, True): "passage_aside_both",
}


def render_passages(
    evidence: Sequence[Evidence], *, voice: Voice | None = None, base_url: str | None = None
) -> RenderedPassages | None:
    """One criterion's verified quotes, grouped by :func:`sightline.extract.groups.group_passages`
    and put in the bank's words. ``None`` when there is no quote to group.

    The one place a passage group becomes English, for the PDF, the workbook and the review screen
    alike. Each group's text is the verbatim quote at its first place; each place keeps its own
    Canvas link and says when that link finds its item by search.
    """
    if not evidence:
        return None
    voice = voice or Voice()
    groups = group_passages(evidence)
    rendered = []
    for group in groups:
        quote = verbatim(group.shown.quote)
        places = voice.count(len(group.places), "place")
        aside = _ASIDE.get((group.numbers_differ, group.form_differs))
        if aside is None:
            head = voice.fragment("passage_group", quote=quote, places=places)
        else:
            head = voice.fragment(
                "passage_group_aside", quote=quote, places=places, aside=voice.fragment(aside)
            )
        rendered.append(
            RenderedGroup(
                group=group,
                head=head,
                places=tuple(
                    RenderedPlace(
                        piece=voice.place(location),
                        link=location.deep_link(base_url) if base_url else None,
                        link_exact=location.link_exact,
                    )
                    for location in group.places
                ),
            )
        )
    locations = {item.location for item in evidence}
    count = voice.fragment(
        "passage_count",
        passages=voice.count(len(groups), "distinct_passage"),
        places=voice.count(len(locations), "place"),
        items=voice.count(len({place.artifact_id for place in locations}), "canvas_item"),
    )
    return RenderedPassages(count=count, groups=tuple(rendered), quotes=len(evidence))


# ---------------------------------------------------------------------------------------------
# A whole review
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, kw_only=True, slots=True)
class RenderedReview:
    """Every row of one projection, and the closing narrative, as sentences."""

    pack_id: str
    pack_name: str
    pack_version: str
    rows: tuple[RenderedRow, ...]
    narrative: Any  # sightline.voice.narrative.Narrative; typed loosely to avoid an import cycle

    def row(self, code: str) -> RenderedRow | None:
        for row in self.rows:
            if row.code == code:
                return row
        return None

    def sentences(self) -> tuple[Sentence, ...]:
        rows = tuple(sentence for row in self.rows for sentence in row.sentences)
        return rows + tuple(self.narrative.sentences())

    def to_dict(self) -> dict[str, Any]:
        return {
            "pack_id": self.pack_id,
            "pack_name": self.pack_name,
            "pack_version": self.pack_version,
            "rows": [row.to_dict() for row in self.rows],
            "narrative": self.narrative.to_dict(),
        }


def render_review(
    projection: Projection,
    *,
    report: DetectionReport | None = None,
    extractions: Sequence[RowExtraction] | Mapping[str, RowExtraction] | None = None,
    base_url: str | None = None,
    course_id: str | None = None,
    voice: Voice | None = None,
) -> RenderedReview:
    """Render every row of ``projection``, then the closing narrative.

    ``extractions`` is ``None`` when the extraction layer did not run; every routed row then says
    its evidence was not gathered, and the narrative's fourth slot counts them. A row's sentences
    depend on that row and nothing else, so rendering a subset of rows reproduces the shared rows
    byte for byte.
    """
    from .narrative import build_narrative

    voice = voice or Voice()
    by_code: Mapping[str, RowExtraction]
    if extractions is None:
        by_code = {}
    elif isinstance(extractions, Mapping):
        by_code = extractions
    else:
        by_code = {entry.criterion: entry for entry in extractions}
    rows = tuple(
        render_row(
            row,
            voice=voice,
            effort=projection.effort,
            report=report,
            extraction=by_code.get(row.code),
            base_url=base_url,
        )
        for row in projection.rows
    )
    narrative = build_narrative(
        projection, report=report, extractions=by_code, voice=voice, course_id=course_id
    )
    return RenderedReview(
        pack_id=projection.pack_id,
        pack_name=projection.pack_name,
        pack_version=projection.pack_version,
        rows=rows,
        narrative=narrative,
    )


__all__ = [
    "CHECK_QUESTION_SHAPE",
    "PASSAGE_REGISTER",
    "Piece",
    "RenderedGroup",
    "RenderedPassages",
    "RenderedPlace",
    "RenderedReview",
    "RenderedRow",
    "Sentence",
    "Voice",
    "condensed_check_lines",
    "evidence_id",
    "examined_phrase",
    "fill",
    "join",
    "finding_id",
    "placeholders",
    "plain",
    "render_passages",
    "render_review",
    "render_row",
    "verbatim",
]
