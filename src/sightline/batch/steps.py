"""Where a course is inside its stage, and an estimate of what is left (roadmap item 70).

During the pilot's first run the run page said *In stage: Extract* for an hour and nothing else;
how far along it was could be read only from the container's logs. So each stage that takes long
enough to watch records its **step** in the run store as it goes, as counts:

- **acquire**: page bodies read of pages to read, then — when Sightline asked Canvas for an export
  — each check while Canvas builds it, and how long it has waited;
- **extract**: the routed row and the passage within it, the model calls made of the calls the
  project stage expected, and the median time of the calls this run has made on this model; and,
  while a call the host dropped or answered with a 5xx is waiting to be sent again, which retry
  of how many and how long the wait is (item 83); and the calls answered from item 80's answer
  store, counted apart from the calls made.
- **summarize** (item 97): the criterion of how many, the summaries drafted and refused so far,
  the answers that could not be read, the criteria with nothing to summarise, and the model calls
  made and reused; and a retry, as in extract. No bar and no estimate: its calls are not the row
  pass's, so they are never added to the run's call times either.

Detect, project and score run without yielding to anything, so no page request could be served
while they are part-way through; they show as the stage running and then its statement, which is
the step they have.

**The estimate is this run's own, and only this run's.** It is the calls left times the median of
the calls *this run* made *on this model* (:meth:`sightline.store.RunStore.call_times` takes both
keys): never another run's pace, never another model's, so the run before a slow one, or the same
run resumed on another model, cannot move it. It is labelled an estimate wherever it is shown, and
it is shown only while the course is running. It describes the work, never the course.

**A reused answer is counted apart (item 80).** A call answered from the answer store took no host
time, so it never enters the median, and it is never counted among the calls *made*: the step
records it as ``reused``. It is work done all the same, so it counts toward the calls the estimate
says are left and toward the bar, and the text names both counts.

**A passage that took an earlier passage's answer for the same text is counted apart too (item
81).** No call was made for it either, so it is recorded as ``shared``, never timed, and counts
toward the work done like a reused answer; the text names it in its own words.

The bar the run page draws is the same two counts the text states — calls made, of calls expected
— and it is drawn only beside them, only for a running course in the extract stage (SPEC §09, as
amended by item 70). A review, a report and a finished run never carry one.

Writing a step is advisory. :class:`StoreSteps` logs and drops whatever the store raises, so a step
that could not be written never fails a course or reads a row as crashed.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any, Protocol

from ..llm.client import RetryNotice
from ..logging import get_logger
from ..store import RunStore
from .stages import Stage

log = get_logger("sightline.batch.steps")


class StepRecorder(Protocol):
    """Where a course's steps and its run's call times go. The batch's is :class:`StoreSteps`."""

    def step(self, payload: Mapping[str, Any]) -> None: ...

    def call_made(self, model: str, latency_ms: float) -> None: ...

    def call_times(self, model: str) -> list[float]: ...


@dataclass(frozen=True, slots=True)
class StoreSteps:
    """A :class:`StepRecorder` over the run store, for one course of one run."""

    store: RunStore
    run_id: str
    course_id: str

    def step(self, payload: Mapping[str, Any]) -> None:
        try:
            self.store.set_course_progress(self.course_id, dict(payload))
        except Exception as exc:  # noqa: BLE001 - advisory; see the module docstring
            log.warning("step_not_recorded", course_id=self.course_id, error=type(exc).__name__)

    def call_made(self, model: str, latency_ms: float) -> None:
        try:
            self.store.record_call_time(self.run_id, model, latency_ms, course_id=self.course_id)
        except Exception as exc:  # noqa: BLE001 - advisory; see the module docstring
            log.warning(
                "call_time_not_recorded", course_id=self.course_id, error=type(exc).__name__
            )

    def call_times(self, model: str) -> list[float]:
        try:
            return self.store.call_times(self.run_id, model)
        except Exception as exc:  # noqa: BLE001 - no estimate is better than no run
            log.warning("call_times_not_read", course_id=self.course_id, error=type(exc).__name__)
            return []


