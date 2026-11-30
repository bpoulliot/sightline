"""Item 57: a stage crash reaches a reviewer as its type and code location, never its message.

The batch loop's catch-all fails the course when a stage raises something its own layer did not
contain. The exception's message can quote course content, so — as item 27 set for a detector and
item 56 for an extractor — the course's failure reason (``course.error``, the ``stage_failed``
event's ``summary``, and through both the run page) names the exception type and the
``raised_at`` location. The message and the traceback go to the log, scrubbed at the call site.

The rendered run page is checked in ``tests/test_run_screens.py``
(``test_a_crashed_stage_shows_its_type_and_location_and_never_its_message``).
"""

from __future__ import annotations

import io
import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

import pytest

from sightline.batch import (
    BatchAborted,
    BatchRunner,
    CourseWork,
    Stage,
    StageError,
    StageOutcome,
    create_batch_run,
    pipeline_factory,
)
from sightline.llm.errors import ModelHostUnreachableError
from sightline.logging import configure_logging
from sightline.models import RunStatus
from sightline.paths import DataPaths
from sightline.redaction import register_secret
from sightline.store import RunStore

PACK = "uccs-oscqr-3-1-3"
SENTINEL = "SENTINEL-57-course-text"
#: A registered secret beside the sentinel, so the log shows it was scrubbed, not just written.
SECRET_URL = "https://canvas.example.edu/courses/4410/pages/start"
MESSAGE = f"probe: synthetic crash quoting course text {SENTINEL} from {SECRET_URL}"
#: What ``raised_at`` yields for the probe: a package-relative file, a line, and the function.
LOCATION = re.compile(r"tests/test_stage_crash\.py:\d+ \(_probe_crash\)")
CRASHING_STAGES = (Stage.DETECT, Stage.PROJECT, Stage.SCORE)


def _probe_crash() -> None:
    raise ValueError(MESSAGE)


@pytest.fixture
def store(paths: DataPaths) -> Iterator[RunStore]:
    opened = RunStore.open(paths)
    yield opened
    opened.dispose()


@pytest.fixture
def log_stream() -> Iterator[io.StringIO]:
    stream = io.StringIO()
    configure_logging(level="DEBUG", fmt="json", stream=stream)
    yield stream
    configure_logging(level="INFO", fmt="json")


@dataclass
class ProbePipeline:
    """Every stage succeeds except ``crash_at``, which runs ``raises`` (the probe by default)."""

    crash_at: Stage | None = None
    raises: Any = _probe_crash
    seen: list[Stage] = field(default_factory=list)

    async def run(self, stage: Stage, work: CourseWork) -> StageOutcome:
        self.seen.append(stage)
        if stage is self.crash_at:
            self.raises()
        return work.record(StageOutcome(stage=stage, examined=2, statement=f"{stage.value}: 2."))

    def review(self, work: CourseWork) -> Mapping[str, Any]:
        return {"course": {"reference": work.reference}}


async def _run(
    store: RunStore, paths: DataPaths, pipeline: ProbePipeline, courses: list[str] | None = None
) -> str:
    run_id = create_batch_run(store, courses or ["4410"], rubric_pack=PACK)
    await BatchRunner(store, paths, pipeline_factory(pipeline)).execute(run_id)
    return run_id


def _failed_events(store: RunStore, run_id: str) -> list[dict[str, Any]]:
    return [
        json.loads(event.data) if isinstance(event.data, str) else dict(event.data)
        for event in store.events_in_order(run_id)
        if event.event == "stage_failed"
    ]


def _log_events(stream: io.StringIO, name: str) -> list[dict[str, Any]]:
    events = [json.loads(line) for line in stream.getvalue().splitlines() if line.strip()]
    return [event for event in events if event.get("event") == name]


@pytest.mark.parametrize("stage", CRASHING_STAGES, ids=[stage.value for stage in CRASHING_STAGES])
async def test_a_crash_names_its_type_and_location_and_never_its_message(
    stage: Stage, store: RunStore, paths: DataPaths, log_stream: io.StringIO
) -> None:
    register_secret(SECRET_URL)
    pipeline = ProbePipeline(crash_at=stage)
    run_id = await _run(store, paths, pipeline)

    # The probe must have fired, or the absences below prove nothing.
    assert pipeline.seen[-1] is stage
    run = store.get_run(run_id)
    assert run is not None
    (course,) = run.courses
    assert RunStatus(course.status) is RunStatus.FAILED
    assert course.stage == stage.value
    (event,) = _failed_events(store, run_id)

    for surface in (course.error or "", event["summary"], json.dumps(event)):
        assert SENTINEL not in surface
        assert "probe: synthetic crash" not in surface
        assert "canvas.example.edu" not in surface
        assert "/home/" not in surface and "/app/" not in surface and "/tmp/" not in surface
    summary = event["summary"]
    assert summary.startswith(f"The {stage.value} stage stopped with an unexpected ValueError, ")
    assert LOCATION.search(summary), summary
    assert summary in (course.error or "")
    assert "message and traceback are in the run log" in (course.error or "")

    # The message and the traceback are in the log, scrubbed at the call site.
    (crash,) = _log_events(log_stream, "stage_crashed")
    assert crash["level"] == "error"
    assert crash["stage"] == stage.value
    assert crash["error_type"] == "ValueError"
    assert LOCATION.search(crash["raised_at"])
    assert SENTINEL in crash["error"]
    assert "Traceback" in crash["traceback"] and SENTINEL in crash["traceback"]
    assert "canvas.example.edu" not in json.dumps(crash)


