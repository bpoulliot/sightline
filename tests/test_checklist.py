"""Roadmap item 86: a checklist of observable facts on a pack row, and the RSI drafts.

A pack row may carry a ``checklist``: a short list of checks, each one observable fact in plain
words, each citing the words of its own row, and each either COMPUTED (a capability tag, showing its
detectors' evidence) or a QUESTION (asked in the row pass, showing the verified quotes the model
named as answering it). It is structured evidence and nothing else: no rating follows from it and
no tier changes. These tests cover the schema and the loader, packs without checklists, both kinds
of check through the real paths, the RSI drafts, the register lint, and the two surfaces.
"""

from __future__ import annotations

import asyncio
import io
import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import openpyxl
import pytest
import yaml

import ollama_recordings as recordings
from form_clients import FormClient as TestClient
from sightline.app import create_app
from sightline.batch import CourseWork, Stage, StageOutcome
from sightline.batch.pipeline import BundleSource, ReviewPipeline
from sightline.batch.runner import BatchRunner, create_batch_run, pipeline_factory
from sightline.config import Settings
from sightline.detect import Tier
from sightline.extract.runner import RowExtractor, answer_requests
from sightline.extract.schema import (
    RESPONSE_SCHEMA,
    SchemaViolation,
    parse_response,
    response_schema,
)
from sightline.llm.client import OllamaClient
from sightline.paths import DataPaths
from sightline.report import load_review
from sightline.review.screen import ReviewScreen, View
from sightline.rubric import shipped_packs
from sightline.rubric.mapping import MappingError
from sightline.rubric.mapping import loads as load_mapping
from sightline.rubric.pack import Check, Criterion, RubricPackError, loads
from sightline.rubric.project import project
from sightline.rubric.routing import ExtractionRequest, manifest, questions_of
from sightline.rubric.shipped import packs_dir
from sightline.rubric.states import Coverage
from sightline.store import RunStore
from sightline.voice import default_register
from sightline.voice.checklist import checklist_violations, render_checklist
from sightline.voice.lint import load_register
from sightline.workbook import build_workbook, to_xlsx
from voice_fixtures import MODEL, sample_document, sample_projection

REPO = Path(__file__).resolve().parents[1]
RSI = "uccs-oscqr-rsi"
REFERENCE = "uccs-oscqr-3-1-3"
OPENED = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)
BASE_URL = "https://canvas.example.edu"

#: The drafts' rows (decided 2026-12-16): RSI rows that end in No Response. 14 is item 66's, and
#: 15 and 16 are Tier C, so none of those carries one.
DRAFTED = ("2", "3", "12", "13")

PACK = """\
schema_version: 1
id: checklist-test
name: Checklist test
version: "1"
sections:
  - {code: S, title: Section}
criteria:
  - code: R1
    section: S
    text: The course names the software learners need and links to its privacy policy.
    tier: B
    checklist:
      - id: a
        check: A passage names software learners need.
        cites: names the software learners need
        question: Does the passage name software learners need?
      - id: b
        check: Links to learner support services.
        cites: links to its privacy policy
        tag: support_resource_links
  - code: R2
    section: S
    text: A row with no checklist at all.
    tier: B
"""


def _pack_with(**changes: Any) -> str:
    """:data:`PACK` with R1's first check changed (a key set to ``None`` is removed)."""
    payload = yaml.safe_load(PACK)
    check = payload["criteria"][0]["checklist"][0]
    for key, value in changes.items():
        if value is None:
            check.pop(key, None)
        else:
            check[key] = value
    return yaml.safe_dump(payload, sort_keys=False)


# -- the schema and the loader --------------------------------------------------------------------


def test_the_schema_accepts_a_checklist_and_the_pack_round_trips() -> None:
    pack = loads(PACK)
    row = pack.criterion("R1")
    assert row is not None
    assert [check.id for check in row.checklist] == ["a", "b"]
    assert row.checklist[0].question and not row.checklist[0].computed
    assert row.checklist[1].tag == "support_resource_links" and row.checklist[1].computed
    assert [check.id for check in row.questions] == ["a"]
    assert loads(pack.to_yaml()) == pack
    # A checklist is not a binding: the row stays unbound.
    assert row.bindings == ()


