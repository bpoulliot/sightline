"""Revision suggestions, drafted by the model when a rating is saved (roadmap item 98).

The check a draft must pass, the queue that drafts behind any run and never beside one, the review
screen's accept, edit and delete forms (each with its CSRF token), what persists per subject, and
what the export prints: accepted text only, never a draft, a deleted suggestion or a stale one.
The model is a fake host throughout; no test reaches a model host or Canvas.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient as PlainClient

import ollama_recordings as recordings
from export_helpers import rate_every_criterion
from form_clients import FormClient as TestClient
from pdf_reader import read_pdf
from sightline.app import create_app
from sightline.batch.gate import ExportGate
from sightline.config import Settings
from sightline.csrf import FIELD, REFUSED_SUMMARY
from sightline.llm.client import OllamaClient
from sightline.paths import DataPaths
from sightline.report import build_report, parse_review, to_pdf
from sightline.report.model import rating_word
from sightline.report.pdf import COURSE_REPORT_FILENAME, EVIDENCE_FILENAME
from sightline.review import Reviewer
from sightline.review import routes as review_routes
from sightline.rubric.states import Rating
from sightline.store import RunStore
from sightline.suggest import Accepted, accepted_suggestions, should_queue
from sightline.suggest.brief import (
    MOST,
    DraftSuggestion,
    Refusal,
    build_brief,
    check_suggestions,
    parse_suggestions,
)
from sightline.suggest.draft import SYSTEM_PROMPT
from sightline.suggest.queue import SuggestionQueue
from sightline.summary import rating_words
from test_review_screen import (
    OPENED,
    REVIEWER,
    SAMPLE,
    articles,
    category,
    finished_course,
    parse,
    set_reviewer,
)

MODEL = "llama3.1:8b"
#: A routed row of the sample review whose evidence names the syllabus, Start Here and the schedule.
CODE = "ENIN 7"
SECTION = "ENIN"


# -- the check -------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def loaded():
    return parse_review(SAMPLE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def payload() -> dict[str, Any]:
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def words(loaded) -> tuple[str, ...]:
    return rating_words(loaded.projection.rating_scale or loaded.pack.rating_scale)


def brief_for(loaded, rating: Rating, note: str | None = "Check the syllabus."):
    row = loaded.projection.row(CODE)
    assert row is not None
    return build_brief(
        row,
        loaded.projection.rows,
        report=loaded.report,
        extractions=loaded.extractions,
        rating=rating,
        rating_word=rating_word(loaded, rating),
        note=note,
        summary=None,
    )


def reasons(notes) -> list[Refusal]:
    return [note.reason for note in notes]


def test_a_draft_naming_its_canvas_items_passes_and_the_brief_lists_them(loaded, words) -> None:
    brief = brief_for(loaded, Rating.MINOR)
    prompt = brief.prompt()
    assert "- Syllabus (syllabus); id P1" in prompt
    assert "The reviewer's rating: Minor Revision" in prompt
    assert "The reviewer's comment: Check the syllabus." in prompt
    drafted = (
        DraftSuggestion("Add a list of discussion activities to Start Here.", ("P2",)),
        DraftSuggestion("Link the Syllabus from Course Schedule.", ("P1", "P3")),
    )
    assert check_suggestions(drafted, brief, rating_words=words) == ()


@pytest.mark.parametrize(
    ("text", "places", "reason"),
    [
        ("Add a weekly discussion.", ("P1",), Refusal.UNNAMED),
        ("Add a weekly discussion to Start Here.", (), Refusal.NO_PLACE),
        ("Add a weekly discussion to Start Here.", ("P99",), Refusal.UNKNOWN_PLACE),
        ("Add a weekly discussion to Start Here (P2).", ("P2",), Refusal.ID_IN_TEXT),
        ("Add 57 weekly discussions to Start Here.", ("P2",), Refusal.NUMBER),
        ('Replace "Read me first" in Start Here.', ("P2",), Refusal.QUOTE),
        ("Start Here is poor; add a weekly discussion.", ("P2",), Refusal.REGISTER),
        ("Start Here needs a Major Revision.", ("P2",), Refusal.RATING),
        ("Add a weekly discussion to Start Here. " + "x" * 400, ("P2",), Refusal.LONG),
        ("   ", ("P2",), Refusal.EMPTY),
    ],
)
def test_each_refusal_fires_and_a_good_suggestion_beside_it_does_not(
    loaded, words, text, places, reason
) -> None:
    brief = brief_for(loaded, Rating.MINOR)
    good = DraftSuggestion("Add a list of discussion activities to Start Here.", ("P2",))
    notes = check_suggestions((good, DraftSuggestion(text, places)), brief, rating_words=words)
    assert reason in reasons(notes)
    assert {note.suggestion for note in notes} == {2}, "the good suggestion is not refused"


def test_quoting_the_course_exactly_is_allowed(loaded, words) -> None:
    brief = brief_for(loaded, Rating.MINOR)
    drafted = (
        DraftSuggestion(
            'Follow "Work through the modules in order." in Start Here with a discussion.',
            ("P2",),
        ),
    )
    assert check_suggestions(drafted, brief, rating_words=words) == ()


def test_one_to_three_for_a_revision_and_at_most_one_for_sufficiently_present(
    loaded, words
) -> None:
    one = DraftSuggestion("Add a list of discussion activities to Start Here.", ("P2",))
    minor = brief_for(loaded, Rating.MINOR)
    assert not minor.optional
    assert Refusal.COUNT in reasons(check_suggestions((), minor, rating_words=words))
    assert Refusal.COUNT in reasons(
        check_suggestions((one,) * (MOST + 1), minor, rating_words=words)
    )
    assert check_suggestions((one,) * MOST, minor, rating_words=words) == ()

    present = brief_for(loaded, Rating.SUFFICIENTLY_PRESENT, note=None)
    assert present.optional
    assert check_suggestions((), present, rating_words=words) == ()
    assert check_suggestions((one,), present, rating_words=words) == ()
    assert Refusal.COUNT in reasons(check_suggestions((one, one), present, rating_words=words))


def test_the_answer_is_parsed_strictly() -> None:
    assert parse_suggestions('{"suggestions": [{"text": "A.", "places": ["P1"]}]}') == (
        DraftSuggestion("A.", ("P1",)),
    )
    for bad in (
        '{"suggestions": "A."}',
        '{"suggestions": [], "extra": 1}',
        '{"suggestions": [{"text": "A."}]}',
        '{"suggestions": [{"text": 1, "places": []}]}',
    ):
        with pytest.raises(Exception, match="."):
            parse_suggestions(bad)


def test_a_draft_is_queued_for_a_first_or_changed_rating_and_not_for_not_applicable() -> None:
    class Job:
        def __init__(self, rating: str, status: str) -> None:
            self.rating, self.status = rating, status

    assert should_queue(None, Rating.MINOR)
    assert not should_queue(None, Rating.NOT_APPLICABLE)
    assert not should_queue(Job("minor", "drafted"), Rating.MINOR)  # type: ignore[arg-type]
    assert should_queue(Job("minor", "drafted"), Rating.MAJOR)  # type: ignore[arg-type]
    assert should_queue(Job("minor", "failed"), Rating.MINOR)  # type: ignore[arg-type]
    assert should_queue(Job("minor", "refused"), Rating.MINOR)  # type: ignore[arg-type]


# -- the fake model ------------------------------------------------------------------------------


class SuggestHost(recordings.FakeHost):
    """Answers a suggestion call with suggestions naming the brief's first Canvas items: three
    for a revision, one for Sufficiently Present. Every other chat call is unrecorded."""

    def _handle(self, request):  # type: ignore[override]
        if request.url.path != "/api/chat":
            return super()._handle(request)
        self.calls.append(request)
        body = json.loads(request.content)
        assert body["messages"][0]["content"] == SYSTEM_PROMPT
        prompt = body["messages"][-1]["content"]
        places = [
            (place, title)
            for title, place in re.findall(r"^- (.+) \([^)]*\); id (P\d+)$", prompt, re.M)
        ]
        present = "The reviewer's rating: Sufficiently Present" in prompt
        verbs = ("Add a list of discussion activities to", "Link a peer review from", "Open")
        chosen = places[:1] if present else places[:3]
        answer = {
            "suggestions": [
                {"text": f"{verb} {title}.", "places": [place]}
                for verb, (place, title) in zip(verbs, chosen, strict=False)
            ]
        }
        reply = recordings.chat_response(MODEL, json.dumps(answer))
        return httpx.Response(200, json=reply, request=request)


def suggest_host() -> SuggestHost:
    base = recordings.only([MODEL])
    return SuggestHost(show=base.show, tags=base.tags)


# -- the screen ----------------------------------------------------------------------------------


@pytest.fixture
def course(paths: DataPaths, payload) -> str:
    return finished_course(paths, payload)


@pytest.fixture
def host() -> SuggestHost:
    return suggest_host()


@pytest.fixture
def client(settings: Settings, course: str, host: SuggestHost) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        queue: SuggestionQueue = test_client.app.state.suggestions  # type: ignore[attr-defined]
        queue.target = lambda: (
            OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()),
            MODEL,
        )
        queue.poll_seconds = 0.02
        yield test_client


@pytest.fixture
def store(client: TestClient) -> RunStore:
    return client.app.state.store  # type: ignore[attr-defined]


@pytest.fixture
def queue(client: TestClient) -> SuggestionQueue:
    return client.app.state.suggestions  # type: ignore[attr-defined]


def rate(client: TestClient, course: str, rating: str, note: str = "") -> None:
    response = client.post(
        f"/review/{course}/override",
        data={"code": CODE, "rating": rating, "note": note, "section": SECTION},
        follow_redirects=False,
    )
    assert response.status_code == 303, response.text


def settled(store: RunStore, course: str, *, seconds: float = 10.0) -> str:
    """Wait for the criterion's latest job to leave the queue; its status."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        job = store.latest_suggestion_jobs(course).get(CODE)
        if job is not None and job.status not in ("pending", "running"):
            return job.status
        time.sleep(0.02)
    raise AssertionError("the suggestion job did not settle")


