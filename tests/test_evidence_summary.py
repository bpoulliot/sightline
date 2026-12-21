"""Item 97: a short evidence summary per criterion, drafted at run time, and a condensed screen.

The model drafts two to four sentences per criterion from that criterion's verified quotes and
computed counts; **code decides whether anyone sees them** (:mod:`sightline.summary.check`). The
review screen shows the checked draft labelled as the model's, or the reviewer's saved text, then
each check condensed to one line with its top three items, and one expander of at most five
examples. The reviewer's saved text is what a report prints.

Nothing here calls a model host or Canvas: the model is a fake host that answers by the request's
system prompt, and the course is the synthetic ``examples/sample-course`` or the committed sample
review read back from ``examples/sample-report/review.json``.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

import ollama_recordings as recordings
from form_clients import FormClient as TestClient
from pdf_reader import read_pdf
from sightline.app import create_app
from sightline.batch import BundleSource, CourseWork, ReviewPipeline
from sightline.batch.stages import ORDER, Stage
from sightline.batch.steps import CourseStep, SummarySteps
from sightline.config import Settings
from sightline.detect.base import ResultState
from sightline.extract.runner import RowExtraction
from sightline.llm.answers import AnswerStore
from sightline.llm.client import OllamaClient
from sightline.paths import DataPaths
from sightline.report import build_report, parse_review, to_pdf
from sightline.review import Reviewer
from sightline.review import routes as review_routes
from sightline.review.screen import EXAMPLES, ReviewScreen, View
from sightline.rubric.condense import TOP_ITEMS, check_count, top_items
from sightline.rubric.shipped import shipped_pack
from sightline.store import RunStore
from sightline.summary import (
    SUMMARY_MAX,
    DraftSentence,
    Refusal,
    Shown,
    SummaryState,
    build_digest,
    check_draft,
    draft_summaries,
    parse_draft,
    rating_words,
    shown_summary,
)
from sightline.summary.draft import SYSTEM_PROMPT, CriterionSummary
from sightline.voice import Voice, default_register
from sightline.voice.render import condensed_check_lines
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

REPO = Path(__file__).resolve().parents[1]
BUNDLE = REPO / "examples" / "sample-course"
MODEL = "llama3.1:8b"
PACK = "uccs-oscqr-3-1-3"
#: A routed row of the sample review with verified quotes in several Canvas items.
ROUTED = "ENIN 7"
#: A routed row the fake run below quotes the syllabus for (ENIN 7's scope leaves the syllabus out).
REFUSED = "ENIN 2"
#: A sentence the sample course's syllabus holds, for the fake row pass to quote.
QUOTE = "This course meets fully online."


@pytest.fixture(scope="module")
def loaded():
    return parse_review(SAMPLE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def words(loaded) -> tuple[str, ...]:
    return rating_words(loaded.projection.rating_scale or loaded.pack.rating_scale)


def digest_of(loaded, code: str):
    row = loaded.projection.row(code)
    assert row is not None
    return build_digest(row, report=loaded.report, extraction=loaded.extractions.get(code))


def sentences(*pairs: tuple[str, tuple[str, ...]]) -> tuple[DraftSentence, ...]:
    return tuple(DraftSentence(text=text, sources=sources) for text, sources in pairs)


def reasons(notes) -> list[Refusal]:
    return [note.reason for note in notes]


def course_titles() -> tuple[str, ...]:
    from sightline.acquire.bundle import load_bundle

    return tuple(artifact.title for artifact in load_bundle(BUNDLE).artifacts())


def good_draft(loaded) -> tuple[DraftSentence, ...]:
    """A draft of the routed row that states only what its evidence holds."""
    digest = digest_of(loaded, ROUTED)
    first = digest.sources[0]
    return sentences(
        (
            f"{digest.quotes_total} verified quotes were located across "
            f"{digest.items_total} Canvas items.",
            (first.id,),
        ),
        (f'{first.title} holds the passage "{QUOTE}"', (first.id,)),
    )


# -- the check ----------------------------------------------------------------------------------


def test_a_draft_that_states_only_its_evidence_passes_the_check(loaded, words) -> None:
    digest = digest_of(loaded, ROUTED)
    assert digest.sources[0].title == "Syllabus"
    assert check_draft(good_draft(loaded), digest, rating_words=words) == ()


def test_a_summary_naming_a_place_not_in_the_evidence_is_refused(loaded, words) -> None:
    """The acceptance planted twice: as a cited id the evidence does not hold, and as a Canvas
    item named in the words that the course holds but this criterion's evidence does not."""
    digest = digest_of(loaded, ROUTED)
    good = good_draft(loaded)
    cited = (good[0], replace(good[1], sources=("P99",)))
    assert reasons(check_draft(cited, digest, rating_words=words)) == [Refusal.UNKNOWN_SOURCE]

    titles = course_titles()
    assert "Final Project" in titles and "Final Project" not in digest.titles()
    named = (good[0], DraftSentence(text="Final Project holds a quoted passage.", sources=("P1",)))
    notes = check_draft(named, digest, rating_words=words, course_titles=titles)
    assert reasons(notes) == [Refusal.OTHER_PLACE]
    assert notes[0].value == "Final Project" and notes[0].sentence == 2
    # The same draft passes when the place is in the evidence: the check is about the place.
    held = (good[0], DraftSentence(text="Syllabus holds a quoted passage.", sources=("P1",)))
    assert check_draft(held, digest, rating_words=words, course_titles=titles) == ()


