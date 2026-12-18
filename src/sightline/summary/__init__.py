"""A short evidence summary per criterion, drafted by the model at run time (roadmap item 97).

**The one place Sightline shows prose a model wrote** (SPEC §01, as decided 2026-12-17). Everything
else a model does here is locate and quote; this drafts two to four sentences of what was located
for one criterion, from that criterion's verified quotes and computed counts only, and **code
decides whether anyone sees them**. The pieces:

:mod:`~sightline.summary.digest`
    The criterion's evidence as the model sees it, with an id for each source it may cite.
:mod:`~sightline.summary.check`
    The check a draft must pass: every cited place in the evidence, every figure and quoted phrase
    the evidence's own, no rating, and the register lint.
:mod:`~sightline.summary.draft`
    The run-time stage's loop: one call per criterion, parsed and checked, recorded in the review
    file whatever the outcome.
:mod:`~sightline.summary.shown`
    What a surface shows: the stored draft checked again against the evidence, or why not.

**A summary is never a rating and never a verdict.** It is labelled as the model's draft wherever it
is shown, each sentence carries the places it names as links, and the reviewer can rewrite it. The
reviewer's text — recorded in the run store, with who saved it — is what a report prints
(:func:`approved_summaries`); a draft nobody saved is not.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .check import (
    SUMMARY_MAX,
    DraftSentence,
    Refusal,
    RefusalNote,
    check_draft,
    parse_draft,
)
from .digest import EvidenceDigest, Source, build_digest, build_digests
from .draft import (
    CriterionSummary,
    SummaryState,
    draft_summaries,
    draft_summary,
    rating_words,
    summaries_of,
)
from .shown import Shown, ShownSentence, ShownSummary, shown_summary

if TYPE_CHECKING:  # pragma: no cover - typing only
    from ..store import RunStore

#: The longest summary text a reviewer may save. A summary is a few sentences; this bounds a paste.
EDIT_MAX = 4000


def approved_summaries(store: RunStore, course_id: str) -> dict[str, str]:
    """The summary text a report prints for each criterion: the reviewer's latest saved text.

    A criterion with no saved text is absent: a draft the reviewer never saved is the model's, and
    no report prints it as approved (roadmap items 97 and 99).
    """
    return {code: edit.text for code, edit in store.latest_summary_edits(course_id).items()}


__all__ = [
    "EDIT_MAX",
    "SUMMARY_MAX",
    "CriterionSummary",
    "DraftSentence",
    "EvidenceDigest",
    "Refusal",
    "RefusalNote",
    "Shown",
    "ShownSentence",
    "ShownSummary",
    "Source",
    "SummaryState",
    "approved_summaries",
    "build_digest",
    "build_digests",
    "check_draft",
    "draft_summaries",
    "draft_summary",
    "parse_draft",
    "rating_words",
    "shown_summary",
    "summaries_of",
]
