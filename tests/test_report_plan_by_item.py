"""The PDF's action plan lists Canvas items; the workbook keeps the rubric's shape (item 90).

Decided 2026-12-16 (operator): faculty fix a page at a time, so the PDF's plan lists Canvas items,
each with every observation located on it and a link to its edit screen where Canvas has one.
Within an item: the instrument's priority, then the criterion's proposed band, then course order.
Items by the highest priority on them, then course order; observations about the whole course
first. The workbook does not change.

The reviews here are the committed synthetic sample review with its observations replaced by a
handful of invented ones, so every expectation is stated in full below.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import datetime
from pathlib import Path

import pytest

from pdf_reader import read_pdf
from sightline.detect.base import Finding, Location, Severity, Tier
from sightline.detect.runner import DetectionReport
from sightline.model import ArtifactKind, edit_path
from sightline.report import build_report, parse_review, to_pdf
from sightline.report.loader import LoadedReview
from sightline.report.model import ReportModel, course_order
from sightline.voice import Voice
from sightline.workbook import build_workbook, to_xlsx

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample-report"
BASE = "https://canvas.example.edu"
COURSE = "/courses/4410"

#: Three criteria of the reference pack with a check bound, one per priority: Essential,
#: Important, and the mobile block's null priority.
ESSENTIAL, IMPORTANT, UNFLAGGED = "ACD 3", "OREP 5", "MOB 4"


@pytest.fixture(scope="module")
def sample() -> LoadedReview:
    return parse_review((SAMPLE / "review.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def opened() -> datetime:
    return datetime.fromisoformat(json.loads((SAMPLE / "render.json").read_text())["opened_at"])


def _page(slug: str, title: str, line: int) -> Location:
    return Location(
        artifact_id=f"page:{slug}",
        artifact_kind=ArtifactKind.PAGE,
        title=title,
        canvas_path=f"{COURSE}/pages/{slug}",
        within=f"image {line}",
        line=line,
    )


def _course() -> Location:
    return Location(
        artifact_id="course:4410",
        artifact_kind=ArtifactKind.COURSE,
        title="Introduction to Synthetic Studies",
        canvas_path=COURSE,
    )


def _finding(detector: str, location: Location, observed: str) -> Finding:
    return Finding(
        detector=detector,
        code="planted",
        severity=Severity.FRICTION,
        tier=Tier.A,
        location=location,
        observed=observed,
        examined=4,
    )


def _with_findings(
    review: LoadedReview, planted: dict[str, list[tuple[Location, str]]], walked: list[str]
) -> LoadedReview:
    """``review`` with every observation removed, then ``planted`` put on the named rows.

    ``walked`` is the order the one detection result lists its observations in, by artifact id:
    the course order the review file records. No quotes, so nothing else records one.
    """
    rows = []
    every: list[Finding] = []
    for row in review.projection.rows:
        contributions = tuple(
            dataclasses.replace(contribution, findings=()) for contribution in row.contributions
        )
        if row.code in planted:
            assert contributions, f"{row.code} has no check bound in the sample"
            first = contributions[0]
            findings = tuple(
                _finding(first.detector, location, observed)
                for location, observed in planted[row.code]
            )
            every.extend(findings)
            contributions = (dataclasses.replace(first, findings=findings), *contributions[1:])
        rows.append(dataclasses.replace(row, contributions=contributions))
    rank = {artifact: index for index, artifact in enumerate(walked)}
    result = dataclasses.replace(
        review.report.results[0],
        findings=tuple(sorted(every, key=lambda f: rank[f.location.artifact_id])),
    )
    return dataclasses.replace(
        review,
        projection=dataclasses.replace(review.projection, rows=tuple(rows)),
        report=DetectionReport(results=(result,)),
        extractions={},
    )


def _plan(model: ReportModel) -> list[tuple[str, str | None, list[str]]]:
    return [
        (item.title.text, item.edit.url if item.edit else None, [f.code for f in item.fixes])
        for item in model.plan
    ]


# -- the decided order -----------------------------------------------------------------------------


def test_three_criteria_on_two_pages_give_two_page_groups_in_the_decided_order(
    sample, opened
) -> None:
    one, two = _page("page-one", "Page One", 4), _page("page-two", "Page Two", 2)
    review = _with_findings(
        sample,
        {
            ESSENTIAL: [(_page("page-two", "Page Two", 9), "alt is the file name")],
            IMPORTANT: [(one, "heading level skipped"), (two, "heading level skipped")],
            UNFLAGGED: [(_page("page-one", "Page One", 1), "table wider than the screen")],
        },
        # Page One comes first in course order; Page Two carries the only Essential observation.
        walked=["page:page-one", "page:page-two"],
    )
    model = build_report(review, created=opened)
    assert model.violations() == []
    assert _plan(model) == [
        ("Page Two", f"{BASE}{COURSE}/pages/page-two/edit", [ESSENTIAL, IMPORTANT]),
        ("Page One", f"{BASE}{COURSE}/pages/page-one/edit", [IMPORTANT, UNFLAGGED]),
    ]
    for item in model.plan:
        assert not item.course
        assert item.link.url == item.edit.url.removesuffix("/edit")
        assert item.link.label.text == item.title.text
    # Each line is the voice layer's observation sentence, naming the place, in register A.
    lines = [fix.sentence for item in model.plan for fix in item.fixes]
    assert {s.role for s in lines} == {"finding"} and {s.register for s in lines} == {"A"}
    assert "alt is the file name" in lines[0].text and "Page Two" in lines[0].text
    # Every observation is in the plan once, and nothing else is.
    assert len(lines) == 4


def test_course_order_decides_between_items_of_the_same_priority(sample, opened) -> None:
    planted = {
        ESSENTIAL: [
            (_page("page-one", "Page One", 3), "alt is the file name"),
            (_page("page-two", "Page Two", 3), "alt is the file name"),
        ]
    }
    forward = build_report(
        _with_findings(sample, planted, walked=["page:page-one", "page:page-two"]), created=opened
    )
    backward = build_report(
        _with_findings(sample, planted, walked=["page:page-two", "page:page-one"]), created=opened
    )
    assert [item.title.text for item in forward.plan] == ["Page One", "Page Two"]
    assert [item.title.text for item in backward.plan] == ["Page Two", "Page One"]


def test_within_an_item_the_band_comes_before_course_order(sample, opened) -> None:
    rows = {row.code: row for row in sample.projection.rows}
    # Two Essential criteria in different bands; the larger band's observation sits lower down.
    major = dataclasses.replace(rows["ACD 2"], rating=type(rows["ACD 2"].rating).MAJOR)
    review = dataclasses.replace(
        sample,
        projection=dataclasses.replace(
            sample.projection,
            rows=tuple(major if row.code == "ACD 2" else row for row in sample.projection.rows),
        ),
    )
    review = _with_findings(
        review,
        {
            ESSENTIAL: [(_page("page-one", "Page One", 1), "alt is the file name")],
            "ACD 2": [(_page("page-one", "Page One", 40), "1.9:1")],
        },
        walked=["page:page-one"],
    )
    model = build_report(review, created=opened)
    assert _plan(model)[0][2] == ["ACD 2", ESSENTIAL]


def test_an_observation_on_the_whole_course_forms_the_first_group(sample, opened) -> None:
    review = _with_findings(
        sample,
        {
            ESSENTIAL: [(_page("page-one", "Page One", 2), "alt is the file name")],
            UNFLAGGED: [(_course(), "no mobile app setting recorded")],
        },
        walked=["page:page-one", "course:4410"],
    )
    model = build_report(review, created=opened)
    first = model.plan[0]
    # First although its only observation carries no priority flag and it comes later in the walk.
    assert first.course and [f.code for f in first.fixes] == [UNFLAGGED]
    assert first.title.text == Voice().label("report_plan_course")[1].text
    assert first.link.url == f"{BASE}{COURSE}" and first.edit is None
    assert [item.title.text for item in model.plan[1:]] == ["Page One"]
    assert model.violations() == []


def test_an_edit_link_only_where_canvas_has_an_edit_screen() -> None:
    assert edit_path(f"{COURSE}/pages/start-here") == f"{COURSE}/pages/start-here/edit"
    assert edit_path(f"{COURSE}/assignments/9002") == f"{COURSE}/assignments/9002/edit"
    assert edit_path(f"{COURSE}/quizzes/8001") == f"{COURSE}/quizzes/8001/edit"
    assert edit_path(f"{COURSE}/discussion_topics/6001") == f"{COURSE}/discussion_topics/6001/edit"
    for none in (
        COURSE,
        f"{COURSE}/assignments/syllabus",
        f"{COURSE}/files/5005",
        f"{COURSE}/files?search_term=handout.docx",
        f"{COURSE}/modules#module_3002",
        f"{COURSE}/modules/items/33003",
        f"{COURSE}/outcomes#outcome_7102",
    ):
        assert edit_path(none) is None, none


def test_course_order_merges_the_recorded_walks_and_is_deterministic() -> None:
    # Every walk is a subsequence of a b c d e: the merge recovers it, whichever walk is first.
    walks = [("b", "d"), ("a", "b", "c"), ("c", "d", "e")]
    assert list(course_order(walks)) == ["a", "b", "c", "d", "e"]
    assert list(course_order(reversed(walks))) == ["a", "b", "c", "d", "e"]
    # Two walks that disagree: first seen wins, and the same input gives the same output.
    assert list(course_order([("x", "y"), ("y", "x")])) == ["x", "y"]
    assert course_order([("x", "y"), ("y", "x")]) == course_order([("x", "y"), ("y", "x")])
    assert course_order([]) == {}


# -- the sample, the workbook, and the PDF ---------------------------------------------------------


def test_the_sample_plan_lists_every_observation_once_by_canvas_item(sample, opened) -> None:
    model = build_report(sample, created=opened)
    planned = sorted((fix.code, fix.sentence.text) for item in model.plan for fix in item.fixes)
    rendered = {row.code: row for row in sample.render().rows}
    expected = sorted(
        (row.code, sentence.text)
        for row in sample.projection.rows
        for sentence in rendered[row.code].by_role("finding")
    )
    assert planned == expected and planned
    ids = [item.link.url for item in model.plan]
    assert len(ids) == len(set(ids)), "a Canvas item is listed twice"
    for item in model.plan:
        assert {fix.sentence.link for fix in item.fixes} == {item.link.url}


def test_the_workbook_is_byte_identical_to_the_committed_one(sample, opened) -> None:
    """Item 90 leaves the workbook's shape alone: the review of record keeps the rubric's shape.

    The committed workbook moved once since, for item 91's how-to column on the Action Plan sheet.
    """
    data = to_xlsx(
        build_workbook(
            sample.projection,
            sample.pack,
            base_url=sample.base_url or "",
            created=opened,
            report=sample.report,
            extractions=sample.extractions,
            course_id=sample.course_id,
        )
    )
    assert data == (SAMPLE / "review.xlsx").read_bytes()


def test_the_pdf_prints_each_item_with_its_edit_link(sample, opened) -> None:
    review = _with_findings(
        sample,
        {
            ESSENTIAL: [(_page("page-two", "Page Two", 9), "alt is the file name")],
            IMPORTANT: [(_page("page-one", "Page One", 4), "heading level skipped")],
            UNFLAGGED: [(_course(), "no mobile app setting recorded")],
        },
        walked=["page:page-one", "page:page-two", "course:4410"],
    )
    pages = read_pdf(to_pdf(build_report(review, created=opened)))
    links = [link for page in pages for link in page.links]
    assert f"{BASE}{COURSE}/pages/page-two/edit" in links
    assert f"{BASE}{COURSE}/pages/page-one/edit" in links
    text = " ".join(" ".join(page.text.split()) for page in pages)
    course = Voice().label("report_plan_course")[1].text
    edit = Voice().label("report_plan_edit")[1].text
    assert text.index(course) < text.index("Page Two") < text.index("Page One")
    assert text.count(edit) == 2