def panel(html: str):
    (node,) = [node for node in articles(html) if node.attrs["data-code"] == CODE]
    found = [s for s in node.find_all("section") if s.has_class("suggestions")]
    return found[0] if found else None


def act(client: TestClient, course: str, suggestion: int, action: str, text: str = "") -> Any:
    return client.post(
        f"/review/{course}/suggestion",
        data={"suggestion": str(suggestion), "action": action, "text": text},
        follow_redirects=False,
    )


def exported_words(
    client: TestClient, store: RunStore, course: str, name: str = EVIDENCE_FILENAME
) -> str:
    """The words of one exported PDF, after rating every criterion nobody rated (item 99)."""
    paths = client.app.state.paths  # type: ignore[attr-defined]
    rate_every_criterion(store, paths, course)
    assert client.post(f"/review/{course}/export", follow_redirects=False).status_code == 303
    pdf = ExportGate(store, paths).destination(course, name).read_bytes()
    return " ".join(" ".join(page.text.split()) for page in read_pdf(pdf))


def test_a_saved_rating_drafts_suggestions_shown_as_drafts_with_their_items(
    client, course, store, host
) -> None:
    set_reviewer(client)
    category(client, course, SECTION)
    rate(client, course, "minor", "Few ways to reach the instructor.")
    assert settled(store, course) == "drafted"
    (job,) = store.suggestion_jobs(course)
    assert (job.criterion, job.rating, job.note) == (
        CODE,
        "minor",
        "Few ways to reach the instructor.",
    )
    drafted = store.suggestions(course)
    assert [item.text for item in drafted] == [
        "Add a list of discussion activities to Syllabus.",
        "Link a peer review from Start Here.",
        "Open Course Schedule.",
    ]
    assert all(item.places and not item.optional for item in drafted)
    # The one model call carried the rating, the comment and the evidence.
    (call,) = [c for c in host.calls if c.url.path == "/api/chat"]
    prompt = json.loads(call.content)["messages"][-1]["content"]
    assert "The reviewer's comment: Few ways to reach the instructor." in prompt

    section = panel(category(client, course, SECTION))
    assert section is not None and section.attrs["data-suggestions"] == "drafted"
    assert "Nothing here is exported until you accept it" in section.text()
    shown = [d for d in section.find_all("div") if d.attrs.get("data-state") == "draft"]
    assert len(shown) == 3
    for node in shown:
        assert node.find_all("a"), "each suggestion links the Canvas item it concerns"
        actions = {
            {i.attrs["name"]: i.attrs.get("value") for i in form.find_all("input")}["action"]
            for form in node.find_all("form")
        }
        assert actions == {"accept", "delete", "edit"}


