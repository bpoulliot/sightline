"""The extractor interface: what a model is asked, what is done with it, and what is refused.

An extractor is to a passage of course text what a detector is to a count: a way of producing a
*checkable artifact*. It locates, it quotes, and it stops. Read
:mod:`sightline.extract.verify` first — the verification step is what makes anything here
trustworthy, and everything else is scaffolding around it.

WHAT AN EXTRACTOR IS ALLOWED TO PRODUCE
---------------------------------------

A verbatim quote, the artifact it was found in, and counts. Nothing else. There is no field on
:class:`Evidence` for a rating, a band, a score, a confidence or a summary sentence, and the JSON
the model is allowed to return has none either (:mod:`sightline.extract.schema`). A Tier C
extractor additionally drafts a *question* for a reviewer, assembled from computed counts — it
never pre-selects an answer to it (SPEC §02).

THE LOCATION IS COMPUTED, NOT BELIEVED
--------------------------------------

The schema requires the model to say where it found each quote, and **that string is never
rendered**. Three models were asked the same question about the same page on the target host and
returned ``"Course policies (page)"``, ``"page"`` and ``"Week 2 overview"`` for that field: it
carries no consistent meaning, so believing it would be inventing precision. What is rendered is
computed instead — the artifact is the one the harness sent (the model never chooses it), the line
is the source line of the block the verified quote was found in, and "under <heading>" is the
heading above that block. Every part of it can be checked against the page.

The field stays in the schema because it holds the model to naming a place inside the document it
was given, and because a later item comparing it against the computed location has a signal to work
with. It is carried on :attr:`Evidence.stated_location` and labelled as unverified wherever it is
serialized.

WHAT AN EMPTY ANSWER MEANS, AND WHAT IT MUST NOT BE CONFUSED WITH
-----------------------------------------------------------------

Four outcomes, and a report that blurs any two of them is worse than one that reports none:

``no evidence found``
    Every passage was sent, answered and verified, and nothing in the course bears on the question.
    A complete, successful, expected answer.
``nothing was examined``
    There was nothing to send. Acquisition says why. Never a pass. An extractor that **crashed**
    is reported in this state too, with :attr:`ExtractorResult.crashed` naming the exception type
    (item 56), so it is told apart from a course that held nothing of the kinds it reads.
``nothing carried any text``
    Artifacts were opened and every one of them was empty. Not the same as finding nothing in them.
``could not be read``
    A call failed or a response violated the schema. **Never** rendered as "no evidence found",
    which is the specific lie this item guards against: a failure that reads as a clean result.

Beside them, one record that is not an outcome of a call at all: a Word or PDF file a routed row's
keyword filter did not send (roadmap item 95) is **not asked**, kept on
:attr:`ExtractorResult.not_asked` with its reason, *no term matched*. It is never counted among the
passages searched, and never worded as a place where nothing was found.

And one narrowing that is not a record at all: a routed row with a **scope** (roadmap item 100)
reads only the passages of the kinds of item and the places its pack names
(:mod:`sightline.extract.scope`). What lies outside is not asked and not listed; the result
instead carries a count for every part of the scope it searched (:attr:`ExtractorResult.scope`),
so a statement that nothing was found always names where it looked.

And one record of what was not asked because enough was found: a routed row with a **stop**
(roadmap item 101) asks in a fixed likely-first order and stops once quotes are verified in that
many places. :attr:`ExtractorResult.stopped` counts the passages it did not ask. It is a statement
about how much was asked, never about what the rest holds.

EXTRACTORS DECLARE NO CAPABILITY TAG, DELIBERATELY
--------------------------------------------------

``src/sightline/capabilities.yaml`` says it in the file: the vocabulary names what a *parser* can
establish, and extractors reach a rubric row through the routing contract in
:mod:`sightline.rubric.routing` rather than through a binding. So an extractor never names a
criterion, never declares a tag, and is never bound to a row. A row that needs one is correctly
left unbound, and :func:`sightline.extract.runner.answer_request` is how it is served.
"""

from __future__ import annotations

import enum
import weakref
from collections.abc import Callable, Iterable, Iterator, Mapping, MutableMapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, ClassVar

from ..detect.base import Location, ResultState, Tier
from ..detect.doctext import HEADING, TEXT_EXTENSIONS, DocumentText, document_text
from ..detect.sources import FileSource
from ..model import (
    Artifact,
    ArtifactKind,
    CourseDocument,
    CourseFile,
    Examination,
    ExaminationState,
)
from .passages import WORD_BUDGET, Passage, passages_for, passages_for_lines
from .schema import RawFinding
from .scope import Placement, describe, likely_first
from .terms import NO_TERM_MATCHED, fold, pattern_for
from .verify import Match, verify

#: Artifact kinds that carry a body worth sending. Declared once so an extractor narrows this
#: rather than inventing its own list.
BODY_KINDS: tuple[ArtifactKind, ...] = (
    ArtifactKind.SYLLABUS,
    ArtifactKind.PAGE,
    ArtifactKind.ASSIGNMENT,
    ArtifactKind.QUIZ,
    ArtifactKind.DISCUSSION,
    ArtifactKind.ANNOUNCEMENT,
)

