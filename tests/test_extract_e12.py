"""E12, varied engagement options and interaction modes (roadmap item 65), against recorded hosts.

E12 is built as E01–E11 were: one artifact per call, verified quotes only, an empty list a complete
answer. What is particular to it is tested here. It is Tier C, so it drafts a question and proposes
no rating. The counts it shows (modes, instructor, peers, choice) come from word tables applied to
the verified quotes, never from the model. And it reads pages, the syllabus and the activity kinds,
not announcements.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import detector_fixtures as fx
import ollama_recordings as recordings
from sightline.acquire.bundle import load_bundle
from sightline.detect.base import ResultState, Tier
from sightline.extract.__main__ import main
from sightline.extract.base import Corpus, registry
from sightline.extract.extractors import NO_MODE, E12EngagementModes
from sightline.extract.runner import run_extractors
from sightline.llm.client import OllamaClient
from sightline.model import ArtifactKind

MODEL = "llama3.1:8b"

REFLECTION = "Write a short reflection in your learning journal."
GROUP = "Your small group will present its findings to the whole class."
CHOICE = "Choose one of the three prompts below."
PAGE = f"<h2>Week 2</h2><p>{REFLECTION}</p><p>Read chapter two.</p>"
ASSIGNMENT = f"<p>{GROUP}</p><p>{CHOICE}</p>"
DISCUSSION = "<p>Reply to two classmates.</p>"
ANNOUNCEMENT = "<p>Meet with your partner before Friday.</p>"


def findings(*quotes: str) -> str:
    return json.dumps({"findings": [{"quote": q, "location": "top"} for q in quotes]})


def host_with(*bodies: str) -> recordings.FakeHost:
    host = recordings.only([MODEL])
    host.chat_responses = [recordings.chat_response(MODEL, body) for body in bodies]
    return host


def course() -> object:
    """One page, one assignment, one discussion, one announcement; no syllabus, no quiz."""
    return fx.course(
        [fx.page("week-2", PAGE, title="Week 2")],
        assignments=[fx.assignment("5001", "Group project", body=ASSIGNMENT)],
        discussions=[fx.discussion("7001", "Week 1", body=DISCUSSION)],
        announcements=[fx.announcement("6001", "Reminder", body=ANNOUNCEMENT)],
    )


async def run(document: object, host: recordings.FakeHost):
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        report = await run_extractors(document, client, MODEL, only=["E12"])
    result = report.by_extractor("E12")
    assert result is not None
    return result


def test_e12_is_registered_as_spec_05_states_it() -> None:
    assert registry()["E12"] is E12EngagementModes
    assert E12EngagementModes.tier is Tier.C
    assert set(E12EngagementModes.kinds) == {
        ArtifactKind.PAGE,
        ArtifactKind.SYLLABUS,
        ArtifactKind.ASSIGNMENT,
        ArtifactKind.QUIZ,
        ArtifactKind.DISCUSSION,
    }


def test_e12_sends_pages_and_activities_and_not_announcements() -> None:
    sent = list(Corpus(course(), E12EngagementModes()).passages())  # type: ignore[arg-type]
    assert {passage.artifact.kind for passage in sent} == {
        ArtifactKind.PAGE,
        ArtifactKind.ASSIGNMENT,
        ArtifactKind.DISCUSSION,
    }
    assert len(sent) == 3


async def test_one_call_per_artifact_and_the_counts_come_from_the_verified_quotes() -> None:
    host = host_with(
        findings(REFLECTION),
        findings(GROUP, CHOICE),
        findings("Reply to two classmates."),
    )
    result = await run(course(), host)

    assert len(host.chat_payloads()) == 3
    assert result.state is ResultState.EXAMINED
    assert [item.quote for item in result.evidence] == [
        REFLECTION,
        GROUP,
        CHOICE,
        "Reply to two classmates.",
    ]
    assert result.evidence[0].context["modes"] == ["self-reflection"]
    assert result.evidence[1].context["modes"] == ["small group", "whole class"]
    assert result.evidence[2].context["names_a_choice"] is True
    assert result.summary == {
        "statements": 4,
        "artifacts": 3,
        "by_mode": {
            "self-reflection": 1,
            "one-on-one": 0,
            "small group": 1,
            "whole class": 1,
            NO_MODE: 2,
        },
        "naming_the_instructor": 0,
        "naming_peers": 2,
        "naming_a_choice": 1,
    }


async def test_tier_c_drafts_a_question_from_the_counts_and_proposes_nothing() -> None:
    host = host_with(findings(REFLECTION), findings(GROUP), findings())
    result = await run(course(), host)
    question = result.question
    assert question is not None and question.endswith("?")
    assert question.startswith("2 passage(s) across 2 artifact(s)")
    assert "self-reflection 1, one-on-one 0, small group 1, whole class 1" in question
    assert "Nothing here reads them." in question
    for word in ("sufficient", "varied enough", "rating", "lacks", "good"):
        assert word not in question.lower()


async def test_a_quote_from_elsewhere_in_the_course_is_discarded_not_kept() -> None:
    """The announcement's sentence is real course text, but in nothing E12 sent."""
    host = host_with(findings("Meet with your partner before Friday."), findings(), findings())
    result = await run(course(), host)
    assert result.evidence == ()
    assert len(result.discarded) == 1
    assert result.discarded[0].reason == "not found in the source document"


