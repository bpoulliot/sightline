"""Item 99: an export gives two PDFs — a short course report for the faculty member, and the
evidence report, which is the PDF before it retitled — and is refused until every criterion is
rated.

The course is the synthetic sample through the RSI pack with the suite's scripted stand-in
extractions (``test_report_full_sections._payload``); the reviewer's ratings, comments, summaries
and accepted suggestions are ``course_report_fixtures``', every word invented and sized from what
items 97 and 98 measured. Nothing here calls a model or Canvas.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

import course_report_fixtures as reviewed
from pdf_reader import read_pdf
from sightline.batch import BatchRunner, ExportGate, create_batch_run, pipeline_factory
from sightline.paths import DataPaths
from sightline.report import (
    COURSE_REPORT_FILENAME,
    EVIDENCE_FILENAME,
    ReportError,
    UnratedCriteriaError,
    build_course_report,
    build_report,
    course_html,
    load_review,
    parse_review,
    to_course_pdf,
    to_html,
    to_pdf,
)
from sightline.report.__main__ import main as report_main
from sightline.report.course import _check
from sightline.rubric.overrides import MachineProposal, record_override
from sightline.rubric.states import Rating
from sightline.store import RunStore
from sightline.suggest import Accepted
from sightline.voice import default_register
from sightline.voice.bank import PhraseBankError, load_bank
from sightline.voice.lint import mask
from sightline.workbook import WORKBOOK_FILENAME, build_workbook, to_xlsx
from test_report import SavedReviewPipeline, _merge, _words
from test_report_full_sections import RSI, RSI_STAND_IN, _payload

OPENED = datetime(2026, 9, 1, 12, 30, tzinfo=UTC)
REPO = Path(__file__).resolve().parents[1]
BANK = REPO / "src" / "sightline" / "voice" / "phrases.yaml"
SAMPLE = REPO / "examples" / "sample-report"
REFERENCE = "uccs-oscqr-3-1-3"

#: Words of the evidence report's method the course report never prints in its own words.
FORBIDDEN = (
    "tier",
    "determinacy",
    "coverage",
    "near a band",
    "threshold",
    "hours",
    "effort",
    "estimate",
    "quote",
    "passage",
    "workbook",
    "Sightline",
    "parser",
    "model",
)

#: The page budget the operator confirmed for the sample course's RSI course report (2026-12-17).
RSI_PAGES = 4


# -- fixtures -------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def payload() -> Mapping[str, Any]:
    return _payload(RSI, RSI_STAND_IN)


@pytest.fixture(scope="module")
def loaded(payload):
    return load_review(payload)


def _course(loaded, **changes: Any):
    given: dict[str, Any] = {
        "ratings": reviewed.RATINGS,
        "comments": reviewed.comments(),
        "summaries": reviewed.summaries(loaded),
        "suggestions": reviewed.suggestions(1),
    }
    given.update(changes)
    return build_course_report(loaded, created=OPENED, **given)


@pytest.fixture(scope="module")
def model(loaded):
    return _course(loaded)


@pytest.fixture(scope="module")
def pdf(model) -> bytes:
    return to_course_pdf(model)


@pytest.fixture(scope="module")
def pages(pdf):
    return read_pdf(pdf)


@pytest.fixture(scope="module")
def pdf_text(pages) -> str:
    return "\n".join(page.text for page in pages)


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# -- the course report ----------------------------------------------------------------------------


def test_the_sample_courses_rsi_course_report_fits_four_pages(model, pages, loaded) -> None:
    """The acceptance (operator, 2026-12-17), on a review with every part of the report in it."""
    assert len(pages) <= RSI_PAGES, f"{len(pages)} pages"
    # Every part is there, so the count is not of a thin report.
    assert model.colour.colour == "yellow"
    assert len([e for s in model.criteria for e in s.entries]) == len(loaded.projection.rows) == 18
    assert sum(e.summary is not None for s in model.criteria for e in s.entries) == 14
    assert len(model.revisions) == 15 and len(model.strengths) == 3
    assert all(strength.enhancements for strength in model.strengths)


def test_the_report_prints_in_the_decided_order(model, pdf_text) -> None:
    flat = _flat(pdf_text)
    order = [
        model.kind.text,
        model.course.text,
        model.instrument.text,
        model.colour.heading.text,
        model.colour.counts.text,
        model.criteria_heading.text,
        model.revisions_heading.text,
        model.strengths_heading.text,
    ]
    # Case-insensitively: the stylesheet sets the kind line in capitals.
    at = [flat.lower().find(_flat(text).lower()) for text in order]
    assert -1 not in at, dict(zip(order, at, strict=True))
    assert at == sorted(at)


def test_one_compact_entry_per_criterion_with_proposal_rating_comment_and_summary(
    model, loaded, pdf_text
) -> None:
    flat = _flat(pdf_text)
    summaries = reviewed.summaries(loaded)
    comments = reviewed.comments()
    rows = {row.code: row for row in loaded.projection.rows}
    entries = {e.code: e for s in model.criteria for e in s.entries}
    assert list(entries) == [row.code for row in loaded.projection.rows]
    for code, entry in entries.items():
        row = rows[code]
        if row.tier.value == "C":
            assert entry.proposal.text == "None: this criterion is the reviewer's call"
        else:
            assert entry.proposal.text == f"Automated proposal: {row.label}"
        assert entry.rating.text.startswith("Reviewer's rating: ")
        assert (entry.comment is None) == (code not in comments)
        assert (entry.summary is None) == (code not in summaries)
        for text in (entry.criterion, entry.proposal, entry.rating, entry.comment, entry.summary):
            if text is not None:
                assert _flat(text.text) in flat, (code, text.text[:40])


def test_a_criterion_with_no_approved_summary_prints_the_comment_alone(loaded) -> None:
    comments = reviewed.comments()
    assert "13" in comments and "13" not in reviewed.summaries(loaded)
    entry = next(e for s in _course(loaded).criteria for e in s.entries if e.code == "13")
    assert entry.summary is None
    assert entry.comment is not None
    assert entry.comment.text == f"Reviewer's comment: {comments['13']}"
    html = course_html(_course(loaded))
    article = re.search(r'<article class="entry" id="row-13">(.*?)</article>', html, re.S)
    assert article is not None and "Summary" not in article.group(1)


def test_the_summary_of_revisions_follows_priority_then_the_reviewers_band() -> None:
    """On 3.1.3, which has priorities: Essential before Very Important, then the largest band."""
    loaded = load_review(_payload(REFERENCE, {}))
    rows = loaded.projection.rows
    by_priority: dict[str | None, list[str]] = {}
    for row in rows:
        by_priority.setdefault(row.priority, []).append(row.code)
    essential = by_priority["Essential"]
    other = next(
        codes for priority, codes in by_priority.items() if priority not in (None, "Essential")
    )
    ratings = dict.fromkeys((row.code for row in rows), Rating.SUFFICIENTLY_PRESENT)
    # Pack order within each tier would put these first; the band and the priority must win.
    picks = {
        other[0]: Rating.MAJOR,
        essential[2]: Rating.MINOR,
        essential[1]: Rating.MODERATE,
        essential[0]: Rating.MINOR,
    }
    ratings.update(picks)
    accepted = {
        code: (Accepted(text=f"Revise the item named for {code}.", optional=False),)
        for code in picks
    }
    model = build_course_report(loaded, created=OPENED, ratings=ratings, suggestions=accepted)
    assert [revision.code for revision in model.revisions] == [
        essential[1],  # Essential, Moderate Revision
        essential[0],  # Essential, Minor Revision, earlier in the pack
        essential[2],  # Essential, Minor Revision
        other[0],  # a later priority, though Major Revision
    ]
    assert model.revisions[0].head.text == f"{essential[1]} · Moderate Revision"


def test_strengths_are_the_criteria_rated_sufficiently_present_with_their_enhancements(
    model, loaded
) -> None:
    sp = [
        code for code, rating in reviewed.RATINGS.items() if rating is Rating.SUFFICIENTLY_PRESENT
    ]
    assert [strength.code for strength in model.strengths] == sp
    suggestions = reviewed.suggestions(1)
    for strength in model.strengths:
        (only,) = suggestions[strength.code]
        assert only.optional
        assert [text.text for text in strength.enhancements] == [
            f"Optional enhancement, accepted by the reviewer: {only.text}"
        ]
    # An optional enhancement is never listed as a revision, and a proposal alone is not a strength.
    assert not {revision.code for revision in model.revisions} & set(sp)
    proposed_only = [
        row.code for row in loaded.projection.rows if row.rating is Rating.SUFFICIENTLY_PRESENT
    ]
    assert "5" in proposed_only
    rated_otherwise = dict(reviewed.RATINGS, **{"5": Rating.MINOR})
    again = _course(loaded, ratings=rated_otherwise)
    assert "5" not in [strength.code for strength in again.strengths]


def test_nothing_accepted_and_nothing_sufficiently_present_each_say_so(loaded) -> None:
    ratings = dict.fromkeys(reviewed.RATINGS, Rating.MINOR)
    model = _course(loaded, ratings=ratings, suggestions={})
    assert model.revisions == () and model.strengths == ()
    assert model.revisions_none is not None and model.strengths_none is not None
    assert model.strengths_none.text == "The reviewer rated no criterion Sufficiently Present."


def test_the_colour_block_names_the_counts_and_the_not_applicable_exclusions(loaded) -> None:
    ratings = dict(reviewed.RATINGS, **{"18": Rating.NOT_APPLICABLE, "16": Rating.NOT_APPLICABLE})
    model = _course(loaded, ratings=ratings)
    assert model.colour.colour == "yellow"
    assert [lamp.word.text for lamp in model.colour.lamps if lamp.word] == ["Yellow"]
    assert (
        model.colour.counts.text
        == "1 of 16 rated criteria at Major Revision; 1 at Moderate Revision."
    )
    assert model.colour.excluded.text == (
        "Recorded by the reviewer as Not Applicable, and left out of the count: 16, 18."
    )
    every_na = _course(loaded, ratings=dict.fromkeys(reviewed.RATINGS, Rating.NOT_APPLICABLE))
    assert every_na.colour.colour is None and every_na.colour.lamps == ()
    assert "No colour" in every_na.colour.pending.text


def test_build_is_refused_while_a_criterion_is_unrated_naming_it(loaded) -> None:
    ratings = {code: r for code, r in reviewed.RATINGS.items() if code not in {"4", "16"}}
    with pytest.raises(UnratedCriteriaError) as refused:
        _course(loaded, ratings=ratings)
    assert refused.value.codes == ("4", "16")
    assert "2 criteria have no rating recorded by the reviewer: 4, 16." in str(refused.value)


# -- the words ------------------------------------------------------------------------------------


def test_every_word_not_the_reviewers_or_approved_is_the_banks_and_linted(
    model, pdf_text, loaded
) -> None:
    """The template writes nothing: every printed word is a piece of the model, and every piece is
    either a bank entry (linted, and read by the course_report list) or a verbatim value — the
    reviewer's words, the instrument's, a code or the course's name."""
    assert model.violations() == []
    supplied = " ".join(
        [text.text for _, text in model.texts()]
        + [link for _, link in model.links()]
        + [entry.code for section in model.criteria for entry in section.entries]
        + [str(n) for n in range(0, 40)]
    )
    known = {word.lower() for word in _words(supplied)}
    stray = sorted({word.lower() for word in _words(re.sub(r"-\n", "-", pdf_text))} - known)
    assert stray == [], stray
    # Every bank entry the report prints is one the course_report list reads.
    rules = default_register()
    assert model.entries <= rules.course_report_forbidden_in
    assert model.entries, "the report printed no bank entry"
    # And every course_report entry in the bank is in the list, so a new one cannot slip by.
    bank = yaml.safe_load(BANK.read_text(encoding="utf-8"))
    own = {
        f"{section}.{name}"
        for section in ("formats", "labels")
        for name in bank[section]
        if name.startswith("course_report_")
    }
    assert own <= rules.course_report_forbidden_in


