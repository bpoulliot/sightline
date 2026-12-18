"""A model call the host drops or answers with a 5xx is retried before the batch aborts (item 83).

A pilot course was lost when the shared host's Ollama restarted mid-call: one
``RemoteProtocolError`` aborted the batch, and the abort said *nothing answered at that address* of
a host that had been answering for hours. Decided 2026-12-16 (operator): a dropped connection or a
5xx is retried up to three times, after 30 s, 2 min and 5 min; a read timeout (item 72's limit) and
a 4xx are not. Each retry is logged and shown as the course's step, the abort names what the host
did, and a cancel interrupts a wait.

The host here is the recorded one behind an ``httpx.MockTransport`` that drops the first *n* chat
requests the way a restarting server does. The waits are patched (``tests/conftest.py``'s
``retry_waits``) and never slept for. Nothing reaches a model host or a Canvas instance.
"""

from __future__ import annotations

import asyncio
import io
import json
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest

import detector_fixtures as fx
import ollama_recordings as recordings
from form_clients import FormClient as TestClient
from sightline.app import create_app
from sightline.batch import (
    DEFAULT_RUBRIC_PACK,
    BatchRunner,
    ReviewPipeline,
    create_batch_run,
    pipeline_factory,
)
from sightline.batch.progress import progress_of
from sightline.batch.steps import CourseStep
from sightline.config import Settings
from sightline.llm import client as client_module
from sightline.llm.client import RETRY_WAITS, OllamaClient, RetryNotice, Thinking
from sightline.llm.errors import (
    ModelHostConnectionError,
    ModelHostServerError,
    ModelHostTimeoutError,
    ModelThinkingUnsupportedError,
)
from sightline.logging import configure_logging
from sightline.model import CourseDocument
from sightline.models import RunStatus
from sightline.paths import DataPaths
from sightline.rubric.shipped import shipped_pack
from sightline.runner import BackgroundRunner, Cancel
from sightline.store import RunStore
from test_run_screens import COURSE, section, text_of

MODEL = "llama3.1:8b"
QUOTE = "I reply to email within 24 hours on weekdays."
SYLLABUS = (
    "<h2>Course policies</h2>"
    "<p>Late work loses 10% per day, to a maximum of three days.</p>"
    f"<p>{QUOTE}</p>"
)
WAIT_SECONDS = 30.0


@pytest.fixture
def store(paths: DataPaths) -> Iterator[RunStore]:
    opened = RunStore.open(paths)
    yield opened
    opened.dispose()


@pytest.fixture
def app_client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def log_stream() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    configure_logging(level="DEBUG", fmt="json", stream=stream)
    yield stream
    configure_logging(level="INFO", fmt="json")


def events(stream: io.StringIO, name: str) -> list[dict[str, Any]]:
    lines = [json.loads(line) for line in stream.getvalue().splitlines() if line.startswith("{")]
    return [line for line in lines if line.get("event") == name]


class DroppingHost:
    """The recorded host, behind a server that drops the first ``drops`` chat requests.

    ``error`` is what the client sees for a dropped request: by default the
    ``RemoteProtocolError`` the pilot met when Ollama restarted mid-call.
    """

    def __init__(
        self,
        drops: int,
        *,
        error: Callable[[httpx.Request], Exception] | None = None,
        answer: Callable[[httpx.Request], httpx.Response] | None = None,
    ) -> None:
        self.host = recordings.only([MODEL])
        body = json.dumps({"findings": [{"quote": QUOTE, "location": "Syllabus"}]})
        self.host.chat_responses = [recordings.chat_response(MODEL, body)]
        self.drops = drops
        self.error = error or (
            lambda request: httpx.RemoteProtocolError(
                "Server disconnected without sending a response.", request=request
            )
        )
        self.answer = answer
        self.chat_requests = 0

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/chat":
            self.chat_requests += 1
            if self.chat_requests <= self.drops:
                if self.answer is not None:
                    return self.answer(request)
                raise self.error(request)
        return self.host._handle(request)


class StaticSource:
    def __init__(self, document: CourseDocument) -> None:
        self.document = document

    async def acquire(self, _reference: str) -> tuple[CourseDocument, str]:
        return self.document, "3 artifact(s) read from a fixture."


def batch_over(store: RunStore, paths: DataPaths, client: OllamaClient) -> BatchRunner:
    document = fx.course(syllabus=fx.syllabus(SYLLABUS))
    pipeline = ReviewPipeline(
        source=StaticSource(document),
        pack=shipped_pack("uccs-oscqr-rsi"),
        client=client,
        model=MODEL,
    )
    return BatchRunner(store, paths, pipeline_factory(pipeline))


