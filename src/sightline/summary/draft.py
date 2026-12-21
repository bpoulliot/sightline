"""Drafting each criterion's summary at run time: one model call per criterion, then the check.

Roadmap item 97. After the row pass, each criterion with something located or counted gets **one
model call**: the system prompt below, and its :class:`~.digest.EvidenceDigest` as the user turn
(:func:`user_turn`, which states the id rule again after the evidence).
The answer is parsed (:func:`~.check.parse_draft`) and checked (:func:`~.check.check_draft`); a
draft that passes is kept as ``drafted``, one that fails as ``refused`` with every reason. Either
way the review file records what the model said. A criterion with nothing to summarise is recorded
as ``not_drafted`` and costs no call.

**Kept answers apply** (roadmap item 80). Each call goes through the client's answer store, so a
course resumed after a restart asks only for the summaries it had not been answered for; a kept
answer runs through the parse and the check exactly as a fresh one does. An answer is kept once it
parses, refused or not: the check is code, and the same answer is refused the same way next time.

**Failures are per criterion, except the ones that are not**, exactly as in the row pass
(:mod:`sightline.extract.runner`): an answer that does not parse, or that the host returned in an
unexpected shape, is recorded against its criterion as ``failed`` and the stage goes on; a host that
cannot be reached, a model that is not installed, a read timeout or a 5xx that outlasted item 83's
retries ends the stage, and the batch, because every later call would fail the same way.

**The thinking pin is the row pass's** (:func:`sightline.extract.runner.thinking_for`): on where
the model has the capability, because with it off a thinking model's reasoning arrives inside the
content this parses.
"""

from __future__ import annotations

import enum
import time
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from ..detect.runner import DetectionReport
from ..extract.runner import FATAL, RowExtraction, thinking_for
from ..extract.schema import SchemaViolation
from ..llm.answers import ModelAnswers
from ..llm.client import ModelCard, OllamaClient, RetryNotice
from ..llm.errors import ModelResponseError
from ..logging import get_logger
from ..rubric.project import RowResult
from ..voice.lint import Register
from .check import (
    MAX_SENTENCES,
    MIN_SENTENCES,
    SUMMARY_SCHEMA,
    DraftSentence,
    RefusalNote,
    check_draft,
    parse_draft,
)
from .digest import PLACE, EvidenceDigest, build_digest

log = get_logger("sightline.summary")

#: The operation name every summary call is logged under.
OPERATION = "summary.draft"

#: What the model is asked to do. The evidence follows as the user turn, and :func:`user_turn`
#: repeats the id rule after it. Plain instructions, the rules the check enforces stated first so a
#: draft that follows them passes.
#:
#: **Names in the words, ids in "sources"** (roadmap item 105, decided 2026-12-21, operator). The
#: model wrote the digest's ids into its sentences three refusals in four on real courses while the
#: rule against it stood in a paragraph of its own; the digest now names every place by its title
#: and keeps the ids apart, and the rule stands beside the JSON example, whose sentence names a
#: page by its title.
SYSTEM_PROMPT = f"""\
You draft a short summary of the evidence located for one criterion of a course review rubric. An \
instructional designer reads it and checks every claim against the course, so it must be exact.

Use only the evidence given. It is everything that was located or counted for this criterion.

Write {MIN_SENTENCES} to {MAX_SENTENCES} plain sentences. Each sentence states what was located \
or counted, and where. Name a Canvas item by its title, exactly as the evidence names it, and a \
computed check by what it counts. Every sentence also lists, in "sources", the ids of the \
evidence it comes from: P ids for Canvas items, C ids for computed checks. Every sentence needs \
at least one id.

State counts exactly as they are given, in digits. Name a Canvas item only if it is listed under \
Places. To quote the course, copy its words exactly from a quoted passage and put them in double \
quotation marks; never shorten a quote with an ellipsis.

Do not rate, grade or judge the course or the criterion, and do not say whether the criterion is \
met. Do not praise or criticise anything, do not recommend changes, and do not say how sure you \
are. Do not mention anything that is not in the evidence.

Answer with JSON only, in this shape. The sentence names the page by its title; the page's id \
goes in "sources" and never in "text", because the reader sees only the text:
{{"sentences": [{{"text": "The Course Schedule page lists the readings for each week.", \
"sources": ["P1"]}}]}}
"""

#: The id rule again, after the evidence, with the digest's own first title and id in it. A
#: digest with no place names its first check instead.
AFTER_EVIDENCE = (
    'In "text", write each place by its title (for example {title}), never by its id ({id}). '
    'Ids such as {id} go only in "sources".'
)