#: Acquisition collection names, by the kind they populate. Used to explain a zero count the way
#: the detector framework does — with acquisition's own record rather than with a guess.
COLLECTION_OF: dict[ArtifactKind, str] = {
    ArtifactKind.SYLLABUS: "syllabus",
    ArtifactKind.PAGE: "pages",
    ArtifactKind.ASSIGNMENT: "assignments",
    ArtifactKind.QUIZ: "quizzes",
    ArtifactKind.DISCUSSION: "discussions",
    ArtifactKind.ANNOUNCEMENT: "announcements",
}

#: The longest excerpt of a rejected quote that reaches a log line. A discarded quote has to be
#: readable to be diagnosed, and it may contain course text, so it is capped rather than dropped
#: or logged whole.
DISCARD_EXCERPT = 120


class FailureKind(enum.StrEnum):
    """Why one passage produced nothing. Both of these are failures, never empty results."""

    #: The response did not conform to the schema and was rejected rather than coerced.
    SCHEMA = "schema"
    #: The host did not answer, or answered with an error.
    HOST = "host"
    #: A Word or PDF file whose text could not be read, so nothing in it was sent (item 94).
    UNREADABLE = "unreadable"


@dataclass(frozen=True, kw_only=True, slots=True)
class Evidence:
    """One verified quote: what the course says, and where a reviewer can read it.

    ``quote`` is the **source's** text at the match, sliced out of the document, not the string
    the model returned. See :mod:`sightline.extract.verify` for why that distinction is the point
    rather than a detail.
    """

    extractor: str
    tier: Tier
    quote: str
    location: Location
    #: What the model said about where it looked. Unverified, never rendered as evidence.
    stated_location: str
    #: How many places in the passage the quote matches.
    occurrences: int = 1
    #: Anything computed *from* the verified quote — a task verb and its level, a stated response
    #: time. Always derived in code from the quote above, never asked of the model.
    context: Mapping[str, Any] = field(default_factory=dict)
    #: The row's question checks the model said this quote answers (roadmap item 86), by id. The
    #: quote is verified; the attribution is the model's answer to a narrow question, shown as
    #: that. Empty for every quote of a row that asked none.
    checks: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "extractor": self.extractor,
            "tier": self.tier.value,
            "quote": self.quote,
            "location": self.location.to_dict(),
            "occurrences": self.occurrences,
            "model_stated_location_unverified": self.stated_location,
        }
        if self.context:
            payload["context"] = dict(sorted(self.context.items()))
        if self.checks:
            payload["checks"] = list(self.checks)
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> Evidence:
        return cls(
            extractor=str(payload["extractor"]),
            tier=Tier(payload["tier"]),
            quote=str(payload["quote"]),
            location=Location.from_dict(payload["location"]),
            stated_location=str(payload["model_stated_location_unverified"]),
            occurrences=int(payload.get("occurrences", 1)),
            context=dict(payload.get("context") or {}),
            checks=tuple(str(key) for key in payload.get("checks") or ()),
        )


@dataclass(frozen=True, kw_only=True, slots=True)
class Discarded:
    """A returned quote that is not in the document. Recorded, logged, and never rendered."""

    extractor: str
    artifact_id: str
    artifact_title: str
    #: The model's string, truncated. Kept so the failure can be diagnosed rather than guessed at.
    excerpt: str
    stated_location: str
    reason: str = "not found in the source document"

    def to_dict(self) -> dict[str, Any]:
        return {
            "extractor": self.extractor,
            "artifact_id": self.artifact_id,
            "artifact_title": self.artifact_title,
            "excerpt": self.excerpt,
            "model_stated_location_unverified": self.stated_location,
            "reason": self.reason,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> Discarded:
        return cls(
            extractor=str(payload["extractor"]),
            artifact_id=str(payload["artifact_id"]),
            artifact_title=str(payload["artifact_title"]),
            excerpt=str(payload["excerpt"]),
            stated_location=str(payload["model_stated_location_unverified"]),
            reason=str(payload["reason"]),
        )


@dataclass(frozen=True, kw_only=True, slots=True)
class Failure:
    """One passage that could not be read. Distinct from a passage that held nothing."""

    extractor: str
    passage: str
    artifact_id: str
    kind: FailureKind
    reason: str
    detail: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "extractor": self.extractor,
            "passage": self.passage,
            "artifact_id": self.artifact_id,
            "kind": self.kind.value,
            "reason": self.reason,
            "detail": self.detail,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> Failure:
        return cls(
            extractor=str(payload["extractor"]),
            passage=str(payload["passage"]),
            artifact_id=str(payload["artifact_id"]),
            kind=FailureKind(payload["kind"]),
            reason=str(payload["reason"]),
            detail=payload.get("detail"),
        )


@dataclass(frozen=True, kw_only=True, slots=True)
class NotAsked:
    """A Word or PDF file a routed row's keyword filter did not send (roadmap item 95).

    Not an outcome of a call: nothing was asked about the file, so nothing about its content is
    claimed. ``location`` is the file, linked as any place is; ``reason`` is why it was not sent,
    in the words the row records it with (:data:`sightline.extract.terms.NO_TERM_MATCHED`).
    """

    location: Location
    reason: str = NO_TERM_MATCHED

    def to_dict(self) -> dict[str, Any]:
        return {"location": self.location.to_dict(), "reason": self.reason}

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> NotAsked:
        return cls(location=Location.from_dict(payload["location"]), reason=str(payload["reason"]))


@dataclass(frozen=True, kw_only=True, slots=True)
class AnswerFrom:
    """The place whose answer a passage with the same text used (roadmap item 81).

    ``passage`` is that place's label as a prompt names it (its title, and its part when the
    artifact took several calls); ``artifact_id`` tells two places with one title apart.
    ``template`` is true where the two texts are not the same string but read the same once
    numbers and each item's own title are set aside (roadmap item 102); it is serialized only then,
    so an item 81 record reads as it did.
    """

    passage: str
    artifact_id: str
    template: bool = False

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"passage": self.passage, "artifact_id": self.artifact_id}
        if self.template:
            out["template"] = True
        return out

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> AnswerFrom:
        return cls(
            passage=str(payload["passage"]),
            artifact_id=str(payload["artifact_id"]),
            template=bool(payload.get("template", False)),
        )