def test_accept_edit_and_delete_persist_per_subject_and_only_accepted_text_is_exported(
    client, course, store, monkeypatch
) -> None:
    set_reviewer(client)
    category(client, course, SECTION)
    rate(client, course, "minor")
    assert settled(store, course) == "drafted"
    first, second, third = store.suggestions(course)

    response = act(client, course, first.id, "accept")
    assert response.status_code == 303
    assert "suggested=ENIN%207" in response.headers["location"]
    monkeypatch.setattr(
        review_routes,
        "current_reviewer",
        lambda request: Reviewer(name="Signed-in Person", subject="subject-0001"),
    )
    edited = "Add a weekly Q&A discussion to Start Here and link it from the Syllabus."
    assert act(client, course, second.id, "edit", edited).status_code == 303
    assert act(client, course, third.id, "delete").status_code == 303

    actions = store.latest_suggestion_actions(course)
    assert (actions[first.id].action, actions[first.id].text, actions[first.id].reviewer) == (
        "accept",
        first.text,
        REVIEWER,
    )
    assert actions[first.id].reviewer_subject is None
    assert (
        actions[second.id].action,
        actions[second.id].text,
        actions[second.id].reviewer_subject,
    ) == ("edit", edited, "subject-0001")
    assert (actions[third.id].action, actions[third.id].text) == ("delete", None)

    html = client.get(f"/review/{course}/category/{SECTION}?suggested=ENIN%207").text
    assert "Suggestion recorded for ENIN 7." in parse(html).text()
    section = panel(html)
    states = {
        d.attrs["data-suggestion"]: d.attrs["data-state"]
        for d in section.find_all("div")
        if d.attrs.get("data-suggestion")
    }
    assert states == {str(first.id): "accepted", str(second.id): "edited"}
    assert "Edited and accepted by Signed-in Person" in section.text()
    assert "1 suggestion deleted by a reviewer" in section.text()

    ratings = {CODE: Rating.MINOR}
    assert accepted_suggestions(store, course, ratings) == {
        CODE: (Accepted(first.text, False), Accepted(edited, False))
    }
    words = exported_words(client, store, course)
    assert f"Revision suggestion, accepted by the reviewer: {first.text}" in words
    assert f"Revision suggestion, accepted by the reviewer: {edited}" in words
    assert second.text not in words, "the model's words of an edited suggestion are not printed"
    assert third.text not in words, "a deleted suggestion is not printed"
    # The course report lists the same two, and only them, in its summary of revisions (item 99).
    words = exported_words(client, store, course, COURSE_REPORT_FILENAME)
    assert "Summary of revisions" in words and f"{CODE} · Minor Revision" in words
    assert first.text in words and edited in words
    assert second.text not in words and third.text not in words