def test_every_other_refusal_fires_and_a_good_sentence_beside_it_does_not(loaded, words) -> None:
    digest = digest_of(loaded, ROUTED)
    good = good_draft(loaded)[0]
    planted = {
        Refusal.NO_SOURCE: DraftSentence(text="Syllabus holds a passage.", sources=()),
        Refusal.ID_IN_TEXT: DraftSentence(text="P1 holds a passage.", sources=("P1",)),
        Refusal.NUMBER: DraftSentence(text="17 passages are in Syllabus.", sources=("P1",)),
        Refusal.QUOTE: DraftSentence(
            text='Syllabus says "every week has a live session".', sources=("P1",)
        ),
        Refusal.RATING: DraftSentence(text="Syllabus reads as No Response.", sources=("P1",)),
        Refusal.REGISTER: DraftSentence(text="Syllabus is excellent.", sources=("P1",)),
        Refusal.EMPTY: DraftSentence(text="  ", sources=("P1",)),
    }
    for reason, sentence in planted.items():
        notes = check_draft((good, sentence), digest, rating_words=words)
        assert reasons(notes) and set(reasons(notes)) == {reason}, (reason, notes)
        assert all(note.sentence == 2 for note in notes)
    assert reasons(check_draft((good,), digest, rating_words=words)) == [Refusal.COUNT]
    assert reasons(check_draft((good,) * 5, digest, rating_words=words)) == [Refusal.COUNT]
    long = DraftSentence(text="Syllabus holds a passage. " * 60, sources=("P1",))
    assert len(long.text) > SUMMARY_MAX
    assert Refusal.LONG in reasons(check_draft((good, long), digest, rating_words=words))


def test_the_register_lint_reads_the_summaries(loaded, words) -> None:
    """Every word on the ``summary`` list is refused in a summary's own words, and is not when it
    sits inside a quoted course passage or a title, which the lint masks."""
    rules = default_register()
    assert rules.summary, "the summary list is loaded"
    digest = digest_of(loaded, ROUTED)
    good = good_draft(loaded)[0]
    for token, _pattern in rules.summary:
        planted = DraftSentence(text=f"Syllabus is {token} here.", sources=("P1",))
        notes = check_draft((good, planted), digest, rating_words=words)
        assert Refusal.REGISTER in reasons(notes), token
    # Register B's own lists apply too: grading vocabulary.
    graded = DraftSentence(text="Syllabus has a grade on it.", sources=("P1",))
    assert Refusal.REGISTER in reasons(check_draft((good, graded), digest, rating_words=words))
    # A quoted course passage is the course's words, not the summary's.
    quoted = DraftSentence(text=f'Syllabus says "{QUOTE}"', sources=("P1",))
    assert check_draft((good, quoted), digest, rating_words=words) == ()


