"""What the model drafting revision suggestions sees, and the check a draft must pass (item 98).

A **brief** is one criterion's :class:`~sightline.summary.digest.EvidenceDigest` (item 97's: its
checks' counts and top items, its verified quotes and its places) with what the reviewer added
when they saved a rating: the rating, their comment, and the criterion's summary. Because a
suggestion must name the Canvas item it concerns, and a criterion with nothing located has no
places of its own, the brief also lists **other Canvas items of the course** the review file names
anywhere, under further ``P`` ids, so a suggestion to add something has somewhere to put it.

**Code decides whether a draft is kept**, as for a summary (:func:`check_suggestions`): it is
refused whole when it holds the wrong number of suggestions (one to three; none or one, labelled
optional, for a criterion rated Sufficiently Present), when a suggestion cites no Canvas item or an
id the brief does not hold, does not name in its words a Canvas item it cites, states a figure the
evidence and the comment do not, puts in quotation marks words no verified quote holds, writes an
id into its words, uses one of the instrument's rating words, runs past :data:`SUGGESTION_MAX`
characters, or breaks the register lint's ``suggestion`` rules
(:meth:`sightline.voice.lint.Register.lint_suggestion`).

**What the check cannot catch**: a suggestion that names the right item and proposes the wrong
change. That is why nothing a model drafts is exported until the reviewer accepts it.
"""

from __future__ import annotations

import enum
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ..extract.schema import SchemaViolation, load_json
from ..rubric.project import RowResult
from ..rubric.states import Rating
from ..summary.check import (
    _QUOTED,
    _SOURCE_ID,
    _figures,
    _held,
    verbatim_spans,
)
from ..summary.digest import PLACE, EvidenceDigest, Source, build_digest
from ..voice.lint import Register, default_register, mask

#: How many suggestions a criterion's draft may hold, by the reviewer's rating (decided
#: 2026-12-17, operator): one to three, or at most one optional enhancement for Sufficiently
#: Present.
MOST = 3
MOST_OPTIONAL = 1

#: The longest one suggestion may be. A concrete suggestion is a sentence or two.
SUGGESTION_MAX = 400

#: Other Canvas items of the course listed in a brief, beyond the criterion's own places.
OTHER_PLACES = 30

#: The ratings no suggestion is drafted for: nothing to revise in a criterion that does not apply.
NOT_DRAFTED_FOR: frozenset[Rating] = frozenset({Rating.NOT_APPLICABLE})


def schema_for(optional: bool) -> Mapping[str, Any]:
    """The response schema the model is constrained to (Ollama's top-level ``format``)."""
    return {
        "type": "object",
        "properties": {
            "suggestions": {
                "type": "array",
                "minItems": 0 if optional else 1,
                "maxItems": MOST_OPTIONAL if optional else MOST,
                "items": {
                    "type": "object",
                    "properties": {
                        "text": {"type": "string"},
                        "places": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["text", "places"],
                },
            }
        },
        "required": ["suggestions"],
    }


class Refusal(enum.StrEnum):
    """Why a draft of suggestions was refused. The value is what the job records."""

    COUNT = "count"
    LONG = "long"
    EMPTY = "empty"
    NO_PLACE = "no_place"
    UNKNOWN_PLACE = "unknown_place"
    UNNAMED = "unnamed"
    ID_IN_TEXT = "id_in_text"
    NUMBER = "number"
    QUOTE = "quote"
    RATING = "rating"
    REGISTER = "register"


@dataclass(frozen=True, slots=True)
class DraftSuggestion:
    """One suggestion as the model returned it, with the place ids it cites."""

    text: str
    places: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RefusalNote:
    """One reason a draft was refused: which, in which suggestion (from 1), and the value."""

    reason: Refusal
    suggestion: int | None = None
    value: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"reason": self.reason.value, "suggestion": self.suggestion, "value": self.value}

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> RefusalNote:
        index = payload.get("suggestion")
        return cls(
            reason=Refusal(payload["reason"]),
            suggestion=int(index) if index is not None else None,
            value=str(payload.get("value") or ""),
        )


