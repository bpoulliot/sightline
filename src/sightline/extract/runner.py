"""The one extraction loop: passage, call, parse, verify, record.

There is exactly one of this loop and every extractor goes through it, because it is the loop the
quote verification sits inside. An extractor that could run its own would be an extractor that
could skip the check (SPEC §11).

**The thinking pin is chosen here, from the measurement in SPEC §06.** On the target host,
``think: false`` does not suppress a thinking model's reasoning — it stops *separating* it, and the
reasoning arrives inside ``message.content`` ahead of the answer. Since what this module parses is
``content``, the pin goes **on** wherever the model reports the capability and is omitted entirely
where it does not. Both branches were measured; neither is a preference.

**Failures are per passage, except the ones that are not.** A schema violation or an answer of
the wrong shape belongs to one passage and the run continues past it, recorded. A host that cannot
be reached, a model that is not installed, a model refused for memory or one that cannot take the
thinking pin are conditions of the *run*: every remaining call would fail the same way, slowly, and
the useful thing to do with fifteen-minute timeouts is stop. Those propagate. So does a server
error (5xx): the client has already retried it three times over 7 min 30 s (item 83), so one that
reaches this loop is the host's condition, not the passage's.

**An extractor that crashes is contained here, at the level of one extractor over one course.**
Anything else raised between the passage and the record — a ``ValueError`` out of an extractor's
hook, out of passage selection, out of the quote check — used to propagate out of
:func:`run_extractors` and :func:`answer_requests`, so every extractor and every routed row went
missing at once, and in a batch the course failed and its detector results were never written
(item 56, measured). :func:`run_extractor` now reports it the way item 27 reports a crashed
detector: ``NOT_EXAMINED``, never "no evidence found", with :attr:`ExtractorResult.crashed` naming
the exception type, and the others still run. What is contained is ``Exception`` and nothing wider,
and a :class:`~sightline.llm.errors.ModelHostError` is never contained: the run conditions above
still end the run, on purpose. The report carries the type and the code location only; the
message and the traceback go to the log, scrubbed here, because the message can quote course
content (SPEC §11).

**Nothing here retries an answer.** The client retries a call the host dropped or answered with
a 5xx (item 83), because no answer came back. A retry on a schema violation is a second chance for
the same model on the same passage at the same temperature, which is a different answer to the
same question — and choosing between two answers to the same question is the redundancy SPEC §01
rules out. Roadmap item 11 runs three times *as a router* and reports the disagreement instead of
resolving it.

**An answer already kept is not asked for again** (roadmap item 80). Given ``answers`` (the store of
:mod:`sightline.llm.answers`, bound to the model and its digest), the client looks each request up
before sending it. A hit is the raw answer that exact request got before, and it goes through
everything below as a fresh answer does: the parse, the quote check against *this* passage and the
location. Its call record says ``reused`` and carries no latency and no tokens, and the observer is
told ``call_reused`` rather than ``call_made``, so the run's median call time is made of calls the
host answered. A fresh answer is kept only once :func:`parse_response` has accepted it, so a host
error, a schema violation or a truncated answer is asked again next time. The router passes no
store: its runs never answer each other.

**A routed row asks each passage text once** (roadmap item 81, decided 2026-12-16). A course
repeats itself — the same contact block on a page in every module — and the header that names the
place makes each copy a different request, so item 80's store never matches one. Within one routed
row, a passage whose ``text`` is identical (exactly, no normalization) to one already *answered* in
course order is not sent: that earlier answer is verified and located in this passage, as a fresh
answer would be, so every place keeps its own verified locations and links and nothing is dropped.
Its call record names the place whose answer it used (``answer_from``) and carries no latency and
no tokens, and the observer is told ``call_shared``. A passage whose first copy failed is asked
itself. Only :func:`answer_request` does this: the router's runs and the topic extractors ask every
passage.

**Templated pages are asked once too** (roadmap item 102, decided 2026-12-17). Module overview
pages built from one template differ in their numbers and their titles. A passage with no exact
copy answered, whose text reads the same as an answered one after item 73's normalization
(:func:`sightline.extract.groups.passage_key`) with each item's own title removed
(:func:`sightline.extract.groups.template_key`), takes that answer only if every quote in it
verifies verbatim here exactly as it did at the first place. A quote that verified there and does
not here (*Module 3* on the page for Module 4) means this place is asked on its own, so a quote is
never carried to a page it is not on. The record's ``answer_from`` names the first place and says
``template``; exact-text sharing is checked first and is unchanged.

**A routed row reads only its scope** (roadmap item 100, decided 2026-12-17). A pack row may name
the kinds of item and the places in the course its evidence lives in; :class:`RowExtractor` hands
that scope to the corpus, which yields only passages inside it
(:mod:`sightline.extract.scope`). The prompt for a passage that is asked is byte for byte what it
was: the scope chooses which passages are asked, never what is asked of them. The result counts
what each part of the scope held, so a row that found nothing says where it looked.

**A presence row stops once evidence is verified in enough places** (roadmap item 101, decided
2026-12-17). A pack row may carry a stop (``stop_after``): its passages are asked in a fixed
likely-first order (the syllabus, Word and PDF files, the first module, module overview items, then
course order) and the pass stops asking once quotes are verified in that many distinct items. A
per-module stop counts each module apart, and an item in no module is always asked. The passages
not asked are counted on :attr:`ExtractorResult.stopped`, and the row says how many; nothing says
what they hold. A row without a stop asks in course order, every passage, as before.

**A row's question checks are asked in the same call** (roadmap item 86). A pack row may carry a
checklist; its question checks reach :class:`RowExtractor` through the request, are listed in the
ask under the criterion, and each finding then names which of them its quote answers
(:func:`sightline.extract.schema.response_schema`). No extra call is made for them: a passage is
read once per row as before. The quote is verified as every quote is; the check ids are the model's
attribution and are kept on the verified :class:`Evidence` as that. :class:`RowExtraction` records
which checks were asked, so a review made before a row had a checklist says *not asked* rather than
*nothing quoted*.
"""