@pytest.mark.parametrize(
    ("changes", "where"),
    [
        ({"tag": "support_resource_links"}, r"\$\.criteria\[0\]\.checklist\[0\]"),  # both kinds
        ({"question": None}, r"\$\.criteria\[0\]\.checklist\[0\]"),  # neither kind
        ({"verdict": "met"}, r"\$\.criteria\[0\]\.checklist\[0\]"),  # no field for one
        ({"id": "A1"}, r"\$\.criteria\[0\]\.checklist\[0\]\.id"),
        ({"check": ""}, r"\$\.criteria\[0\]\.checklist\[0\]\.check"),
        ({"cites": None}, r"\$\.criteria\[0\]\.checklist\[0\]"),
    ],
)
def test_the_schema_refuses_a_malformed_check_naming_its_path(
    changes: dict[str, Any], where: str
) -> None:
    with pytest.raises(RubricPackError, match=where):
        loads(_pack_with(**changes))


def test_the_loader_refuses_what_the_schema_cannot_say() -> None:
    # A citation that is not the row's own words: a check rests on its row and no other text.
    with pytest.raises(RubricPackError, match=r"checklist\[0\]\.cites.*not in the text"):
        loads(_pack_with(cites="course objectives"))
    # Whitespace is the only difference a citation may have from its row.
    assert loads(_pack_with(cites="names  the\nsoftware")).criterion("R1") is not None
    # Two checks sharing an id: the row pass attributes quotes by id.
    with pytest.raises(RubricPackError, match=r"checklist\[1\]\.id.*used twice"):
        loads(PACK.replace("      - id: b\n", "      - id: a\n"))
    # An empty list, and a checklist on a Tier D row.
    with pytest.raises(RubricPackError, match=r"criteria\[1\]\.checklist"):
        loads(PACK + "    checklist: []\n")
    with pytest.raises(RubricPackError, match=r"Tier D"):
        loads(PACK.replace("    tier: B\n    checklist:", "    tier: D\n    checklist:", 1))
    with pytest.raises(ValueError, match="exactly one"):
        Check(id="a", check="x", cites="x")


def test_a_pack_without_checklists_loads_unchanged(repo_root: Path) -> None:
    """Takes a fixture because it runs every detector over the sample course: the detector
    integrity ledger (item 21) counts a fixture-free test that does so as a registry sweep."""
    reference = shipped_packs()[REFERENCE]
    assert all(not row.checklist for row in reference.criteria)
    assert "checklist" not in json.dumps(reference.to_dict())
    assert loads(reference.to_yaml()) == reference
    assert questions_of(reference) == {}
    # The RSI pack with its checklists taken out is the same pack in every other respect, and it
    # projects to the same rows: a check's tag is not a binding and moves no reading.
    rsi = shipped_packs()[RSI]
    payload = rsi.to_dict()
    for row in payload["criteria"]:
        row.pop("checklist", None)
    stripped = loads(yaml.safe_dump(payload, sort_keys=False))
    assert [row.code for row in stripped.criteria] == [row.code for row in rsi.criteria]
    for before, after in zip(stripped.criteria, rsi.criteria, strict=True):
        assert (before.tier, before.bindings, before.text) == (
            after.tier,
            after.bindings,
            after.text,
        )
    document = sample_document(repo_root)
    _, report = sample_projection(document, RSI)
    with_lists = project(rsi, report)
    without = project(stripped, report)
    assert [(r.code, r.rating, r.hours, r.coverage) for r in with_lists.rows] == [
        (r.code, r.rating, r.hours, r.coverage) for r in without.rows
    ]