async def test_an_empty_list_reads_as_no_evidence_found_and_is_complete() -> None:
    result = await run(course(), host_with(findings(), findings(), findings()))
    assert result.evidence == () and result.discarded == ()
    assert result.found_nothing is True
    assert result.examined == 3
    assert result.summary["statements"] == 0
    assert set(result.summary["by_mode"].values()) == {0}
    assert result.question is not None and result.question.startswith("0 passage(s)")


async def test_a_course_with_only_announcements_is_not_read_as_no_evidence_found() -> None:
    host = host_with()
    document = fx.course([], announcements=[fx.announcement("6001", "Hi", body=ANNOUNCEMENT)])
    result = await run(document, host)
    assert host.chat_payloads() == []
    assert result.found_nothing is False
    assert result.state is ResultState.NOT_EXAMINED


@pytest.mark.parametrize(
    ("quote", "modes"),
    [
        ("Complete the self-assessment checklist.", ["self-reflection"]),
        ("Keep a journal of your observations.", ["self-reflection"]),
        ("Schedule a one-on-one meeting with me.", ["one-on-one"]),
        ("Work in pairs on the lab.", ["one-on-one"]),
        ("Swap drafts with your partner.", ["one-on-one"]),
        ("Your team will draft the proposal.", ["small group"]),
        ("We will debate as a whole class on Thursday.", ["whole class"]),
        ("Post your answer for all of your classmates to read.", ["whole class"]),
        ("Reply to two classmates.", []),
        ("Read chapter two.", []),
    ],
)
def test_the_mode_table_counts_only_what_the_quote_names(quote: str, modes: list[str]) -> None:
    """A word table, not a reading: "reply to two classmates" names no mode, so none is guessed."""
    context = E12EngagementModes().annotate(quote, fx_passage())
    assert context["modes"] == modes


def test_instructor_peers_and_choice_are_read_off_the_quote() -> None:
    extractor = E12EngagementModes()
    passage = fx_passage()
    context = extractor.annotate("Instructor office hours are on Tuesdays.", passage)
    assert context["names_the_instructor"] is True and context["names_peers"] is False
    assert extractor.annotate("Ask your TA.", passage)["names_the_instructor"] is True
    context = extractor.annotate("Add the data to the table.", passage)
    assert context["names_the_instructor"] is False
    assert extractor.annotate("Work with each other on it.", passage)["names_peers"] is True
    for quote in (
        "You may choose a topic.",
        "Submit either a paper or a podcast.",
        "Select one of the following prompts.",
        "The second reading is optional.",
    ):
        assert extractor.annotate(quote, passage)["names_a_choice"] is True, quote
    assert extractor.annotate("Submit the paper by Friday.", passage)["names_a_choice"] is False


def fx_passage():
    document = fx.course([fx.page("week-2", PAGE, title="Week 2")])
    return next(iter(Corpus(document, E12EngagementModes()).passages()))  # type: ignore[arg-type]


def test_e12_runs_from_the_cli_dry_run_over_the_sample_course(capsys) -> None:
    sample = Path(__file__).resolve().parents[1] / "examples" / "sample-course"
    assert load_bundle(sample).discussions, "the sample course must carry activities"
    code = main(["--bundle", str(sample), "--dry-run", "--extractor", "E12"])
    out = capsys.readouterr().out
    assert code == 0
    assert "E12  Sentences describing how learners take part in an activity" in out
