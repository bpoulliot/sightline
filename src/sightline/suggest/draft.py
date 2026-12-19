"""Drafting one criterion's revision suggestions: the one model call, the parse and the check.

Roadmap item 98. When a reviewer saves a rating, a job is queued (:mod:`.queue`); when it runs,
this asks the model once, with :data:`SYSTEM_PROMPT` and the criterion's :class:`~.brief.
SuggestionBrief` as the user turn, parses the answer and checks it in code. A draft that passes is
kept; one that fails is refused whole, and the review screen says why.

**Asked fresh every time.** Item 80's kept answers are not used here: a draft is queued again only
because the reviewer changed the rating or because the last draft failed or was refused, and a
kept answer would hand back the same refusal. The thinking pin is the row pass's
(:func:`sightline.extract.runner.thinking_for`).
"""

from __future__ import annotations

import enum
from collections.abc import Sequence
from dataclasses import dataclass

from ..extract.runner import thinking_for
from ..extract.schema import SchemaViolation
from ..llm.client import ModelCard, OllamaClient
from ..logging import get_logger
from ..voice.lint import Register
from .brief import (
    MOST,
    DraftSuggestion,
    RefusalNote,
    SuggestionBrief,
    check_suggestions,
    parse_suggestions,
    schema_for,
)

log = get_logger("sightline.suggest")

#: The operation name every suggestion call is logged under.
OPERATION = "suggest.draft"

#: What the model is asked to do. The brief follows as the user turn; the rules the check enforces
#: are stated so a draft that follows them passes.
SYSTEM_PROMPT = f"""\
You draft revision suggestions for one criterion of a course review rubric. An instructional \
designer has rated the criterion and may have commented on it. They will read each suggestion, \
and accept, edit or delete it before anything reaches the faculty member.

Use only what is given: the criterion, its evidence, its summary, the reviewer's rating and \
comment, and the Canvas items listed.

If the reviewer's rating is Sufficiently Present, draft at most one optional enhancement, or none \
if there is nothing worth adding. Otherwise draft 1 to {MOST} concrete, actionable suggestions, \
the most important first.

Each suggestion is one or two plain sentences saying what to change and where. Name in the words \
of each suggestion at least one Canvas item it concerns, exactly as its title is listed, and give \
the ids of those items in "places". Do not write the ids in the text.

State a count only if it is given, in digits. To quote the course, copy its words exactly from a \
quoted passage and put them in double quotation marks.

Do not rate or judge the course, the criterion or the person who built the course, do not repeat \
the rating, and do not praise anything.

Answer with JSON only, in this shape:
{{"suggestions": [{{"text": "One suggestion naming a Canvas item.", "places": ["P1"]}}]}}
"""


class Outcome(enum.StrEnum):
    """What a job came to. The value is the job's recorded status."""

    DRAFTED = "drafted"
    REFUSED = "refused"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class Drafted:
    """One draft's outcome: the suggestions kept, the reasons it was refused, or why it failed."""

    outcome: Outcome
    suggestions: tuple[DraftSuggestion, ...] = ()
    refusals: tuple[RefusalNote, ...] = ()
    detail: str | None = None
    model: str | None = None


async def draft_suggestions(
    brief: SuggestionBrief,
    *,
    client: OllamaClient,
    card: ModelCard,
    words: Sequence[str],
    register: Register | None = None,
) -> Drafted:
    """Ask once, parse and check. A host error propagates; the queue records it."""
    completion = await client.chat(
        card,
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": brief.prompt()},
        ],
        thinking=thinking_for(card),
        operation=OPERATION,
        response_format=schema_for(brief.optional),
    )
    try:
        drafted = parse_suggestions(completion.content)
    except SchemaViolation as violation:
        log.warning("suggestions_failed", criterion=brief.digest.code, reason="schema")
        return Drafted(Outcome.FAILED, detail=str(violation), model=completion.model)
    refusals = check_suggestions(drafted, brief, rating_words=words, register=register)
    if refusals:
        log.info(
            "suggestions_refused",
            criterion=brief.digest.code,
            reasons=sorted({note.reason.value for note in refusals}),
        )
        return Drafted(
            Outcome.REFUSED, suggestions=drafted, refusals=refusals, model=completion.model
        )
    return Drafted(Outcome.DRAFTED, suggestions=drafted, model=completion.model)


__all__ = ["OPERATION", "SYSTEM_PROMPT", "Drafted", "Outcome", "draft_suggestions"]