def test_a_draft_nobody_accepted_is_never_exported(client, course, store) -> None:
    set_reviewer(client)
    category(client, course, SECTION)
    rate(client, course, "minor")
    assert settled(store, course) == "drafted"
    words = exported_words(client, store, course)
    assert "accepted by the reviewer" not in words
    for item in store.suggestions(course):
        assert item.text not in words


def test_a_changed_rating_makes_drafts_stale_queues_a_fresh_one_and_shows_it_pending(
    client, course, store, queue
) -> None:
    set_reviewer(client)
    category(client, course, SECTION)
    rate(client, course, "minor")
    assert settled(store, course) == "drafted"
    first = store.suggestions(course)[0]
    assert act(client, course, first.id, "accept").status_code == 303

    # Hold the queue, as a run ahead of it would; the fresh draft waits and says so.
    queue.blocked = lambda: True
    rate(client, course, "major")
    jobs = store.suggestion_jobs(course)
    assert [job.rating for job in jobs] == ["minor", "major"]
    time.sleep(0.1)
    assert store.latest_suggestion_jobs(course)[CODE].status == "pending"
    section = panel(category(client, course, SECTION))
    assert section.attrs["data-suggestions"] == "pending"
    assert "Revision suggestions for ENIN 7 are queued" in section.text()
    (stale,) = [d for d in section.find_all("details") if d.has_class("suggestions-stale")]
    assert first.text in stale.text()
    assert not stale.find_all("form"), "a stale suggestion cannot be acted on"
    # Nor by a hand-made post.
    refused = act(client, course, first.id, "accept")
    assert refused.status_code == 409
    assert "stale" in refused.text

    # The accepted suggestion was for the old rating: it is never exported.
    assert accepted_suggestions(store, course, {CODE: Rating.MAJOR}) == {}
    words = exported_words(client, store, course)
    assert first.text not in words

    queue.blocked = None
    assert settled(store, course) == "drafted"
    current = [s for s in store.suggestions(course) if s.job_id == jobs[-1].id]
    assert len(current) == 3


