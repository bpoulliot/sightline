"""Each routed row reads only the kinds of item and the places its evidence lives in (item 100).

Decided 2026-12-17 (operator): a routed row's pack map entry may carry a **scope**, the item kinds
and module positions its evidence lives in, and the row pass asks only passages inside it. Every
statement that nothing was found names the scope searched, and out of scope is never reported as
absent. A row with no scope keeps today's behaviour, its prompts byte for byte.

Every course here is synthetic, built in this file.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Sequence
from pathlib import Path

import pytest
import yaml

import detector_fixtures as fx
import ollama_recordings as recordings
from sightline.acquire.bundle import load_bundle
from sightline.batch.pipeline import estimated_calls, passages_by_row
from sightline.detect import run_detectors
from sightline.detect.base import ResultState
from sightline.detect.objectives import ObjectivesStated
from sightline.detect.sources import MappingFileSource
from sightline.detect.structure import ModuleOverview, SyllabusPresence
from sightline.extract.base import Corpus, ExtractorResult, prompt_for
from sightline.extract.runner import RowExtraction, RowExtractor, answer_requests
from sightline.extract.scope import Placement, describe
from sightline.llm.client import OllamaClient
from sightline.model import CourseDocument, CourseInfo
from sightline.promptset.core import routed_requests
from sightline.rubric.mapping import MappingError
from sightline.rubric.mapping import loads as load_mapping_text
from sightline.rubric.pack import SCOPE_KINDS, SCOPE_POSITIONS, RubricPackError, Scope, loads
from sightline.rubric.project import project
from sightline.rubric.routing import ExtractionRequest, manifest, questions_of
from sightline.rubric.shipped import shipped_pack
from sightline.voice import default_register, render_row
from sightline.voice.checklist import render_checklist
from test_answer_store import MODEL, CountingHost

#: As item 95's tests: a few checks, never the whole registry, so no test here is a sweep.
CHECKS = (ObjectivesStated(), SyllabusPresence(), ModuleOverview())

RSI = "uccs-oscqr-rsi"
REFERENCE = "uccs-oscqr-3-1-3"
REPO = Path(__file__).resolve().parents[1]

ACTIVITIES = ("assignment", "quiz", "discussion")
#: The scopes roadmap item 100's entry drafted for the routed RSI rows, as the entry lists them.
RSI_DRAFTS: dict[str, Scope] = {
    "1": Scope(kinds=("syllabus", "document"), positions=("module_overview",)),
    "2": Scope(kinds=ACTIVITIES),
    "3": Scope(kinds=("syllabus", "document"), positions=("first_module",)),
    "4": Scope(positions=("course_home", "module_overview")),
    "12": Scope(kinds=("syllabus", "announcement"), positions=("first_module",)),
    "13": Scope(kinds=("discussion",), positions=("first_module",)),
    "14": Scope(kinds=("syllabus", "document"), positions=("first_module",)),
    "15": Scope(kinds=ACTIVITIES),
    "16": Scope(kinds=ACTIVITIES),
    "17": Scope(kinds=ACTIVITIES),
    "18": Scope(kinds=ACTIVITIES),
}
#: The 3.1.3 rows whose text is an RSI row's, which carry that row's scope unchanged.
TWINS = {
    "COAL 1": "1",
    "COAL 5": "2",
    "GSOV 1": "3",
    "GSOV 4": "4",
    "ENIN 1": "12",
    "ENIN 3": "13",
    "ENIN 4": "14",
    "ENIN 7": "15",
    "ENIN 8": "16",
    "ASFE 2": "17",
    "ASFE 4": "18",
}


def scoped_course() -> CourseDocument:
    """Two modules, listed out of position order, a front page, an announcement and the rest.

    Every body carries one sentence of its own, so a prompt says which item it was built from.
    """
    home = dataclasses.replace(
        fx.page("home", "<p>HOME-PAGE welcome to the course.</p>", title="Home"), front_page=True
    )
    meet = fx.page("meet", "<p>MEET-PAGE I am your instructor.</p>", title="Meet your instructor")
    unit2 = fx.page("unit-2", "<p>UNIT2-PAGE read chapter two.</p>", title="Unit 2 readings")
    unit2_overview = fx.page(
        "unit-2-overview",
        "<p>UNIT2-OVERVIEW this unit covers methods.</p>",
        title="Unit 2 Overview",
    )
    extra = fx.page("extra", "<p>EXTRA-PAGE in no module.</p>", title="Extra")
    intros = fx.discussion("701", "Introductions", body="<p>INTRO-DISCUSSION say hello.</p>")
    essay = fx.assignment("901", "Essay", body="<p>ESSAY-ASSIGNMENT write it.</p>")
    welcome = fx.announcement("601", "Welcome", body="<p>WELCOME-ANNOUNCEMENT hello all.</p>")
    first = fx.module(
        "11",
        "Module A",
        fx.module_item("1101", "Week 1", module_id="11", item_type="SubHeader", position=1),
        fx.module_item("1102", meet.title, module_id="11", position=2, target_id=meet.id),
        fx.module_item(
            "1103",
            intros.title,
            module_id="11",
            item_type="Discussion",
            position=3,
            target_id=intros.id,
        ),
        position=1,
    )
    second = fx.module(
        "12",
        "Module B",
        fx.module_item("1201", unit2.title, module_id="12", position=1, target_id=unit2.id),
        fx.module_item(
            "1202",
            essay.title,
            module_id="12",
            item_type="Assignment",
            position=2,
            target_id=essay.id,
        ),
        fx.module_item(
            "1203", unit2_overview.title, module_id="12", position=3, target_id=unit2_overview.id
        ),
        position=2,
    )
    return fx.course(
        [home, meet, unit2, unit2_overview, extra],
        syllabus=fx.syllabus("<p>SYLLABUS-BODY office hours are on Tuesdays.</p>"),
        # Listed second-first on purpose: the first module is the lowest position, not list order.
        modules=[second, first],
        assignments=[essay],
        discussions=[intros],
        announcements=[welcome],
    )


#: The marker sentence of every body in :func:`scoped_course`, by artifact id.
MARKERS = {
    "page:home": "HOME-PAGE",
    "page:meet": "MEET-PAGE",
    "page:unit-2": "UNIT2-PAGE",
    "page:unit-2-overview": "UNIT2-OVERVIEW",
    "page:extra": "EXTRA-PAGE",
    "discussion:701": "INTRO-DISCUSSION",
    "assignment:901": "ESSAY-ASSIGNMENT",
    "announcement:601": "WELCOME-ANNOUNCEMENT",
}


def _requests(
    pack_id: str, document: CourseDocument, *, scoped: bool = True, every_check: bool = False
) -> dict[str, ExtractionRequest]:
    """The requests the batch's projection stage builds; ``scoped=False`` as before item 100.

    ``every_check`` runs the whole registry, as the batch does: only the sample-course tests do,
    as item 95's do (see :data:`CHECKS`).
    """
    pack = shipped_pack(pack_id)
    report = run_detectors(document, only=None if every_check else CHECKS)
    rows = project(pack, report).rows
    plan = manifest(
        rows,
        questions=questions_of(pack),
        guidance=pack.sent_guidance(),
        documents=pack.document_terms(),
        scopes=pack.scopes() if scoped else None,
    )
    return {request.criterion: request for request in plan.requests}


async def _answered(
    requests: Sequence[ExtractionRequest], document: CourseDocument, files=None
) -> tuple[tuple[RowExtraction, ...], list[str]]:
    """Every request answered by a host that quotes nothing; and every prompt it was sent."""

    def reply(prompt: str) -> dict[str, object]:
        return recordings.chat_response(MODEL, json.dumps({"findings": []}))

    host = CountingHost(digest=None, reply=reply)
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        answered = await answer_requests(list(requests), document, client, MODEL, files=files)
    prompts = [
        json.loads(call.content)["messages"][1]["content"]
        for call in host.calls
        if call.url.path == "/api/chat"
    ]
    return answered, prompts


def _asked(prompts: Sequence[str]) -> set[str]:
    """Which items' marker sentences reached a prompt."""
    return {key for key, marker in MARKERS.items() if any(marker in p for p in prompts)} | (
        {"syllabus"} if any("SYLLABUS-BODY" in p for p in prompts) else set()
    )


