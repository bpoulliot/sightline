"""Cancel a run that has started (roadmap item 69, SPEC §09).

*Cancel this run* answers a pending or running run, not only a queued one, for the same people as
item 46 (the starter or an admin; 404 to anybody else), recorded the same way, and through a
confirm step, because a cancelled run is never resumed. The store's status change is a
compare-and-set against the run finishing on its own, and the task executing the run is then
cancelled with its own signal — the shutdown :class:`asyncio.CancelledError` still means
*interrupted*. The in-flight model call is abandoned and its connection closed. The courses
already reviewed keep their reviews; the course in progress is cancelled at the stage it reached.
A restart does not resume a cancelled run, and ``python -m sightline.batch resume`` refuses one. A
run another live process is executing is that process's to stop, and its page names the process.

The model host here is a local socket that reads a request and never answers, and records when the
client goes away: the way to see the call abandoned without a model host. Nothing reaches a Canvas
instance or a model host.
"""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from cryptography.fernet import Fernet

from canvas_recordings import EXAMPLE_BASE_URL, FAKE_TOKEN
from form_clients import FormClient
from run_owners import OTHER_HOST, dead_pid, live_process, set_owner, this_host
from sightline import app as app_module
from sightline.app import create_app
from sightline.batch import (
    DEFAULT_RUBRIC_PACK,
    BatchRunner,
    CourseWork,
    Stage,
    StageOutcome,
    pipeline_factory,
)
from sightline.batch.__main__ import main as batch_main
from sightline.config import Settings, reset_settings_cache
from sightline.llm.client import ModelCard, OllamaClient, Thinking
from sightline.models import RunStatus
from sightline.paths import DataPaths
from sightline.runner import BackgroundRunner, Cancel
from sightline.store import RunStore

REPO = Path(__file__).resolve().parents[1]
SAMPLE_REVIEW = REPO / "examples" / "sample-report" / "review.json"
PACK = DEFAULT_RUBRIC_PACK
MODEL = "llama3.1:8b"
#: A documentation address (RFC 5737). Never reached: the app's pipeline is a fixture.
MODEL_HOST = "http://192.0.2.10:11434"
WAIT_SECONDS = 30.0
POLL = 0.02


def text_of(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split()).replace("&#39;", "'")


def status(store: RunStore, run_id: str) -> RunStatus:
    run = store.get_run(run_id)
    assert run is not None
    return RunStatus(run.status)


def course_states(store: RunStore, run_id: str) -> list[tuple[str, str | None]]:
    run = store.get_run(run_id)
    assert run is not None
    return [
        (RunStatus(course.status).value, course.stage)
        for course in sorted(run.courses, key=lambda c: c.ordinal)
    ]


def cancel_events(store: RunStore, run_id: str) -> list[Any]:
    return [event for event in store.events_in_order(run_id) if event.event == "run_cancelled"]


async def until(condition: Any, *, what: str) -> None:
    deadline = time.monotonic() + WAIT_SECONDS
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError(f"timed out waiting for {what}")
        await asyncio.sleep(0.01)


# -- a pipeline that holds one course at a stage -------------------------------------------------


class HeldPipeline:
    """Five stages and the committed sample review. A course whose reference is in ``hold`` waits
    at ``at`` until the gate opens, and records whether it was cancelled there."""

    def __init__(self, gate: threading.Event, hold: set[str], at: Stage = Stage.ACQUIRE) -> None:
        self.gate = gate
        self.hold = hold
        self.at = at
        self.cancelled_in: list[tuple[str, Stage]] = []
        self.finished: list[str] = []
        self.review_payload = json.loads(SAMPLE_REVIEW.read_text(encoding="utf-8"))

    async def run(self, stage: Stage, work: CourseWork) -> StageOutcome:
        if stage is self.at and work.reference in self.hold:
            try:
                while not self.gate.is_set():
                    await asyncio.sleep(0.01)
            except asyncio.CancelledError:
                self.cancelled_in.append((work.reference, stage))
                raise
        if stage is Stage.SCORE:
            self.finished.append(work.reference)
        return work.record(
            StageOutcome(stage=stage, examined=2, statement=f"{stage.title}: 2 examined.")
        )

    def review(self, work: CourseWork) -> Mapping[str, Any]:
        return self.review_payload


