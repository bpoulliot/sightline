"""The harness both prompt test sets share: ask a set, keep spans, score, report counts.

See the package docstring for what the sets are. This module knows nothing about where a set's
passages came from; :mod:`.synthetic` and :mod:`.pilot` build a :class:`PromptSet` and everything
after that is the same code.

**What "kept", "lost" and "gained" mean** (item 33's and item 68's rule). A quote is a span of one
passage: the passage's key and the start and end offsets of the verified quote in the passage's
text, located by :func:`sightline.extract.verify.verify`. The model's stated location is never
read. Against a reference, per row:

* a reference quote is **kept** when the candidate has a quote in the same passage whose span
  overlaps it, and **lost** when it has none;
* a candidate quote is **gained** when it overlaps no reference quote in its passage.

Spans that only touch (one ends where the other starts) do not overlap. A quote whose text occurs
twice in one passage is located at its first occurrence, as item 68's harness located it; the
runner's evidence carries the text and not the offset.

**The two reference runs' disagreement** is the same comparison with reference run 2 as the
candidate and run 1 as the reference. It is printed beside every candidate's figures because a
difference smaller than it is not evidence of anything (item 10: the host is not deterministic).

**The rule** (:func:`beyond`; items 87 and 103 judged by it). A run is *beyond* the reference
runs' disagreement on a row when it loses more of run 1's quotes than run 2 does, or more of run
2's than run 1 does. A row neither run quoted anything for is not measurable.

**The control** (item 107) is reference run 3: the reference prompt asked once more and put
through the rule in the candidate's place. The rows it is beyond on are the rows the rule picks
out when nothing changed, so they are printed beside the candidate's.

**Whether the control could have differed** (:func:`moved`). The host samples nothing at
temperature 0. A repeated request gets the same answer while the host resumes it from the same
number of cached prompt tokens, and may get another when that number moves (items 82, 84, 85). So
each answer keeps that number per request, and the report counts the control's calls that were
resumed from another number than in run 1 and in run 2. With none moved, a control that agrees
says only that the host was in the same state. The number is not all of the state: about 3 % of
item 85's calls differed in some byte without it moving.

**The self-test** (:func:`score_self_test`) runs before every report and refuses it on any failure.
It checks the comparison in both directions: a set scored against itself keeps everything and
gains nothing, against nothing keeps nothing, a quote in another passage or merely touching is not
kept, a partial overlap is. It checks the rule both ways too: a run that loses what the reference
runs lose of each other is not beyond them, and one that loses a quote more, of either, is.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from ..extract.passages import Passage
from ..extract.runner import RowExtractor, answer_request
from ..extract.verify import verify
from ..llm.client import OllamaClient
from ..llm.selection import ModelCard
from ..model import CourseDocument
from ..rubric.coverage import pack_coverage
from ..rubric.routing import (
    ExtractionRequest,
    extraction_request,
    questions_of,
    routes_to_extraction,
)
from ..rubric.shipped import shipped_pack

#: The packs whose routed rows a set covers, in the order rows are reported.
PACKS: tuple[str, ...] = ("uccs-oscqr-rsi", "uccs-oscqr-3-1-3")

ANSWERS_FORMAT = "sightline-prompt-set/answers/1"
#: Three runs since item 107. A ``reference/1`` file holds two and no control.
REFERENCE_FORMAT = "sightline-prompt-set/reference/2"
REFERENCE_RUNS = 3
COUNTS_FORMAT = "sightline-prompt-set/counts/2"
#: Reports made before item 107, which carry no control. Committed ones still pass the counts check.
COUNTS_FORMAT_1 = "sightline-prompt-set/counts/1"

#: Which search guidance (item 87) a set's rows are asked with: what the shipped packs switch on,
#: none at all, or every drafted line whether switched on or not. ``drafts`` is how a draft is
#: measured before it is switched on, and ``none`` how a reference is recorded without any.
GUIDANCE_MODES: tuple[str, ...] = ("shipped", "none", "drafts")

#: The per-row figures of a report made before item 107.
ROW_FIGURES_1: tuple[str, ...] = (
    "reference",
    "candidate",
    "kept",
    "lost",
    "gained",
    "discarded",
    "failed",
    "noise_lost",
    "noise_gained",
)

#: The figures the table prints. ``control_*`` is reference run 3 against the same reference.
TABLE_FIGURES: tuple[str, ...] = (*ROW_FIGURES_1, "control_lost", "control_gained")

#: Every per-row figure a report carries. After the table's come what the rule compares
#: (``lost_1`` is the candidate's loss of run 1's quotes, ``noise_lost_2`` run 1's loss of run
#: 2's), what it says (0 or 1 a row, so a total is a number of rows), and the control's calls:
#: those the host gave a cached-token number for in all three runs, and those of them it resumed
#: from another number than in either other run.
ROW_FIGURES: tuple[str, ...] = (
    *TABLE_FIGURES,
    "lost_1",
    "lost_2",
    "control_lost_1",
    "control_lost_2",
    "noise_lost_2",
    "measurable",
    "candidate_beyond",
    "control_beyond",
    "control_calls",
    "control_moved",
)

_FIGURES = {COUNTS_FORMAT_1: ROW_FIGURES_1, COUNTS_FORMAT: ROW_FIGURES}


class PromptSetError(RuntimeError):
    """A set, a reference or a report that cannot be used, with what to do about it."""


# ---------------------------------------------------------------------------------------------
# The rows


def row_key(pack_id: str, code: str) -> str:
    return f"{pack_id}:{code}"


def routed_requests(
    packs: Sequence[str] = PACKS, *, guidance: str = "shipped"
) -> dict[str, ExtractionRequest]:
    """Every row the shipped packs route, keyed ``pack:code``, in pack order.

    ``guidance`` is one of :data:`GUIDANCE_MODES`. ``shipped`` builds the request the batch builds
    for the row, its switched-on guidance included.

    Computed from the packs and this build's detectors alone, as ``python -m sightline.rubric
    coverage`` computes it: which rows route depends on a row's tier and on whether a detector in
    this build answers it (SPEC §02, :func:`~sightline.rubric.routing.routes_to_extraction`), and
    on no course. The request is the one the batch builds, by the same function.
    """
    if guidance not in GUIDANCE_MODES:
        raise PromptSetError(f"Guidance is one of {', '.join(GUIDANCE_MODES)}, not {guidance!r}.")
    requests: dict[str, ExtractionRequest] = {}
    for pack_id in packs:
        pack = shipped_pack(pack_id)
        coverage = {row.code: row.coverage for row in pack_coverage(pack).rows}
        questions = questions_of(pack)
        for criterion in pack.rendered_criteria():
            state = coverage[criterion.code]
            if not routes_to_extraction(criterion.tier, state):
                continue
            row = SimpleNamespace(
                code=criterion.code,
                section=criterion.section,
                text=criterion.text,
                tier=criterion.tier,
                coverage=state,
                # A row bound to a locating capability reads documents too (item 94).
                bindings=criterion.bindings,
            )
            if guidance == "shipped":
                lines = criterion.sent_guidance
            elif guidance == "drafts" and criterion.guidance is not None:
                lines = criterion.guidance.lines
            else:
                lines = ()
            requests[row_key(pack_id, criterion.code)] = extraction_request(
                row,
                checks=questions.get(criterion.code, ()),
                guidance=lines,
                # Which files the row reads (item 95). The terms never reach a prompt.
                documents=criterion.documents,
                # No scope (item 100), on purpose: a set judges the prompt over its own fixed
                # passages, and a scope chooses which passages are asked, never what is asked.
                # A reference recorded before item 100 stays comparable with a run after it.
            )
    return requests


def ask_of(request: ExtractionRequest) -> str:
    """The words a row adds to every prompt. Two rows with the same ask send the same prompts."""
    return RowExtractor(request).ask


# ---------------------------------------------------------------------------------------------
# A set


@dataclass(frozen=True, slots=True)
class Span:
    """One verified quote: which passage, and where in its text. Never the text."""

    passage: str
    start: int
    end: int

    def overlaps(self, other: Span) -> bool:
        return self.passage == other.passage and self.start < other.end and other.start < self.end

    def to_list(self) -> list[Any]:
        return [self.passage, self.start, self.end]

    @classmethod
    def from_list(cls, value: Sequence[Any]) -> Span:
        passage, start, end = value
        return cls(str(passage), int(start), int(end))


@dataclass(frozen=True)
class Group:
    """Rows asked the same prompts over the same passages, so asked once.

    ``documents`` index :attr:`PromptSet.documents`; each is asked through the shipped row pass.
    """

    rows: tuple[str, ...]
    request: ExtractionRequest
    documents: tuple[int, ...]


@dataclass(frozen=True)
class PromptSet:
    """A fixed set of passages, the rows to ask over them, and (synthetic only) expected quotes.

    ``passages`` maps a passage key to the passage; ``placed`` maps a document index and an
    artifact id to the keys of that artifact's passages there, in part order, which is how a
    verified quote is put back on its passage. ``expected`` is the reference a synthetic set
    carries; a pilot set's reference is a pair of runs and ``expected`` is ``None``.
    """

    name: str
    digest: str
    documents: tuple[CourseDocument, ...]
    groups: tuple[Group, ...]
    passages: Mapping[str, Passage]
    placed: Mapping[tuple[int, str], tuple[str, ...]]
    expected: Mapping[str, tuple[Span, ...]] | None = None

    @property
    def rows(self) -> tuple[str, ...]:
        return tuple(row for group in self.groups for row in group.rows)

    @property
    def guided(self) -> tuple[str, ...]:
        """The rows whose prompts carry search guidance (item 87) as this set was loaded."""
        return tuple(row for group in self.groups if group.request.guidance for row in group.rows)

    def calls(self, rows: Sequence[str] | None = None) -> int:
        """Model calls one run of the set makes at most (identical passage text is asked once)."""
        total = 0
        for group in self.chosen(rows):
            for index in group.documents:
                total += sum(len(keys) for (doc, _), keys in self.placed.items() if doc == index)
        return total

    def chosen(self, rows: Sequence[str] | None) -> tuple[Group, ...]:
        if rows is None:
            return self.groups
        unknown = sorted(set(rows) - set(self.rows))
        if unknown:
            raise PromptSetError(f"Not rows of the {self.name} set: {', '.join(unknown)}.")
        wanted = set(rows)
        return tuple(group for group in self.groups if wanted & set(group.rows))

    def locate(self, document: int, artifact_id: str, quote: str) -> Span:
        """Put one verified quote back on its passage, as offsets."""
        for key in self.placed.get((document, artifact_id), ()):
            passage = self.passages[key]
            match = verify(quote, passage.text, normalized_source=passage.normalized)
            if match is not None:
                return Span(key, match.start, match.end)
        raise PromptSetError(
            "A verified quote did not re-locate in the passage it was verified in. That is a "
            "fault in this harness, not in the model; nothing is reported."
        )


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def set_digest(name: str, parts: Sequence[Any]) -> str:
    """A digest over what makes a set itself: its passages' identities and hashes, and the rest."""
    payload = json.dumps([name, *parts], sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------------------------
# Answers


@dataclass
class RowAnswer:
    """One row's answer over the set: verified spans and what else happened, as counts."""

    spans: list[Span] = field(default_factory=list)
    discarded: int = 0
    failed: int = 0
    calls: int = 0
    #: One entry a call the host answered: a hash of the prompt, and how many of its leading
    #: tokens the host took from its cache (``None`` where the host did not say). Item 107.
    resumed: list[tuple[str, int | None]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "spans": [span.to_list() for span in self.spans],
            "discarded": self.discarded,
            "failed": self.failed,
            "calls": self.calls,
            "resumed": [list(entry) for entry in self.resumed],
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> RowAnswer:
        return cls(
            spans=[Span.from_list(item) for item in payload["spans"]],
            discarded=int(payload["discarded"]),
            failed=int(payload["failed"]),
            calls=int(payload["calls"]),
            resumed=[
                (str(prompt), None if cached is None else int(cached))
                for prompt, cached in payload.get("resumed") or ()
            ],
        )


@dataclass
class Answers:
    """One run of a set: who answered, under what, and each row's spans. No passage text."""

    set_name: str
    set_digest: str
    model: str
    model_digest: str | None
    context_tokens: int
    rows: dict[str, RowAnswer]
    format: str = ANSWERS_FORMAT
    #: The rows asked with search guidance (item 87). Written only when there are some, so an
    #: answer file made without any reads as one made before guidance existed.
    guided: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "format": self.format,
            "set": self.set_name,
            "set_digest": self.set_digest,
            "model": self.model,
            "model_digest": self.model_digest,
            "context_tokens": self.context_tokens,
            "rows": {row: answer.to_dict() for row, answer in self.rows.items()},
        }
        if self.guided:
            payload["guided"] = list(self.guided)
        return payload

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> Answers:
        if payload.get("format") != ANSWERS_FORMAT:
            raise PromptSetError(f"Not a prompt-set answer file ({payload.get('format')!r}).")
        return cls(
            set_name=str(payload["set"]),
            set_digest=str(payload["set_digest"]),
            model=str(payload["model"]),
            model_digest=payload.get("model_digest"),
            context_tokens=int(payload["context_tokens"]),
            rows={row: RowAnswer.from_dict(entry) for row, entry in payload["rows"].items()},
            guided=tuple(str(row) for row in payload.get("guided") or ()),
        )

    def spans(self) -> dict[str, tuple[Span, ...]]:
        return {row: tuple(answer.spans) for row, answer in self.rows.items()}


class _Watched:
    """The client a run is asked through, noting where the host resumed each prompt it answered."""

    def __init__(self, client: OllamaClient) -> None:
        self._client = client
        self.resumed: list[tuple[str, int | None]] = []

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)

    async def chat(self, model: Any, messages: Sequence[Mapping[str, Any]], **kw: Any) -> Any:
        result = await self._client.chat(model, messages, **kw)
        prompt = text_hash(json.dumps([dict(message) for message in messages], sort_keys=True))
        self.resumed.append((prompt, result.cached_prompt_tokens))
        return result