# -- the scope, validated at load ------------------------------------------------------------------


def test_the_schema_refuses_an_unknown_kind() -> None:
    payload = yaml.safe_load((REPO / "rubrics/packs/uccs-oscqr-rsi.yaml").read_text())
    for criterion in payload["criteria"]:
        if criterion["code"] == "12":
            criterion["scope"] = {"kinds": ["syllabus", "forum"]}
    with pytest.raises(RubricPackError, match="scope"):
        loads(yaml.safe_dump(payload))


def test_the_schema_refuses_an_unknown_position_and_an_empty_scope() -> None:
    payload = yaml.safe_load((REPO / "rubrics/packs/uccs-oscqr-rsi.yaml").read_text())
    row = next(c for c in payload["criteria"] if c["code"] == "4")
    row["scope"] = {"positions": ["last_module"]}
    with pytest.raises(RubricPackError, match="scope"):
        loads(yaml.safe_dump(payload))
    row["scope"] = {}
    with pytest.raises(RubricPackError, match="scope"):
        loads(yaml.safe_dump(payload))


def test_the_scope_type_refuses_what_the_schema_refuses() -> None:
    with pytest.raises(ValueError, match="unknown scope kind 'forum'"):
        Scope(kinds=("forum",))
    with pytest.raises(ValueError, match="unknown scope position"):
        Scope(positions=("last_module",))
    with pytest.raises(ValueError, match="at least one"):
        Scope()
    with pytest.raises(ValueError, match="once"):
        Scope(kinds=("page", "page"))
    # Stated in one order everywhere, whatever order it was written in.
    assert Scope(kinds=("document", "syllabus")).kinds == ("syllabus", "document")


