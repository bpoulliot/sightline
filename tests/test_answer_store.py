"""Item 80: each model call's answer is kept, so a resumed or re-run course pays only for new calls.

What the item asks for, and where each is held here:

- a course extracted twice makes its calls once, and the reused calls' evidence equals the fresh
  calls' evidence byte for byte;
- a course interrupted mid-extract and resumed re-asks only the calls it had not finished, through
  the real :class:`ReviewPipeline` and :class:`BatchRunner`;
- a changed digest, option, message, ``think``, ``format`` or context window misses;
- a failed call (a timeout, a 5xx after its retries), an unparseable reply and a truncated one are
  never kept, and are asked again;
- the 3x router's three runs make three requests per subject even with every answer kept;
- a reused call's record says so and carries no latency and no tokens, and the run page's step
  counts reused answers apart from calls made (item 70's estimate).

Nothing reaches a model host: every host here is a fake that counts the requests it is sent, over
synthetic courses.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
from collections.abc import Callable, Sequence
from typing import Any

import httpx
import pytest

import detector_fixtures as fx
import ollama_recordings as recordings
from sightline.batch import BatchRunner, ReviewPipeline, create_batch_run, pipeline_factory
from sightline.batch.steps import CourseStep, ExtractSteps
from sightline.detect.base import Tier
from sightline.extract.base import CallRecord
from sightline.extract.router import route_request
from sightline.extract.runner import RowExtraction, answer_request, answer_requests
from sightline.llm import client as llm_client
from sightline.llm.answers import STORE_DIRECTORY, AnswerStore, answer_key
from sightline.llm.client import OllamaClient, Thinking
from sightline.llm.errors import ModelHostServerError, ModelHostTimeoutError
from sightline.model import CourseDocument
from sightline.models import RunStatus
from sightline.paths import DataPaths
from sightline.rubric.pack import RubricPack
from sightline.rubric.routing import ExtractionRequest
from sightline.rubric.shipped import shipped_pack
from sightline.rubric.states import Coverage
from sightline.store import RunStore

MODEL = "llama3.1:8b"
THINKER = "gemma4:e4b"
DIGEST = "sha256:" + "a1" * 32
REPULLED = "sha256:" + "b2" * 32
PACK = "uccs-oscqr-rsi"

LATE = "Late work loses 10% per day, to a maximum of three days."
EMAIL = "I reply to email within 24 hours on weekdays."
WEEK_TWO = "Assignments submitted after the due date receive no feedback."
WEEK_THREE = "Post one question to the discussion board each week."
SYLLABUS = f"<h2>Course policies</h2><p>{LATE}</p><p>{EMAIL}</p>"
#: Every sentence a passage can hold, so the host can quote what its passage carries.
SENTENCES = (LATE, EMAIL, WEEK_TWO, WEEK_THREE)


def unscoped_pack(pack_id: str = PACK) -> RubricPack:
    """A shipped pack with every row's scope removed (item 100): every routed row reads every
    passage, as before, so a fixture course costs a known number of calls per row."""
    pack = shipped_pack(pack_id)
    return dataclasses.replace(
        pack, criteria=tuple(dataclasses.replace(c, scope=None) for c in pack.criteria)
    )


def course() -> CourseDocument:
    return fx.course(
        [
            fx.page("week-2", f"<h2>Week 2</h2><p>{WEEK_TWO}</p>"),
            fx.page("week-3", f"<h2>Week 3</h2><p>{WEEK_THREE}</p>"),
        ],
        syllabus=fx.syllabus(SYLLABUS),
    )


def row(criterion: str = "RSI 2", text: str = "Course policies are clearly stated.") -> Any:
    return ExtractionRequest(
        criterion=criterion,
        section=criterion.split()[0],
        text=text,
        tier=Tier.B,
        coverage=Coverage.NO_DETERMINISTIC_COVERAGE,
        reason="This criterion is answered by a passage of the course rather than by a count.",
        expects="Passages in the course that bear on this criterion.",
    )


def rows() -> list[Any]:
    return [row(), row("RSI 3", "Instructor response times are stated.")]


def quoting(prompt: str) -> str:
    """The answer a well-behaved model gives: every known sentence its passage holds, plus one
    quote the source does not contain, so the discards are compared too."""
    quotes = [{"quote": s, "location": "passage"} for s in SENTENCES if s in prompt]
    quotes.append({"quote": "A sentence no passage contains.", "location": "nowhere"})
    if 'list in "checks"' in prompt:
        # A row with question checks (item 86) is sent a schema whose findings carry "checks",
        # and a host that honours the schema fills it in.
        quotes = [{**quote, "checks": []} for quote in quotes]
    return json.dumps({"findings": quotes})


Reply = Callable[[str], "dict[str, Any] | Exception"]


class CountingHost(recordings.FakeHost):
    """A host whose answer depends on the passage asked about, and which counts every request.

    ``reply`` maps the prompt text to a chat body, or to an exception to raise in its place. The
    tags carry a digest, which the recorded host does not, so the store is used at all.
    """

    def __init__(
        self,
        *,
        digest: str | None = DIGEST,
        model: str = MODEL,
        reply: Reply | None = None,
    ) -> None:
        base = recordings.only([model])
        tags = [dict(entry) for entry in base.tags]
        for entry in tags:
            if digest is not None:
                entry["digest"] = digest
        super().__init__(show=base.show, tags=tags)
        self.model = model
        self.reply = reply or (lambda prompt: recordings.chat_response(self.model, quoting(prompt)))

    def _handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != "/api/chat" or request.url.path in self.failures:
            return super()._handle(request)
        self.calls.append(request)
        payload = json.loads(request.content)
        prompt = "\n".join(str(message.get("content", "")) for message in payload["messages"])
        answer = self.reply(prompt)
        if isinstance(answer, BaseException):
            raise answer
        return httpx.Response(200, json=answer, request=request)

    @property
    def chats(self) -> int:
        return len(self.chat_payloads())


async def extract(
    host: CountingHost,
    paths: DataPaths,
    *,
    requests: Sequence[Any] | None = None,
    document: CourseDocument | None = None,
) -> tuple[RowExtraction, ...]:
    """Every row over the course, with the answer store bound to the digest the host reports."""
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        answers = AnswerStore(paths).for_model(host.model, await client.digest(host.model))
        return await answer_requests(
            requests if requests is not None else rows(),
            document if document is not None else course(),
            client,
            host.model,
            answers=answers,
        )


def calls_of(extracted: Sequence[RowExtraction]) -> list[CallRecord]:
    return [call for answered in extracted for call in answered.result.calls]


def kept(paths: DataPaths) -> list[str]:
    root = paths.resolve(*STORE_DIRECTORY)
    return sorted(path.name for path in root.rglob("*.json")) if root.is_dir() else []


# -- extracted twice, asked once ---------------------------------------------------------------


async def test_a_course_extracted_twice_makes_its_calls_once(paths: DataPaths) -> None:
    first_host = CountingHost()
    first = await extract(first_host, paths)
    made = first_host.chats
    assert made == len(calls_of(first)) and made >= 6  # 2 rows x at least 3 passages
    assert len(kept(paths)) == made

    second_host = CountingHost()
    second = await extract(second_host, paths)
    assert second_host.chats == 0, "a second extraction of the same course asked the host again"
    assert len(calls_of(second)) == made
    assert all(call.reused for call in calls_of(second))
    assert not any(call.reused for call in calls_of(first))


async def test_reused_evidence_equals_fresh_evidence_byte_for_byte(paths: DataPaths) -> None:
    fresh = await extract(CountingHost(), paths)
    reused = await extract(CountingHost(), paths)

    def evidence(extracted: Sequence[RowExtraction]) -> bytes:
        return json.dumps(
            [
                {
                    "evidence": [item.to_dict() for item in answered.result.evidence],
                    "discarded": [item.to_dict() for item in answered.result.discarded],
                    "failures": [item.to_dict() for item in answered.result.failures],
                    "summary": dict(answered.result.summary),
                    "statement": answered.result.statement(),
                }
                for answered in extracted
            ],
            sort_keys=True,
        ).encode("utf-8")

    # Not vacuous: the course holds verified quotes and a discarded fabrication.
    assert sum(len(answered.result.evidence) for answered in fresh) >= 4
    assert sum(len(answered.result.discarded) for answered in fresh) >= 1
    assert evidence(reused) == evidence(fresh)


async def test_a_reused_call_says_so_and_carries_no_latency_or_tokens(paths: DataPaths) -> None:
    fresh = calls_of(await extract(CountingHost(), paths))
    again = calls_of(await extract(CountingHost(), paths))
    assert all(call.latency_ms is not None and call.prompt_tokens == 32 for call in fresh)
    for call in again:
        assert call.reused and call.ok
        assert call.latency_ms is None
        assert call.prompt_tokens is None and call.completion_tokens is None
        assert call.to_dict()["tokens_reported"] is False
        assert CallRecord.from_dict(call.to_dict()) == call
    # A record written before item 80 has no ``reused`` key, and reads as a call made.
    legacy = {key: value for key, value in fresh[0].to_dict().items() if key != "reused"}
    assert CallRecord.from_dict(legacy).reused is False


async def test_the_answers_live_under_the_data_root(paths: DataPaths) -> None:
    await extract(CountingHost(), paths)
    files = list(paths.resolve(*STORE_DIRECTORY).rglob("*.json"))
    assert files and all(paths.contains(path) for path in files)
    record = json.loads(files[0].read_text(encoding="utf-8"))
    assert record["model"] == MODEL and record["digest"] == DIGEST
    assert files[0].name == f"{record['key']}.json" and files[0].parent.name == record["key"][:2]


async def test_an_unreadable_kept_answer_is_a_miss(paths: DataPaths) -> None:
    await extract(CountingHost(), paths)
    files = sorted(paths.resolve(*STORE_DIRECTORY).rglob("*.json"))
    paths.save_text(*files[0].relative_to(paths.root).parts, text="{ not json")
    host = CountingHost()
    await extract(host, paths)
    assert host.chats == 1


# -- interrupted and resumed --------------------------------------------------------------------


class StaticSource:
    def __init__(self, document: CourseDocument) -> None:
        self.document = document

    async def acquire(self, _reference: str) -> tuple[CourseDocument, str]:
        return self.document, "3 artifact(s) read from a fixture."


def stage_detail(store: RunStore, run_id: str, stage: str) -> dict[str, Any]:
    """The last record of ``stage`` finishing in the run log: its counts and its statement."""
    (event,) = [
        event
        for event in store.events_in_order(run_id)
        if event.event == "stage_finished" and event.stage == stage
    ][-1:]
    return dict(event.data or {})


def killed_after(answered: int) -> CountingHost:
    """Answers ``answered`` calls, then is killed mid-call, as a shutdown kills the run's task."""
    host = CountingHost()

    def reply(prompt: str) -> dict[str, Any] | Exception:
        if host.chats > answered:
            return asyncio.CancelledError()
        return recordings.chat_response(MODEL, quoting(prompt))

    host.reply = reply
    return host


