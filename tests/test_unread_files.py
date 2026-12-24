"""A PDF whose text Sightline cannot read is a question for the reviewer (roadmap item 106).

D30's probe looks for the objects a text layer is drawn with; the extractor reads the words. They
answer different questions, so a file can carry a font and text operators and still give the row
passes nothing. Decided 2026-12-23 (operator): that file is **asked about**, on D30's rows, in the
register of Tier C, naming the file and the extractor's reason. It is never priced as a fix, never
called inaccessible, and never asked about where D30 already reports it.

Every PDF here is built by hand; no course file and no model is involved.
"""

from __future__ import annotations

import dataclasses
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

import detector_fixtures as fx
from pdf_reader import read_pdf
from sightline.acquire import load_bundle
from sightline.app import create_app
from sightline.batch import CourseWork
from sightline.batch.pipeline import BundleSource, ReviewPipeline
from sightline.config import Settings
from sightline.detect import run_detectors
from sightline.detect.accessibility import (
    DocumentAccessibility,
    HeadingStructure,
    TextRenderedAsImage,
)
from sightline.detect.base import DetectorResult, Survey, Tier
from sightline.detect.objectives import ObjectivesStated
from sightline.detect.sources import MappingFileSource
from sightline.model import CourseDocument, CourseFile
from sightline.paths import DataPaths
from sightline.report import build_report, load_review, to_pdf
from sightline.rubric import project, shipped_packs
from sightline.rubric.states import Rating
from sightline.voice import Voice, default_bank, render_row
from sightline.voice.narrative import held_unread
from sightline.workbook import build_workbook
from test_objectives_stated import SIMPLE_FONT, _pdf
from test_review_screen import articles, category, finished_course

REFERENCE = "uccs-oscqr-3-1-3"
RSI = "uccs-oscqr-rsi"
#: D30's rows in each shipped pack, with the section each is in.
ROWS = ((REFERENCE, "ACD 3", "ACD"), (REFERENCE, "ACD 4", "ACD"), (RSI, "7", "4"))
OPENED = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)
REPO = Path(__file__).resolve().parents[1]
SHAPE = "C.question_file_text"
#: The checks bound to D30's rows, D30 among them: nothing else reaches those rows.
CHECKS = (HeadingStructure(), TextRenderedAsImage(), DocumentAccessibility())

NO_MAP = "no map back to characters"
NOT_FOUND = "no text was found on its pages"

GLYPH_FONT = b"<< /Type /Font /Subtype /Type0 /BaseFont /NoMap >>"
#: Fonts that number glyphs and map none of them to a character.
GLYPHS = _pdf(b"BT /F1 12 Tf 72 700 Td <00410042> Tj ET", GLYPH_FONT)
#: The page only invokes a form object; the words are inside it, where the extractor does not look.
FORM = _pdf(
    b"/Fm1 Do",
    SIMPLE_FONT,
    b"<< /Type /XObject /Subtype /Form /Length 40 >>\nstream\n"
    b"BT /F1 12 Tf (Inside a form) Tj ET\nendstream",
)
TEXT = fx.pdf(tagged=False, text_layer=True)
SCAN = fx.pdf(tagged=False, text_layer=False)


def tidy(data: bytes) -> bytes:
    """``data`` with a tag tree and a declared language, so D30 has no observation to record."""
    return data.replace(b"/Type /Catalog", b"/Type /Catalog /StructTreeRoot 9 0 R /Lang (en-US)")


def with_files(contents: dict[str, bytes]) -> tuple[CourseDocument, MappingFileSource]:
    files = [fx.course_file(str(7000 + n), name) for n, name in enumerate(contents)]
    document = fx.course([fx.page("one", "<h2>Week 1</h2><p>See the reading.</p>")], files=files)
    return document, MappingFileSource(contents)


def d30(contents: dict[str, bytes]) -> DetectorResult:
    document, source = with_files(contents)
    return DocumentAccessibility().run(document, files=source)


def about(entries: Any) -> list[str]:
    return [entry.location.title for entry in entries]


# -- D30 asks, and only where it has not already reported ----------------------------------------


def test_a_file_the_probe_accepts_and_the_extractor_cannot_read_is_asked_about() -> None:
    result = d30({"glyphs.pdf": GLYPHS, "form.pdf": FORM, "text.pdf": TEXT})
    assert "pdf_without_a_text_layer" not in {finding.code for finding in result.findings}
    assert about(result.questions) == ["glyphs.pdf", "form.pdf"]
    glyphs, form = result.questions
    assert NO_MAP in glyphs.observed and NOT_FOUND in form.observed
    assert {entry.tier for entry in result.questions} == {Tier.C}
    assert {entry.examined for entry in result.questions} == {3}
    assert "2 question(s) for the reviewer" in result.statement()


