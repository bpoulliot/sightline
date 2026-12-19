"""The run store: everything about a batch that must survive a process restart.

The engine is created against a path handed out by :class:`sightline.paths.DataPaths`, so the
database file cannot land outside the configured data root. SQLite is opened with foreign keys on
and WAL, which matters because one process reads the store from a request handler while the
background task writes to it.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, Engine, create_engine, event, select, update
from sqlalchemy.orm import Session, sessionmaker

from .logging import get_logger
from .models import (
    TERMINAL_STATUSES,
    AppSecret,
    AppSetting,
    Base,
    RatingOverride,
    ReviewMinutes,
    Run,
    RunCallTime,
    RunCourse,
    RunEvent,
    RunStatus,
    Suggestion,
    SuggestionAction,
    SuggestionJob,
    SummaryEdit,
    as_utc,
    utcnow,
)
from .ownership import RunOwner, orphan_reason
from .paths import DataPaths
from .redaction import scrub, scrub_object
from .rubric.states import Rating

log = get_logger("sightline.store")

#: Columns added to the schema after an earlier item shipped it, and the whole of this project's
#: migration mechanism. ``Base.metadata.create_all`` creates missing *tables* and never alters an
#: existing one, so a column a later item adds is simply absent from a data root somebody already
#: has — and the symptom is ``no such column`` on the first query, at runtime, in front of them.
#: There is no Alembic here on purpose: one process, one SQLite file, and a handful of additive
#: columns is not a migration framework's problem. Anything that is not an additive column (a
#: rename, a type change, a backfill) is where that stops being true, and is not silently
#: expressible here.
ADDED_COLUMNS: dict[str, dict[str, str]] = {
    # Roadmap item 17: the export gate. Null for every course a previous version recorded, which
    # is the correct reading — nobody opened their review.
    # Roadmap item 70: the step a course is at inside its stage. Null on every course a previous
    # version recorded, which the run page reads as "no step recorded" and shows nothing for.
    "run_courses": {"review_opened_at": "DATETIME", "progress": "JSON"},
    # Roadmap item 43: the owner record. Null on every run a previous version recorded, which
    # recovery reads as "no owner" — the same orphaned run it always took over.
    "runs": {
        "owner_host": "VARCHAR(255)",
        "owner_pid": "INTEGER",
        "owner_heartbeat_at": "DATETIME",
        # Roadmap item 22, part two: the accepted bindings a run uses. Null on every run a
        # previous version recorded, which reads as the shipped pack — what those runs ran with.
        "bindings_digest": "VARCHAR(80)",
        # Roadmap item 45: who started the run. Null on every run a previous version recorded,
        # which sign-in mode shows to an admin only and local mode to the local user.
        "starter_subject": "VARCHAR(255)",
        "starter_name": "VARCHAR(128)",
        # Roadmap item 46: who cancelled a queued run. Null on every run a previous version
        # recorded, none of which was ever queued.
        "cancelled_by_subject": "VARCHAR(255)",
        "cancelled_by_name": "VARCHAR(128)",
    },
    # Roadmap item 44: the signed-in subject beside the reviewer's display name. Null on every
    # override a previous version recorded, and on every one recorded in local mode — those keep
    # their name and have no id.
    "rating_overrides": {"reviewer_subject": "VARCHAR(255)"},
}


#: The most minutes one course's review may record: a week of eight-hour days, well past any
#: course, and short of a typing slip that adds digits (roadmap item 88).
REVIEW_MINUTES_MAX = 2400


def create_store_engine(url: str, *, echo: bool = False) -> Engine:
    """Create the SQLite engine used by the run store."""
    engine = create_engine(url, echo=echo, future=True)

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

    return engine


class RunStore:
    """Thin, explicit data access over the three run tables."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._sessions = sessionmaker(bind=engine, expire_on_commit=False, future=True)

    @classmethod
    def open(cls, paths: DataPaths, *, echo: bool = False) -> RunStore:
        """Open (creating if needed) the store beneath ``paths``."""
        paths.ensure()
        store = cls(create_store_engine(paths.database_url(), echo=echo))
        store.create_all()
        return store

    def create_all(self) -> None:
        Base.metadata.create_all(self.engine)
        self.apply_added_columns()

    def apply_added_columns(self) -> list[str]:
        """Add any column in :data:`ADDED_COLUMNS` that an older data root does not have yet.

        Returns what it added, so a caller — and the suite — can assert on it rather than trust
        it. A fresh database gets every column from ``create_all`` and this finds nothing to do.
        """
        applied: list[str] = []
        with self.engine.begin() as connection:
            for table, columns in ADDED_COLUMNS.items():
                rows = connection.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
                present = {str(row[1]) for row in rows}
                if not present:  # pragma: no cover - create_all has just made every table
                    continue
                for name, ddl in columns.items():
                    if name in present:
                        continue
                    connection.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
                    applied.append(f"{table}.{name}")
        if applied:
            log.info("schema_columns_added", columns=applied)
        return applied

    def dispose(self) -> None:
        self.engine.dispose()

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self._sessions()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # -- writes ------------------------------------------------------------------------------

    def create_run(
        self,
        course_refs: Sequence[str],
        *,
        rubric_pack: str,
        bindings_digest: str | None = None,
        note: str | None = None,
        starter_subject: str | None = None,
        starter_name: str | None = None,
        queued: bool = False,
    ) -> str:
        """Record a new batch. Returns the run id.

        ``starter_subject`` and ``starter_name`` are the signed-in person who started it (roadmap
        item 45), and ``None`` in local mode and on the command line. Neither goes into the run
        event: the run log is shown to whoever may see the run, and says what happened, not who.

        ``queued`` records it as waiting behind the active run (roadmap item 46) rather than
        ``pending``; its place in the queue is its creation time.
        """
        if not course_refs:
            raise ValueError("a run needs at least one course reference")
        with self.session() as session:
            run = Run(
                status=RunStatus.QUEUED if queued else RunStatus.PENDING,
                rubric_pack=rubric_pack,
                bindings_digest=bindings_digest,
                note=note,
                starter_subject=(starter_subject or "").strip() or None,
                starter_name=(starter_name or "").strip() or None,
            )
            run.courses = [
                RunCourse(ordinal=index, course_ref=ref) for index, ref in enumerate(course_refs)
            ]
            session.add(run)
            session.flush()
            run_id = run.id
            session.add(
                RunEvent(
                    run_id=run_id,
                    event="run_created",
                    data={
                        "courses": len(course_refs),
                        "rubric_pack": rubric_pack,
                        "bindings": bindings_digest,
                        "queued": queued,
                    },
                )
            )
        log.info("run_created", run_id=run_id, courses=len(course_refs), rubric_pack=rubric_pack)
        return run_id

    def set_run_status(self, run_id: str, status: RunStatus) -> bool:
        """Record ``run_id``'s new status. False, and nothing written, when it was cancelled.

        A cancelled run stays cancelled (roadmap item 69): a person cancelling a running run and
        the run finishing on its own race, and the cancel is a compare-and-set
        (:meth:`cancel_started`). So the finishing write is one too — whichever lands first is
        what the run says, and a cancel that landed is never overwritten by *succeeded*.
        """
        with self.session() as session:
            run = session.get(Run, run_id)
            if run is None:
                raise KeyError(run_id)
            values: dict[str, Any] = {"status": status}
            if status is RunStatus.RUNNING and run.started_at is None:
                values["started_at"] = utcnow()
            if status in TERMINAL_STATUSES:
                values["finished_at"] = utcnow()
            result = session.execute(
                update(Run)
                .where(Run.id == run_id, Run.status != RunStatus.CANCELLED)
                .values(**values)
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                log.info("run_status_kept", run_id=run_id, status="cancelled", not_to=status.value)
                return False
            session.add(RunEvent(run_id=run_id, event="run_status", data={"status": status.value}))
        return True

    def set_course_status(
        self,
        course_id: str,
        status: RunStatus,
        *,
        stage: str | None = None,
        error: str | None = None,
    ) -> None:
        with self.session() as session:
            course = session.get(RunCourse, course_id)
            if course is None:
                raise KeyError(course_id)
            if RunStatus(course.status) is RunStatus.CANCELLED:
                # Cancelled with its run (items 46 and 69): nothing that was already under way
                # when the cancel landed moves it on, so it keeps the stage it was stopped in.
                return
            course.status = status
            if stage is not None:
                course.stage = stage
            course.error = scrub(error) if error else None
            session.add(
                RunEvent(
                    run_id=course.run_id,
                    course_id=course_id,
                    event="course_status",
                    level="error" if status is RunStatus.FAILED else "info",
                    stage=stage,
                    data={"status": status.value, "error": course.error},
                )
            )

    def mark_review_opened(self, course_id: str) -> datetime:
        """Record that a person opened this course's review. The one door the export gate has.

        Called only from :mod:`sightline.batch.gate`, which is the module that states what it
        means; this method is the write and nothing else. Re-opening a review does not move the
        timestamp: the question a report asks is *whether* a human has looked, and the first time
        is the honest answer to it.
        """
        with self.session() as session:
            course = session.get(RunCourse, course_id)
            if course is None:
                raise KeyError(course_id)
            if course.review_opened_at is None:
                course.review_opened_at = utcnow()
                session.add(
                    RunEvent(
                        run_id=course.run_id,
                        course_id=course_id,
                        event="review_opened",
                        data={"ordinal": course.ordinal},
                    )
                )
            opened = as_utc(course.review_opened_at)
            assert opened is not None  # just set, or already present
            return opened

    def set_course_stage(self, course_id: str, stage: str) -> None:
        """Move a running course to its next stage. No event: ``stage_started`` is the event.

        Separate from :meth:`set_course_status` because a stage change is not a status change, and
        going through that method would write a second ``course_status`` row per stage — five per
        course saying nothing that the stage events do not already say better.
        """
        with self.session() as session:
            course = session.get(RunCourse, course_id)
            if course is None:
                raise KeyError(course_id)
            if RunStatus(course.status) is RunStatus.CANCELLED:
                return  # stopped where the cancel found it (item 69)
            course.stage = stage

    def set_course_progress(self, course_id: str, progress: dict[str, Any] | None) -> None:
        """Record the step a course is at inside its stage (roadmap item 70); ``None`` clears it.

        No event: a step is written once per model call, and a run log with a line per call would
        bury the lines a person reads it for. A cancelled course keeps the step it was stopped at,
        as it keeps its stage.
        """
        with self.session() as session:
            course = session.get(RunCourse, course_id)
            if course is None:
                raise KeyError(course_id)
            if RunStatus(course.status) is RunStatus.CANCELLED:
                return
            course.progress = scrub_object(progress) if progress is not None else None

    def record_call_time(
        self, run_id: str, model: str, latency_ms: float, *, course_id: str | None = None
    ) -> None:
        """Append how long one of ``run_id``'s model calls on ``model`` took (roadmap item 70)."""
        with self.session() as session:
            session.add(
                RunCallTime(
                    run_id=run_id, course_id=course_id, model=model, latency_ms=float(latency_ms)
                )
            )

    def call_times(self, run_id: str, model: str) -> list[float]:
        """Every call time ``run_id`` recorded on ``model``, oldest first. Nobody else's.

        The one read the run page's estimate is made from, and it takes both keys on purpose: a run
        resumed on another model starts its estimate again rather than borrowing the first model's
        pace, and no run's estimate reads another run's calls.
        """
        with self.session() as session:
            statement = (
                select(RunCallTime.latency_ms)
                .where(RunCallTime.run_id == run_id, RunCallTime.model == model)
                .order_by(RunCallTime.id.asc())
            )
            return [float(value) for value in session.scalars(statement)]

    def append_event(
        self,
        run_id: str,
        event_name: str,
        *,
        course_id: str | None = None,
        level: str = "info",
        stage: str | None = None,
        **data: Any,
    ) -> None:
        """Append to the run log. Payloads are scrubbed before they are stored."""
        with self.session() as session:
            session.add(
                RunEvent(
                    run_id=run_id,
                    course_id=course_id,
                    event=event_name,
                    level=level,
                    stage=stage,
                    data=scrub_object(data) if data else None,
                )
            )

    # -- rating overrides --------------------------------------------------------------------
    #
    # Append-only on purpose: there is a write and there are reads, and there is no update and no
    # delete. See sightline.models.RatingOverride for why the record is the calibration data.

    def record_override(
        self,
        course_id: str,
        *,
        criterion: str,
        pack_id: str,
        pack_version: str,
        machine_rating: str,
        machine_hours: float | None,
        machine_near_boundary: dict[str, Any] | None,
        machine_findings: Sequence[dict[str, Any]],
        effort_calibrated: bool,
        human_rating: str,
        reviewer: str,
        reviewer_subject: str | None = None,
        note: str | None = None,
    ) -> int:
        """Append one override beside the proposal it replaces. Returns the new record's id.

        ``reviewer_subject`` is the signed-in subject's stable id in sign-in mode (roadmap item
        44) and ``None`` in local mode. Neither it nor the name goes into the run event.

        Both ratings must be internal rating names; a label ("Minor Revision") is refused rather
        than stored, because a record 12b cannot key on is a record lost.
        """
        for field_name, value in (
            ("machine_rating", machine_rating),
            ("human_rating", human_rating),
        ):
            if value not in {rating.value for rating in Rating}:
                raise ValueError(f"{field_name} {value!r} is not a rating name")
        if not reviewer or not reviewer.strip():
            raise ValueError("an override records who made it; reviewer is empty")
        with self.session() as session:
            course = session.get(RunCourse, course_id)
            if course is None:
                raise KeyError(course_id)
            record = RatingOverride(
                run_id=course.run_id,
                course_id=course_id,
                criterion=criterion,
                pack_id=pack_id,
                pack_version=pack_version,
                machine_rating=machine_rating,
                machine_hours=machine_hours,
                machine_near_boundary=machine_near_boundary,
                machine_findings=list(machine_findings),
                effort_calibrated=effort_calibrated,
                human_rating=human_rating,
                reviewer=reviewer.strip(),
                reviewer_subject=(reviewer_subject or "").strip() or None,
                note=note,
            )
            session.add(record)
            session.add(
                RunEvent(
                    run_id=course.run_id,
                    course_id=course_id,
                    event="rating_overridden",
                    data=scrub_object(
                        {
                            "criterion": criterion,
                            "machine_rating": machine_rating,
                            "human_rating": human_rating,
                        }
                    ),
                )
            )
            session.flush()
            return record.id

    def list_overrides(
        self, *, run_id: str | None = None, course_id: str | None = None
    ) -> list[RatingOverride]:
        """Override records, oldest first. Filtered by run or course when either is given."""
        with self.session() as session:
            statement = select(RatingOverride).order_by(RatingOverride.id)
            if run_id is not None:
                statement = statement.where(RatingOverride.run_id == run_id)
            if course_id is not None:
                statement = statement.where(RatingOverride.course_id == course_id)
            records = list(session.scalars(statement))
            for record in records:
                record.created_at = as_utc(record.created_at)  # type: ignore[assignment]
            return records

    # -- review minutes (roadmap item 88) ------------------------------------------------------
    #
    # Append-only, as the overrides are: a write and a read, no update and no delete.

    def record_review_minutes(
        self,
        course_id: str,
        *,
        minutes: int,
        reviewer: str,
        reviewer_subject: str | None = None,
    ) -> int:
        """Append the minutes a reviewer spent on one course's review. Returns the record's id.

        ``minutes`` is a whole number from 1 to :data:`REVIEW_MINUTES_MAX`; anything else is
        refused rather than stored, because a figure 12b fits against must be one a person meant.
        """
        if isinstance(minutes, bool) or not isinstance(minutes, int):
            raise ValueError("minutes are a whole number")
        if not 1 <= minutes <= REVIEW_MINUTES_MAX:
            raise ValueError(f"minutes must be from 1 to {REVIEW_MINUTES_MAX}")
        if not reviewer or not reviewer.strip():
            raise ValueError("recorded minutes name who recorded them; reviewer is empty")
        with self.session() as session:
            course = session.get(RunCourse, course_id)
            if course is None:
                raise KeyError(course_id)
            record = ReviewMinutes(
                run_id=course.run_id,
                course_id=course_id,
                minutes=minutes,
                reviewer=reviewer.strip(),
                reviewer_subject=(reviewer_subject or "").strip() or None,
            )
            session.add(record)
            session.flush()
            return record.id

    def latest_review_minutes(self, course_id: str) -> ReviewMinutes | None:
        """The latest minutes record for one course (by id, never the clock), or ``None``."""
        with self.session() as session:
            record = session.scalars(
                select(ReviewMinutes)
                .where(ReviewMinutes.course_id == course_id)
                .order_by(ReviewMinutes.id.desc())
                .limit(1)
            ).first()
            if record is not None:
                record.created_at = as_utc(record.created_at)  # type: ignore[assignment]
            return record

    # -- evidence summaries the reviewer saved (roadmap item 97) -------------------------------
    #
    # Append-only, as the overrides and the minutes are: a write and a read, no update, no delete.

    def record_summary_edit(
        self,
        course_id: str,
        *,
        criterion: str,
        text: str,
        reviewer: str,
        reviewer_subject: str | None = None,
    ) -> int:
        """Append the reviewer's summary text for one criterion. Returns the record's id.

        Empty text and an empty reviewer are refused rather than stored: a record names who saved
        it, and a report prints the text.
        """
        if not criterion or not criterion.strip():
            raise ValueError("a summary edit names its criterion; criterion is empty")
        if not text or not text.strip():
            raise ValueError("a summary edit holds text; text is empty")
        if not reviewer or not reviewer.strip():
            raise ValueError("a summary edit names who saved it; reviewer is empty")
        with self.session() as session:
            course = session.get(RunCourse, course_id)
            if course is None:
                raise KeyError(course_id)
            record = SummaryEdit(
                run_id=course.run_id,
                course_id=course_id,
                criterion=criterion.strip(),
                text=text.strip(),
                reviewer=reviewer.strip(),
                reviewer_subject=(reviewer_subject or "").strip() or None,
            )
            session.add(record)
            session.add(
                RunEvent(
                    run_id=course.run_id,
                    course_id=course_id,
                    event="summary_edited",
                    data=scrub_object({"criterion": criterion.strip()}),
                )
            )
            session.flush()
            return record.id

    def latest_summary_edits(self, course_id: str) -> dict[str, SummaryEdit]:
        """The latest saved summary per criterion for one course (by id, never the clock)."""
        with self.session() as session:
            records = list(
                session.scalars(
                    select(SummaryEdit)
                    .where(SummaryEdit.course_id == course_id)
                    .order_by(SummaryEdit.id)
                )
            )
        latest: dict[str, SummaryEdit] = {}
        for record in records:
            record.created_at = as_utc(record.created_at)  # type: ignore[assignment]
            latest[record.criterion] = record
        return latest

    # -- revision suggestions (roadmap item 98) -----------------------------------------------
    #
    # A job is the queue's row, updated as it moves; what was drafted and what the reviewer did
    # with it are append-only. See :class:`sightline.models.SuggestionJob`.

    def queue_suggestion_job(
        self,
        course_id: str,
        *,
        criterion: str,
        override_id: int,
        rating: str,
        note: str | None,
    ) -> int:
        """Append a ``pending`` job for one criterion. Returns its id."""
        Rating(rating)  # an internal rating name, or ValueError
        with self.session() as session:
            course = session.get(RunCourse, course_id)
            if course is None:
                raise KeyError(course_id)
            job = SuggestionJob(
                run_id=course.run_id,
                course_id=course_id,
                criterion=criterion,
                override_id=override_id,
                rating=rating,
                note=note,
                status="pending",
            )
            session.add(job)
            session.add(
                RunEvent(
                    run_id=course.run_id,
                    course_id=course_id,
                    event="suggestions_queued",
                    data=scrub_object({"criterion": criterion}),
                )
            )
            session.flush()
            return job.id

    def suggestion_jobs(self, course_id: str) -> list[SuggestionJob]:
        """Every job of one course, oldest first."""
        with self.session() as session:
            jobs = list(
                session.scalars(
                    select(SuggestionJob)
                    .where(SuggestionJob.course_id == course_id)
                    .order_by(SuggestionJob.id)
                )
            )
        for job in jobs:
            job.created_at = as_utc(job.created_at)  # type: ignore[assignment]
            job.finished_at = as_utc(job.finished_at)
        return jobs

    def latest_suggestion_jobs(self, course_id: str) -> dict[str, SuggestionJob]:
        """The latest job per criterion of one course (by id, never the clock)."""
        return {job.criterion: job for job in self.suggestion_jobs(course_id)}

    def pending_suggestion_jobs(self) -> list[SuggestionJob]:
        """Every ``pending`` job, oldest first: the suggestion queue's order."""
        with self.session() as session:
            return list(
                session.scalars(
                    select(SuggestionJob)
                    .where(SuggestionJob.status == "pending")
                    .order_by(SuggestionJob.id)
                )
            )

    def take_suggestion_job(self, job_id: int) -> bool:
        """``pending`` → ``running``, as a compare-and-set. False when it was not pending."""
        with self.session() as session:
            result = session.execute(
                update(SuggestionJob)
                .where(SuggestionJob.id == job_id, SuggestionJob.status == "pending")
                .values(status="running")
            )
            return bool(result.rowcount)

    def finish_suggestion_job(
        self,
        job_id: int,
        *,
        status: str,
        model: str | None = None,
        detail: dict[str, Any] | None = None,
        drafted: Sequence[tuple[str, Sequence[dict[str, Any]], bool]] = (),
    ) -> None:
        """Record a job's outcome and the suggestions it drafted (text, places, optional)."""
        if status not in {"drafted", "refused", "failed", "superseded"}:
            raise ValueError(f"{status!r} is not an outcome of a suggestion job")
        with self.session() as session:
            job = session.get(SuggestionJob, job_id)
            if job is None:
                raise KeyError(job_id)
            job.status = status
            job.model = model
            job.detail = scrub_object(detail) if detail is not None else None
            job.finished_at = utcnow()
            for position, (text, places, optional) in enumerate(drafted, start=1):
                session.add(
                    Suggestion(
                        job_id=job.id,
                        course_id=job.course_id,
                        criterion=job.criterion,
                        position=position,
                        text=text,
                        places=[dict(place) for place in places],
                        optional=optional,
                    )
                )
            session.add(
                RunEvent(
                    run_id=job.run_id,
                    course_id=job.course_id,
                    event="suggestions_drafted" if status == "drafted" else f"suggestions_{status}",
                    data=scrub_object({"criterion": job.criterion, "count": len(drafted)}),
                )
            )

    def recover_suggestion_jobs(self) -> int:
        """``running`` → ``pending`` at startup: the process that was drafting it is gone."""
        with self.session() as session:
            result = session.execute(
                update(SuggestionJob)
                .where(SuggestionJob.status == "running")
                .values(status="pending")
            )
            return int(result.rowcount or 0)

    def suggestions(self, course_id: str) -> list[Suggestion]:
        """Every suggestion drafted for one course, by job and then position."""
        with self.session() as session:
            found = list(
                session.scalars(
                    select(Suggestion)
                    .where(Suggestion.course_id == course_id)
                    .order_by(Suggestion.job_id, Suggestion.position)
                )
            )
        for item in found:
            item.created_at = as_utc(item.created_at)  # type: ignore[assignment]
        return found

    def get_suggestion(self, suggestion_id: int) -> Suggestion | None:
        with self.session() as session:
            return session.get(Suggestion, suggestion_id)

    def record_suggestion_action(
        self,
        suggestion_id: int,
        *,
        action: str,
        reviewer: str,
        text: str | None = None,
        reviewer_subject: str | None = None,
    ) -> int:
        """Append what a reviewer did with one suggestion. Returns the record's id.

        ``accept`` and ``edit`` carry the text the report prints; ``delete`` carries none.
        """
        if action not in {"accept", "edit", "delete"}:
            raise ValueError(f"{action!r} is not an action on a suggestion")
        body = (text or "").strip() or None
        if action != "delete" and body is None:
            raise ValueError("an accepted suggestion holds text; text is empty")
        if not reviewer or not reviewer.strip():
            raise ValueError("a suggestion action names who took it; reviewer is empty")
        with self.session() as session:
            item = session.get(Suggestion, suggestion_id)
            if item is None:
                raise KeyError(suggestion_id)
            course = session.get(RunCourse, item.course_id)
            record = SuggestionAction(
                suggestion_id=item.id,
                course_id=item.course_id,
                action=action,
                text=None if action == "delete" else body,
                reviewer=reviewer.strip(),
                reviewer_subject=(reviewer_subject or "").strip() or None,
            )
            session.add(record)
            if course is not None:
                session.add(
                    RunEvent(
                        run_id=course.run_id,
                        course_id=item.course_id,
                        event=f"suggestion_{action}",
                        data=scrub_object({"criterion": item.criterion}),
                    )
                )
            session.flush()
            return record.id

    def latest_suggestion_actions(self, course_id: str) -> dict[int, SuggestionAction]:
        """The latest action per suggestion of one course, keyed on the suggestion's id."""
        with self.session() as session:
            records = list(
                session.scalars(
                    select(SuggestionAction)
                    .where(SuggestionAction.course_id == course_id)
                    .order_by(SuggestionAction.id)
                )
            )
        latest: dict[int, SuggestionAction] = {}
        for record in records:
            record.created_at = as_utc(record.created_at)  # type: ignore[assignment]
            latest[record.suggestion_id] = record
        return latest

    # -- reads -------------------------------------------------------------------------------

    def get_run(self, run_id: str) -> Run | None:
        with self.session() as session:
            return session.get(Run, run_id)

    def get_course(self, course_id: str) -> RunCourse | None:
        with self.session() as session:
            return session.get(RunCourse, course_id)

    def list_runs(self, *, limit: int = 25, starter_subject: str | None = None) -> list[Run]:
        """The most recent runs, newest first; only ``starter_subject``'s when one is given.

        Filtered in the query rather than after it, so a person whose runs are older than the
        latest ``limit`` of everybody's still sees their own (roadmap item 45). Who may see what
        is :mod:`sightline.access`'s question; this is the read it asks for.
        """
        with self.session() as session:
            statement = select(Run).order_by(Run.created_at.desc()).limit(limit)
            if starter_subject is not None:
                statement = statement.where(Run.starter_subject == starter_subject)
            return list(session.scalars(statement))

    def running_runs(self) -> list[Run]:
        """Every run the store records as running, oldest first.

        Wider than the background runner's own task list: a run started by ``python -m
        sightline.batch run`` executes in another process and is visible here and nowhere else.
        Some of these may have an owner that is gone; :func:`sightline.ownership.owner_is_live`
        tells them apart.
        """
        with self.session() as session:
            statement = select(Run).where(Run.status == RunStatus.RUNNING).order_by(Run.created_at)
            return list(session.scalars(statement))

    def list_events(self, run_id: str, *, limit: int = 200) -> list[RunEvent]:
        with self.session() as session:
            statement = (
                select(RunEvent)
                .where(RunEvent.run_id == run_id)
                .order_by(RunEvent.id.desc())
                .limit(limit)
            )
            return list(session.scalars(statement))

    def events_in_order(self, run_id: str, *, limit: int = 2000) -> list[RunEvent]:
        """The run log oldest-first, which is the order progress has to be replayed in.

        :meth:`list_events` answers "what just happened" and is newest-first for a screen. Reading
        a course's stage history out of that means reversing a truncated window, which silently
        drops the *earliest* events — exactly the ones that say a stage started.
        """
        with self.session() as session:
            statement = (
                select(RunEvent)
                .where(RunEvent.run_id == run_id)
                .order_by(RunEvent.id.asc())
                .limit(limit)
            )
            return list(session.scalars(statement))

    def counts_by_status(self) -> dict[str, int]:
        with self.session() as session:
            rows = session.execute(select(Run.status)).scalars().all()
        counts: dict[str, int] = {}
        for value in rows:
            key = value.value if isinstance(value, RunStatus) else str(value)
            counts[key] = counts.get(key, 0) + 1
        return counts

    # -- encrypted credentials ---------------------------------------------------------------
    #
    # Ciphertext in, ciphertext out. This class never sees a plaintext credential and never logs
    # one, because it cannot: decryption lives in sightline.credentials, which holds the key.

    def get_secret_blob(self, name: str) -> bytes | None:
        with self.session() as session:
            row = session.get(AppSecret, name)
            return None if row is None else bytes(row.ciphertext)

    def put_secret_blob(self, name: str, ciphertext: bytes) -> None:
        with self.session() as session:
            row = session.get(AppSecret, name)
            if row is None:
                session.add(AppSecret(name=name, ciphertext=ciphertext))
            else:
                row.ciphertext = ciphertext
                row.updated_at = utcnow()

    def delete_secret_blob(self, name: str) -> bool:
        """Remove a stored credential. Returns whether there was one."""
        with self.session() as session:
            row = session.get(AppSecret, name)
            if row is None:
                return False
            session.delete(row)
            return True

    def secret_updated_at(self, name: str) -> datetime | None:
        """When a credential was last written. Shown on the settings screen; never the value."""
        with self.session() as session:
            row = session.get(AppSecret, name)
            return None if row is None else row.updated_at

    # -- preferences -------------------------------------------------------------------------
    #
    # Plain text, and the opposite of the block above on purpose: a preference must be readable
    # from the database or nobody can answer "why did this deployment behave that way?". Nothing
    # secret goes through here — see sightline.models.AppSetting.

    def get_setting(self, name: str) -> str | None:
        with self.session() as session:
            row = session.get(AppSetting, name)
            return None if row is None else row.value

    def put_setting(self, name: str, value: str) -> None:
        with self.session() as session:
            row = session.get(AppSetting, name)
            if row is None:
                session.add(AppSetting(name=name, value=value))
            else:
                row.value = value
                row.updated_at = utcnow()

    def delete_setting(self, name: str) -> bool:
        """Forget a preference so the environment fallback applies again."""
        with self.session() as session:
            row = session.get(AppSetting, name)
            if row is None:
                return False
            session.delete(row)
            return True

    # -- restart semantics -------------------------------------------------------------------

    def recover_interrupted(self) -> list[str]:
        """Mark interrupted the ``running`` runs whose owner is gone. Returns the ids touched.

        Called at app startup and by ``python -m sightline.batch resume``. A run left ``running``
        by a process that went away did not fail, so it becomes ``interrupted``, which is
        resumable and says so. A run whose owner is still live is another process's work in
        progress — a command-line run beside the app, say — and is left alone: taking it over is
        how one run came to execute twice at once (roadmap item 43). What "gone" means is
        :func:`sightline.ownership.orphan_reason`, and its answer is the reason the run log gets.
        """
        touched: list[str] = []
        left: list[str] = []
        now = utcnow()
        with self.session() as session:
            statement = select(Run).where(Run.status == RunStatus.RUNNING)
            for run in session.scalars(statement).all():
                reason = orphan_reason(run, now=now)
                if reason is None:
                    left.append(run.id)
                    continue
                if self._interrupt(session, run, reason=f"Recovered: {reason}."):
                    touched.append(run.id)
        if left:
            log.info("runs_left_to_their_owners", run_ids=left, count=len(left))
        if touched:
            log.warning("runs_interrupted", run_ids=touched, count=len(touched))
        return touched

    def interrupt_owned(self, owner: RunOwner) -> list[str]:
        """Mark interrupted the ``running`` runs ``owner`` holds. The app's shutdown sweep.

        Only this process's own runs: a run another process owns is not this shutdown's business,
        however it looks from here.
        """
        touched: list[str] = []
        with self.session() as session:
            statement = select(Run).where(
                Run.status == RunStatus.RUNNING,
                Run.owner_host == owner.host,
                Run.owner_pid == owner.pid,
            )
            for run in session.scalars(statement).all():
                reason = "The process executing it shut down before the run finished."
                if self._interrupt(session, run, reason=reason):
                    touched.append(run.id)
        if touched:
            log.warning("runs_interrupted", run_ids=touched, count=len(touched))
        return touched

    def _interrupt(self, session: Session, run: Run, *, reason: str) -> bool:
        """Move one ``running`` run, as read in ``session``, to ``interrupted`` and clear its owner.

        A compare-and-set against the status and owner record that were read: if the owner beat,
        finished or handed over in between, nothing is written and this returns false.
        """
        result = session.execute(
            update(Run)
            .where(Run.id == run.id, Run.status == RunStatus.RUNNING, *_same_owner(run))
            .values(
                status=RunStatus.INTERRUPTED,
                owner_host=None,
                owner_pid=None,
                owner_heartbeat_at=None,
            )
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            return False
        session.add(
            RunEvent(
                run_id=run.id, event="run_interrupted", level="warning", data={"reason": reason}
            )
        )
        for course in run.courses:
            if RunStatus(course.status) is RunStatus.RUNNING:
                course.status = RunStatus.INTERRUPTED
        return True

    # -- ownership (roadmap item 43) ---------------------------------------------------------
    #
    # See sightline.ownership for what an owner is and when one is gone. Every write below is a
    # compare-and-set on the owner record, because the processes that race for a run share
    # nothing but this file.

    def claim_run(self, run_id: str, owner: RunOwner) -> bool:
        """Record ``owner`` as executing ``run_id``, unless a live owner already is.

        The update matches only the owner record that was read, so of two processes that both
        found the run orphaned, exactly one write lands and the other is told no.
        """
        with self.session() as session:
            run = session.get(Run, run_id)
            if run is None:
                raise KeyError(run_id)
            if orphan_reason(run, me=owner) is None:
                log.info("run_claim_refused", run_id=run_id, reason="owned by a live process")
                return False
            result = session.execute(
                update(Run)
                .where(Run.id == run_id, *_same_owner(run))
                .values(
                    owner_host=owner.host,
                    owner_pid=owner.pid,
                    owner_heartbeat_at=utcnow(),
                    updated_at=Run.updated_at,
                )
                .execution_options(synchronize_session=False)
            )
            claimed = result.rowcount == 1
        if claimed:
            log.info("run_claimed", run_id=run_id, host=owner.host, pid=owner.pid)
        else:
            log.info("run_claim_refused", run_id=run_id, reason="claimed by another process first")
        return claimed

    def heartbeat_run(self, run_id: str, owner: RunOwner) -> bool:
        """Refresh ``owner``'s heartbeat. False when ``owner`` no longer holds the run.

        Leaves ``updated_at`` alone: that column says the run changed, and a heartbeat is not a
        change anybody watching the run needs to see.
        """
        with self.engine.begin() as connection:
            result = connection.execute(
                update(Run)
                .where(Run.id == run_id, Run.owner_host == owner.host, Run.owner_pid == owner.pid)
                .values(owner_heartbeat_at=utcnow(), updated_at=Run.updated_at)
            )
            return result.rowcount == 1

    def release_run(self, run_id: str, owner: RunOwner) -> bool:
        """Clear ``owner``'s record from ``run_id``. False when ``owner`` no longer held it.

        A run still ``running`` here did not finish — its owner stopped part-way, by a cancel or a
        crash it did not record — so it is marked interrupted now rather than left for the next
        recovery to find.
        """
        with self.session() as session:
            run = session.get(Run, run_id)
            if run is None or (run.owner_host, run.owner_pid) != (owner.host, owner.pid):
                return False
            if RunStatus(run.status) is RunStatus.RUNNING:
                reason = "The process executing it stopped before the run finished."
                return self._interrupt(session, run, reason=reason)
            result = session.execute(
                update(Run)
                .where(Run.id == run_id, *_same_owner(run))
                .values(owner_host=None, owner_pid=None, owner_heartbeat_at=None)
                .execution_options(synchronize_session=False)
            )
            return result.rowcount == 1

    # -- the queue (roadmap item 46) ---------------------------------------------------------
    #
    # A queued run leaves the queue by exactly one of two compare-and-sets on its status: the
    # background runner taking it (queued -> pending) or a person cancelling it (queued ->
    # cancelled). Whichever lands first wins, and the other is told no.

    def queued_runs(self) -> list[Run]:
        """Every queued run, in the order it was started: the order the queue executes them."""
        with self.session() as session:
            statement = (
                select(Run).where(Run.status == RunStatus.QUEUED).order_by(Run.created_at, Run.id)
            )
            return list(session.scalars(statement))

    def take_queued(self, run_id: str) -> bool:
        """Move ``run_id`` from the queue to ``pending``, its turn having come. False if it left."""
        with self.session() as session:
            result = session.execute(
                update(Run)
                .where(Run.id == run_id, Run.status == RunStatus.QUEUED)
                .values(status=RunStatus.PENDING)
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                return False
            session.add(RunEvent(run_id=run_id, event="run_dequeued", data={"status": "pending"}))
        log.info("run_dequeued", run_id=run_id)
        return True

    def cancel_queued(
        self, run_id: str, *, subject: str | None = None, name: str | None = None
    ) -> bool:
        """Cancel ``run_id`` while it waits, recording who did. False if it is not queued.

        Who may cancel it is :mod:`sightline.access`'s question, asked before this is called.
        ``subject`` and ``name`` go on the run and not into its log, as its starter does.
        """
        with self.session() as session:
            result = session.execute(
                update(Run)
                .where(Run.id == run_id, Run.status == RunStatus.QUEUED)
                .values(
                    status=RunStatus.CANCELLED,
                    finished_at=utcnow(),
                    cancelled_by_subject=(subject or "").strip() or None,
                    cancelled_by_name=(name or "").strip() or None,
                )
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                return False
            session.add(
                RunEvent(
                    run_id=run_id,
                    event="run_cancelled",
                    level="warning",
                    data={"status": RunStatus.CANCELLED.value, "reason": "Cancelled while queued."},
                )
            )
            # Its courses never started; they are cancelled with it rather than left pending.
            session.execute(
                update(RunCourse)
                .where(RunCourse.run_id == run_id)
                .values(status=RunStatus.CANCELLED)
                .execution_options(synchronize_session=False)
            )
        log.info("run_cancelled_while_queued", run_id=run_id)
        return True

    # -- cancelling a run that has started (roadmap item 69) ---------------------------------
    #
    # The status change is a compare-and-set against the run finishing on its own: it lands only
    # on a run still ``pending`` or ``running`` under the owner record that was read, and once it
    # has landed :meth:`set_run_status` refuses to move the run on. Whichever write is first is
    # what the run says. Stopping the task that executes it is the background runner's half.

    def cancel_started(
        self,
        run_id: str,
        *,
        owner_host: str | None,
        owner_pid: int | None,
        subject: str | None = None,
        name: str | None = None,
    ) -> CancelledAt | None:
        """Cancel ``run_id`` while it is pending or running, recording who did.

        ``owner_host`` and ``owner_pid`` are the owner record the caller read and judged: the
        cancel lands only if they are still the run's, so a run another process claimed in
        between is not cancelled from under it. Returns where the run was stopped, or ``None``
        when nothing was written — the run finished, failed, was interrupted, or changed hands
        first.

        The course in progress is marked cancelled at the stage it reached; the courses not yet
        reached are cancelled with the run; a course already reviewed, or failed, keeps what it
        has. The log says where, and not who: who is on the run, as :meth:`cancel_queued` does.
        """
        with self.session() as session:
            run = session.get(Run, run_id)
            if run is None:
                raise KeyError(run_id)
            started = (RunStatus.PENDING, RunStatus.RUNNING)
            if RunStatus(run.status) not in started:
                return None
            was = RunStatus(run.status)
            result = session.execute(
                update(Run)
                .where(
                    Run.id == run_id,
                    Run.status.in_(started),
                    Run.owner_host.is_not_distinct_from(owner_host),
                    Run.owner_pid.is_not_distinct_from(owner_pid),
                )
                .values(
                    status=RunStatus.CANCELLED,
                    finished_at=utcnow(),
                    cancelled_by_subject=(subject or "").strip() or None,
                    cancelled_by_name=(name or "").strip() or None,
                )
                .execution_options(synchronize_session=False)
            )
            if result.rowcount != 1:
                return None
            in_progress = next(
                (course for course in run.courses if RunStatus(course.status) is RunStatus.RUNNING),
                None,
            )
            where = CancelledAt(
                was=was,
                course_id=in_progress.id if in_progress is not None else None,
                ordinal=in_progress.ordinal if in_progress is not None else None,
                stage=in_progress.stage if in_progress is not None else None,
            )
            session.add(
                RunEvent(
                    run_id=run_id,
                    course_id=where.course_id,
                    stage=where.stage,
                    event="run_cancelled",
                    level="warning",
                    data={
                        "status": RunStatus.CANCELLED.value,
                        "while": was.value,
                        "reason": where.reason,
                    },
                )
            )
            session.execute(
                update(RunCourse)
                .where(
                    RunCourse.run_id == run_id,
                    RunCourse.status.in_(
                        [RunStatus.PENDING, RunStatus.RUNNING, RunStatus.INTERRUPTED]
                    ),
                )
                .values(status=RunStatus.CANCELLED)
                .execution_options(synchronize_session=False)
            )
        log.info("run_cancelled_while_running", run_id=run_id, stage=where.stage)
        return where

    def resumable_runs(self) -> list[Run]:
        with self.session() as session:
            statement = (
                select(Run)
                .where(Run.status.in_([RunStatus.PENDING, RunStatus.INTERRUPTED]))
                .order_by(Run.created_at)
            )
            return list(session.scalars(statement))


@dataclass(frozen=True, slots=True)
class CancelledAt:
    """Where a run that had started was when it was cancelled (roadmap item 69)."""

    #: ``pending`` or ``running``: what the run was when the cancel landed.
    was: RunStatus
    #: The course in progress, by id and zero-based ordinal, and the stage it had reached; all
    #: ``None`` when no course was in progress — the batch was still being assembled, or had not
    #: begun.
    course_id: str | None
    ordinal: int | None
    stage: str | None

    @property
    def reason(self) -> str:
        """The run log's line: where it was stopped, never who stopped it."""
        if self.ordinal is None:
            if self.was is RunStatus.PENDING:
                return "Cancelled before it started: no course had begun."
            return "Cancelled while running, before its first course began."
        stage = f"the {self.stage} stage" if self.stage else "its first stage"
        return f"Cancelled while running, during {stage} of course {self.ordinal + 1}."


def _same_owner(run: Run) -> tuple[ColumnElement[bool], ...]:
    """Conditions that match ``run``'s owner record exactly as it was read, nulls included."""
    return (
        Run.owner_host.is_not_distinct_from(run.owner_host),
        Run.owner_pid.is_not_distinct_from(run.owner_pid),
        Run.owner_heartbeat_at.is_not_distinct_from(run.owner_heartbeat_at),
    )