#: Told each group as it starts: (groups done, groups in all, calls this group makes at most).
Progress = Callable[[int, int, int], None]


async def ask_set(
    prompt_set: PromptSet,
    client: OllamaClient,
    card: ModelCard,
    *,
    model_digest: str | None,
    rows: Sequence[str] | None = None,
    progress: Progress | None = None,
) -> Answers:
    """Ask every chosen row over the set, once, through the shipped row pass.

    A host condition that ends a batch run (:data:`sightline.extract.runner.FATAL`, a 5xx after
    the client's retries) propagates and ends this run with nothing written. A row pass that
    crashed is an error here too: a run with a row missing is not a run to compare.
    """
    chosen = prompt_set.chosen(rows)
    answered: dict[str, RowAnswer] = {}
    for done, group in enumerate(chosen):
        if progress is not None:
            progress(done, len(chosen), prompt_set.calls(group.rows))
        answer = RowAnswer()
        watched = _Watched(client)
        for index in group.documents:
            extraction = await answer_request(
                group.request, prompt_set.documents[index], watched, card
            )
            result = extraction.result
            if result.crashed:
                raise PromptSetError(
                    f"The row pass for {group.rows[0]} could not run ({result.crashed}); "
                    "nothing is reported."
                )
            for item in result.evidence:
                answer.spans.append(prompt_set.locate(index, item.location.artifact_id, item.quote))
            answer.discarded += len(result.discarded)
            answer.failed += len(result.failures)
            answer.calls += result.made
        answer.resumed = watched.resumed
        for row in group.rows:
            if rows is None or row in rows:
                answered[row] = RowAnswer(
                    spans=list(answer.spans),
                    discarded=answer.discarded,
                    failed=answer.failed,
                    calls=answer.calls,
                    resumed=list(answer.resumed),
                )
    return Answers(
        set_name=prompt_set.name,
        set_digest=prompt_set.digest,
        model=card.name,
        model_digest=model_digest,
        context_tokens=client.context_tokens,
        rows=answered,
        guided=tuple(row for row in prompt_set.guided if row in answered),
    )