def test_the_answer_is_parsed_strictly_and_a_wrong_shape_is_not_a_summary() -> None:
    from sightline.extract.schema import SchemaViolation

    ok = parse_draft(json.dumps({"sentences": [{"text": "A.", "sources": ["P1"]}]}))
    assert ok == (DraftSentence(text="A.", sources=("P1",)),)
    for bad in (
        {"findings": []},
        {"sentences": "A."},
        {"sentences": [{"text": "A."}]},
        {"sentences": [{"text": 1, "sources": []}]},
    ):
        with pytest.raises(SchemaViolation):
            parse_draft(json.dumps(bad))


# -- the condensed computed line ------------------------------------------------------------------


def test_the_condensed_line_matches_the_counts(loaded) -> None:
    """A planted check: 21 observations in one item, 10, 4 and 2 in three more. The line states
    37 across 4 items and names the top three, each with its own count; a naive count agrees."""
    row = next(
        row
        for row in loaded.projection.rows
        if any(
            entry.findings and entry.state is ResultState.EXAMINED for entry in row.contributions
        )
    )
    index, entry = next((i, entry) for i, entry in enumerate(row.contributions) if entry.findings)
    template = entry.findings[0]
    plan = [("item-a", "Module 3", 21), ("item-b", "Syllabus", 10), ("item-c", "Week 2", 4)]
    plan.append(("item-d", "Week 9", 2))
    findings = []
    # Interleaved, so course order alone would not rank them.
    for step in range(21):
        for artifact, title, count in plan:
            if step < count:
                location = replace(template.location, artifact_id=artifact, title=title)
                findings.append(replace(template, location=location))
    planted = replace(entry, findings=tuple(findings))
    contributions = list(row.contributions)
    contributions[index] = planted
    row = replace(row, contributions=tuple(contributions))

    count = check_count(planted)
    naive = Counter(f.location.artifact_id for f in findings).most_common(TOP_ITEMS)
    assert [(item.location.artifact_id, item.count) for item in count.top] == naive
    assert (count.observations, count.items) == (37, 4)

    voice = Voice()
    lines = condensed_check_lines(row, voice=voice, report=loaded.report)
    assert len(lines) == len(row.contributions)
    line = lines[index]
    assert line.shape == "A.check_condensed"
    assert "37 observations" in line.text and "4 Canvas items" in line.text
    assert "Module 3 (21), Syllabus (10), Week 2 (4)" in line.text
    assert "Week 9" not in line.text
    assert not line.lint()


def test_top_items_ties_keep_the_order_first_met(loaded) -> None:
    row = next(row for row in loaded.projection.rows if len(row.findings) >= 3)
    findings = row.findings
    ranked = top_items(findings)
    assert len(ranked) <= TOP_ITEMS
    counts = [item.count for item in ranked]
    assert counts == sorted(counts, reverse=True)


# -- the stage, with a fake model ------------------------------------------------------------------