async def run_batch(store: RunStore, paths: DataPaths, run_id: str, host: CountingHost) -> Any:
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        pipeline = ReviewPipeline(
            source=StaticSource(course()),
            pack=unscoped_pack(),
            client=client,
            model=MODEL,
            answers=AnswerStore(paths),
        )
        return await BatchRunner(store, paths, pipeline_factory(pipeline)).execute(run_id)


async def test_a_resumed_course_reasks_only_the_calls_it_had_not_finished(
    paths: DataPaths,
) -> None:
    store = RunStore.open(paths)
    try:
        run_id = create_batch_run(store, ["fixture"], rubric_pack=PACK)
        killed = killed_after(5)
        with pytest.raises(asyncio.CancelledError):
            await run_batch(store, paths, run_id, killed)
        assert killed.chats == 6  # five answered, the sixth is the one the kill landed in
        assert len(kept(paths)) == 5
        store.recover_interrupted()

        whole = CountingHost()
        summary = await run_batch(store, paths, run_id, whole)
        assert RunStatus(summary.status) is RunStatus.SUCCEEDED

        # The course's last step is the summarize stage's (item 97), which made a call per row
        # with something to summarise; the row pass's step is read from its stage's own record.
        course_row = store.get_run(run_id).courses[0]  # type: ignore[union-attr]
        step = course_row.progress
        assert step is not None and step["stage"] == "summarize"
        extracted = stage_detail(store, run_id, "extract")
        expected = extracted["calls"] + extracted["reused"]
        assert expected > 6
        # Only the calls the killed attempt never finished went to the host, then the summaries.
        assert whole.chats == expected - 5 + step["calls"]
        assert stage_detail(store, run_id, "summarize")["calls"] == step["calls"] > 0
        # The run's call times are calls the host answered: 5 then the rest, none for the reused.
        assert len(store.call_times(run_id, MODEL)) == 5 + (expected - 5)

        finished = [
            event
            for event in store.events_in_order(run_id)
            if event.event == "stage_finished" and event.stage == "extract"
        ]
        assert len(finished) == 1
        data = finished[0].data or {}
        assert data["calls"] == expected - 5 and data["reused"] == 5
        assert f"{expected - 5} model call(s) on {MODEL}" in data["statement"]
        assert "5 answer(s) reused from identical earlier calls" in data["statement"]
    finally:
        store.dispose()