# -- the app, local mode --------------------------------------------------------------------------


@pytest.fixture
def gate() -> Iterator[threading.Event]:
    released = threading.Event()
    yield released
    released.set()


@pytest.fixture
def held(gate: threading.Event) -> HeldPipeline:
    return HeldPipeline(gate, hold={"4511"})


@pytest.fixture
def client(
    settings: Settings, held: HeldPipeline, monkeypatch: pytest.MonkeyPatch
) -> Iterator[FormClient]:
    monkeypatch.setattr(app_module, "live_pipeline_factory", lambda **_: pipeline_factory(held))
    with FormClient(create_app(settings)) as test_client:
        test_client.app.state.runner.poll_seconds = POLL  # type: ignore[attr-defined]
        credentials = test_client.app.state.credentials  # type: ignore[attr-defined]
        credentials.save_canvas(base_url=EXAMPLE_BASE_URL, token=FAKE_TOKEN)
        preferences = test_client.app.state.preferences  # type: ignore[attr-defined]
        preferences.set_reviewer("Fake Reviewer")
        preferences.set_model_host(MODEL_HOST)
        preferences.set_review_model(MODEL)
        yield test_client


def start(client: FormClient, *courses: str) -> str:
    data: dict[str, Any] = {"course": list(courses), "rubric": PACK}
    data.update({f"label-{course}": f"Sample Course {course}" for course in courses})
    response = client.post("/runs", data=data, follow_redirects=False)
    assert response.status_code == 303, response.text[:2000]
    return response.headers["location"].removeprefix("/runs/")


def progress(client: FormClient, run_id: str) -> dict[str, Any]:
    return client.get(f"/api/runs/{run_id}").json()


def wait_for(client: FormClient, what: str, condition: Any) -> dict[str, Any]:
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        result = condition()
        if result:
            return result
        if time.monotonic() > deadline:
            raise AssertionError(f"timed out waiting for {what}")
        time.sleep(0.02)


def wait_status(client: FormClient, run_id: str, wanted: str) -> dict[str, Any]:
    return wait_for(
        client,
        f"run {run_id} to be {wanted}",
        lambda: (payload := progress(client, run_id))["status"] == wanted and payload,
    )


def store_of(client: FormClient) -> RunStore:
    return client.app.state.store  # type: ignore[no-any-return,attr-defined]


