"""Revision suggestions, drafted by the model when a rating is saved and approved by the reviewer.

Roadmap item 98 (decided 2026-12-17, operator; SPEC §01's exemption). When a reviewer records a
rating, a job is queued (:func:`should_queue`, :meth:`sightline.store.RunStore.
queue_suggestion_job`) and :class:`~.queue.SuggestionQueue` drafts it behind any run: one to three
concrete suggestions naming the Canvas items they concern, or at most one optional enhancement for
a criterion rated Sufficiently Present, from the criterion's summary, evidence, rating and comment
(:mod:`.brief`, :mod:`.draft`). The draft is checked in code before it is kept.

**Only accepted text leaves the review screen.** A suggestion is a draft until the reviewer accepts
it as written or edits it; either records the text with who did it, and deleting records that too
(append-only, :class:`sightline.models.SuggestionAction`). **A rating changed later makes every
suggestion drafted for the old one stale**, accepted or not: it is listed as stale, never exported,
and a fresh draft is queued for the new rating. :func:`accepted_suggestions` is what a report
prints.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from ..models import Suggestion, SuggestionAction, SuggestionJob
from ..rubric.states import Rating
from ..store import RunStore
from .brief import NOT_DRAFTED_FOR, SUGGESTION_MAX
from .queue import SuggestionQueue

#: The longest text a reviewer may save for one suggestion.
EDIT_MAX = 1000

#: The job statuses after which a re-saved, unchanged rating queues a fresh draft.
RETRIED = frozenset({"failed", "refused", "superseded"})


@dataclass(frozen=True, slots=True)
class Shown:
    """One suggestion and what the reviewer last did with it (``None``: still a draft)."""

    suggestion: Suggestion
    action: SuggestionAction | None

    @property
    def state(self) -> str:
        """``draft``, ``accepted`` (as written), ``edited`` or ``deleted``."""
        if self.action is None:
            return "draft"
        return {"accept": "accepted", "edit": "edited", "delete": "deleted"}[self.action.action]

    @property
    def text(self) -> str:
        """The text the reviewer approved, else the model's."""
        if self.action is not None and self.action.text:
            return self.action.text
        return self.suggestion.text

    @property
    def approved(self) -> bool:
        return self.state in ("accepted", "edited")


@dataclass(frozen=True, slots=True)
class CriterionSuggestions:
    """One criterion's suggestions as the screen shows them."""

    #: The latest job, whatever its status; ``None`` when no rating has queued one.
    job: SuggestionJob | None
    #: Whether that job is for the reviewer's current rating. False: everything is stale.
    current: bool
    #: The current job's suggestions, deleted ones included.
    shown: tuple[Shown, ...] = ()
    #: Suggestions drafted for a rating since changed: listed, never exported.
    stale: tuple[Shown, ...] = field(default_factory=tuple)


def should_queue(latest: SuggestionJob | None, rating: Rating) -> bool:
    """Whether saving ``rating`` queues a fresh draft, given the criterion's latest job.

    None for a rating no suggestion is drafted for (Not Applicable). A first rating queues one, and
    so does a changed rating. An unchanged rating queues one only when the last draft failed or
    was refused, so recording it again is how a reviewer asks again.
    """
    if rating in NOT_DRAFTED_FOR:
        return False
    if latest is None:
        return True
    return latest.rating != rating.value or latest.status in RETRIED


def suggestions_by_criterion(
    store: RunStore, course_id: str, ratings: Mapping[str, Rating]
) -> dict[str, CriterionSuggestions]:
    """Each criterion's suggestions, against the reviewer's current rating per criterion."""
    jobs = store.suggestion_jobs(course_id)
    latest = {job.criterion: job for job in jobs}
    actions = store.latest_suggestion_actions(course_id)
    by_job: dict[int, list[Shown]] = {}
    for item in store.suggestions(course_id):
        by_job.setdefault(item.job_id, []).append(Shown(item, actions.get(item.id)))
    out: dict[str, CriterionSuggestions] = {}
    for code, job in latest.items():
        rating = ratings.get(code)
        current = rating is not None and job.rating == rating.value
        stale: list[Shown] = []
        for earlier in jobs:
            if earlier.criterion == code and (earlier.id != job.id or not current):
                stale.extend(by_job.get(earlier.id, ()))
        out[code] = CriterionSuggestions(
            job=job,
            current=current,
            shown=tuple(by_job.get(job.id, ())) if current else (),
            stale=tuple(entry for entry in stale if entry.state != "deleted"),
        )
    return out


@dataclass(frozen=True, slots=True)
class Accepted:
    """One suggestion a report prints: the reviewer's approved text."""

    text: str
    optional: bool


def accepted_suggestions(
    store: RunStore, course_id: str, ratings: Mapping[str, Rating]
) -> dict[str, tuple[Accepted, ...]]:
    """What a report prints per criterion: accepted or edited suggestions of the current rating's
    draft, in the order drafted. A draft, a deleted suggestion and a stale one are never in it."""
    out: dict[str, tuple[Accepted, ...]] = {}
    for code, entry in suggestions_by_criterion(store, course_id, ratings).items():
        approved = tuple(
            Accepted(text=" ".join(item.text.split()), optional=item.suggestion.optional)
            for item in entry.shown
            if item.approved
        )
        if approved:
            out[code] = approved
    return out


__all__ = [
    "EDIT_MAX",
    "SUGGESTION_MAX",
    "Accepted",
    "CriterionSuggestions",
    "Shown",
    "SuggestionQueue",
    "accepted_suggestions",
    "should_queue",
    "suggestions_by_criterion",
]