def test_a_mapping_carries_a_checklist_and_refuses_a_malformed_one() -> None:
    mapping = load_mapping("""
pack: x
criteria:
  "1":
    tier: B
    checklist:
      - {id: a, check: A fact., cites: words, question: "Is it there?"}
""")
    (check,) = mapping.criteria["1"].checklist
    assert (check.id, check.question) == ("a", "Is it there?")
    bad = [
        "checklist: {id: a}",
        "checklist: []",
        "checklist: [{id: a, check: A fact., cites: words}]",
        "checklist: [{id: a, check: A fact., cites: words, tag: t, question: 'q?'}]",
        "checklist: [{id: a, check: A fact., cites: words, tag: t, rating: met}]",
        "checklist: [{id: a, check: 3, cites: words, tag: t}]",
    ]
    for entry in bad:
        with pytest.raises(MappingError, match="checklist"):
            load_mapping(f'pack: x\ncriteria:\n  "1":\n    {entry}\n')


# -- the row pass ---------------------------------------------------------------------------------


def test_a_row_without_question_checks_asks_exactly_what_it_did() -> None:
    request = ExtractionRequest(
        criterion="R2",
        section="S",
        text="A row.",
        tier=Tier.B,
        coverage=Coverage.NO_DETERMINISTIC_COVERAGE,
        reason="r",
        expects="e",
    )
    extractor = RowExtractor(request)
    assert extractor.checks == ()
    assert "narrower questions" not in extractor.ask
    assert response_schema(extractor.checks) is RESPONSE_SCHEMA
    asked = RowExtractor(
        ExtractionRequest(
            criterion="R1",
            section="S",
            text="A row.",
            tier=Tier.B,
            coverage=Coverage.NO_DETERMINISTIC_COVERAGE,
            reason="r",
            expects="e",
            checks=(("a", "Does it say so?"), ("c", "Is there one?")),
        )
    )
    assert asked.checks == ("a", "c")
    assert asked.ask.startswith(extractor.ask)
    assert "    a: Does it say so?\n    c: Is there one?" in asked.ask


def test_the_response_names_only_the_rows_own_checks() -> None:
    one = '{"findings": [{"quote": "q", "location": "l", "checks": ["b"]}]}'
    (finding,) = parse_response(one, checks=("a", "b"))
    assert finding.checks == ("b",)
    assert parse_response('{"findings": []}', checks=("a",)) == ()
    refused = [
        '{"findings": [{"quote": "q", "location": "l"}]}',  # missing when asked
        '{"findings": [{"quote": "q", "location": "l", "checks": ["z"]}]}',  # not this row's
        '{"findings": [{"quote": "q", "location": "l", "checks": ["a", "a"]}]}',
        '{"findings": [{"quote": "q", "location": "l", "checks": "a"}]}',
    ]
    for content in refused:
        with pytest.raises(SchemaViolation):
            parse_response(content, checks=("a", "b"))
    # A request that asked none refuses the key, as it always did.
    with pytest.raises(SchemaViolation):
        parse_response(one)
    schema = response_schema(("a", "b"))
    item = schema["properties"]["findings"]["items"]
    assert item["properties"]["checks"]["items"]["enum"] == ["a", "b"]
    assert "rating" not in json.dumps(schema)


# -- a review of the sample course through the RSI pack, with question checks asked --------------

#: RSI 13's stand-in answer: sentences of the synthetic sample course, each with the checks the
#: stand-in names for it. The last is not in the course: verification must discard it.
ANSWERS: Mapping[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    "13": (
        ("Reply to at least two classmates.", ("d",)),
        ("Submit your lab report as a PDF.", ()),
        ("Introduce yourself to the class in this discussion.", ("b",)),
    ),
}