def test_cancel_while_acquiring_keeps_the_reviewed_course_and_starts_the_next_run(
    client: FormClient, held: HeldPipeline
) -> None:
    run_id = start(client, "4510", "4511")
    store = store_of(client)
    wait_for(
        client,
        "course 2 to reach acquisition",
        lambda: course_states(store, run_id) == [("succeeded", "score"), ("running", "acquire")],
    )
    following = start(client, "4512")
    assert progress(client, following)["status"] == "queued"

    page = text_of(client.get(f"/runs/{run_id}").text)
    assert "Cancel this run…" in page

    # The confirm step says what stops and what stays, and changes nothing.
    confirm = client.get(f"/runs/{run_id}/cancel")
    assert confirm.status_code == 200
    said = text_of(confirm.text)
    assert "A cancelled run cannot be resumed" in said
    assert "Course 2 stops now, during the stage Acquire and normalize the course" in said
    assert "1 course(s) already reviewed keep their reviews" in said
    assert status(store, run_id) is RunStatus.RUNNING

    response = client.post(
        f"/runs/{run_id}/cancel", data={"confirm": "yes"}, follow_redirects=False
    )
    assert response.status_code == 303 and response.headers["location"] == f"/runs/{run_id}"
    wait_status(client, run_id, "cancelled")
    wait_for(client, "the held stage to see the cancel", lambda: held.cancelled_in)
    assert held.cancelled_in == [("4511", Stage.ACQUIRE)]
    assert held.finished[:1] == ["4510"] and "4511" not in held.finished

    # The reviewed course keeps its review; the course in progress stops where it was.
    assert course_states(store, run_id) == [("succeeded", "score"), ("cancelled", "acquire")]
    run = store.get_run(run_id)
    assert run is not None and run.finished_at is not None
    assert (run.cancelled_by_subject, run.cancelled_by_name) == (None, "Fake Reviewer")
    assert run.owner_host is None and run.owner_pid is None
    (event,) = cancel_events(store, run_id)
    assert event.data["reason"] == "Cancelled while running, during the acquire stage of course 2."
    assert "Fake Reviewer" not in json.dumps(event.data)
    events = [event.event for event in store.events_in_order(run_id)]
    assert "run_interrupted" not in events and "run_failed" not in events
    assert "batch_summary" not in events

    page = text_of(client.get(f"/runs/{run_id}").text)
    assert "Cancelled by Fake Reviewer, while it was running" in page
    assert "Cancelled while running, during the acquire stage of course 2." in page
    assert "Stopped in stage: Acquire and normalize the course" in page
    assert "Open the review" in page  # course 1's, still there
    assert "the run was cancelled before it was reviewed" in page  # course 2's export reason
    assert "Cancel this run" not in page
    assert "sightline.batch resume" not in page.split("Run log")[0]

    # The queue goes on with the run behind it.
    wait_status(client, following, "succeeded")


def test_cancel_needs_the_confirm_step(client: FormClient) -> None:
    run_id = start(client, "4511")
    store = store_of(client)
    wait_for(client, "acquisition", lambda: course_states(store, run_id)[0][0] == "running")
    answered = client.post(f"/runs/{run_id}/cancel", follow_redirects=False)
    assert answered.status_code == 200
    assert "cannot be resumed" in text_of(answered.text)
    refused = client.post(f"/runs/{run_id}/cancel", data={"confirm": "no"}, follow_redirects=False)
    assert refused.status_code == 200
    assert status(store, run_id) is RunStatus.RUNNING
    assert not cancel_events(store, run_id)


def test_a_run_that_finished_first_is_not_cancelled(
    client: FormClient, gate: threading.Event
) -> None:
    run_id = start(client, "4511")
    gate.set()
    wait_status(client, run_id, "succeeded")
    # The confirm page is not offered for a run that has ended; the page says how it ended.
    assert client.get(f"/runs/{run_id}/cancel", follow_redirects=False).status_code == 303
    response = client.post(
        f"/runs/{run_id}/cancel", data={"confirm": "yes"}, follow_redirects=False
    )
    assert response.status_code == 409
    assert f"Run {run_id[:8]} was not cancelled: it is completed." in text_of(response.text)
    store = store_of(client)
    run = store.get_run(run_id)
    assert run is not None and RunStatus(run.status) is RunStatus.SUCCEEDED
    assert run.cancelled_by_name is None and not cancel_events(store, run_id)


