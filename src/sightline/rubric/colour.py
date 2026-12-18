"""The course colour: one figure for the course, from the reviewer's recorded ratings (item 96).

**The one course-level figure** (decided 2026-12-17, operator; SPEC §07 and §11 carry the note).
Everything else in Sightline is per criterion and never added up; this is the exception, and it is
narrow on purpose:

- **Only the reviewer's ratings.** The input is the latest rating the reviewer recorded per
  criterion (:func:`sightline.rubric.overrides.reviewer_ratings`). A proposal never enters: the
  function is not handed one, so it cannot read one.
- **Proportional, so it serves 18-row RSI and 68-row 3.1.3 alike.** The denominator is the rated
  criteria. A criterion is left out only where **the reviewer recorded** Not Applicable; a
  *proposal* of Not Applicable that the reviewer has not rated is unrated, and holds the colour back
  like any other unrated criterion.
- **The rule**, in this order: red at Major Revision on :data:`RED_MAJOR_SHARE` or more of the rated
  criteria; else yellow at any Major Revision, or at Moderate and Major Revision together on
  :data:`YELLOW_MODERATE_MAJOR_SHARE` or more; else green. The arithmetic is exact
  (:class:`fractions.Fraction`), so a boundary is never moved by a float.
- **Nothing while any criterion is unrated.** A course with every criterion left out as Not
  Applicable has nothing to put a colour on either, and gets none.

A recorded *No Response* is a rating the reviewer recorded, so it counts among the rated criteria,
at neither Moderate nor Major Revision. That is a reading of "the rated criteria", taken in the
build and recorded in roadmap item 96's entry.

The counts the colour came from travel with it (:class:`CourseColour`), so whatever prints the
colour prints them beside it and the colour can be checked by hand.
"""

from __future__ import annotations

import enum
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

from .states import Rating

#: Red when Major Revision is at least this share of the rated criteria (item 96).
RED_MAJOR_SHARE = Fraction(15, 100)

#: Otherwise yellow when Moderate and Major Revision together are at least this share, or when any
#: criterion is at Major Revision (item 96).
YELLOW_MODERATE_MAJOR_SHARE = Fraction(20, 100)


class Colour(enum.StrEnum):
    """The three lamps, in the order a stoplight shows them."""

    RED = "red"
    YELLOW = "yellow"
    GREEN = "green"


@dataclass(frozen=True, slots=True)
class CourseColour:
    """The colour, or why there is none, and every count it came from."""

    #: ``None`` while a criterion is unrated, or when every criterion was left out.
    colour: Colour | None
    #: Criteria with no rating recorded by the reviewer, in the order they were given.
    unrated: tuple[str, ...]
    #: Criteria the reviewer recorded as Not Applicable: left out of the denominator.
    excluded: tuple[str, ...]
    #: The denominator: the rated criteria, less those left out.
    rated: int
    major: int
    moderate: int


def course_colour(criteria: Sequence[str], ratings: Mapping[str, Rating]) -> CourseColour:
    """The course colour for ``criteria`` (row codes) from the reviewer's ``ratings`` by code.

    ``ratings`` holds the reviewer's recorded ratings only. A rating for a code that is not among
    ``criteria`` (a switched-off optional section, say) is ignored.
    """
    unrated = tuple(code for code in criteria if code not in ratings)
    excluded = tuple(
        code for code in criteria if ratings.get(code) is Rating.NOT_APPLICABLE
    )
    counted = [
        ratings[code]
        for code in criteria
        if code in ratings and ratings[code] is not Rating.NOT_APPLICABLE
    ]
    rated = len(counted)
    major = sum(rating is Rating.MAJOR for rating in counted)
    moderate = sum(rating is Rating.MODERATE for rating in counted)
    colour: Colour | None
    if unrated or rated == 0:
        colour = None
    elif Fraction(major, rated) >= RED_MAJOR_SHARE:
        colour = Colour.RED
    elif major > 0 or Fraction(moderate + major, rated) >= YELLOW_MODERATE_MAJOR_SHARE:
        colour = Colour.YELLOW
    else:
        colour = Colour.GREEN
    return CourseColour(
        colour=colour,
        unrated=unrated,
        excluded=excluded,
        rated=rated,
        major=major,
        moderate=moderate,
    )


__all__ = [
    "RED_MAJOR_SHARE",
    "YELLOW_MODERATE_MAJOR_SHARE",
    "Colour",
    "CourseColour",
    "course_colour",
]
