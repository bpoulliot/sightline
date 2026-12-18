"""What one course goes through, stage by stage, and the reviewable artifact it leaves behind.

The batch runner owns *ordering, isolation and persistence*; this module owns *the work*. They are
separate because the runner's guarantees — one course failing does not abort the batch, a killed
process resumes, a stage that examined nothing fails loudly — are properties of the loop, and a
test that proves them should not need Canvas, a model host, or sixty-eight rubric rows to do it.
So the loop drives a :class:`CoursePipeline`, and :class:`ReviewPipeline` is the real one.

WHERE THE COURSE COMES FROM IS A SEAM, DELIBERATELY
---------------------------------------------------
:class:`CanvasSource` acquires from Canvas the way SPEC §04 describes. :class:`BundleSource` reads
a directory on disk — `examples/sample-course` is one — and exists because the whole pipeline
should be runnable by somebody who has not yet typed a Canvas token, and because a fixture batch
in the suite must not need a Canvas instance. It is a development path and says so; a bundle is a
normalized course somebody already acquired, not a second acquisition implementation.

WHAT THE SCORE STAGE IS AND IS NOT
-----------------------------------
It rolls up: how many rows carry each rating and coverage state, and which rows lead the action
plan. It computes no aggregate quality number and there is no field here for one — SPEC §11
forbids it explicitly, and the reference instrument's own inverted ``VALUE`` column is the
cautionary example. **Nor does it add hours across rows.** Item 17 shipped a course-level hours
total here and item 12a took it out: a total remediation time is an aggregate score with a clock
face on it, and effort is not a schedule. Hours live on the row they were computed for, with the
uncalibrated-costs note beside them. Every number the rollup carries is a count of rows.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Protocol

from ..acquire.bundle import BundleError, load_bundle
from ..acquire.service import CourseAcquisition, StepCallback
from ..canvas.errors import CanvasError
from ..detect.links import LinkResolver
from ..detect.runner import DetectionReport, run_detectors
from ..detect.sources import FileSource, export_file_source
from ..extract.base import Corpus
from ..extract.runner import (
    RowExtraction,
    RowExtractor,
    answer_requests,
)
from ..llm.answers import AnswerStore, ModelAnswers
from ..llm.client import ModelCard, OllamaClient
from ..llm.errors import (
    ModelHostConnectionError,
    ModelHostError,
    ModelHostNotConfiguredError,
    ModelHostTimeoutError,
    ModelHostUnreachableError,
)
from ..logging import get_logger
from ..model import CourseDocument
from ..paths import DataPaths
from ..rubric.effort import EffortModel
from ..rubric.pack import RubricPack
from ..rubric.project import Projection, project, settle
from ..rubric.routing import RoutingManifest, manifest, questions_of
from ..rubric.states import Coverage, Rating
from ..summary.draft import CriterionSummary, SummaryState, draft_summaries, rating_words
from .stages import BatchAborted, NothingExamined, Stage, StageError, StageOutcome
from .steps import ExtractSteps, StepRecorder, SummarySteps, acquire_step

log = get_logger("sightline.batch")


def abort_summary(exc: ModelHostError) -> str:
    """What happened, in the words of what the host did (item 83).

    The host refused or dropped the connection, answered with an error, or did not answer within
    the limit. *Stopped answering* or *nothing answered* is never said of a host that answered.
    """
    if isinstance(exc, ModelHostConnectionError):
        return (
            "The model host refused or dropped the connection, so it may be restarting. "
            f"{exc.summary}"
        )
    if isinstance(exc, ModelHostTimeoutError):
        return f"The model host did not answer within the limit. {exc.summary}"
    if isinstance(exc, ModelHostUnreachableError):
        return f"The model host could not be reached. {exc.summary}"
    if exc.status_code is not None:
        return f"The model host answered with an error. {exc.summary}"
    return exc.summary


# ---------------------------------------------------------------------------------------------
# The carrier
# ---------------------------------------------------------------------------------------------


@dataclass
class CourseWork:
    """One course's work in progress. Mutable, single-threaded, and never shared between courses.

    ``reference`` is what the designer typed — a Canvas course id, a course URL, or a bundle
    directory. **It never goes into a log line.** A course URL carries the Canvas host, which
    SPEC §11 treats as a secret because it identifies the institution; the run store scrubs event
    payloads on the way in, and log calls here key on ``course_id`` and ``ordinal`` instead.
    """

    reference: str
    course_id: str
    ordinal: int
    document: CourseDocument | None = None
    detection: DetectionReport | None = None
    projection: Projection | None = None
    routing: RoutingManifest | None = None
    rows: tuple[RowExtraction, ...] = ()
    #: Each criterion's evidence summary (roadmap item 97), in the projection's row order.
    summaries: tuple[CriterionSummary, ...] = ()
    rollup: Rollup | None = None
    outcomes: dict[Stage, StageOutcome] = field(default_factory=dict)
    #: Where the stages record their step as they go (roadmap item 70). The batch runner sets it
    #: to the run store; ``None`` records nothing, which is what a caller outside a batch gets.
    steps: StepRecorder | None = None

    def record(self, outcome: StageOutcome) -> StageOutcome:
        self.outcomes[outcome.stage] = outcome
        return outcome


@dataclass(frozen=True, kw_only=True, slots=True)
class Rollup:
    """The score stage's product: counts of rows. Never a grade, and never a course-level total.

    ``rows_with_hours`` counts rows that carry a per-row effort estimate; the estimates themselves
    stay on those rows. ``calibrated`` says whether the cost table behind them has been fitted to
    anything (it has not — roadmap item 12b), and any surface rendering a row's hours renders
    ``note`` beside them.
    """

    rows: int
    by_rating: Mapping[str, int]
    by_coverage: Mapping[str, int]
    rows_with_hours: int
    calibrated: bool
    note: str
    #: Row codes in action-plan order: priority crossed with band, instrument order as tiebreak.
    action_plan: tuple[str, ...]
    #: Codes of rows a model was asked about, so the reviewer knows which carry located evidence.
    evidenced: tuple[str, ...] = ()

    def statement(self) -> str:
        ordered = ", ".join(
            f"{count} {rating}" for rating, count in sorted(self.by_rating.items()) if count
        )
        return (
            f"{self.rows} row(s) rolled up: {ordered or 'none rated'}; "
            f"{self.rows_with_hours} row(s) carry an effort estimate. {self.note}"
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "statement": self.statement(),
            "rows": self.rows,
            "by_rating": dict(self.by_rating),
            "by_coverage": dict(self.by_coverage),
            "rows_with_hours": self.rows_with_hours,
            "calibrated": self.calibrated,
            "note": self.note,
            "action_plan": list(self.action_plan),
            "evidenced": list(self.evidenced),
        }


# ---------------------------------------------------------------------------------------------
# Where a course comes from
# ---------------------------------------------------------------------------------------------


class DocumentSource(Protocol):
    """Turns a reference into a normalized course, and says where it came from."""

    async def acquire(self, reference: str) -> tuple[CourseDocument, str]: ...


@dataclass(frozen=True)
class CanvasSource:
    """Acquisition as SPEC §04 describes it: Canvas API plus a content export."""

    acquisition: CourseAcquisition

    async def acquire(
        self, reference: str, *, on_step: StepCallback | None = None
    ) -> tuple[CourseDocument, str]:
        try:
            result = await self.acquisition.acquire(reference, on_step=on_step)
        except CanvasError as exc:
            raise StageError(
                Stage.ACQUIRE,
                f"Canvas did not hand over this course. {getattr(exc, 'summary', exc)}",
                remedy=getattr(exc, "remedy", None),
            ) from exc
        return result.document, result.summary()


@dataclass(frozen=True)
class BundleSource:
    """A course bundle on disk. The development path — see the module docstring.

    The reference is the bundle directory. Nothing is written, so this reads outside the data root
    on purpose: a bundle is an input a person points at, like the ``--bundle`` flag every other
    command in this package already takes.
    """

    async def acquire(self, reference: str) -> tuple[CourseDocument, str]:
        try:
            document = load_bundle(Path(reference))
        except BundleError as exc:
            raise StageError(
                Stage.ACQUIRE,
                f"That course bundle could not be read. {exc}",
                remedy=(
                    "Point at a directory holding course.json and a bodies/ directory — "
                    "examples/sample-course is one."
                ),
            ) from exc
        counts = document.counts()
        total = sum(counts.values())
        listed = ", ".join(f"{value} {name}" for name, value in sorted(counts.items()))
        return document, f"{total} artifact(s) read from a course bundle: {listed or 'none'}."


# ---------------------------------------------------------------------------------------------
# The pipeline
# ---------------------------------------------------------------------------------------------


class CoursePipeline(Protocol):
    """What the batch runner drives: six stages, then the artifact a reviewer opens."""

    async def run(self, stage: Stage, work: CourseWork) -> StageOutcome: ...

    def review(self, work: CourseWork) -> Mapping[str, Any]:
        """Everything the stages produced, ready to be written out and read by a person."""
        ...


class ReviewPipeline:
    """The real pipeline: acquire, detect, project, extract, summarize, score.

    Everything it needs is injected. There is no configuration read inside a stage, because a
    stage that reads a setting is a stage whose behaviour a test cannot pin.

    **Document bytes come from the course, not from the pipeline.** Each acquired document names
    the export its files were unpacked into, so with ``data_paths`` given the detect stage reads
    each course's bytes from that course's own export — one pipeline, many courses, no shared
    source to get wrong. ``files`` overrides that with one source for every course, which is what
    a test wants; with neither, the detectors report every document as not read.

    **``answers`` is item 80's store of kept model answers.** With it, a course the extract stage
    has asked about before — a resumed course, a re-run — pays only for the calls it has not made.
    The model's digest is read from the host at the start of each course's extract stage, so a
    model re-pulled between two courses misses rather than reusing the old weights' answers.
    """

    def __init__(
        self,
        *,
        source: DocumentSource,
        pack: RubricPack,
        client: OllamaClient | None = None,
        model: str | None = None,
        files: FileSource | None = None,
        data_paths: DataPaths | None = None,
        links: LinkResolver | None = None,
        effort: EffortModel | None = None,
        bindings: str | None = None,
        answers: AnswerStore | None = None,
    ) -> None:
        self.source = source
        self.pack = pack
        #: The digest of the accepted bindings ``pack`` carries (roadmap item 22, part two), written
        #: into each review file so its report reads the pack back with them. ``None`` is the
        #: shipped pack's own bindings, and then the review file names none.
        self.bindings = bindings
        #: The cost table, loaded by whoever built the pipeline. ``None`` is the shipped table.
        self.effort = effort
        self.client = client
        self.model = model
        self.files = files
        self.data_paths = data_paths
        self.links = links
        self.answers = answers
        self._card: ModelCard | None = None

    async def run(self, stage: Stage, work: CourseWork) -> StageOutcome:
        match stage:
            case Stage.ACQUIRE:
                return work.record(await self._acquire(work))
            case Stage.DETECT:
                return work.record(self._detect(work))
            case Stage.PROJECT:
                return work.record(self._project(work))
            case Stage.EXTRACT:
                return work.record(await self._extract(work))
            case Stage.SUMMARIZE:
                return work.record(await self._summarize(work))
            case Stage.SCORE:
                return work.record(self._score(work))
        raise StageError(stage, f"no implementation for stage {stage.value}")  # pragma: no cover

    # -- 1. acquire ---------------------------------------------------------------------------

    async def _acquire(self, work: CourseWork) -> StageOutcome:
        if isinstance(self.source, CanvasSource) and work.steps is not None:
            # Pages read and export checks, as counts (item 70). A bundle is read in one step.
            document, statement = await self.source.acquire(
                work.reference, on_step=acquire_step(work.steps)
            )
        else:
            document, statement = await self.source.acquire(work.reference)
        work.document = document
        examined = sum(document.counts().values())
        if examined == 0:
            raise NothingExamined(
                Stage.ACQUIRE,
                detail="The course normalized to no pages, assignments, files or modules at all.",
                remedy=(
                    "Check that the reference points at the course you meant and that the token "
                    "can read it. A review of an empty course would report every criterion as "
                    "unexamined."
                ),
            )
        return StageOutcome(
            stage=Stage.ACQUIRE,
            examined=examined,
            statement=statement,
            detail={"counts": dict(document.counts()), "course": document.course.name},
        )

    # -- 2. detect ----------------------------------------------------------------------------

    def _detect(self, work: CourseWork) -> StageOutcome:
        document = _require(work.document, Stage.DETECT, "the course was never acquired")
        report = run_detectors(document, files=self._files_for(document), links=self.links)
        work.detection = report
        examined = sum(result.examined for result in report.results)
        if examined == 0:
            raise NothingExamined(
                Stage.DETECT,
                detail=report.statement(),
                remedy=(
                    "Every detector reported that it opened nothing. The course was acquired, so "
                    "this is a fault in the review rather than an empty course — the run log "
                    "carries each detector's own reason."
                ),
            )
        return StageOutcome(
            stage=Stage.DETECT,
            examined=examined,
            statement=report.statement(),
            detail={
                "findings": len(report.findings),
                "not_examined": [result.detector for result in report.not_examined],
                "crashed": [result.detector for result in report.crashed],
                "undetermined": len(report.undetermined),
            },
        )

    def _files_for(self, document: CourseDocument) -> FileSource | None:
        if self.files is not None:
            return self.files
        if self.data_paths is not None:
            return export_file_source(document, self.data_paths)
        return None

    # -- 3. project ---------------------------------------------------------------------------

    def _project(self, work: CourseWork) -> StageOutcome:
        document = _require(work.document, Stage.PROJECT, "the course was never acquired")
        report = _require(work.detection, Stage.PROJECT, "nothing was detected")
        projection = project(self.pack, report, effort=self.effort)
        work.projection = projection
        routing = manifest(
            projection.rows,
            questions=questions_of(self.pack),
            guidance=self.pack.sent_guidance(),
            documents=self.pack.document_terms(),
            scopes=self.pack.scopes(),
            stops=self.pack.stops(),
        )
        work.routing = routing
        if not projection.rows:
            raise NothingExamined(
                Stage.PROJECT,
                detail=f"{self.pack.name} rendered no rows.",
                remedy=(
                    "Every section of the chosen rubric is switched off, or the pack holds no "
                    "criteria. Choose another rubric or re-enable a section."
                ),
            )
        calls = estimated_calls(document, routing.requests, files=self._files_for(document))
        return StageOutcome(
            stage=Stage.PROJECT,
            examined=len(projection.rows),
            statement=(
                f"{projection.statement()} {routing.statement()} "
                f"Those rows cost about {calls} model call(s) on this course."
            ),
            detail={
                "pack": projection.pack_id,
                "routed": len(routing.requests),
                "estimated_calls": calls,
                "warnings": [warning.line() for warning in projection.warnings],
            },
        )

    # -- 4. extract ---------------------------------------------------------------------------

    async def _extract(self, work: CourseWork) -> StageOutcome:
        document = _require(work.document, Stage.EXTRACT, "the course was never acquired")
        routing = _require(work.routing, Stage.EXTRACT, "nothing was routed")
        card = await self._model_card()

        # Routed rows only (item 67). The ten topic extractors (E01-E10) used to run here first,
        # over every passage, and their results were written to the review file and read by no
        # screen and no export: the review and the report read ``extraction.rows`` alone. On the
        # pilot's first course they were the first 148 calls and roughly an hour of a shared model
        # host, for nothing a reviewer saw. They still run from ``python -m sightline.extract``.
        # A row that reads documents (items 94 and 95) reads them from the same bytes the
        # detectors did, each file read once for every row (``extract.base.file_text``).
        files = self._files_for(document)
        observer = None
        if work.steps is not None and routing.requests:
            # Row, passage, calls made and this run's median call time, in the store as they go
            # (item 70). Every routed row reads the same passages, so one count serves them all.
            observer = ExtractSteps(
                work.steps,
                model=card.name,
                rows=len(routing.requests),
                passages=passages_by_row(document, routing.requests, files=files),
            )
        answers = await self._answers_for(card)
        try:
            rows = await answer_requests(
                routing.requests,
                document,
                self.client,
                card,
                observer=observer,
                answers=answers,
                files=files,
            )
        except ModelHostError as exc:
            # Every remaining call would fail the same way, one timeout at a time. Item 10 made
            # this split inside one course; here it ends the batch and names what is left. A
            # dropped connection or a 5xx reaches here only after the client's retries (item 83).
            raise BatchAborted(
                abort_summary(exc),
                remedy=getattr(exc, "remedy", None),
                stage=Stage.EXTRACT,
            ) from exc

        work.rows = rows
        examined = sum(row.result.examined for row in rows)
        if examined == 0:
            raise NothingExamined(
                Stage.EXTRACT,
                detail=f"{len(rows)} routed row(s) asked; none found an artifact to read.",
                remedy=(
                    "No routed row found an artifact of the kinds it reads. The rows routed for "
                    "located evidence carry no quotes, and none of them may be read as satisfied."
                ),
            )
        quotes = sum(len(row.result.evidence) for row in rows)
        discarded = sum(len(row.result.discarded) for row in rows)
        failures = sum(len(row.result.failures) for row in rows)
        # Made and reused counted apart (item 80): a reused answer took no host time.
        calls = sum(row.result.made for row in rows)
        reused = sum(row.result.reused for row in rows)
        # Passages that took an earlier passage's answer for the same text (item 81): no call.
        shared = sum(row.result.shared for row in rows)
        # And for a text reading the same, numbers and titles aside (item 102): no call either.
        templated = sum(row.result.templated for row in rows)
        # A routed row whose extraction crashed was asked and not answered. Named, never counted
        # among the rows answered, because its rubric row would otherwise read as one that found
        # nothing (item 56).
        crashed_rows = [row.criterion for row in rows if row.result.crashed is not None]
        answered = len(rows) - len(crashed_rows)
        statement = f"{calls} model call(s) on {card.name}"
        if reused:
            statement += f"; {reused} answer(s) reused from identical earlier calls"
        if shared:
            statement += f"; {shared} passage(s) not asked again, holding the same text as another"
        if templated:
            statement += (
                f"; {templated} passage(s) not asked again, reading the same as another with "
                "numbers and titles aside"
            )
        statement += f"; {answered} routed row(s) answered"
        if crashed_rows:
            statement += (
                f"; {len(crashed_rows)} crashed and could not run ({', '.join(crashed_rows)})"
            )
        if discarded:
            statement += f"; {discarded} quote(s) discarded as unverifiable"
        if failures:
            statement += f"; {failures} passage(s) could not be read"
        return StageOutcome(
            stage=Stage.EXTRACT,
            examined=examined,
            statement=f"{statement}; {quotes} verified quote(s) in total.",
            detail={
                "model": card.name,
                "calls": calls,
                "reused": reused,
                "shared": shared,
                "templated": templated,
                "quotes": quotes,
                "discarded": discarded,
                "failures": failures,
                "rows_answered": answered,
                "rows_crashed": crashed_rows,
            },
        )

    async def _answers_for(self, card: ModelCard) -> ModelAnswers | None:
        """The answer store bound to this model's digest now, or ``None`` to ask every call.

        A digest that cannot be read bypasses the store for this course rather than ending it: the
        calls themselves will say what is wrong with the host, with item 83's retries, and asking
        every call is what Sightline did before item 80.
        """
        if self.answers is None or self.client is None:
            return None
        try:
            digest = await self.client.digest(card.name)
        except ModelHostError as exc:
            log.warning(
                "answer_store_bypassed",
                model=card.name,
                reason="digest not read",
                error_type=type(exc).__name__,
            )
            return None
        return self.answers.for_model(card.name, digest)

    async def _model_card(self) -> ModelCard:
        if self.client is None or not self.model:
            raise BatchAborted(
                "No model host and model are configured, so no row could be asked about.",
                remedy=(
                    "Set the model host and pick a model on the Settings screen, then start the "
                    "run again. Sightline does not review a course without them: the rows that "
                    "carry located evidence would silently carry none."
                ),
                stage=Stage.EXTRACT,
            )
        if self._card is None:
            try:
                self._card = await self.client.card(self.model)
            except ModelHostNotConfiguredError as exc:
                raise BatchAborted(exc.summary, remedy=exc.remedy, stage=Stage.EXTRACT) from exc
            except ModelHostError as exc:
                raise BatchAborted(
                    f"The chosen model could not be read from the host. {exc.summary}",
                    remedy=getattr(exc, "remedy", None),
                    stage=Stage.EXTRACT,
                ) from exc
        return self._card

    # -- 5. summarize (roadmap item 97) ---------------------------------------------------------

    async def _summarize(self, work: CourseWork) -> StageOutcome:
        """One model call per criterion with something to summarise, each draft checked in code.

        The rows are settled first (item 94), as the score stage settles them, so a summary is
        drafted from the evidence the review file will hold: the review screen rebuilds the same
        digest from that file and shows a draft only against it. Settling is idempotent, so the
        score stage settling again changes nothing.
        """
        projection = _require(work.projection, Stage.SUMMARIZE, "nothing was projected")
        if work.detection is not None:
            projection = settle(projection, work.detection, work.rows)
            work.projection = projection
        card = await self._model_card()
        document = work.document
        titles = tuple(artifact.title for artifact in document.artifacts()) if document else ()
        observer = None
        if work.steps is not None:
            observer = SummarySteps(work.steps, model=card.name, rows=len(projection.rows))
        answers = await self._answers_for(card)
        try:
            summaries = await draft_summaries(
                projection.rows,
                report=work.detection,
                extractions={row.criterion: row for row in work.rows},
                client=self.client,
                card=card,
                words=rating_words(projection.rating_scale or self.pack.rating_scale),
                course_titles=titles,
                answers=answers,
                observer=observer,
            )
        except ModelHostError as exc:
            # As in extract: every later call would fail the same way, so the batch ends here.
            raise BatchAborted(
                abort_summary(exc),
                remedy=getattr(exc, "remedy", None),
                stage=Stage.SUMMARIZE,
            ) from exc
        work.summaries = summaries
        states = {state.value: 0 for state in SummaryState}
        for summary in summaries:
            states[summary.state.value] += 1
        calls = sum(1 for s in summaries if s.call is not None and not s.call.reused)
        reused = sum(1 for s in summaries if s.call is not None and s.call.reused)
        statement = (
            f"{calls} model call(s) on {card.name}"
            + (f"; {reused} answer(s) reused from identical earlier calls" if reused else "")
            + f"; {states['drafted']} summary draft(s) passed the check and "
            f"{states['refused']} were refused by it"
        )
        if states["failed"]:
            statement += f"; {states['failed']} answer(s) could not be read as a summary"
        statement += (
            f"; {states['not_drafted']} row(s) had nothing located or counted to summarise."
        )
        return StageOutcome(
            stage=Stage.SUMMARIZE,
            examined=len(projection.rows),
            statement=statement,
            detail={"model": card.name, "calls": calls, "reused": reused, **states},
        )

    # -- 6. score -----------------------------------------------------------------------------

    def _score(self, work: CourseWork) -> StageOutcome:
        projection = _require(work.projection, Stage.SCORE, "nothing was projected")
        if work.detection is not None:
            # Item 94: a locating row whose detector found nothing is settled by the row pass's
            # answer, which exists only now. Idempotent, so a resumed course settles the same, and
            # the summarize stage has settled it already (item 97).
            projection = settle(projection, work.detection, work.rows)
            work.projection = projection
        by_rating = {rating.value: len(projection.by_rating(rating)) for rating in Rating}
        by_coverage = {
            coverage.value: len(projection.by_coverage(coverage)) for coverage in Coverage
        }
        rollup = Rollup(
            rows=len(projection.rows),
            by_rating=by_rating,
            by_coverage=by_coverage,
            rows_with_hours=len([row for row in projection.rows if row.hours]),
            calibrated=projection.effort.calibrated,
            note=projection.effort.note,
            action_plan=tuple(row.code for row in projection.action_plan_order()),
            evidenced=tuple(row.criterion for row in work.rows),
        )
        work.rollup = rollup
        return StageOutcome(
            stage=Stage.SCORE,
            examined=rollup.rows,
            statement=rollup.statement(),
            detail={"rows_with_hours": rollup.rows_with_hours, "calibrated": rollup.calibrated},
        )

    # -- what a reviewer opens ----------------------------------------------------------------

    def review(self, work: CourseWork) -> dict[str, Any]:
        """The reviewable artifact: everything the six stages produced, nothing they concluded.

        Projected rows and located evidence sit **side by side, keyed on the criterion code**,
        rather than the evidence being folded into the row. A row's rating is arithmetic over
        detector findings (item 04); a quote is what a model located. Merging them into one field
        would make the two indistinguishable at the point a reviewer decides whether to check the
        quote, which is the whole of SPEC §02.
        """
        document = work.document
        projection = work.projection
        pack: dict[str, Any] = {
            "id": projection.pack_id if projection else self.pack.id,
            "name": projection.pack_name if projection else self.pack.name,
            "version": projection.pack_version if projection else self.pack.version,
        }
        if self.bindings is not None:
            pack["bindings"] = self.bindings
        return {
            "course": {
                "reference": work.reference,
                "id": document.course.id if document else None,
                "name": document.course.name if document else None,
                "base_url": document.base_url if document else None,
            },
            "pack": pack,
            "stages": [outcome.to_dict() for outcome in work.outcomes.values()],
            "detection": work.detection.to_dict() if work.detection else None,
            "projection": projection.to_dict() if projection else None,
            "routing": work.routing.to_dict() if work.routing else None,
            "extraction": {
                # Kept, always None, so a review file keeps one shape across versions (item 67).
                "topics": None,
                "rows": [row.to_dict() for row in work.rows],
            },
            # Each criterion's evidence summary as drafted and checked (item 97). A file made
            # before item 97 has no key, and every surface reads that as no summary.
            "summaries": [summary.to_dict() for summary in work.summaries],
            "rollup": work.rollup.to_dict() if work.rollup else None,
        }


def is_bundle_reference(reference: str) -> bool:
    """Whether a course reference names a bundle directory rather than a Canvas course.

    Asked by anything that has to rebuild a pipeline for a run somebody started earlier — the
    resume path, mainly. A directory that exists on disk is a bundle; a Canvas id or URL is never
    one. Testing the filesystem rather than the shape of the string, because a Canvas course URL
    and a relative path both contain a slash and a heuristic over that would send half the resumes
    to the wrong source.
    """
    return bool(reference) and Path(reference).is_dir()


def estimated_calls(
    document: CourseDocument, requests: Sequence[Any], *, files: FileSource | None = None
) -> int:
    """How many model calls the routed rows will cost, counted before any are made.

    One call per passage of the course per routed row (item 04 states the price plainly). A number
    somebody can read before starting a sixteen-course batch is worth the one pass over the
    corpus it costs to compute.
    """
    return sum(passages_by_row(document, requests, files=files))


def passages_per_row(document: CourseDocument, requests: Sequence[Any]) -> int:
    """How many body passages one unscoped routed row is asked about: each reads every body.

    A row that also reads documents (items 94 and 95) is asked about more, and a row with a scope
    (item 100) about fewer; :func:`passages_by_row` counts each row's own.
    """
    if not requests:
        return 0
    probe = RowExtractor(replace(requests[0], documents=False, scope=None))
    return len(list(Corpus(document, probe).passages()))


def passages_by_row(
    document: CourseDocument, requests: Sequence[Any], *, files: FileSource | None = None
) -> tuple[int, ...]:
    """How many passages each routed row is asked about, in request order.

    Bodies are counted once and shared; a row reading documents adds the passages of the Word and
    PDF files whose text could be read (item 94) and that its keyword terms send it (item 95). A
    row with a scope (item 100) is counted over its scope alone. Rows that read alike (the same
    files, terms and scope) read the same passages, so each such reading is counted once.
    """
    if not requests:
        return ()
    bodies = passages_per_row(document, requests)
    by_reading: dict[tuple[Any, ...], int] = {}
    counts: list[int] = []
    for request in requests:
        documents = bool(getattr(request, "documents", False))
        scope = getattr(request, "scope", None)
        if not documents and scope is None:
            counts.append(bodies)
            continue
        reading = (documents, tuple(getattr(request, "terms", ())), scope)
        if reading not in by_reading:
            probe = RowExtractor(request)
            by_reading[reading] = len(list(Corpus(document, probe, files=files).passages()))
        counts.append(by_reading[reading])
    return tuple(counts)


def _require(value: Any, stage: Stage, because: str) -> Any:
    if value is None:
        raise StageError(
            stage,
            f"The {stage.value} stage had nothing to work with: {because}.",
            remedy=(
                "This is a fault in the run rather than in the course. The run log carries the "
                "order the stages ran in."
            ),
        )
    return value


__all__ = [
    "BundleSource",
    "CanvasSource",
    "CoursePipeline",
    "CourseWork",
    "DocumentSource",
    "ReviewPipeline",
    "Rollup",
    "estimated_calls",
    "is_bundle_reference",
    "passages_by_row",
    "passages_per_row",
]