from __future__ import annotations

import time
import traceback
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from ..detect.base import ResultState, Tier
from ..detect.runner import raised_at
from ..detect.sources import FileSource
from ..llm.answers import ModelAnswers
from ..llm.client import ChatResult, ModelCard, OllamaClient, RetryNotice, Thinking
from ..llm.errors import (
    ModelHostError,
    ModelHostNotConfiguredError,
    ModelHostNotOllamaError,
    ModelHostOutOfMemoryError,
    ModelHostUnreachableError,
    ModelNotFoundError,
    ModelNotUsableError,
    ModelResponseError,
    ModelThinkingUnsupportedError,
)
from ..logging import get_logger
from ..model import Artifact, CourseDocument
from ..redaction import scrub
from ..rubric.routing import GUIDANCE_LABEL, ExtractionRequest
from .base import (
    BODY_KINDS,
    DISCARD_EXCERPT,
    AnswerFrom,
    CallRecord,
    Corpus,
    Discarded,
    Evidence,
    Extractor,
    ExtractorResult,
    Failure,
    FailureKind,
    NotAsked,
    Stopped,
    prompt_for,
)
from .base import (
    extractors as registered_extractors,
)
from .groups import template_key
from .passages import WORD_BUDGET, Passage
from .schema import RawFinding, SchemaViolation, parse_response, response_schema

log = get_logger(__name__)

#: Failures that end the run rather than the passage. Every one of them would repeat identically
#: on every remaining call, and each carries its own remedy already.
FATAL = (
    ModelHostNotConfiguredError,
    ModelHostNotOllamaError,
    ModelHostOutOfMemoryError,
    ModelHostUnreachableError,
    ModelNotFoundError,
    ModelNotUsableError,
    ModelThinkingUnsupportedError,
)


class ExtractObserver(Protocol):
    """Told where the routed-row pass is, as it goes (roadmap item 70). Never asked anything.

    Indices are 1-based: row 4 of 12, passage 31 of 142. ``call_made`` is told every call that
    reached the host and came back, answered or not, with the time it took. What an observer does
    with it is its own business — the batch writes it to the run store for the run page — and
    whatever it raises is logged and dropped: a progress line that could not be written is never a
    reason for a row to read as crashed.
    """

    def row_started(self, index: int) -> None: ...

    def passage_started(self, index: int) -> None: ...

    def call_made(self, latency_ms: float) -> None: ...

    def call_reused(self) -> None:
        """A call was answered from the answer store (item 80). No time is attributed to it."""

    def call_shared(self) -> None:
        """A passage took the answer of an earlier one with the same text (item 81), or with a
        text reading the same, numbers and titles aside (item 102). No call."""

    def retry(self, notice: RetryNotice) -> None:
        """A call is waiting to be retried, or its retry was just sent (item 83)."""