def test_an_unchanged_rating_queues_nothing_and_not_applicable_queues_nothing(
    client, course, store
) -> None:
    set_reviewer(client)
    category(client, course, SECTION)
    rate(client, course, "minor")
    assert settled(store, course) == "drafted"
    rate(client, course, "minor", "Same rating, a new comment.")
    assert len(store.suggestion_jobs(course)) == 1
    rate(client, course, "not_applicable")
    assert len(store.suggestion_jobs(course)) == 1
    section = panel(category(client, course, SECTION))
    assert section.attrs["data-suggestions"] == "none"


def test_sufficiently_present_gives_at_most_one_labelled_optional(client, course, store) -> None:
    set_reviewer(client)
    category(client, course, SECTION)
    rate(client, course, "sufficiently_present")
    assert settled(store, course) == "drafted"
    (only,) = store.suggestions(course)
    assert only.optional
    section = panel(category(client, course, SECTION))
    (node,) = [d for d in section.find_all("div") if d.attrs.get("data-suggestion")]
    assert node.attrs.get("data-optional") == "yes"
    assert "Optional enhancement" in node.text()
    assert act(client, course, only.id, "accept").status_code == 303
    words = exported_words(client, store, course)
    assert f"Optional enhancement, accepted by the reviewer: {only.text}" in words
    # In the course report it sits with the criterion under Strengths (item 99).
    words = exported_words(client, store, course, COURSE_REPORT_FILENAME)
    strengths = words[words.index("Strengths") :]
    assert f"Optional enhancement, accepted by the reviewer: {only.text}" in strengths


def test_an_action_is_refused_and_records_nothing(client, course, store, monkeypatch) -> None:
    category(client, course, SECTION)
    set_reviewer(client)
    rate(client, course, "minor")
    assert settled(store, course) == "drafted"
    item = store.suggestions(course)[0]
    assert act(client, course, item.id, "edit", "   ").status_code == 400
    assert act(client, course, item.id, "edit", "a" * 1001).status_code == 400
    assert act(client, course, item.id, "approve").status_code == 400
    assert act(client, course, 999_999, "accept").status_code == 404
    assert act(client, course, "x", "accept").status_code == 404  # type: ignore[arg-type]
    monkeypatch.setattr(review_routes, "current_reviewer", lambda request: None)
    assert act(client, course, item.id, "accept").status_code == 409
    assert store.latest_suggestion_actions(course) == {}