def test_the_schema_and_the_type_name_the_same_kinds_and_positions() -> None:
    from sightline.rubric.pack import schema

    scope = schema()["properties"]["criteria"]["items"]["properties"]["scope"]["properties"]
    assert tuple(scope["kinds"]["items"]["enum"]) == SCOPE_KINDS
    assert tuple(scope["positions"]["items"]["enum"]) == SCOPE_POSITIONS


def test_the_mapping_file_refuses_an_unknown_kind_by_name() -> None:
    text = (REPO / "rubrics/maps/uccs-oscqr-rsi.yaml").read_text()
    good = load_mapping_text(text)
    assert good.criteria["12"].scope == RSI_DRAFTS["12"]
    bad = text.replace(
        "scope: {kinds: [syllabus, announcement], positions: [first_module]}",
        "scope: {kinds: [syllabus, forum], positions: [first_module]}",
    )
    assert bad != text
    with pytest.raises(MappingError, match="unknown scope kind 'forum'"):
        load_mapping_text(bad)


# -- where the positions are ----------------------------------------------------------------------


def test_each_position_holds_what_the_module_docstring_says() -> None:
    document = scoped_course()
    placed = Placement(document).positions
    # The lowest position, although it is listed second; the sub-heading points at nothing.
    assert placed["first_module"] == {"page:meet", "discussion:701"}
    # Each module's first item that points at something, plus any item named as an overview.
    assert placed["module_overview"] == {"page:meet", "page:unit-2", "page:unit-2-overview"}
    # The front page; the syllabus only when it is the course's home view.
    assert placed["course_home"] == {"page:home"}
    on_syllabus = dataclasses.replace(
        document,
        course=CourseInfo(id=document.course.id, name="Synthetic", default_view="syllabus"),
    )
    assert Placement(on_syllabus).positions["course_home"] == {"page:home", "syllabus:4410"}


def test_a_course_with_no_modules_has_nothing_at_a_module_position() -> None:
    document = fx.course([fx.page("only", "<p>One page.</p>")])
    placed = Placement(document).positions
    assert placed["first_module"] == placed["module_overview"] == placed["course_home"] == set()


# -- a passage outside a row's scope is not asked -----------------------------------------------


async def test_a_passage_outside_the_rows_scope_is_not_asked() -> None:
    document = scoped_course()
    request = _requests(RSI, document)["12"]
    assert request.scope == RSI_DRAFTS["12"]
    (answered,), prompts = await _answered([request], document)
    # RSI 12: the syllabus, announcements and the first module, and nothing else.
    assert _asked(prompts) == {"syllabus", "announcement:601", "page:meet", "discussion:701"}
    result = answered.result
    assert result.passages == len(prompts) == 4
    assert result.scope == (("syllabus", 1), ("announcement", 1), ("first_module", 2))
    assert sum(count for _, count in result.scope) == result.examined


async def test_rsi_4_reads_the_course_home_and_each_modules_first_or_overview_item() -> None:
    document = scoped_course()
    (answered,), prompts = await _answered([_requests(RSI, document)["4"]], document)
    assert _asked(prompts) == {"page:home", "page:meet", "page:unit-2", "page:unit-2-overview"}
    assert answered.result.scope == (("course_home", 1), ("module_overview", 3))


