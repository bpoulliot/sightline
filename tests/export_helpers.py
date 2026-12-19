"""Rating every criterion before an export, for the tests that export (roadmap item 99).

Since item 99 an export is refused while a criterion has no rating recorded by the reviewer. A test
about something else that exports a course records one first: the proposal confirmed on each row
nobody rated yet, so a rating the test recorded on purpose is kept.
"""

from __future__ import annotations

from sightline.paths import DataPaths
from sightline.report.loader import read_review
from sightline.rubric.overrides import MachineProposal, latest_overrides, record_override
from sightline.store import RunStore


def rate_every_criterion(
    store: RunStore, paths: DataPaths, course_id: str, *, reviewer: str = "Test reviewer"
) -> int:
    """Record the proposal as the reviewer's rating on every row with none; return how many."""
    projection = read_review(paths, store, course_id).projection
    rated = latest_overrides(store, course_id)
    count = 0
    for row in projection.rows:
        if row.code in rated:
            continue
        record_override(
            store,
            course_id=course_id,
            proposal=MachineProposal.from_projection(projection, row.code),
            human=row.rating,
            reviewer=reviewer,
        )
        count += 1
    return count