async def test_the_pipeline_without_a_store_asks_every_call_as_before(paths: DataPaths) -> None:
    """The control for the test above: the same kill and resume, with no store, re-asks all."""
    store = RunStore.open(paths)
    try:
        run_id = create_batch_run(store, ["fixture"], rubric_pack=PACK)

        async def run(host: CountingHost) -> Any:
            async with OllamaClient(
                recordings.EXAMPLE_ENDPOINT, transport=host.transport()
            ) as client:
                pipeline = ReviewPipeline(
                    source=StaticSource(course()),
                    pack=unscoped_pack(),
                    client=client,
                    model=MODEL,
                )
                return await BatchRunner(store, paths, pipeline_factory(pipeline)).execute(run_id)

        with pytest.raises(asyncio.CancelledError):
            await run(killed_after(5))
        store.recover_interrupted()
        whole = CountingHost()
        await run(whole)
        extracted = stage_detail(store, run_id, "extract")
        summarised = stage_detail(store, run_id, "summarize")
        assert whole.chats == extracted["calls"] + summarised["calls"]
        assert extracted["reused"] == 0 and summarised["reused"] == 0
        assert kept(paths) == []
    finally:
        store.dispose()


# -- what misses --------------------------------------------------------------------------------


async def test_a_changed_digest_misses(paths: DataPaths) -> None:
    first = CountingHost()
    await extract(first, paths)
    repulled = CountingHost(digest=REPULLED)
    await extract(repulled, paths)
    assert repulled.chats == first.chats
    # And the first digest's answers are still there for it.
    back = CountingHost()
    await extract(back, paths)
    assert back.chats == 0