def statuses(store: RunStore, run_id: str) -> list[RunStatus]:
    run = store.get_run(run_id)
    assert run is not None
    return [RunStatus(course.status) for course in sorted(run.courses, key=lambda c: c.ordinal)]


def aborted_events(store: RunStore, run_id: str) -> list[Any]:
    return [event for event in store.events_in_order(run_id) if event.event == "batch_aborted"]


# ---------------------------------------------------------------------------------------------
# The batch
# ---------------------------------------------------------------------------------------------


async def test_two_dropped_calls_are_retried_and_the_batch_completes(
    store: RunStore,
    paths: DataPaths,
    log_stream: io.StringIO,
    retry_waits: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    host = DroppingHost(drops=2)
    run_id = create_batch_run(store, ["course-a", "course-b"], rubric_pack=DEFAULT_RUBRIC_PACK)
    steps_while_waiting: list[str] = []

    async def wait(seconds: float) -> None:
        # What the run page says during the wait: read back from the store, as the page reads it.
        progress = progress_of(store, run_id)
        assert progress is not None
        step = progress.courses[0].step
        assert step is not None
        steps_while_waiting.append(step.text())
        retry_waits.append(seconds)

    monkeypatch.setattr(client_module, "_sleep", wait)

    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        summary = await batch_over(store, paths, client).execute(run_id)

    assert summary.aborted is None
    assert RunStatus(summary.status) is RunStatus.SUCCEEDED
    assert statuses(store, run_id) == [RunStatus.SUCCEEDED, RunStatus.SUCCEEDED]
    assert retry_waits == [30.0, 120.0]

    retries = events(log_stream, "model_call_retry")
    assert [(line["attempt"], line["wait_s"], line["error_type"]) for line in retries] == [
        (1, 30.0, "ModelHostConnectionError"),
        (2, 120.0, "ModelHostConnectionError"),
    ]
    assert all(line["retries"] == 3 for line in retries)

    # About 4 calls, not 11: the course is one syllabus, and only RSI 1, 3, 12 and 14 have the
    # syllabus in their scope (item 100).
    assert steps_while_waiting == [
        "Row 1 of 11, passage 1 of 1; 0 of about 4 model call(s) made. Waiting 30 s to retry a "
        "model call (retry 1 of 3): the model host refused or dropped the connection (it may be "
        "restarting).",
        "Row 1 of 11, passage 1 of 1; 0 of about 4 model call(s) made. Waiting 2 min to retry a "
        "model call (retry 2 of 3): the model host refused or dropped the connection (it may be "
        "restarting).",
    ]


async def test_four_dropped_calls_abort_after_three_retries_and_say_the_host_dropped_them(
    store: RunStore, paths: DataPaths, log_stream: io.StringIO, retry_waits: list[float]
) -> None:
    host = DroppingHost(drops=4)
    run_id = create_batch_run(store, ["course-a", "course-b"], rubric_pack=DEFAULT_RUBRIC_PACK)

    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        summary = await batch_over(store, paths, client).execute(run_id)

    assert host.chat_requests == 4  # the call and its three retries; nothing after
    assert retry_waits == list(RETRY_WAITS) == [30.0, 120.0, 300.0]
    assert len(events(log_stream, "model_call_retry")) == 3
    assert statuses(store, run_id) == [RunStatus.INTERRUPTED, RunStatus.PENDING]

    assert summary.aborted is not None
    (event,) = aborted_events(store, run_id)
    for said in (summary.aborted, event.data["summary"]):
        assert "refused or dropped the connection" in said
        assert "it may be restarting" in said
        assert "retried 3 time(s) over 7 min 30 s" in said
        assert "Nothing answered" not in said and "stopped answering" not in said
    assert "Nothing answered" not in (event.data["remedy"] or "")

    # The step the page shows where the course stopped names the last retry.
    progress = progress_of(store, run_id)
    assert progress is not None and progress.courses[0].step is not None
    assert "Retry 3 of 3 sent" in progress.courses[0].step.text()


async def test_a_read_timeout_is_not_retried_and_the_abort_says_no_answer_came_in_time(
    store: RunStore, paths: DataPaths, log_stream: io.StringIO, retry_waits: list[float]
) -> None:
    host = DroppingHost(
        drops=1, error=lambda request: httpx.ReadTimeout("timed out", request=request)
    )
    run_id = create_batch_run(store, ["course-a"], rubric_pack=DEFAULT_RUBRIC_PACK)

    async with OllamaClient(
        recordings.EXAMPLE_ENDPOINT, transport=host.transport(), timeout=900.0
    ) as client:
        summary = await batch_over(store, paths, client).execute(run_id)

    assert host.chat_requests == 1
    assert retry_waits == []
    assert events(log_stream, "model_call_retry") == []
    assert summary.aborted is not None
    assert "did not answer in time (the limit is 15 min)" in summary.aborted
    assert "dropped" not in summary.aborted and "Nothing answered" not in summary.aborted
    (event,) = aborted_events(store, run_id)
    assert "OLLAMA_TIMEOUT" in event.data["remedy"]


async def test_a_404_is_not_retried_and_the_abort_says_the_host_answered(
    store: RunStore, paths: DataPaths, log_stream: io.StringIO, retry_waits: list[float]
) -> None:
    host = DroppingHost(
        drops=1,
        answer=lambda request: httpx.Response(
            404, json={"error": f"model '{MODEL}' not found"}, request=request
        ),
    )
    run_id = create_batch_run(store, ["course-a"], rubric_pack=DEFAULT_RUBRIC_PACK)

    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        summary = await batch_over(store, paths, client).execute(run_id)

    assert host.chat_requests == 1
    assert retry_waits == []
    assert events(log_stream, "model_call_retry") == []
    assert summary.aborted is not None
    assert summary.aborted.startswith("The model host answered with an error.")
    assert "Nothing answered" not in summary.aborted


def test_a_cancel_during_a_wait_stops_the_run_at_once(
    paths: DataPaths, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def scenario() -> None:
        waiting = asyncio.Event()
        interrupted: list[float] = []

        async def wait(seconds: float) -> None:
            waiting.set()
            try:
                await asyncio.Event().wait()  # never set: only a cancel ends this wait
            except asyncio.CancelledError:
                interrupted.append(seconds)
                raise

        monkeypatch.setattr(client_module, "_sleep", wait)
        host = DroppingHost(drops=1)
        client = OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport())
        store = RunStore.open(paths)
        runner = BackgroundRunner(store, batch_over(store, paths, client).handle, poll_seconds=0.02)
        try:
            run_id = create_batch_run(
                store, ["course-a", "course-b"], rubric_pack=DEFAULT_RUBRIC_PACK
            )
            runner.submit(run_id)
            await asyncio.wait_for(waiting.wait(), WAIT_SECONDS)

            result = runner.cancel_started(run_id, name="Fake Reviewer")
            assert result.outcome is Cancel.CANCELLED
            # At once: the wait is interrupted on the next turn of the loop, not after 30 s.
            await asyncio.wait_for(_until(lambda: not runner.active_run_ids), 2.0)
            assert interrupted == [30.0]
            assert host.chat_requests == 1  # the retry was never sent
            run = store.get_run(run_id)
            assert run is not None and RunStatus(run.status) is RunStatus.CANCELLED
            names = [event.event for event in store.events_in_order(run_id)]
            assert "batch_aborted" not in names and "run_failed" not in names
        finally:
            await runner.shutdown()
            await client.aclose()
            store.dispose()

    asyncio.run(scenario())


async def _until(condition: Callable[[], bool]) -> None:
    while not condition():
        await asyncio.sleep(0.01)


# ---------------------------------------------------------------------------------------------
# The client
# ---------------------------------------------------------------------------------------------


async def ask(client: OllamaClient, **kwargs: Any) -> Any:
    return await client.chat(
        MODEL,
        [{"role": "user", "content": "hi"}],
        thinking=Thinking.OFF,
        operation="probe",
        **kwargs,
    )


def status_answer(status: int, error: str) -> Callable[[httpx.Request], httpx.Response]:
    return lambda request: httpx.Response(status, json={"error": error}, request=request)


async def test_a_5xx_is_retried_and_an_answer_after_it_is_returned(
    retry_waits: list[float],
) -> None:
    host = DroppingHost(drops=1, answer=status_answer(503, "server busy"))
    notices: list[RetryNotice] = []
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        result = await ask(client, on_retry=notices.append)
    assert QUOTE in result.content
    assert retry_waits == [30.0]
    assert [(n.attempt, n.phase, n.what) for n in notices] == [
        (1, "waiting", "the model host answered HTTP 503"),
        (1, "sent", "the model host answered HTTP 503"),
    ]


async def test_a_5xx_on_every_retry_is_raised_with_its_retries_named(
    retry_waits: list[float],
) -> None:
    host = DroppingHost(drops=9, answer=status_answer(500, "something broke"))
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        with pytest.raises(ModelHostServerError) as raised:
            await ask(client)
    assert host.chat_requests == 4
    assert raised.value.retries == 3
    assert "retried 3 time(s) over 7 min 30 s" in raised.value.summary


@pytest.mark.parametrize(
    "error",
    [
        lambda request: httpx.ConnectError("connection refused", request=request),
        lambda request: httpx.ReadError("connection reset by peer", request=request),
        lambda request: httpx.ConnectTimeout("connect timed out", request=request),
    ],
    ids=["refused", "reset", "connect-timeout"],
)
async def test_a_connection_that_never_answered_is_retried(
    error: Callable[[httpx.Request], Exception], retry_waits: list[float]
) -> None:
    host = DroppingHost(drops=1, error=error)
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        await ask(client)
    assert host.chat_requests == 2 and retry_waits == [30.0]


async def test_a_read_timeout_is_raised_at_once_as_a_timeout(retry_waits: list[float]) -> None:
    host = DroppingHost(drops=1, error=lambda r: httpx.ReadTimeout("timed out", request=r))
    async with OllamaClient(
        recordings.EXAMPLE_ENDPOINT, transport=host.transport(), timeout=120.0
    ) as client:
        with pytest.raises(ModelHostTimeoutError) as raised:
            await ask(client)
    assert not isinstance(raised.value, ModelHostConnectionError)
    assert raised.value.retries == 0 and retry_waits == []
    assert "did not answer in time (the limit is 2 min)" in raised.value.summary
    assert "Nothing answered" not in raised.value.remedy


async def test_a_4xx_is_raised_at_once(retry_waits: list[float]) -> None:
    host = DroppingHost(drops=1, answer=status_answer(400, f'"{MODEL}" does not support thinking'))
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        with pytest.raises(ModelThinkingUnsupportedError):
            await ask(client)
    assert host.chat_requests == 1 and retry_waits == []


async def test_discovery_is_not_retried(retry_waits: list[float]) -> None:
    """The settings screen's health check fails in seconds, as item 72 kept it."""
    transport = recordings.raising_transport(httpx.ConnectError("connection refused"))
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=transport) as client:
        with pytest.raises(ModelHostConnectionError):
            await client.version()
    assert retry_waits == []


