"""A presence row stops once evidence is verified in five places (roadmap item 101).

Decided 2026-12-17 (operator): rows whose criterion asks whether something is **present** carry
``stop_after: 5`` in the pack map. The row pass asks its passages in a fixed likely-first order
(the syllabus, Word and PDF files, the first module, module overview items, then course order) and
stops once quotes are verified in five distinct places; per module where the row is per module
(RSI 4). The record says how many passages were not asked, and never that nothing else exists.
Rows that must check every item carry no stop.

Nothing reaches a model host: the host is a fake that counts the requests it is sent, over
synthetic courses built here and the synthetic sample course.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml

import detector_fixtures as fx
import ollama_recordings as recordings
from form_clients import FormClient as TestClient
from sightline.acquire.bundle import load_bundle
from sightline.app import create_app
from sightline.batch.pipeline import estimated_calls
from sightline.detect import run_detectors
from sightline.detect.base import Tier
from sightline.detect.sources import MappingFileSource
from sightline.extract.base import ExtractorResult, Stopped
from sightline.extract.runner import RowExtraction, answer_requests
from sightline.extract.scope import LIKELY_FIRST
from sightline.llm.client import OllamaClient
from sightline.model import CourseDocument
from sightline.promptset.core import routed_requests
from sightline.rubric.mapping import MappingError
from sightline.rubric.mapping import loads as load_mapping_text
from sightline.rubric.pack import RubricPackError, Stop, loads
from sightline.rubric.project import project
from sightline.rubric.routing import ExtractionRequest, manifest, questions_of
from sightline.rubric.shipped import shipped_pack
from sightline.rubric.states import Coverage
from sightline.voice import PhraseBankError, render_row
from sightline.voice.bank import parse_bank
from test_answer_store import MODEL, CountingHost
from test_review_screen import category, finished_course
from test_review_screen import payload as payload  # noqa: F401  (the module-scoped fixture)
from test_row_scope import CHECKS, REFERENCE, RSI, TWINS, scoped_course

REPO = Path(__file__).resolve().parents[1]
VOICE_DIR = REPO / "src" / "sightline" / "voice"

#: The stops roadmap item 101's entry drafted, as the entry lists them.
RSI_STOPS: dict[str, Stop] = {
    "1": Stop(places=5),
    "3": Stop(places=5),
    "4": Stop(places=5, per_module=True),
    "12": Stop(places=5),
    "14": Stop(places=5),
}
#: The sentence every quoting body carries: the marker names the item it is in.
QUOTED = re.compile(r"QUOTE-[\w-]+ [^.<]*\.")


FIVE = Stop(places=5)


def row(stop: Stop | None = FIVE, **changes: Any) -> ExtractionRequest:
    request = ExtractionRequest(
        criterion="RSI 12",
        section="RSI",
        text="The instructor introduces themselves.",
        tier=Tier.B,
        coverage=Coverage.NO_DETERMINISTIC_COVERAGE,
        reason="This criterion is answered by a passage of the course rather than by a count.",
        expects="Passages in the course that bear on this criterion.",
        stop=stop,
    )
    return dataclasses.replace(request, **changes)


def quoting(prompt: str, *, fabricate: Sequence[str] = ()) -> str:
    """Every marker sentence of the passage, quoted; a fabrication instead where its marker is
    named in ``fabricate``, so a quote that does not verify is seen not to count as a place."""
    body = prompt.split("---\n", 1)[1].split("\n---", 1)[0]
    findings = []
    for sentence in QUOTED.findall(body):
        if any(marker in sentence for marker in fabricate):
            sentence = "A sentence no passage contains."
        findings.append({"quote": sentence, "location": "here"})
    return json.dumps({"findings": findings})


async def ask(
    requests: Sequence[ExtractionRequest],
    document: CourseDocument,
    reply: Callable[[str], str] = quoting,
) -> tuple[tuple[RowExtraction, ...], list[str]]:
    """Every request answered by a fake host; and every prompt it was sent, in order."""
    host = CountingHost(digest=None)
    host.reply = lambda prompt: recordings.chat_response(MODEL, reply(prompt))
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        answered = await answer_requests(list(requests), document, client, MODEL)
    prompts = [
        json.loads(call.content)["messages"][1]["content"]
        for call in host.calls
        if call.url.path == "/api/chat"
    ]
    return answered, prompts


def markers(prompts: Sequence[str]) -> list[str]:
    """The marker of each prompt's item, in the order they were asked."""
    found = []
    for prompt in prompts:
        named = re.search(r"\b(QUOTE|[A-Z0-9]+)-[\w-]*", prompt.split("---\n", 1)[1])
        found.append(named.group(0) if named else "?")
    return found