@pytest.mark.parametrize("where", ["another host", "this host"])
def test_a_run_another_live_process_executes_names_it_and_offers_no_button(
    client: FormClient, where: str
) -> None:
    store = store_of(client)
    run_id = store.create_run(["4400"], rubric_pack=PACK)
    with live_process() as pid:
        host, pid = (OTHER_HOST, 7) if where == "another host" else (this_host(), pid)
        set_owner(store, run_id, host=host, pid=pid)
        page = text_of(client.get(f"/runs/{run_id}").text)
        assert f"process {pid} on host {host} is executing it" in page
        assert "only that process can stop it" in page
        assert "Cancel this run" not in page

        confirm = client.get(f"/runs/{run_id}/cancel")
        assert confirm.status_code == 409
        assert f"process {pid} on host {host}" in text_of(confirm.text)
        assert "Cancel this run" not in text_of(confirm.text)

        response = client.post(
            f"/runs/{run_id}/cancel", data={"confirm": "yes"}, follow_redirects=False
        )
        assert response.status_code == 409
        said = text_of(response.text)
        assert f"was not cancelled: another process is executing it — process {pid} on host" in said
        assert f"process {pid} on host {host}" in said and "Ctrl-C" in said
        run = store.get_run(run_id)
        assert run is not None and RunStatus(run.status) is RunStatus.RUNNING
        assert (run.owner_host, run.owner_pid) == (host, pid)
        assert run.cancelled_by_name is None and not cancel_events(store, run_id)


