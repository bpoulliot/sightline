"""What a surface shows for one criterion's summary, decided again from the evidence (item 97).

The review file records what the run drafted and whether the check passed it. A surface does not
take that on trust: :func:`shown_summary` rebuilds the criterion's digest from the same review file
and checks the stored draft against it again — every cited id, every figure, every quoted phrase,
the rating words and the register lint — before anything is shown. A draft whose evidence now
reads differently (another build's digest) is not shown at all. The one half that cannot be
re-checked here is the run's check of the course's other titles, since the review file holds no
copy of the course; that half was settled when the draft was made and its outcome is recorded.
"""

from __future__ import annotations

import enum
from collections.abc import Sequence
from dataclasses import dataclass

from ..voice.lint import Register
from .check import Refusal, RefusalNote, check_draft, verbatim_spans
from .digest import EvidenceDigest, Source
from .draft import CriterionSummary, SummaryState


class Shown(enum.StrEnum):
    """Which of the summary slot's statements a row makes."""

    #: The model's draft, checked again here and shown, labelled as the model's.
    DRAFTED = "drafted"
    #: The draft was refused, at run time or here: the row says why and shows its count lines.
    REFUSED = "refused"
    #: The answer could not be read as a summary.
    FAILED = "failed"
    #: Nothing located or counted to summarise.
    NOT_DRAFTED = "not_drafted"
    #: The review file holds no summary for this row: made before item 97, or a row it never saw.
    NONE = "none"


@dataclass(frozen=True, slots=True)
class ShownSentence:
    """One sentence of a shown draft: the model's words, the course words in them, its sources."""

    text: str
    #: Positions of course words (titles, verified quotes): verbatim spans, masked by the lint.
    spans: tuple[tuple[int, int], ...]
    sources: tuple[Source, ...]


@dataclass(frozen=True, slots=True)
class ShownSummary:
    state: Shown
    sentences: tuple[ShownSentence, ...] = ()
    #: The reason it is not shown, for a refused draft.
    refusal: RefusalNote | None = None


def shown_summary(
    record: CriterionSummary | None,
    digest: EvidenceDigest,
    *,
    words: Sequence[str],
    register: Register | None = None,
) -> ShownSummary:
    """What to show for one criterion. See the module docstring."""
    if record is None:
        return ShownSummary(Shown.NONE)
    if record.state is SummaryState.NOT_DRAFTED:
        return ShownSummary(Shown.NOT_DRAFTED)
    if record.state is SummaryState.FAILED:
        return ShownSummary(Shown.FAILED)
    if record.state is SummaryState.REFUSED:
        first = record.refusals[0] if record.refusals else RefusalNote(Refusal.COUNT)
        return ShownSummary(Shown.REFUSED, refusal=first)
    if record.fingerprint != digest.fingerprint():
        return ShownSummary(Shown.REFUSED, refusal=RefusalNote(Refusal.STALE))
    notes = check_draft(record.sentences, digest, rating_words=words, register=register)
    if notes:
        return ShownSummary(Shown.REFUSED, refusal=notes[0])
    titles = digest.titles()
    quotes = (*digest.quotes, digest.criterion)
    sentences = []
    for sentence in record.sentences:
        text = sentence.text.strip()
        sources = tuple(
            source
            for source in (digest.source(source_id) for source_id in sentence.sources)
            if source is not None
        )
        spans = verbatim_spans(text, titles=titles, quotes=quotes, code=digest.code)
        sentences.append(ShownSentence(text=text, spans=spans, sources=sources))
    return ShownSummary(Shown.DRAFTED, sentences=tuple(sentences))


__all__ = ["Shown", "ShownSentence", "ShownSummary", "shown_summary"]