def _tell(observer: ExtractObserver | None, method: str, *value: Any) -> None:
    if observer is None:
        return
    try:
        getattr(observer, method)(*value)
    except Exception as exc:  # noqa: BLE001 - progress is advisory; see ExtractObserver
        log.warning("progress_not_recorded", step=method, error_type=type(exc).__name__)


def thinking_for(card: ModelCard) -> Thinking:
    """On where the model has the capability, off where it does not. See the module docstring."""
    return Thinking.ON if card.supports_thinking else Thinking.OFF


@dataclass(frozen=True, kw_only=True, slots=True)
class ExtractionReport:
    """Every extractor's result over one course, plus what the whole pass cost."""

    results: tuple[ExtractorResult, ...]
    model: str
    thinking_pinned: bool | None = None

    @property
    def evidence(self) -> tuple[Evidence, ...]:
        return tuple(item for result in self.results for item in result.evidence)

    @property
    def discarded(self) -> tuple[Discarded, ...]:
        return tuple(item for result in self.results for item in result.discarded)

    @property
    def failures(self) -> tuple[Failure, ...]:
        return tuple(item for result in self.results for item in result.failures)

    @property
    def calls(self) -> tuple[CallRecord, ...]:
        return tuple(call for result in self.results for call in result.calls)

    @property
    def tokens(self) -> int:
        return sum(result.tokens for result in self.results)

    @property
    def latency_ms(self) -> float:
        return round(sum(result.latency_ms for result in self.results), 2)

    @property
    def crashed(self) -> tuple[ExtractorResult, ...]:
        """The extractors that could not run because they raised. Never counted as examined."""
        return tuple(result for result in self.results if result.crashed is not None)

    def by_extractor(self, extractor_id: str) -> ExtractorResult | None:
        for result in self.results:
            if result.extractor == extractor_id:
                return result
        return None

    def statement(self) -> str:
        ran = sum(1 for result in self.results if result.state is ResultState.EXAMINED)
        parts = [f"{ran} of {len(self.results)} extractor(s) examined the course"]
        # Named on its own and first: counted among the extractors that examined nothing, a broken
        # extractor reads as a course that held nothing of the kinds it reads.
        if self.crashed:
            names = ", ".join(result.extractor for result in self.crashed)
            parts.append(f"{len(self.crashed)} crashed and could not run ({names})")
        reused = sum(1 for call in self.calls if call.reused)
        parts.append(f"{len(self.calls) - reused} model call(s) on {self.model}")
        if reused:
            # Counted apart: no host time went into these (item 80).
            parts.append(f"{reused} answer(s) reused from identical earlier calls")
        parts.append(f"{len(self.evidence)} quote(s) verified")
        if self.discarded:
            parts.append(f"{len(self.discarded)} discarded as unverifiable")
        if self.failures:
            parts.append(f"{len(self.failures)} passage(s) could not be read")
        return "; ".join(parts) + "."

    def to_dict(self) -> dict[str, Any]:
        return {
            "statement": self.statement(),
            "model": self.model,
            "thinking_pinned": self.thinking_pinned,
            "results": [result.to_dict() for result in self.results],
        }


async def run_extractors(
    document: CourseDocument,
    client: OllamaClient,
    model: ModelCard | str,
    *,
    only: Sequence[str] | None = None,
    budget: int = WORD_BUDGET,
    require_usable: bool = True,
) -> ExtractionReport:
    """Run every registered extractor over one course.

    ``only`` narrows to a list of extractor ids. The model is resolved once, because resolving it
    per extractor costs an ``/api/show`` each time and the thinking pin depends on it.
    """
    card = model if isinstance(model, ModelCard) else await client.card(model)
    thinking = thinking_for(card)
    chosen = [
        extractor
        for extractor in registered_extractors()
        if only is None or extractor.id in set(only)
    ]
    results = []
    for extractor in chosen:
        results.append(
            await run_extractor(
                extractor,
                document,
                client,
                card,
                thinking=thinking,
                budget=budget,
                require_usable=require_usable,
            )
        )
    report = ExtractionReport(
        results=tuple(results),
        model=card.name,
        thinking_pinned=thinking is Thinking.ON if card.supports_thinking else None,
    )
    log.info(
        "extraction_finished",
        model=card.name,
        extractors=len(report.results),
        crashed=[result.extractor for result in report.crashed],
        calls=len(report.calls),
        verified=len(report.evidence),
        discarded=len(report.discarded),
        failures=len(report.failures),
        tokens=report.tokens,
        latency_ms=report.latency_ms,
    )
    return report