class SummaryHost(recordings.FakeHost):
    """Answers a row-pass call with a quote from the syllabus, and a summary call with a draft
    citing the first place its evidence lists (or, for ``refuse``, a place it does not hold)."""

    refuse: frozenset[str] = frozenset()

    def _handle(self, request):  # type: ignore[override]
        import httpx

        if request.url.path != "/api/chat":
            return super()._handle(request)
        self.calls.append(request)
        payload = json.loads(request.content)
        system = payload["messages"][0]["content"]
        user = payload["messages"][-1]["content"]
        if system == SYSTEM_PROMPT:
            body = json.dumps(self.summary(user))
        else:
            body = json.dumps({"findings": [{"quote": QUOTE, "location": "Syllabus"}]})
        return httpx.Response(200, json=recordings.chat_response(MODEL, body), request=request)

    def summary(self, prompt: str) -> dict[str, Any]:
        code = prompt.split(":", 1)[0].removeprefix("Criterion ").strip()
        match = re.search(r"^- (.+) \([^)]*\); id (P\d+)$", prompt, re.M)
        assert match is not None, prompt
        title, place = match.group(1), match.group(2)
        cited = "P99" if code in self.refuse else place
        return {
            "sentences": [
                {"text": f"Evidence was located in {title}.", "sources": [place]},
                {"text": f"{title} is where it was located.", "sources": [cited]},
            ]
        }


def summary_host(refuse: frozenset[str] = frozenset()) -> SummaryHost:
    base = recordings.only([MODEL])
    # A digest, which the recorded host does not report, so item 80's store is used at all.
    tags = [{**entry, "digest": "sha256:" + "ab" * 32} for entry in base.tags]
    host = SummaryHost(show=base.show, tags=tags)
    host.refuse = refuse
    return host


async def run_pipeline(host: SummaryHost, answers: AnswerStore | None = None):
    work = CourseWork(reference=str(BUNDLE), course_id="course-1", ordinal=0)
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        pipeline = ReviewPipeline(
            source=BundleSource(),
            pack=shipped_pack(PACK),
            client=client,
            model=MODEL,
            answers=answers,
        )
        outcomes = [await pipeline.run(stage, work) for stage in ORDER]
        review = pipeline.review(work)
    return work, outcomes, json.loads(json.dumps(review))


@pytest.fixture(scope="module")
def drafted() -> tuple[CourseWork, list[Any], dict[str, Any]]:
    import asyncio

    return asyncio.run(run_pipeline(summary_host(refuse=frozenset({REFUSED}))))


def test_the_stage_runs_after_extract_and_drafts_one_call_per_row_with_evidence(drafted) -> None:
    work, outcomes, review = drafted
    assert ORDER.index(Stage.SUMMARIZE) == ORDER.index(Stage.EXTRACT) + 1
    outcome = outcomes[ORDER.index(Stage.SUMMARIZE)]
    detail = outcome.detail
    rows = len(work.projection.rows)
    assert outcome.examined == rows
    assert detail["drafted"] + detail["refused"] + detail["failed"] + detail["not_drafted"] == rows
    assert detail["calls"] == rows - detail["not_drafted"] > 0
    assert detail["refused"] == 1 and detail["failed"] == 0
    assert f"{detail['calls']} model call(s) on {MODEL}" in outcome.statement
    # One summary per row, in the review file, in the projection's order.
    assert [entry["criterion"] for entry in review["summaries"]] == [
        row.code for row in work.projection.rows
    ]


def test_a_refused_draft_is_kept_for_the_record_and_never_shown(drafted) -> None:
    _work, _outcomes, review = drafted
    loaded = parse_review(json.dumps(review))
    assert loaded.extractions[REFUSED].result.evidence, "the row has a quote to summarise"
    record = loaded.summaries[REFUSED]
    assert record.state is SummaryState.REFUSED
    assert record.sentences, "what the model said is kept"
    assert [note.reason for note in record.refusals] == [Refusal.UNKNOWN_SOURCE]
    screen = ReviewScreen(course_id="c", review=loaded, opened=OPENED, records={}, reviewer=None)
    row = next(r for r in screen.category("ENIN", View()).rows if r.code == REFUSED)
    assert row.summary is not None and row.summary.state == "refused"
    assert row.summary.sentences == ()
    assert row.summary.note is not None
    assert (
        "P99" in row.summary.note.text
        and "not in this criterion's evidence" in row.summary.note.text
    )