def test_the_course_report_carries_no_method_tier_coverage_near_boundary_hours_or_quotes(
    model, pdf_text, loaded
) -> None:
    flat = _flat(pdf_text)
    # Sightline's own words: everything but the reviewer's, the instrument's and the course's.
    spans = []
    values = {entry.criterion.text for section in model.criteria for entry in section.entries}
    values |= set(reviewed.comments().values()) | set(reviewed.summaries(loaded).values())
    values |= {a.text for items in reviewed.suggestions(1).values() for a in items}
    values |= {model.course.text, loaded.pack.name}
    values |= {section.title.text for section in model.criteria}
    for value in sorted(values, key=len, reverse=True):
        spans += [(m.start(), m.end()) for m in re.finditer(re.escape(_flat(value)), flat)]
    own = mask(flat, _merge(spans))
    for word in FORBIDDEN:
        assert not re.search(rf"\b{word}\b", own, re.I), word
    # No quote list: not one verified quote of the review is printed.
    quotes = {e.quote for x in loaded.extractions.values() for e in x.result.evidence}
    assert quotes, "the review holds no quote to look for"
    assert [quote for quote in quotes if _flat(quote) in flat] == []
    # And no line of the evidence report's preamble or block headings.
    evidence = build_report(loaded, created=OPENED, overrides=reviewed.RATINGS)
    for text in (evidence.about, evidence.labels["report_about_heading"], evidence.compact_intro):
        assert _flat(text.text) not in flat