@dataclass(frozen=True, kw_only=True, slots=True)
class Stopped:
    """A row that stopped asking once quotes were verified in enough places (roadmap item 101).

    ``places`` is the row's stop; ``not_asked`` the passages left unasked. For a per-module stop,
    ``modules`` counts the modules that reached it. Nothing here says what the passages not asked
    hold: they were not read, so nothing about them is claimed.
    """

    places: int
    not_asked: int
    per_module: bool = False
    modules: int = 0

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"places": self.places, "not_asked": self.not_asked}
        if self.per_module:
            payload["per"] = "module"
            payload["modules"] = self.modules
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> Stopped:
        return cls(
            places=int(payload["places"]),
            not_asked=int(payload["not_asked"]),
            per_module=payload.get("per") == "module",
            modules=int(payload.get("modules", 0)),
        )

    def note(self) -> str:
        """The plain count: ``stopped after evidence in 5 places; 40 passage(s) not asked``."""
        if self.per_module:
            where = (
                f"stopped in {self.modules} module(s) after evidence in {self.places} places "
                "in each"
            )
        else:
            where = f"stopped after evidence in {self.places} places"
        return f"{where}; {self.not_asked} passage(s) not asked"


@dataclass(frozen=True, kw_only=True, slots=True)
class CallRecord:
    """What one model call cost and produced. Latency, tokens and model, per SPEC §06."""

    extractor: str
    passage: str
    artifact_id: str
    model: str
    ok: bool
    latency_ms: float | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    thinking_pinned: bool | None = None
    returned: int = 0
    accepted: int = 0
    discarded: int = 0
    error: str | None = None
    #: Answered from the answer store rather than by the host (roadmap item 80). Its latency and
    #: tokens are ``None``: the host did no work for it, so no cost or timing is attributed.
    reused: bool = False
    #: Not asked: this passage's text is identical to an earlier passage's in the same routed row,
    #: and that place's answer was verified and located here (roadmap item 81). No call was made,
    #: so latency and tokens are ``None``; the quotes and their locations are this passage's own.
    answer_from: AnswerFrom | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "extractor": self.extractor,
            "passage": self.passage,
            "artifact_id": self.artifact_id,
            "model": self.model,
            "ok": self.ok,
            "latency_ms": self.latency_ms,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "tokens_reported": self.prompt_tokens is not None or self.completion_tokens is not None,
            "thinking_pinned": self.thinking_pinned,
            "returned": self.returned,
            "accepted": self.accepted,
            "discarded": self.discarded,
            "error": self.error,
            "reused": self.reused,
        }
        if self.answer_from is not None:
            # Present only on a passage that took another's answer, so every record written
            # before item 81, and every asked call since, serializes as it did.
            payload["answer_from"] = self.answer_from.to_dict()
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> CallRecord:
        """The inverse of :meth:`to_dict`. ``tokens_reported`` is recomputed, never read back."""
        return cls(
            extractor=str(payload["extractor"]),
            passage=str(payload["passage"]),
            artifact_id=str(payload["artifact_id"]),
            model=str(payload["model"]),
            ok=bool(payload["ok"]),
            latency_ms=payload.get("latency_ms"),
            prompt_tokens=payload.get("prompt_tokens"),
            completion_tokens=payload.get("completion_tokens"),
            thinking_pinned=payload.get("thinking_pinned"),
            returned=int(payload.get("returned", 0)),
            accepted=int(payload.get("accepted", 0)),
            discarded=int(payload.get("discarded", 0)),
            error=payload.get("error"),
            # Absent from every record written before item 80: those calls were all made.
            reused=bool(payload.get("reused", False)),
            answer_from=(
                AnswerFrom.from_dict(payload["answer_from"]) if payload.get("answer_from") else None
            ),
        )


