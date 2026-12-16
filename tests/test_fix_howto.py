"""A short how-to for each computed check's fix, in the phrase bank (roadmap item 91).

Decided 2026-12-16 (operator): for each check whose observation is a fix, one to three plain
sentences on how to make it in Canvas, in the phrase bank, each citing the WCAG technique or Canvas
guide page it was written from, by URL; never written by a model at review time. The PDF prints an
entry once per check in its action plan, the workbook in a column of its Action Plan sheet. The
register lint passes on every entry, and a check without an entry shows none — never a generic
line in its place.

The reviews here are the committed synthetic sample review with its observations replaced by a
handful of invented ones, as item 90's tests build them.
"""

from __future__ import annotations

import dataclasses
import json
import re
from datetime import datetime
from pathlib import Path

import pytest
import yaml

from pdf_reader import read_pdf
from sightline.detect import registry
from sightline.detect.base import Finding, Location, Severity, Tier
from sightline.detect.runner import DetectionReport
from sightline.model import ArtifactKind
from sightline.report import build_report, parse_review, to_pdf
from sightline.report.loader import LoadedReview
from sightline.voice import default_bank
from sightline.voice.bank import PHRASES_FILENAME, PhraseBankError, parse_bank
from sightline.workbook import build_workbook

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample-report"
PHRASES = Path(__file__).resolve().parents[1] / "src" / "sightline" / "voice" / PHRASES_FILENAME
COURSE = "/courses/4410"

#: The checks whose observations are fixes with a WCAG technique or Canvas guide page to write the
#: how-to from. The rest are left without an entry on purpose, and print none: D01–D05, D12, D14
#: and D16–D20 locate a gap in what the course says or offers, which is a teaching decision rather
#: than an edit; D28, D33, D41, D43 and D44 have no WCAG technique or Canvas guide page that states
#: their fix; D45 records no observations.
LISTED = (
    "D06",
    "D07",
    "D08",
    "D09",
    "D10",
    "D11",
    "D13",
    "D15",
    "D21",
    "D22",
    "D23",
    "D24",
    "D25",
    "D26",
    "D27",
    "D29",
    "D30",
    "D39",
    "D40",
    "D42",
)

#: Where a source may come from: a WCAG 2.2 technique, or a Canvas guide page.
_SOURCE = re.compile(
    r"^https://(?:www\.w3\.org/WAI/WCAG22/Techniques/[a-z]+/[A-Z]+\d+"
    r"|community\.instructure\.com/en/en/kb/articles/\d+-[a-z0-9-]+)$"
)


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
        within=f"element {line}",
        line=line,
    )


def _with(review: LoadedReview, planted: list[tuple[str, Location, str]]) -> LoadedReview:
    """``review`` with every observation removed, then each ``(detector, place, observed)`` put on
    every row that detector contributes to. Each check's title stays as the review recorded it."""
    every: dict[str, list[Finding]] = {}
    for detector, location, observed in planted:
        every.setdefault(detector, []).append(
            Finding(
                detector=detector,
                code="planted",
                severity=Severity.FRICTION,
                tier=Tier.A,
                location=location,
                observed=observed,
                examined=4,
            )
        )
    rows = []
    for row in review.projection.rows:
        contributions = tuple(
            dataclasses.replace(entry, findings=tuple(every.get(entry.detector, ())))
            for entry in row.contributions
        )
        rows.append(dataclasses.replace(row, contributions=contributions))
    results = tuple(
        dataclasses.replace(result, findings=tuple(every.get(result.detector, ())))
        for result in review.report.results
    )
    return dataclasses.replace(
        review,
        projection=dataclasses.replace(review.projection, rows=tuple(rows)),
        report=DetectionReport(results=results),
        extractions={},
    )


def _pdf_text(review: LoadedReview, opened: datetime) -> str:
    pages = read_pdf(to_pdf(build_report(review, created=opened)))
    return " ".join(" ".join(page.text.split()) for page in pages)


def _workbook(review: LoadedReview, opened: datetime):
    return build_workbook(
        review.projection,
        review.pack,
        base_url=review.base_url or "",
        created=opened,
        report=review.report,
        extractions=review.extractions,
        course_id=review.course_id,
    )


# -- the bank ---------------------------------------------------------------------------------------


def test_each_listed_check_has_an_entry_citing_its_source_by_url() -> None:
    bank = default_bank()
    assert sorted(bank.fixes) == sorted(LISTED)
    for detector in LISTED:
        entry = bank.fix(detector)
        assert entry is not None, detector
        assert entry.text.strip() and entry.register == "A", detector
        assert 1 <= len(entry.sources) <= 3, detector
        for url in entry.sources:
            assert _SOURCE.match(url), (detector, url)


def test_every_entry_is_a_registered_check_that_records_observations() -> None:
    known = registry()
    for detector in default_bank().fixes:
        assert detector in known, detector
    # D45 records no observations, so an entry for it would never be printed.
    assert default_bank().fix("D45") is None


