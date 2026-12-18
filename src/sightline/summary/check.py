"""The check a drafted summary must pass before anyone sees it (roadmap item 97).

The model drafts two to four sentences from one criterion's :class:`~.digest.EvidenceDigest`, each
naming the ids of the sources it comes from. **Code decides whether the draft is shown**, here,
and refuses it whole on the first sentence that fails; the row then shows its templated count lines
and says why the draft was refused. A refused draft is kept in the review file for the record and
never rendered.

WHAT IS REFUSED, AND WHY EACH IS CHECKABLE
------------------------------------------
- **A sentence citing nothing** — every claim must name its place.
- **A cited id the digest does not hold** — a place not in the evidence.
- **A Canvas item named in the words that the evidence does not hold** — checked at run time
  against every title in the course, after the evidence's own titles are set aside.
- **A figure the evidence does not state**, as digits or as a number word from two to twenty.
- **Quoted words the evidence does not hold** — anything in double quotation marks must be found in
  one of the row's verified quotes, or be a source's title, by item 10's quote match (no ellipsis,
  nothing approximate).
- **A rating** — any of the instrument's rating words: a summary describes evidence and never says
  how a criterion reads.
- **The register lint** (:meth:`sightline.voice.lint.Register.lint_summary`): register B's lists
  (no grading vocabulary, no whole-course judgement, no claim about how right Sightline is) and the
  ``summary`` list (no verdict, no praise, no recommendation).
- **Not two to four sentences, or longer than** :data:`SUMMARY_MAX` characters.

Course words in a sentence — a source's title, a verified quote — are **verbatim spans**, exactly as
the renderer marks them: the lint and the figure check read only the model's own words, so a page
titled "Grading Policy" can be named without reading as grading vocabulary.

**What this does not catch**, stated so nobody reads more into a pass than it holds: a true count
attached to the wrong thing, a cited place that holds evidence but not the evidence the sentence
describes, and a paraphrase that bends a quote's meaning. That is why every sentence carries its
places as links and the summary is labelled as the model's draft.
"""

from __future__ import annotations

import enum
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ..extract.schema import SchemaViolation, load_json
from ..extract.verify import verify
from ..voice.lint import Register, default_register, mask
from .digest import EvidenceDigest

#: The fewest and the most sentences a summary may carry (decided 2026-12-17, operator).
MIN_SENTENCES = 2
MAX_SENTENCES = 4

#: The longest summary, all sentences together. Four plain sentences fit well inside it.
SUMMARY_MAX = 1200

#: A course title shorter than this is not looked for in a sentence's words: too likely to be an
#: ordinary word ("Q&A", "Hi").
TITLE_MIN = 4

#: The response schema the model is constrained to (Ollama's top-level ``format``).
SUMMARY_SCHEMA: Mapping[str, Any] = {
    "type": "object",
    "properties": {
        "sentences": {
            "type": "array",
            "minItems": MIN_SENTENCES,
            "maxItems": MAX_SENTENCES,
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "sources": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["text", "sources"],
            },
        }
    },
    "required": ["sentences"],
}

#: Number words a sentence might state a count in. "one" is left out: it is an ordinary word far
#: more often than a count ("one of the passages").
NUMBER_WORDS: Mapping[str, int] = {
    word: value
    for value, word in enumerate(
        (
            "zero",
            "",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
            "twenty",
        )
    )
    if word
}

_QUOTED = re.compile(r"\"([^\"]+)\"|“([^”]+)”")
_SOURCE_ID = re.compile(r"(?<![\w])[PC]\d+(?![\w])")
_FIGURE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w])")
_NUMBER_WORD = re.compile(r"\b(" + "|".join(NUMBER_WORDS) + r")\b", re.IGNORECASE)