async def test_a_host_that_reports_no_digest_bypasses_the_store(paths: DataPaths) -> None:
    first = CountingHost(digest=None)
    await extract(first, paths)
    again = CountingHost(digest=None)
    await extract(again, paths)
    assert again.chats == first.chats > 0
    assert kept(paths) == []


async def test_a_changed_option_message_think_format_or_window_misses(paths: DataPaths) -> None:
    host = CountingHost(model=THINKER)
    messages = [{"role": "user", "content": f"Quote this: {LATE}"}]
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        answers = AnswerStore(paths).for_model(THINKER, await client.digest(THINKER))
        assert answers is not None

        async def ask(**overrides: Any) -> bool:
            arguments: dict[str, Any] = {
                "thinking": Thinking.ON,
                "operation": "test",
                "answers": answers,
                "messages": messages,
                **overrides,
            }
            before = host.chats
            result = await client.chat(THINKER, **arguments)
            if not result.reused:
                answers.keep(result)
            return host.chats == before + 1

        assert await ask() is True
        assert await ask() is False, "the identical request was asked again"
        assert await ask(options={"seed": 7}) is True
        assert await ask(temperature=0.2) is True
        assert await ask(context_tokens=4096) is True
        assert await ask(thinking=Thinking.OFF) is True
        assert await ask(response_format="json") is True
        assert await ask(messages=[{"role": "user", "content": f"Quote that: {LATE}"}]) is True
        assert await ask(messages=[*messages, {"role": "user", "content": "And more."}]) is True
        # Each of those was kept under its own key, so each is now a hit.
        assert await ask(options={"seed": 7}) is False
        assert await ask(thinking=Thinking.OFF) is False


def test_the_key_covers_every_field_and_the_digest() -> None:
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": "x"}],
        "stream": False,
        "options": {"temperature": 0.0, "num_ctx": 8192},
        "think": True,
        "format": {"type": "object"},
    }
    base = answer_key(payload, digest=DIGEST)
    assert base == answer_key(json.loads(json.dumps(payload)), digest=DIGEST)
    assert base != answer_key(payload, digest=REPULLED)
    changed = [
        {**payload, "model": "llama3.2:3b"},
        {**payload, "messages": [{"role": "user", "content": "y"}]},
        {**payload, "options": {"temperature": 0.0, "num_ctx": 8192, "seed": 1}},
        {**payload, "think": False},
        {key: value for key, value in payload.items() if key != "think"},
        {**payload, "format": "json"},
    ]
    keys = {answer_key(item, digest=DIGEST) for item in changed}
    assert len(keys) == len(changed) and base not in keys


async def test_a_binding_never_keys_another_models_request(paths: DataPaths) -> None:
    answers = AnswerStore(paths).for_model(MODEL, DIGEST)
    assert answers is not None
    assert answers.key({"model": "llama3.2:3b", "messages": []}) is None


# -- what is never kept -------------------------------------------------------------------------