def acquire_step(recorder: StepRecorder) -> Any:
    """The acquisition's ``on_step`` callback: each step it reports, recorded under acquire."""

    def record(payload: Mapping[str, Any]) -> None:
        recorder.step({"stage": Stage.ACQUIRE.value, **payload})

    return record


class ExtractSteps:
    """The extract stage's :class:`~sightline.extract.runner.ExtractObserver`, written through.

    Seeded with the call times this run already recorded on this model — an earlier course of the
    run, or the attempt a restart cut short — so the estimate a resumed course shows is the run's
    pace so far rather than nothing. Never seeded from anywhere else.
    """

    def __init__(
        self, recorder: StepRecorder, *, model: str, rows: int, passages: int | Sequence[int]
    ) -> None:
        self._recorder = recorder
        self._model = model
        self._rows = rows
        # One count for every row, or each row's own: a row that reads documents (item 94) is
        # asked about more passages than one that reads bodies alone.
        self._per_row = [passages] * rows if isinstance(passages, int) else list(passages)
        self._times = list(recorder.call_times(model))
        self._row = 0
        self._passage = 0
        self._calls = 0
        self._reused = 0
        self._shared = 0
        self._retry: dict[str, Any] | None = None

    def row_started(self, index: int) -> None:
        self._row = index
        self._passage = 0
        self._retry = None
        self._write()

    def passage_started(self, index: int) -> None:
        self._passage = index
        self._retry = None
        self._write()

    def retry(self, notice: RetryNotice) -> None:
        self._retry = {
            "phase": notice.phase,
            "attempt": notice.attempt,
            "retries": notice.retries,
            "wait_seconds": notice.wait_seconds,
            "what": notice.what,
            "error_type": notice.error_type,
        }
        self._write()

    def call_made(self, latency_ms: float) -> None:
        self._retry = None
        self._calls += 1
        self._times.append(float(latency_ms))
        self._recorder.call_made(self._model, latency_ms)
        self._write()

    def call_reused(self) -> None:
        """An answer from the store (item 80): progress, but no time and not a call made."""
        self._retry = None
        self._reused += 1
        self._write()

    def call_shared(self) -> None:
        """A passage with the same text as an earlier one (item 81), or reading the same with
        numbers and titles aside (item 102): progress, no call, no time."""
        self._retry = None
        self._shared += 1
        self._write()

    @property
    def _passages(self) -> int:
        """The passages of the row now being asked about, or of the first before any has started."""
        if not self._per_row:
            return 0
        return self._per_row[min(max(self._row, 1), len(self._per_row)) - 1]

    def _write(self) -> None:
        self._recorder.step(
            {
                "stage": Stage.EXTRACT.value,
                "model": self._model,
                "row": self._row,
                "rows": self._rows,
                "passage": self._passage,
                "passages": self._passages,
                "calls": self._calls,
                "reused": self._reused,
                "shared": self._shared,
                "calls_expected": sum(self._per_row),
                "median_call_ms": round(median(self._times), 1) if self._times else None,
                "timed_calls": len(self._times),
                "retry": self._retry,
            }
        )


