"""Run-store schema.

Run state lives in SQLite so a restart resumes rather than loses (SPEC §04). There is no broker
and no worker: background work is an asyncio task in the same process, and this table set is the
only thing that survives it.

The tables, deliberately flat:

``runs``
    One row per batch a designer started.
``run_courses``
    One row per course in that batch, each with its own status and stage.
``run_events``
    Append-only log of what happened, so a failure is visible in the UI rather than only in the
    process log. Failures are never silent (SPEC §09).
``app_secrets``
    Credentials entered on the settings screen, stored as ciphertext. The key is never in this
    table — see :mod:`sightline.credentials` for where it lives and what that does and does not
    protect against.
``app_settings``
    Preferences set on the settings screen. Plaintext, deliberately: a preference nobody can read
    is a preference nobody can audit. Nothing secret goes in it — that is what ``app_secrets`` is.
``rating_overrides``
    A reviewer's rating for a row, beside the machine proposal it replaced. Append-only, and the
    calibration data for the effort model (SPEC §09; roadmap items 12a, 16, 12b).
``run_call_times``
    How long each model call of a run took, and on which model (roadmap item 70). Append-only. The
    run page's estimate of time left is the median of these, for the run and model in question
    and no other.
``summary_edits``, ``review_minutes``
    The reviewer's saved summary text (item 97) and review minutes (item 88). Append-only.
``suggestion_jobs``, ``suggestions``, ``suggestion_actions``
    Revision suggestions (roadmap item 98): the queue of draft requests a saved rating makes, what
    the model drafted, and what the reviewer accepted, edited or deleted.
"""

from __future__ import annotations

import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id() -> str:
    return uuid.uuid4().hex


def as_utc(value: datetime | None) -> datetime | None:
    """Attach UTC to a timestamp read back from SQLite.

    SQLite has no timezone type, so a column declared ``DateTime(timezone=True)`` is written from
    an aware value and read back naive. Every timestamp this package stores is UTC — :func:`utcnow`
    is the only writer — so the tzinfo is restored rather than guessed at. Without this, the value
    a setter returns and the value the next read returns do not compare equal, which is a bug
    waiting in whichever surface subtracts them.
    """
    if value is None or value.tzinfo is not None:
        return value
    return value.replace(tzinfo=UTC)


class Base(DeclarativeBase):
    pass


class RunStatus(enum.StrEnum):
    """Lifecycle of a batch.

    ``interrupted`` is the state a run lands in when the process stopped while it was running. It
    is distinct from ``failed`` on purpose: a run that was interrupted is resumable and nothing is
    known to be wrong with it.

    ``partial`` is the state a batch lands in when some courses were reviewed and others failed,
    and it exists because the alternatives both lie. ``succeeded`` over a batch with a failed
    course is the silent half of SPEC §11 — a glance at the run list would say the work is done.
    ``failed`` over the same batch throws away two finished reviews. Roadmap item 17.

    ``queued`` is a run started while another was active (roadmap item 46). It waits, first in
    first out, and the application's background runner moves it to ``pending`` when its turn
    comes. It is neither resumable nor terminal: a restart keeps it queued, and only its starter or
    an admin ends it early, as ``cancelled``.
    """

    QUEUED = "queued"
    PENDING = "pending"
    RUNNING = "running"
    INTERRUPTED = "interrupted"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"
    CANCELLED = "cancelled"


#: States from which work can pick up again after a restart.
RESUMABLE_STATUSES: frozenset[RunStatus] = frozenset({RunStatus.PENDING, RunStatus.INTERRUPTED})

#: States that mean the run is over, one way or another.
TERMINAL_STATUSES: frozenset[RunStatus] = frozenset(
    {RunStatus.SUCCEEDED, RunStatus.PARTIAL, RunStatus.FAILED, RunStatus.CANCELLED}
)