# ---------------------------------------------------------------------------------------------
# Scoring


def compare(reference: Sequence[Span], candidate: Sequence[Span]) -> dict[str, int]:
    """Kept, lost and gained for one row. See the module docstring."""
    kept = sum(1 for quote in reference if any(quote.overlaps(other) for other in candidate))
    gained = sum(1 for quote in candidate if not any(quote.overlaps(other) for other in reference))
    return {
        "reference": len(reference),
        "candidate": len(candidate),
        "kept": kept,
        "lost": len(reference) - kept,
        "gained": gained,
    }


def beyond(first: Sequence[Span], second: Sequence[Span], run: Sequence[Span]) -> bool | None:
    """Whether ``run`` loses more than the two reference runs lose of each other. See the module
    docstring. ``None`` when neither of them holds a quote, since nothing could be lost."""
    if not first and not second:
        return None
    return (
        compare(first, run)["lost"] > compare(first, second)["lost"]
        or compare(second, run)["lost"] > compare(second, first)["lost"]
    )


def moved(first: RowAnswer, second: RowAnswer, control: RowAnswer) -> tuple[int, int]:
    """The control's calls that can be placed beside both other runs', and how many of those the
    host resumed from another number of cached prompt tokens than it did in either."""
    one, two, three = (_resumed(answer) for answer in (first, second, control))
    placed = three.keys() & one.keys() & two.keys()
    return len(placed), sum(1 for call in placed if three[call] not in (one[call], two[call]))