def test_a_restarted_app_does_not_resume_a_cancelled_run(
    settings: Settings, gate: threading.Event, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = RunStore.open(settings.paths.ensure())
    cancelled = store.create_run(["4511"], rubric_pack=PACK)
    # A run its app was executing, cancelled; then the app stopped before it could clear the
    # owner record — the worst case a restart can find.
    set_owner(store, cancelled, host=this_host(), pid=dead_pid())
    assert store.cancel_started(cancelled, owner_host=this_host(), owner_pid=None) is None
    run = store.get_run(cancelled)
    assert run is not None
    assert store.cancel_started(cancelled, owner_host=run.owner_host, owner_pid=run.owner_pid)
    store.dispose()
    pipeline = HeldPipeline(gate, hold=set())
    monkeypatch.setattr(app_module, "live_pipeline_factory", lambda **_: pipeline_factory(pipeline))
    with FormClient(create_app(settings)) as restarted:
        time.sleep(0.2)
        assert progress(restarted, cancelled)["status"] == "cancelled"
        assert pipeline.finished == []
        page = text_of(restarted.get(f"/runs/{cancelled}").text)
        assert (
            "Cancel this run" not in page
            and "sightline.batch resume" not in page.split("Run log")[0]
        )


# -- the screens, sign-in mode --------------------------------------------------------------------

SECRET = "fake-proxy-secret-0000000000000000000000"
MASTER_KEY = Fernet.generate_key().decode()
ADMIN_GROUP = "fake-sightline-admins"
ALICE = "fake-subject-alice-0001"
BOB = "fake-subject-bob-0002"
ADMIN = "fake-subject-admin-0003"


def headers_for(subject: str) -> dict[str, str]:
    sent = {
        "X-Sightline-Proxy-Secret": SECRET,
        "X-authentik-uid": subject,
        "X-authentik-name": f"Person {subject[-4:]}",
    }
    if subject == ADMIN:
        sent["X-authentik-groups"] = f"fake-staff|{ADMIN_GROUP}"
    return sent


class SignedIn(FormClient):
    def as_(self, subject: str, method: str, url: str, **kwargs: Any) -> Any:
        self.subject = subject
        return self.request(method, url, headers=headers_for(subject), **kwargs)


@pytest.fixture
def signed_in(data_root: Path) -> Iterator[SignedIn]:
    settings = Settings(
        _env_file=None,
        data_dir=data_root,
        tokens_css_path=REPO / "docs" / "tokens.css",
        log_format="json",
        signin=True,
        signin_secret=SECRET,
        secret_key=MASTER_KEY,
        signin_admin_group=ADMIN_GROUP,
    )
    with SignedIn(create_app(settings)) as test_client:
        yield test_client


def alices_running_run(client: SignedIn) -> tuple[RunStore, str]:
    """Alice's run, recorded running by a process of this host's that has gone: nobody's task."""
    store: RunStore = client.app.state.store  # type: ignore[attr-defined]
    run_id = store.create_run(
        ["4411"], rubric_pack=PACK, starter_subject=ALICE, starter_name="Person 0001"
    )
    set_owner(store, run_id, host=this_host(), pid=dead_pid())
    return store, run_id


def test_nobody_else_can_cancel_a_running_run(signed_in: SignedIn) -> None:
    store, alices = alices_running_run(signed_in)
    unknown = "0123456789abcdef"
    for method, data in (("GET", None), ("POST", {"confirm": "yes"})):
        response = signed_in.as_(
            BOB, method, f"/runs/{alices}/cancel", data=data, follow_redirects=False
        )
        missing = signed_in.as_(
            BOB, method, f"/runs/{unknown}/cancel", data=data, follow_redirects=False
        )
        assert response.status_code == missing.status_code == 404
        assert text_of(response.text).replace(alices, "ID") == text_of(missing.text).replace(
            unknown, "ID"
        )
    assert status(store, alices) is RunStatus.RUNNING
    assert not cancel_events(store, alices)


def test_the_starter_cancels_their_running_run(signed_in: SignedIn) -> None:
    store, alices = alices_running_run(signed_in)
    assert "Cancel this run…" in text_of(signed_in.as_(ALICE, "GET", f"/runs/{alices}").text)
    response = signed_in.as_(
        ALICE, "POST", f"/runs/{alices}/cancel", data={"confirm": "yes"}, follow_redirects=False
    )
    assert response.status_code == 303
    run = store.get_run(alices)
    assert run is not None and RunStatus(run.status) is RunStatus.CANCELLED
    assert (run.cancelled_by_subject, run.cancelled_by_name) == (ALICE, "Person 0001")
    assert "Cancelled by you, while it was running" in text_of(
        signed_in.as_(ALICE, "GET", f"/runs/{alices}").text
    )
    assert "Cancelled by Person 0001, while it was running" in text_of(
        signed_in.as_(ADMIN, "GET", f"/runs/{alices}").text
    )


def test_an_admin_cancels_somebody_elses_running_run(signed_in: SignedIn) -> None:
    store, alices = alices_running_run(signed_in)
    response = signed_in.as_(
        ADMIN, "POST", f"/runs/{alices}/cancel", data={"confirm": "yes"}, follow_redirects=False
    )
    assert response.status_code == 303
    run = store.get_run(alices)
    assert run is not None and RunStatus(run.status) is RunStatus.CANCELLED
    assert (run.cancelled_by_subject, run.cancelled_by_name) == (ADMIN, "Person 0003")
    alice_reads = text_of(signed_in.as_(ALICE, "GET", f"/runs/{alices}").text)
    assert "Cancelled by an admin, while it was running" in alice_reads
    assert "Person 0003" not in alice_reads


# -- the runner: the signal, the race, shutdown, restart ------------------------------------------


class Holding:
    """A handler that waits to be released, then marks what it would have finished."""

    def __init__(self) -> None:
        self.release = asyncio.Event()
        self.began: list[str] = []
        self.completed: list[str] = []
        self.cancelled: list[str] = []

    async def __call__(self, run_id: str) -> None:
        self.began.append(run_id)
        try:
            await self.release.wait()
        except asyncio.CancelledError:
            self.cancelled.append(run_id)
            raise
        self.completed.append(run_id)


def test_shutdown_still_leaves_a_running_run_interrupted(paths: DataPaths) -> None:
    async def scenario() -> None:
        store = RunStore.open(paths)
        handler = Holding()
        runner = BackgroundRunner(store, handler, poll_seconds=POLL)
        run_id = store.create_run(["4400"], rubric_pack=PACK)
        task = runner.submit(run_id)
        await until(lambda: handler.began == [run_id], what="the run to begin")
        await runner.shutdown()
        assert task.cancelled()
        assert handler.cancelled == [run_id]
        assert status(store, run_id) is RunStatus.INTERRUPTED
        assert [run.id for run in store.resumable_runs()] == [run_id]
        assert not cancel_events(store, run_id)
        store.dispose()

    asyncio.run(scenario())


def test_a_cancel_is_its_own_signal_and_survives_shutdown_and_restart(paths: DataPaths) -> None:
    async def scenario() -> str:
        store = RunStore.open(paths)
        handler = Holding()
        runner = BackgroundRunner(store, handler, poll_seconds=POLL)
        run_id = store.create_run(["4400", "4401"], rubric_pack=PACK)
        task = runner.submit(run_id)
        await until(lambda: handler.began == [run_id], what="the run to begin")
        result = runner.cancel_started(run_id, name="Fake Reviewer")
        assert result.outcome is Cancel.CANCELLED
        assert status(store, run_id) is RunStatus.CANCELLED  # written before the task stops
        await task  # ends quietly: a person's cancel is not an exception for whoever awaits it
        assert not task.cancelled()
        assert handler.cancelled == [run_id] and handler.completed == []
        await runner.shutdown()
        assert status(store, run_id) is RunStatus.CANCELLED
        assert not runner._cancelling
        store.dispose()
        return run_id

    run_id = asyncio.run(scenario())

    async def after_restart() -> None:
        store = RunStore.open(paths)
        handler = Holding()
        runner = BackgroundRunner(store, handler, poll_seconds=POLL)
        try:
            assert runner.recover() == []
            assert runner.resume_all() == []
            runner.start_queue()
            await asyncio.sleep(0.1)
            assert handler.began == []
            assert status(store, run_id) is RunStatus.CANCELLED
            assert course_states(store, run_id) == [("cancelled", None), ("cancelled", None)]
        finally:
            await runner.shutdown()
            store.dispose()

    asyncio.run(after_restart())


def test_the_finish_does_not_overwrite_a_cancel_that_landed_first(paths: DataPaths) -> None:
    """The cancel lands while the run is on its last step: the finishing writes are refused."""
    store = RunStore.open(paths)
    run_id = store.create_run(["4400"], rubric_pack=PACK)
    set_owner(store, run_id, host=this_host(), pid=dead_pid())
    (course,) = store.get_run(run_id).courses  # type: ignore[union-attr]
    store.set_course_status(course.id, RunStatus.RUNNING, stage="score")
    run = store.get_run(run_id)
    assert run is not None
    at = store.cancel_started(run_id, owner_host=run.owner_host, owner_pid=run.owner_pid)
    assert at is not None and (at.ordinal, at.stage) == (0, "score")
    # What the batch would write next, finishing on its own.
    store.set_course_stage(course.id, "score")
    store.set_course_status(course.id, RunStatus.SUCCEEDED, stage="score")
    assert store.set_run_status(run_id, RunStatus.SUCCEEDED) is False
    assert store.set_run_status(run_id, RunStatus.INTERRUPTED) is False
    assert status(store, run_id) is RunStatus.CANCELLED
    assert course_states(store, run_id) == [("cancelled", "score")]
    # And the other way: the finish landed first, so the cancel is refused and writes nothing.
    finished = store.create_run(["4401"], rubric_pack=PACK)
    set_owner(store, finished, host=this_host(), pid=dead_pid())
    assert store.set_run_status(finished, RunStatus.SUCCEEDED)
    run = store.get_run(finished)
    assert run is not None
    refused = store.cancel_started(finished, owner_host=run.owner_host, owner_pid=run.owner_pid)
    assert refused is None
    run = store.get_run(finished)
    assert run is not None and RunStatus(run.status) is RunStatus.SUCCEEDED
    assert run.cancelled_by_name is None and not cancel_events(store, finished)
    store.dispose()


def test_the_run_finishing_first_leaves_nothing_to_cancel_in_the_runner(paths: DataPaths) -> None:
    async def scenario() -> None:
        store = RunStore.open(paths)
        handler = Holding()
        runner = BackgroundRunner(store, handler, poll_seconds=POLL)
        try:
            run_id = store.create_run(["4400"], rubric_pack=PACK)
            task = runner.submit(run_id)
            await until(lambda: handler.began == [run_id], what="the run to begin")
            handler.release.set()
            await task
            result = runner.cancel_started(run_id, name="Fake Reviewer")
            assert result.outcome is Cancel.NOT_STARTED_OR_OVER
            assert RunStatus(result.run.status) is RunStatus.SUCCEEDED
            assert not cancel_events(store, run_id)
        finally:
            await runner.shutdown()
            store.dispose()

    asyncio.run(scenario())


def test_a_pending_run_cancelled_before_its_task_begins_is_never_executed(
    paths: DataPaths,
) -> None:
    async def scenario() -> None:
        store = RunStore.open(paths)
        handler = Holding()
        handler.release.set()
        runner = BackgroundRunner(store, handler, poll_seconds=POLL)
        try:
            first, second = (store.create_run([ref], rubric_pack=PACK) for ref in ("44", "45"))
            # Both resumable; the restart's resume loop takes them one after the other.
            handler.release.clear()
            assert runner.resume_all() == [first, second]
            await until(lambda: handler.began == [first], what="the first resumed run")
            # The second waits behind it, and its task has not begun: cancelled there.
            result = runner.cancel_started(second, name="Fake Reviewer")
            assert result.outcome is Cancel.CANCELLED and result.at is not None
            assert result.at.reason == "Cancelled before it started: no course had begun."
            # And one whose task exists but has not taken a step.
            third = store.create_run(["46"], rubric_pack=PACK)
            task = runner.submit(third)
            assert runner.cancel_started(third).outcome is Cancel.CANCELLED
            await task
            assert not task.cancelled()
            handler.release.set()
            await until(lambda: runner._resume is not None and runner._resume.done(), what="it")
            assert not runner._resume.cancelled()  # type: ignore[union-attr]
            assert handler.began == [first]
            assert status(store, first) is RunStatus.SUCCEEDED
            assert status(store, second) is RunStatus.CANCELLED
            assert status(store, third) is RunStatus.CANCELLED
        finally:
            await runner.shutdown()
            store.dispose()

    asyncio.run(scenario())


def test_another_live_process_s_run_is_refused_by_the_runner(paths: DataPaths) -> None:
    async def scenario() -> None:
        store = RunStore.open(paths)
        runner = BackgroundRunner(store, Holding(), poll_seconds=POLL)
        try:
            run_id = store.create_run(["4400"], rubric_pack=PACK)
            set_owner(store, run_id, host=OTHER_HOST, pid=7)
            result = runner.cancel_started(run_id)
            assert result.outcome is Cancel.OWNED_ELSEWHERE
            assert result.owner is not None
            assert (result.owner.host, result.owner.pid) == (OTHER_HOST, 7)
            assert status(store, run_id) is RunStatus.RUNNING
            # The compare-and-set itself refuses an owner record that changed since it was read.
            assert store.cancel_started(run_id, owner_host=None, owner_pid=None) is None
            assert status(store, run_id) is RunStatus.RUNNING
        finally:
            await runner.shutdown()
            store.dispose()

    asyncio.run(scenario())


def test_resuming_a_cancelled_run_on_the_command_line_is_refused(
    monkeypatch: pytest.MonkeyPatch,
    data_root: Path,
    repo_root: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("SIGHTLINE_DATA_DIR", str(data_root))
    monkeypatch.chdir(repo_root)
    reset_settings_cache()
    try:
        store = RunStore.open(DataPaths.from_setting(data_root))
        run_id = store.create_run(["4400"], rubric_pack=PACK)
        set_owner(store, run_id, host=this_host(), pid=dead_pid())
        run = store.get_run(run_id)
        assert run is not None
        assert store.cancel_started(run_id, owner_host=run.owner_host, owner_pid=run.owner_pid)
        store.dispose()
        assert batch_main(["resume", run_id]) == 2
        assert f"Run {run_id} was cancelled, so it cannot be resumed." in capsys.readouterr().err
        store = RunStore.open(DataPaths.from_setting(data_root))
        assert status(store, run_id) is RunStatus.CANCELLED
        assert not [e for e in store.events_in_order(run_id) if e.event == "batch_started"]
        store.dispose()
    finally:
        reset_settings_cache()


# -- the model call in flight ---------------------------------------------------------------------


class SilentModelHost:
    """A local socket that takes one request and never answers, and records the client leaving.

    What it shows is what the client does when its task is cancelled: whether it closes the
    connection, which is the signal an HTTP server has that nobody is waiting any more. Ollama's
    side of it — whether it stops generating — is read from its source and recorded in the
    roadmap; it is not measured here, and the shared model host is not used to find out.
    """

    def __init__(self) -> None:
        self.requested = asyncio.Event()
        self.closed = asyncio.Event()
        self.request_line = b""
        self.server: asyncio.Server | None = None

    async def start(self) -> str:
        self.server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        port = self.server.sockets[0].getsockname()[1]
        return f"http://127.0.0.1:{port}"

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.request_line = await reader.readline()
        self.requested.set()
        while await reader.read(65536):  # the rest of the request; then EOF when the client goes
            pass
        self.closed.set()
        writer.close()

    async def stop(self) -> None:
        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()


class ModelPipeline:
    """Acquire and detect at once; extraction makes one chat call to the silent host."""

    def __init__(self, client: OllamaClient) -> None:
        self.client = client
        self.calls_cancelled = 0

    async def run(self, stage: Stage, work: CourseWork) -> StageOutcome:
        if stage is Stage.EXTRACT:
            card = ModelCard(name="fake-model:1b", capabilities=("completion",))
            try:
                await self.client.chat(
                    card,
                    [{"role": "user", "content": "Quote the passage."}],
                    thinking=Thinking.OFF,
                    operation="test_cancel",
                    require_usable=False,
                )
            except asyncio.CancelledError:
                self.calls_cancelled += 1
                raise
        return work.record(StageOutcome(stage=stage, examined=1, statement="1 examined."))

    def review(self, work: CourseWork) -> Mapping[str, Any]:
        return {"course": work.reference}


def test_cancel_while_extracting_abandons_the_model_call(paths: DataPaths) -> None:
    async def scenario() -> None:
        host = SilentModelHost()
        endpoint = await host.start()
        client = OllamaClient(endpoint, timeout=600.0)
        pipeline = ModelPipeline(client)
        store = RunStore.open(paths)
        batch = BatchRunner(store, paths, pipeline_factory(pipeline))
        runner = BackgroundRunner(store, batch.handle, poll_seconds=POLL)
        try:
            run_id = store.create_run(["4400"], rubric_pack=PACK)
            runner.submit(run_id)
            await asyncio.wait_for(host.requested.wait(), WAIT_SECONDS)
            assert host.request_line.startswith(b"POST /api/chat ")
            # The probe's other direction: while the call is waited on, the client stays.
            await asyncio.sleep(0.3)
            assert not host.closed.is_set()
            assert course_states(store, run_id) == [("running", "extract")]

            result = runner.cancel_started(run_id, name="Fake Reviewer")
            assert result.outcome is Cancel.CANCELLED
            await asyncio.wait_for(host.closed.wait(), WAIT_SECONDS)
            await until(lambda: pipeline.calls_cancelled == 1, what="the call to be cancelled")
            await until(lambda: not runner.active_run_ids, what="the task to end")
            assert status(store, run_id) is RunStatus.CANCELLED
            assert course_states(store, run_id) == [("cancelled", "extract")]
            (event,) = cancel_events(store, run_id)
            assert event.data["reason"] == (
                "Cancelled while running, during the extract stage of course 1."
            )
            events = [event.event for event in store.events_in_order(run_id)]
            assert "run_failed" not in events and "stage_failed" not in events
        finally:
            await runner.shutdown()
            await client.aclose()
            await host.stop()
            store.dispose()

    asyncio.run(scenario())
