"""A row's checklist, rendered: each check's evidence under the row (roadmap item 86).

A pack row may carry a ``checklist`` (:class:`sightline.rubric.pack.Check`): a short list of
observable facts, each in plain words and each citing the words of its row it comes from. This
module turns one row's checklist into what the review screen and the workbook show under the row.
It is the voice layer's, like :mod:`sightline.voice.render`: every sentence is a phrase-bank
variant with computed facts and verbatim spans put into it, and nothing here writes English of its
own.

WHAT A CHECK SHOWS
------------------
*A computed check* names a capability tag. It shows what each detector behind that tag did in this
review — examined so much and recorded so many observations, each with its place — in the same
sentences a bound check gets (``A.check``, ``A.finding``). A tag no detector in the run answered
says which of three things is true: the build has a detector for it that did not run, the build has
none yet, or the build does not know the tag. None of the three is worded like a clean result.

*A question check* carries a narrow question the row pass asked of every passage beside the
criterion (:mod:`sightline.extract.runner`). It shows the row's verified quotes the model named as
answering it, each with its place. A row pass that did not ask it — a review made before the row had
a checklist, a row the routing contract withholds — says *not asked*, never *nothing quoted*.

WHAT A CHECK NEVER DOES
-----------------------
**Nothing here proposes a rating, and nothing changes a tier.** A checklist is structured evidence
(decided 2026-12-16). No sentence says a check is met, passed or failed, no count of checks met is
made, and a check's tag is not a binding: :mod:`sightline.rubric.project` never reads it, so it adds
no effort and moves no band. Whether a row's rating may follow from its checks is decided later, per
row, against the gold set (item 88), as item 66 does for one row.

THE CHECK'S OWN WORDING IS LINTED
---------------------------------
The check's fact and its question are pack data written in plain words, so they are Sightline's
voice rather than the instrument's: they are rendered as plain text (not verbatim spans) in the
register of their kind — A for a computed check, B for a question — and the register lint reads
them on every surface. :func:`checklist_violations` lints a whole pack's wording without a course.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from ..detect.base import DetectorResult, ResultState
from ..detect.runner import DetectionReport
from ..extract.base import Evidence
from ..extract.runner import RowExtraction
from ..rubric.pack import Check, Criterion, RubricPack
from .lint import Register, Violation, default_register
from .render import (
    Piece,
    Sentence,
    Voice,
    _key,
    evidence_id,
    finding_id,
    plain,
    scope_parts,
    verbatim,
)

#: The register a check's own wording is read in, by kind.
COMPUTED_REGISTER = "A"
QUESTION_REGISTER = "B"


@dataclass(frozen=True, kw_only=True, slots=True)
class RenderedCheck:
    """One check of a row's checklist, and its evidence in this review."""

    #: The row's code, and the check's id within it: shown together as ``3.b``.
    code: str
    id: str
    #: ``computed`` or ``question``.
    kind: str
    #: The register the check's own wording is read in (:data:`COMPUTED_REGISTER` or
    #: :data:`QUESTION_REGISTER`).
    register: str
    #: The observable fact, in the pack's plain words. Linted.
    check: Piece
    #: The row's own words the check comes from, verbatim.
    cites: Piece
    #: The capability tag of a computed check, verbatim; the question of a question check, linted.
    source: Piece
    #: The evidence, in reading order: what examined it, then each observation or quote.
    sentences: tuple[Sentence, ...]

    @property
    def label(self) -> str:
        return f"{self.code}.{self.id}"

    def texts(self) -> Iterable[tuple[str, str, Piece]]:
        """The check's own pieces as ``(name, register, piece)``, for a surface's lint."""
        yield "check", self.register, self.check
        yield "cites", self.register, self.cites
        yield "source", self.register, self.source