def shipped_requests(
    pack_id: str, document: CourseDocument, *, stops: bool = True, every_check: bool = False
) -> list[ExtractionRequest]:
    """The requests the batch's projection stage builds, with the shipped scopes and stops.

    ``every_check`` runs the whole registry, as the batch does: only the sample-course tests do,
    as item 100's do.
    """
    pack = shipped_pack(pack_id)
    report = run_detectors(document, only=None if every_check else CHECKS)
    plan = manifest(
        project(pack, report).rows,
        questions=questions_of(pack),
        guidance=pack.sent_guidance(),
        documents=pack.document_terms(),
        scopes=pack.scopes(),
        stops=pack.stops() if stops else None,
    )
    return list(plan.requests)


def first_module_course(pages: int = 8) -> CourseDocument:
    """A syllabus and ``pages`` pages, all in the first module, each with a sentence to quote."""
    items = [
        fx.page(f"p{n}", f"<p>QUOTE-p{n} my office hours are on day {n}.</p>", title=f"Page {n}")
        for n in range(1, pages + 1)
    ]
    module = fx.module(
        "11",
        "Start here",
        *(
            fx.module_item(f"11{n:02}", page.title, module_id="11", position=n, target_id=page.id)
            for n, page in enumerate(items, start=1)
        ),
        position=1,
    )
    return fx.course(
        items,
        syllabus=fx.syllabus("<p>QUOTE-syllabus I am your instructor.</p>"),
        modules=[module],
    )


def per_module_course() -> CourseDocument:
    """Module A holds seven quoting pages, module B three, and one quoting page is in no module."""
    pages_a = [fx.page(f"a{n}", f"<p>QUOTE-a{n} module A overview.</p>") for n in range(1, 8)]
    pages_b = [fx.page(f"b{n}", f"<p>QUOTE-b{n} module B overview.</p>") for n in range(1, 4)]
    loose = fx.page("loose", "<p>QUOTE-loose a page in no module.</p>")

    def module(canvas_id: str, title: str, pages: Sequence[Any], position: int) -> Any:
        return fx.module(
            canvas_id,
            title,
            *(
                fx.module_item(
                    f"{canvas_id}{n:02}",
                    page.title,
                    module_id=canvas_id,
                    position=n,
                    target_id=page.id,
                )
                for n, page in enumerate(pages, start=1)
            ),
            position=position,
        )

    return fx.course(
        [*pages_a, *pages_b, loose],
        modules=[module("21", "Module A", pages_a, 1), module("22", "Module B", pages_b, 2)],
    )


# -- the stop, at the fifth place ---------------------------------------------------------------


async def test_a_fake_model_stops_at_the_fifth_place() -> None:
    document = first_module_course(pages=8)
    (answered,), prompts = await ask([row()], document)
    result = answered.result
    # The syllabus first, then the first module's pages in course order, and five places in all.
    assert markers(prompts) == ["QUOTE-syllabus", "QUOTE-p1", "QUOTE-p2", "QUOTE-p3", "QUOTE-p4"]
    assert result.made == len(prompts) == 5 == result.passages
    assert len({item.location.artifact_id for item in result.evidence}) == 5
    assert result.stopped == Stopped(places=5, not_asked=4)
    # Counted as asked: what was examined is what was read, never the four not asked.
    assert result.examined == 5
    assert result.complete