async def test_a_word_syllabus_is_the_syllabus_and_a_file_outside_the_scope_is_not_listed() -> None:
    document = fx.course(
        [fx.page("week-1", "<p>WEEK-ONE read chapter one.</p>")],
        syllabus=fx.syllabus("<p>The syllabus is attached as a Word file.</p>"),
        files=[
            fx.course_file("5101", "ENGL 1000 Syllabus Spring.docx"),
            fx.course_file("5102", "Chapter 1 Rhetoric.docx"),
        ],
    )
    files = MappingFileSource(
        {
            "ENGL 1000 Syllabus Spring.docx": fx.docx_paragraphs(
                (("Office hours", "heading"), ("WORD-SYLLABUS Tuesdays at noon.", None))
            ),
            "Chapter 1 Rhetoric.docx": fx.docx_paragraphs((("RHETORIC-FILE persuasion.", None),)),
        }
    )
    request = _requests(RSI, document)["12"]
    (answered,), prompts = await _answered([request], document, files=files)
    assert any("WORD-SYLLABUS" in p for p in prompts)
    assert not any("RHETORIC-FILE" in p or "WEEK-ONE" in p for p in prompts)
    # Counted as a syllabus; the other file is out of scope, so it is not "not asked" either.
    assert answered.result.scope == (("syllabus", 2), ("announcement", 0), ("first_module", 0))
    assert answered.result.not_asked == ()


# -- every nothing-found statement names its scope ------------------------------------------------


def _row(pack_id: str, document: CourseDocument, code: str):
    report = run_detectors(document, only=CHECKS)
    return {row.code: row for row in project(shipped_pack(pack_id), report).rows}[code]


async def test_the_rows_statement_that_nothing_was_found_names_its_scope() -> None:
    document = scoped_course()
    (answered,), _ = await _answered([_requests(RSI, document)["12"]], document)
    rendered = render_row(_row(RSI, document, "12"), extraction=answered)
    (none,) = [s for s in rendered.sentences if s.shape == "B.quotes_none"]
    assert (
        "4 artifacts in this row's scope (1 syllabus, 1 announcement, 2 items in the first module)"
        in none.text
    )
    assert "this row's scope" in answered.result.statement()
    register = default_register()
    for sentence in rendered.sentences:
        assert sentence.lint(register) == [], sentence.text


async def test_a_scope_that_holds_nothing_names_it_and_is_never_worded_as_absent() -> None:
    # RSI 15 (Tier C) reads assignments, quizzes and discussions; this course has none.
    document = fx.course([fx.page("only", "<p>ONLY-PAGE activities are described here.</p>")])
    (answered,), prompts = await _answered([_requests(RSI, document)["15"]], document)
    assert prompts == []
    result = answered.result
    assert result.state is ResultState.NOT_EXAMINED
    assert result.scope == (("assignment", 0), ("quiz", 0), ("discussion", 0))
    assert "this row's scope" in (result.not_examined_because or "")
    rendered = render_row(_row(RSI, document, "15"), extraction=answered)
    (line,) = [s for s in rendered.sentences if s.role == "question"]
    assert line.shape == "C.question_nothing_in_scope"
    assert "0 assignments, 0 quizzes, 0 discussions" in line.text
    assert "outside it were not searched" in line.text
    assert "the course held nothing" not in line.text.lower()
    assert line.lint(default_register()) == []


async def test_a_checklist_question_with_no_quote_names_the_rows_scope() -> None:
    document = scoped_course()
    (answered,), _ = await _answered([_requests(RSI, document)["13"]], document)
    checks = render_checklist(shipped_pack(RSI).criterion("13"), report=None, extraction=answered)
    questions = [check for check in checks if check.kind == "question"]
    assert questions
    for check in questions:
        (sentence,) = check.sentences
        assert sentence.shape == "B.checklist_none_scoped"
        assert "this row's scope (1 discussion, 1 item in the first module)" in sentence.text


def test_every_variant_of_a_scoped_statement_names_the_scope() -> None:
    from sightline.voice.bank import default_bank

    shapes = default_bank().shapes
    for shape in (
        "B.quotes_nothing_in_scope",
        "C.question_nothing_in_scope",
        "B.checklist_none_scoped",
        "B.checklist_none_incomplete_scoped",
    ):
        assert len(shapes[shape]) >= 2
        for variant in shapes[shape]:
            assert "this row's scope" in variant and "{scope}" in variant