def test_a_drafted_summary_reads_back_and_is_shown_against_the_same_evidence(drafted) -> None:
    """The review file round trip keeps the digest's fingerprint: a draft is not stale."""
    _work, _outcomes, review = drafted
    loaded = parse_review(json.dumps(review))
    words = rating_words(loaded.projection.rating_scale or loaded.pack.rating_scale)
    shown = 0
    for row in loaded.projection.rows:
        record = loaded.summaries[row.code]
        digest = build_digest(
            row, report=loaded.report, extraction=loaded.extractions.get(row.code)
        )
        result = shown_summary(record, digest, words=words)
        if record.state is SummaryState.DRAFTED:
            assert result.state is Shown.DRAFTED, (row.code, result)
            shown += 1
    assert shown > 0
    # A draft whose evidence now reads differently is not shown against it.
    code = next(c for c, r in loaded.summaries.items() if r.state is SummaryState.DRAFTED)
    stale = replace(loaded.summaries[code], fingerprint="0" * 64)
    row = loaded.projection.row(code)
    digest = build_digest(row, report=loaded.report, extraction=loaded.extractions.get(code))
    assert shown_summary(stale, digest, words=words).refusal.reason is Refusal.STALE


async def test_kept_answers_apply_to_the_summary_calls(paths: DataPaths) -> None:
    store = AnswerStore(paths)
    first = summary_host()
    await run_pipeline(first, answers=store)
    second = summary_host()
    _work, outcomes, _review = await run_pipeline(second, answers=store)
    detail = outcomes[ORDER.index(Stage.SUMMARIZE)].detail
    assert detail["calls"] == 0 and detail["reused"] > 0
    summary_calls = [
        p for p in second.chat_payloads() if p["messages"][0]["content"] == SYSTEM_PROMPT
    ]
    assert summary_calls == []


def test_a_row_with_nothing_to_summarise_costs_no_call(loaded) -> None:
    import asyncio

    row = next(
        r
        for r in loaded.projection.rows
        if not build_digest(
            r, report=loaded.report, extraction=loaded.extractions.get(r.code)
        ).has_evidence
    )
    host = summary_host()

    async def go() -> tuple[CriterionSummary, ...]:
        async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
            card = await client.card(MODEL)
            return await draft_summaries(
                (row,), report=loaded.report, extractions={}, client=client, card=card, words=()
            )

    (summary,) = asyncio.run(go())
    assert summary.state is SummaryState.NOT_DRAFTED and summary.call is None
    assert host.chat_payloads() == []


# -- stage progress on the run page ----------------------------------------------------------------


class Recorder:
    def __init__(self) -> None:
        self.steps: list[dict[str, Any]] = []

    def step(self, payload) -> None:
        self.steps.append(dict(payload))

    def call_made(self, model: str, latency_ms: float) -> None:  # pragma: no cover - unused
        raise AssertionError("a summary call is not one of the run's call times")

    def call_times(self, model: str) -> list[float]:  # pragma: no cover - unused
        return []


def test_the_stage_records_its_progress_as_counts() -> None:
    recorder = Recorder()
    steps = SummarySteps(recorder, model=MODEL, rows=68)
    steps.row_started(3)
    steps.call_made(1200.0)
    steps.finished(SummaryState.DRAFTED)
    steps.row_started(4)
    steps.call_reused()
    steps.finished(SummaryState.REFUSED)
    step = CourseStep.read(recorder.steps[-1], running=True)
    assert step is not None and step.stage == "summarize"
    text = step.text()
    assert text.startswith("Criterion 4 of 68: 1 summary drafted and passed by the check")
    assert "1 refused by it" in text and "1 model call(s) made" in text and "1 reused" in text
    assert "%" not in text


# -- the screen ------------------------------------------------------------------------------------


@pytest.fixture
def course(paths: DataPaths, drafted) -> str:
    return finished_course(paths, drafted[2])


@pytest.fixture
def client(settings: Settings, course: str) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def store(client: TestClient) -> RunStore:
    return client.app.state.store  # type: ignore[attr-defined]


