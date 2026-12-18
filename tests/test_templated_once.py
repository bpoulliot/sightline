"""Item 102: templated pages that differ only in numbers and titles are asked once per routed row.

What the item asks for, and where each is held here:

- two pages built from one template, differing only in a module number and their titles, are one
  request per routed row, and a quote without the number is located in both;
- a quote holding the number verifies only where it is: it is never carried to the other page, and
  that page is asked on its own and keeps its own quote;
- a place whose quote fails verification is asked on its own: its record names no first place;
- the record's ``answer_from`` names the first place and says ``template``;
- nothing is dropped: the evidence is what asking every passage gives, place for place;
- calls on the sample course, which has no templated pages: none saved, nothing changed;
- exact-text sharing (item 81) is unchanged, and checked first;
- the row's statement counts it in the phrase bank's words, which say *numbers and titles aside*.

Nothing reaches a model host: the host is a fake that counts the requests it is sent, over a
synthetic course.
"""

from __future__ import annotations

import dataclasses
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml

import detector_fixtures as fx
import ollama_recordings as recordings
from sightline.detect import run_detectors
from sightline.detect.base import Tier
from sightline.extract import runner
from sightline.extract.base import AnswerFrom, CallRecord, ExtractorResult
from sightline.extract.groups import template_key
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
from sightline.rubric import project, shipped_packs
from sightline.rubric.routing import ExtractionRequest, manifest
from sightline.rubric.states import Coverage
from sightline.voice import PhraseBankError, render_row
from sightline.voice.bank import parse_bank
from test_answer_store import MODEL, CountingHost

VOICE_DIR = Path(__file__).resolve().parents[1] / "src" / "sightline" / "voice"
ROOT = Path(__file__).resolve().parents[1]

FORUM = "Post questions about this module in the course forum."
LATE = "Late work loses 10% per day, to a maximum of three days."


def runs_for(n: int) -> str:
    """The template's one numbered sentence."""
    return f"Module {n} runs for two weeks and ends with a short quiz."


def overview(n: int, topic: str) -> Any:
    """Module ``n``'s overview page, from one template: its number and its title differ."""
    title = f"Module {n} Overview: {topic}"
    body = f"<h2>{title}</h2><p>{runs_for(n)}</p><p>{FORUM}</p>"
    page = fx.page(f"module-{n}-overview", body, title=title)
    return dataclasses.replace(page, module_path=(f"Module {n}",))


def course(*, extra: Sequence[Any] = ()) -> CourseDocument:
    """A syllabus and two overview pages from one template, for modules 1 and 2."""
    pages = [overview(1, "Cells"), overview(2, "Energy"), *extra]
    return fx.course(pages, syllabus=fx.syllabus(f"<h2>Policies</h2><p>{LATE}</p>"))


def row(criterion: str = "RSI 4", tier: Tier = Tier.B) -> ExtractionRequest:
    return ExtractionRequest(
        criterion=criterion,
        section=criterion.split()[0],
        text="Each module begins with an overview.",
        tier=tier,
        coverage=Coverage.NO_DETERMINISTIC_COVERAGE,
        reason="This criterion is answered by a passage of the course rather than by a count.",
        expects="Passages in the course that bear on this criterion.",
    )


def body_of(prompt: str) -> str:
    return prompt.split("---\n", 1)[1].split("\n---", 1)[0]


def quoting(*sentences: str) -> Callable[[str], str]:
    """A model quoting every one of ``sentences`` its passage holds, plus a fabrication."""

    def answer(prompt: str) -> str:
        body = body_of(prompt)
        quotes = [{"quote": s, "location": "body"} for s in sentences if s in body]
        quotes.append({"quote": "A sentence no passage contains.", "location": "nowhere"})
        return json.dumps({"findings": quotes})

    return answer


def host(answer: Callable[[str], str]) -> CountingHost:
    counting = CountingHost(digest=None)
    counting.reply = lambda prompt: recordings.chat_response(MODEL, answer(prompt))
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


def places(result: ExtractorResult, quote: str) -> list[str]:
    return [item.location.artifact_id for item in result.evidence if item.quote == quote]