async def run_extractor(
    extractor: Extractor,
    document: CourseDocument,
    client: OllamaClient,
    card: ModelCard,
    *,
    thinking: Thinking,
    budget: int = WORD_BUDGET,
    require_usable: bool = True,
    ask: str | None = None,
    observer: ExtractObserver | None = None,
    answers: ModelAnswers | None = None,
    share_text: bool = False,
    files: FileSource | None = None,
) -> ExtractorResult:
    """One extractor over one course, a crash in it reported rather than raised.

    Every caller goes through here — the topic pass, a routed row, each run of the router — so
    this is the one place a crash is contained. See the module docstring for what is not.
    """
    try:
        return await _examine(
            extractor,
            document,
            client,
            card,
            thinking=thinking,
            budget=budget,
            require_usable=require_usable,
            ask=ask,
            observer=observer,
            answers=answers,
            share_text=share_text,
            files=files,
        )
    except ModelHostError:
        # FATAL among them: a condition of the run, which ends it. Never a crash of one extractor.
        raise
    except Exception as exc:  # noqa: BLE001 - reported below as an extractor that could not run
        return _crashed(extractor, card, exc)


async def _examine(
    extractor: Extractor,
    document: CourseDocument,
    client: OllamaClient,
    card: ModelCard,
    *,
    thinking: Thinking,
    budget: int,
    require_usable: bool,
    ask: str | None,
    observer: ExtractObserver | None = None,
    answers: ModelAnswers | None = None,
    share_text: bool = False,
    files: FileSource | None = None,
) -> ExtractorResult:
    """The loop the module docstring describes. It raises whatever it meets.

    ``share_text`` asks each passage text once (item 81); only a routed row sets it.
    """
    corpus = Corpus(document, extractor, budget=budget, files=files)
    evidence: list[Evidence] = []
    discarded: list[Discarded] = []
    failures: list[Failure] = []
    calls: list[CallRecord] = []
    answered = 0
    sent = 0

    #: Item 81: the first answered passage holding each text, with its parsed answer.
    first_asked: dict[str, tuple[Passage, list[RawFinding], ChatResult]] = {}
    #: Item 102: the same, by :func:`template_key` (numbers and each item's own title aside).
    first_templated: dict[str, tuple[Passage, list[RawFinding], ChatResult]] = {}

    def reads_alike(asked_at: Passage, returned: Sequence[RawFinding], passage: Passage) -> bool:
        """Whether every quote of the answer given at ``asked_at`` verifies in ``passage`` exactly
        where it verified there (item 102). A quote verified at the first place and not here, or
        here and not there, means the answer does not carry, and this place is asked itself."""
        return all(
            (extractor.accept(finding, asked_at) is None)
            == (extractor.accept(finding, passage) is None)
            for finding in returned
        )

    #: Item 101: a row's stop, and the items holding a verified quote, by the group the stop
    #: counts in (one group for the row; for a per-module stop, each module by id).
    stop = getattr(extractor, "stop", None)
    placed: dict[str, set[str]] = {}

    def group(artifact: Artifact) -> str | None:
        """The group ``artifact`` is counted in; ``None`` for an item in no module (per module)."""
        if stop is not None and stop.per_module:
            return corpus.placement.module.get(artifact.id)
        return ""

    def skip(artifact: Artifact) -> bool:
        """Whether the stop has been reached where ``artifact`` is counted. Never in no module."""
        where = group(artifact)
        return where is not None and len(placed.get(where, ())) >= stop.places

    def locate(passage: Passage, returned: Sequence[RawFinding]) -> int:
        """Verify and locate one answer's quotes in ``passage``; how many were accepted."""
        accepted = 0
        for finding in returned:
            match = extractor.accept(finding, passage)
            if match is None:
                discarded.append(
                    Discarded(
                        extractor=extractor.id,
                        artifact_id=passage.artifact.id,
                        artifact_title=passage.artifact.title,
                        excerpt=_excerpt(finding.quote),
                        stated_location=finding.location,
                    )
                )
                log.warning(
                    "quote_discarded",
                    extractor=extractor.id,
                    model=card.name,
                    passage=passage.label,
                    artifact_id=passage.artifact.id,
                    reason="not found in the source document",
                    excerpt=_excerpt(finding.quote),
                )
                continue
            accepted += 1
            if stop is not None and (where := group(passage.artifact)) is not None:
                placed.setdefault(where, set()).add(passage.artifact.id)
            evidence.append(
                Evidence(
                    extractor=extractor.id,
                    tier=extractor.tier,
                    quote=match.text,
                    location=corpus.location(
                        passage.artifact,
                        within=passage.within(match),
                        line=passage.line_of(match),
                    ),
                    stated_location=finding.location,
                    occurrences=match.occurrences,
                    context=dict(extractor.annotate(match.text, passage)),
                    checks=finding.checks,
                )
            )
        return accepted

    for passage in corpus.passages(skip=skip if stop is not None else None):
        sent += 1
        _tell(observer, "passage_started", sent)
        earlier = first_asked.get(passage.text) if share_text else None
        templated = template_key(passage.text, passage.artifact.title) if share_text else None
        template = False
        if earlier is None and templated is not None:
            # Item 102: a text reading the same as one already answered, numbers and this item's
            # title aside. Its answer is used only where every quote verifies here as it did
            # there; otherwise this place is asked on its own, so no quote reaches a page it is
            # not on.
            candidate = first_templated.get(templated)
            if candidate is not None and reads_alike(candidate[0], candidate[1], passage):
                earlier, template = candidate, True
        if earlier is not None:
            # Same text as a passage already answered in this row (item 81): not asked again.
            # The answer is verified and located here, in this passage, so this place keeps its
            # own verified locations; the record names the place whose answer it used.
            asked_at, returned, completion = earlier
            answered += 1
            accepted = locate(passage, returned)
            calls.append(
                _shared_call(
                    extractor,
                    passage,
                    asked_at,
                    card,
                    completion,
                    returned=len(returned),
                    accepted=accepted,
                    template=template,
                )
            )
            _tell(observer, "call_shared")
            continue
        started = time.perf_counter()

        def on_retry(notice: RetryNotice) -> None:
            # A retried call's time is the retry's, not the failed attempts' and the waits'
            # between them: the run's median call time is an estimate's basis (item 70).
            nonlocal started
            if notice.phase == "sent":
                started = time.perf_counter()
            _tell(observer, "retry", notice)

        try:
            completion = await client.chat(
                card,
                prompt_for(extractor, passage, ask=ask),
                thinking=thinking,
                operation=f"extract.{extractor.id}",
                response_format=response_schema(extractor.checks),
                require_usable=require_usable,
                on_retry=on_retry,
                answers=answers,
            )
        except FATAL:
            raise
        # A 5xx is not caught here: the client retried it (item 83), and one that outlasted every
        # retry is a condition of the host, not of this passage, so it ends the run like FATAL.
        except ModelResponseError as exc:
            calls.append(_failed_call(extractor, passage, card, started, reason=exc.summary))
            _tell(observer, "call_made", calls[-1].latency_ms)
            failures.append(
                Failure(
                    extractor=extractor.id,
                    passage=passage.label,
                    artifact_id=passage.artifact.id,
                    kind=FailureKind.HOST,
                    reason=exc.summary,
                    detail=exc.detail,
                )
            )
            _log_failure(extractor, passage, card, FailureKind.HOST, exc.summary)
            continue

        # A reused answer took no host time, and none is attributed to it (item 80).
        latency_ms = None if completion.reused else round((time.perf_counter() - started) * 1000, 2)
        try:
            returned = parse_response(completion.content, checks=extractor.checks)
        except SchemaViolation as violation:
            calls.append(
                _call_record(extractor, passage, card, completion, latency_ms, error=str(violation))
            )
            _tell_call(observer, latency_ms)
            failures.append(
                Failure(
                    extractor=extractor.id,
                    passage=passage.label,
                    artifact_id=passage.artifact.id,
                    kind=FailureKind.SCHEMA,
                    reason=violation.reason,
                    detail=violation.path,
                )
            )
            _log_failure(extractor, passage, card, FailureKind.SCHEMA, violation.reason)
            continue

        if answers is not None:
            # Parsed, so complete enough to keep; ``keep`` refuses a reused or truncated answer.
            answers.keep(completion)
        if share_text:
            # The first answered passage with this text is the one whose answer is used (item 81).
            first_asked.setdefault(passage.text, (passage, returned, completion))
            if templated is not None:
                first_templated.setdefault(templated, (passage, returned, completion))
        answered += 1
        accepted = locate(passage, returned)
        calls.append(
            _call_record(
                extractor,
                passage,
                card,
                completion,
                latency_ms,
                returned=len(returned),
                accepted=accepted,
                discarded=len(returned) - accepted,
            )
        )
        _tell_call(observer, latency_ms)

    for item, reason in corpus.unreadable:
        # A Word or PDF file the row reads and could not (item 94): named, never "nothing found".
        failures.append(
            Failure(
                extractor=extractor.id,
                passage=item.title,
                artifact_id=item.id,
                kind=FailureKind.UNREADABLE,
                reason=reason,
            )
        )

    # Item 95: the files the row's keyword filter did not send, each named with why. Not failures
    # and not passages: nothing was asked about them, so nothing about them is claimed.
    not_asked = tuple(
        NotAsked(
            location=corpus.location(item, within=None, line=None),
            reason=reason,
        )
        for item, reason in corpus.not_asked
    )

    examined = corpus.examined
    # Item 100: for a scoped row, what each part of its scope held. Empty for any other.
    searched = corpus.searched
    if examined == 0:
        because = corpus.explained_empty() if not searched else None
        if searched:
            # The course's collections say nothing about a scope: name it, and what it held.
            because = (
                f"Nothing in the course is in this row's scope ({corpus.describe_scope()}), so "
                "nothing was asked of the model. Items outside the scope were not searched."
            )
        if because is None:
            because = (
                "The course document holds no artifact this extractor reads and no examination "
                "record says the course has none. Nothing was asked of the model, and this is "
                "not a clean result."
            )
        return ExtractorResult(
            extractor=extractor.id,
            title=extractor.title,
            tier=extractor.tier,
            state=ResultState.NOT_EXAMINED,
            examined=0,
            passages=0,
            answered=0,
            not_examined_because=because,
            not_asked=not_asked,
            scope=searched,
        )

    stopped = None
    if stop is not None and corpus.unasked:
        # Item 101: said only where a passage went unasked; a row that reached its stop on its
        # last passage asked everything, and says nothing about stopping.
        stopped = Stopped(
            places=stop.places,
            not_asked=corpus.unasked,
            per_module=stop.per_module,
            modules=(
                sum(1 for items in placed.values() if len(items) >= stop.places)
                if stop.per_module
                else 0
            ),
        )
    summary = dict(extractor.summarise(evidence))
    question = extractor.question_for(evidence, summary) if extractor.tier is Tier.C else None
    result = ExtractorResult(
        extractor=extractor.id,
        title=extractor.title,
        tier=extractor.tier,
        state=ResultState.EXAMINED,
        examined=examined,
        passages=sent,
        answered=answered,
        evidence=tuple(evidence),
        discarded=tuple(discarded),
        failures=tuple(failures),
        calls=tuple(calls),
        summary=summary,
        question=question,
        not_asked=not_asked,
        scope=searched,
        stopped=stopped,
    )
    log.info(
        "extractor_finished",
        extractor=extractor.id,
        model=card.name,
        examined=result.examined,
        passages=result.passages,
        answered=result.answered,
        verified=len(result.evidence),
        discarded=len(result.discarded),
        failures=len(result.failures),
        complete=result.complete,
        not_asked_after_stop=stopped.not_asked if stopped is not None else 0,
        tokens=result.tokens,
        latency_ms=result.latency_ms,
    )
    return result