async def test_a_quote_that_does_not_verify_is_not_a_place() -> None:
    document = first_module_course(pages=8)
    (answered,), prompts = await ask(
        [row()], document, lambda prompt: quoting(prompt, fabricate=("QUOTE-p2",))
    )
    # p2's answer is discarded, so the fifth place is p5, the sixth passage asked.
    assert markers(prompts)[-1] == "QUOTE-p5" and len(prompts) == 6
    assert answered.result.stopped == Stopped(places=5, not_asked=3)
    assert len(answered.result.discarded) == 1


async def test_a_row_that_reaches_its_stop_on_its_last_passage_says_nothing_of_stopping() -> None:
    document = first_module_course(pages=4)
    (answered,), prompts = await ask([row()], document)
    assert len(prompts) == 5 and answered.result.stopped is None
    assert "stopped" not in answered.result.to_dict()
    assert "not asked" not in answered.result.statement()


async def test_a_row_with_fewer_places_than_its_stop_asks_everything() -> None:
    document = first_module_course(pages=8)
    (answered,), prompts = await ask([row(stop=Stop(places=50))], document)
    assert len(prompts) == 9 and answered.result.stopped is None


# -- the likely-first order ---------------------------------------------------------------------


async def test_a_row_with_a_stop_asks_in_the_likely_first_order() -> None:
    assert LIKELY_FIRST == ("syllabus", "document", "first_module", "module_overview")
    document = scoped_course()

    def nothing(prompt: str) -> str:
        return json.dumps({"findings": []})

    (stopping,), ordered = await ask([row()], document, nothing)
    (plain,), course_order = await ask([row(stop=None)], document, nothing)
    # The same passages, the same prompts, asked in another order; nothing quoted, so no stop.
    assert sorted(ordered) == sorted(course_order)
    assert stopping.result.stopped is None and stopping.result.passages == plain.result.passages
    asked = markers(ordered)
    # The syllabus; the first module (lowest position: Meet, Introductions); the module overview
    # items (Unit 2 readings, its overview); then the rest in course order.
    assert asked[:5] == [
        "SYLLABUS-BODY",
        "MEET-PAGE",
        "INTRO-DISCUSSION",
        "UNIT2-PAGE",
        "UNIT2-OVERVIEW",
    ]
    rest = [marker for marker in markers(course_order) if marker not in asked[:5]]
    assert asked[5:] == rest


async def test_a_word_file_is_asked_after_the_syllabus_and_before_the_first_module() -> None:
    document = dataclasses.replace(
        first_module_course(pages=2), files=(fx.course_file("31", "Handout.docx"),)
    )
    files = MappingFileSource(
        {"Handout.docx": fx.docx_paragraphs([("QUOTE-handout reach me by email.", None)])}
    )
    host = CountingHost(digest=None)
    host.reply = lambda prompt: recordings.chat_response(MODEL, quoting(prompt))
    request = row(documents=True)
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        await answer_requests([request], document, client, MODEL, files=files)
    prompts = [
        json.loads(call.content)["messages"][1]["content"]
        for call in host.calls
        if call.url.path == "/api/chat"
    ]
    assert markers(prompts) == ["QUOTE-syllabus", "QUOTE-handout", "QUOTE-p1", "QUOTE-p2"]


# -- per module ---------------------------------------------------------------------------------