@pytest.mark.parametrize(
    ("section", "name", "planted"),
    [
        ("formats", "course_report_proposal", "Automated proposal, 3 hours of effort: {label}"),
        ("labels", "course_report_criteria_heading", "Criterion by criterion, by tier"),
        ("formats", "course_report_summary", "Quoted from the course: {text}"),
        (
            "formats",
            "colour_counts",
            "{major_count} of {rated} at {major}; {moderate_count} at {moderate} (coverage).",
        ),
    ],
)
def test_the_course_report_list_refuses_a_planted_word(section, name, planted) -> None:
    payload = yaml.safe_load(BANK.read_text(encoding="utf-8"))
    payload[section][name]["text"] = planted
    with pytest.raises(PhraseBankError, match="course_report rule"):
        _load_bank_from(payload)


def test_the_course_report_list_reads_only_the_entries_it_names() -> None:
    """The evidence report's own words keep their tier and coverage vocabulary."""
    payload = yaml.safe_load(BANK.read_text(encoding="utf-8"))
    assert "parser" in payload["labels"]["report_block_A"]["text"]
    _load_bank_from(payload)


def test_a_bank_entry_outside_the_list_is_refused_by_the_build(model) -> None:
    planted = replace(model, entries=model.entries | {"labels.report_block_A"})
    with pytest.raises(ReportError, match="course_report list does not read"):
        _check(planted, default_register())