def _host(answers: Mapping[str, tuple[tuple[str, tuple[str, ...]], ...]]) -> httpx.MockTransport:
    recorded = recordings.only([MODEL])
    rsi = shipped_packs()[RSI]
    by_text = {rsi.criterion(code).text: lines for code, lines in answers.items()}  # type: ignore[union-attr]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path != "/api/chat":
            recorded.calls.append(request)
            return recorded._handle(request)
        payload = json.loads(request.content)
        content = payload["messages"][1]["content"]
        parts = content.split("---\n")
        passage = parts[1] if len(parts) >= 3 else ""
        asked = "checks" in payload["format"]["properties"]["findings"]["items"]["properties"]
        found = []
        for text, lines in by_text.items():
            if text not in content:
                continue
            for sentence, checks in lines:
                fabricated = sentence.startswith("Introduce yourself")
                if sentence in passage or (fabricated and "Reply to at least" in passage):
                    entry: dict[str, Any] = {"quote": sentence, "location": "stand-in"}
                    if asked:
                        entry["checks"] = list(checks)
                    found.append(entry)
        body = recordings.chat_response(MODEL, json.dumps({"findings": found}))
        return httpx.Response(200, json=body, request=request)

    return httpx.MockTransport(handler)


def _review_payload(*, ask: bool) -> dict[str, Any]:
    """The sample course's RSI review file, rows 13 and 2 answered, as the batch saves it."""
    pack = shipped_packs()[RSI]
    document = sample_document(REPO)
    projection, report = sample_projection(document, RSI)
    routing = manifest(projection.rows, questions=questions_of(pack) if ask else None)
    wanted = [request for request in routing.requests if request.criterion in ("2", "13")]

    async def go() -> Any:
        async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=_host(ANSWERS)) as client:
            return await answer_requests(wanted, document, client, MODEL)

    rows = asyncio.run(go())
    work = CourseWork(
        reference="examples/sample-course",
        course_id="run-store-course",
        ordinal=0,
        document=document,
        detection=report,
        projection=projection,
        rows=tuple(rows),
    )
    review = ReviewPipeline(source=BundleSource(), pack=pack).review(work)
    payload = json.loads(json.dumps(review, sort_keys=True, default=str))
    payload["course"]["base_url"] = BASE_URL
    return payload


@pytest.fixture(scope="module")
def asked_payload() -> dict[str, Any]:
    return _review_payload(ask=True)


@pytest.fixture(scope="module")
def asked(asked_payload):
    return load_review(asked_payload)


def _sentences(check) -> list[str]:  # type: ignore[no-untyped-def]
    return [sentence.text for sentence in check.sentences]


def test_a_question_check_shows_the_verified_quotes_named_for_it(asked) -> None:
    extraction = asked.extractions["13"]
    assert extraction.checks_asked == ("b", "c", "d")
    checks = {
        check.id: check
        for check in render_checklist(
            asked.pack.criterion("13"),
            report=asked.report,
            extraction=extraction,
            base_url=asked.base_url,
        )
    }
    assert [c.kind for c in checks.values()] == ["computed", "question", "question", "question"]
    # d: the one quote the stand-in named for it, verified against the course and placed.
    quoted = [s for s in checks["d"].sentences if s.role == "quote"]
    assert len(quoted) == 1 and "Reply to at least two classmates." in quoted[0].text
    assert quoted[0].link and quoted[0].link.startswith(BASE_URL)
    # b: the stand-in named a sentence that is not in the course. Verification discarded it, so
    # the check shows no quote rather than an unverified one.
    assert not [s for s in checks["b"].sentences if s.role == "quote"]
    assert any(d.excerpt.startswith("Introduce yourself") for d in extraction.result.discarded)
    assert checks["b"].sentences[0].shape == "B.checklist_none"
    # c: asked, and nothing named for it.
    assert checks["c"].sentences[0].shape == "B.checklist_none"
    # The quote named for no check is still the row's evidence, and under no check.
    assert any("Submit your lab report" in e.quote for e in extraction.result.evidence)
    assert not any(
        "Submit your lab report" in text for c in checks.values() for text in _sentences(c)
    )