def user_turn(digest: EvidenceDigest) -> str:
    """The evidence as the model reads it, then the id rule, named with the digest's own source."""
    first = next((s for s in digest.sources if s.kind == PLACE), None) or next(
        iter(digest.sources), None
    )
    if first is None:
        return digest.prompt()
    rule = AFTER_EVIDENCE.format(title=first.title or "its title", id=first.id)
    return f"{digest.prompt()}\n{rule}\n"


class SummaryState(enum.StrEnum):
    """What became of one criterion's summary. The value is what the review file records."""

    #: Drafted, and the check passed: shown, labelled as the model's draft.
    DRAFTED = "drafted"
    #: Drafted, and the check refused it: never shown; the row says why.
    REFUSED = "refused"
    #: The answer could not be read as a summary (a schema violation, an unexpected shape).
    FAILED = "failed"
    #: Nothing located or counted to summarise: no call was made.
    NOT_DRAFTED = "not_drafted"


@dataclass(frozen=True, slots=True)
class SummaryCall:
    """The one call behind a summary: who answered, how long it took, and whether it was kept."""

    model: str
    latency_ms: float | None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    reused: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "latency_ms": self.latency_ms,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "reused": self.reused,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> SummaryCall:
        latency = payload.get("latency_ms")
        return cls(
            model=str(payload.get("model") or ""),
            latency_ms=float(latency) if latency is not None else None,
            prompt_tokens=_int(payload.get("prompt_tokens")),
            completion_tokens=_int(payload.get("completion_tokens")),
            reused=bool(payload.get("reused", False)),
        )


@dataclass(frozen=True, slots=True)
class CriterionSummary:
    """One criterion's summary as the run recorded it, in the review file under ``summaries``."""

    criterion: str
    state: SummaryState
    #: What the model answered, parsed. Kept for a refused draft too, and never rendered then.
    sentences: tuple[DraftSentence, ...] = ()
    refusals: tuple[RefusalNote, ...] = ()
    #: :meth:`EvidenceDigest.fingerprint` of the evidence it was drafted from.
    fingerprint: str | None = None
    call: SummaryCall | None = None
    #: Why an answer could not be read, in the parser's words. Never course text.
    detail: str | None = None

    @property
    def shown(self) -> bool:
        return self.state is SummaryState.DRAFTED

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"criterion": self.criterion, "state": self.state.value}
        if self.sentences:
            payload["sentences"] = [sentence.to_dict() for sentence in self.sentences]
        if self.refusals:
            payload["refusals"] = [note.to_dict() for note in self.refusals]
        if self.fingerprint is not None:
            payload["fingerprint"] = self.fingerprint
        if self.call is not None:
            payload["call"] = self.call.to_dict()
        if self.detail is not None:
            payload["detail"] = self.detail
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> CriterionSummary:
        call = payload.get("call")
        return cls(
            criterion=str(payload["criterion"]),
            state=SummaryState(payload["state"]),
            sentences=tuple(DraftSentence.from_dict(item) for item in payload.get("sentences", ())),
            refusals=tuple(RefusalNote.from_dict(item) for item in payload.get("refusals", ())),
            fingerprint=_str(payload.get("fingerprint")),
            call=SummaryCall.from_dict(call) if isinstance(call, Mapping) else None,
            detail=_str(payload.get("detail")),
        )


def summaries_of(payload: Any) -> dict[str, CriterionSummary]:
    """A review file's ``summaries``, keyed on the criterion. Empty for a file made before them."""
    if not isinstance(payload, list):
        return {}
    out = {}
    for entry in payload:
        summary = CriterionSummary.from_dict(entry)
        out[summary.criterion] = summary
    return out


class SummaryObserver(Protocol):
    """Told where the stage is, as it goes (the run page's step). Never asked anything."""

    def row_started(self, index: int) -> None: ...

    def call_made(self, latency_ms: float) -> None: ...

    def call_reused(self) -> None: ...

    def retry(self, notice: RetryNotice) -> None: ...

    def finished(self, state: SummaryState) -> None: ...


def _tell(observer: SummaryObserver | None, method: str, *value: Any) -> None:
    if observer is None:
        return
    try:
        getattr(observer, method)(*value)
    except Exception as exc:  # noqa: BLE001 - progress is advisory
        log.warning("progress_not_recorded", step=method, error_type=type(exc).__name__)


def rating_words(scale: Any) -> tuple[str, ...]:
    """The instrument's words for every rating, from its scale. A summary may name none of them."""
    if scale is None:
        return ()
    words = [scale.sufficiently_present, scale.no_response, scale.not_applicable]
    words.extend(band.label for band in scale.bands)
    return tuple(word for word in words if word)