def calls_at(result: ExtractorResult, artifact_id: str) -> list[CallRecord]:
    return [call for call in result.calls if call.artifact_id == artifact_id]


# -- the key -------------------------------------------------------------------------------------


def test_the_key_sets_numbers_and_the_items_own_title_aside() -> None:
    one = f"Module 1 Overview: Cells\n{runs_for(1)}\n{FORUM}"
    two = f"Module 2 Overview: Energy\n{runs_for(2)}\n{FORUM}"
    assert one != two
    assert template_key(one, "Module 1 Overview: Cells") == template_key(
        two, "Module 2 Overview: Energy"
    )
    # Without the title removed, the topics keep them apart: the title is what is set aside.
    assert template_key(one, "") != template_key(two, "")
    # A different sentence is a different key; so is another item's title left in the body.
    assert template_key(f"{runs_for(1)} Bring a calculator.", "x") != template_key(
        f"{runs_for(1)} Bring a ruler.", "x"
    )
    assert template_key(f"Cells. {FORUM}", "Module 1") != template_key(
        f"Energy. {FORUM}", "Module 2"
    )
    # Nothing left to compare is never a key: a page holding only its title, or punctuation.
    assert template_key("Module 3 Overview", "Module 3 Overview") is None
    assert template_key("-- ...", "Week 1") is None
    # The title is removed as whole words only.
    assert template_key("Cellsphere cells", "Cells") == "cellsphere"


# -- asked once, and located only where each quote verifies -------------------------------------


async def test_two_pages_differing_only_in_a_module_number_are_asked_once() -> None:
    document = course()
    counting = host(quoting(FORUM, LATE))
    answered = await extract(counting, [row("RSI 4"), row("RSI 13")], document)

    for each in answered:
        assert each.result.passages == 3 and each.result.answered == 3
        assert each.result.made == 2 and each.result.templated == 1 and each.result.shared == 0
    assert counting.chats == 2 * 2, "a templated page was asked again in a row"
    assert not any("Document: Module 2 Overview" in p for p in prompts(counting))

    first, second = (page.id for page in document.pages)
    for each in answered:
        assert places(each.result, FORUM) == [first, second]
        (shared,) = calls_at(each.result, second)
        assert shared.answer_from == AnswerFrom(
            passage="Module 1 Overview: Cells", artifact_id=first, template=True
        )
        assert shared.latency_ms is None and shared.prompt_tokens is None
        assert (shared.returned, shared.accepted, shared.discarded) == (2, 1, 1)


async def test_a_quote_holding_the_number_verifies_only_where_it_is() -> None:
    document = course()
    counting = host(quoting(runs_for(1), runs_for(2), FORUM))
    (answered,) = await extract(counting, [row()], document)

    first, second = (page.id for page in document.pages)
    # Module 1's sentence is located on Module 1's page only, and Module 2's on its own.
    assert places(answered.result, runs_for(1)) == [first]
    assert places(answered.result, runs_for(2)) == [second]
    assert places(answered.result, FORUM) == [first, second]
    # Module 1's sentence is not on Module 2's page, and it was never recorded there at all,
    # not even as a discard: the first place's answer was not used there.
    assert not [
        d for d in answered.result.discarded if d.artifact_id == second and "1" in d.excerpt
    ]
    assert any("Document: Module 2 Overview: Energy" in p for p in prompts(counting))


async def test_a_place_whose_quote_fails_verification_is_asked_on_its_own() -> None:
    document = course()
    counting = host(quoting(runs_for(1), runs_for(2)))
    (answered,) = await extract(counting, [row()], document)

    second = document.pages[1].id
    assert counting.chats == 3  # the syllabus, and each overview page on its own
    (asked,) = calls_at(answered.result, second)
    assert asked.answer_from is None and asked.latency_ms is not None
    assert (asked.returned, asked.accepted) == (2, 1)
    assert answered.result.templated == 0 and answered.result.made == 3
    # And a template's later page sharing with the first is never chosen over its own exact text:
    # a third page, Module 2's text exactly, takes Module 2's answer (item 81), not Module 1's.
    copy = dataclasses.replace(overview(2, "Energy"), id=fx.artifact_id_for_page("copy"))
    document = course(extra=[copy])
    counting = host(quoting(runs_for(1), runs_for(2)))
    (answered,) = await extract(counting, [row()], document)
    (copied,) = calls_at(answered.result, copy.id)
    assert copied.answer_from == AnswerFrom(passage="Module 2 Overview: Energy", artifact_id=second)
    assert counting.chats == 3