def _load_bank_from(payload: dict[str, Any]):
    import tempfile

    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "phrases.yaml"
        path.write_text(yaml.safe_dump(payload, allow_unicode=True), encoding="utf-8")
        return load_bank(path)


def test_the_course_report_is_byte_identical_on_a_rerun_and_dated_when_opened(model, pdf) -> None:
    assert to_course_pdf(model) == pdf
    html = course_html(model)
    assert '<meta name="dcterms.created" content="2026-09-01T12:30:00Z">' in html
    assert "<title>Introduction to Synthetic Studies: course report against" in html


# -- the evidence report --------------------------------------------------------------------------

#: The evidence report's HTML with its title block (``<title>`` and the masthead) set aside, hashed,
#: as origin/main rendered it before item 99 split the course report out. Taken on two reviews: the
#: committed sample (nothing rated) and the RSI review above with every rating, saved summary and
#: accepted suggestion in it. A later item that changes the evidence report on purpose re-pins these
#: and says why.
BEFORE_99 = {
    "sample": "1c8e078bc7d8e77d91e80349c4e3aa77ad8a4a169817b173df75538dfb90a309",
    "rated": "de713fcf22eb5e45725af24302ee439defbe1a1d330ea7fc79fdc2f0655aa461",
}


def _without_title_block(html: str) -> str:
    body, titles = re.subn(r"<title>.*?</title>", "<title></title>", html, count=1, flags=re.S)
    body, heads = re.subn(
        r'<header class="masthead">.*?</header>',
        '<header class="masthead"></header>',
        body,
        count=1,
        flags=re.S,
    )
    assert titles == heads == 1, "the title block was not found"
    return body


def _evidence_reviews(loaded) -> Iterator[tuple[str, str]]:
    sample = parse_review((SAMPLE / "review.json").read_text(encoding="utf-8"))
    opened = datetime.fromisoformat(json.loads((SAMPLE / "render.json").read_text())["opened_at"])
    yield "sample", to_html(build_report(sample, created=opened))
    yield "rated", to_html(
        build_report(
            loaded,
            created=OPENED,
            overrides=reviewed.RATINGS,
            summaries=reviewed.summaries(loaded),
            suggestions=reviewed.suggestions(2),
        )
    )


def test_the_evidence_report_is_todays_pdf_apart_from_its_title_block(loaded) -> None:
    for name, html in _evidence_reviews(loaded):
        digest = hashlib.sha256(_without_title_block(html).encode("utf-8")).hexdigest()
        assert digest == BEFORE_99[name], name
        head = re.search(r'<header class="masthead">(.*?)</header>', html, re.S).group(1)
        assert ">Evidence report<" in head, name
        title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
        assert ": evidence report, a review pass against " in title, name