@dataclass(frozen=True, kw_only=True, slots=True)
class ExtractorResult:
    """What one extractor did over one course, in full."""

    extractor: str
    title: str
    tier: Tier
    state: ResultState
    #: Artifacts opened. Zero is only ever paired with ``NOT_EXAMINED``.
    examined: int
    #: Passages sent to the model. Fewer than ``examined`` when an artifact carried no text, more
    #: when one was long enough to need several calls. A routed row's passage that took an earlier
    #: passage's answer for the same text (item 81) is counted: it was read and answered, not asked.
    passages: int
    #: Passages that came back with a response conforming to the schema.
    answered: int
    evidence: tuple[Evidence, ...] = ()
    discarded: tuple[Discarded, ...] = ()
    failures: tuple[Failure, ...] = ()
    calls: tuple[CallRecord, ...] = ()
    #: Counts computed from the evidence — a verb distribution, a per-module tally. Arithmetic.
    summary: Mapping[str, Any] = field(default_factory=dict)
    #: Tier C only: the question a reviewer is asked, assembled from those counts. Never answered.
    question: str | None = None
    not_examined_because: str | None = None
    #: The exception type, when the extractor could not run because it raised (item 56). Only ever
    #: set with ``NOT_EXAMINED``, so a crash can never read as "no evidence found"; it names the
    #: type alone, because the message can quote course content and stays in the log.
    crashed: str | None = None
    #: Word and PDF files the row's keyword filter did not send (item 95), each with why. Never
    #: counted in ``examined`` or ``passages``: nothing was asked about them.
    not_asked: tuple[NotAsked, ...] = ()
    #: For a row with a scope (item 100): every part of the scope, in its stated order, with how
    #: many items of the course it held that the row searched. Zeros included. Empty for a row
    #: with no scope, which read every passage.
    scope: tuple[tuple[str, int], ...] = ()
    #: For a row with a stop (item 101) that stopped before its last passage: how many passages it
    #: did not ask. ``None`` for a row that asked every passage it had.
    stopped: Stopped | None = None

    @property
    def complete(self) -> bool:
        """True when every passage sent was answered. False is not a result, it is a gap."""
        return self.state is ResultState.EXAMINED and self.answered == self.passages

    @property
    def found_nothing(self) -> bool:
        """True only for the one outcome that may be worded "no evidence found"."""
        return (
            self.state is ResultState.EXAMINED
            and self.complete
            and self.passages > 0
            and not self.evidence
        )

    @property
    def made(self) -> int:
        """Calls the host answered or failed, as against answers reused (item 80) or shared (81)."""
        return sum(1 for call in self.calls if not call.reused and call.answer_from is None)

    @property
    def shared(self) -> int:
        """Passages that took an earlier passage's answer for the same text (item 81). No call."""
        return sum(1 for call in self._sharing(template=False))

    @property
    def shared_texts(self) -> int:
        """How many places' answers were taken by a later passage with the same text (item 81)."""
        return self._sources(template=False)

    @property
    def templated(self) -> int:
        """Passages that took an earlier passage's answer for a text reading the same, numbers and
        titles aside (item 102), every quote checked in its own place. No call."""
        return sum(1 for call in self._sharing(template=True))

    @property
    def templated_texts(self) -> int:
        """How many places' answers were taken by a later templated passage (item 102)."""
        return self._sources(template=True)

    def _sharing(self, *, template: bool) -> Iterable[CallRecord]:
        return (
            call
            for call in self.calls
            if call.answer_from is not None and call.answer_from.template is template
        )

    def _sources(self, *, template: bool) -> int:
        return len(
            {
                (call.answer_from.artifact_id, call.answer_from.passage)
                for call in self._sharing(template=template)
                if call.answer_from is not None
            }
        )

    @property
    def reused(self) -> int:
        """Calls answered from the answer store (item 80). No cost is attributed to them."""
        return sum(1 for call in self.calls if call.reused)

    @property
    def latency_ms(self) -> float:
        return round(sum(call.latency_ms or 0.0 for call in self.calls), 2)

    @property
    def tokens(self) -> int:
        return sum((call.prompt_tokens or 0) + (call.completion_tokens or 0) for call in self.calls)

    def statement(self) -> str:
        """One declarative line of counts. The four outcomes of the module docstring, kept apart."""
        if self.state is ResultState.NOT_EXAMINED:
            because = self.not_examined_because or ""
            return f"{self.extractor}: nothing was examined. {because}".strip()
        if self.passages == 0:
            return (
                f"{self.extractor}: examined {self.examined} artifact(s){self._scope_note()}; none "
                "carried any text, so nothing was sent to the model."
            )
        parts = [f"{self.extractor}: examined {self.examined} artifact(s){self._scope_note()}"]
        parts.append(f"sent {self.passages} passage(s)")
        if self.evidence:
            parts.append(f"verified {len(self.evidence)} quote(s)")
        elif self.complete:
            parts.append("no evidence found")
        else:
            parts.append("no evidence was verified")
        if self.discarded:
            parts.append(f"discarded {len(self.discarded)} unverifiable quote(s)")
        if self.failures:
            parts.append(f"{len(self.failures)} passage(s) could not be read")
        if self.shared:
            parts.append(
                f"asked once for {self.shared + self.shared_texts} passage(s) with the same text "
                f"as another ({self.shared} not asked again)"
            )
        if self.templated:
            parts.append(
                f"asked once for {self.templated + self.templated_texts} passage(s) reading the "
                f"same as another, numbers and titles aside ({self.templated} not asked again)"
            )
        if self.not_asked:
            parts.append(f"{len(self.not_asked)} file(s) not asked: {NO_TERM_MATCHED}")
        if self.stopped is not None:
            parts.append(self.stopped.note())
        return ", ".join(parts) + "."

    def _scope_note(self) -> str:
        """`` in this row's scope (1 syllabus ...)`` for a scoped row (item 100); else empty."""
        return f" in this row's scope ({describe(self.scope)})" if self.scope else ""

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "extractor": self.extractor,
            "title": self.title,
            "tier": self.tier.value,
            "state": self.state.value,
            "examined": self.examined,
            "passages": self.passages,
            "answered": self.answered,
            "complete": self.complete,
            "statement": self.statement(),
            "evidence": [item.to_dict() for item in self.evidence],
            "discarded": [item.to_dict() for item in self.discarded],
            "failures": [item.to_dict() for item in self.failures],
            "calls": [call.to_dict() for call in self.calls],
        }
        if self.summary:
            payload["summary"] = dict(self.summary)
        if self.question is not None:
            payload["question"] = self.question
        if self.not_examined_because is not None:
            payload["not_examined_because"] = self.not_examined_because
        if self.crashed is not None:
            payload["crashed"] = self.crashed
        if self.not_asked:
            # Only when a filter held a file back, so every result written before item 95, and
            # every row that reads no files, serializes as it did.
            payload["not_asked"] = [item.to_dict() for item in self.not_asked]
        if self.scope:
            # Only for a scoped row (item 100), so every other result keeps its bytes.
            payload["scope"] = [{"part": part, "examined": count} for part, count in self.scope]
        if self.stopped is not None:
            # Only for a row that stopped (item 101), so every other result keeps its bytes.
            payload["stopped"] = self.stopped.to_dict()
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> ExtractorResult:
        """The inverse of :meth:`to_dict`. ``complete`` and the statement are recomputed."""
        return cls(
            extractor=str(payload["extractor"]),
            title=str(payload["title"]),
            tier=Tier(payload["tier"]),
            state=ResultState(payload["state"]),
            examined=int(payload["examined"]),
            passages=int(payload["passages"]),
            answered=int(payload["answered"]),
            evidence=tuple(Evidence.from_dict(item) for item in payload.get("evidence", ())),
            discarded=tuple(Discarded.from_dict(item) for item in payload.get("discarded", ())),
            failures=tuple(Failure.from_dict(item) for item in payload.get("failures", ())),
            calls=tuple(CallRecord.from_dict(item) for item in payload.get("calls", ())),
            summary=dict(payload.get("summary") or {}),
            question=payload.get("question"),
            not_examined_because=payload.get("not_examined_because"),
            # Absent from every result stored before item 56, which loads as "did not crash".
            crashed=payload.get("crashed"),
            not_asked=tuple(NotAsked.from_dict(item) for item in payload.get("not_asked") or ()),
            scope=tuple(
                (str(entry["part"]), int(entry["examined"])) for entry in payload.get("scope") or ()
            ),
            stopped=Stopped.from_dict(payload["stopped"]) if payload.get("stopped") else None,
        )