async def test_a_per_module_row_stops_in_each_module_on_its_own() -> None:
    document = per_module_course()
    (answered,), prompts = await ask([row(stop=Stop(places=5, per_module=True))], document)
    asked = set(markers(prompts))
    # Module A stops after five of its seven; module B asks all three; the page in no module is
    # always asked.
    assert asked == {f"QUOTE-a{n}" for n in range(1, 6)} | {f"QUOTE-b{n}" for n in range(1, 4)} | {
        "QUOTE-loose"
    }
    assert answered.result.stopped == Stopped(places=5, not_asked=2, per_module=True, modules=1)
    assert "stopped in 1 module(s) after evidence in 5 places in each" in (
        answered.result.statement()
    )
    # The same course with one stop for the whole row asks five passages in all.
    (whole,), five = await ask([row()], document)
    assert len(five) == 5 and whole.result.stopped == Stopped(places=5, not_asked=6)


# -- the not-asked count: the record, the review file, the sentence and the screen ----------------


async def test_the_review_file_records_the_passages_not_asked_and_round_trips() -> None:
    (answered,), _ = await ask([row()], first_module_course(pages=8))
    payload = json.loads(json.dumps(answered.to_dict()))
    assert payload["result"]["stopped"] == {"places": 5, "not_asked": 4}
    assert payload["result"]["statement"].endswith(
        "stopped after evidence in 5 places; 4 passage(s) not asked."
    )
    assert RowExtraction.from_dict(payload) == answered
    per = Stopped(places=5, not_asked=2, per_module=True, modules=1)
    assert per.to_dict() == {"places": 5, "not_asked": 2, "per": "module", "modules": 1}
    assert Stopped.from_dict(per.to_dict()) == per


async def test_a_row_without_a_stop_asks_everything_in_course_order_and_keeps_its_bytes() -> None:
    document = first_module_course(pages=8)
    (answered,), prompts = await ask([row(stop=None)], document)
    assert len(prompts) == 9 == answered.result.passages
    assert answered.result.stopped is None
    assert "stopped" not in answered.result.to_dict()
    assert "stop_after" not in row(stop=None).to_dict()
    assert ExtractionRequest.from_dict(row().to_dict()) == row()
    per = row(stop=Stop(places=5, per_module=True))
    assert per.to_dict()["stop_after"] == {"places": 5, "per": "module"}
    assert ExtractionRequest.from_dict(per.to_dict()) == per


def _a_routed_row(code: str = "1") -> Any:
    rows = project(shipped_pack(RSI), run_detectors(first_module_course(), only=())).rows
    return next(item for item in rows if item.code == code)


@pytest.mark.parametrize(
    ("stopped", "expected"),
    [
        (Stopped(places=5, not_asked=40), ("5 places", "40 passages")),
        (Stopped(places=5, not_asked=3, per_module=True, modules=2), ("5 places", "2 modules")),
    ],
)
async def test_the_row_says_it_stopped_and_counts_what_it_did_not_ask(
    stopped: Stopped, expected: tuple[str, ...]
) -> None:
    (answered,), _ = await ask([row()], first_module_course(pages=8))
    pack_row = _a_routed_row()
    extraction = dataclasses.replace(
        answered,
        criterion=pack_row.code,
        result=dataclasses.replace(answered.result, extractor="ROW 1", stopped=stopped),
    )
    rendered = render_row(pack_row, extraction=extraction)
    shape = "B.quotes_stopped_per_module" if stopped.per_module else "B.quotes_stopped"
    (sentence,) = [s for s in rendered.sentences if s.shape == shape]
    assert "not asked" in sentence.text
    for words in expected:
        assert words in sentence.text
    assert sentence.role == "evidence" and sentence.register == "B"
    assert not sentence.lint()
    # A row that did not stop says nothing about stopping.
    plain = dataclasses.replace(
        extraction, result=dataclasses.replace(extraction.result, stopped=None)
    )
    assert not [
        s for s in render_row(pack_row, extraction=plain).sentences if "not asked" in s.text
    ]


