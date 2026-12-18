"""Which Word and PDF files reach a routed row: a keyword filter, in code (roadmap item 95).

A routed row's pack map may name **terms**: words and short phrases from the row's own criterion
text, its search guidance (item 87) and its checklist questions (item 86). A file reaches the row's
pass only if its name or its text matches one of them. A file that matches none is **not asked**,
and the row records it by name with the reason, *no term matched*. That is a statement about what
was sent, never about what the file holds: a file not asked is not a file in which nothing was
found.

THE RULE, stated once (:func:`matches`)
---------------------------------------

* Both sides are folded the same way: case folded, typographic quotes and dashes set aside, and
  every run of characters that is not a letter or a digit read as one space. A file name such as
  ``ENGL_1000-Syllabus_Spring.docx`` therefore reads ``engl 1000 syllabus spring docx``.
* A term matches **whole words**: ``objective`` matches *objective* and *objectives* (a trailing
  ``s`` or ``es`` is allowed) but not *objectively*; ``clo`` matches *CLO 3* but not *close*.
* A term ending in ``*`` also matches longer words it begins: ``assess*`` matches *assess*,
  *assessment* and *assessments*.
* A phrase matches its words in order with anything that is not a letter or a digit between them:
  ``learning outcome`` matches *Learning Outcomes* and *learning-outcome*.

Nothing here is approximate and nothing calls a model: whether a file was sent is a fact anyone can
check by searching the file for the terms the pack lists.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from functools import lru_cache

#: Why a file was not sent to a row, in the words the row records (item 95).
NO_TERM_MATCHED = "no term matched"

_NOT_WORD = re.compile(r"[^0-9a-z]+")


def fold(text: str) -> str:
    """``text`` as the filter reads it: case folded, accents set aside, non-word runs as spaces."""
    decomposed = unicodedata.normalize("NFKD", text or "")
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " " + _NOT_WORD.sub(" ", stripped.casefold()).strip() + " "


@lru_cache(maxsize=512)
def _pattern(term: str) -> re.Pattern[str] | None:
    prefix = term.rstrip().endswith("*")
    words = fold(term.rstrip().rstrip("*")).split()
    if not words:
        return None
    body = r" ".join(re.escape(word) for word in words)
    tail = r"[0-9a-z]*" if prefix else r"(?:e?s)?"
    return re.compile(rf" {body}{tail} ")


def pattern_for(terms: Sequence[str]) -> re.Pattern[str] | None:
    """One pattern matching any of ``terms`` on folded text, or ``None`` when there are none."""
    parts = [p.pattern for term in terms if (p := _pattern(term)) is not None]
    if not parts:
        return None
    # Each alternative opens and closes on a space, and a match consumes both. ``(?=...)`` keeps
    # the closing space unconsumed so that two adjacent matching words both count.
    return re.compile("|".join(f"(?:{part[:-1]}(?= ))" for part in parts))


def matches(terms: Sequence[str], *texts: str) -> bool:
    """Whether any of ``terms`` matches any of ``texts`` by the rule in the module docstring."""
    pattern = pattern_for(tuple(terms))
    if pattern is None:
        return False
    return any(pattern.search(fold(text)) for text in texts if text)


def matched_terms(terms: Iterable[str], *texts: str) -> tuple[str, ...]:
    """The terms that match any of ``texts``, in the order given. For tests and measurement."""
    folded = [fold(text) for text in texts if text]
    out = []
    for term in terms:
        pattern = _pattern(term)
        if pattern is not None and any(pattern.search(text) for text in folded):
            out.append(term)
    return tuple(out)


__all__ = ["NO_TERM_MATCHED", "fold", "matched_terms", "matches", "pattern_for"]