class Corpus:
    """The only way an extractor reaches the course, and therefore the only place counting happens.

    The same structural rule as :class:`sightline.detect.base.Survey`: an artifact cannot be
    obtained without being counted for it. An extractor never touches the
    :class:`~sightline.model.CourseDocument`.
    """

    def __init__(
        self,
        document: CourseDocument,
        extractor: Extractor,
        *,
        budget: int = WORD_BUDGET,
        files: FileSource | None = None,
    ) -> None:
        self._document = document
        self._extractor = extractor
        self._budget = budget
        self._files = files
        self._examined: set[str] = set()
        #: Word and PDF files whose text could not be read, with why (item 94).
        self.unreadable: list[tuple[CourseFile, str]] = []
        #: Word and PDF files the row's keyword filter did not send, with why (item 95).
        self.not_asked: list[tuple[CourseFile, str]] = []
        #: The row's scope (item 100), or ``None`` to read every passage; and what it held.
        self._scope = getattr(extractor, "scope", None)
        self._placement: Placement | None = None
        self._searched: dict[str, set[str]] = {}
        #: The row's stop (item 101), or ``None``; and the passages a ``skip`` held back.
        self._stop = getattr(extractor, "stop", None)
        self.unasked = 0

    @property
    def examined(self) -> int:
        return len(self._examined)

    @property
    def searched(self) -> tuple[tuple[str, int], ...]:
        """Each part of the row's scope with how many items it held that were searched (item 100).

        Empty for a row with no scope. Read after :meth:`passages` has been consumed.
        """
        if self._scope is None:
            return ()
        return tuple((part, len(self._searched.get(part, ()))) for part in self._scope.parts)

    def describe_scope(self) -> str:
        """The scope searched, as a plain statement of counts; empty for a row with no scope."""
        return describe(self.searched)

    def _part(self, artifact: Artifact) -> str | None:
        """The part of the row's scope that holds ``artifact``, or ``None`` outside it (item 100).

        A row with no scope holds everything, under no part.
        """
        if self._scope is None:
            return ""
        return self.placement.part(artifact, self._scope)

    @property
    def placement(self) -> Placement:
        """Which items sit at each place in the course, worked out once per corpus."""
        if self._placement is None:
            self._placement = Placement(self._document)
        return self._placement

    def _read(self, artifact: Artifact, part: str) -> None:
        """Count ``artifact`` as examined, and under its scope part for a scoped row."""
        self._examined.add(artifact.id)
        if part:
            self._searched.setdefault(part, set()).add(artifact.id)

    def passages(self, *, skip: Callable[[Artifact], bool] | None = None) -> Iterator[Passage]:
        """Every passage of every artifact this extractor reads, in the document's own order.

        A row with a scope (item 100) reads only the artifacts inside it; the others are not
        opened, not counted as examined and not listed. :attr:`searched` says what the scope held.

        A row with a stop (item 101) reads in the likely-first order instead
        (:func:`sightline.extract.scope.likely_first`), and ``skip`` is asked before each passage
        whether its artifact is still wanted. It is asked lazily, after the caller has done with
        the passage before, so a caller's count of places can end the reading. A passage skipped is
        counted in :attr:`unasked` and its artifact is not counted as examined unless an earlier
        passage of it was read.
        """
        self._searched = {}
        self.unasked = 0
        if self._stop is not None or skip is not None:
            yield from self._likely_first(skip)
            return
        wanted = set(self._extractor.kinds)
        for artifact in self._document.bodies():
            if artifact.kind not in wanted:
                continue
            part = self._part(artifact)
            if part is None:
                continue
            self._read(artifact, part)
            yield from passages_for(artifact, budget=self._budget)
        if getattr(self._extractor, "documents", False):
            yield from self._document_passages()

    def _likely_first(self, skip: Callable[[Artifact], bool] | None) -> Iterator[Passage]:
        """What :meth:`passages` yields, in the likely-first order, asking ``skip`` (item 101)."""
        wanted = set(self._extractor.kinds)
        entries: list[tuple[Artifact, str, list[Passage]]] = []
        for artifact in self._document.bodies():
            if artifact.kind not in wanted:
                continue
            part = self._part(artifact)
            if part is None:
                continue
            entries.append((artifact, part, list(passages_for(artifact, budget=self._budget))))
        if getattr(self._extractor, "documents", False):
            entries.extend(self._document_entries())
        placement = self.placement
        ranked = sorted(
            enumerate(entries), key=lambda pair: (likely_first(pair[1][0], placement), pair[0])
        )
        for _, (artifact, part, items) in ranked:
            if not items:
                # An item with no text: opened, as the course order reads it, unless skipped.
                if skip is None or not skip(artifact):
                    self._read(artifact, part)
                continue
            for passage in items:
                if skip is not None and skip(artifact):
                    self.unasked += 1
                    continue
                self._read(artifact, part)
                yield passage

    def _document_passages(self) -> Iterator[Passage]:
        """Each Word and PDF file's passages in course order; see :meth:`_document_entries`."""
        for item, part, items in self._document_entries():
            self._read(item, part)
            yield from items

    def _document_entries(self) -> Iterator[tuple[CourseFile, str, list[Passage]]]:
        """The text of each Word and PDF file, for a row that reads documents (items 94 and 95).

        No bytes at all — a bundle, or a course acquired without its export — reads every such file
        as not acquired, each named, which is a different fact from a file that held nothing.

        A row with terms (item 95) is sent a file only if its name or its text matches one of them
        (:mod:`sightline.extract.terms`); any other readable file is recorded as not asked. A file
        whose text could not be read is recorded as unreadable whatever its name: what its text
        would have matched is not known, so "no term matched" would claim more than was read.

        A row with a scope (item 100) reads only the files inside it, before any term is tried: a
        file outside it is neither read nor listed as not asked, because it was never the row's.
        """
        self.unreadable = []
        self.not_asked = []
        pattern = pattern_for(tuple(getattr(self._extractor, "terms", ())))
        for item in self._document.files:
            if item.extension not in TEXT_EXTENSIONS:
                continue
            part = self._part(item)
            if part is None:
                # Outside the row's scope (item 100): not read, not listed, not counted.
                continue
            text = file_text(self._files, item)
            if not text.readable:
                self._read(item, part)
                self.unreadable.append((item, text.reason or "its text could not be read"))
                continue
            if pattern is not None and not (
                pattern.search(fold(f"{item.title} {item.filename}"))
                or pattern.search(fold("\n".join(line.text for line in text.lines)))
            ):
                self.not_asked.append((item, NO_TERM_MATCHED))
                continue
            lines = [(line.text, line.kind == HEADING) for line in text.lines]
            yield item, part, list(passages_for_lines(item, lines, budget=self._budget))

    def location(self, artifact: Artifact, *, within: str | None, line: int | None) -> Location:
        return Location(
            artifact_id=artifact.id,
            artifact_kind=artifact.kind,
            title=artifact.title,
            canvas_path=artifact.canvas_path,
            link_exact=artifact.link_exact,
            within=within,
            line=line,
        )

    def examinations(self) -> tuple[Examination, ...]:
        found = []
        for name in self._extractor.collections:
            entry = self._document.examination(name)
            if entry is not None:
                found.append(entry)
        return tuple(found)

    def explained_empty(self) -> str | None:
        """Acquisition's explanation for a zero count, or ``None`` when nothing explains it.

        The same three cases as :meth:`sightline.detect.base.Detector._explained_empty`, and the
        same refusal: a collection acquisition read successfully, paired with an extractor that
        opened none of it, explains nothing and must not be reported as an absence.
        """
        records = self.examinations()
        if not records:
            return None
        unusable = [entry for entry in records if not entry.usable]
        if unusable:
            entry = unusable[0]
            return (
                f"The {entry.collection} collection was not readable ({entry.state.value}): "
                f"{entry.detail}"
            )
        if any(entry.state is not ExaminationState.EMPTY for entry in records):
            return None
        names = ", ".join(entry.collection for entry in records)
        return f"The course holds nothing in {names}, so there was nothing to examine."


