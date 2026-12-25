"""A file named as the syllabus satisfies D01, with a note naming it (roadmap item 109).

D01 read the Syllabus screen's body and looked at no file, so a course whose syllabus is a Word or
PDF file was priced on GSOV 7 to 10 for having none. Decided 2026-12-24 (operator): the file
satisfies the check, the report says that the Syllabus screen is empty and names the file, and no
revision effort is counted. A course with neither still reads as it did.

Every course here is synthetic, and no model is involved.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import detector_fixtures as fx
from pdf_reader import read_pdf
from sightline.acquire import load_bundle
from sightline.app import create_app
from sightline.batch import CourseWork
from sightline.batch.pipeline import BundleSource, ReviewPipeline
from sightline.config import Settings
from sightline.detect.base import DetectorResult
from sightline.detect.objectives import ObjectivesStated
from sightline.detect.runner import DetectionReport, run_detectors
from sightline.detect.structure import SyllabusPresence
from sightline.model import CourseDocument
from sightline.paths import DataPaths
from sightline.report import build_report, load_review, to_pdf
from sightline.report.loader import LoadedReview
from sightline.rubric import project, shipped_packs
from sightline.rubric.project import Projection
from sightline.rubric.states import Rating
from sightline.voice import default_register, render_row
from sightline.workbook import build_workbook
from test_review_screen import articles, category, finished_course

REFERENCE = "uccs-oscqr-3-1-3"
ROWS = ("GSOV 7", "GSOV 8", "GSOV 9", "GSOV 10")
OPENED = datetime(2026, 12, 24, 12, 0, tzinfo=UTC)
NAME = "SYN 1010 Syllabus.docx"
#: The checks bound to the four rows: nothing else reaches them.
CHECKS = (SyllabusPresence(), ObjectivesStated())
EMPTY = "the Syllabus screen is empty, and this file is named as the syllabus"
WELCOME = fx.page("start-here", "<p>Welcome.</p>")


def d01(document: CourseDocument) -> DetectorResult:
    return SyllabusPresence().run(document)


def with_file(name: str, body: str | None = "") -> DetectorResult:
    """D01 over a course of one page and one file, its Syllabus screen holding ``body``."""
    screen = None if body is None else fx.syllabus(body)
    return d01(fx.course([WELCOME], syllabus=screen, files=[fx.course_file("5901", name)]))


# -- the check ------------------------------------------------------------------------------------


@pytest.mark.parametrize("body", [None, "", "<p> </p>"])
def test_a_file_named_as_the_syllabus_satisfies_the_check_with_a_note(body: str | None) -> None:
    result = with_file(NAME, body)
    assert result.clean and result.findings == () and result.questions == ()
    (note,) = result.stated
    assert (note.code, note.observed) == ("syllabus_in_a_file", EMPTY)
    assert note.location.title == NAME and note.examined == result.examined
    assert DetectorResult.from_dict(json.loads(json.dumps(result.to_dict()))) == result


@pytest.mark.parametrize(
    "name", ["syllabus.pdf", "SYN_1010_Syllabus_Fall.docx", "Course Information.pdf"]
)
def test_the_name_is_read_with_the_words_a_page_is(name: str) -> None:
    assert [entry.location.title for entry in with_file(name).stated] == [name]


@pytest.mark.parametrize("name", ["week-1-notes.pdf", "syllabus.png", "syllabuses-compared.pdf"])
def test_a_course_with_neither_reads_as_it_did(name: str) -> None:
    """Every field is the same as with no file at all, the count of what was examined included."""
    for body in (None, ""):
        screen = None if body is None else fx.syllabus(body)
        assert with_file(name, body) == d01(fx.course([WELCOME], syllabus=screen))
        assert len(with_file(name, body).findings) == 1


def test_a_syllabus_on_the_screen_is_not_compared_with_a_file() -> None:
    long = "<p>" + "This course runs for fifteen weeks online. " * 8 + "</p>"
    assert with_file(NAME, long).clean and with_file(NAME, long).stated == ()
    # A few words on the screen is a different observation, which the decision does not cover.
    short = with_file(NAME, "<p>See the file.</p>")
    assert [f.code for f in short.findings] == ["syllabus_shorter_than_a_syllabus"]
    assert short.stated == ()


def test_a_screen_acquisition_could_not_read_is_not_called_empty() -> None:
    document = fx.course(
        [WELCOME],
        files=[fx.course_file("5901", NAME)],
        examinations=[fx.refused("syllabus")],
    )
    (note,) = d01(document).stated
    assert "was not read" in note.observed and "empty" not in note.observed


# -- the rows, and every surface ------------------------------------------------------------------


def sample(name: str | None) -> CourseDocument:
    """The sample course with an empty Syllabus screen and, when named, one file."""
    course = load_bundle(Path(__file__).resolve().parents[1] / "examples" / "sample-course")
    assert course.syllabus is not None
    return dataclasses.replace(
        course,
        syllabus=dataclasses.replace(course.syllabus, body_html=""),
        files=() if name is None else (fx.course_file("5901", name),),
    )


def reviewed(name: str | None) -> tuple[DetectionReport, Projection]:
    report = run_detectors(sample(name), only=CHECKS)
    return report, project(shipped_packs()[REFERENCE], report)


def loaded_payload(name: str | None) -> dict[str, object]:
    pack = shipped_packs()[REFERENCE]
    report, projection = reviewed(name)
    work = CourseWork(
        reference="examples/sample-course",
        course_id="run-store-course",
        ordinal=0,
        document=sample(name),
        detection=report,
        projection=projection,
        rows=(),
    )
    payload = ReviewPipeline(source=BundleSource(), pack=pack).review(work)
    return json.loads(json.dumps(payload, sort_keys=True, default=str))


@pytest.fixture(scope="module")
def payload() -> dict[str, object]:
    return loaded_payload(NAME)


@pytest.fixture(scope="module")
def review(payload: dict[str, object]) -> LoadedReview:
    return load_review(payload)


def test_no_hours_are_charged_on_the_four_rows() -> None:
    without = {row.code: row for row in reviewed(None)[1].rows}
    report, projection = reviewed(NAME)
    rows = {row.code: row for row in projection.rows}
    for code in ROWS:
        assert [f.code for f in without[code].findings] == ["syllabus_empty"]
        assert without[code].rating.is_band and without[code].hours
        assert (rows[code].rating, rows[code].findings) == (Rating.NO_RESPONSE, ())
        assert not rows[code].hours
        assert [entry.location.title for entry in rows[code].stated] == [NAME]
    assert {code for code, row in rows.items() if row.stated} == set(ROWS)
    register = default_register()
    for code in ROWS:
        sentences = render_row(rows[code], report=report).by_role("stated")
        assert len(sentences) == 1 and EMPTY in sentences[0].text and NAME in sentences[0].text
        assert sentences[0].lint(register) == []


def test_a_review_file_keeps_the_note(review: LoadedReview) -> None:
    assert {row.code for row in review.projection.rows if row.stated} == set(ROWS)


@pytest.mark.parametrize("full", [True, False])
def test_the_report_names_the_file_and_the_plan_does_not(review: LoadedReview, full: bool) -> None:
    sections = tuple(dataclasses.replace(s, full=full) for s in review.pack.sections)
    changed = dataclasses.replace(review, pack=dataclasses.replace(review.pack, sections=sections))
    model = build_report(changed, created=OPENED)
    said = [where for where, sentence in model.sentences() if sentence.shape == "A.stated"]
    assert said == [f"{code} A.stated" for code in ROWS]
    assert all(s.link for _, s in model.sentences() if s.shape == "A.stated")
    assert "D01" not in {fix.detector for item in model.plan for fix in item.fixes}
    words = " ".join(" ".join(page.text for page in read_pdf(to_pdf(model))).split())
    assert words.count("the Syllabus screen is empty") == len(ROWS) and NAME in words


def test_the_workbook_says_it_as_evidence_and_not_as_an_action(review: LoadedReview) -> None:
    book = build_workbook(
        review.projection,
        review.pack,
        base_url=review.base_url,
        created=OPENED,
        report=review.report,
        extractions=review.extractions,
        course_id=review.course_id,
    )
    holding = {
        column
        for sheet in book.sheets
        for row in sheet.rows
        for column, cell in zip(sheet.columns, row, strict=True)
        if EMPTY in cell.text
    }
    assert holding and not any("action" in column for column in holding), holding


def test_the_review_screen_says_it_under_each_row(
    paths: DataPaths, settings: Settings, payload: dict[str, object]
) -> None:
    course = finished_course(paths, payload)
    with TestClient(create_app(settings)) as client:
        html = category(client, course, "GSOV")
    said = {
        article.attrs["data-code"]: [
            " ".join(node.text().split())
            for node in article.walk()
            if node.attrs.get("data-role") == "stated" and node.attrs.get("data-register") == "A"
        ]
        for article in articles(html)
    }
    assert {code for code, texts in said.items() if texts} == set(ROWS)
    assert all(NAME in said[code][0] and EMPTY in said[code][0] for code in ROWS)
