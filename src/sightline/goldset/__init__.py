"""The gold set's instrument (roadmap item 88): a counts-only comparison, run in place.

``python -m sightline.goldset COURSE_ID ...`` — see :mod:`sightline.goldset.compare` and
``docs/GOLD-SET.md``.
"""

from .compare import (
    FIGURES,
    FORMAT,
    NOTE_TAGS,
    OUTCOMES,
    CourseReview,
    GoldSetError,
    ReviewedRow,
    assert_counts_only,
    compare,
    note_tag,
    outcome,
    read_course,
    render,
)

__all__ = [
    "FIGURES",
    "FORMAT",
    "NOTE_TAGS",
    "OUTCOMES",
    "CourseReview",
    "GoldSetError",
    "ReviewedRow",
    "assert_counts_only",
    "compare",
    "note_tag",
    "outcome",
    "read_course",
    "render",
]