def test_the_result_round_trips_its_scope_and_an_unscoped_one_serializes_as_before() -> None:
    document = scoped_course()
    request = _requests(RSI, document)["12"]
    corpus = Corpus(document, RowExtractor(request))
    list(corpus.passages())
    result = ExtractorResult(
        extractor="ROW 12",
        title="t",
        tier=request.tier,
        state=ResultState.EXAMINED,
        examined=corpus.examined,
        passages=4,
        answered=4,
        scope=corpus.searched,
    )
    payload = json.loads(json.dumps(result.to_dict()))
    assert payload["scope"][0] == {"part": "syllabus", "examined": 1}
    assert ExtractorResult.from_dict(payload) == result
    assert "scope" not in dataclasses.replace(result, scope=()).to_dict()
    assert describe(result.scope) == "1 syllabus, 1 announcement and 2 items in the first module"


# -- an unscoped row behaves as today -----------------------------------------------------------


async def test_an_unscoped_row_asks_every_passage_and_a_scope_changes_no_prompt() -> None:
    document = scoped_course()
    scoped = _requests(RSI, document)["12"]
    unscoped = _requests(RSI, document, scoped=False)["12"]
    assert unscoped == dataclasses.replace(scoped, scope=None)
    assert "scope" not in unscoped.to_dict() and "scope" in scoped.to_dict()
    (before,), every = await _answered([unscoped], document)
    (after,), some = await _answered([scoped], document)
    # Unscoped: every body passage, as before item 100, and no scope on the result.
    bodies = list(
        Corpus(document, RowExtractor(dataclasses.replace(unscoped, documents=False))).passages()
    )
    assert len(every) == len(bodies) == before.result.passages
    assert before.result.scope == ()
    assert "scope" not in before.result.to_dict()
    # Scoped: a subset of the very same prompts, byte for byte.
    assert some and set(some) < set(every)
    for passage in bodies:
        assert prompt_for(
            RowExtractor(scoped), passage, ask=RowExtractor(scoped).ask
        ) == prompt_for(RowExtractor(unscoped), passage, ask=RowExtractor(unscoped).ask)


@pytest.fixture(scope="module")
def sample() -> CourseDocument:
    """The synthetic sample course. A fixture on purpose: the tests that take it run every check,
    as the batch does, and only a test that takes a fixture may (the detector integrity guard)."""
    return load_bundle(REPO / "examples" / "sample-course")


def test_a_row_without_a_scope_in_the_shipped_packs_has_none_on_its_request(
    sample: CourseDocument,
) -> None:
    document = sample
    requests = _requests(REFERENCE, document, every_check=True)
    unscoped = {code for code, request in requests.items() if request.scope is None}
    assert unscoped == {"COAL 4", "COAL 6", "COAL 7", "OREP 1", "OREP 2", "ENIN 11", "MOB 9"}


# -- the shipped drafts --------------------------------------------------------------------------


def test_the_rsi_rows_carry_the_scopes_the_entry_drafted() -> None:
    pack = shipped_pack(RSI)
    assert pack.scopes() == RSI_DRAFTS


def test_each_313_row_with_an_rsi_rows_text_carries_that_rows_scope() -> None:
    rsi, reference = shipped_pack(RSI), shipped_pack(REFERENCE)
    for code, twin in TWINS.items():
        assert reference.criterion(code).scope == rsi.criterion(twin).scope, code


def test_every_scoped_row_is_routed_by_the_shipped_packs() -> None:
    routed = routed_requests()
    for pack_id in (RSI, REFERENCE):
        for code in shipped_pack(pack_id).scopes():
            assert f"{pack_id}:{code}" in routed, code


def test_the_prompt_sets_ask_their_passages_whatever_a_rows_scope() -> None:
    # A set judges the prompt over its own fixed passages (item 89); a scope chooses passages.
    assert shipped_pack(RSI).scopes()
    assert all(request.scope is None for request in routed_requests().values())


# -- what it costs ---------------------------------------------------------------------------------


def test_the_sample_course_costs_fewer_calls_with_the_scopes(sample: CourseDocument) -> None:
    document = sample
    for pack_id, before, after in ((RSI, 165, 51), (REFERENCE, 690, 284)):
        unscoped = list(_requests(pack_id, document, scoped=False, every_check=True).values())
        scoped = list(_requests(pack_id, document, every_check=True).values())
        assert estimated_calls(document, unscoped) == before
        assert estimated_calls(document, scoped) == after
        # Each row is counted over its own scope, and never above the unscoped count.
        for a, b in zip(
            passages_by_row(document, scoped), passages_by_row(document, unscoped), strict=True
        ):
            assert a <= b
