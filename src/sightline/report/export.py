"""Exporting one reviewed course: two PDFs and the workbook, through the gate (items 14, 16, 99).

One function, called by both ways a person exports — ``python -m sightline.report export`` and the
review screen's export control — so the two cannot disagree about what an export holds. It reads
the course back from its review file (nothing is re-run), takes the reviewer's latest rating and
comment per row from the override record (operator decision Q2, 2026-10-29), builds every
artifact, and only then writes them, so a failure leaves no half an export behind. All carry one
timestamp: when the review was opened, never the clock.

Since roadmap item 99 (decided 2026-12-17) an export is:

- ``course-report.pdf`` — the short course report addressed to the faculty member
  (:mod:`sightline.report.course`);
- ``evidence-report.pdf`` — the PDF for the designer (:mod:`sightline.report.model`), retitled;
- ``review.xlsx`` — the workbook, unchanged.

**Nothing is written until the reviewer has rated every criterion.** The refusal
(:class:`~sightline.report.course.UnratedCriteriaError`) names each unrated criterion, and comes
before any artifact is built.
"""

from __future__ import annotations

from pathlib import Path

from ..batch.gate import ExportGate
from ..paths import DataPaths
from ..rubric.overrides import latest_overrides
from ..rubric.states import Rating
from ..store import RunStore
from ..suggest import accepted_suggestions
from ..summary import approved_summaries
from ..workbook import build_workbook, export_workbook, to_xlsx
from .course import UnratedCriteriaError, build_course_report, unrated_criteria
from .loader import read_review
from .model import build_report
from .pdf import COURSE_REPORT_FILENAME, EVIDENCE_FILENAME, export_report, to_course_pdf, to_pdf


def export_course(store: RunStore, paths: DataPaths, course_id: str) -> list[Path]:
    """Write the course report, the evidence report and the workbook; return where they went.

    Raises :class:`~sightline.batch.gate.ReviewNotOpenedError` for a course nobody opened the
    review of (before reading anything), ``KeyError`` for a course the store does not know,
    :class:`~sightline.report.course.UnratedCriteriaError` while a criterion has no rating
    recorded by the reviewer, and :class:`~sightline.report.loader.ReviewFileError`,
    :class:`~sightline.report.model.ReportError` or :class:`~sightline.workbook.WorkbookError`
    when the artifacts cannot be built as promised.
    """
    gate = ExportGate(store, paths)
    opened = gate.require_open(course_id)
    review = read_review(paths, store, course_id)
    records = latest_overrides(store, course_id)
    overrides = {code: Rating(record.human_rating) for code, record in records.items()}
    unrated = unrated_criteria(review, overrides)
    if unrated:
        raise UnratedCriteriaError(unrated)
    # The note the reviewer recorded with their latest rating: the course report's comment.
    comments = {code: record.note for code, record in records.items() if record.note}
    # The summary text a reviewer saved per criterion (roadmap item 97); a draft nobody saved is
    # not printed.
    summaries = approved_summaries(store, course_id)
    # The revision suggestions the reviewer accepted or edited for the current rating (roadmap
    # item 98); a draft, a deleted suggestion and one drafted for an earlier rating are not.
    suggestions = accepted_suggestions(store, course_id, overrides)
    course_report = to_course_pdf(
        build_course_report(
            review,
            created=opened,
            ratings=overrides,
            comments=comments,
            summaries=summaries,
            suggestions=suggestions,
        )
    )
    evidence = to_pdf(
        build_report(
            review,
            created=opened,
            overrides=overrides,
            summaries=summaries,
            suggestions=suggestions,
        )
    )
    workbook = to_xlsx(
        build_workbook(
            review.projection,
            review.pack,
            base_url=review.base_url or "",
            created=opened,
            report=review.report,
            extractions=review.extractions,
            course_id=review.course_id,
            overrides=overrides,
        )
    )
    return [
        export_report(gate, course_id, course_report, COURSE_REPORT_FILENAME),
        export_report(gate, course_id, evidence, EVIDENCE_FILENAME),
        export_workbook(gate, course_id, workbook),
    ]


__all__ = ["export_course"]
