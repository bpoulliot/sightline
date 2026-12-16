"""One extractor's crash does not take the whole extraction with it (roadmap item 56).

Item 27 found, and fixed, that one detector raising anything unexpected took every other detector
down with it. Item 56 measured the extraction layer for the same shape and found it: a probe
extractor whose quote check raised ``ValueError`` beside the ten shipped extractors over
``examples/sample-course`` left 0 of 11 results, a crashing routed row left 0 of 3, the batch failed
the course at the extract stage with its 37 detector results never written, and the extract CLI
ended in a traceback. These tests are that measurement, kept.

Everything runs on the recorded Ollama transport. No model host, no Canvas.
"""

from __future__ import annotations

import io
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest

import detector_fixtures as fx
import ollama_recordings as recordings
from sightline.acquire.bundle import load_bundle
from sightline.batch import CourseWork, ReviewPipeline, Stage
from sightline.batch.stages import ORDER
from sightline.detect.base import ResultState, Tier
from sightline.extract import base as xbase
from sightline.extract.__main__ import main
from sightline.extract.base import BODY_KINDS, Extractor, ExtractorResult, registry_snapshot
from sightline.extract.extractors import INVENTORY
from sightline.extract.runner import (
    RowExtraction,
    RowExtractor,
    answer_requests,
    run_extractors,
)
from sightline.llm.client import OllamaClient
from sightline.llm.errors import ModelHostUnreachableError
from sightline.logging import configure_logging
from sightline.redaction import register_secret
from sightline.rubric.routing import ExtractionRequest
from sightline.rubric.shipped import shipped_pack
from sightline.rubric.states import Coverage

MODEL = "llama3.1:8b"
PROBE = "E99"

#: In ``examples/sample-course`` (``bodies/untitled-page.html``), so a page-reading extractor
#: verifies it and the comparison below is between results that hold evidence, not empty ones.
SAMPLE_QUOTE = "The recording below covers the same ground as the module 3 slides."
SYLLABUS_QUOTE = "I reply to email within 24 hours on weekdays."
SYLLABUS = (
    "<h2>Course policies</h2>"
    "<p>Late work loses 10% per day, to a maximum of three days.</p>"
    f"<p>{SYLLABUS_QUOTE}</p>"
)
#: What a real crash's message looks like: it quotes the course and names the host.
MESSAGE = f"unexpected text in 'Week 1 Private Notes' near {fx.BASE_URL}/courses/4410/pages/start"


def host(quote: str) -> recordings.FakeHost:
    """A host that answers every call with one quote, so the quote check runs on every passage."""
    fake = recordings.only([MODEL])
    body = json.dumps({"findings": [{"quote": quote, "location": "top"}]})
    fake.chat_responses = [recordings.chat_response(MODEL, body)]
    return fake


def _raise(*_args: Any, **_kwargs: Any) -> Any:
    raise ValueError(MESSAGE)


class _SelectionRaises:
    """``kinds`` that read at class level, as registration reads them, and raise on an instance,
    which is where passage selection reads them."""

    def __get__(self, instance: object, owner: type) -> object:
        if instance is None:
            return BODY_KINDS
        raise ValueError(MESSAGE)


def define_probe(where: str) -> type[Extractor]:
    """Register an extractor that crashes ``where``: in the quote check, or choosing passages."""

    class Probe(Extractor):
        id = PROBE
        title = "A test extractor that raises"
        tier = Tier.B
        collections = ("pages",)
        ask = "Find every sentence."

    if where == "accept":
        # ``accept`` is final at class definition (SPEC §11), so the probe patches it afterwards.
        Probe.accept = _raise  # type: ignore[method-assign]
    elif where == "selection":
        Probe.kinds = _SelectionRaises()  # type: ignore[assignment,misc]
    else:  # pragma: no cover - a typo in a test
        raise AssertionError(where)
    return Probe


@pytest.fixture(autouse=True)
def _keep_the_registry_clean() -> Iterator[None]:
    with registry_snapshot():
        yield


@pytest.fixture
def log_stream() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    configure_logging(level="DEBUG", fmt="json", stream=stream)
    yield stream
    configure_logging(level="INFO", fmt="json")