async def test_a_quote_found_only_at_the_later_place_means_it_is_asked_too() -> None:
    """The check runs both ways: a quote that failed at the first place and verifies here would be
    a quote from one page's answer placed on another; this place is asked instead."""
    document = course()
    seen: list[str] = []

    def answer(prompt: str) -> str:
        seen.append(prompt)
        # Asked about Module 1, the model quotes Module 2's sentence, which is not on its page.
        return json.dumps({"findings": [{"quote": runs_for(2), "location": "body"}]})

    counting = host(answer)
    (answered,) = await extract(counting, [row()], document)
    assert counting.chats == 3
    second = document.pages[1].id
    (asked,) = calls_at(answered.result, second)
    assert asked.answer_from is None
    assert places(answered.result, runs_for(2)) == [second]


@pytest.mark.parametrize(
    "sentences",
    [(FORUM, LATE), (runs_for(1), runs_for(2), FORUM), (runs_for(1),), ()],
    ids=["no-number", "with-number", "one-page-only", "nothing"],
)
async def test_nothing_is_dropped_against_asking_every_passage(sentences: tuple[str, ...]) -> None:
    document = course()
    request = row()
    once_host, every_host = host(quoting(*sentences)), host(quoting(*sentences))
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=once_host.transport()) as c:
        once = (await answer_request(request, document, c, MODEL)).result
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=every_host.transport()) as c:
        card = await c.card(MODEL)
        extractor = RowExtractor(request)
        every = await run_extractor(
            extractor, document, c, card, thinking=thinking_for(card), ask=extractor.ask
        )
    assert every_host.chats == 3 and once_host.chats in (2, 3)
    assert [e.to_dict() for e in once.evidence] == [e.to_dict() for e in every.evidence]
    assert [d.to_dict() for d in once.discarded] == [d.to_dict() for d in every.discarded]


# -- the record ---------------------------------------------------------------------------------


async def test_the_record_says_template_and_round_trips() -> None:
    document = course()
    (answered,) = await extract(host(quoting(FORUM)), [row()], document)
    (shared,) = [call for call in answered.result.calls if call.answer_from is not None]
    assert shared.to_dict()["answer_from"] == {
        "passage": "Module 1 Overview: Cells",
        "artifact_id": document.pages[0].id,
        "template": True,
    }
    assert CallRecord.from_dict(shared.to_dict()) == shared
    assert ExtractorResult.from_dict(answered.result.to_dict()) == answered.result


def test_an_item_81_record_reads_as_it_did() -> None:
    same = AnswerFrom(passage="Welcome", artifact_id="page:welcome")
    assert same.to_dict() == {"passage": "Welcome", "artifact_id": "page:welcome"}
    assert AnswerFrom.from_dict(same.to_dict()) == same and not same.template


async def test_exact_text_sharing_is_unchanged_and_counted_apart() -> None:
    copy = dataclasses.replace(overview(1, "Cells"), id=fx.artifact_id_for_page("copy"))
    document = course(extra=[copy])
    counting = host(quoting(FORUM))
    (answered,) = await extract(counting, [row()], document)
    assert counting.chats == 2  # the syllabus, Module 1; Module 2 by template, the copy exactly
    (exact,) = calls_at(answered.result, copy.id)
    assert exact.answer_from == AnswerFrom(
        passage="Module 1 Overview: Cells", artifact_id=document.pages[0].id
    )
    assert "template" not in exact.to_dict()["answer_from"]
    assert (answered.result.shared, answered.result.templated) == (1, 1)
    statement = answered.result.statement()
    assert "asked once for 2 passage(s) with the same text as another (1 not asked again)" in (
        statement
    )
    assert "asked once for 2 passage(s) reading the same as another, numbers and titles aside" in (
        statement
    )


# -- the sample course ---------------------------------------------------------------------------


