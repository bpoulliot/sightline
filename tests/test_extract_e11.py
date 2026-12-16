"""E11, objectives stated within assessment information (roadmap item 64), against recorded hosts.

E11 is built as E01–E10 were: one artifact per call, verified quotes only, an empty list a complete
answer. What is particular to it is tested here: it reads assignment and quiz bodies and nothing
else, because the question is what an assessment's *own* information states, and a page or the
syllabus saying the same thing elsewhere is not that.
"""

from __future__ import annotations

import json
from pathlib import Path

import detector_fixtures as fx
import ollama_recordings as recordings
from sightline.acquire.bundle import load_bundle
from sightline.detect.base import ResultState, Tier
from sightline.extract.__main__ import main
from sightline.extract.base import Corpus, registry
from sightline.extract.extractors import E11AssessmentObjectives
from sightline.extract.runner import run_extractors
from sightline.llm.client import OllamaClient
from sightline.model import ArtifactKind

MODEL = "llama3.1:8b"

ASSIGNMENT = (
    "<h2>Policy memo</h2>"
    "<p>This assignment addresses course objective 2: compare two policy proposals.</p>"
    "<p>Submit a two-page memo by Friday.</p>"
)
QUIZ = "<p>By completing this quiz you will be able to identify the three branches.</p>"
PAGE_OBJECTIVE = "<p>Module objective: explain the budget process.</p>"


def findings(*quotes: str) -> str:
    return json.dumps({"findings": [{"quote": q, "location": "top"} for q in quotes]})


def host_with(*bodies: str) -> recordings.FakeHost:
    host = recordings.only([MODEL])
    host.chat_responses = [recordings.chat_response(MODEL, body) for body in bodies]
    return host


def course() -> object:
    return fx.course(
        [fx.page("overview", PAGE_OBJECTIVE, title="Module overview")],
        syllabus=fx.syllabus("<p>Course objective 2: compare two policy proposals.</p>"),
        assignments=[fx.assignment("5001", "Policy memo", body=ASSIGNMENT)],
        quizzes=[fx.quiz("6001", "Branches quiz", body=QUIZ)],
        discussions=[fx.discussion("7001", "Week 1", body="<p>Objective 1: introduce.</p>")],
    )


async def run(document: object, host: recordings.FakeHost):
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        report = await run_extractors(document, client, MODEL, only=["E11"])
    result = report.by_extractor("E11")
    assert result is not None
    return result


def test_e11_is_registered_as_spec_05_states_it() -> None:
    assert registry()["E11"] is E11AssessmentObjectives
    assert E11AssessmentObjectives.tier is Tier.B
    assert E11AssessmentObjectives.kinds == (ArtifactKind.ASSIGNMENT, ArtifactKind.QUIZ)


def test_e11_sends_assignment_and_quiz_bodies_and_nothing_else() -> None:
    sent = list(Corpus(course(), E11AssessmentObjectives()).passages())  # type: ignore[arg-type]
    assert {passage.artifact.kind for passage in sent} == {
        ArtifactKind.ASSIGNMENT,
        ArtifactKind.QUIZ,
    }
    assert len(sent) == 2


async def test_one_call_per_assessment_and_verified_quotes_kept_with_their_location() -> None:
    host = host_with(
        findings("This assignment addresses course objective 2: compare two policy proposals."),
        findings("By completing this quiz you will be able to identify the three branches."),
    )
    result = await run(course(), host)

    assert len(host.chat_payloads()) == 2
    assert result.state is ResultState.EXAMINED
    assert [item.location.title for item in result.evidence] == ["Policy memo", "Branches quiz"]
    assert result.evidence[0].context["assessment_kind"] == "assignment"
    assert result.evidence[0].context["task_verb"] == "compare"
    assert result.evidence[1].context["assessment_kind"] == "quiz"
    assert result.summary == {"statements": 2, "assessments": 2}


async def test_a_quote_from_elsewhere_in_the_course_is_discarded_not_kept() -> None:
    """The page's objective is real course text, but not in the assessment that was sent."""
    host = host_with(findings("Module objective: explain the budget process."), findings())
    result = await run(course(), host)
    assert result.evidence == ()
    assert len(result.discarded) == 1
    assert result.discarded[0].reason == "not found in the source document"


async def test_an_empty_list_reads_as_no_evidence_found_and_is_complete() -> None:
    result = await run(course(), host_with(findings(), findings()))
    assert result.evidence == () and result.discarded == ()
    assert result.found_nothing is True
    assert result.examined == 2
    assert result.summary == {"statements": 0, "assessments": 0}


async def test_a_course_with_no_assessments_is_not_read_as_no_evidence_found() -> None:
    host = host_with()
    document = fx.course([fx.page("overview", PAGE_OBJECTIVE)])
    result = await run(document, host)
    assert host.chat_payloads() == []
    assert result.found_nothing is False
    assert result.state is ResultState.NOT_EXAMINED


def test_e11_runs_from_the_cli_dry_run_over_the_sample_course(capsys) -> None:
    sample = Path(__file__).resolve().parents[1] / "examples" / "sample-course"
    assert load_bundle(sample).assignments, "the sample course must carry assessments"
    code = main(["--bundle", str(sample), "--dry-run", "--extractor", "E11"])
    out = capsys.readouterr().out
    assert code == 0
    assert "E11  Sentences in an assignment or quiz naming the objective" in out