#: What each status is called on a screen. A mapping rather than a string transformation, because
#: "Partial" is not what a person needs to read about a batch that reviewed two courses of three.
STATUS_LABELS: dict[RunStatus, str] = {
    RunStatus.QUEUED: "Queued",
    RunStatus.PENDING: "Pending",
    RunStatus.RUNNING: "Running",
    RunStatus.INTERRUPTED: "Interrupted",
    RunStatus.SUCCEEDED: "Completed",
    RunStatus.PARTIAL: "Completed with failures",
    RunStatus.FAILED: "Failed",
    RunStatus.CANCELLED: "Cancelled",
}


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    status: Mapped[RunStatus] = mapped_column(String(16), default=RunStatus.PENDING)
    rubric_pack: Mapped[str] = mapped_column(String(64))
    #: The accepted bindings the run uses (roadmap item 22, part two): the digest of a state kept
    #: under the data root by :mod:`sightline.rubric.accepted`, recorded when the run is created.
    #: ``None`` is the shipped pack's own bindings, which is also what every run recorded before
    #: the column existed ran with.
    bindings_digest: Mapped[str | None] = mapped_column(String(80), default=None)
    note: Mapped[str | None] = mapped_column(Text, default=None)
    #: Who is executing this run: the host name and process id that claimed it, and when that
    #: process last said it was still working. Set while a process executes the run and cleared
    #: when it stops, so a ``running`` row with no owner was left by a process that never recorded
    #: one. Recovery reads these to take over only a run whose owner is gone (roadmap item 43);
    #: :mod:`sightline.ownership` says what "gone" means.
    owner_host: Mapped[str | None] = mapped_column(String(255), default=None)
    owner_pid: Mapped[int | None] = mapped_column(Integer, default=None)
    owner_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
    #: Who started the run, in sign-in mode (roadmap item 45): the signed-in subject's stable id,
    #: and the display name beside it for the admin's run list. The run reads Canvas with this
    #: subject's own token, and only this subject or an admin may see it, review it or export it.
    #: ``None`` for a run started in local mode or on the command line, and for every run recorded
    #: before the column existed: :mod:`sightline.access` shows those to an admin only in sign-in
    #: mode, and to the one local user in local mode.
    starter_subject: Mapped[str | None] = mapped_column(String(255), default=None)
    starter_name: Mapped[str | None] = mapped_column(String(128), default=None)
    #: Who cancelled the run while it was queued (roadmap item 46): the signed-in subject and the
    #: name beside it, or in local mode the Reviewer setting's name and no subject. Kept on the run
    #: rather than in its log, as the starter is: the log says what happened, not who.
    cancelled_by_subject: Mapped[str | None] = mapped_column(String(255), default=None)
    cancelled_by_name: Mapped[str | None] = mapped_column(String(128), default=None)

    courses: Mapped[list[RunCourse]] = relationship(
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="RunCourse.ordinal",
        lazy="selectin",
    )

    @property
    def is_terminal(self) -> bool:
        return RunStatus(self.status) in TERMINAL_STATUSES

    @property
    def status_label(self) -> str:
        """Human-facing status. The column is a plain string, so normalise on the way out."""
        status = RunStatus(self.status)
        return STATUS_LABELS.get(status, status.value.replace("_", " ").capitalize())


class RunCourse(Base):
    __tablename__ = "run_courses"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    ordinal: Mapped[int] = mapped_column(Integer, default=0)
    #: What the designer typed: a course id or a Canvas course URL. Not resolved here.
    course_ref: Mapped[str] = mapped_column(String(512))
    status: Mapped[RunStatus] = mapped_column(String(16), default=RunStatus.PENDING)
    #: The unattended stage this course reached. The names are :class:`sightline.batch.Stage`.
    stage: Mapped[str | None] = mapped_column(String(32), default=None)
    error: Mapped[str | None] = mapped_column(Text, default=None)
    #: When a person opened this course's review. **Null is the normal state and it is a gate.**
    #: Nothing may be exported for a course until this is set, and only a human action sets it
    #: (SPEC §09: nothing exports until a human has opened the review). The column lives here
    #: rather than on the run because a report is per course, and a batch where one course has
    #: been reviewed must not let the other fifteen out. See :mod:`sightline.batch.gate`.
    review_opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    #: The step the course is at inside its stage, as counts (roadmap item 70): the pages read and
    #: the export checks of acquire, the row, passage and calls of extract. Written as the stage
    #: goes, so a restart keeps where it got to; cleared when the course starts again. Its shape is
    #: :mod:`sightline.batch.steps`'s.
    progress: Mapped[dict | None] = mapped_column(JSON, default=None)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    run: Mapped[Run] = relationship(back_populates="courses")


class RunEvent(Base):
    __tablename__ = "run_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[str | None] = mapped_column(
        ForeignKey("run_courses.id", ondelete="CASCADE"), default=None, index=True
    )
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    level: Mapped[str] = mapped_column(String(8), default="info")
    stage: Mapped[str | None] = mapped_column(String(32), default=None)
    event: Mapped[str] = mapped_column(String(128))
    data: Mapped[dict | None] = mapped_column(JSON, default=None)