def _resumed(answer: RowAnswer) -> dict[tuple[str, int], int]:
    """Where the host resumed each call, by its prompt and which asking of that prompt it was."""
    asked: Counter[str] = Counter()
    found: dict[tuple[str, int], int] = {}
    for prompt, cached in answer.resumed:
        if cached is not None:
            found[prompt, asked[prompt]] = cached
        asked[prompt] += 1
    return found


def score_self_test() -> list[str]:
    """The comparison and the rule checked in both directions. The names of the failed checks."""
    a = Span("p1", 0, 40)
    b = Span("p1", 50, 90)
    touching = Span("p1", 40, 50)
    late = Span("p1", 30, 39)
    checks = {
        "itself keeps everything": compare([a, b], [a, b])
        == {"reference": 2, "candidate": 2, "kept": 2, "lost": 0, "gained": 0},
        "nothing keeps nothing": compare([a, b], [])["kept"] == 0
        and compare([a, b], [])["lost"] == 2,
        "a quote where there was none is gained": compare([], [a])["gained"] == 1,
        "another passage is not kept": compare([a], [Span("p2", 0, 40)])
        == {"reference": 1, "candidate": 1, "kept": 0, "lost": 1, "gained": 1},
        "touching spans are not kept": compare([a, b], [touching])["kept"] == 0,
        "a partial overlap is kept": compare([a], [Span("p1", 30, 45)])["kept"] == 1,
        "losing what the runs lose of each other is not beyond": beyond([a, b], [a], [a]) is False,
        "losing one more of run 1's is beyond": beyond([a, b], [a, b], [a]) is True,
        # Run 1's one quote covers both of run 2's: holding one of those loses only of run 2.
        "losing one more of run 2's is beyond": beyond([a], [Span("p1", 0, 9), late], [late])
        is True,
        "a run with no quote where run 1 had none is not beyond": beyond([], [a], []) is False,
        "no quote to lose is not measurable": beyond([], [], [a]) is None,
    }
    return [name for name, ok in checks.items() if not ok]