def test_a_file_d30_already_reports_is_not_asked_about_twice() -> None:
    result = d30({"scan.pdf": SCAN, "locked.pdf": fx.encrypted_pdf(), "broken.pdf": b"not a pdf"})
    assert [f.location.title for f in result.findings if f.code == "pdf_without_a_text_layer"] == [
        "scan.pdf"
    ]
    assert about(result.undetermined) == ["locked.pdf", "broken.pdf"]
    assert result.questions == ()


def test_a_file_whose_bytes_were_never_acquired_is_not_asked_about() -> None:
    document, _ = with_files({"glyphs.pdf": GLYPHS})
    result = DocumentAccessibility().run(document, files=MappingFileSource({}))
    assert about(result.undetermined) == ["glyphs.pdf"] and result.questions == ()


def test_a_question_keeps_the_check_from_reading_clean_and_survives_the_review_file() -> None:
    clean = d30({"text.pdf": tidy(TEXT)})
    open_question = d30({"glyphs.pdf": tidy(GLYPHS)})
    assert clean.findings == open_question.findings == ()
    assert clean.clean and not open_question.clean
    back = DetectorResult.from_dict(json.loads(json.dumps(open_question.to_dict())))
    assert back == open_question
    # A result with no question keeps the shape every earlier review file has.
    assert "questions" not in clean.to_dict()


def test_each_file_is_read_once_however_many_detectors_read_its_words() -> None:
    document, source = with_files({"glyphs.pdf": GLYPHS})
    reads: list[str] = []

    class Counting(MappingFileSource):
        def read(self, file: CourseFile) -> bytes | None:
            reads.append(file.id)
            return source.read(file)

    detectors = [DocumentAccessibility(), ObjectivesStated()]
    report = run_detectors(document, files=Counting({}), only=detectors)
    # One read by D30's own probe, one for the words D30 and D48 share.
    assert len(reads) == 2
    assert all(result.questions or result.undetermined for result in report.results)
    survey = Survey(document, DocumentAccessibility(), files=source)
    with pytest.raises(LookupError, match="never handed out"):
        survey.text(document.files[0])


# -- the row: asked, never priced, never clean ----------------------------------------------------


@pytest.mark.parametrize(("pack_id", "code", "_section"), ROWS)
def test_a_question_adds_no_hours_and_no_observation(pack_id: str, code: str, _section) -> None:
    def the_row(data: bytes):
        document, source = with_files({"reading.pdf": data})
        projection = project(
            shipped_packs()[pack_id], run_detectors(document, files=source, only=CHECKS)
        )
        return next(row for row in projection.rows if row.code == code)

    # The same untagged file with no declared language, with words Sightline reads and without.
    read, unread = the_row(TEXT.replace(b"/Lang (en-US)", b"")), the_row(GLYPHS)
    assert read.hours and unread.hours == read.hours
    assert unread.rating is read.rating and unread.rating.is_band
    assert len(unread.findings) == len(read.findings)
    assert read.questions == () and about(unread.questions) == ["reading.pdf"]
    assert any("none is counted" in note for note in unread.notes)


def test_a_row_with_only_a_question_open_stays_at_no_response() -> None:
    def the_row(data: bytes):
        document, source = with_files({"reading.pdf": data})
        report = run_detectors(document, files=source, only=CHECKS)
        projection = project(shipped_packs()[RSI], report)
        return next(row for row in projection.rows if row.code == "7"), report

    clean, _ = the_row(tidy(TEXT))
    assert clean.rating is Rating.SUFFICIENTLY_PRESENT
    row, report = the_row(tidy(GLYPHS))
    assert row.findings == () and row.rating is Rating.NO_RESPONSE and row.hours is None
    assert held_unread(row) and not held_unread(clean)
    rendered = render_row(row, report=report)
    (headline,) = rendered.by_role("headline")
    assert headline.shape == "A.text_not_read" and "1 file" in headline.text
    assert not any(s.lint() for s in rendered.sentences)


# -- the words -------------------------------------------------------------------------------------


def test_no_variant_claims_the_file_is_inaccessible_or_needs_a_fix() -> None:
    variants = default_bank().shapes[SHAPE]
    assert len(variants) >= 3
    for text in variants:
        assert "Sightline" in text and "{place}" in text and "{reason}" in text
        assert "heck whether" in text
        for claim in ("inaccessible", "accessible", "unreadable", "fix", "barrier", "cannot be"):
            assert claim not in text.lower(), text


# -- the surfaces ----------------------------------------------------------------------------------