# ---------------------------------------------------------------------------------------------
# The routing contract: a rubric row, served by the same machinery
# ---------------------------------------------------------------------------------------------


class RowExtractor(Extractor, register=False):
    """The extractor a routed rubric row gets, built from its :class:`ExtractionRequest`.

    Not registered, because it is not one of the ten: it exists once per routed row rather than
    once per build, and a registry it appeared in would report a different inventory per course.

    **This is the only thing in the extraction layer that knows a criterion exists**, and it knows
    it because the row handed it over — the routing contract passes the criterion's own text. A
    pack with no bindings is answered entirely through here (SPEC §04, item 04), which is what
    makes an uploaded third-party instrument usable on the day it is uploaded.
    """

    id = "ROW"
    title = "Passages bearing on one row of the instrument"
    tier = Tier.B
    kinds = BODY_KINDS
    ask = "Find every passage bearing on the criterion given."

    def __init__(self, request: ExtractionRequest) -> None:
        self.request = request
        self.id = f"ROW {request.criterion}"
        self.tier = request.tier
        self.title = f"Passages bearing on {request.criterion}"
        self.checks = tuple(key for key, _ in request.checks)
        self.documents = request.documents
        self.terms = request.terms
        # Item 100: the kinds of item and places the corpus yields. Never reaches the prompt.
        self.scope = request.scope
        # Item 101: when the pass stops asking, and the order it asks in. Never reaches the prompt.
        self.stop = request.stop
        self.ask = (
            "The criterion this course is being read against is:\n"
            f"    “{request.text}”\n\n"
            "Find every passage in the document above that bears on that criterion — a passage a "
            "reviewer would point at when deciding it. Quote the passage itself.\n\n"
            f"{request.expects}"
        )
        if request.checks:
            # Item 86: the row's question checks, asked in the same call. A row without any
            # sends exactly the ask above, byte for byte.
            listed = "\n".join(f"    {key}: {question}" for key, question in request.checks)
            self.ask += (
                "\n\nThese narrower questions belong to the same criterion:\n"
                f"{listed}\n"
                "A passage that answers one of them bears on the criterion. For each quote, list "
                'in "checks" the letter of every one of these questions the quoted passage itself '
                "answers, and an empty list if it answers none of them."
            )
        # Item 87: a row's switched-on search guidance follows the ask under one fixed label. A
        # request without any adds nothing here, so its prompts are byte-identical to before.
        if request.guidance:
            lines = "\n".join(f"- {line}" for line in request.guidance)
            self.ask += f"\n\n{GUIDANCE_LABEL}\n{lines}"