@pytest.fixture
def sample(repo_root: Path) -> Path:
    return repo_root / "examples" / "sample-course"


def comparable(result: ExtractorResult) -> dict[str, Any]:
    """A result with its wall-clock latencies removed, which differ between any two runs."""
    payload = result.to_dict()
    for call in payload["calls"]:
        call.pop("latency_ms", None)
    return payload


async def extract(document: object, quote: str) -> Any:
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host(quote).transport()) as c:
        return await run_extractors(document, c, MODEL)  # type: ignore[arg-type]


def request(code: str) -> ExtractionRequest:
    return ExtractionRequest(
        criterion=code,
        section="GSOV",
        text=f"A synthetic criterion, {code}.",
        tier=Tier.B,
        coverage=Coverage.NO_DETERMINISTIC_COVERAGE,
        reason="No capability is bound to this row.",
        expects="Passages in the course that bear on this criterion.",
    )


# -- the topic extractors ------------------------------------------------------------------------


@pytest.mark.parametrize("where", ["accept", "selection"])
async def test_every_shipped_extractor_survives_one_that_crashes_beside_it(
    sample: Path, where: str
) -> None:
    """Item 56's measurement. On main before the fix: ``run_extractors`` raised, 0 of 11."""
    document = load_bundle(sample)
    alone = await extract(document, SAMPLE_QUOTE)
    shipped = len(alone.results)
    assert shipped == len(INVENTORY), "every shipped extractor runs"
    assert alone.evidence, "the baseline must hold evidence to compare"

    define_probe(where)
    report = await extract(document, SAMPLE_QUOTE)

    assert len(report.results) == shipped + 1
    others = [comparable(r) for r in report.results if r.extractor != PROBE]
    assert others == [comparable(r) for r in alone.results]
    assert [result.extractor for result in report.crashed] == [PROBE]


async def test_a_crashed_extractor_is_named_and_never_reads_as_no_evidence_found() -> None:
    define_probe("accept")
    report = await extract(fx.course(syllabus=fx.syllabus(SYLLABUS)), SYLLABUS_QUOTE)
    crashed = report.by_extractor(PROBE)

    assert crashed is not None
    assert crashed.state is ResultState.NOT_EXAMINED
    assert crashed.crashed == "ValueError"
    assert crashed.found_nothing is False
    assert crashed.complete is False
    assert crashed.examined == 0
    assert crashed.not_examined_because is not None
    assert crashed.not_examined_because.startswith("This extractor crashed: it raised ValueError")
    assert "test_extract_crash.py:" in crashed.not_examined_because
    assert "(_raise)" in crashed.not_examined_because
    assert "called from sightline/extract/runner.py:" in crashed.not_examined_because
    assert "no evidence found" not in crashed.statement()


async def test_the_summary_names_a_crash_apart_from_the_extractors_that_ran() -> None:
    define_probe("accept")
    report = await extract(fx.course(syllabus=fx.syllabus(SYLLABUS)), SYLLABUS_QUOTE)
    statement = report.statement()
    total = len(report.results)
    # The crashed one is not among those that examined the course.
    assert f"of {total} extractor(s) examined the course" in statement
    assert f"{total} of {total}" not in statement
    assert "1 crashed and could not run (E99)" in statement
    assert statement.index("crashed") < statement.index("model call(s)")


async def test_nothing_a_reviewer_reads_carries_the_exception_message() -> None:
    define_probe("accept")
    report = await extract(fx.course(syllabus=fx.syllabus(SYLLABUS)), SYLLABUS_QUOTE)
    surfaces = report.statement() + json.dumps(report.to_dict())
    # The probe must have fired, or the absences below prove nothing.
    assert [result.extractor for result in report.crashed] == [PROBE]
    assert "unexpected text" not in surfaces
    assert "Week 1 Private Notes" not in surfaces
    assert "canvas.example.edu/courses/4410/pages/start" not in surfaces
    assert "/home/" not in surfaces and "/app/" not in surfaces