def test_the_register_lint_passes_on_every_entry_and_refuses_a_planted_one() -> None:
    """The shipped bank loads, every entry linted in its register; each planted break is refused."""
    payload = yaml.safe_load(PHRASES.read_text(encoding="utf-8"))
    assert parse_bank(payload).fixes == default_bank().fixes
    good = {"register": "A", "sources": ["https://www.w3.org/WAI/WCAG22/Techniques/html/H37"]}
    planted = {
        "hedge": dict(good, text="Alt text may help a reader."),
        "grading": dict(good, text="Add alt text to raise the course's grade."),
        "aggregate": dict(good, text="Fix 80% of the images."),
        "four sentences": dict(good, text="One. Two. Three. Four."),
        "a placeholder": dict(good, text="Open {title} and add alt text."),
        "no source": dict(good, text="Add alt text.", sources=[]),
        "not https": dict(good, text="Add alt text.", sources=["http://www.w3.org/x"]),
        "a model's words": dict(good, text="Add alt text.", model="qwen"),
    }
    for name, entry in planted.items():
        broken = dict(payload, fixes={"D21": entry})
        with pytest.raises(PhraseBankError):
            parse_bank(broken)
        assert name
    with pytest.raises(PhraseBankError, match="detector id"):
        parse_bank(dict(payload, fixes={"alt text": dict(good, text="Add alt text.")}))
    without = dict(payload)
    del without["fixes"]
    with pytest.raises(PhraseBankError, match="'fixes' is missing"):
        parse_bank(without)


# -- the PDF ----------------------------------------------------------------------------------------


def test_the_pdf_shows_an_entry_once_per_check_however_many_fixes(sample, opened) -> None:
    one, two, three = (
        _page("page-one", "Page One", 4),
        _page("page-two", "Page Two", 2),
        _page("page-three", "Page Three", 7),
    )
    review = _with(
        sample,
        [
            ("D21", one, "no alt attribute"),
            ("D21", two, "no alt attribute"),
            ("D21", three, "alt is the file name"),
            # D22 contributes to two criteria, so each observation is a fix under both.
            ("D22", one, "h2 followed by h4"),
            ("D22", three, "h2 followed by h4"),
        ],
    )
    model = build_report(review, created=opened)
    fixes = [fix for item in model.plan for fix in item.fixes]
    assert sum(fix.detector == "D21" for fix in fixes) == 3
    assert sum(fix.detector == "D22" for fix in fixes) == 4
    # One entry per check, in the order the plan first lists a fix from it.
    first_met = list(dict.fromkeys(fix.detector for fix in fixes))
    assert [entry.detector for entry in model.howto] == first_met
    assert sorted(first_met) == ["D21", "D22"]
    codes = {entry.detector: entry.codes for entry in model.howto}
    assert sorted(codes["D22"]) == ["ACD 3", "OREP 5"] and codes["D21"] == ("ACD 8",)

    text = _pdf_text(review, opened)
    bank = default_bank()
    for detector in ("D21", "D22"):
        entry = bank.fix(detector)
        assert entry is not None
        assert text.count(entry.text) == 1, detector
        for url in entry.sources:
            assert url in text.replace(" ", ""), (detector, url)
    heading = bank.label("report_howto_heading")[1]
    assert text.count(heading) == 1


def test_a_check_without_an_entry_shows_nothing(sample, opened) -> None:
    assert default_bank().fix("D01") is None and default_bank().fix("D44") is None
    review = _with(
        sample,
        [
            ("D44", _page("page-one", "Page One", 4), "a .wpd attachment"),
            ("D01", _page("page-two", "Page Two", 1), "the Syllabus screen is empty"),
        ],
    )
    model = build_report(review, created=opened)
    assert {fix.detector for item in model.plan for fix in item.fixes} == {"D01", "D44"}
    assert model.howto == ()
    text = _pdf_text(review, opened)
    bank = default_bank()
    for name in ("report_howto_heading", "report_howto_intro", "report_howto_source"):
        assert bank.label(name)[1] not in text, name
    for entry in bank.fixes.values():
        assert entry.text not in text


def test_the_review_as_committed_prints_each_planned_check_with_an_entry_once(
    sample, opened
) -> None:
    model = build_report(sample, created=opened)
    planned = {fix.detector for item in model.plan for fix in item.fixes}
    printed = [entry.detector for entry in model.howto]
    assert len(printed) == len(set(printed))
    assert set(printed) == {d for d in planned if default_bank().fix(d) is not None}
    assert model.violations() == []


# -- the workbook -----------------------------------------------------------------------------------


def test_the_workbook_carries_the_entry_beside_each_line_and_says_none_without_one(
    sample, opened
) -> None:
    review = _with(
        sample,
        [
            ("D21", _page("page-one", "Page One", 4), "no alt attribute"),
            ("D21", _page("page-two", "Page Two", 2), "no alt attribute"),
            ("D44", _page("page-one", "Page One", 9), "a .wpd attachment"),
        ],
    )
    book = _workbook(review, opened)
    sheet = book.sheets[1]
    bank = default_bank()
    column = sheet.columns.index("col_how_to_fix")
    assert sheet.header[column].text == bank.label("col_how_to_fix")[1]
    at = sheet.columns.index("col_action_plan")
    entry = bank.fix("D21")
    assert entry is not None
    none = bank.label("howto_none")[1]
    alt_lines = [row for row in sheet.rows if "no alt attribute" in row[at].text]
    assert len(alt_lines) == 2
    for row in alt_lines:
        cell = row[column].text.split("\n")
        assert cell[0] == entry.text
        assert [line.removeprefix("Source: ") for line in cell[1:]] == list(entry.sources)
    wpd = [row for row in sheet.rows if ".wpd" in row[at].text]
    assert wpd and all(row[column].text == none for row in wpd)
    # Every other line — a criterion's own first sentence, a quote, a question — says none too.
    others = [row for row in sheet.rows if row not in alt_lines]
    assert others and all(row[column].text == none for row in others)
    assert book.violations() == []