def test_a_computed_check_shows_its_detectors_evidence(asked) -> None:
    check, *_ = render_checklist(
        asked.pack.criterion("13"), report=asked.report, extraction=None, base_url=BASE_URL
    )
    assert check.kind == "computed" and check.source.text == "Computed: discussion_inventory"
    result = asked.report.by_detector("D17")
    assert result is not None and result.capability_tag == "discussion_inventory"
    lines = check.sentences
    assert lines[0].shape in ("A.check", "A.check_unreadable") and "D17" in lines[0].text
    assert f"{len(result.findings)} observation" in lines[0].text
    findings = [s for s in lines if s.role == "finding"]
    assert len(findings) == len(result.findings)
    for sentence, finding in zip(findings, result.findings, strict=True):
        assert finding.observed in sentence.text


def test_a_check_nothing_answered_says_which_of_three_things_is_true(asked) -> None:
    row = Criterion(
        code="X",
        section="S",
        text="t",
        tier=Tier.B,
        checklist=(
            Check(id="a", check="c", cites="t", tag="instructor_presence"),
            Check(id="b", check="c", cites="t", tag="page_titles"),
            Check(id="c", check="c", cites="t", tag="no_such_capability"),
            Check(id="d", check="c", cites="t", question="Is it?"),
        ),
    )
    without_d18 = type(asked.report)(
        results=tuple(r for r in asked.report.results if r.detector != "D18")
    )
    shapes = [
        check.sentences[0].shape
        for check in render_checklist(row, report=without_d18, extraction=None)
    ]
    assert shapes == [
        "D.checklist_not_run",
        "D.checklist_no_detector",
        "D.checklist_unknown_tag",
        "B.checklist_not_asked",
    ]


def test_a_review_made_without_the_questions_says_not_asked(asked) -> None:
    earlier = load_review(_review_payload(ask=False))
    assert earlier.extractions["13"].checks_asked == ()
    checks = render_checklist(
        earlier.pack.criterion("13"), report=earlier.report, extraction=earlier.extractions["13"]
    )
    assert [c.sentences[0].shape for c in checks if c.kind == "question"] == [
        "B.checklist_not_asked"
    ] * 3


# -- the RSI drafts -------------------------------------------------------------------------------


def test_the_rsi_drafts_load_on_their_rows_and_on_no_other() -> None:
    rsi = shipped_packs()[RSI]
    carrying = [row.code for row in rsi.criteria if row.checklist]
    assert carrying == list(DRAFTED)
    for code in DRAFTED:
        row = rsi.criterion(code)
        assert row is not None and row.tier is Tier.B
        for check in row.checklist:
            # Every check cites its own row's words (item 79's rule), and none names a rating.
            assert " ".join(check.cites.split()) in " ".join(row.text.split())
            assert not {"met", "rating", "score"} & set(check.to_dict())
    # Tiers and bindings are as they were: row 2 is still unbound, the rest keep theirs.
    assert rsi.criterion("2").bindings == ()  # type: ignore[union-attr]
    assert rsi.criterion("3").bindings == ("external_tool_inventory",)  # type: ignore[union-attr]
    assert rsi.criterion("12").bindings == ("instructor_presence",)  # type: ignore[union-attr]
    assert rsi.criterion("13").bindings == ("discussion_inventory",)  # type: ignore[union-attr]
    assert {code: [key for key, _ in asked] for code, asked in questions_of(rsi).items()} == {
        "2": ["a", "b"],
        "3": ["a", "c", "d", "f"],
        "12": ["b", "c", "d"],
        "13": ["b", "c", "d"],
    }


def test_the_rsi_drafts_come_from_the_mapping_file() -> None:
    mapping = load_mapping(
        (REPO / "rubrics" / "maps" / f"{RSI}.yaml").read_text(encoding="utf-8"),
        origin=f"{RSI}.yaml",
    )
    rsi = shipped_packs()[RSI]
    for code in DRAFTED:
        assert mapping.criteria[code].checklist == rsi.criterion(code).checklist  # type: ignore[union-attr]