async def test_the_log_carries_the_message_and_traceback_scrubbed(
    log_stream: io.StringIO,
) -> None:
    register_secret(fx.BASE_URL)
    define_probe("accept")
    await extract(fx.course(syllabus=fx.syllabus(SYLLABUS)), SYLLABUS_QUOTE)

    events = [json.loads(line) for line in log_stream.getvalue().splitlines() if line.strip()]
    crashes = [event for event in events if event.get("event") == "extractor_crashed"]
    assert len(crashes) == 1
    event = crashes[0]
    assert event["level"] == "error"
    assert event["extractor"] == PROBE
    assert event["error_type"] == "ValueError"
    assert "unexpected text in 'Week 1 Private Notes'" in event["error"]
    assert "Traceback" in event["traceback"]
    assert "canvas.example.edu" not in json.dumps(event)


async def test_a_model_host_condition_still_ends_the_run() -> None:
    """A condition of the run is not a crash of one extractor, and it is never contained."""
    define_probe("accept")
    # The card is read first, so the host fails inside the loop, past the point a crash is caught.
    transport = recordings.raising_transport(httpx.ConnectError("no route"))
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=transport) as client:
        card = await _card()
        with pytest.raises(ModelHostUnreachableError):
            await run_extractors(fx.course(syllabus=fx.syllabus(SYLLABUS)), client, card)


async def _card() -> Any:
    async with OllamaClient(
        recordings.EXAMPLE_ENDPOINT, transport=recordings.only([MODEL]).transport()
    ) as client:
        return await client.card(MODEL)


async def test_an_interrupt_is_not_contained() -> None:
    """Only ``Exception`` is reported as a crash; containing Ctrl-C would make a run unstoppable."""
    probe = define_probe("accept")

    def interrupted(*_args: Any, **_kwargs: Any) -> Any:
        raise KeyboardInterrupt

    probe.accept = interrupted  # type: ignore[method-assign]
    with pytest.raises(KeyboardInterrupt):
        await extract(fx.course(syllabus=fx.syllabus(SYLLABUS)), SYLLABUS_QUOTE)


# -- persistence ---------------------------------------------------------------------------------


async def test_a_crashed_result_round_trips_and_one_stored_before_still_loads() -> None:
    define_probe("accept")
    report = await extract(fx.course(syllabus=fx.syllabus(SYLLABUS)), SYLLABUS_QUOTE)
    crashed = report.by_extractor(PROBE)
    assert crashed is not None

    payload = json.loads(json.dumps(crashed.to_dict()))
    assert payload["crashed"] == "ValueError"
    assert ExtractorResult.from_dict(payload) == crashed

    # Results stored before item 56 carry no such key, and a result that did not crash writes
    # none, so every review already on disk reads the same as before.
    survivor = next(r for r in report.results if r.extractor != PROBE)
    assert "crashed" not in survivor.to_dict()
    assert ExtractorResult.from_dict(survivor.to_dict()).crashed is None
    old = dict(payload)
    del old["crashed"]
    assert ExtractorResult.from_dict(old).crashed is None


# -- routed rows ---------------------------------------------------------------------------------


def crash_on_row(monkeypatch: pytest.MonkeyPatch, target: str) -> None:
    """Make the quote check raise for one routed row and no other."""
    original = RowExtractor.accept

    def accept(self: RowExtractor, finding: Any, passage: Any) -> Any:
        if self.request.criterion == target:
            raise ValueError(MESSAGE)
        return original(self, finding, passage)

    monkeypatch.setattr(RowExtractor, "accept", accept)


async def answer(document: object, codes: list[str]) -> tuple[RowExtraction, ...]:
    transport = host(SAMPLE_QUOTE).transport()
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=transport) as client:
        return await answer_requests(
            [request(code) for code in codes], document, client, MODEL  # type: ignore[arg-type]
        )