class Refusal(enum.StrEnum):
    """Why a drafted summary was refused. The value is what the review file records."""

    COUNT = "count"
    LONG = "long"
    EMPTY = "empty"
    NO_SOURCE = "no_source"
    UNKNOWN_SOURCE = "unknown_source"
    #: A source id written into the sentence's words, where a reader cannot follow it.
    ID_IN_TEXT = "id_in_text"
    OTHER_PLACE = "other_place"
    NUMBER = "number"
    QUOTE = "quote"
    RATING = "rating"
    REGISTER = "register"
    #: Found at the review screen only: the evidence reads differently from the evidence the
    #: summary was drafted from (another build's digest), so it is not shown against it.
    STALE = "stale"


@dataclass(frozen=True, slots=True)
class DraftSentence:
    """One sentence of a drafted summary, as the model returned it, with the ids it cites."""

    text: str
    sources: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {"text": self.text, "sources": list(self.sources)}

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> DraftSentence:
        return cls(
            text=str(payload["text"]),
            sources=tuple(str(item) for item in payload.get("sources") or ()),
        )


@dataclass(frozen=True, slots=True)
class RefusalNote:
    """One reason a draft was refused: which, in which sentence (from 1), and the value at fault."""

    reason: Refusal
    sentence: int | None = None
    value: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"reason": self.reason.value, "sentence": self.sentence, "value": self.value}

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> RefusalNote:
        sentence = payload.get("sentence")
        return cls(
            reason=Refusal(payload["reason"]),
            sentence=int(sentence) if sentence is not None else None,
            value=str(payload.get("value") or ""),
        )


def parse_draft(content: str) -> tuple[DraftSentence, ...]:
    """The model's answer as sentences, or :class:`SchemaViolation` naming what is wrong.

    Strict about shape, never about count: a draft of the wrong length parses, and the check
    refuses it, so the review file records what the model said.
    """
    payload = load_json(content)
    if not isinstance(payload, Mapping) or set(payload) != {"sentences"}:
        raise SchemaViolation('the answer is not an object holding only "sentences"')
    sentences = payload["sentences"]
    if not isinstance(sentences, list):
        raise SchemaViolation('"sentences" is not a list')
    out = []
    for index, entry in enumerate(sentences):
        where = f"response.sentences[{index}]"
        if not isinstance(entry, Mapping) or set(entry) != {"text", "sources"}:
            raise SchemaViolation('is not an object of "text" and "sources"', path=where)
        text, sources = entry["text"], entry["sources"]
        if not isinstance(text, str):
            raise SchemaViolation('"text" is not a string', path=where)
        if not isinstance(sources, list) or not all(isinstance(item, str) for item in sources):
            raise SchemaViolation('"sources" is not a list of strings', path=where)
        out.append(DraftSentence(text=text, sources=tuple(item.strip() for item in sources)))
    return tuple(out)


def verbatim_spans(
    text: str, *, titles: Iterable[str], quotes: Sequence[str], code: str = ""
) -> tuple[tuple[int, int], ...]:
    """The positions of course words in ``text``: quoted passages the evidence holds, and titles.

    Masked by the lint and skipped by the figure check, as the renderer's verbatim spans are.
    Overlapping matches are merged.
    """
    found: list[tuple[int, int]] = []
    for match in _QUOTED.finditer(text):
        inner = match.group(1) if match.group(1) is not None else match.group(2)
        if _held(inner, quotes, titles):
            found.append(match.span())
    for needle in sorted({title for title in titles if title.strip()}, key=len, reverse=True):
        for match in re.finditer(re.escape(needle), text, re.IGNORECASE):
            found.append(match.span())
    if code:
        for match in re.finditer(re.escape(code), text):
            found.append(match.span())
    merged: list[tuple[int, int]] = []
    for start, end in sorted(found):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return tuple(merged)


def _held(phrase: str, quotes: Sequence[str], titles: Iterable[str]) -> bool:
    """Whether quoted words are the course's: inside a verified quote, or a source's title."""
    if not phrase.strip():
        return False
    folded = " ".join(phrase.split()).casefold()
    if any(folded == " ".join(title.split()).casefold() for title in titles):
        return True
    return any(verify(phrase, quote) is not None for quote in quotes)