@dataclass(frozen=True, slots=True)
class SuggestionBrief:
    """Everything a draft of suggestions for one criterion may draw on."""

    digest: EvidenceDigest
    #: Canvas items of the course outside the criterion's own evidence, ids after the digest's.
    others: tuple[Source, ...]
    rating: Rating
    #: The instrument's word for :attr:`rating`.
    rating_word: str
    note: str | None
    #: The criterion's summary: the reviewer's saved text, else the model's checked draft.
    summary: str | None

    @property
    def optional(self) -> bool:
        """Whether the draft is at most one optional enhancement (Sufficiently Present)."""
        return self.rating is Rating.SUFFICIENTLY_PRESENT

    def places(self) -> tuple[Source, ...]:
        own = tuple(source for source in self.digest.sources if source.kind == PLACE)
        return own + self.others

    def place(self, place_id: str) -> Source | None:
        for source in self.places():
            if source.id == place_id:
                return source
        return None

    def titles(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(source.title for source in self.places() if source.title))

    def numbers(self) -> frozenset[int]:
        """Every figure the evidence, the comment and the summary state."""
        values = set(self.digest.numbers())
        for text in (self.note, self.summary):
            if text:
                values.update(figure for figure, _ in _figures(text) if figure >= 0)
        return frozenset(values)

    def quotes(self) -> tuple[str, ...]:
        """What quoted words may come from: verified quotes, the criterion, the reviewer's words."""
        extra = tuple(text for text in (self.note, self.summary) if text)
        return (*self.digest.quotes, self.digest.criterion, *extra)

    def prompt(self) -> str:
        """The brief as the model reads it."""
        out = [self.digest.prompt().rstrip(), ""]
        if self.others:
            out.append("Other Canvas items of this course:")
            for source in self.others:
                kind = source.location.artifact_kind.value if source.location else "item"
                out.append(f"{source.id}. {source.title} ({kind})")
            out.append("")
        if self.summary:
            out.append(f"Summary of the evidence: {self.summary}")
        out.append(f"The reviewer's rating: {self.rating_word}")
        out.append(f"The reviewer's comment: {self.note}" if self.note else "No comment.")
        return "\n".join(out).rstrip() + "\n"


def build_brief(
    row: RowResult,
    rows: Iterable[RowResult],
    *,
    report: Any,
    extractions: Mapping[str, Any],
    rating: Rating,
    rating_word: str,
    note: str | None,
    summary: str | None,
) -> SuggestionBrief:
    """``row``'s brief. ``rows`` are every row of the review, whose places fill :attr:`others`."""
    digest = build_digest(row, report=report, extraction=extractions.get(row.code))
    own = {s.location.artifact_id for s in digest.sources if s.kind == PLACE and s.location}
    next_id = sum(1 for s in digest.sources if s.kind == PLACE) + 1
    others: list[Source] = []
    for other in rows:
        if other.code == row.code or len(others) >= OTHER_PLACES:
            continue
        theirs = build_digest(other, report=report, extraction=extractions.get(other.code))
        for source in theirs.sources:
            if source.kind != PLACE or source.location is None:
                continue
            if source.location.artifact_id in own or len(others) >= OTHER_PLACES:
                continue
            own.add(source.location.artifact_id)
            others.append(
                Source(id=f"P{next_id}", kind=PLACE, title=source.title, location=source.location)
            )
            next_id += 1
    return SuggestionBrief(
        digest=digest,
        others=tuple(others),
        rating=rating,
        rating_word=rating_word,
        note=(note or "").strip() or None,
        summary=(summary or "").strip() or None,
    )