def review_payload(pack_id: str, contents: dict[str, bytes]) -> dict[str, Any]:
    """The sample course with ``contents`` attached, as the batch runner saves its review."""
    sample = load_bundle(REPO / "examples" / "sample-course")
    attached = tuple(fx.course_file(str(7000 + n), name) for n, name in enumerate(contents))
    document = dataclasses.replace(sample, files=(*sample.files, *attached))
    pack = shipped_packs()[pack_id]
    report = run_detectors(document, files=MappingFileSource(contents), only=CHECKS)
    work = CourseWork(
        reference="examples/sample-course",
        course_id="run-store-course",
        ordinal=0,
        document=document,
        detection=report,
        projection=project(pack, report),
        rows=(),
    )
    payload = ReviewPipeline(source=BundleSource(), pack=pack).review(work)
    return json.loads(json.dumps(payload, sort_keys=True, default=str))


UNREAD = {"glyphs.pdf": GLYPHS, "form.pdf": FORM, "scan.pdf": SCAN}


@pytest.mark.parametrize(("pack_id", "code", "section"), ROWS)
def test_the_report_prints_each_question_and_the_plan_lists_none(
    pack_id: str, code: str, section: str
) -> None:
    model = build_report(load_review(review_payload(pack_id, UNREAD)), created=OPENED)
    detail = next(d for s in model.full if s.code == section for d in s.details if d.code == code)
    (block,) = [entry for entry in detail.blocks if entry.register == "C"]
    assert [s.shape for s in block.sentences] == [SHAPE, SHAPE]
    glyphs, form = block.sentences
    assert "glyphs.pdf" in glyphs.text and NO_MAP in glyphs.text and glyphs.link
    assert "form.pdf" in form.text and NOT_FOUND in form.text and form.link
    planned = {fix.sentence.shape for item in model.plan for fix in item.fixes}
    assert SHAPE not in planned


def test_the_workbook_lists_each_question_with_its_link_and_no_how_to() -> None:
    review = load_review(review_payload(RSI, UNREAD))
    book = build_workbook(
        review.projection,
        review.pack,
        base_url=review.base_url,
        created=OPENED,
        report=review.report,
        extractions=review.extractions,
        course_id=review.course_id,
    )
    rows = [dict(zip(book.sheets[1].columns, row, strict=True)) for row in book.sheets[1].rows]
    (line,) = [row for row in rows if NO_MAP in row["col_action_plan"].text]
    assert line["col_code"].text == "7" and "glyphs.pdf" in line["col_action_plan"].text
    assert line["col_link"].link
    # The how-to column is for fixes, and this is not one: it reads as a line with none does.
    observed = next(
        row for row in rows if row["col_how_to_fix"].text != line["col_how_to_fix"].text
    )
    assert "D30" not in line["col_how_to_fix"].text and observed["col_how_to_fix"].text


def test_a_pack_that_prints_the_section_compactly_still_names_each_file() -> None:
    review = load_review(review_payload(RSI, UNREAD))
    sections = tuple(dataclasses.replace(s, full=False) for s in review.pack.sections)
    review = dataclasses.replace(review, pack=dataclasses.replace(review.pack, sections=sections))
    model = build_report(review, created=OPENED)
    lines = {line.code: line for section in model.compact for line in section.lines}
    asked = lines["7"].questions
    assert asked is not None and asked.register == "C" and len(asked.sentences) == 2
    assert [code for code, line in lines.items() if line.questions is not None] == ["7"]
    assert "2 questions" in lines["7"].located.text
    links = {url for where, url in model.links() if where == "7"}
    assert {sentence.link for sentence in asked.sentences} <= links
    words = " ".join(page.text for page in read_pdf(to_pdf(model)))
    for name in ("glyphs.pdf", "form.pdf"):
        assert name in words


def test_the_review_screen_asks_under_the_row(paths: DataPaths, settings: Settings) -> None:
    course = finished_course(paths, review_payload(REFERENCE, UNREAD))
    with TestClient(create_app(settings)) as client:
        html = category(client, course, "ACD")
    asked = {
        article.attrs["data-code"]: [
            " ".join(node.text().split())
            for node in article.walk()
            if node.attrs.get("data-role") == "question" and node.attrs.get("data-register") == "C"
        ]
        for article in articles(html)
    }
    assert {code for code, texts in asked.items() if texts} == {"ACD 3", "ACD 4"}
    for code in ("ACD 3", "ACD 4"):
        assert len(asked[code]) == 2
        assert NO_MAP in asked[code][0] and NOT_FOUND in asked[code][1]


def test_a_review_with_no_unread_file_says_nothing_of_one() -> None:
    review = load_review(review_payload(RSI, {"text.pdf": TEXT}))
    rendered = review.render(Voice())
    shapes = {sentence.shape for row in rendered.rows for sentence in row.sentences}
    assert shapes and SHAPE not in shapes and "A.text_not_read" not in shapes