def report(
    prompt_set: PromptSet,
    *,
    reference_runs: tuple[Answers, Answers, Answers],
    candidate: Answers,
) -> dict[str, Any]:
    """The counts a comparison comes to, per row and in total. Counts only, and checked so.

    The reference is the set's expected quotes when it carries them (the synthetic set), else
    reference run 1 (the pilot set). The disagreement is always run 2 against run 1, and the rule
    (:func:`beyond`) always reads runs 1 and 2. Run 3 is the control.
    """
    failed = score_self_test()
    if failed:
        raise PromptSetError(f"The scoring self-test failed, so nothing is reported: {failed}.")
    first, second, third = reference_runs
    for run in (first, second, third, candidate):
        if run.set_digest != prompt_set.digest:
            raise PromptSetError(
                f"An answer file was made for a different {prompt_set.name} set than the one "
                "loaded (its set digest differs). Record the reference again for this set."
            )
    rows: dict[str, dict[str, int]] = {}
    for row in prompt_set.rows:
        if row not in candidate.rows:
            continue
        for number, run in enumerate(reference_runs, start=1):
            if row not in run.rows:
                raise PromptSetError(
                    f"reference run {number} holds no answer for {row}; record it again."
                )
        if prompt_set.expected is not None:
            reference = prompt_set.expected.get(row, ())
        else:
            reference = tuple(first.rows[row].spans)
        one, two = first.rows[row].spans, second.rows[row].spans
        control, asked = third.rows[row].spans, candidate.rows[row].spans
        figures = compare(reference, asked)
        noise = compare(one, two)
        repeat = compare(reference, control)
        calls, elsewhere = moved(first.rows[row], second.rows[row], third.rows[row])
        figures |= {
            "discarded": candidate.rows[row].discarded,
            "failed": candidate.rows[row].failed,
            "noise_lost": noise["lost"],
            "noise_gained": noise["gained"],
            "control_lost": repeat["lost"],
            "control_gained": repeat["gained"],
            "lost_1": compare(one, asked)["lost"],
            "lost_2": compare(two, asked)["lost"],
            "control_lost_1": compare(one, control)["lost"],
            "control_lost_2": compare(two, control)["lost"],
            "noise_lost_2": compare(two, one)["lost"],
            "measurable": int(beyond(one, two, asked) is not None),
            "candidate_beyond": int(beyond(one, two, asked) or False),
            "control_beyond": int(beyond(one, two, control) or False),
            "control_calls": calls,
            "control_moved": elsewhere,
        }
        rows[row] = {name: figures[name] for name in ROW_FIGURES}
    if not rows:
        raise PromptSetError(
            "The candidate run answered none of the set's rows; nothing to report."
        )
    totals = {name: sum(entry[name] for entry in rows.values()) for name in ROW_FIGURES}
    payload = {
        "format": COUNTS_FORMAT,
        "set": prompt_set.name,
        "set_digest": prompt_set.digest,
        "reference": "expected quotes" if prompt_set.expected is not None else "reference run 1",
        "reference_model": first.model,
        "reference_model_digest": first.model_digest,
        "model": candidate.model,
        "model_digest": candidate.model_digest,
        "context_tokens": candidate.context_tokens,
        "passages": len(prompt_set.passages),
        # Which reported rows each side asked with search guidance (item 87): row codes only.
        "guided": sorted(row for row in candidate.guided if row in rows),
        "reference_guided": sorted(
            row for row in {*first.guided, *second.guided, *third.guided} if row in rows
        ),
        "rows": rows,
        "totals": totals,
    }
    assert_counts_only(payload)
    return payload