def parse_suggestions(content: str) -> tuple[DraftSuggestion, ...]:
    """The model's answer as suggestions, or :class:`SchemaViolation` naming what is wrong.

    Strict about shape, never about count: the check refuses a draft of the wrong length, so the
    job records what the model said.
    """
    payload = load_json(content)
    if not isinstance(payload, Mapping) or set(payload) != {"suggestions"}:
        raise SchemaViolation('the answer is not an object holding only "suggestions"')
    entries = payload["suggestions"]
    if not isinstance(entries, list):
        raise SchemaViolation('"suggestions" is not a list')
    out = []
    for index, entry in enumerate(entries):
        where = f"response.suggestions[{index}]"
        if not isinstance(entry, Mapping) or set(entry) != {"text", "places"}:
            raise SchemaViolation('is not an object of "text" and "places"', path=where)
        text, places = entry["text"], entry["places"]
        if not isinstance(text, str):
            raise SchemaViolation('"text" is not a string', path=where)
        if not isinstance(places, list) or not all(isinstance(item, str) for item in places):
            raise SchemaViolation('"places" is not a list of strings', path=where)
        out.append(DraftSuggestion(text=text, places=tuple(item.strip() for item in places)))
    return tuple(out)


def check_suggestions(
    drafted: Sequence[DraftSuggestion],
    brief: SuggestionBrief,
    *,
    rating_words: Sequence[str],
    register: Register | None = None,
) -> tuple[RefusalNote, ...]:
    """Every reason ``drafted`` may not be kept for ``brief``. Empty: kept. See the module doc."""
    rules = register or default_register()
    notes: list[RefusalNote] = []
    least, most = (0, MOST_OPTIONAL) if brief.optional else (1, MOST)
    if not least <= len(drafted) <= most:
        notes.append(RefusalNote(Refusal.COUNT, value=str(len(drafted))))
    titles = brief.titles()
    numbers = brief.numbers()
    quotes = brief.quotes()
    words = [word for word in rating_words if word.strip()]
    for number, item in enumerate(drafted, start=1):
        text = item.text.strip()
        if not text:
            notes.append(RefusalNote(Refusal.EMPTY, number))
            continue
        if len(text) > SUGGESTION_MAX:
            notes.append(RefusalNote(Refusal.LONG, number, str(SUGGESTION_MAX)))
        if not item.places:
            notes.append(RefusalNote(Refusal.NO_PLACE, number))
        cited = []
        for place_id in item.places:
            source = brief.place(place_id)
            if source is None:
                notes.append(RefusalNote(Refusal.UNKNOWN_PLACE, number, place_id))
            else:
                cited.append(source)
        if cited and not any(_names(text, source.title) for source in cited):
            notes.append(RefusalNote(Refusal.UNNAMED, number, cited[0].title))
        for match in _QUOTED.finditer(text):
            inner = match.group(1) if match.group(1) is not None else match.group(2)
            if not _held(inner, quotes, titles):
                notes.append(RefusalNote(Refusal.QUOTE, number, inner[:80]))
        spans = verbatim_spans(text, titles=titles, quotes=quotes, code=brief.digest.code)
        own = mask(text, spans)
        for match in _SOURCE_ID.finditer(own):
            notes.append(RefusalNote(Refusal.ID_IN_TEXT, number, match.group(0)))
        own = _SOURCE_ID.sub(" ", own)
        for figure, written in _figures(own):
            if figure not in numbers:
                notes.append(RefusalNote(Refusal.NUMBER, number, written))
        for word in words:
            if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", own, re.IGNORECASE):
                notes.append(RefusalNote(Refusal.RATING, number, word))
        for violation in rules.lint_suggestion(text, spans=spans, where=f"suggestion {number}"):
            notes.append(RefusalNote(Refusal.REGISTER, number, violation.token))
    return tuple(notes)


def _names(text: str, title: str) -> bool:
    """Whether ``text`` names the Canvas item titled ``title``, whitespace and case folded."""
    folded = " ".join(title.split()).casefold()
    return bool(folded) and folded in " ".join(text.split()).casefold()


__all__ = [
    "MOST",
    "MOST_OPTIONAL",
    "NOT_DRAFTED_FOR",
    "OTHER_PLACES",
    "SUGGESTION_MAX",
    "DraftSuggestion",
    "Refusal",
    "RefusalNote",
    "SuggestionBrief",
    "build_brief",
    "check_suggestions",
    "parse_suggestions",
    "schema_for",
]