def test_every_suggestion_form_carries_its_token_and_a_post_without_it_is_refused(
    client, course, store, settings
) -> None:
    set_reviewer(client)
    category(client, course, SECTION)
    rate(client, course, "minor")
    assert settled(store, course) == "drafted"
    html = category(client, course, SECTION)
    forms = re.findall(
        r'<form method="post" action="([^"]+/suggestion)"[^>]*>(.*?)</form>', html, re.S
    )
    assert len(forms) == 9  # accept, delete and edit, for each of three
    for _action, body in forms:
        assert f'name="{FIELD}"' in body
    item = store.suggestions(course)[0]
    # The same app, without the form client's token: as a forged cross-site post would arrive.
    plain = PlainClient(client.app)
    plain.cookies.update(client.cookies)
    refused = plain.post(
        f"/review/{course}/suggestion",
        data={"suggestion": str(item.id), "action": "accept"},
        follow_redirects=False,
    )
    assert refused.status_code == 403
    assert REFUSED_SUMMARY in refused.text
    assert store.latest_suggestion_actions(course) == {}


# -- the queue: behind any run, never beside one ---------------------------------------------------


def test_the_queue_takes_nothing_while_blocked_and_a_run_waits_while_it_drafts(
    client, course, store, queue
) -> None:
    runner = client.app.state.runner  # type: ignore[attr-defined]
    queue.blocked = lambda: True
    set_reviewer(client)
    category(client, course, SECTION)
    rate(client, course, "minor")
    assert queue.take() is None, "nothing is taken while a run is ahead"
    time.sleep(0.1)
    assert store.latest_suggestion_jobs(course)[CODE].status == "pending"
    assert not runner.must_queue()

    # While a draft's call is in flight, a run started now is queued behind it.
    queue._busy = True  # noqa: SLF001 - the state run_one holds across its one call
    try:
        assert runner.is_drafting() and runner.must_queue()
        assert queue.take() is None, "one call at a time"
    finally:
        queue._busy = False  # noqa: SLF001
    assert not runner.must_queue()
    queue.blocked = None
    assert settled(store, course) == "drafted"


def test_the_app_blocks_the_queue_while_a_run_is_queued(client, course, store) -> None:
    queue: SuggestionQueue = client.app.state.suggestions  # type: ignore[attr-defined]
    original = queue.blocked
    assert original is not None
    runner = client.app.state.runner  # type: ignore[attr-defined]
    assert not original()
    runner.ahead_of_queue = lambda: ["a run"]
    assert original()


def test_a_job_left_running_by_a_stopped_process_is_put_back(paths: DataPaths, course) -> None:
    store = RunStore.open(paths)
    try:
        job = store.queue_suggestion_job(
            course, criterion=CODE, override_id=1, rating="minor", note=None
        )
        assert store.take_suggestion_job(job)
        assert not store.take_suggestion_job(job)
        assert store.recover_suggestion_jobs() == 1
        assert store.latest_suggestion_jobs(course)[CODE].status == "pending"
    finally:
        store.dispose()


def test_a_superseded_job_costs_no_call(paths: DataPaths, course) -> None:
    store = RunStore.open(paths)
    host = suggest_host()
    try:
        older = store.queue_suggestion_job(
            course, criterion=CODE, override_id=1, rating="minor", note=None
        )
        store.queue_suggestion_job(course, criterion=CODE, override_id=2, rating="major", note=None)
        queue = SuggestionQueue(
            store,
            paths,
            target=lambda: (
                OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()),
                MODEL,
            ),
        )

        async def one() -> bool:
            return await queue.run_one()

        assert asyncio.run(one())
        jobs = {job.id: job for job in store.suggestion_jobs(course)}
        assert jobs[older].status == "superseded"
        assert not [c for c in host.calls if c.url.path == "/api/chat"]
    finally:
        store.dispose()


# -- the report ----------------------------------------------------------------------------------


def test_the_report_prints_no_suggestion_line_when_none_was_accepted(loaded) -> None:
    before = to_pdf(build_report(loaded, created=OPENED))
    after = to_pdf(build_report(loaded, created=OPENED, suggestions={}))
    assert before == after
    model = build_report(
        loaded,
        created=OPENED,
        suggestions={CODE: (Accepted("Add a discussion to Start Here.", False),)},
    )
    texts = [text.text for where, text in model.texts() if where.startswith(f"{CODE} suggestion")]
    assert texts == [
        "Revision suggestion, accepted by the reviewer: Add a discussion to Start Here."
    ]
    with pytest.raises(Exception, match="no row for"):
        build_report(loaded, created=OPENED, suggestions={"NOPE 1": (Accepted("Text.", False),)})