def render(payload: Mapping[str, Any]) -> str:
    """The report as a table, then the rule's rows and the control's. Codes and numbers only."""
    assert_counts_only(payload)
    head = ("row", *TABLE_FIGURES)
    lines = [
        f"{payload['set']} set, {payload['passages']} passages; reference: {payload['reference']}"
        f" ({payload['reference_model']}); candidate: {payload['model']}"
        f" ({payload['model_digest'] or 'no digest'}), num_ctx {payload['context_tokens']}.",
        "noise_* is reference run 2 against reference run 1: a difference no larger than it is "
        "not a difference between prompts.",
        "control_* is reference run 3, the reference prompt asked once more, read as the "
        "candidate is.",
        f"asked with search guidance: candidate {', '.join(payload['guided']) or 'no row'}; "
        f"reference {', '.join(payload['reference_guided']) or 'no row'}.",
        "",
    ]
    width = max(len(head[0]), *(len(row) for row in payload["rows"])) + 2
    lines.append(head[0].ljust(width) + "".join(f"{name:>15}" for name in head[1:]))
    for row, figures in payload["rows"].items():
        lines.append(row.ljust(width) + "".join(f"{figures[name]:>15}" for name in TABLE_FIGURES))
    totals = payload["totals"]
    lines.append("all".ljust(width) + "".join(f"{totals[name]:>15}" for name in TABLE_FIGURES))

    def codes(figure: str) -> str:
        found = [row for row, figures in payload["rows"].items() if figures[figure]]
        return f"{len(found)}" + (f" ({', '.join(found)})" if found else "")

    calls, elsewhere = totals["control_calls"], totals["control_moved"]
    lines += [
        "",
        "Beyond the reference runs' disagreement (loses more of run 1's quotes than run 2 does, or "
        f"more of run 2's than run 1 does), of {totals['measurable']} measurable row(s):",
        f"  candidate {codes('candidate_beyond')}",
        f"  control   {codes('control_beyond')}: nothing changed for these, so the rule alone "
        "picks out this many.",
    ]
    if not calls:
        lines.append(
            "The host gave no cached-token numbers to compare, so whether the control could have "
            "differed is not known."
        )
    else:
        lines.append(
            f"The host resumed {elsewhere} of the control's {calls} comparable call(s) from "
            "another number of cached prompt tokens than in either other run (a call that serves "
            "several rows is counted for each)."
        )
        if not elsewhere:
            lines.append(
                "A repeat from the same number nearly always gets the same answer, so this control "
                "does not show how often the rule picks out an unchanged prompt."
            )
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------
# Counts only