async def test_the_next_course_still_runs_after_a_crash(store: RunStore, paths: DataPaths) -> None:
    """Containment is unchanged: the crash costs one course, not the batch."""

    @dataclass
    class FirstCourseCrashes(ProbePipeline):
        async def run(self, stage: Stage, work: CourseWork) -> StageOutcome:
            if work.reference == "one" and stage is Stage.PROJECT:
                _probe_crash()
            return await ProbePipeline.run(self, stage, work)

    run_id = await _run(store, paths, FirstCourseCrashes(), ["one", "two"])
    run = store.get_run(run_id)
    assert run is not None and RunStatus(run.status) is RunStatus.PARTIAL
    statuses = [RunStatus(c.status) for c in sorted(run.courses, key=lambda c: c.ordinal)]
    assert statuses == [RunStatus.FAILED, RunStatus.SUCCEEDED]


async def test_a_stage_error_reason_is_byte_identical(
    store: RunStore, paths: DataPaths, log_stream: io.StringIO
) -> None:
    """A StageError's reason is composed, not quoted, so it is stored exactly as before."""

    def refuse() -> None:
        raise StageError(
            Stage.DETECT,
            "The detectors could not open the course's documents.",
            remedy="Re-export the course from Canvas and start the run again.",
        )

    run_id = await _run(store, paths, ProbePipeline(crash_at=Stage.DETECT, raises=refuse))
    run = store.get_run(run_id)
    assert run is not None
    assert run.courses[0].error == (
        "The detectors could not open the course's documents. "
        "Re-export the course from Canvas and start the run again."
    )
    (event,) = _failed_events(store, run_id)
    assert event["summary"] == "The detectors could not open the course's documents."
    assert event["remedy"] == "Re-export the course from Canvas and start the run again."
    assert _log_events(log_stream, "stage_crashed") == []


async def test_a_model_host_condition_still_stops_the_batch(
    store: RunStore, paths: DataPaths, log_stream: io.StringIO
) -> None:
    """The pipeline turns a ModelHostError into BatchAborted; that is not a crash and not caught."""

    def host_gone() -> None:
        try:
            raise ModelHostUnreachableError("The model host did not answer.")
        except ModelHostUnreachableError as exc:
            raise BatchAborted(
                f"The model host stopped answering. {exc.summary}", stage=Stage.EXTRACT
            ) from exc

    pipeline = ProbePipeline(crash_at=Stage.EXTRACT, raises=host_gone)
    run_id = await _run(store, paths, pipeline, ["one", "two"])
    run = store.get_run(run_id)
    assert run is not None and RunStatus(run.status) is RunStatus.INTERRUPTED
    statuses = [RunStatus(c.status) for c in sorted(run.courses, key=lambda c: c.ordinal)]
    assert statuses[0] is RunStatus.INTERRUPTED
    assert _failed_events(store, run_id) == []
    assert _log_events(log_stream, "stage_crashed") == []


async def test_ctrl_c_is_not_contained(store: RunStore, paths: DataPaths) -> None:
    """BaseException is not a course's fault and is never turned into a failure reason."""

    def interrupt() -> None:
        raise KeyboardInterrupt

    run_id = create_batch_run(store, ["4410"], rubric_pack=PACK)
    runner = BatchRunner(
        store, paths, pipeline_factory(ProbePipeline(crash_at=Stage.DETECT, raises=interrupt))
    )
    with pytest.raises(KeyboardInterrupt):
        await runner.execute(run_id)
    run = store.get_run(run_id)
    assert run is not None
    assert RunStatus(run.courses[0].status) is not RunStatus.FAILED
    assert run.courses[0].error is None


def test_a_reason_stored_before_this_still_loads(store: RunStore) -> None:
    """A course failed by an earlier build keeps the reason it was stored with."""
    run_id = create_batch_run(store, ["4410"], rubric_pack=PACK)
    run = store.get_run(run_id)
    assert run is not None
    old = (
        "The project stage stopped with an unexpected ValueError: odd markup This is a fault in "
        "Sightline rather than in the course. The run log carries the stage and the error type."
    )
    store.set_course_status(run.courses[0].id, RunStatus.FAILED, stage="project", error=old)
    reread = store.get_run(run_id)
    assert reread is not None and reread.courses[0].error == old