def test_a_step_without_a_retry_reads_as_before() -> None:
    step = CourseStep.read(
        {"stage": "extract", "row": 2, "rows": 3, "passage": 1, "passages": 5, "retry": None},
        running=True,
    )
    assert step is not None
    assert step.text() == "Row 2 of 3, passage 1 of 5; 0 of about 0 model call(s) made."


def test_the_run_page_says_a_course_is_waiting_to_retry(app_client: TestClient) -> None:
    """The step (item 70) a running course shows while its call waits, in the page's words."""
    store: RunStore = app_client.app.state.store  # type: ignore[attr-defined]
    run_id = create_batch_run(store, [COURSE], rubric_pack=DEFAULT_RUBRIC_PACK)
    course = store.get_run(run_id).courses[0]  # type: ignore[union-attr]
    store.set_run_status(run_id, RunStatus.RUNNING)
    store.set_course_status(course.id, RunStatus.RUNNING, stage="extract")
    store.set_course_progress(
        course.id,
        {
            "stage": "extract",
            "model": MODEL,
            "row": 4,
            "rows": 12,
            "passage": 31,
            "passages": 142,
            "calls": 612,
            "calls_expected": 1704,
            "median_call_ms": 19000.0,
            "timed_calls": 612,
            "retry": {
                "phase": "waiting",
                "attempt": 2,
                "retries": 3,
                "wait_seconds": 120.0,
                "what": "the model host refused or dropped the connection (it may be restarting)",
                "error_type": "ModelHostConnectionError",
            },
        },
    )
    words = text_of(section(app_client.get(f"/runs/{run_id}").text, "course-1"))
    assert (
        "Row 4 of 12, passage 31 of 142; 612 of about 1,704 model call(s) made. Waiting 2 min to "
        "retry a model call (retry 2 of 3): the model host refused or dropped the connection (it "
        "may be restarting)."
    ) in words
    step = app_client.get(f"/api/runs/{run_id}").json()["courses"][0]["step"]
    assert step["retry"]["attempt"] == 2 and "Waiting 2 min" in step["text"]