class RunCallTime(Base):
    """One model call a run made, and how long it took (roadmap item 70).

    The run page's estimate of what is left is the median of these rows for **its own run and the
    model the call went to** — never another run's, never another model's — so a run on a slower
    model, or the run before this one, cannot move it. Kept per call rather than as a running
    figure because a median cannot be updated from the last median, and because a restart has to
    find the calls the earlier attempt made.
    """

    __tablename__ = "run_call_times"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[str | None] = mapped_column(
        ForeignKey("run_courses.id", ondelete="CASCADE"), default=None
    )
    model: Mapped[str] = mapped_column(String(128))
    latency_ms: Mapped[float] = mapped_column(Float)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AppSecret(Base):
    """A credential the designer entered, encrypted.

    The column is named ``ciphertext`` rather than ``value`` on purpose: a schema is read by
    people, and a column called ``value`` invites the next person to put a plaintext token in it.
    Nothing in this table is readable without the key from :mod:`sightline.credentials`, which
    lives outside the database.
    """

    __tablename__ = "app_secrets"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class AppSetting(Base):
    """A preference the designer set on the settings screen, in plain text.

    Separate from ``app_secrets`` rather than sharing it, because the two have opposite
    requirements. A credential must be unreadable without a key; a preference must be readable by
    anyone looking at the database, or "why did this deployment not ask Canvas for an export?"
    becomes unanswerable from the artifact that travels.

    **Nothing secret belongs here.** A value in this table is readable by anyone who can read the
    run store.
    """

    __tablename__ = "app_settings"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(256))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class RatingOverride(Base):
    """A reviewer's rating for one row, stored beside the machine proposal it replaces.

    **This table is the calibration data** (SPEC §09): roadmap item 12b fits the per-defect costs
    against it, so both halves are kept whole. The machine side is what the effort model proposed —
    the rating, the rolled-up hours, the near-boundary marker if there was one, and the findings
    that were summed — and the human side is the rating a person chose instead.

    **Append-only. An override never overwrites.** A second override of the same row is a second
    record, and the store has no update or delete for this table: a reviewer changing their mind is
    itself information, and a machine proposal edited after the fact is no longer the proposal.

    The pack id *and version* are recorded because a band means something only against the bands
    it was cut from, and a pack revision can move them.

    A run nobody overrode writes nothing here. That is the ordinary case, not a gap.
    """

    __tablename__ = "rating_overrides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[str] = mapped_column(
        ForeignKey("run_courses.id", ondelete="CASCADE"), index=True
    )
    #: The row, keyed on its code — never on a position.
    criterion: Mapped[str] = mapped_column(String(64))
    pack_id: Mapped[str] = mapped_column(String(64))
    pack_version: Mapped[str] = mapped_column(String(64))

    #: The machine proposal. Internal rating names (:class:`sightline.rubric.states.Rating`).
    machine_rating: Mapped[str] = mapped_column(String(32))
    #: Rolled-up hours, or null when the row was never banded (Tier C/D, no coverage).
    machine_hours: Mapped[float | None] = mapped_column(Float, default=None)
    #: The near-boundary marker the row carried, as persisted, or null.
    machine_near_boundary: Mapped[dict | None] = mapped_column(JSON, default=None)
    #: The detector findings that were summed, one entry per finding.
    machine_findings: Mapped[list] = mapped_column(JSON, default=list)
    #: Whether the cost table behind ``machine_hours`` had been fitted when it was computed.
    effort_calibrated: Mapped[bool] = mapped_column(default=False)

    #: The human side.
    human_rating: Mapped[str] = mapped_column(String(32))
    #: Who set it — whatever identifier the review screen has for the person. Free text: the
    #: Reviewer setting in local mode, the signed-in display name in sign-in mode.
    reviewer: Mapped[str] = mapped_column(String(128))
    #: The signed-in subject's stable id (roadmap item 44), or null. Null on every record made in
    #: local mode and on every record a previous version made, which keep their name and no id.
    reviewer_subject: Mapped[str | None] = mapped_column(String(255), default=None)
    note: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SummaryEdit(Base):
    """A reviewer's text for one criterion's evidence summary (roadmap item 97).

    The run drafts each criterion's summary with the model; the reviewer may rewrite it on the
    review screen, and **the reviewer's text is what a report prints**. Saving the drafted text
    unchanged records it as the reviewer's too: an approval. **Append-only, like**
    :class:`RatingOverride`: saving again is a second record and the latest (by id) is the text; the
    earlier stays, because a summary rewritten is itself information. Recorded with who saved it,
    the display name and, in sign-in mode, the subject's stable id. A criterion nobody saved text
    for has no record, which reads as *the model's draft, not approved*.
    """

    __tablename__ = "summary_edits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[str] = mapped_column(
        ForeignKey("run_courses.id", ondelete="CASCADE"), index=True
    )
    #: The row, keyed on its code.
    criterion: Mapped[str] = mapped_column(String(64))
    text: Mapped[str] = mapped_column(Text)
    reviewer: Mapped[str] = mapped_column(String(128))
    reviewer_subject: Mapped[str | None] = mapped_column(String(255), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReviewMinutes(Base):
    """The minutes a reviewer spent reviewing one course, as they recorded them (roadmap item 88).

    The gold set's reviews are timed by the person doing them, so item 12b can fit effort against
    what a review actually took. **Append-only, like** :class:`RatingOverride`: recording again is
    a second record, and the latest (by id) is the figure; the earlier one stays, because a
    corrected figure is itself information. A course nobody timed has no record, which reads as
    *not recorded*, never as zero minutes.
    """

    __tablename__ = "review_minutes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[str] = mapped_column(
        ForeignKey("run_courses.id", ondelete="CASCADE"), index=True
    )
    #: Whole minutes, all of the review's sessions together.
    minutes: Mapped[int] = mapped_column(Integer)
    reviewer: Mapped[str] = mapped_column(String(128))
    reviewer_subject: Mapped[str | None] = mapped_column(String(255), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SuggestionJob(Base):
    """One request for revision suggestions, queued when a reviewer saves a rating (item 98).

    **The one table here that is updated in place**, because it is a queue: a job is ``pending``
    until the suggestion queue (:mod:`sightline.suggest.queue`) takes it, ``running`` while its one
    model call is made, then ``drafted``, ``refused``, ``failed`` or ``superseded``. What the model
    drafted is in :class:`Suggestion`, and what the reviewer did with it in
    :class:`SuggestionAction`, both append-only. A criterion's **latest job** (by id) is the one its
    drafts are current for; every earlier job's drafts are stale and never exported.

    The rating and the comment are copied from the rating record that queued the job, so the job
    says what it was asked from even after the reviewer has changed both.
    """

    __tablename__ = "suggestion_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[str] = mapped_column(
        ForeignKey("run_courses.id", ondelete="CASCADE"), index=True
    )
    criterion: Mapped[str] = mapped_column(String(64))
    #: The rating record that queued it (``rating_overrides.id``).
    override_id: Mapped[int] = mapped_column(Integer)
    #: The reviewer's rating, an internal rating name, and their comment, as saved.
    rating: Mapped[str] = mapped_column(String(32))
    note: Mapped[str | None] = mapped_column(Text, default=None)
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    #: Why it was refused or failed: reasons and the host's words, never course text.
    detail: Mapped[dict | None] = mapped_column(JSON, default=None)
    model: Mapped[str | None] = mapped_column(String(255), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)