_ROW_KEY = re.compile(r"\A[a-z0-9-]+:[A-Z]{0,5} ?\d{1,3}\Z")
_TOKEN = re.compile(r"\A[A-Za-z0-9_.:/@+-]{1,120}\Z")
_FIXED = {
    "format": set(_FIGURES),
    "set": {"synthetic", "pilot"},
    "reference": {"expected quotes", "reference run 1"},
}
_TOP = {
    "format",
    "set",
    "set_digest",
    "reference",
    "reference_model",
    "reference_model_digest",
    "model",
    "model_digest",
    "context_tokens",
    "passages",
    "guided",
    "reference_guided",
    "rows",
    "totals",
}


def assert_counts_only(payload: Mapping[str, Any]) -> None:
    """Refuse a report that carries anything but row codes, model names, digests and counts.

    The report is the one output of a pilot-set run meant to leave the data volume, so this is the
    gate that keeps course text out of the repository (SPEC §11): a field it does not know, a
    string where a count belongs, or a string that could be a sentence is refused.
    """

    def fail(reason: str) -> None:
        raise PromptSetError(f"A prompt-set report must hold counts only: {reason}.")

    if set(payload) != _TOP:
        fail(f"its fields are {sorted(payload)}")
    for key, allowed in _FIXED.items():
        if payload[key] not in allowed:
            fail(f"{key} is not one of {sorted(allowed)}")
    for key in ("set_digest", "reference_model", "reference_model_digest", "model", "model_digest"):
        value = payload[key]
        if value is not None and (not isinstance(value, str) or not _TOKEN.match(value)):
            fail(f"{key} is not a name or a digest")
    for key in ("context_tokens", "passages"):
        if not isinstance(payload[key], int) or isinstance(payload[key], bool):
            fail(f"{key} is not a count")
    for key in ("guided", "reference_guided"):
        listed = payload[key]
        if not isinstance(listed, list) or not all(
            isinstance(row, str) and _ROW_KEY.match(row) for row in listed
        ):
            fail(f"{key} is not a list of row codes")
    names = _FIGURES[payload["format"]]
    rows = payload["rows"]
    if not isinstance(rows, Mapping):
        fail("rows is not a mapping")
    for row, figures in [*rows.items(), ("totals", payload["totals"])]:
        if row != "totals" and (not isinstance(row, str) or not _ROW_KEY.match(row)):
            fail(f"{row!r} is not a row code")
        if not isinstance(figures, Mapping) or set(figures) != set(names):
            fail(f"{row}'s figures are not {list(names)}")
        for name, value in figures.items():
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                fail(f"{row} {name} is not a count")


__all__ = [
    "ANSWERS_FORMAT",
    "COUNTS_FORMAT",
    "COUNTS_FORMAT_1",
    "GUIDANCE_MODES",
    "PACKS",
    "REFERENCE_FORMAT",
    "REFERENCE_RUNS",
    "ROW_FIGURES",
    "TABLE_FIGURES",
    "Answers",
    "Group",
    "PromptSet",
    "PromptSetError",
    "RowAnswer",
    "Span",
    "ask_of",
    "ask_set",
    "assert_counts_only",
    "beyond",
    "compare",
    "moved",
    "render",
    "report",
    "routed_requests",
    "row_key",
    "score_self_test",
    "set_digest",
    "text_hash",
]