def test_the_title_block_check_fires_both_ways(loaded) -> None:
    """A change outside the title block moves the hash; a change inside it does not."""
    (_, html), *_ = _evidence_reviews(loaded)
    base = hashlib.sha256(_without_title_block(html).encode()).hexdigest()
    inside = html.replace(">Evidence report<", ">Another title<", 1)
    assert hashlib.sha256(_without_title_block(inside).encode()).hexdigest() == base
    outside = html.replace("What this document is", "What this document was", 1)
    assert outside != html
    assert hashlib.sha256(_without_title_block(outside).encode()).hexdigest() != base


def test_the_evidence_pdf_opens_with_its_title(loaded) -> None:
    pdf = to_pdf(build_report(loaded, created=OPENED, overrides=reviewed.RATINGS))
    first = read_pdf(pdf)[0].text.splitlines()
    assert "EVIDENCE REPORT" in [line.strip().upper() for line in first[:3]]


# -- the export ------------------------------------------------------------------------------------


@pytest.fixture
def finished(payload, paths: DataPaths) -> Iterator[tuple[RunStore, str]]:
    store = RunStore.open(paths)
    run_id = create_batch_run(store, ["examples/sample-course"], rubric_pack=RSI)
    pipeline = SavedReviewPipeline(json.loads(json.dumps(payload)))
    asyncio.run(BatchRunner(store, paths, pipeline_factory(pipeline)).execute(run_id))
    run = store.get_run(run_id)
    assert run is not None
    yield store, run.courses[0].id
    store.dispose()


def _rate(store: RunStore, course_id: str, loaded, ratings: Mapping[str, Rating]) -> None:
    comments = reviewed.comments()
    for code, rating in ratings.items():
        record_override(
            store,
            course_id=course_id,
            proposal=MachineProposal.from_projection(loaded.projection, code),
            human=rating,
            reviewer="A. Reviewer",
            note=comments.get(code),
        )


def _files(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file() and not path.name.startswith("sightline.sqlite")
    }


def test_export_is_refused_with_an_unrated_criterion_and_writes_nothing(
    finished, paths, loaded, monkeypatch, capsys
) -> None:
    store, course_id = finished
    monkeypatch.setenv("SIGHTLINE_DATA_DIR", str(paths.root))
    ExportGate(store, paths).open_review(course_id)
    _rate(store, course_id, loaded, {c: r for c, r in reviewed.RATINGS.items() if c != "9"})
    before = _files(paths.root)
    assert report_main(["export", course_id]) == 1
    err = capsys.readouterr().err
    assert "Nothing was exported: 1 criterion has no rating recorded by the reviewer: 9." in err
    assert _files(paths.root) == before
    assert list(paths.resolve("reports").rglob("*")) == []


def test_export_writes_both_pdfs_and_the_workbook_through_the_gate(
    finished, paths, loaded, monkeypatch, capsys
) -> None:
    store, course_id = finished
    monkeypatch.setenv("SIGHTLINE_DATA_DIR", str(paths.root))
    opened = ExportGate(store, paths).open_review(course_id)
    _rate(store, course_id, loaded, reviewed.RATINGS)
    assert report_main(["export", course_id]) == 0
    after = _files(paths.root)
    names = sorted(name for name in after if name.startswith("reports/"))
    assert names == sorted(
        f"reports/{course_id}/{name}"
        for name in (COURSE_REPORT_FILENAME, EVIDENCE_FILENAME, WORKBOOK_FILENAME)
    )
    run_id = store.get_course(course_id).run_id
    review = parse_review(
        (paths.root / f"runs/{run_id}/courses/{course_id}/review.json").read_text("utf-8")
    )
    comments = reviewed.comments()
    assert after[f"reports/{course_id}/{COURSE_REPORT_FILENAME}"] == to_course_pdf(
        build_course_report(review, created=opened, ratings=reviewed.RATINGS, comments=comments)
    )
    assert after[f"reports/{course_id}/{EVIDENCE_FILENAME}"] == to_pdf(
        build_report(review, created=opened, overrides=reviewed.RATINGS)
    )
    # The workbook does not change: the same bytes the workbook builder gives from the same review
    # and ratings, which take no comment, summary or suggestion.
    assert after[f"reports/{course_id}/{WORKBOOK_FILENAME}"] == to_xlsx(
        build_workbook(
            review.projection,
            review.pack,
            base_url=review.base_url or "",
            created=opened,
            report=review.report,
            extractions=review.extractions,
            course_id=review.course_id,
            overrides=reviewed.RATINGS,
        )
    )
