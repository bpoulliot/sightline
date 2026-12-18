"""Item 70: each course's current step, and an estimated progress indicator, on the run page.

What the item asks for, and where each is held here:

- the extract stage records row, passage, calls made and the running median call time **in the
  store as it goes**, so a restart keeps it: a real :class:`ReviewPipeline` killed part-way through
  extract, the store reopened, the step read back (and the estimate a resumed course starts from);
- the page and ``GET /api/runs/{id}`` show it, and the acquire stage shows its step as counts;
- the estimate is **this run's own** — never another run's timings, never another model's;
- **no bar** on a finished run, the run list, a review or a report; asserted as absence in the
  rendered HTML, beside a running run's page that does carry one, so the absence is not vacuous;
- the bar has an accessible name and a text equivalent, and is one colour whatever its length;
- the register lint reads the new strings.

Nothing reaches Canvas or a model host: the course is synthetic, the model host is item 09's
recorded one, and Canvas is the recorded ``course-acquisition`` fixture.
"""

# A fixture imported by name is redefined by every test that takes it as a parameter.
# ruff: noqa: F811
from __future__ import annotations

import asyncio
import itertools
import json
import re
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import detector_fixtures as fx
import ollama_recordings as recordings
from canvas_recordings import EXAMPLE_BASE_URL, FAKE_TOKEN, load
from sightline.acquire import CourseAcquisition
from sightline.batch import (
    BatchRunner,
    CourseWork,
    ReviewPipeline,
    Stage,
    StageOutcome,
    create_batch_run,
    pipeline_factory,
    progress_of,
)
from sightline.batch.steps import CourseStep, ExtractSteps, StoreSteps, duration
from sightline.canvas.client import CanvasClient
from sightline.extract import runner as extract_runner
from sightline.llm.client import OllamaClient
from sightline.models import RunStatus
from sightline.paths import DataPaths
from sightline.report import build_report, parse_review, to_html
from sightline.rubric.shipped import shipped_pack
from sightline.store import RunStore
from sightline.summary.draft import SYSTEM_PROMPT as SUMMARY_PROMPT
from sightline.voice.lint import default_register
from test_answer_store import unscoped_pack
from test_rubric_screens import lint_register
from test_run_screens import (  # noqa: F401  (``client`` is a fixture)
    COURSE,
    SAMPLE_REVIEW,
    TestClient,
    client,
    configure_everything,
    run_id_of,
    section,
    start,
    store_of,
    text_of,
    use_pipeline,
    wait_for,
)

MODEL = "llama3.1:8b"
OTHER_MODEL = "qwen4:35b-a3b-q4_K_M"
PACK = "uccs-oscqr-rsi"


SYLLABUS = (
    "<h2>Course policies</h2>"
    "<p>Late work loses 10% per day, to a maximum of three days.</p>"
    "<p>I reply to email within 24 hours on weekdays.</p>"
)
WAIT_SECONDS = 30.0


@pytest.fixture
def store(paths: DataPaths) -> Iterator[RunStore]:
    opened = RunStore.open(paths)
    yield opened
    opened.dispose()


class StaticSource:
    """A course that is already normalized, so the test stays off the acquisition layer."""

    def __init__(self, document: Any) -> None:
        self.document = document

    async def acquire(self, _reference: str) -> tuple[Any, str]:
        return self.document, "3 artifact(s) read from a fixture."


class TickingClock:
    """``time.perf_counter`` for the extraction loop alone: each reading is ``step`` seconds on.

    A call's latency is two readings apart, so every call measures exactly ``step`` seconds and
    the median is a number the test can state.
    """

    def __init__(self, step: float) -> None:
        self._ticks = itertools.count()
        self.step = step

    def perf_counter(self) -> float:
        return next(self._ticks) * self.step