async def test_an_unparseable_or_truncated_answer_is_not_kept_and_is_asked_again(
    paths: DataPaths,
) -> None:
    def reply(prompt: str) -> dict[str, Any]:
        if WEEK_TWO in prompt:
            return recordings.chat_response(MODEL, "Sure! Here are the passages: none.")
        if WEEK_THREE in prompt:
            # Parses, but the host says it stopped at the length limit: not complete.
            return recordings.chat_response(MODEL, quoting(prompt), done_reason="length")
        return recordings.chat_response(MODEL, quoting(prompt))

    first = CountingHost(reply=reply)
    extracted = await extract(first, paths)
    failures = [f for answered in extracted for f in answered.result.failures]
    assert len(failures) == 2  # the unparseable passage, once per row
    assert len(kept(paths)) == first.chats - 4  # neither bad passage is kept, for either row

    second = CountingHost(reply=reply)
    await extract(second, paths)
    assert second.chats == 4, "an answer that was never kept was not asked again"


async def test_a_timed_out_call_is_not_kept_and_is_asked_again(paths: DataPaths) -> None:
    def reply(prompt: str) -> dict[str, Any] | Exception:
        if WEEK_THREE in prompt:
            return httpx.ReadTimeout("no answer")
        return recordings.chat_response(MODEL, quoting(prompt))

    stalled = CountingHost(reply=reply)
    with pytest.raises(ModelHostTimeoutError):
        await extract(stalled, paths)
    answered = stalled.chats - 1
    assert len(kept(paths)) == answered

    resumed = CountingHost()
    extracted = await extract(resumed, paths)
    assert resumed.chats == len(calls_of(extracted)) - answered
    assert sum(call.reused for call in calls_of(extracted)) == answered


async def test_a_server_error_after_its_retries_is_not_kept(
    paths: DataPaths, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def no_wait(_seconds: float) -> None:
        return None

    monkeypatch.setattr(llm_client, "_sleep", no_wait)

    def reply(prompt: str) -> dict[str, Any] | Exception:
        return recordings.chat_response(MODEL, quoting(prompt))

    host = CountingHost(reply=reply)
    host.failures["/api/chat"] = (503, {"error": "the server is restarting"})
    with pytest.raises(ModelHostServerError):
        await extract(host, paths)
    assert host.chats == 1 + len(llm_client.RETRY_WAITS)  # the call and its retries
    assert kept(paths) == []


# -- the router's runs never answer each other ---------------------------------------------------


async def test_three_router_runs_make_three_requests_per_subject(paths: DataPaths) -> None:
    document = course()
    request = row()
    seed = CountingHost()
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=seed.transport()) as client:
        answers = AnswerStore(paths).for_model(MODEL, await client.digest(MODEL))
        once = await answer_request(request, document, client, MODEL, answers=answers)
    passages = once.result.passages
    assert passages >= 3 and seed.chats == passages and len(kept(paths)) == passages

    host = CountingHost()
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        comparison = await route_request(request, document, client, MODEL, runs=3)
    assert host.chats == 3 * passages, "a router run was answered from a kept answer"
    assert comparison.calls == 3 * passages
    assert not any(call.reused for run in comparison.runs for call in run.calls)


# -- the run page counts reused answers apart ----------------------------------------------------


class Recorder:
    def __init__(self) -> None:
        self.steps: list[dict[str, Any]] = []
        self.times: list[float] = []

    def step(self, payload: Any) -> None:
        self.steps.append(dict(payload))

    def call_made(self, _model: str, latency_ms: float) -> None:
        self.times.append(latency_ms)

    def call_times(self, _model: str) -> list[float]:
        return []


def test_the_step_counts_reused_answers_apart_from_calls_made() -> None:
    recorder = Recorder()
    steps = ExtractSteps(recorder, model=MODEL, rows=2, passages=5)
    steps.row_started(1)
    for _ in range(3):
        steps.call_reused()
    steps.call_made(4_000.0)
    payload = recorder.steps[-1]
    assert payload["calls"] == 1 and payload["reused"] == 3
    # Only the call the host answered is timed: a reused answer is not a 0 s call.
    assert payload["timed_calls"] == 1 and payload["median_call_ms"] == 4_000.0
    assert recorder.times == [4_000.0]

    step = CourseStep.read(payload, running=True)
    assert step is not None
    assert "4 of about 10 model call(s) answered: 1 made, 3 reused" in step.text()
    estimate = step.estimate()
    assert estimate is not None and estimate.calls_left == 6 and estimate.seconds_left == 24
    bar = step.bar()
    assert bar is not None and (bar.value, bar.max) == (4, 10)
    assert "answered" in bar.label and "an estimate" in bar.label

    # With nothing reused the line is item 70's, unchanged.
    plain = CourseStep.read({**payload, "reused": 0}, running=True)
    assert plain is not None and "1 of about 10 model call(s) made." in plain.text()