@dataclass(frozen=True, kw_only=True, slots=True)
class RowExtraction:
    """What the extraction layer returns for one routed row. Evidence, and why it was asked for."""

    criterion: str
    section: str
    tier: Tier
    reason: str
    result: ExtractorResult
    #: The question checks this row's pass asked (item 86), by id. Empty when it asked none, so a
    #: review made before the row had a checklist reads "not asked", never "nothing quoted".
    checks_asked: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "criterion": self.criterion,
            "section": self.section,
            "tier": self.tier.value,
            "reason": self.reason,
            "result": self.result.to_dict(),
        }
        if self.checks_asked:
            payload["checks_asked"] = list(self.checks_asked)
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> RowExtraction:
        return cls(
            criterion=str(payload["criterion"]),
            section=str(payload["section"]),
            tier=Tier(payload["tier"]),
            reason=str(payload["reason"]),
            result=ExtractorResult.from_dict(payload["result"]),
            checks_asked=tuple(str(key) for key in payload.get("checks_asked") or ()),
        )


async def answer_request(
    request: ExtractionRequest,
    document: CourseDocument,
    client: OllamaClient,
    model: ModelCard | str,
    *,
    budget: int = WORD_BUDGET,
    require_usable: bool = True,
    observer: ExtractObserver | None = None,
    answers: ModelAnswers | None = None,
    files: FileSource | None = None,
) -> RowExtraction:
    """Serve one row routed by :mod:`sightline.rubric.routing`.

    ``files`` is the course's document bytes. Only a request with ``documents`` set reads them
    (item 94); every other row's passages are its bodies, as before.

    **It costs one call per distinct passage text of the course, per row** (item 81: a text
    held in several places is asked once, at the first). That is the honest price of a rubric
    Sightline ships no mapping for, and it is why the topic extractors exist alongside this:
    they answer a course once, and this answers a row. Which rows are routed is the routing
    contract's decision and is not re-made here.
    """
    card = model if isinstance(model, ModelCard) else await client.card(model)
    extractor = RowExtractor(request)
    result = await run_extractor(
        extractor,
        document,
        client,
        card,
        thinking=thinking_for(card),
        budget=budget,
        require_usable=require_usable,
        ask=extractor.ask,
        observer=observer,
        answers=answers,
        # Identical passage text is asked once per row (item 81). The router calls
        # run_extractor directly and never sets it: its runs make their own requests.
        share_text=True,
        files=files,
    )
    return RowExtraction(
        criterion=request.criterion,
        section=request.section,
        tier=request.tier,
        reason=request.reason,
        result=result,
        checks_asked=extractor.checks,
    )


