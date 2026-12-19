"""The two PDF reports, and reading a finished course back from its review file (items 14, 99).

- :mod:`sightline.report.loader` turns a review file into the live objects the voice layer takes.
- :mod:`sightline.report.model` arranges the rendered review into the evidence report's sections.
- :mod:`sightline.report.course` builds the course report for the faculty member (item 99).
- :mod:`sightline.report.pdf` prints either model to PDF bytes.
- :mod:`sightline.report.export` writes both PDFs and the workbook through the export gate, and
  only through it, once the reviewer has rated every criterion. ``python -m sightline.report export
  COURSE`` and the review screen's export control both call it.
"""

from __future__ import annotations

from .course import CourseReport, UnratedCriteriaError, build_course_report, unrated_criteria
from .export import export_course
from .loader import LoadedReview, ReviewFileError, load_review, parse_review, read_review
from .model import ReportError, ReportModel, build_report
from .pdf import (
    COURSE_REPORT_FILENAME,
    EVIDENCE_FILENAME,
    course_html,
    export_report,
    to_course_pdf,
    to_html,
    to_pdf,
)

__all__ = [
    "COURSE_REPORT_FILENAME",
    "EVIDENCE_FILENAME",
    "CourseReport",
    "LoadedReview",
    "ReportError",
    "ReportModel",
    "ReviewFileError",
    "UnratedCriteriaError",
    "build_course_report",
    "build_report",
    "course_html",
    "export_course",
    "export_report",
    "load_review",
    "parse_review",
    "read_review",
    "to_course_pdf",
    "to_html",
    "to_pdf",
    "unrated_criteria",
]
