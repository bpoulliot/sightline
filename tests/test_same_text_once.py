"""Item 81: a routed row asks about a passage's text once, however many places hold it.

What the item asks for, and where each is held here:

- one passage text planted under three titles in three modules is one request per routed row, asked
  under the header of the first place in course order, and gives three verified locations, each
  place its own;
- every reusing place's call record names the first place, and carries no latency and no tokens;
- a passage differing by one character is asked separately;
- nothing is dropped: the evidence is what asking every passage gives, place for place;
- a passage whose first copy could not be read is asked itself;
- the router's runs (item 11) still make their own requests;
- the row's statement counts it in the phrase bank's words, and the bank refuses a variant that
  does not say *asked once*.

Nothing reaches a model host: the host is a fake that counts the requests it is sent, over a
synthetic course.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml

import detector_fixtures as fx
import ollama_recordings as recordings
from sightline.batch.steps import CourseStep, ExtractSteps
from sightline.detect.base import Tier
from sightline.extract.base import AnswerFrom, CallRecord, ExtractorResult
from sightline.extract.router import route_request
from sightline.extract.runner import (
    RowExtraction,
    RowExtractor,
    answer_request,
    answer_requests,
    run_extractor,
    thinking_for,
)
from sightline.llm.client import OllamaClient
from sightline.model import CourseDocument
from sightline.rubric.routing import ExtractionRequest
from sightline.rubric.states import Coverage
from sightline.voice import PhraseBankError, render_row
from sightline.voice.bank import parse_bank
from test_answer_store import MODEL, CountingHost, Recorder

VOICE_DIR = Path(__file__).resolve().parents[1] / "src" / "sightline" / "voice"

CONTACT = "Email me or use Teams chat; I reply within one school day."
#: The same block with one character changed (the full stop dropped).
NEAR = CONTACT[:-1]
LATE = "Late work loses 10% per day, to a maximum of three days."
SENTENCES = (CONTACT, LATE)


def _in_module(page: Any, *path: str) -> Any:
    return dataclasses.replace(page, module_path=tuple(path))


def course(*, near: bool = False) -> CourseDocument:
    """One contact block under three titles in three modules, a syllabus, and a week-four page."""
    body = f"<h2>Contact</h2><p>{CONTACT}</p>"
    pages = [
        _in_module(fx.page("welcome", body, title="Welcome"), "Module 1"),
        _in_module(fx.page("getting-help", body, title="Getting help"), "Module 2"),
        _in_module(fx.page("reach-me", body, title="How to reach me"), "Module 3"),
        _in_module(
            fx.page(
                "week-4",
                f"<h2>Contact</h2><p>{NEAR if near else 'Week four has no meeting.'}</p>",
                title="Week 4",
            ),
            "Module 4",
        ),
    ]
    return fx.course(pages, syllabus=fx.syllabus(f"<h2>Policies</h2><p>{LATE}</p>"))


def row(criterion: str = "RSI 12", tier: Tier = Tier.B) -> ExtractionRequest:
    return ExtractionRequest(
        criterion=criterion,
        section=criterion.split()[0],
        text="The instructor states how to reach them.",
        tier=tier,
        coverage=Coverage.NO_DETERMINISTIC_COVERAGE,
        reason="This criterion is answered by a passage of the course rather than by a count.",
        expects="Passages in the course that bear on this criterion.",
    )


def quoting(prompt: str) -> str:
    """Every known sentence the passage holds (longest first, so the near copy is not matched as
    the contact line), plus a fabrication, so discards are compared too."""
    body = prompt.split("---\n", 1)[1].split("\n---", 1)[0]
    quotes = []
    if CONTACT in body:
        quotes.append({"quote": CONTACT, "location": "contact"})
    elif NEAR in body:
        quotes.append({"quote": NEAR, "location": "contact"})
    if LATE in body:
        quotes.append({"quote": LATE, "location": "policies"})
    quotes.append({"quote": "A sentence no passage contains.", "location": "nowhere"})
    return json.dumps({"findings": quotes})


def host() -> CountingHost:
    counting = CountingHost(digest=None)
    counting.reply = lambda prompt: recordings.chat_response(MODEL, quoting(prompt))
    return counting


def prompts(counting: CountingHost) -> list[str]:
    return [
        "\n".join(str(message.get("content", "")) for message in payload["messages"])
        for payload in counting.chat_payloads()
    ]


async def extract(
    counting: CountingHost, requests: Sequence[ExtractionRequest], document: CourseDocument
) -> tuple[RowExtraction, ...]:
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=counting.transport()) as client:
        return await answer_requests(requests, document, client, MODEL)


def contact_places(result: ExtractorResult) -> list[str]:
    return [item.location.artifact_id for item in result.evidence if item.quote == CONTACT]


# -- one request per routed row, three verified places ------------------------------------------


async def test_one_text_in_three_places_is_one_request_per_row() -> None:
    document = course()
    counting = host()
    answered = await extract(counting, [row("RSI 12"), row("RSI 13")], document)

    # Five passages a row (syllabus, four pages); the contact text is three of them.
    for each in answered:
        assert each.result.passages == 5 and each.result.answered == 5
        assert each.result.made == 3 and each.result.shared == 2
    assert counting.chats == 2 * 3, "the same text was asked more than once in a row"

    # Asked under the first place's header in course order (the syllabus comes first, then pages).
    contact_prompts = [prompt for prompt in prompts(counting) if CONTACT in prompt]
    assert len(contact_prompts) == 2
    assert all("Document: Welcome — a course page, in Module 1" in p for p in contact_prompts)
    assert not any("Getting help" in p or "How to reach me" in p for p in prompts(counting))

    # Three verified locations, each place its own, each with its own link.
    pages = [artifact.id for artifact in document.pages[:3]]
    for each in answered:
        assert contact_places(each.result) == pages
        links = {
            item.location.deep_link(fx.BASE_URL)
            for item in each.result.evidence
            if item.quote == CONTACT
        }
        assert len(links) == 3


async def test_each_reusing_record_names_the_first_place_and_costs_nothing() -> None:
    document = course()
    (answered,) = await extract(host(), [row()], document)
    welcome = document.pages[0]
    shared = [call for call in answered.result.calls if call.answer_from is not None]
    assert [call.artifact_id for call in shared] == [a.id for a in document.pages[1:3]]
    for call in shared:
        assert call.answer_from == AnswerFrom(passage="Welcome", artifact_id=welcome.id)
        assert call.ok and not call.reused
        assert call.latency_ms is None
        assert call.prompt_tokens is None and call.completion_tokens is None
        assert (call.returned, call.accepted, call.discarded) == (2, 1, 1)
        assert call.to_dict()["answer_from"] == {"passage": "Welcome", "artifact_id": welcome.id}
        assert CallRecord.from_dict(call.to_dict()) == call
    asked = [call for call in answered.result.calls if call.answer_from is None]
    assert len(asked) == 3 and all(call.latency_ms is not None for call in asked)
    # An asked record serializes as it did before item 81: no answer_from key at all.
    assert all("answer_from" not in call.to_dict() for call in asked)


async def test_a_passage_differing_by_one_character_is_asked_separately() -> None:
    document = course(near=True)
    counting = host()
    (answered,) = await extract(counting, [row()], document)
    assert counting.chats == 3  # syllabus, the contact text, and its near copy
    assert any("Document: Week 4" in prompt for prompt in prompts(counting))
    near = [item for item in answered.result.evidence if item.quote == NEAR]
    assert [item.location.artifact_id for item in near] == [document.pages[3].id]
    week4 = [c for c in answered.result.calls if c.artifact_id == document.pages[3].id]
    assert len(week4) == 1 and week4[0].answer_from is None


async def test_nothing_is_dropped_against_asking_every_passage() -> None:
    """Evidence, discards and summary are what asking every passage gives, place for place."""
    document = course()
    request = row()
    once_host, every_host = host(), host()
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=once_host.transport()) as c:
        once = (await answer_request(request, document, c, MODEL)).result
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=every_host.transport()) as c:
        card = await c.card(MODEL)
        extractor = RowExtractor(request)
        every = await run_extractor(
            extractor, document, c, card, thinking=thinking_for(card), ask=extractor.ask
        )
    assert (once_host.chats, every_host.chats) == (3, 5)
    assert [e.to_dict() for e in once.evidence] == [e.to_dict() for e in every.evidence]
    assert [d.to_dict() for d in once.discarded] == [d.to_dict() for d in every.discarded]
    assert (once.examined, once.passages, once.answered) == (
        every.examined,
        every.passages,
        every.answered,
    )
    assert len(contact_places(once)) == 3


async def test_a_text_whose_first_copy_could_not_be_read_is_asked_again() -> None:
    document = course()
    counting = host()
    seen: list[str] = []

    def reply(prompt: str) -> Any:
        seen.append(prompt)
        if "Document: Welcome" in prompt:
            return recordings.chat_response(MODEL, "not json")
        return recordings.chat_response(MODEL, quoting(prompt))

    counting.reply = reply
    (answered,) = await extract(counting, [row()], document)
    # Welcome failed; Getting help was asked itself; How to reach me took its answer.
    assert counting.chats == 4
    assert any("Document: Getting help" in prompt for prompt in seen)
    assert len(answered.result.failures) == 1
    (shared,) = [c for c in answered.result.calls if c.answer_from is not None]
    assert shared.answer_from == AnswerFrom(
        passage="Getting help", artifact_id=document.pages[1].id
    )
    assert contact_places(answered.result) == [a.id for a in document.pages[1:3]]


# -- the router's runs make their own requests ---------------------------------------------------


async def test_the_routers_runs_make_their_own_requests() -> None:
    document = course()
    counting = host()
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=counting.transport()) as client:
        comparison = await route_request(row(), document, client, MODEL, runs=3)
    assert counting.chats == 3 * 5, "a router run reused an answer for the same text"
    assert not any(call.answer_from for run in comparison.runs for call in run.calls)


# -- the row's statement, in the bank's words ----------------------------------------------------


@pytest.mark.parametrize("tier", [Tier.B, Tier.C])
async def test_the_rows_statement_counts_it_in_the_banks_words(tier: Tier) -> None:
    document = course()
    (answered,) = await extract(host(), [row(tier=tier)], document)
    assert "asked once for 3 passage(s) with the same text" in answered.result.statement()

    pack_row = _a_routed_row(tier)
    extraction = RowExtraction(
        criterion=pack_row.code,
        section=pack_row.section,
        tier=tier,
        reason="r",
        result=dataclasses.replace(answered.result, extractor=f"ROW {pack_row.code}"),
    )
    rendered = render_row(pack_row, extraction=extraction)
    (sentence,) = [s for s in rendered.sentences if s.shape == "B.quotes_shared"]
    assert "asked once" in sentence.text.lower()
    assert "2 of 3 passages" in sentence.text or (
        "3 passages" in sentence.text and "2 of them" in sentence.text
    )
    assert sentence.role == "evidence" and sentence.register == "B"
    assert not sentence.lint()
    # A row with nothing shared says nothing about it.
    plain = dataclasses.replace(
        extraction,
        result=dataclasses.replace(
            extraction.result,
            calls=tuple(dataclasses.replace(c, answer_from=None) for c in extraction.result.calls),
        ),
    )
    assert not [s for s in render_row(pack_row, extraction=plain).sentences if "once" in s.text]


def test_the_bank_refuses_a_shared_variant_that_does_not_say_asked_once() -> None:
    shipped = yaml.safe_load((VOICE_DIR / "phrases.yaml").read_text(encoding="utf-8"))
    parse_bank(shipped)  # the control
    planted = yaml.safe_load((VOICE_DIR / "phrases.yaml").read_text(encoding="utf-8"))
    planted["B"]["quotes_shared"][
        0
    ] = "{reusing} of {holding} took the answer given at the first place with that text."
    with pytest.raises(PhraseBankError) as caught:
        parse_bank(planted)
    assert any("required" in problem for problem in caught.value.problems)


def test_the_step_counts_shared_passages_apart() -> None:
    recorder = Recorder()
    steps = ExtractSteps(recorder, model=MODEL, rows=1, passages=5)
    steps.row_started(1)
    steps.call_made(2_000.0)
    steps.call_shared()
    steps.call_shared()
    payload = recorder.steps[-1]
    assert (payload["calls"], payload["shared"], payload["timed_calls"]) == (1, 2, 1)
    step = CourseStep.read(payload, running=True)
    assert step is not None
    assert "3 of about 5 model call(s) answered: 1 made, 2 not asked again" in step.text()
    estimate = step.estimate()
    assert estimate is not None and estimate.calls_left == 2


def _a_routed_row(tier: Tier) -> Any:
    """A row of the sample projection at ``tier`` that needs located evidence."""
    from voice_fixtures import sample_document, sample_projection

    projection, _ = sample_projection(
        sample_document(Path(__file__).resolve().parents[1]), "uccs-oscqr-3-1-3"
    )
    for candidate in projection.rows:
        if candidate.tier is tier and candidate.needs_extraction:
            return candidate
    raise AssertionError(f"no routed tier {tier.value} row in the sample projection")