class KilledHost(recordings.FakeHost):
    """Answers ``answer`` chat calls with a verifiable quote, then is killed mid-call.

    The kill is a ``CancelledError``, which is what a shutdown does to the run's task.
    """

    def __init__(self, base: recordings.FakeHost, *, answer: int | None) -> None:
        super().__init__(show=base.show, tags=base.tags)
        body = json.dumps({"findings": [{"quote": "Late work loses 10% per day", "location": "S"}]})
        self.chat_responses = [recordings.chat_response(MODEL, body)]
        self.answer = answer

    def _handle(self, request: Any) -> Any:
        if (
            self.answer is not None
            and request.url.path == "/api/chat"
            and len(self.chat_payloads()) >= self.answer
        ):
            raise asyncio.CancelledError
        return super()._handle(request)


def extract_payload(**overrides: Any) -> dict[str, Any]:
    payload = {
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
    }
    payload.update(overrides)
    return payload


# -- recorded as it goes, and kept across a restart ------------------------------------------------


async def test_the_extract_step_is_recorded_as_it_goes_and_read_back_after_a_restart(
    paths: DataPaths, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(extract_runner, "time", TickingClock(2.0))
    store = RunStore.open(paths)
    run_id = create_batch_run(store, ["fixture"], rubric_pack=PACK)
    document = fx.course(syllabus=fx.syllabus(SYLLABUS))
    host = KilledHost(recordings.only([MODEL]), answer=4)

    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as model:
        pipeline = ReviewPipeline(
            source=StaticSource(document), pack=unscoped_pack(PACK), client=model, model=MODEL
        )
        with pytest.raises(asyncio.CancelledError):
            await BatchRunner(store, paths, pipeline_factory(pipeline)).execute(run_id)
    store.dispose()

    # The restart: a new store over the same file, recovering what the dead process left.
    restarted = RunStore.open(paths)
    try:
        restarted.recover_interrupted()
        progress = progress_of(restarted, run_id)
        assert progress is not None
        course = progress.courses[0]
        assert course.status is RunStatus.INTERRUPTED
        step = course.step
        assert step is not None, "the step the killed attempt reached is gone"
        recorded = step.payload
        assert recorded["stage"] == "extract"
        assert recorded["model"] == MODEL
        # The fifth call is the one the kill landed in: its row and passage are where it stopped.
        assert recorded["passages"] >= 1 and recorded["rows"] * recorded["passages"] >= 5
        assert (recorded["row"] - 1) * recorded["passages"] + recorded["passage"] == 5
        assert recorded["calls"] == 4
        assert recorded["calls_expected"] == recorded["rows"] * recorded["passages"]
        assert recorded["median_call_ms"] == 2000.0
        assert recorded["timed_calls"] == 4
        # Where it stopped, as counts: no estimate and no bar for a course that is not running.
        assert step.text().startswith(f"Row {recorded['row']} of {recorded['rows']}, passage ")
        assert f"4 of about {recorded['calls_expected']:,} model call(s) made" in step.text()
        assert step.estimate() is None and step.bar() is None
        assert progress.to_dict()["courses"][0]["step"]["calls"] == 4
        assert restarted.call_times(run_id, MODEL) == [2000.0] * 4

        # A resumed course starts its estimate from the calls the cut-short attempt made.
        course_id = course.course_id
        seeded = ExtractSteps(
            StoreSteps(restarted, run_id, course_id), model=MODEL, rows=2, passages=3
        )
        seeded.row_started(1)
        again = restarted.get_course(course_id)
        assert again is not None and again.progress is not None
        assert again.progress["timed_calls"] == 4
        assert again.progress["median_call_ms"] == 2000.0
        assert again.progress["calls"] == 0
    finally:
        restarted.dispose()


async def test_a_resumed_course_starts_its_step_again(
    paths: DataPaths, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The kept step says where the attempt stopped until the course starts again, then resets."""
    monkeypatch.setattr(extract_runner, "time", TickingClock(1.0))
    store = RunStore.open(paths)
    try:
        run_id = create_batch_run(store, ["fixture"], rubric_pack=PACK)
        document = fx.course(syllabus=fx.syllabus(SYLLABUS))
        killed = KilledHost(recordings.only([MODEL]), answer=2)
        async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=killed.transport()) as m:
            pipeline = ReviewPipeline(
                source=StaticSource(document), pack=shipped_pack(PACK), client=m, model=MODEL
            )
            with pytest.raises(asyncio.CancelledError):
                await BatchRunner(store, paths, pipeline_factory(pipeline)).execute(run_id)
        store.recover_interrupted()

        whole = KilledHost(recordings.only([MODEL]), answer=None)
        async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=whole.transport()) as m:
            pipeline = ReviewPipeline(
                source=StaticSource(document), pack=shipped_pack(PACK), client=m, model=MODEL
            )
            summary = await BatchRunner(store, paths, pipeline_factory(pipeline)).execute(run_id)

        assert RunStatus(summary.status) is RunStatus.SUCCEEDED
        course = store.get_run(run_id).courses[0]  # type: ignore[union-attr]
        assert course.progress is not None
        # The last step is the summarize stage's (item 97), counting this attempt's summary calls.
        row_pass = [
            payload
            for payload in whole.chat_payloads()
            if payload["messages"][0]["content"] != SUMMARY_PROMPT
        ]
        summaries = len(whole.chat_payloads()) - len(row_pass)
        assert course.progress["stage"] == "summarize"
        assert course.progress["calls"] == summaries > 0
        (extracted,) = [
            event
            for event in store.events_in_order(run_id)
            if event.event == "stage_finished" and event.stage == "extract"
        ]
        # This attempt's own count, not the killed attempt's added to it.
        assert (extracted.data or {})["calls"] == len(row_pass)
        # Both attempts' row-pass calls are this run's, so both are in its median; a summary call
        # is not a row-pass call, and is not among them.
        assert len(store.call_times(run_id, MODEL)) == 2 + len(row_pass)
        # A finished course shows no step: its stage table says what happened.
        progress = progress_of(store, run_id)
        assert progress is not None and progress.courses[0].step is None
    finally:
        store.dispose()


# -- the estimate is this run's own ----------------------------------------------------------------


def test_the_estimate_never_reads_another_runs_timings(store: RunStore) -> None:
    slow = create_batch_run(store, ["slow"], rubric_pack=PACK)
    this = create_batch_run(store, ["this"], rubric_pack=PACK)
    for _ in range(9):
        store.record_call_time(slow, MODEL, 600_000.0)
    for _ in range(5):
        store.record_call_time(this, OTHER_MODEL, 900_000.0)
    for _ in range(3):
        store.record_call_time(this, MODEL, 2_000.0)

    assert store.call_times(this, MODEL) == [2_000.0] * 3
    assert store.call_times(slow, OTHER_MODEL) == []

    course = store.get_run(this).courses[0]  # type: ignore[union-attr]
    store.set_course_status(course.id, RunStatus.RUNNING, stage="extract")
    steps = ExtractSteps(StoreSteps(store, this, course.id), model=MODEL, rows=2, passages=5)
    steps.row_started(1)
    steps.passage_started(1)
    steps.call_made(4_000.0)

    progress = progress_of(store, this)
    assert progress is not None
    step = progress.courses[0].step
    assert step is not None
    estimate = step.estimate()
    assert estimate is not None
    # 2000, 2000, 2000, 4000: this run's calls on this model, and no other run's or model's.
    assert estimate.median_ms == 2_000.0
    assert estimate.timed_calls == 4
    assert estimate.calls_left == 9
    assert estimate.seconds_left == 18
    assert estimate.text().startswith("Estimate:")
    assert progress.to_dict()["courses"][0]["step"]["estimate"]["seconds_left"] == 18


def test_a_run_with_no_calls_of_its_own_has_no_estimate_whatever_other_runs_did(
    store: RunStore,
) -> None:
    other = create_batch_run(store, ["other"], rubric_pack=PACK)
    this = create_batch_run(store, ["this"], rubric_pack=PACK)
    for _ in range(20):
        store.record_call_time(other, MODEL, 19_000.0)
    course = store.get_run(this).courses[0]  # type: ignore[union-attr]
    store.set_course_status(course.id, RunStatus.RUNNING, stage="extract")
    steps = ExtractSteps(StoreSteps(store, this, course.id), model=MODEL, rows=3, passages=4)
    steps.row_started(1)
    steps.passage_started(1)

    step = progress_of(store, this).courses[0].step  # type: ignore[union-attr]
    assert step is not None
    assert step.payload["median_call_ms"] is None
    assert step.payload["timed_calls"] == 0
    assert step.estimate() is None
    assert step.no_estimate() is not None
    # The bar is still the counts it is drawn from: 0 of about 12 calls.
    bar = step.bar()
    assert bar is not None and (bar.value, bar.max) == (0, 12)


def test_a_run_resumed_on_another_model_starts_its_estimate_again(store: RunStore) -> None:
    run_id = create_batch_run(store, ["one"], rubric_pack=PACK)
    course = store.get_run(run_id).courses[0]  # type: ignore[union-attr]
    for _ in range(6):
        store.record_call_time(run_id, OTHER_MODEL, 50_000.0)
    steps = ExtractSteps(StoreSteps(store, run_id, course.id), model=MODEL, rows=1, passages=2)
    steps.row_started(1)
    recorded = store.get_course(course.id).progress  # type: ignore[union-attr]
    assert recorded["timed_calls"] == 0 and recorded["median_call_ms"] is None


def test_a_step_that_cannot_be_written_does_not_stop_the_work(store: RunStore) -> None:
    """Progress is advisory: a store that refuses the write is logged, never raised."""
    steps = StoreSteps(store, "no-such-run", "no-such-course")
    steps.step({"stage": "extract"})
    steps.call_made(MODEL, 1.0)
    assert steps.call_times(MODEL) == []


def test_the_duration_reads_in_the_units_a_person_uses() -> None:
    assert duration(19) == "19 s"
    assert duration(12 * 60) == "12 min"
    assert duration(5 * 3600 + 40 * 60) == "5 h 40 min"
    assert duration(2 * 3600) == "2 h"
    assert duration(-3) == "0 s"


def test_the_estimate_line_matches_the_items_example() -> None:
    step = CourseStep.read(extract_payload(calls=612, median_call_ms=19_000.0), running=True)
    assert step is not None
    assert step.text() == ("Row 4 of 12, passage 31 of 142; 612 of about 1,704 model call(s) made.")
    estimate = step.estimate()
    assert estimate is not None
    # 1,092 calls left at 19 s is 20,748 s: 5 h 46 min.
    assert estimate.seconds_left == 20_748
    assert "about 5 h 46 min left in this stage" in estimate.text()
    assert "19 s" in estimate.text() and MODEL in estimate.text()


# -- acquire shows its step as counts --------------------------------------------------------------


async def test_acquisition_reports_the_pages_it_has_read(paths: DataPaths) -> None:
    recording = load("course-acquisition")
    seen: list[dict[str, Any]] = []
    async with CanvasClient(
        EXAMPLE_BASE_URL, FAKE_TOKEN, transport=recording.transport()
    ) as canvas:
        result = await CourseAcquisition(canvas, paths, request_export=False).acquire(
            "4411", include_export=False, on_step=lambda step: seen.append(dict(step))
        )
    pages = [step for step in seen if step["step"] == "pages"]
    assert pages, seen
    total = pages[0]["of"]
    assert total == len(result.document.pages)
    assert [step["read"] for step in pages] == list(range(total + 1))
    assert all(step["of"] == total for step in pages)
    # Counts only: nothing that names the course or the host.
    assert EXAMPLE_BASE_URL not in json.dumps(seen)


async def test_the_export_wait_is_reported_as_checks_and_seconds(
    paths: DataPaths, instant_pacing: Any
) -> None:
    recording = load("export-requested")
    seen: list[dict[str, Any]] = []
    async with CanvasClient(
        EXAMPLE_BASE_URL, FAKE_TOKEN, transport=recording.transport()
    ) as canvas:
        announced: list[Any] = []
        await CourseAcquisition(
            canvas,
            paths,
            request_export=True,
            on_export_progress=announced.append,
            export_pacing=instant_pacing,
        ).acquire("4414", on_step=lambda step: seen.append(dict(step)))
    exports = [step for step in seen if step["step"] == "export"]
    assert [step["check"] for step in exports] == [p.attempt for p in announced]
    assert len(exports) == 3
    assert all(isinstance(step["seconds"], int) for step in exports)
    rendered = CourseStep.read({"stage": "acquire", **exports[-1]}, running=True)
    assert rendered is not None
    assert rendered.text().startswith("Waiting for Canvas to build the content export: check ")
    assert rendered.bar() is None and rendered.estimate() is None


# -- the page and the API --------------------------------------------------------------------------


class SteppingPipeline:
    """Five stages; extract records three steps through the batch's own recorder, then waits."""

    def __init__(self, gate: threading.Event) -> None:
        self.gate = gate
        self.review_payload = json.loads(SAMPLE_REVIEW.read_text(encoding="utf-8"))

    async def run(self, stage: Stage, work: CourseWork) -> StageOutcome:
        if stage is Stage.EXTRACT:
            assert work.steps is not None, "the batch runner gave the course no step recorder"
            steps = ExtractSteps(work.steps, model=MODEL, rows=3, passages=10)
            steps.row_started(2)
            steps.passage_started(4)
            steps.call_made(19_000.0)
            steps.passage_started(5)
            while not self.gate.is_set():
                await asyncio.sleep(0.01)
        return work.record(
            StageOutcome(stage=stage, examined=2, statement=f"{stage.title}: 2 examined.")
        )

    def review(self, _work: CourseWork) -> dict[str, Any]:
        return self.review_payload


def wait_for_step(client: TestClient, run_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        payload = client.get(f"/api/runs/{run_id}").json()
        step = payload["courses"][0].get("step")
        if step and step.get("passage") == 5:
            return payload
        if time.monotonic() > deadline:
            raise AssertionError(f"no step recorded: {json.dumps(payload)[:1500]}")
        time.sleep(0.02)


PROGRESS_TAG = re.compile(r"<progress\b[^>]*>(.*?)</progress>", re.S)


def assert_no_bar(html: str, where: str) -> None:
    assert "<progress" not in html, where
    assert "progressbar" not in html, where
    assert "Estimated progress" not in html, where
    assert "Estimate:" not in html, where


@pytest.fixture
def stepping(client: TestClient) -> Iterator[tuple[TestClient, str, threading.Event]]:
    configure_everything(client)
    gate = threading.Event()
    use_pipeline(client, SteppingPipeline(gate))  # type: ignore[arg-type]
    run_id = run_id_of(start(client, COURSE))
    try:
        yield client, run_id, gate
    finally:
        gate.set()


def test_a_running_course_shows_its_step_an_estimate_and_one_labelled_bar(
    stepping: tuple[TestClient, str, threading.Event],
) -> None:
    client, run_id, gate = stepping
    payload = wait_for_step(client, run_id)
    step = payload["courses"][0]["step"]
    assert step["row"] == 2 and step["rows"] == 3
    assert step["passage"] == 5 and step["passages"] == 10
    assert step["calls"] == 1 and step["calls_expected"] == 30
    assert step["median_call_ms"] == 19_000.0
    assert step["text"] == "Row 2 of 3, passage 5 of 10; 1 of about 30 model call(s) made."
    assert step["estimate"]["seconds_left"] == 29 * 19

    page = client.get(f"/runs/{run_id}").text
    course = section(page, "course-1")
    words = text_of(course)
    assert step["text"] in words
    assert "Estimate: at the median call time so far (19 s" in words
    assert "about 9 min left in this stage" in words

    bars = PROGRESS_TAG.findall(course)
    assert len(bars) == 1, "one bar, on the running course"
    tag = re.search(r"<progress\b[^>]*>", course).group(0)  # type: ignore[union-attr]
    # An accessible name (its label), a text equivalent (the counts), and the counts it draws.
    bar_id = re.search(r'id="([^"]+)"', tag).group(1)  # type: ignore[union-attr]
    label = re.search(rf'<label for="{bar_id}">([^<]+)</label>', course)
    assert label and "Estimated progress" in label.group(1)
    assert 'value="1"' in tag and 'max="30"' in tag
    assert 'aria-valuetext="1 of about 30 model call(s) made (an estimate)"' in tag
    described = re.search(r'aria-describedby="([^"]+)"', tag).group(1)  # type: ignore[union-attr]
    assert f'id="{described}"' in course
    assert "1 of about 30 model call(s) made" in text_of(bars[0])
    # Not coloured by how far along it is: no state class, no inline style, no data-driven colour.
    assert "class=" not in tag and "style=" not in tag

    gate.set()
    finished = wait_for(client, run_id)
    assert finished["status"] == "succeeded"
    assert finished["courses"][0]["step"] is None


def test_no_bar_on_a_finished_run_the_run_list_a_review_or_a_report(
    stepping: tuple[TestClient, str, threading.Event],
) -> None:
    client, run_id, gate = stepping
    wait_for_step(client, run_id)
    assert "<progress" in client.get(f"/runs/{run_id}").text  # the control: it can render one
    gate.set()
    payload = wait_for(client, run_id)
    assert payload["status"] == "succeeded"
    course_id = payload["courses"][0]["course_id"]
    # The course keeps the step it recorded; nothing that renders a finished course draws it.
    kept = store_of(client).get_course(course_id)
    assert kept is not None and kept.progress is not None and kept.progress["calls"] == 1

    assert_no_bar(client.get(f"/runs/{run_id}").text, "finished run page")
    assert_no_bar(client.get("/runs").text, "run list")
    review = client.get(f"/review/{course_id}")
    assert review.status_code == 200
    assert_no_bar(review.text, "review index")
    category = re.search(rf'href="(/review/{course_id}/[^"#?]+)"', review.text)
    assert category, "the review index links to no category"
    assert_no_bar(client.get(category.group(1)).text, "review category")

    report = build_report(
        parse_review(SAMPLE_REVIEW.read_text(encoding="utf-8")),
        created=datetime(2026, 12, 15, tzinfo=UTC),
    )
    assert_no_bar(to_html(report), "report")


def test_an_interrupted_course_says_where_it_stopped_with_no_estimate_and_no_bar(
    client: TestClient,
) -> None:
    store = store_of(client)
    run_id = create_batch_run(store, [COURSE], rubric_pack=PACK)
    course = store.get_run(run_id).courses[0]  # type: ignore[union-attr]
    store.set_run_status(run_id, RunStatus.INTERRUPTED)
    store.set_course_status(course.id, RunStatus.INTERRUPTED, stage="extract")
    store.set_course_progress(course.id, extract_payload())

    page = client.get(f"/runs/{run_id}").text
    words = text_of(section(page, "course-1"))
    assert "Stopped at: Row 4 of 12, passage 31 of 142; 612 of about 1,704" in words
    assert_no_bar(page, "interrupted run")
    assert client.get(f"/api/runs/{run_id}").json()["courses"][0]["step"]["estimate"] is None


def test_a_step_from_an_earlier_stage_is_not_shown_as_where_the_course_is(
    store: RunStore,
) -> None:
    run_id = create_batch_run(store, ["one"], rubric_pack=PACK)
    course = store.get_run(run_id).courses[0]  # type: ignore[union-attr]
    store.set_course_status(course.id, RunStatus.RUNNING, stage="detect")
    store.set_course_progress(course.id, {"stage": "acquire", "step": "pages", "read": 7, "of": 7})
    assert progress_of(store, run_id).courses[0].step is None  # type: ignore[union-attr]


@pytest.mark.parametrize("status", [RunStatus.SUCCEEDED, RunStatus.FAILED])
def test_a_finished_course_shows_no_step_even_in_the_stage_it_recorded(
    store: RunStore, status: RunStatus
) -> None:
    run_id = create_batch_run(store, ["one"], rubric_pack=PACK)
    course = store.get_run(run_id).courses[0]  # type: ignore[union-attr]
    store.set_course_status(course.id, status, stage="extract")
    store.set_course_progress(course.id, extract_payload())
    progress = progress_of(store, run_id)
    assert progress is not None and progress.courses[0].step is None
    assert progress.to_dict()["courses"][0]["step"] is None


def test_the_acquire_step_is_shown_as_counts_with_no_bar(client: TestClient) -> None:
    store = store_of(client)
    run_id = create_batch_run(store, [COURSE], rubric_pack=PACK)
    course = store.get_run(run_id).courses[0]  # type: ignore[union-attr]
    store.set_run_status(run_id, RunStatus.RUNNING)
    store.set_course_status(course.id, RunStatus.RUNNING, stage="acquire")
    store.set_course_progress(
        course.id, {"stage": "acquire", "step": "pages", "read": 12, "of": 40}
    )
    page = client.get(f"/runs/{run_id}").text
    assert "Page bodies read from Canvas: 12 of 40." in text_of(section(page, "course-1"))
    assert "<progress" not in page
    store.set_course_progress(
        course.id, {"stage": "acquire", "step": "export", "check": 3, "seconds": 95}
    )
    page = client.get(f"/runs/{run_id}").text
    assert "Waiting for Canvas to build the content export: check 3, 2 min so far." in text_of(
        section(page, "course-1")
    )
    assert "<progress" not in page


def test_the_bar_is_one_colour_at_every_length(repo_root: Path) -> None:
    """The stylesheet colours the bar from one token, and never by a value or a state."""
    css = (repo_root / "src" / "sightline" / "static" / "app.css").read_text(encoding="utf-8")
    rules = re.findall(r"([^{}]*progress[^{}]*)\{([^}]*)\}", css)
    assert rules, "no rule styles the bar"
    colours = set()
    for selector, body in rules:
        assert "[value" not in selector and "state-" not in selector, selector
        colours.update(re.findall(r"(?:background|color|accent-color):\s*([^;]+);", body))
    assert colours <= {"var(--accent)", "var(--surface)"}, colours


# -- the register lint reads the new strings -------------------------------------------------------


def test_the_register_lint_reads_the_step_estimate_and_bar(
    stepping: tuple[TestClient, str, threading.Event],
) -> None:
    client, run_id, _gate = stepping
    wait_for_step(client, run_id)
    store = store_of(client)
    interrupted = create_batch_run(store, [COURSE], rubric_pack=PACK)
    course = store.get_run(interrupted).courses[0]  # type: ignore[union-attr]
    store.set_run_status(interrupted, RunStatus.INTERRUPTED)
    store.set_course_status(course.id, RunStatus.INTERRUPTED, stage="extract")
    store.set_course_progress(course.id, extract_payload())

    rules = default_register()
    pages = {
        "running": client.get(f"/runs/{run_id}").text,
        "interrupted": client.get(f"/runs/{interrupted}").text,
    }
    for label, html in pages.items():
        assert "Row " in html, label
        assert lint_register(rules, html, []) > 0, label
    # The lint reads what it claims to: the same page with a percentage planted fails it.
    planted = pages["running"].replace("model call(s) made.", "model call(s) made, 3% done.", 1)
    with pytest.raises(AssertionError):
        lint_register(rules, planted, [])