class SummarySteps:
    """The summarize stage's :class:`~sightline.summary.draft.SummaryObserver`, written through.

    Its calls are counted here and never recorded as the run's call times: a summary call is not a
    row-pass call, and item 70's estimate is the row pass's pace.
    """

    def __init__(self, recorder: StepRecorder, *, model: str, rows: int) -> None:
        self._recorder = recorder
        self._model = model
        self._rows = rows
        self._row = 0
        self._calls = 0
        self._reused = 0
        self._states: dict[str, int] = {}
        self._retry: dict[str, Any] | None = None

    def row_started(self, index: int) -> None:
        self._row = index
        self._retry = None
        self._write()

    def call_made(self, latency_ms: float) -> None:
        self._retry = None
        self._calls += 1
        self._write()

    def call_reused(self) -> None:
        self._retry = None
        self._reused += 1
        self._write()

    def retry(self, notice: RetryNotice) -> None:
        self._retry = {
            "phase": notice.phase,
            "attempt": notice.attempt,
            "retries": notice.retries,
            "wait_seconds": notice.wait_seconds,
            "what": notice.what,
            "error_type": notice.error_type,
        }
        self._write()

    def finished(self, state: Any) -> None:
        key = str(getattr(state, "value", state))
        self._states[key] = self._states.get(key, 0) + 1
        self._write()

    def _write(self) -> None:
        self._recorder.step(
            {
                "stage": Stage.SUMMARIZE.value,
                "model": self._model,
                "row": self._row,
                "rows": self._rows,
                "drafted": self._states.get("drafted", 0),
                "refused": self._states.get("refused", 0),
                "failed": self._states.get("failed", 0),
                "not_drafted": self._states.get("not_drafted", 0),
                "calls": self._calls,
                "reused": self._reused,
                "retry": self._retry,
            }
        )


# ---------------------------------------------------------------------------------------------
# Reading a step back
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, kw_only=True, slots=True)
class Estimate:
    """Time left on a running extract stage: calls left at this run's median call time."""

    calls_left: int
    median_ms: float
    timed_calls: int
    model: str

    @property
    def seconds_left(self) -> int:
        return round(self.calls_left * self.median_ms / 1000)

    def text(self) -> str:
        return (
            f"Estimate: at the median call time so far ({duration(self.median_ms / 1000)}, "
            f"over the {self.timed_calls:,} call(s) this run has made on {self.model}), "
            f"about {duration(self.seconds_left)} left in this stage."
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "calls_left": self.calls_left,
            "median_call_ms": self.median_ms,
            "timed_calls": self.timed_calls,
            "model": self.model,
            "seconds_left": self.seconds_left,
            "text": self.text(),
        }


@dataclass(frozen=True, kw_only=True, slots=True)
class Bar:
    """The bar's two numbers. The same counts its text states, and nothing else."""

    value: int
    max: int
    label: str