class Suggestion(Base):
    """One revision suggestion the model drafted for a job (roadmap item 98). Append-only.

    Written only for a draft that passed :func:`sightline.suggest.check.check_suggestions`. The
    model's words are kept as drafted; the reviewer's accepted or edited text is in
    :class:`SuggestionAction`. ``optional`` marks the one enhancement a criterion rated
    Sufficiently Present may carry.
    """

    __tablename__ = "suggestions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("suggestion_jobs.id", ondelete="CASCADE"), index=True
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("run_courses.id", ondelete="CASCADE"), index=True
    )
    criterion: Mapped[str] = mapped_column(String(64))
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    #: The Canvas items it concerns, as :meth:`sightline.detect.base.Location.to_dict` writes them.
    places: Mapped[list] = mapped_column(JSON, default=list)
    optional: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SuggestionAction(Base):
    """What a reviewer did with one suggestion: accepted, edited or deleted it (roadmap item 98).

    **Append-only, like** :class:`RatingOverride`: the latest action (by id) is the suggestion's
    state, and the earlier ones stay. ``edit`` carries the reviewer's text and counts as accepting
    it; ``accept`` carries the model's text as it stood. Recorded with the display name and, in
    sign-in mode, the subject's stable id. A suggestion with no action is a draft, never exported.
    """

    __tablename__ = "suggestion_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    suggestion_id: Mapped[int] = mapped_column(
        ForeignKey("suggestions.id", ondelete="CASCADE"), index=True
    )
    course_id: Mapped[str] = mapped_column(
        ForeignKey("run_courses.id", ondelete="CASCADE"), index=True
    )
    action: Mapped[str] = mapped_column(String(16))
    text: Mapped[str | None] = mapped_column(Text, default=None)
    reviewer: Mapped[str] = mapped_column(String(128))
    reviewer_subject: Mapped[str | None] = mapped_column(String(255), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