def row_node(html: str, code: str):
    (node,) = [node for node in articles(html) if node.attrs["data-code"] == code]
    return node


def outside_details(node) -> Iterator[Any]:
    for child in node.children:
        if isinstance(child, str) or child.tag == "details":
            continue
        yield child
        yield from outside_details(child)


def test_a_drafted_summary_is_shown_labelled_as_the_models_with_its_places(client, course) -> None:
    html = category(client, course, "GSOV")
    drafted_rows = [
        node
        for node in articles(html)
        if [s for s in node.find_all("section") if s.attrs.get("data-summary") == "drafted"]
    ]
    assert drafted_rows
    label = Voice().bank.label("summary_drafted")[1]
    for node in drafted_rows:
        (section,) = [s for s in node.find_all("section") if s.has_class("summary")]
        assert label in section.text()
        lines = [p for p in section.find_all("p") if p.attrs.get("data-role") == "summary"]
        assert 2 <= len(lines) <= 4
        for line in lines:
            assert line.find_all("a"), "every sentence carries the places it cites as links"


def test_edits_persist_per_subject_and_are_what_the_report_reads(
    client, course, store, monkeypatch
) -> None:
    set_reviewer(client)
    category(client, course, "ENIN")
    text = "The syllabus states that the course meets fully online. Checked by hand."
    response = client.post(
        f"/review/{course}/summary",
        data={"code": ROUTED, "text": text},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "summary=ENIN%207" in response.headers["location"]
    saved = store.latest_summary_edits(course)
    assert saved[ROUTED].text == text and saved[ROUTED].reviewer == REVIEWER

    # The page shows the reviewer's text, labelled as theirs, and the banner.
    html = client.get(response.headers["location"].split("#")[0]).text
    node = row_node(html, ROUTED)
    (section,) = [s for s in node.find_all("section") if s.has_class("summary")]
    assert section.attrs["data-summary"] == "saved"
    assert text in section.text() and f"saved by {REVIEWER}" in section.text()
    assert "Summary saved for ENIN 7." in parse(html).text()
    (box,) = section.find_all("textarea")
    assert box.text() == text

    # Append-only: a second save is a second record, and the latest is the text.
    monkeypatch.setattr(
        review_routes,
        "current_reviewer",
        lambda request: Reviewer(name="Signed-in Person", subject="subject-0001"),
    )
    later = "Every quoted passage sits in the syllabus."
    assert (
        client.post(
            f"/review/{course}/summary",
            data={"code": ROUTED, "text": later},
            follow_redirects=False,
        ).status_code
        == 303
    )
    latest = store.latest_summary_edits(course)[ROUTED]
    assert (latest.text, latest.reviewer, latest.reviewer_subject) == (
        later,
        "Signed-in Person",
        "subject-0001",
    )

    # The export prints the saved text, labelled as the reviewer's; never a draft nobody saved.
    # Both PDFs do: the evidence report as item 97 built it, the course report as approved (99).
    gate_paths = client.app.state.paths  # type: ignore[attr-defined]
    from export_helpers import rate_every_criterion
    from sightline.batch.gate import ExportGate
    from sightline.report.pdf import COURSE_REPORT_FILENAME, EVIDENCE_FILENAME

    rate_every_criterion(store, gate_paths, course)
    assert client.post(f"/review/{course}/export", follow_redirects=False).status_code == 303
    gate = ExportGate(store, gate_paths)
    pdf = gate.destination(course, EVIDENCE_FILENAME).read_bytes()
    words = " ".join(" ".join(page.text.split()) for page in read_pdf(pdf))
    assert f"Summary, as saved by the reviewer: {later}" in words
    assert text not in words
    assert "Evidence was located in" not in words, "a draft nobody saved is never printed"
    course_pdf = gate.destination(course, COURSE_REPORT_FILENAME).read_bytes()
    words = " ".join(" ".join(page.text.split()) for page in read_pdf(course_pdf))
    assert f"Summary, approved by the reviewer: {later}" in words
    assert text not in words


def test_a_summary_save_is_refused_and_records_nothing(client, course, store) -> None:
    category(client, course, "ENIN")
    # No reviewer yet: refused with Settings named.
    response = client.post(f"/review/{course}/summary", data={"code": ROUTED, "text": "A."})
    assert response.status_code == 409
    set_reviewer(client)
    assert (
        client.post(f"/review/{course}/summary", data={"code": ROUTED, "text": "  "}).status_code
        == 400
    )
    assert (
        client.post(f"/review/{course}/summary", data={"code": "NOPE 1", "text": "A."}).status_code
        == 400
    )
    too_long = "a" * 4001
    assert (
        client.post(
            f"/review/{course}/summary", data={"code": ROUTED, "text": too_long}
        ).status_code
        == 400
    )
    assert store.latest_summary_edits(course) == {}


def test_the_report_prints_no_summary_line_when_nobody_saved_one(loaded) -> None:
    before = to_pdf(build_report(loaded, created=OPENED))
    after = to_pdf(build_report(loaded, created=OPENED, summaries={}))
    assert before == after
    saved = build_report(loaded, created=OPENED, summaries={ROUTED: "Saved text."})
    printed = [t.text for where, t in saved.texts() if where.endswith("summary")]
    assert printed == ["Summary, as saved by the reviewer: Saved text."]


# -- the condensed screen --------------------------------------------------------------------------


def test_the_expander_holds_at_most_five_and_no_full_list_is_on_screen(
    client, course, loaded
) -> None:
    sections = sorted({row.section for row in loaded.projection.rows})
    seen_full = 0
    for section in sections:
        html = category(client, course, section)
        for node in articles(html):
            expanders = [d for d in node.find_all("details") if d.has_class("examples")]
            assert len(expanders) <= 1
            for details in expanders:
                examples = [d for d in details.find_all("div") if d.has_class("example")]
                assert 1 <= len(examples) <= EXAMPLES
                assert int(details.attrs["data-examples"]) == len(examples)
                seen_full += len(examples) == EXAMPLES
            visible = list(outside_details(node))
            roles = {n.attrs.get("data-role") for n in visible}
            assert not roles & {"finding", "located", "quote", "passage"}, node.attrs["data-code"]
            assert not [n for n in visible if n.tag == "ul" and n.has_class("places")]
    assert seen_full, "some row of the sample review has more than five things to show"


def test_the_sample_reviews_rows_hold_at_most_five_examples(loaded) -> None:
    screen = ReviewScreen(course_id="c", review=loaded, opened=OPENED, records={}, reviewer=None)
    for section in sorted({row.section for row in loaded.projection.rows}):
        for row in screen.category(section, View()).rows:
            assert len(row.examples) <= EXAMPLES
            groups = [e for e in row.examples if e.places]
            assert [len(g.places) for g in groups] == sorted(
                (len(g.places) for g in groups), reverse=True
            )


def test_a_review_file_made_before_summaries_says_it_holds_none(loaded) -> None:
    assert loaded.summaries == {}
    screen = ReviewScreen(course_id="c", review=loaded, opened=OPENED, records={}, reviewer=None)
    row = next(r for r in screen.category("ENIN", View()).rows if r.code == ROUTED)
    assert row.summary is not None and row.summary.state == "none"
    assert row.summary.note == screen.label("summary_none")


def test_a_malformed_summaries_key_is_refused_with_a_reason() -> None:
    from sightline.report.loader import ReviewFileError

    payload = json.loads(SAMPLE.read_text(encoding="utf-8"))
    payload["summaries"] = [{"criterion": ROUTED, "state": "graded"}]
    with pytest.raises(ReviewFileError):
        parse_review(json.dumps(payload))


def test_the_extraction_record_type_is_untouched() -> None:
    """The summaries sit beside the row pass's records in the review file, never inside them."""
    assert "summary" not in RowExtraction.__dataclass_fields__
