"""GSOV 9 reads the objectives the syllabus states, not the Outcomes tool (roadmap item 104).

GSOV 9 ("Syllabus features measurable, student-focused course objectives prominently") bound D11,
which counts the outcomes a course records in Canvas, so a course with an empty Outcomes tool was
priced on it however its syllabus states its objectives. That is item 94's defect on one more row.

Decided 2026-12-23 (operator): it binds D48 (``objectives_stated``) in place of D11, and item 94's
Sufficiently Present exception extends to it. It keeps D01 (``syllabus_presence``), whose
observations band it as before. The course here is the committed synthetic sample course, with its
syllabus and Outcomes tool varied.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from pathlib import Path

import pytest

import detector_fixtures as fx
from sightline.acquire import load_bundle
from sightline.detect import run_detectors
from sightline.detect.base import ResultState, Tier
from sightline.detect.runner import DetectionReport
from sightline.detect.sources import MappingFileSource
from sightline.extract.base import ExtractorResult
from sightline.extract.runner import RowExtraction
from sightline.model import CourseDocument
from sightline.rubric.pack import RubricPack
from sightline.rubric.project import (
    PENDING_BESIDE_A_BAND,
    PENDING_ROW_PASS,
    Projection,
    RowResult,
    project,
    settle,
)
from sightline.rubric.routing import located_level, locates
from sightline.rubric.shipped import shipped_pack
from sightline.rubric.states import Rating
from sightline.voice import default_register, render_row

REFERENCE = "uccs-oscqr-3-1-3"
RSI = "uccs-oscqr-rsi"
ROW = "GSOV 9"
NONE_FOUND = "no_stated_objectives_found"

#: Appended to the sample syllabus: two course objectives under a heading naming them.
STATED = (
    "<h3>Course objectives</h3><ul>"
    "<li>Describe each stage of the analysis sequence.</li>"
    "<li>Apply the method to a new case.</li></ul>"
)
#: A page stating a course-level objective somewhere other than the syllabus.
CLO_PAGE = "<p>CLO #3: Evaluate the choices made in an analysis.</p>"


@pytest.fixture
def sample(repo_root: Path) -> CourseDocument:
    return load_bundle(repo_root / "examples" / "sample-course")


def varied(
    document: CourseDocument, *, outcomes: bool = False, syllabus: str | None = ""
) -> CourseDocument:
    """The sample course with its Outcomes tool emptied unless ``outcomes``, and ``syllabus``
    appended to its syllabus body (``None`` removes the syllabus)."""
    body = document.syllabus
    assert body is not None and body.body_html
    changed = (
        None
        if syllabus is None
        else dataclasses.replace(body, body_html=(body.body_html or "") + syllabus)
    )
    return dataclasses.replace(
        document, syllabus=changed, outcomes=document.outcomes if outcomes else ()
    )


def with_page(document: CourseDocument, body: str) -> CourseDocument:
    first, *rest = document.pages
    return dataclasses.replace(
        document,
        pages=(dataclasses.replace(first, body_html=(first.body_html or "") + body), *rest),
    )


def before() -> RubricPack:
    """The reference pack as it was: GSOV 9 bound to D11."""
    pack = shipped_pack(REFERENCE)
    return dataclasses.replace(
        pack,
        criteria=tuple(
            (
                dataclasses.replace(entry, bindings=("syllabus_presence", "outcomes_defined"))
                if entry.code == ROW
                else entry
            )
            for entry in pack.criteria
        ),
    )


def projected(document: CourseDocument) -> tuple[DetectionReport, Projection]:
    report = run_detectors(document)
    return report, project(shipped_pack(REFERENCE), report)


def the_row(projection: Projection, code: str = ROW) -> RowResult:
    return next(row for row in projection.rows if row.code == code)


def answered(code: str = ROW, evidence: Sequence[object] = ()) -> RowExtraction:
    """A row pass that read every passage it had, quoting ``evidence``."""
    return RowExtraction(
        criterion=code,
        section=code.split()[0],
        tier=Tier.B,
        reason="routed",
        result=ExtractorResult(
            extractor=f"ROW {code}",
            title="Passages",
            tier=Tier.B,
            state=ResultState.EXAMINED,
            examined=2,
            passages=2,
            answered=2,
            evidence=tuple(evidence),  # type: ignore[arg-type]
        ),
    )


# -- the operator's decision, on the sample course ------------------------------------------------


def test_an_empty_outcomes_tool_no_longer_reaches_gsov_9(sample: CourseDocument) -> None:
    report, projection = projected(varied(sample, syllabus=STATED))
    d11 = report.by_detector("D11")
    assert d11 is not None and [f.code for f in d11.findings] == ["no_outcomes_recorded"]
    old = the_row(project(before(), report))
    assert old.rating.is_band and [f.detector for f in old.findings] == ["D11"]

    row = the_row(projection)
    assert row.bindings == ("syllabus_presence", "objectives_stated")
    assert "D11" not in {entry.detector for entry in row.contributions}
    assert (row.rating, row.hours, row.findings) == (Rating.SUFFICIENTLY_PRESENT, 0.0, ())
    assert [entry.evidence for entry in row.located] == [
        "Describe each stage of the analysis sequence.",
        "Apply the method to a new case.",
    ]
    assert any("2026-12-23 (roadmap item 104)" in note for note in row.notes)
    assert any("reviewer's reading" in note for note in row.notes)
    assert row.tier is Tier.B and row.needs_extraction
    # No row of either pack is priced from D11 now.
    for pack in (REFERENCE, RSI):
        rows = project(shipped_pack(pack), report).rows
        assert all(f.detector != "D11" for entry in rows for f in entry.findings)


def test_a_syllabus_without_objectives_still_reaches_gsov_9(sample: CourseDocument) -> None:
    """Whether or not the Outcomes tool is filled in: the syllabus is what the row asks about."""
    for outcomes in (False, True):
        report, projection = projected(varied(sample, outcomes=outcomes))
        pending = the_row(projection)
        assert (pending.rating, pending.findings) == (Rating.NO_RESPONSE, ())
        assert PENDING_ROW_PASS in pending.notes

        settled = settle(projection, report, [answered()])
        row = the_row(settled)
        assert row.rating.is_band and row.hours == 0.1
        assert [f.code for f in row.findings] == [NONE_FOUND]
        assert settle(settled, report, [answered()]) == settled
        # The row pass quoting something keeps the parser's empty search off the row.
        quoted = the_row(settle(projection, report, [answered(evidence=[object()])]))
        assert (quoted.rating, quoted.findings) == (Rating.NO_RESPONSE, ())


@pytest.mark.parametrize("syllabus", ["", STATED, None])
@pytest.mark.parametrize("outcomes", [False, True])
def test_no_other_row_moves(sample: CourseDocument, syllabus: str | None, outcomes: bool) -> None:
    """Every other row of the pack is equal under the old binding and the new, settled too."""
    document = varied(sample, outcomes=outcomes, syllabus=syllabus)
    report, new = projected(document)
    old = project(before(), report)
    answers = [answered(row.code) for row in new.rows if row.needs_extraction]
    for was, now in ((old, new), (settle(old, report, answers), settle(new, report, answers))):
        changed = [a.code for a, b in zip(was.rows, now.rows, strict=True) if a != b]
        assert changed == [ROW]


# -- what the row reads as its evidence -----------------------------------------------------------


def test_objectives_stated_only_outside_the_syllabus_are_not_gsov_9s_evidence(
    sample: CourseDocument,
) -> None:
    """A *CLO 3:* on a page is a course-level objective, which COAL 1 counts and GSOV 9 does not."""
    report, projection = projected(with_page(varied(sample), CLO_PAGE))
    assert the_row(projection, "COAL 1").rating is Rating.SUFFICIENTLY_PRESENT
    row = the_row(projection)
    assert (row.rating, row.located, row.findings) == (Rating.NO_RESPONSE, (), ())
    assert any("No stated objective was located in the syllabus" in note for note in row.notes)
    assert the_row(settle(projection, report, [answered()])).rating is Rating.NO_RESPONSE


def test_a_word_syllabus_counts_as_the_syllabus(sample: CourseDocument) -> None:
    name = "SYN 1010 Syllabus.docx"
    document = dataclasses.replace(
        varied(sample), files=(*sample.files, fx.course_file("5901", name))
    )
    data = fx.docx_paragraphs(
        (("Learning Objectives", "heading"), ("Compare two methods of analysis.", "numbered"))
    )
    report = run_detectors(document, files=MappingFileSource({name: data}))
    row = the_row(project(shipped_pack(REFERENCE), report))
    assert row.rating is Rating.SUFFICIENTLY_PRESENT
    assert {entry.location.title for entry in row.located} == {name}


# -- the syllabus check beside it -----------------------------------------------------------------


def test_the_syllabus_checks_observation_still_bands_the_row(sample: CourseDocument) -> None:
    """D01 stays bound. With no syllabus the row carries D01's observation, and D48's waits for the
    row pass: added and priced where it quotes none, kept off where it quotes something."""
    # The sample course carries a printable copy named as the syllabus, which would satisfy D01.
    document = dataclasses.replace(varied(sample, syllabus=None), files=())
    report, projection = projected(document)
    row = the_row(projection)
    assert row.rating.is_band and [f.code for f in row.findings] == ["syllabus_absent"]
    assert PENDING_BESIDE_A_BAND in row.notes and row.hours is not None

    settled = settle(projection, report, [answered()])
    both = the_row(settled)
    assert [f.code for f in both.findings] == ["syllabus_absent", NONE_FOUND]
    assert both.hours == pytest.approx(row.hours + 0.1)
    assert PENDING_BESIDE_A_BAND not in both.notes and len(set(both.notes)) == len(both.notes)
    assert settle(settled, report, [answered()]) == settled

    kept = settle(projection, report, [answered(evidence=[object()])])
    quoted = the_row(kept)
    assert (quoted.rating, quoted.hours, quoted.findings) == (row.rating, row.hours, row.findings)
    assert PENDING_BESIDE_A_BAND not in quoted.notes
    assert settle(kept, report, [answered(evidence=[object()])]) == kept


def test_a_word_syllabus_satisfies_the_syllabus_check_with_a_note(sample: CourseDocument) -> None:
    """Objectives in a Word syllabus, and nothing on the Syllabus screen. Until roadmap item 109
    (decided 2026-12-24) D01's observation banded this row; the file now satisfies D01, which says
    so in a note, and the located objectives read Sufficiently Present."""
    name = "Syllabus.docx"
    document = dataclasses.replace(
        varied(sample, syllabus=None), files=(fx.course_file("5902", name),)
    )
    data = fx.docx_paragraphs(
        (("Course objectives", "heading"), ("Compare two methods.", "numbered"))
    )
    report = run_detectors(document, files=MappingFileSource({name: data}))
    row = the_row(project(shipped_pack(REFERENCE), report))
    assert (row.rating, row.hours, row.findings) == (Rating.SUFFICIENTLY_PRESENT, 0.0, ())
    assert len(row.located) == 1 and [entry.location.title for entry in row.stated] == [name]


def test_an_observation_on_the_row_is_never_read_clean(sample: CourseDocument) -> None:
    """Objectives on a page named as the syllabus, and nothing on the Syllabus screen: a page does
    not satisfy D01, so its observation stands beside the located objectives and bands the row."""
    page = fx.page("syllabus", STATED, title="Syllabus")
    document = dataclasses.replace(
        varied(sample, syllabus=None), pages=(*sample.pages, page), files=()
    )
    row = the_row(projected(document)[1])
    assert row.rating.is_band and [f.code for f in row.findings] == ["syllabus_absent"]
    assert len(row.located) == 2 and row.stated == ()


def test_a_syllabus_check_that_did_not_run_leaves_the_row_open(sample: CourseDocument) -> None:
    report, _ = projected(varied(sample, syllabus=STATED))
    partial = dataclasses.replace(
        report, results=tuple(entry for entry in report.results if entry.detector != "D01")
    )
    row = the_row(project(shipped_pack(REFERENCE), partial))
    assert row.rating is Rating.NO_RESPONSE and len(row.located) == 2
    assert any("examined by nothing in this review: syllabus_presence" in n for n in row.notes)


# -- the rule, and the words ----------------------------------------------------------------------


def test_only_a_syllabus_check_may_sit_beside_a_locating_one() -> None:
    assert locates(Tier.B, ("objectives_stated",))
    assert locates(Tier.B, ("syllabus_presence", "objectives_stated"))
    assert not locates(Tier.B, ("syllabus_presence",))
    assert not locates(Tier.B, ("objectives_stated", "due_date_coverage"))
    assert not locates(Tier.A, ("syllabus_presence", "objectives_stated"))
    assert not locates(Tier.B, ())
    texts = {row.code: row.text for row in shipped_pack(REFERENCE).criteria}
    levels = [located_level(texts[code]) for code in (ROW, "COAL 1", "COAL 2")]
    assert levels == ["syllabus", "course", "module"]


def test_every_sentence_of_the_rows_states_passes_the_register_lint(
    sample: CourseDocument,
) -> None:
    register = default_register()
    shapes: set[str] = set()
    for syllabus in (STATED, "", None):
        report, projection = projected(varied(sample, syllabus=syllabus))
        for state in (projection, settle(projection, report, [answered()])):
            for sentence in render_row(the_row(state), report=report).sentences:
                assert sentence.lint(register) == [], sentence.text
                shapes.add(sentence.shape)
    assert {"B.located", "B.located_item", "B.not_located", "B.findings"} <= shapes