@dataclass(frozen=True, kw_only=True, slots=True)
class CourseStep:
    """One course's recorded step, read back for the page and ``GET /api/runs/{id}``.

    ``running`` is whether the course is running now. A step read from a course that is not —
    interrupted, cancelled — is where it stopped: it keeps its counts and has no estimate and no
    bar.
    """

    stage: str
    payload: Mapping[str, Any]
    running: bool

    @classmethod
    def read(cls, payload: Mapping[str, Any] | None, *, running: bool) -> CourseStep | None:
        if not isinstance(payload, Mapping) or not payload.get("stage"):
            return None
        return cls(stage=str(payload["stage"]), payload=payload, running=running)

    def _int(self, key: str) -> int:
        value = self.payload.get(key)
        return int(value) if isinstance(value, int | float) else 0

    def text(self) -> str:
        """The step as counts, in one line. Never a percentage."""
        if self.stage == Stage.EXTRACT.value:
            calls, expected = self._int("calls"), self._int("calls_expected")
            reused = self._int("reused")
            shared = self._int("shared")
            where = (
                f"Row {self._int('row')} of {self._int('rows')}, passage "
                f"{self._int('passage')} of {self._int('passages')}; "
            )
            if reused or shared:
                done = [f"{calls:,} made"]
                if reused:
                    done.append(f"{reused:,} reused from identical earlier calls")
                if shared:
                    # Item 81's same text and item 102's templated text, both: neither was asked.
                    done.append(f"{shared:,} not asked again, reading the same as another")
                line = (
                    f"{where}{calls + reused + shared:,} of about {expected:,} model call(s) "
                    f"answered: {', '.join(done)}."
                )
            else:
                line = f"{where}{calls:,} of about {expected:,} model call(s) made."
            retry = self.retry_text()
            return f"{line} {retry}" if retry else line
        if self.stage == Stage.SUMMARIZE.value:
            line = (
                f"Criterion {self._int('row')} of {self._int('rows')}: "
                f"{self._int('drafted'):,} summar{'y' if self._int('drafted') == 1 else 'ies'} "
                f"drafted and passed by the check, {self._int('refused'):,} refused by it"
            )
            if self._int("failed"):
                line += f", {self._int('failed'):,} could not be read"
            if self._int("not_drafted"):
                line += f", {self._int('not_drafted'):,} with nothing to summarise"
            line += f"; {self._int('calls'):,} model call(s) made"
            if self._int("reused"):
                line += f", {self._int('reused'):,} reused from identical earlier calls"
            line += "."
            retry = self.retry_text()
            return f"{line} {retry}" if retry else line
        if self.stage == Stage.ACQUIRE.value:
            if self.payload.get("step") == "export":
                return (
                    "Waiting for Canvas to build the content export: check "
                    f"{self._int('check')}, {duration(self._int('seconds'))} so far."
                )
            if self.payload.get("step") == "pages":
                return f"Page bodies read from Canvas: {self._int('read')} of {self._int('of')}."
        return ""

    def retry_text(self) -> str:
        """A call waiting to be retried, or its retry in flight (item 83). Empty otherwise."""
        retry = self.payload.get("retry")
        if not isinstance(retry, Mapping):
            return ""
        attempt, retries = retry.get("attempt"), retry.get("retries")
        what = str(retry.get("what") or "the model host did not answer")
        if retry.get("phase") == "sent":
            return f"Retry {attempt} of {retries} sent, after {what}."
        wait = retry.get("wait_seconds")
        wait_text = duration(wait) if isinstance(wait, int | float) else "a while"
        return (
            f"Waiting {wait_text} to retry a model call (retry {attempt} of {retries}): " f"{what}."
        )

    def estimate(self) -> Estimate | None:
        """Only while the course is running in extract, and only from this run's own calls."""
        if not self.running or self.stage != Stage.EXTRACT.value:
            return None
        median_ms = self.payload.get("median_call_ms")
        if not isinstance(median_ms, int | float) or median_ms <= 0:
            return None
        return Estimate(
            calls_left=max(self._int("calls_expected") - self._done(), 0),
            median_ms=float(median_ms),
            timed_calls=self._int("timed_calls"),
            model=str(self.payload.get("model") or "the run's model"),
        )

    def no_estimate(self) -> str | None:
        """Why there is no estimate yet, for a running extract stage that has none."""
        if not self.running or self.stage != Stage.EXTRACT.value or self.estimate() is not None:
            return None
        return "No estimate yet: no model call of this run has come back on this model."

    def bar(self) -> Bar | None:
        """Drawn only for a running course in extract, from the counts :meth:`text` states."""
        if not self.running or self.stage != Stage.EXTRACT.value:
            return None
        expected = self._int("calls_expected")
        if expected <= 0:
            return None
        done = self._done()
        verb = "answered" if self._int("reused") or self._int("shared") else "made"
        return Bar(
            value=done,
            max=max(expected, done),
            label=f"{done:,} of about {expected:,} model call(s) {verb} (an estimate)",
        )

    def _done(self) -> int:
        """Calls made, answers reused (item 80) and passages shared (81): the work behind it."""
        return self._int("calls") + self._int("reused") + self._int("shared")

    def to_dict(self) -> dict[str, Any]:
        estimate = self.estimate()
        return {
            **self.payload,
            "text": self.text(),
            "estimate": estimate.to_dict() if estimate is not None else None,
        }


def duration(seconds: float) -> str:
    """A span of time in the units a person reads: ``19 s``, ``12 min``, ``5 h 40 min``."""
    whole = max(round(seconds), 0)
    if whole < 60:
        return f"{whole} s"
    minutes = round(whole / 60)
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min" if minutes else f"{hours} h"


__all__ = [
    "Bar",
    "CourseStep",
    "Estimate",
    "ExtractSteps",
    "SummarySteps",
    "StepRecorder",
    "StoreSteps",
    "acquire_step",
    "duration",
]