def test_every_variant_of_the_stopped_sentence_counts_what_was_not_asked() -> None:
    shipped = yaml.safe_load((VOICE_DIR / "phrases.yaml").read_text(encoding="utf-8"))
    for shape in ("quotes_stopped", "quotes_stopped_per_module"):
        assert len(shipped["B"][shape]) >= 2
        for variant in shipped["B"][shape]:
            assert "not asked" in variant and "{not_asked}" in variant and "{places}" in variant
            # Never a claim about what the rest holds.
            assert "nothing else" not in variant and "no other" not in variant
    planted = copy.deepcopy(shipped)
    planted["B"]["quotes_stopped"][
        0
    ] = "The search stopped after evidence in {places}; {not_asked}."
    with pytest.raises(PhraseBankError):
        parse_bank(planted)
    planted = copy.deepcopy(shipped)
    planted["B"]["quotes_stopped"][
        0
    ] = "The search found nothing else after {places}; {not_asked} not asked."
    with pytest.raises(PhraseBankError):
        parse_bank(planted)


def _with_stopped(review: Mapping[str, Any], code: str) -> dict[str, Any]:
    changed = copy.deepcopy(dict(review))
    for entry in changed["extraction"]["rows"]:
        if entry["criterion"] == code:
            entry["result"]["stopped"] = {"places": 5, "not_asked": 37}
            return changed
    raise AssertionError(f"{code} has no extraction in the sample review")


def test_the_review_screen_shows_the_passages_not_asked(
    paths, settings, payload
) -> None:  # noqa: F811
    review = _with_stopped(payload, "GSOV 4")
    course = finished_course(paths, review)
    with TestClient(create_app(settings)) as client:
        html = category(client, course, "GSOV")
    assert "37 passages not asked" in html
    assert "5 places" in html and "stopped" in html


# -- the map ------------------------------------------------------------------------------------


def test_a_map_refuses_a_stop_that_is_not_a_whole_number_of_places() -> None:
    base = (REPO / "rubrics" / "maps" / "uccs-oscqr-rsi.yaml").read_text(encoding="utf-8")
    load_mapping_text(base)  # the control
    for bad in ("0", "five", "2.5", "true", "{places: 5, per: section}", "{per: module}"):
        text = base.replace("    stop_after: 5\n", f"    stop_after: {bad}\n", 1)
        assert text != base
        with pytest.raises(MappingError, match="stop_after"):
            load_mapping_text(text)


def test_the_pack_schema_refuses_what_the_type_refuses() -> None:
    text = (REPO / "rubrics" / "packs" / f"{RSI}.yaml").read_text(encoding="utf-8")
    loads(text)  # the control
    for bad in ("  stop_after: 0\n", "  stop_after:\n    places: 5\n    per: section\n"):
        planted = text.replace("  stop_after: 5\n", bad, 1)
        assert planted != text
        with pytest.raises(RubricPackError):
            loads(planted)
    for bad in (0, -1, True, "5"):
        with pytest.raises(ValueError):
            Stop(places=bad)  # type: ignore[arg-type]


# -- the shipped drafts -------------------------------------------------------------------------


def test_the_rsi_rows_carry_the_stops_the_entry_drafted() -> None:
    stops = shipped_pack(RSI).stops()
    assert stops == RSI_STOPS
    # The rows that must check every item carry none.
    assert not {"2", "11", "17", "18"} & set(stops)


def test_each_313_row_with_a_stopping_rsi_rows_text_carries_that_rows_stop() -> None:
    rsi, reference = shipped_pack(RSI), shipped_pack(REFERENCE)
    twins = {code: twin for code, twin in TWINS.items() if twin in RSI_STOPS}
    assert reference.stops() == {code: RSI_STOPS[twin] for code, twin in twins.items()}
    for code, twin in twins.items():
        assert reference.criterion(code).stop == rsi.criterion(twin).stop, code


def test_the_batchs_requests_carry_each_rows_stop() -> None:
    requests = {r.criterion: r for r in shipped_requests(RSI, first_module_course())}
    assert {code: r.stop for code, r in requests.items() if r.stop is not None} == RSI_STOPS
    unstopped = shipped_requests(RSI, first_module_course(), stops=False)
    assert all(request.stop is None for request in unstopped)