async def test_the_other_routed_rows_survive_one_that_crashes(
    sample: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Item 56's measurement for rows. On main before the fix ``answer_requests`` raised: 0 of 3."""
    document = load_bundle(sample)
    codes = ["GSOV 1", "GSOV 2", "GSOV 3"]
    alone = {row.criterion: row for row in await answer(document, codes)}
    assert all(row.result.evidence for row in alone.values())

    target = "GSOV 2"
    crash_on_row(monkeypatch, target)
    rows = await answer(document, codes)

    assert [row.criterion for row in rows] == codes
    crashed = {row.criterion: row for row in rows}[target]
    assert crashed.result.crashed == "ValueError"
    assert crashed.result.state is ResultState.NOT_EXAMINED
    assert crashed.result.found_nothing is False
    for row in rows:
        if row.criterion != target:
            assert comparable(row.result) == comparable(alone[row.criterion].result)
    restored = RowExtraction.from_dict(json.loads(json.dumps(crashed.to_dict())))
    assert restored == crashed


# -- the pipeline stage, and the batch that writes the review ------------------------------------


async def test_the_batch_runs_no_topic_extractor(sample: Path) -> None:
    """Item 67. The batch answers routed rows only: a registered topic extractor is never asked.

    Before item 67 the extract stage ran every registered extractor over the course first and
    wrote the results to a part of the review file no screen or export reads. The probe here
    crashes if it is ever run; the batch must complete, record no topic results, and keep its
    detector results and its row answers.
    """
    from sightline.batch import BundleSource

    define_probe("accept")
    state = CourseWork(reference=str(sample), course_id="course-1", ordinal=0)
    async with OllamaClient(
        recordings.EXAMPLE_ENDPOINT, transport=host(SAMPLE_QUOTE).transport()
    ) as client:
        pipeline = ReviewPipeline(
            source=BundleSource(), pack=shipped_pack("uccs-oscqr-rsi"), client=client, model=MODEL
        )
        outcomes = [await pipeline.run(stage, state) for stage in ORDER]
        review = pipeline.review(state)

    extract_outcome = next(o for o in outcomes if o.stage is Stage.EXTRACT)
    assert PROBE not in extract_outcome.statement
    assert "crashed" not in extract_outcome.detail
    assert extract_outcome.detail["rows_answered"] == len(state.routing.requests)
    assert extract_outcome.detail["calls"] > 0
    assert review["detection"]["results"]
    assert review["extraction"]["topics"] is None
    assert review["extraction"]["rows"]


async def test_a_crashed_routed_row_is_named_in_the_stage_and_not_counted_answered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from test_batch_pipeline import StaticSource

    document = fx.course(syllabus=fx.syllabus(SYLLABUS), pages=[fx.page("week-1", "<p>Hi.</p>")])
    state = CourseWork(reference="fixture", course_id="course-1", ordinal=0)
    async with OllamaClient(
        recordings.EXAMPLE_ENDPOINT, transport=host(SYLLABUS_QUOTE).transport()
    ) as client:
        pipeline = ReviewPipeline(
            source=StaticSource(document),
            pack=shipped_pack("uccs-oscqr-rsi"),
            client=client,
            model=MODEL,
        )
        for stage in ORDER[:3]:
            await pipeline.run(stage, state)
        assert state.routing is not None and state.routing.requests
        target = state.routing.requests[0].criterion
        crash_on_row(monkeypatch, target)
        outcome = await pipeline.run(Stage.EXTRACT, state)

    routed = len(state.routing.requests)
    assert outcome.detail["rows_crashed"] == [target]
    assert outcome.detail["rows_answered"] == routed - 1
    assert f"{routed - 1} routed row(s) answered" in outcome.statement
    assert f"1 crashed and could not run ({target})" in outcome.statement
    assert "unexpected text" not in outcome.statement


# -- the CLI -------------------------------------------------------------------------------------


def test_the_cli_prints_every_result_and_exits_non_zero(
    sample: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """On main before the fix: an uncaught ``ValueError`` and nothing printed."""
    define_probe("accept")
    fake = host(SAMPLE_QUOTE)
    monkeypatch.setattr(
        "sightline.extract.__main__.OllamaClient",
        lambda endpoint, **kwargs: OllamaClient(endpoint, transport=fake.transport(), **kwargs),
    )
    code = main(
        [
            "--bundle",
            str(sample),
            "--model",
            MODEL,
            "--endpoint",
            recordings.EXAMPLE_ENDPOINT,
            "--json",
        ]
    )
    printed = json.loads(capsys.readouterr().out)
    assert code == 1
    assert len(printed["results"]) == len(xbase.registry())
    assert [r["extractor"] for r in printed["results"] if r.get("crashed")] == [PROBE]
    assert "1 crashed and could not run (E99)" in printed["statement"]
