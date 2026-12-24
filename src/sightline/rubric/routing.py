"""The routing contract: which rubric rows the extraction layer is asked about, and what it is told.

**This module defines an interface and implements no extraction.** Roadmap item 10 builds the
extraction layer against what is here; nothing in this file calls a model, and nothing in it may.
What it owns is the rule for *which* rows need one and the shape of the request handed over, so
that item 10 can be written without re-deciding either.

**Why a row needs extraction at all.** A pack with no bindings is normal, not broken: binding is an
optimization, not a prerequisite, and a freshly imported third-party instrument has none. Those
rows still owe the reviewer evidence, and an extraction-only row breaks no rule of this project —
it carries verbatim quotes with locations, verified against the source before acceptance, and the
determinacy tiers already keep that evidence linguistically and visually distinct from Tier A
arithmetic. What it must never do is read as satisfied.

THE RULE, stated once (:func:`routes_to_extraction`)
----------------------------------------------------

=============================  =========================  ===================================
Tier                           Coverage                   Routes?
=============================  =========================  ===================================
A                              deterministic              **no** — the arithmetic answered it
A                              no binding, or pending      yes — nothing else can answer it
B                              any                         yes — Tier B *is* located evidence
C                              any                         yes — context for a human's question
D                              any                        **no** — not in the artifacts at all
=============================  =========================  ===================================

Tier B and Tier C route regardless of their bindings, and that is not a redundancy. A Tier B row's
deliverable is a quote a reviewer can search the page for; counts alone do not discharge it. A Tier
C row's deliverable is the context behind a question, and it stays at ``No Response`` whatever comes
back. Tier D never routes: a criterion about testing on physical devices is not in the course
artifacts, and asking a model about it is how a fabrication gets in.

**What the request does and does not carry.** It carries the row's code, the criterion text as
written on the instrument, the tier, and the reason it is being asked. It carries no rating, no
proposed rating, no band and no score, because there is no field here in which a model could put
one. :attr:`ExtractionRequest.expects` states the same thing in the words that go into a prompt.

**Search guidance** (roadmap item 87). A pack row may carry up to three short lines on what counts
for it and what does not (:class:`~sightline.rubric.pack.Guidance`), and the request carries them
only when the pack switches them on. The row pass appends them to its ask under
:data:`GUIDANCE_LABEL`. A request with none carries an empty tuple, serializes without the key, and
prompts exactly as a request did before guidance existed.

**Which Word and PDF files a row reads** (roadmap item 95). A pack row may carry a document filter
(:class:`~sightline.rubric.pack.DocumentTerms`): keyword terms a file's name or text must match for
the file to reach the row's pass, or ``filter: false`` for every file.
:attr:`ExtractionRequest.documents` says whether the row reads files at all and
:attr:`ExtractionRequest.terms` which terms choose them (none: every file). The terms never reach a
prompt. A row bound to a locating capability (item 94) with no filter of its own reads every file,
as it did before item 95; any other row with none reads no files.

**Which kinds of item and which places a row reads** (roadmap item 100). A pack row may carry a
scope (:class:`~sightline.rubric.pack.Scope`): the kinds of item and the module positions its
evidence lives in. :attr:`ExtractionRequest.scope` carries it, and the row pass asks only passages
inside it. A row with none reads every passage, and its request serializes without the key. The
scope never reaches a prompt.

**When a presence row stops asking** (roadmap item 101). A pack row may carry ``stop_after``
(:class:`~sightline.rubric.pack.Stop`): its pass asks in a fixed likely-first order and stops once
quotes are verified in that many places. :attr:`ExtractionRequest.stop` carries it; a row with none
asks every passage, and its request serializes without the key. The stop never reaches a prompt.

**A row's question checks travel with it** (roadmap item 86). A pack row may carry a checklist
(:class:`sightline.rubric.pack.Check`); its *question* checks are narrow questions the row pass puts
to each passage beside the criterion, and :attr:`ExtractionRequest.checks` carries them as
``(id, question)`` pairs. The model answers a question check the only way it answers anything: by
quoting, and by naming which checks a quote answers. Still no field for a rating. A request for a
row with no question checks serializes exactly as it did before the field existed.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ..detect.base import Tier
from .pack import Scope, Stop
from .states import Coverage

#: Capabilities whose detector *locates* what a criterion asks for (roadmap item 94). A Tier B row
#: bound only to these reads Sufficiently Present when its detector locates something, and its row
#: pass also reads the text of the course's Word and PDF files. Item 95 lets every row read them,
#: through a document filter in its pack; a locating row with none reads every file.
LOCATING_CAPABILITIES: frozenset[str] = frozenset({"objectives_stated"})

#: What a locating row may bind beside its locating capability (roadmap item 104): GSOV 9 asks what
#: the syllabus features, so it binds whether there is a syllabus too. A companion's observations
#: are priced on the row as on any other, and the row reads clean only where it recorded none. A
#: row binding anything else beside a locating capability is not a locating row.
LOCATING_COMPANIONS: frozenset[str] = frozenset({"syllabus_presence"})


def locates(tier: Tier, bindings: Iterable[str]) -> bool:
    """Whether a row is a locating row (items 94 and 104): Tier B, bound to a locating capability,
    and to nothing else but a companion of one."""
    tags = frozenset(bindings)
    return (
        tier is Tier.B
        and bool(tags & LOCATING_CAPABILITIES)
        and tags <= LOCATING_CAPABILITIES | LOCATING_COMPANIONS
    )


#: A criterion asking about a module's objectives rather than the course's names the module first:
#: COAL 2 reads "Module objectives are clearly articulated...", COAL 1 and RSI 1 "Course
#: objectives...".
_MODULE_LEVEL = re.compile(r"^\W*(?:module|unit|week|lesson)\b", re.IGNORECASE)

#: GSOV 9 reads "Syllabus features ... course objectives prominently": it names the syllabus first,
#: and an objective stated anywhere else is not its evidence (roadmap item 104).
_SYLLABUS_LEVEL = re.compile(r"^\W*syllabus\b", re.IGNORECASE)


def located_level(text: str) -> str:
    """The level of stated objective a locating row asks about, read off its own first word.

    ``"module"`` for a criterion that opens by naming a module (or unit, week or lesson),
    ``"syllabus"`` for one that opens by naming the syllabus, and ``"course"`` otherwise. What D48
    locates elsewhere is not this row's evidence.
    """
    if _SYLLABUS_LEVEL.match(text or ""):
        return "syllabus"
    return "module" if _MODULE_LEVEL.match(text or "") else "course"


def reads_documents(row: Any, documents: Any = None) -> bool:
    """Whether a routed row's pass reads Word and PDF text as well as bodies (items 94 and 95).

    ``documents`` is the row's :class:`~sightline.rubric.pack.DocumentTerms`, or ``None``. A row
    with one reads files; a row with none reads them only when bound to a locating capability.
    """
    if documents is not None:
        return True
    return any(tag in LOCATING_CAPABILITIES for tag in getattr(row, "bindings", ()))


def _reads_files(row: Any, documents: Any, scope: Scope | None) -> bool:
    """Whether a row reads files: as :func:`reads_documents`, or its scope names them (item 100).

    A scope naming ``document`` is a statement that the row's evidence lives in files, and one
    naming ``syllabus`` takes in a syllabus posted as a file, so either reads the files in its scope
    when the row has no terms of its own.
    """
    if reads_documents(row, documents):
        return True
    return scope is not None and bool({"document", "syllabus"} & set(scope.kinds))


#: What an extractor is asked for, per tier, in the words that reach a prompt. There is no entry
#: for a rating because a rating is never asked for.
EXPECTATIONS: dict[Tier, str] = {
    Tier.A: (
        "Passages in the course that bear on this criterion, each quoted verbatim with its "
        "location. No parser established this row, so quotes are the only evidence available for "
        "it. Return an empty list if there are none; an empty list is a valid and expected answer."
    ),
    Tier.B: (
        "Passages in the course that bear on this criterion, each quoted verbatim with its "
        "location. Locate and quote; do not summarise, do not rate, and do not write prose. "
        "Return an empty list if there are none; an empty list is a valid and expected answer."
    ),
    Tier.C: (
        "The context a reviewer needs to answer this for themselves: the relevant passages quoted "
        "verbatim with their locations, and the counts that describe their distribution. This row "
        "stays at the instrument's default rating whatever comes back, so do not propose one."
    ),
}


#: The fixed label a row's search guidance follows in the row pass's ask (item 87). One label for
#: every row and every pack, so a prompt test can find it and a change to it is a prompt change.
GUIDANCE_LABEL = "What counts for this criterion, and what does not:"


class RoutingContractError(ValueError):
    """An extraction request was asked for a row that must not be routed."""


def routes_to_extraction(tier: Tier, coverage: Coverage) -> bool:
    """Whether a row goes to the extraction layer. The single statement of the rule above."""
    if tier is Tier.D:
        return False
    if tier in (Tier.B, Tier.C):
        return True
    return coverage is not Coverage.DETERMINISTIC


def routing_reason(tier: Tier, coverage: Coverage) -> str:
    """Why this row is being routed, in a sentence that can be shown to a reviewer.

    Stated per *state* rather than per row, because the three coverage states are the thing this
    must not blur: a row with no binding and a row whose detector is not written yet are both
    routed, and they are routed for different reasons that a reviewer should be able to tell apart.
    """
    if tier is Tier.C:
        return (
            "This criterion is a pedagogical judgement. Context is assembled for a human to decide "
            "on; no rating is proposed for it."
        )
    if tier is Tier.B:
        return (
            "This criterion is answered by a passage of the course rather than by a count, so the "
            "evidence for it is located and quoted."
        )
    if coverage is Coverage.NO_DETERMINISTIC_COVERAGE:
        return (
            "No capability is bound to this row of the instrument, so nothing computed bears on "
            "it. Its evidence is located and quoted instead. This is the ordinary state for an "
            "instrument Sightline does not ship a mapping for and it is not a fault in the rubric."
        )
    if coverage is Coverage.NOT_YET_IMPLEMENTED:
        return (
            "This row is bound to a capability no detector implements yet, so nothing computed "
            "bears on it in this build. Its evidence is located and quoted instead."
        )
    return "This row is routed for located evidence."


@dataclass(frozen=True, kw_only=True, slots=True)
class ExtractionRequest:
    """One row handed to the extraction layer. The interface roadmap item 10 implements against.

    Note what is absent: no rating, no proposed rating, no band, no score, no confidence. A model
    is asked where something is, never what it is worth.
    """

    #: The rubric row's code. The key everything downstream joins on, never a position.
    criterion: str
    section: str
    #: The criterion as written on the instrument, verbatim. What the extractor is searching for.
    text: str
    tier: Tier
    coverage: Coverage
    #: Why this row is being asked about, in a sentence a reviewer can read.
    reason: str
    #: What the extractor must return, in the words that reach the prompt.
    expects: str
    #: The row's search guidance lines, when its pack switches them on (item 87); else empty.
    guidance: tuple[str, ...] = ()
    #: The row's question checks (item 86), as ``(id, question)`` in checklist order. Empty for a
    #: row with none, which is every row of a pack without a checklist.
    checks: tuple[tuple[str, str], ...] = ()
    #: Whether the row pass reads the text of Word and PDF files as passages too (item 94).
    documents: bool = False
    #: The keyword terms that choose which of those files the row reads (item 95): a file is sent
    #: only if its name or text matches one. Empty sends every file. Never reaches a prompt.
    terms: tuple[str, ...] = ()
    #: The kinds of item and the places in the course the row pass reads (item 100). ``None``
    #: reads every passage, as every row did before item 100. Never reaches a prompt.
    scope: Scope | None = None
    #: When the row pass stops asking (item 101): once quotes are verified in that many places,
    #: per module where it says so. ``None`` asks every passage. Never reaches a prompt.
    stop: Stop | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "criterion": self.criterion,
            "section": self.section,
            "text": self.text,
            "tier": self.tier.value,
            "coverage": self.coverage.value,
            "reason": self.reason,
            "expects": self.expects,
        }
        # Written only when there is some, so a request without guidance serializes as one did
        # before the field existed and a recorded review file keeps its bytes.
        if self.guidance:
            payload["guidance"] = list(self.guidance)
        if self.checks:
            # Only when there are any, so a request for a row without a checklist, and every
            # review file recorded before item 86, reads byte for byte as it did.
            payload["checks"] = [{"id": key, "question": text} for key, text in self.checks]
        if self.documents:
            # Only when true, for the same reason: every other request keeps its bytes.
            payload["documents"] = True
        if self.terms:
            payload["terms"] = list(self.terms)
        if self.scope is not None:
            # Only for a scoped row, so an unscoped request keeps its bytes (item 100).
            payload["scope"] = self.scope.to_dict()
        if self.stop is not None:
            # Only for a row with a stop, so every other request keeps its bytes (item 101).
            payload["stop_after"] = self.stop.to_dict()
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> ExtractionRequest:
        """Rebuild a request from its own serialization. Kept beside :meth:`to_dict` on purpose.

        A recorded request outlives the process that made it — roadmap item 11 writes the
        disagreement set to a file and item 18 re-runs it later, possibly on another day. The
        inverse therefore has to live next to the forward direction: a field added to this class
        and to ``to_dict`` while the reader sits in another module is a field that silently stops
        round-tripping, and the subset item 18 re-runs quietly becomes a different subset. The
        suite asserts the pair covers every field of the dataclass.
        """
        return cls(
            criterion=str(payload["criterion"]),
            section=str(payload["section"]),
            text=str(payload["text"]),
            tier=Tier(payload["tier"]),
            coverage=Coverage(payload["coverage"]),
            reason=str(payload["reason"]),
            expects=str(payload["expects"]),
            checks=tuple(
                (str(entry["id"]), str(entry["question"])) for entry in payload.get("checks") or ()
            ),
            guidance=tuple(str(line) for line in payload.get("guidance") or ()),
            documents=bool(payload.get("documents", False)),
            terms=tuple(str(term) for term in payload.get("terms") or ()),
            scope=Scope.from_dict(payload["scope"]) if payload.get("scope") else None,
            stop=(
                Stop.from_dict(payload["stop_after"])
                if payload.get("stop_after") is not None
                else None
            ),
        )


def questions_of(pack: Any) -> dict[str, tuple[tuple[str, str], ...]]:
    """Each row's question checks, by row code, for :func:`manifest` (item 86).

    Takes a :class:`~sightline.rubric.pack.RubricPack` structurally. Rows with none are absent.
    """
    out: dict[str, tuple[tuple[str, str], ...]] = {}
    for criterion in pack.criteria:
        asked = tuple((check.id, check.question) for check in criterion.questions)
        if asked:
            out[criterion.code] = asked
    return out


def extraction_request(
    row: Any,
    *,
    checks: Sequence[tuple[str, str]] = (),
    guidance: Sequence[str] = (),
    documents: Any = None,
    scope: Scope | None = None,
    stop: Stop | None = None,
) -> ExtractionRequest:
    """Build the request for one projected row.

    Takes a :class:`~sightline.rubric.project.RowResult` structurally rather than by import, so
    this module stays the lower layer and the projection depends on it and not the other way
    round. ``checks`` is the row's question checks (:func:`questions_of`). ``guidance`` is the
    row's switched-on search guidance, from
    :meth:`~sightline.rubric.pack.RubricPack.sent_guidance`; a projected row does not carry it.
    ``documents`` is the row's document filter (item 95), from
    :meth:`~sightline.rubric.pack.RubricPack.document_terms`, or ``None``. ``scope`` is the row's
    scope (item 100), from :meth:`~sightline.rubric.pack.RubricPack.scopes`, or ``None``. ``stop``
    is the row's stop (item 101), from :meth:`~sightline.rubric.pack.RubricPack.stops`, or ``None``.
    """
    if not routes_to_extraction(row.tier, row.coverage):
        raise RoutingContractError(
            f"{row.code} is tier {row.tier.value} with {row.coverage.value} coverage, which the "
            "routing contract does not route. Asking a model about a row the artifacts cannot "
            "answer is how a fabrication gets in."
        )
    return ExtractionRequest(
        criterion=row.code,
        section=row.section,
        text=row.text,
        tier=row.tier,
        coverage=row.coverage,
        reason=routing_reason(row.tier, row.coverage),
        expects=EXPECTATIONS[row.tier],
        guidance=tuple(guidance),
        checks=tuple((str(key), str(text)) for key, text in checks),
        documents=_reads_files(row, documents, scope),
        terms=tuple(documents.sent) if documents is not None else (),
        scope=scope,
        stop=stop,
    )


def extraction_requests(
    rows: Iterable[Any],
    *,
    questions: Mapping[str, Sequence[tuple[str, str]]] | None = None,
    guidance: Mapping[str, Sequence[str]] | None = None,
    documents: Mapping[str, Any] | None = None,
    scopes: Mapping[str, Scope] | None = None,
    stops: Mapping[str, Stop] | None = None,
) -> tuple[ExtractionRequest, ...]:
    """Requests for every row the contract routes, in the order the rows were given."""
    asked = questions or {}
    lines = guidance or {}
    files = documents or {}
    scoped = scopes or {}
    stopping = stops or {}
    return tuple(
        extraction_request(
            row,
            checks=asked.get(row.code, ()),
            guidance=lines.get(row.code, ()),
            documents=files.get(row.code),
            scope=scoped.get(row.code),
            stop=stopping.get(row.code),
        )
        for row in rows
        if routes_to_extraction(row.tier, row.coverage)
    )


@dataclass(frozen=True, kw_only=True, slots=True)
class RoutingManifest:
    """What was routed and what was not, as a checkable artifact rather than a side effect."""

    requests: tuple[ExtractionRequest, ...]
    #: Codes of rows the contract did not route, with the reason each was held back.
    withheld: tuple[tuple[str, str], ...] = ()

    def statement(self) -> str:
        by_tier: dict[str, int] = {}
        for request in self.requests:
            by_tier[request.tier.value] = by_tier.get(request.tier.value, 0) + 1
        breakdown = ", ".join(f"{count} tier {tier}" for tier, count in sorted(by_tier.items()))
        head = f"{len(self.requests)} row(s) routed for located evidence"
        if breakdown:
            head += f" ({breakdown})"
        return f"{head}; {len(self.withheld)} row(s) not routed."

    def to_dict(self) -> dict[str, Any]:
        return {
            "statement": self.statement(),
            "requests": [request.to_dict() for request in self.requests],
            "withheld": [{"criterion": code, "reason": reason} for code, reason in self.withheld],
        }


def manifest(
    rows: Sequence[Any],
    *,
    questions: Mapping[str, Sequence[tuple[str, str]]] | None = None,
    guidance: Mapping[str, Sequence[str]] | None = None,
    documents: Mapping[str, Any] | None = None,
    scopes: Mapping[str, Scope] | None = None,
    stops: Mapping[str, Stop] | None = None,
) -> RoutingManifest:
    """Every row split into routed and withheld, each withheld row carrying why.

    ``questions`` is :func:`questions_of` the pack: each routed row's question checks go into its
    request. A withheld row's are not asked, and its checklist says so. ``guidance`` maps a row
    code to its switched-on search guidance (item 87); a withheld row's is never read, since
    nothing asks about that row. ``documents`` maps a row code to its document filter (item 95),
    :meth:`~sightline.rubric.pack.RubricPack.document_terms`. ``scopes`` maps a row code to its
    scope (item 100), :meth:`~sightline.rubric.pack.RubricPack.scopes`. ``stops`` maps a row code
    to its stop (item 101), :meth:`~sightline.rubric.pack.RubricPack.stops`.
    """
    asked = questions or {}
    lines = guidance or {}
    files = documents or {}
    scoped = scopes or {}
    stopping = stops or {}
    routed: list[ExtractionRequest] = []
    withheld: list[tuple[str, str]] = []
    for row in rows:
        if routes_to_extraction(row.tier, row.coverage):
            routed.append(
                extraction_request(
                    row,
                    checks=asked.get(row.code, ()),
                    guidance=lines.get(row.code, ()),
                    documents=files.get(row.code),
                    scope=scoped.get(row.code),
                    stop=stopping.get(row.code),
                )
            )
        elif row.tier is Tier.D:
            withheld.append(
                (
                    row.code,
                    "Not determinable from course artifacts, so there is nothing in them to quote.",
                )
            )
        else:
            withheld.append(
                (
                    row.code,
                    "Established by a parser: the counts and locations are computed, and a quote "
                    "would add nothing a reviewer cannot already check.",
                )
            )
    return RoutingManifest(requests=tuple(routed), withheld=tuple(withheld))


__all__ = [
    "EXPECTATIONS",
    "GUIDANCE_LABEL",
    "LOCATING_CAPABILITIES",
    "LOCATING_COMPANIONS",
    "ExtractionRequest",
    "RoutingContractError",
    "RoutingManifest",
    "extraction_request",
    "extraction_requests",
    "manifest",
    "located_level",
    "locates",
    "questions_of",
    "reads_documents",
    "routes_to_extraction",
    "routing_reason",
]