#: Each file source's documents already read, by file id: a course's files are read once however
#: many routed rows read them (item 95). Weakly keyed, so it lives exactly as long as the source.
_TEXTS: weakref.WeakKeyDictionary[Any, MutableMapping[str, DocumentText]] = (
    weakref.WeakKeyDictionary()
)


def file_text(files: FileSource | None, item: CourseFile) -> DocumentText:
    """The text of one Word or PDF file from ``files``, read once per source and kept with it."""
    if files is None:
        return document_text(None, item.extension)
    try:
        cache = _TEXTS.setdefault(files, {})
    except TypeError:  # a source that cannot be weakly referenced is read every time
        return document_text(files.read(item), item.extension)
    text = cache.get(item.id)
    if text is None:
        text = cache[item.id] = document_text(files.read(item), item.extension)
    return text


class Extractor:
    """Base class for the model-backed extractors. A subclass declares; it does not orchestrate.

    Five declarations and at most three small hooks. The loop — passage, call, parse, verify,
    discard, record — lives in :mod:`sightline.extract.runner` and is the same for every extractor,
    because it is the loop the quote verification sits in and there must be exactly one of it.
    """

    #: ``E01``. Stable; everything downstream keys on it.
    id: ClassVar[str] = ""
    #: What this extractor looks for, in a sentence a non-programmer can check.
    title: ClassVar[str] = ""
    tier: ClassVar[Tier] = Tier.B
    #: Acquisition collections read, for explaining a zero count. Derived from :attr:`kinds` at
    #: class-definition time unless declared, because a subclass that narrows its kinds and forgets
    #: its collections would explain a zero count with a record about a collection it never reads.
    collections: ClassVar[tuple[str, ...]] = ()
    #: Artifact kinds sent to the model.
    kinds: ClassVar[tuple[ArtifactKind, ...]] = BODY_KINDS
    #: The extraction question, in the words that reach the prompt. One near-objective question:
    #: "find every sentence that…". Never "assess", never "how well", never "rate".
    ask: ClassVar[str] = ""
    #: The question-check ids a routed row asks beside its criterion (item 86). Empty for every
    #: extractor but a :class:`~sightline.extract.runner.RowExtractor` whose row has some; it
    #: decides the response schema sent and enforced.
    checks: tuple[str, ...] = ()
    #: Whether the corpus also yields the text of Word and PDF files (item 94). False for every
    #: extractor but a routed row whose request says so.
    documents: bool = False
    #: The keyword terms a file's name or text must match to be sent (item 95). Empty sends every
    #: Word and PDF file, when :attr:`documents` is set at all.
    terms: tuple[str, ...] = ()
    #: The kinds of item and the places the corpus yields (item 100), a
    #: :class:`~sightline.rubric.pack.Scope`; ``None`` yields every passage, as for every extractor
    #: but a routed row whose pack scopes it.
    scope: Any = None
    #: When the pass stops asking (item 101), a :class:`~sightline.rubric.pack.Stop`; ``None`` asks
    #: every passage, as for every extractor but a routed row whose pack gives it a stop.
    stop: Any = None

    def __init_subclass__(cls, *, abstract: bool = False, register: bool = True, **kw: Any) -> None:
        super().__init_subclass__(**kw)
        if abstract:
            return
        if "accept" in cls.__dict__:
            raise TypeError(
                f"{cls.__name__} overrides accept(). It is final: it is the string match that "
                "stands between a model and a fabricated quote (SPEC §11), and an extractor that "
                "can relax its own verification is an extractor that can be written to pass. "
                "Compute from the verified quote in annotate() instead."
            )
        if not cls.__dict__.get("collections") and cls.kinds:
            cls.collections = tuple(
                dict.fromkeys(COLLECTION_OF[kind] for kind in cls.kinds if kind in COLLECTION_OF)
            )
        for attribute in ("id", "title", "collections", "kinds", "ask"):
            if not getattr(cls, attribute, None):
                raise TypeError(f"{cls.__name__} must declare {attribute}.")
        if cls.tier in (Tier.A, Tier.D):
            raise TypeError(
                f"{cls.__name__} declares tier {cls.tier.value}. Extraction is tier B or C: tier A "
                "is computed by a parser and tier D is not in the artifacts at all, and asking a "
                "model about a tier D criterion is how a fabrication gets in."
            )
        if register:
            _register(cls)

    # -- hooks --------------------------------------------------------------------------------

    def annotate(self, quote: str, passage: Passage) -> Mapping[str, Any]:
        """Anything computed from a verified quote, in code. Default: nothing."""
        return {}

    def summarise(self, evidence: Sequence[Evidence]) -> Mapping[str, Any]:
        """Counts over the verified evidence. Arithmetic only. Default: nothing."""
        return {}

    def question_for(self, evidence: Sequence[Evidence], summary: Mapping[str, Any]) -> str | None:
        """The question a Tier C row puts to a reviewer, assembled from the counts.

        It ends in a question mark and proposes nothing. A Tier C extractor that returned a
        statement about the course would be issuing the verdict the tier exists to withhold.
        """
        return None

    # -- the one thing a subclass may not do --------------------------------------------------

    def accept(self, finding: RawFinding, passage: Passage) -> Match | None:
        """Verify one returned quote against the passage. **Final** — see
        :meth:`__init_subclass__`.

        It lives on the class rather than in the runner so that the one line standing between a
        model and a fabricated quote is named, in one place, in the language of the interface. A
        subclass cannot replace it: an extractor that could relax its own verification is an
        extractor that could be written to pass, which is the whole of SPEC §11's quote-fabrication
        risk arriving through the back door.
        """
        return verify(finding.quote, passage.text, normalized_source=passage.normalized)