async def answer_requests(
    requests: Iterable[ExtractionRequest],
    document: CourseDocument,
    client: OllamaClient,
    model: ModelCard | str,
    *,
    observer: ExtractObserver | None = None,
    **kwargs: Any,
) -> tuple[RowExtraction, ...]:
    """Every routed row, in the order the contract produced them.

    ``observer`` is told each row as it starts and each passage and call within it (item 70).
    ``answers`` is item 80's store; see the module docstring.
    """
    card = model if isinstance(model, ModelCard) else await client.card(model)
    answered: list[RowExtraction] = []
    for index, request in enumerate(requests, start=1):
        _tell(observer, "row_started", index)
        answered.append(
            await answer_request(request, document, client, card, observer=observer, **kwargs)
        )
    return tuple(answered)


# ---------------------------------------------------------------------------------------------


def _crashed(extractor: Extractor, card: ModelCard, exc: Exception) -> ExtractorResult:
    """An extractor that raised, as a named non-result. The message stays in the log."""
    kind = type(exc).__name__
    where = raised_at(exc.__traceback__)
    log.error(
        "extractor_crashed",
        extractor=extractor.id,
        model=card.name,
        error_type=kind,
        raised_at=where,
        error=scrub(str(exc)),
        traceback=scrub("".join(traceback.format_exception(exc))),
    )
    return ExtractorResult(
        extractor=extractor.id,
        title=extractor.title,
        tier=extractor.tier,
        state=ResultState.NOT_EXAMINED,
        examined=0,
        passages=0,
        answered=0,
        crashed=kind,
        not_examined_because=(
            f"This extractor crashed: it raised {kind} at {where}. It reads "
            f"{', '.join(extractor.collections)}. Nothing it would have located is in this "
            "review, and no part of the review covers what it looks for. The exception's message "
            "is in the run log and not here, because it can quote course content."
        ),
    )