def _first_lines(prompt: str) -> str:
    """Item 101's measurement host: the first line of at least 21 characters, verbatim."""
    lines = [line.strip() for line in body_of(prompt).splitlines() if len(line.strip()) > 20]
    return json.dumps({"findings": [{"quote": lines[0], "location": "top"}] if lines else []})


@pytest.mark.parametrize("pack", sorted(shipped_packs()))
async def test_calls_on_the_sample_course(pack: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The sample course has no templated pages, so the item saves no call there and changes
    nothing; measured in ``measurements/102-templated-once/``. The before is item 81's sharing
    alone (the template key switched off)."""
    from sightline.acquire.bundle import load_bundle

    document = load_bundle(ROOT / "examples" / "sample-course")
    requests = manifest(project(shipped_packs()[pack], run_detectors(document)).rows).requests

    after_host = host(_first_lines)
    after = await extract(after_host, requests, document)
    monkeypatch.setattr(runner, "template_key", lambda text, title: None)
    before_host = host(_first_lines)
    before = await extract(before_host, requests, document)

    assert after_host.chats == before_host.chats
    assert sum(each.result.templated for each in after) == 0
    assert [e.to_dict() for x in after for e in x.result.evidence] == [
        e.to_dict() for x in before for e in x.result.evidence
    ]


# -- the row's statement, in the bank's words ----------------------------------------------------


def _a_routed_row(tier: Tier) -> Any:
    from voice_fixtures import sample_document, sample_projection

    projection, _ = sample_projection(sample_document(ROOT), "uccs-oscqr-3-1-3")
    for candidate in projection.rows:
        if candidate.tier is tier and candidate.needs_extraction:
            return candidate
    raise AssertionError(f"no routed tier {tier.value} row in the sample projection")


@pytest.mark.parametrize("tier", [Tier.B, Tier.C])
async def test_the_rows_statement_says_numbers_and_titles_aside(tier: Tier) -> None:
    document = course()
    (answered,) = await extract(host(quoting(FORUM)), [row(tier=tier)], document)
    pack_row = _a_routed_row(tier)
    extraction = RowExtraction(
        criterion=pack_row.code,
        section=pack_row.section,
        tier=tier,
        reason="r",
        result=dataclasses.replace(answered.result, extractor=f"ROW {pack_row.code}"),
    )
    rendered = render_row(pack_row, extraction=extraction)
    (sentence,) = [s for s in rendered.sentences if s.shape == "B.quotes_shared_template"]
    assert "numbers and titles aside" in sentence.text
    assert "1 of 2 passages" in sentence.text or (
        "2 passages" in sentence.text and "1 of them" in sentence.text
    )
    assert sentence.role == "evidence" and sentence.register == "B"
    assert not sentence.lint()
    assert not [s for s in rendered.sentences if s.shape == "B.quotes_shared"]


def test_the_bank_refuses_a_template_variant_that_does_not_say_what_was_set_aside() -> None:
    planted = yaml.safe_load((VOICE_DIR / "phrases.yaml").read_text(encoding="utf-8"))
    planted["B"]["quotes_shared_template"][
        0
    ] = "Asked once: {reusing} of {holding} took the answer given at the first place."
    with pytest.raises(PhraseBankError) as caught:
        parse_bank(planted)
    assert any("required" in problem for problem in caught.value.problems)


async def test_an_exact_copy_of_a_templated_place_names_the_first_place() -> None:
    """Module 2's page took Module 1's answer; an exact copy of Module 2's page takes it too, and
    says so: the answer it uses was given at Module 1's page, so that is the place it names."""
    copy = dataclasses.replace(overview(2, "Energy"), id=fx.artifact_id_for_page("copy"))
    document = course(extra=[copy])
    counting = host(quoting(FORUM))
    (answered,) = await extract(counting, [row()], document)
    assert counting.chats == 2
    first = document.pages[0].id
    for artifact_id in (document.pages[1].id, copy.id):
        (call,) = calls_at(answered.result, artifact_id)
        assert call.answer_from == AnswerFrom(
            passage="Module 1 Overview: Cells", artifact_id=first, template=True
        )
    assert places(answered.result, FORUM) == [first, document.pages[1].id, copy.id]