async def draft_summary(
    row: RowResult,
    digest: EvidenceDigest,
    *,
    client: OllamaClient,
    card: ModelCard,
    words: Sequence[str],
    course_titles: Iterable[str] = (),
    answers: ModelAnswers | None = None,
    observer: SummaryObserver | None = None,
    register: Register | None = None,
) -> CriterionSummary:
    """One criterion's summary: the call, the parse and the check. See the module docstring."""
    if not digest.has_evidence:
        return CriterionSummary(criterion=row.code, state=SummaryState.NOT_DRAFTED)
    fingerprint = digest.fingerprint()
    started = time.perf_counter()

    def on_retry(notice: RetryNotice) -> None:
        nonlocal started
        if notice.phase == "sent":
            started = time.perf_counter()
        _tell(observer, "retry", notice)

    try:
        completion = await client.chat(
            card,
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_turn(digest)},
            ],
            thinking=thinking_for(card),
            operation=OPERATION,
            response_format=SUMMARY_SCHEMA,
            on_retry=on_retry,
            answers=answers,
        )
    except FATAL:
        raise
    except ModelResponseError as exc:
        _tell(observer, "call_made", round((time.perf_counter() - started) * 1000, 2))
        log.warning("summary_failed", criterion=row.code, reason="host answer", model=card.name)
        return CriterionSummary(
            criterion=row.code,
            state=SummaryState.FAILED,
            fingerprint=fingerprint,
            call=SummaryCall(
                model=card.name,
                latency_ms=round((time.perf_counter() - started) * 1000, 2),
            ),
            detail=exc.summary,
        )

    latency = None if completion.reused else round((time.perf_counter() - started) * 1000, 2)
    if completion.reused:
        _tell(observer, "call_reused")
    else:
        _tell(observer, "call_made", latency)
    call = SummaryCall(
        model=completion.model,
        latency_ms=latency,
        prompt_tokens=None if completion.reused else completion.prompt_tokens,
        completion_tokens=None if completion.reused else completion.completion_tokens,
        reused=completion.reused,
    )
    try:
        sentences = parse_draft(completion.content)
    except SchemaViolation as violation:
        log.warning("summary_failed", criterion=row.code, reason="schema", model=card.name)
        return CriterionSummary(
            criterion=row.code,
            state=SummaryState.FAILED,
            fingerprint=fingerprint,
            call=call,
            detail=str(violation),
        )
    if answers is not None:
        # Parsed, so complete enough to keep; the check is code and refuses it the same way again.
        answers.keep(completion)
    refusals = check_draft(
        sentences, digest, rating_words=words, course_titles=course_titles, register=register
    )
    state = SummaryState.REFUSED if refusals else SummaryState.DRAFTED
    if refusals:
        log.info(
            "summary_refused",
            criterion=row.code,
            reasons=sorted({note.reason.value for note in refusals}),
        )
    return CriterionSummary(
        criterion=row.code,
        state=state,
        sentences=sentences,
        refusals=refusals,
        fingerprint=fingerprint,
        call=call,
    )


async def draft_summaries(
    rows: Sequence[RowResult],
    *,
    report: DetectionReport | None,
    extractions: Mapping[str, RowExtraction],
    client: OllamaClient,
    card: ModelCard,
    words: Sequence[str],
    course_titles: Iterable[str] = (),
    answers: ModelAnswers | None = None,
    observer: SummaryObserver | None = None,
    register: Register | None = None,
) -> tuple[CriterionSummary, ...]:
    """Every row's summary, in the rows' order. One call per row with anything to summarise."""
    titles = tuple(course_titles)
    out = []
    for index, row in enumerate(rows, start=1):
        _tell(observer, "row_started", index)
        digest = build_digest(row, report=report, extraction=extractions.get(row.code))
        summary = await draft_summary(
            row,
            digest,
            client=client,
            card=card,
            words=words,
            course_titles=titles,
            answers=answers,
            observer=observer,
            register=register,
        )
        _tell(observer, "finished", summary.state)
        out.append(summary)
    return tuple(out)


def _int(value: Any) -> int | None:
    return int(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def _str(value: Any) -> str | None:
    return None if value is None else str(value)


__all__ = [
    "AFTER_EVIDENCE",
    "OPERATION",
    "SYSTEM_PROMPT",
    "CriterionSummary",
    "SummaryCall",
    "SummaryObserver",
    "SummaryState",
    "draft_summaries",
    "draft_summary",
    "rating_words",
    "summaries_of",
    "user_turn",
]