def test_the_register_lint_passes_on_every_checks_wording() -> None:
    for pack in shipped_packs().values():
        assert checklist_violations(pack) == []
    # And it reads them: a grading word in a check, and a hedge in a computed one, are refused.
    text = (packs_dir() / f"{RSI}.yaml").read_text(encoding="utf-8")
    graded = loads(text.replace("A module states its own objectives.", "A module grade."))
    assert [v.rule for v in checklist_violations(graded)] == ["grading"]
    hedged = loads(
        text.replace(
            "check: The discussions the course holds,",
            "check: The discussions the course may hold,",
        )
    )
    assert [v.rule for v in checklist_violations(hedged)] == ["hedge"]
    asked = loads(text.replace("Does the passage state the objectives", "Is the score of"))
    assert [v.rule for v in checklist_violations(asked, load_register())] == ["grading"]


# -- the surfaces ---------------------------------------------------------------------------------


def test_the_review_screen_shows_each_checks_evidence_under_the_row(asked) -> None:
    screen = ReviewScreen(
        course_id="c1", review=asked, opened=OPENED, records={}, reviewer="Pat Example"
    )
    page = screen.category("5", View())
    rows = {row.code: row for row in page.rows}
    labels = [check.label for check in rows["13"].checklist]
    assert labels == ["13.a", "13.b", "13.c", "13.d"]
    assert [c.label for c in rows["12"].checklist] == ["12.a", "12.b", "12.c", "12.d"]
    assert rows["14"].checklist == ()
    # Every word on the page, the checks' own included, passed the lint as the page was built.
    assert page.violations(default_register()) == []
    # The rating form is the one item 16 built: nothing about it reads the checklist.
    assert [c.checked for c in rows["13"].choices].count(True) == 1


def test_the_review_page_prints_the_checklist(
    settings: Settings, paths: DataPaths, asked_payload
) -> None:
    store = RunStore.open(paths)
    try:
        run_id = create_batch_run(store, ["examples/sample-course"], rubric_pack=RSI)

        class Saved:
            async def run(self, stage: Stage, work: CourseWork) -> StageOutcome:
                return work.record(StageOutcome(stage=stage, examined=1, statement="examined 1."))

            def review(self, work: CourseWork) -> Mapping[str, Any]:
                return asked_payload

        asyncio.run(BatchRunner(store, paths, pipeline_factory(Saved())).execute(run_id))
        run = store.get_run(run_id)
        assert run is not None
        course = run.courses[0].id
    finally:
        store.dispose()
    with TestClient(create_app(settings)) as client:
        html = client.get(f"/review/{course}/category/5").text
    assert html.count('class="checklist"') == 2  # rows 12 and 13 of section 5
    assert 'data-check="13.d"' in html and "Reply to at least two classmates." in html
    assert "From the criterion: “support open communication”" in html
    assert "Computed: discussion_inventory" in html


def test_the_workbook_has_a_checklist_column_only_for_a_pack_with_one(asked) -> None:
    model = build_workbook(
        asked.projection,
        asked.pack,
        base_url=BASE_URL,
        created=OPENED,
        report=asked.report,
        extractions=asked.extractions,
    )
    criteria = model.sheets[0]
    assert "col_checklist" in criteria.columns
    at = criteria.columns.index("col_checklist")
    assert criteria.columns[at - 1] == "col_evidence"
    cells = {row[1].text: row[at].text for row in criteria.rows}
    assert cells["13"].startswith("13.a ")
    assert "Reply to at least two classmates." in cells["13"]
    assert cells["14"] == "This criterion carries no checklist."
    book = openpyxl.load_workbook(io.BytesIO(to_xlsx(model)))
    assert book.worksheets[0].cell(row=1, column=at + 1).value == "Checklist"
    # A pack with no checklist gets no column: its workbook is what it was.
    bare = replace(
        asked.pack, criteria=tuple(replace(row, checklist=()) for row in asked.pack.criteria)
    )
    plain = build_workbook(
        asked.projection,
        bare,
        base_url=BASE_URL,
        created=OPENED,
        report=asked.report,
        extractions=asked.extractions,
    )
    assert "col_checklist" not in plain.sheets[0].columns
