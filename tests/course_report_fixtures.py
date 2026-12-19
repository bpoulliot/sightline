"""A reviewed RSI review of the synthetic sample course, for the course report's tests (item 99).

The sample course's RSI review is the suite's (``test_report_full_sections._payload``: the synthetic
``examples/sample-course`` through the RSI pack, with the scripted stand-in extractions). A review
records no ratings, comments, saved summaries or accepted suggestions of its own, so this module
supplies a reviewer's, every word of it invented, sized from what items 97 and 98 measured on the
model host rather than picked to fit:

- **ratings**: the proposal confirmed wherever the pass proposed a rating; RSI 1, 2, 13 and 14
  (proposed No Response) and the two questions (15, 16) given one; RSI 6 raised to Major Revision,
  so the colour is yellow and every part of the report prints;
- **a comment** on every criterion rated below Sufficiently Present;
- **an approved summary** on every criterion with something located or counted (the criteria item
  97's stage drafts for), each :data:`SUMMARY_CHARS` long — the median of the ten drafts measured
  in ``measurements/97-evidence-summary/drafts.json``;
- **accepted suggestions**: ``per_revision`` on each criterion rated Minor, Moderate or Major, each
  :data:`SUGGESTION_CHARS` long — the median of the nineteen drafted in
  ``measurements/98-revision-suggestions/drafts.json``; and one optional enhancement on each
  criterion rated Sufficiently Present.
"""

from __future__ import annotations

from collections.abc import Mapping

from sightline.report import LoadedReview
from sightline.rubric.states import Rating
from sightline.suggest import Accepted

#: The median length of the evidence summaries measured for item 97, in characters.
SUMMARY_CHARS = 595
#: The median length of the revision suggestions measured for item 98, in characters.
SUGGESTION_CHARS = 224
#: A reviewer's comment: one or two sentences.
COMMENT_CHARS = 130

#: The reviewer's ratings by RSI code (see the module docstring).
RATINGS: Mapping[str, Rating] = {
    "1": Rating.MINOR,
    "2": Rating.SUFFICIENTLY_PRESENT,
    "3": Rating.MINOR,
    "4": Rating.MINOR,
    "5": Rating.SUFFICIENTLY_PRESENT,
    "6": Rating.MAJOR,
    "7": Rating.MINOR,
    "8": Rating.MINOR,
    "9": Rating.MINOR,
    "10": Rating.MINOR,
    "11": Rating.MINOR,
    "12": Rating.MINOR,
    "13": Rating.MODERATE,
    "14": Rating.MINOR,
    "15": Rating.SUFFICIENTLY_PRESENT,
    "16": Rating.MODERATE,
    "17": Rating.MINOR,
    "18": Rating.MINOR,
}

#: Invented sentences about the synthetic course's own items, cycled to size each text.
_SENTENCES = (
    "The Start Here page and the Syllabus both describe how the weekly modules are organised.",
    "Module 1 Overview names the readings for the week but not the activities that follow them.",
    "The Week 2 Discussion asks learners to reply to two classmates and states a due date.",
    "The Final Project assignment lists its deliverables and links a rubric for the work.",
    "The Lab Report assignment states a due date and a file type but names no criteria.",
    "Announcements in weeks one, four and nine point learners to the next module's tasks.",
    "The Course Schedule page lists each week's topic beside the module that covers it.",
    "Module 2 Quiz gives a time limit and the number of attempts in its description.",
    "Three images on the Start Here page carry file names where a description would go.",
    "Two links in Module 3 read only as a web address rather than naming where they lead.",
)


def _text(code: str, salt: int, chars: int) -> str:
    """``chars`` characters of the pool's sentences, give or take a word, starting at a place fixed
    by ``code`` and ``salt``: cut at the last whole word and closed with a full stop, so each text
    is the measured median's length rather than a whole number of pool sentences."""
    index = (int(code) * 3 + salt) % len(_SENTENCES)
    out = ""
    while len(out) <= chars:
        out += _SENTENCES[index % len(_SENTENCES)] + " "
        index += 1
    cut = out[: chars - 1].rsplit(" ", 1)[0].rstrip(".,; ")
    return cut + "."


def with_evidence(review: LoadedReview) -> tuple[str, ...]:
    """The criteria with something located or counted: the ones item 97 drafts a summary for."""
    out = []
    for row in review.projection.rows:
        extraction = review.extractions.get(row.code)
        quotes = len(extraction.result.evidence) if extraction is not None else 0
        if row.findings or quotes:
            out.append(row.code)
    return tuple(out)


def comments() -> dict[str, str]:
    return {
        code: _text(code, 1, COMMENT_CHARS)
        for code, rating in RATINGS.items()
        if rating is not Rating.SUFFICIENTLY_PRESENT
    }


def summaries(review: LoadedReview) -> dict[str, str]:
    return {code: _text(code, 2, SUMMARY_CHARS) for code in with_evidence(review)}


def suggestions(per_revision: int = 2) -> dict[str, tuple[Accepted, ...]]:
    out: dict[str, tuple[Accepted, ...]] = {}
    for code, rating in RATINGS.items():
        if rating is Rating.SUFFICIENTLY_PRESENT:
            out[code] = (Accepted(text=_text(code, 7, SUGGESTION_CHARS), optional=True),)
        elif rating in (Rating.MINOR, Rating.MODERATE, Rating.MAJOR):
            out[code] = tuple(
                Accepted(text=_text(code, 3 + index, SUGGESTION_CHARS), optional=False)
                for index in range(per_revision)
            )
    return out