def test_every_stopping_row_is_routed_and_the_prompt_sets_carry_no_stop() -> None:
    routed = routed_requests()
    for pack_id in (RSI, REFERENCE):
        for code in shipped_pack(pack_id).stops():
            assert f"{pack_id}:{code}" in routed, code
    # A set judges the prompt over its own fixed passages (item 89); a stop chooses passages.
    assert all(request.stop is None for request in routed.values())


# -- what it costs ------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def sample() -> CourseDocument:
    """The synthetic sample course. A fixture on purpose: the tests that take it run every check,
    as the batch does, and only a test that takes a fixture may (the detector integrity guard)."""
    return load_bundle(REPO / "examples" / "sample-course")


#: Calls on the sample course with the shipped scopes, per pack: before the stops (every passage of
#: every row's scope), and after them with a host that quotes every passage it is asked (the most a
#: stop can save) and with one that quotes nothing (no stop is ever reached). The sample's scopes
#: are small: only RSI 12 and ENIN 1 (the syllabus, two announcements and the first module, six
#: items) hold more than five items, so the stop can save one call on each.
SAMPLE_CALLS = {
    RSI: {"before": 51, "after_quoting_every_passage": 50, "after_quoting_nothing": 51},
    REFERENCE: {"before": 284, "after_quoting_every_passage": 283, "after_quoting_nothing": 284},
}


def _first_sentence(prompt: str) -> str:
    body = prompt.split("---\n", 1)[1].split("\n---", 1)[0]
    lines = [line.strip() for line in body.splitlines() if len(line.strip()) > 20]
    found: list[dict[str, Any]] = [{"quote": lines[0], "location": "here"}] if lines else []
    if "These narrower questions" in prompt:
        # A row with a checklist (item 86) requires the key; no check is claimed here.
        for finding in found:
            finding["checks"] = []
    return json.dumps({"findings": found})


def _nothing(prompt: str) -> str:
    return json.dumps({"findings": []})


@pytest.mark.parametrize("pack_id", [RSI, REFERENCE])
async def test_calls_before_and_after_on_the_sample_course(
    sample: CourseDocument, pack_id: str
) -> None:
    document = sample
    before = shipped_requests(pack_id, document, stops=False, every_check=True)
    after = shipped_requests(pack_id, document, every_check=True)
    # The estimate counts what a row may ask; a stop lowers what it does ask, never the estimate.
    assert estimated_calls(document, before) == estimated_calls(document, after)

    def calls(answered: Sequence[RowExtraction]) -> int:
        return sum(item.result.made for item in answered)

    unstopped, _ = await ask(before, document, _first_sentence)
    quoting_all, _ = await ask(after, document, _first_sentence)
    quoting_none, _ = await ask(after, document, _nothing)
    measured = {
        "before": calls(unstopped),
        "after_quoting_every_passage": calls(quoting_all),
        "after_quoting_nothing": calls(quoting_none),
    }
    assert measured == SAMPLE_CALLS[pack_id]
    assert measured["before"] == estimated_calls(document, before)
    stops = shipped_pack(pack_id).stops()
    # Only a row with a stop asks fewer; every other row asks what it asked before.
    for a, b in zip(unstopped, quoting_all, strict=True):
        assert a.criterion == b.criterion
        if b.result.stopped is None:
            assert a.result.made == b.result.made, a.criterion
        else:
            assert a.criterion in stops and a.result.made > b.result.made, a.criterion
            # What was asked and what was not add up to what the row had.
            assert b.result.passages + b.result.stopped.not_asked == a.result.passages


def test_a_result_written_before_item_101_loads_as_not_stopped() -> None:
    sample = json.loads((REPO / "examples" / "sample-report" / "review.json").read_text())
    for entry in sample["extraction"]["rows"]:
        assert ExtractorResult.from_dict(entry["result"]).stopped is None