def _call_record(
    extractor: Extractor,
    passage: Passage,
    card: ModelCard,
    completion: ChatResult,
    latency_ms: float | None,
    *,
    returned: int = 0,
    accepted: int = 0,
    discarded: int = 0,
    error: str | None = None,
) -> CallRecord:
    record = CallRecord(
        extractor=extractor.id,
        passage=passage.label,
        artifact_id=passage.artifact.id,
        model=completion.model or card.name,
        ok=error is None,
        latency_ms=latency_ms,
        prompt_tokens=None if completion.reused else completion.prompt_tokens,
        completion_tokens=None if completion.reused else completion.completion_tokens,
        thinking_pinned=completion.thinking_pinned,
        returned=returned,
        accepted=accepted,
        discarded=discarded,
        error=error,
        reused=completion.reused,
    )
    log.info("extraction_call", **record.to_dict())
    return record


def _shared_call(
    extractor: Extractor,
    passage: Passage,
    asked_at: Passage,
    card: ModelCard,
    completion: ChatResult,
    *,
    returned: int,
    accepted: int,
    template: bool = False,
) -> CallRecord:
    """A passage answered by an earlier one with the same text (item 81), or one reading the same
    with numbers and titles aside (item 102). No call, no cost."""
    record = CallRecord(
        extractor=extractor.id,
        passage=passage.label,
        artifact_id=passage.artifact.id,
        model=completion.model or card.name,
        ok=True,
        thinking_pinned=completion.thinking_pinned,
        returned=returned,
        accepted=accepted,
        discarded=returned - accepted,
        answer_from=AnswerFrom(
            passage=asked_at.label, artifact_id=asked_at.artifact.id, template=template
        ),
    )
    log.info("extraction_call", **record.to_dict())
    return record


def _tell_call(observer: ExtractObserver | None, latency_ms: float | None) -> None:
    """``call_made`` with the call's time, or ``call_reused`` for a reused answer (item 80)."""
    if latency_ms is None:
        _tell(observer, "call_reused")
    else:
        _tell(observer, "call_made", latency_ms)


def _failed_call(
    extractor: Extractor,
    passage: Passage,
    card: ModelCard,
    started: float,
    *,
    reason: str,
) -> CallRecord:
    record = CallRecord(
        extractor=extractor.id,
        passage=passage.label,
        artifact_id=passage.artifact.id,
        model=card.name,
        ok=False,
        latency_ms=round((time.perf_counter() - started) * 1000, 2),
        error=reason,
    )
    log.info("extraction_call", **record.to_dict())
    return record


def _log_failure(
    extractor: Extractor,
    passage: Passage,
    card: ModelCard,
    kind: FailureKind,
    reason: str,
) -> None:
    log.warning(
        "extraction_failed",
        extractor=extractor.id,
        model=card.name,
        passage=passage.label,
        artifact_id=passage.artifact.id,
        kind=kind.value,
        reason=reason,
    )


def _excerpt(text: str, limit: int = DISCARD_EXCERPT) -> str:
    collapsed = " ".join((text or "").split())
    return collapsed if len(collapsed) <= limit else collapsed[: limit - 1] + "…"


__all__ = [
    "FATAL",
    "ExtractObserver",
    "ExtractionReport",
    "RowExtraction",
    "RowExtractor",
    "answer_request",
    "answer_requests",
    "run_extractor",
    "run_extractors",
    "thinking_for",
]