def prompt_for(
    extractor: Extractor, passage: Passage, *, ask: str | None = None
) -> list[dict[str, str]]:
    """The messages for one passage. The rules are stated once, here, for every extractor.

    Three things every prompt says, because each of them is a failure mode measured or recorded:
    quote exactly (a paraphrase is discarded by verification and the call is wasted), return an
    empty list when there is nothing (abstention has to be as easy as a finding), and do not rate
    anything (there is no field for it, and a model that tries produces a schema violation).
    """
    kind = passage.artifact.kind.value.replace("_", " ")
    header = f"{passage.label} — a course {kind}"
    if passage.artifact.module_path:
        header += f", in {' › '.join(passage.artifact.module_path)}"
    system = (
        "You locate passages inside one document. You never summarise, never rate, never "
        "evaluate, never explain, and never write prose. You answer with JSON and nothing else."
    )
    user = (
        f"Document: {header}\n\n"
        "---\n"
        f"{passage.text}\n"
        "---\n\n"
        f"{ask or extractor.ask}\n\n"
        "Rules:\n"
        "- Quote exactly as written above, character for character. Do not paraphrase, do not "
        "shorten, do not join two separate sentences together, do not correct anything.\n"
        "- Only quote text that appears in the document above.\n"
        "- Include a passage only if the passage itself says what is asked for. A passage that "
        "mentions the subject without saying it is not one of these.\n"
        '- Give each quote a short "location" naming where in this document you found it.\n'
        "- Most documents contain none of this. If this one contains none, return "
        '{"findings": []}. An empty list is a complete and expected answer.\n'
        "- Do not rate, score or judge anything. There is no field for it."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# ---------------------------------------------------------------------------------------------
# Registry — the same shape as the detector registry, for the same reason: defining an extractor
# registers it, so there is no second list to forget.
# ---------------------------------------------------------------------------------------------

_REGISTRY: dict[str, type[Extractor]] = {}


def _register(cls: type[Extractor]) -> type[Extractor]:
    existing = _REGISTRY.get(cls.id)
    if existing is not None and existing is not cls and existing.__qualname__ != cls.__qualname__:
        raise TypeError(
            f"two extractors claim the id {cls.id}: {existing.__module__}.{existing.__qualname__} "
            f"and {cls.__module__}.{cls.__qualname__}. Ids are what evidence is keyed on."
        )
    _REGISTRY[cls.id] = cls
    return cls


@contextmanager
def registry_snapshot() -> Iterator[None]:
    """Put the registry back on the way out, for anything defining an extractor for a moment."""
    saved = dict(_REGISTRY)
    try:
        yield
    finally:
        _REGISTRY.clear()
        _REGISTRY.update(saved)


def registry() -> Mapping[str, type[Extractor]]:
    return dict(sorted(_REGISTRY.items()))


def extractors() -> tuple[Extractor, ...]:
    """One instance of every registered extractor, in id order."""
    return tuple(cls() for cls in registry().values())


__all__ = [
    "BODY_KINDS",
    "COLLECTION_OF",
    "DISCARD_EXCERPT",
    "AnswerFrom",
    "CallRecord",
    "Corpus",
    "Discarded",
    "Evidence",
    "Extractor",
    "ExtractorResult",
    "Failure",
    "FailureKind",
    "NotAsked",
    "Stopped",
    "extractors",
    "file_text",
    "prompt_for",
    "registry",
    "registry_snapshot",
]
