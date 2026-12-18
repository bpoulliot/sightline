"""The suggestion queue: draft jobs run one at a time, behind any run, never beside one (item 98).

A saved rating queues a job (:meth:`sightline.store.RunStore.queue_suggestion_job`). **One task**
here works through the store's ``pending`` jobs oldest first, and takes a job only when nothing else
wants the model host: ``blocked`` (which the application points at the run queue — a run
executing, resuming or queued, a live command-line run, bindings being proposed) says no. While a
job's one call is in flight, :attr:`SuggestionQueue.busy` is true, and the run queue waits on it
(:attr:`sightline.runner.BackgroundRunner.drafting`), so a run started then is queued behind it.
The check and the take are one synchronous step with no await between them, and so is the run
queue's, so the two never start side by side in this process.

**Runs come first.** Between two jobs the queue looks again, so a run queued while a job was
drafting starts before the next job. A job can wait a long time behind a batch; it says so on the
review screen (*queued*), and nothing estimates when it will run.

**A job whose criterion has a later job is superseded**, not drafted: the rating changed while it
waited, and only the latest rating's drafts are current. **A restart keeps the queue**: the store's
``pending`` rows are the queue, and a job left ``running`` by a process that stopped is put back
(:meth:`~sightline.store.RunStore.recover_suggestion_jobs`).

A command-line run in another process does not know about this queue, as it does not know about
the bindings proposer; that one case can overlap.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import Callable
from typing import Any

from ..llm.client import OllamaClient
from ..llm.errors import ModelHostError
from ..logging import get_logger
from ..models import SuggestionJob
from ..paths import DataPaths
from ..report.loader import LoadedReview, ReviewFileError, parse_review, review_path
from ..report.model import rating_word
from ..rubric.states import Rating
from ..store import RunStore
from ..summary import build_digest, rating_words, shown_summary
from ..summary.shown import Shown
from .brief import build_brief
from .draft import Outcome, draft_suggestions

log = get_logger("sightline.suggest")

#: How often a waiting queue looks again without being woken (a run elsewhere finishing).
POLL_SECONDS = 5.0

#: A fresh client and the model to ask, or ``None`` when no model host or model is configured.
ModelTarget = Callable[[], tuple[OllamaClient, str] | None]


class SuggestionQueue:
    """The one task that drafts suggestions. See the module docstring."""

    def __init__(
        self,
        store: RunStore,
        paths: DataPaths,
        *,
        target: ModelTarget,
        blocked: Callable[[], bool] | None = None,
        on_idle: Callable[[], None] | None = None,
        poll_seconds: float = POLL_SECONDS,
    ) -> None:
        self.store = store
        self.paths = paths
        self.target = target
        self.blocked = blocked
        #: Told when a job ends, so the run queue looks again at once.
        self.on_idle = on_idle
        self.poll_seconds = poll_seconds
        self._busy = False
        self._task: asyncio.Task[None] | None = None
        self._wake = asyncio.Event()

    @property
    def busy(self) -> bool:
        """Whether a job's model call is in flight now."""
        return self._busy

    def start(self) -> None:
        """Put back what a stopped process was drafting, and start the task."""
        recovered = self.store.recover_suggestion_jobs()
        if recovered:
            log.info("suggestion_jobs_recovered", count=recovered)
        self.wake()

    def wake(self) -> None:
        self._wake.set()
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._drain(), name="sightline-suggestions")

    async def shutdown(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None
        # A job cancelled mid-call is left running in the store; the next start puts it back.

    def waiting(self) -> bool:
        """Whether something ahead of the queue holds the model host."""
        try:
            return bool(self.blocked is not None and self.blocked())
        except Exception as exc:  # noqa: BLE001 - a failed look waits, never runs beside
            log.warning("suggestion_queue_look_failed", error_type=type(exc).__name__)
            return True

    def take(self) -> SuggestionJob | None:
        """The oldest pending job, taken, if nothing is ahead of the queue. Synchronous, and sets
        :attr:`busy` before returning, so nothing can start between the look and the take."""
        if self._busy or self.waiting():
            return None
        for job in self.store.pending_suggestion_jobs():
            if self.store.take_suggestion_job(job.id):
                self._busy = True
                return job
        return None

    async def run_one(self) -> bool:
        """Take and draft one job if the queue may. Returns whether one ran."""
        job = self.take()
        if job is None:
            return False
        try:
            await self._draft(job)
        finally:
            self._busy = False
            if self.on_idle is not None:
                try:
                    self.on_idle()
                except Exception as exc:  # noqa: BLE001 - advisory
                    log.warning("suggestion_idle_hook_failed", error_type=type(exc).__name__)
        return True

    async def _drain(self) -> None:
        while True:
            self._wake.clear()
            if await self.run_one():
                continue
            if not self.store.pending_suggestion_jobs():
                await self._wake.wait()
                continue
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), self.poll_seconds)

    # -- one job -----------------------------------------------------------------------------

    async def _draft(self, job: SuggestionJob) -> None:
        latest = self.store.latest_suggestion_jobs(job.course_id).get(job.criterion)
        if latest is not None and latest.id != job.id:
            self.store.finish_suggestion_job(job.id, status="superseded")
            return
        try:
            loaded = self._review(job.course_id)
        except ReviewFileError as exc:
            self._failed(job, f"The review file could not be read: {exc}")
            return
        row = loaded.projection.row(job.criterion)
        if row is None:
            self._failed(job, f"The review has no criterion {job.criterion}.")
            return
        rating = Rating(job.rating)
        scale = loaded.projection.rating_scale or loaded.pack.rating_scale
        words = rating_words(scale)
        brief = build_brief(
            row,
            loaded.projection.rows,
            report=loaded.report,
            extractions=loaded.extractions,
            rating=rating,
            rating_word=rating_word(loaded, rating),
            note=job.note,
            summary=self._summary(loaded, job, words),
        )
        target = self.target()
        if target is None:
            self._failed(job, "No model host or model is configured on the Settings screen.")
            return
        client, model = target
        try:
            card = await client.card(model)
            drafted = await draft_suggestions(brief, client=client, card=card, words=words)
        except ModelHostError as exc:
            log.warning("suggestions_failed", criterion=job.criterion, reason="host")
            self._failed(job, exc.summary, model=model)
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # recorded on the job and the screen, never swallowed
            log.exception("suggestions_crashed", criterion=job.criterion)
            self._failed(job, f"Drafting stopped on an unexpected error ({type(exc).__name__}).")
            return
        finally:
            await client.aclose()
        if drafted.outcome is Outcome.DRAFTED:
            kept = []
            for item in drafted.suggestions:
                places = [
                    source.location.to_dict()
                    for source in (brief.place(place_id) for place_id in item.places)
                    if source is not None and source.location is not None
                ]
                kept.append((item.text.strip(), places, brief.optional))
            self.store.finish_suggestion_job(
                job.id, status="drafted", model=drafted.model, drafted=kept
            )
            log.info("suggestions_drafted", criterion=job.criterion, count=len(kept))
            return
        if drafted.outcome is Outcome.REFUSED:
            self.store.finish_suggestion_job(
                job.id,
                status="refused",
                model=drafted.model,
                detail={"refusals": [note.to_dict() for note in drafted.refusals]},
            )
            return
        self._failed(job, "The model's answer could not be read as suggestions.", model=model)

    def _review(self, course_id: str) -> LoadedReview:
        path = review_path(self.paths, self.store, course_id)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ReviewFileError(f"{type(exc).__name__}") from exc
        json.loads(text)  # a file that is not JSON is the parser's message, below
        return parse_review(text, paths=self.paths)

    def _summary(self, loaded: LoadedReview, job: SuggestionJob, words: Any) -> str | None:
        """The reviewer's saved summary, else the model's draft if it still passes its check."""
        saved = self.store.latest_summary_edits(job.course_id).get(job.criterion)
        if saved is not None:
            return saved.text
        row = loaded.projection.row(job.criterion)
        record = loaded.summaries.get(job.criterion)
        if row is None or record is None:
            return None
        digest = build_digest(
            row, report=loaded.report, extraction=loaded.extractions.get(job.criterion)
        )
        shown = shown_summary(record, digest, words=words)
        if shown.state is not Shown.DRAFTED:
            return None
        return " ".join(sentence.text for sentence in shown.sentences)

    def _failed(self, job: SuggestionJob, summary: str, *, model: str | None = None) -> None:
        self.store.finish_suggestion_job(
            job.id, status="failed", model=model, detail={"summary": summary}
        )


def suggestion_target(settings: Any, preferences: Any) -> ModelTarget:
    """The model host and review model a run would use now, read at each job, as a target."""

    def target() -> tuple[OllamaClient, str] | None:
        endpoint = preferences.model_host().endpoint
        model = preferences.review_model().name
        if not endpoint or not model:
            return None
        client = OllamaClient(
            endpoint,
            concurrency=settings.ollama_concurrency,
            context_tokens=settings.ollama_context_tokens,
            timeout=settings.ollama_timeout_seconds,
        )
        return client, model

    return target


__all__ = ["POLL_SECONDS", "ModelTarget", "SuggestionQueue", "suggestion_target"]