def render_checklist(
    criterion: Criterion,
    *,
    report: DetectionReport | None,
    extraction: RowExtraction | None,
    voice: Voice | None = None,
    base_url: str | None = None,
) -> tuple[RenderedCheck, ...]:
    """Every check of ``criterion``'s checklist with its evidence. Empty for a row without one."""
    if not criterion.checklist:
        return ()
    voice = voice or Voice()
    return tuple(
        _render(criterion.code, check, report, extraction, voice, base_url)
        for check in criterion.checklist
    )


def render_checklists(
    pack: RubricPack,
    *,
    report: DetectionReport | None,
    extractions: Mapping[str, RowExtraction] | None,
    voice: Voice | None = None,
    base_url: str | None = None,
) -> dict[str, tuple[RenderedCheck, ...]]:
    """Every rendered row's checklist, by row code. Rows without one are absent."""
    voice = voice or Voice()
    found = extractions or {}
    out: dict[str, tuple[RenderedCheck, ...]] = {}
    for criterion in pack.rendered_criteria():
        if criterion.checklist:
            out[criterion.code] = render_checklist(
                criterion,
                report=report,
                extraction=found.get(criterion.code),
                voice=voice,
                base_url=base_url,
            )
    return out


def _render(
    code: str,
    check: Check,
    report: DetectionReport | None,
    extraction: RowExtraction | None,
    voice: Voice,
    base_url: str | None,
) -> RenderedCheck:
    if check.tag is not None:
        return RenderedCheck(
            code=code,
            id=check.id,
            kind="computed",
            register=COMPUTED_REGISTER,
            check=plain(check.check),
            cites=voice.fragment("checklist_cites", cites=verbatim(check.cites)),
            source=voice.fragment("checklist_tag", tag=verbatim(check.tag)),
            sentences=tuple(_computed(code, check, check.tag, report, voice, base_url)),
        )
    return RenderedCheck(
        code=code,
        id=check.id,
        kind="question",
        register=QUESTION_REGISTER,
        check=plain(check.check),
        cites=voice.fragment("checklist_cites", cites=verbatim(check.cites)),
        source=voice.fragment("checklist_question", question=plain(str(check.question))),
        sentences=tuple(_question(code, check, extraction, voice, base_url)),
    )


def _computed(
    code: str,
    check: Check,
    tag: str,
    report: DetectionReport | None,
    voice: Voice,
    base_url: str | None,
) -> Iterable[Sentence]:
    """What the detectors behind ``tag`` did in this review, one line each, then their findings."""
    key = _key(code, f"checklist|{check.id}")
    results: Sequence[DetectorResult] = (
        [result for result in report.results if result.capability_tag == tag] if report else []
    )
    if not results:
        yield _unanswered(tag, key, voice)
        return
    for result in results:
        line = _key(code, f"checklist|{check.id}|{result.detector}")
        title = verbatim(result.title)
        detector = verbatim(result.detector)
        if result.crashed is not None:
            yield voice.say("A.check_crashed", line, "check", title=title, detector=detector)
            continue
        if result.state is not ResultState.EXAMINED:
            yield voice.say(
                "A.check_not_examined",
                line,
                "check",
                title=title,
                detector=detector,
                reason=verbatim(result.not_examined_because or ""),
            )
            continue
        values: dict[str, Piece | str | int] = {
            "title": title,
            "detector": detector,
            "examined": voice.count(result.examined, "artifact"),
            "subjects": voice.count(result.subjects, "item_of_interest"),
            "found": voice.count(len(result.findings), "observation"),
        }
        if result.undetermined:
            values["unreadable"] = voice.count(len(result.undetermined), "unreadable")
            yield voice.say("A.check_unreadable", line, "check", **values)
        else:
            yield voice.say("A.check", line, "check", **values)
        for finding in result.findings:
            observed: dict[str, Piece | str | int] = {
                "place": voice.place(finding.location),
                "observed": verbatim(finding.observed),
            }
            shape = "A.finding"
            if finding.evidence:
                observed["evidence"] = verbatim(finding.evidence)
                shape = "A.finding_source"
            yield voice.say(
                shape,
                _key(code, f"checklist|{check.id}|{finding_id(finding)}"),
                "finding",
                location=finding.location,
                base_url=base_url,
                **observed,
            )


