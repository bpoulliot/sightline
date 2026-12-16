"""Item 92: *what the course already does*, after the PDF's summary, from the reviewer's record.

Decided 2026-12-16 (operator). The criteria **the reviewer rated** Sufficiently Present — never a
proposal nobody confirmed — each with its code and criterion text and at most two of its verified
passage groups (item 73's) with their links, in the bank's words, linted, with no praise word. A
review with none prints no section. Not on the review screen.

The course is the synthetic sample with the suite's scripted stand-in extractions
(``tests/voice_fixtures.py``); nothing here calls a model or Canvas. In it the pass proposes
Sufficiently Present on GSOV 2 and OREP 9, and verified quotes exist for GSOV 10 (two), ENIN 4 (one)
and ENIN 6 (three distinct passages, one more than the section prints).
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from pdf_reader import read_pdf
from sightline.batch import CourseWork
from sightline.batch.pipeline import BundleSource, ReviewPipeline
from sightline.extract.groups import group_passages
from sightline.report import build_report, parse_review, to_pdf
from sightline.report.model import DOES_PASSAGE_GROUPS, ReportError, _check
from sightline.report.pdf import to_html
from sightline.rubric import shipped_packs
from sightline.rubric.states import Rating
from sightline.voice import default_register
from sightline.voice.bank import PhraseBankError, load_bank
from test_report import _words
from voice_fixtures import sample_document, sample_projection, stand_in_extractions

REFERENCE = "uccs-oscqr-3-1-3"
OPENED = datetime(2026, 9, 1, 12, 30, tzinfo=UTC)
REPO = Path(__file__).resolve().parents[1]
BANK = REPO / "src" / "sightline" / "voice" / "phrases.yaml"
HEADING = "What the course already does"

#: Two rows the reviewer rated Sufficiently Present, both with verified quotes; two rows the pass
#: proposed Sufficiently Present that no reviewer rated; and a proposal of Sufficiently Present the
#: reviewer rated otherwise.
CONFIRMED = ("GSOV 10", "ENIN 6")
MACHINE_ONLY = ("GSOV 2", "OREP 9")
OVERRIDES = {
    "GSOV 10": Rating.SUFFICIENTLY_PRESENT,
    "ENIN 6": Rating.SUFFICIENTLY_PRESENT,
    "OREP 9": Rating.MINOR,
    "ACD 1": Rating.MAJOR,
}


@pytest.fixture(scope="module")
def loaded():
    document = sample_document(REPO)
    projection, report = sample_projection(document, REFERENCE)
    extractions = asyncio.run(stand_in_extractions(projection, document))
    work = CourseWork(
        reference="examples/sample-course",
        course_id="run-store-course",
        ordinal=0,
        document=document,
        detection=report,
        projection=projection,
        rows=tuple(extractions.values()),
    )
    pipeline = ReviewPipeline(source=BundleSource(), pack=shipped_packs()[REFERENCE])
    payload = pipeline.review(work)
    return parse_review(json.dumps(payload, indent=2, sort_keys=True, default=str))


@pytest.fixture(scope="module")
def model(loaded):
    return build_report(loaded, created=OPENED, overrides=OVERRIDES)


@pytest.fixture(scope="module")
def pages(model):
    return read_pdf(to_pdf(model))


@pytest.fixture(scope="module")
def pdf_text(pages) -> str:
    return re.sub(r"\s+", " ", " ".join(page.text for page in pages))


def _section(text: str, model) -> str:
    """The PDF text from the section's heading to the action plan's heading."""
    start = text.index(HEADING)
    return text[start : text.index(model.labels["report_plan_heading"].text, start)]


# -- what qualifies ------------------------------------------------------------------------------


def test_the_premise_holds_in_the_synthetic_review(loaded) -> None:
    """The fixture is what the tests below rely on, so a changed sample fails here, by name."""
    rows = {row.code: row for row in loaded.projection.rows}
    for code in MACHINE_ONLY:
        assert rows[code].rating is Rating.SUFFICIENTLY_PRESENT, code
    for code in CONFIRMED:
        assert rows[code].rating is not Rating.SUFFICIENTLY_PRESENT, code
        assert loaded.extractions[code].result.evidence, code
    enin6 = loaded.extractions["ENIN 6"].result.evidence
    assert len(group_passages(enin6)) > DOES_PASSAGE_GROUPS


def test_two_reviewer_rated_rows_print_two_entries_and_no_proposal_alone(model) -> None:
    assert model.does is not None
    assert [entry.code for entry in model.does.entries] == list(CONFIRMED)
    assert model.does.heading.text == HEADING


def test_the_pdf_prints_the_section_after_the_summary_with_the_two_entries(model, pdf_text) -> None:
    summary = pdf_text.index(model.labels["report_summary_heading"].text)
    assert summary < pdf_text.index(HEADING)
    section = _section(pdf_text, model)
    for code in CONFIRMED:
        assert re.search(rf"\b{code}\b", section), code
    for code in (*MACHINE_ONLY, "ACD 1"):
        assert not re.search(rf"\b{code}\b(?!\d)", section), code


@pytest.mark.parametrize(
    "overrides",
    [
        {},
        {"GSOV 2": Rating.MINOR, "OREP 9": Rating.NO_RESPONSE},
        {"ENIN 6": Rating.NOT_APPLICABLE},
    ],
    ids=["nothing recorded", "proposals overridden", "another rating"],
)
def test_a_review_with_no_reviewer_sufficiently_present_prints_no_section(
    loaded, overrides
) -> None:
    model = build_report(loaded, created=OPENED, overrides=overrides)
    assert model.does is None
    html = to_html(model)
    assert HEADING not in html
    assert 'class="does"' not in html
    text = " ".join(page.text for page in read_pdf(to_pdf(model)))
    assert HEADING not in re.sub(r"\s+", " ", text)


def test_a_reviewer_rated_row_with_no_quote_says_so(loaded) -> None:
    model = build_report(loaded, created=OPENED, overrides={"MOB 1": Rating.SUFFICIENTLY_PRESENT})
    assert model.does is not None
    (entry,) = model.does.entries
    assert entry.quotes == ()
    assert entry.no_quote is not None
    assert "No passage was quoted" in entry.no_quote.text


# -- the quotes ----------------------------------------------------------------------------------


def test_the_quotes_are_item_73s_first_groups_each_place_linked(model, loaded, pages) -> None:
    printed_links = {link for page in pages for link in page.links}
    for entry in model.does.entries:
        evidence = loaded.extractions[entry.code].result.evidence
        groups = group_passages(evidence)
        assert len(entry.quotes) == min(len(groups), DOES_PASSAGE_GROUPS)
        for quote, group in zip(entry.quotes, groups, strict=False):
            # The quote is verbatim course text, from a verified extraction.
            assert group.shown.quote in quote.text.text
            assert any(quote.text.text[a:b] == group.shown.quote for a, b in quote.text.piece.spans)
            expected = [place.deep_link(loaded.base_url) for place in group.places]
            assert [place.url for place in quote.places] == expected
            assert set(expected) <= printed_links


def test_more_than_two_groups_print_two(model) -> None:
    enin6 = next(entry for entry in model.does.entries if entry.code == "ENIN 6")
    assert len(enin6.quotes) == DOES_PASSAGE_GROUPS == 2


def test_an_entry_that_would_print_three_quotes_is_refused(model) -> None:
    """The contract check is not decoration: a model carrying a third group is refused."""
    enin6 = next(entry for entry in model.does.entries if entry.code == "ENIN 6")
    third = replace(enin6, quotes=(*enin6.quotes, enin6.quotes[0]))
    planted = replace(model, does=replace(model.does, entries=(model.does.entries[0], third)))
    with pytest.raises(ReportError, match="more than 2 passages"):
        _check(planted, default_register())


# -- the words -----------------------------------------------------------------------------------


def test_every_word_is_linted_and_the_pdf_adds_none(model, pdf_text) -> None:
    assert model.violations() == []
    supplied = " ".join(
        [text.text for _, text in model.texts()]
        + [sentence.text for _, sentence in model.sentences()]
        + [link for _, link in model.links()]
        + [entry.code for entry in model.does.entries]
    )
    known = {word.lower() for word in _words(supplied)}
    stray = sorted({word.lower() for word in _words(_section(pdf_text, model))} - known)
    assert stray == [], stray


def test_the_sections_own_words_carry_no_praise_and_no_count(model) -> None:
    own = [model.does.heading.text, model.does.intro.text]
    own += [entry.no_quote.text for entry in model.does.entries if entry.no_quote is not None]
    rules = default_register()
    for text in own:
        assert not re.search(r"\b(excellent|strong|good|great|effective|well)\b", text, re.I)
    assert not re.search(r"\d", model.does.heading.text)
    # Read with the praise list as the bank reads them: clean.
    for shape, text in (
        ("labels.report_does_heading", model.does.heading.text),
        ("formats.report_does_intro", model.does.intro.text),
    ):
        assert rules.lint(text, "A", where=shape, shape=shape, sentence=False) == []


@pytest.mark.parametrize(
    ("section", "name", "planted"),
    [
        ("labels", "report_does_heading", "What the course already does well"),
        ("labels", "report_does_no_quote", "An excellent criterion; no passage was quoted."),
        (
            "formats",
            "report_does_intro",
            "Strong criteria the reviewer rated {label}. The workbook {workbook} lists them.",
        ),
    ],
)
def test_the_praise_list_refuses_a_planted_praise_word(section, name, planted) -> None:
    payload = yaml.safe_load(BANK.read_text(encoding="utf-8"))
    payload[section][name]["text"] = planted
    with pytest.raises(PhraseBankError, match="praise rule"):
        load_bank_from(payload)


def test_the_praise_list_reads_only_the_entries_it_names() -> None:
    """The narrative's "What is strong" heading is SPEC §08's, and the bank still loads with it."""
    payload: dict[str, Any] = yaml.safe_load(BANK.read_text(encoding="utf-8"))
    assert "strong" in payload["formats"]["heading_strong"]["text"].lower()
    load_bank_from(payload)


def load_bank_from(payload: dict[str, Any]):
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "phrases.yaml"
        path.write_text(yaml.safe_dump(payload, allow_unicode=True), encoding="utf-8")
        return load_bank(path)


# -- where it is not -----------------------------------------------------------------------------


def test_the_review_screen_does_not_carry_it() -> None:
    """Nothing outside the report reads the section's words: not the review screen's code, not its
    templates. (The bank and the report model are the only places they are named.)"""
    package = REPO / "src" / "sightline"
    report_side = {package / "report", package / "voice"}
    read = 0
    for path in package.rglob("*"):
        if not path.is_file() or path.suffix not in {".py", ".html", ".css", ".js"}:
            continue
        if any(side in path.parents for side in report_side):
            continue
        read += 1
        body = path.read_text(encoding="utf-8")
        assert "report_does_" not in body, path
        assert HEADING not in body, path
        assert "DOES_PASSAGE_GROUPS" not in body, path
    assert read > 20, "the scan read almost nothing; it would pass on anything"
    assert (package / "templates").is_dir() and (package / "review").is_dir()