def check_draft(
    sentences: Sequence[DraftSentence],
    digest: EvidenceDigest,
    *,
    rating_words: Sequence[str],
    course_titles: Iterable[str] = (),
    register: Register | None = None,
) -> tuple[RefusalNote, ...]:
    """Every reason ``sentences`` may not be shown as a summary of ``digest``. Empty: shown.

    ``course_titles`` is every artifact title in the course, read at run time; the review screen,
    which holds no copy of the course, re-checks without it (that half was settled when the draft
    was made, and the review file records the outcome).
    """
    rules = register or default_register()
    notes: list[RefusalNote] = []
    if not MIN_SENTENCES <= len(sentences) <= MAX_SENTENCES:
        notes.append(RefusalNote(Refusal.COUNT, value=str(len(sentences))))
    length = sum(len(sentence.text.strip()) for sentence in sentences)
    if length > SUMMARY_MAX:
        notes.append(RefusalNote(Refusal.LONG, value=str(SUMMARY_MAX)))
    titles = digest.titles()
    title_set = {" ".join(title.split()).casefold() for title in titles}
    others = sorted(
        {
            " ".join(title.split())
            for title in course_titles
            if len(title.strip()) >= TITLE_MIN
            and " ".join(title.split()).casefold() not in title_set
        },
        key=len,
        reverse=True,
    )
    numbers = digest.numbers()
    words = [word for word in rating_words if word.strip()]
    # The criterion's own words may be quoted too: they are the instrument's, not the model's.
    quotes = (*digest.quotes, digest.criterion)
    for number, sentence in enumerate(sentences, start=1):
        text = sentence.text.strip()
        if not text:
            notes.append(RefusalNote(Refusal.EMPTY, number))
            continue
        if not sentence.sources:
            notes.append(RefusalNote(Refusal.NO_SOURCE, number))
        for source_id in sentence.sources:
            if digest.source(source_id) is None:
                notes.append(RefusalNote(Refusal.UNKNOWN_SOURCE, number, source_id))
        for match in _QUOTED.finditer(text):
            inner = match.group(1) if match.group(1) is not None else match.group(2)
            if not _held(inner, quotes, titles):
                notes.append(RefusalNote(Refusal.QUOTE, number, _excerpt(inner)))
        spans = verbatim_spans(text, titles=titles, quotes=quotes, code=digest.code)
        own = mask(text, spans)
        for match in _SOURCE_ID.finditer(own):
            notes.append(RefusalNote(Refusal.ID_IN_TEXT, number, match.group(0)))
        own = _SOURCE_ID.sub(" ", own)
        for title in others:
            if re.search(rf"(?<!\w){re.escape(title)}(?!\w)", own, re.IGNORECASE):
                notes.append(RefusalNote(Refusal.OTHER_PLACE, number, title))
        for figure, written in _figures(own):
            if figure not in numbers:
                notes.append(RefusalNote(Refusal.NUMBER, number, written))
        for word in words:
            if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", own, re.IGNORECASE):
                notes.append(RefusalNote(Refusal.RATING, number, word))
        for violation in rules.lint_summary(text, spans=spans, where=f"sentence {number}"):
            notes.append(RefusalNote(Refusal.REGISTER, number, violation.token))
    return tuple(notes)


def _figures(text: str) -> list[tuple[int, str]]:
    """Whole numbers stated in ``text``, each with the figure as written: digit runs (thousands
    commas allowed) and number words.

    A decimal reads as -1, which is no count, so it is refused.
    """
    out: list[tuple[int, str]] = []
    for match in _FIGURE.finditer(text):
        raw = match.group(0).replace(",", "")
        out.append((int(raw) if raw.isdigit() else -1, match.group(0)))
    for match in _NUMBER_WORD.finditer(text):
        out.append((NUMBER_WORDS[match.group(1).lower()], match.group(1)))
    return out


def _excerpt(text: str, limit: int = 80) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


__all__ = [
    "MAX_SENTENCES",
    "MIN_SENTENCES",
    "NUMBER_WORDS",
    "SUMMARY_MAX",
    "SUMMARY_SCHEMA",
    "DraftSentence",
    "Refusal",
    "RefusalNote",
    "check_draft",
    "parse_draft",
    "verbatim_spans",
]