def _unanswered(tag: str, key: str, voice: Voice) -> Sentence:
    """No detector answered ``tag`` in this review. Three different facts, never a clean one."""
    from ..capabilities import known
    from ..rubric.project import TagIndex

    if TagIndex.build().implements(tag):
        shape = "D.checklist_not_run"
    elif known(tag):
        shape = "D.checklist_no_detector"
    else:
        shape = "D.checklist_unknown_tag"
    return voice.say(shape, key, "check", tag=verbatim(tag))


def _question(
    code: str,
    check: Check,
    extraction: RowExtraction | None,
    voice: Voice,
    base_url: str | None,
) -> Iterable[Sentence]:
    """The verified quotes the row pass attributed to this question, or why there are none."""
    key = _key(code, f"checklist|{check.id}")
    if extraction is None or check.id not in extraction.checks_asked:
        yield voice.say("B.checklist_not_asked", key, "evidence")
        return
    result = extraction.result
    if (
        result.crashed is not None
        or result.state is not ResultState.EXAMINED
        or not result.passages
    ):
        # The row's own sentences say what happened to its search; here, only that nothing
        # was read.
        yield voice.say("B.checklist_not_read", key, "evidence")
        return
    passages = voice.count(result.passages, "passage")
    unread = result.passages - result.answered
    quotes: list[Evidence] = [item for item in result.evidence if check.id in item.checks]
    if not quotes:
        # A scoped row (item 100) names the scope its passages came from: none quoted there is
        # not none in the course.
        scoped: dict[str, Piece | str | int] = (
            {"scope": scope_parts(voice, result)} if result.scope else {}
        )
        suffix = "_scoped" if result.scope else ""
        if unread:
            yield voice.say(
                f"B.checklist_none_incomplete{suffix}",
                key,
                "evidence",
                unread=unread,
                passages=passages,
                **scoped,
            )
        else:
            yield voice.say(
                f"B.checklist_none{suffix}", key, "evidence", passages=passages, **scoped
            )
        return
    yield voice.say(
        "B.checklist_quotes",
        key,
        "evidence",
        quotes=voice.count(len(quotes), "quote"),
        passages=passages,
    )
    if unread:
        yield voice.say(
            "B.quotes_incomplete",
            _key(code, f"checklist|{check.id}|incomplete"),
            "evidence",
            unread=unread,
            passages=passages,
        )
    for item in quotes:
        yield voice.say(
            "B.quote",
            _key(code, f"checklist|{check.id}|{evidence_id(item)}"),
            "quote",
            location=item.location,
            base_url=base_url,
            place=voice.place(item.location),
            quote=verbatim(item.quote),
        )


def checklist_violations(
    pack: RubricPack, register: Register | None = None, *, voice: Voice | None = None
) -> list[Violation]:
    """The register lint over every check's own wording in ``pack``, with no course needed.

    A computed check's fact is read in register A, a question check's fact and question in B. The
    cited words are the instrument's and are not read.
    """
    rules = register or default_register()
    found: list[Violation] = []
    for criterion in pack.criteria:
        for check in criterion.checklist:
            where = f"{pack.id} {criterion.code}.{check.id}"
            tier = COMPUTED_REGISTER if check.computed else QUESTION_REGISTER
            found.extend(rules.lint(check.check, tier, where=f"{where} check"))
            if check.question is not None:
                found.extend(rules.lint(check.question, tier, where=f"{where} question"))
    return found


__all__ = [
    "COMPUTED_REGISTER",
    "QUESTION_REGISTER",
    "RenderedCheck",
    "checklist_violations",
    "render_checklist",
    "render_checklists",
]
