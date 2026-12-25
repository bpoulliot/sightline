"""Roadmap item 89: the frozen prompt test sets, their harness, and what may leave the data volume.

The model here is a fake that answers each prompt from a plan the test writes, so every figure the
report prints is known in advance and asserted exactly. No test reaches a model host or Canvas.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from ollama_recordings import EXAMPLE_ENDPOINT, chat_response
from sightline.config import reset_settings_cache
from sightline.llm.client import OllamaClient
from sightline.model import CourseDocument, CourseInfo
from sightline.paths import DataPaths
from sightline.promptset import __main__ as cli
from sightline.promptset import pilot, synthetic
from sightline.promptset.core import (
    ANSWERS_FORMAT,
    COUNTS_FORMAT,
    COUNTS_FORMAT_1,
    REFERENCE_FORMAT,
    ROW_FIGURES,
    ROW_FIGURES_1,
    PromptSet,
    PromptSetError,
    RowAnswer,
    Span,
    ask_of,
    ask_set,
    assert_counts_only,
    beyond,
    compare,
    moved,
    render,
    report,
    routed_requests,
    score_self_test,
)
from sightline.store import RunStore

MODEL = "fake-model:1b"
DIGEST = "0123456789ab"
REPO = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------------------------------------
# A fake model host, answering from a plan


#: ``(rows of the prompt's group, passage key, the quotes a perfect answer gives) -> reply``.
#: A reply is a list of quote strings, or a raw string sent as ``content`` unparsed.
Plan = Callable[[tuple[str, ...], str, list[str]], "list[str] | str"]


class FakeModel:
    """Reads the passage and the criterion out of each prompt and answers as the plan says."""

    def __init__(self, prompt_set: PromptSet, plan: Plan, cached: int | None = None) -> None:
        self.plan = plan
        #: How many leading prompt tokens every answer says came from the host's cache.
        self.cached = cached
        self.prompt_set = prompt_set
        self.by_text = {passage.text: key for key, passage in prompt_set.passages.items()}
        # Keyed on the whole ask, not the criterion text: two rows with the same text send
        # different prompts when one of them sends search guidance (item 87).
        self.by_ask: dict[str, tuple[str, ...]] = {
            ask_of(group.request): group.rows for group in prompt_set.groups
        }
        self.chats = 0

    def perfect(self, rows: tuple[str, ...], key: str) -> list[str]:
        expected = self.prompt_set.expected or {}
        text = self.prompt_set.passages[key].text
        return [text[s.start : s.end] for s in expected.get(rows[0], ()) if s.passage == key]

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion", "tools"]})
        if path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": MODEL, "digest": DIGEST}]})
        assert path == "/api/chat", path
        self.chats += 1
        body = json.loads(request.content)
        user = body["messages"][1]["content"]
        # A row with question checks (item 86) is sent a schema whose findings carry "checks".
        asks_checks = "checks" in body["format"]["properties"]["findings"]["items"]["properties"]
        passage = user.split("---\n", 1)[1].split("\n---\n\n", 1)[0]
        ask = user.split("\n---\n\n", 1)[1].split("\n\nRules:\n", 1)[0]
        rows = self.by_ask[ask]
        key = self.by_text[passage]
        reply = self.plan(rows, key, self.perfect(rows, key))
        if isinstance(reply, str):
            content = reply
        else:
            extra = {"checks": []} if asks_checks else {}
            content = json.dumps(
                {"findings": [{"quote": q, "location": "here", **extra} for q in reply]}
            )
        return httpx.Response(
            200, json=chat_response(MODEL, content, prompt_eval_cached_count=self.cached)
        )


def perfect(_rows: tuple[str, ...], _key: str, quotes: list[str]) -> list[str]:
    return quotes


def ask(prompt_set: PromptSet, plan: Plan, cached: int | None = None, **kwargs: Any) -> Any:
    fake = FakeModel(prompt_set, plan, cached)

    async def go() -> Any:
        async with OllamaClient(EXAMPLE_ENDPOINT, transport=fake.transport()) as client:
            card = await client.card(MODEL)
            return await ask_set(prompt_set, client, card, model_digest=DIGEST, **kwargs)

    import asyncio

    return asyncio.run(go())


# The planted candidate: one quote lost, one gained beside a kept pair, one gained on a passage
# that must yield nothing, one fabrication (discarded, never gained), one unreadable answer.
RSI3 = "uccs-oscqr-rsi:3"
RSI4 = "uccs-oscqr-rsi:4"
RSI12 = "uccs-oscqr-rsi:12"
COAL4 = "uccs-oscqr-3-1-3:COAL 4"
GSOV3 = "uccs-oscqr-3-1-3:GSOV 3"
MOB9 = "uccs-oscqr-3-1-3:MOB 9"
OREP2 = "uccs-oscqr-3-1-3:OREP 2"


def candidate_plan(rows: tuple[str, ...], key: str, quotes: list[str]) -> list[str] | str:
    if RSI3 in rows and key == "technology-requirements":
        return quotes[:1]
    if RSI4 in rows and key == "module-overview-tasks":
        return [*quotes, "The cover image is a photograph of a sea star."]
    if COAL4 in rows and key == "reading-kelp":
        return [
            "Sea otters eat urchins, and the return of otters to a coast is often followed by "
            "the return of its kelp."
        ]
    if GSOV3 in rows and key == "start-here":
        return [*quotes, "Buy the textbook from the publisher."]
    if MOB9 in rows and key == "chunked":
        return "not an answer"
    return quotes


def second_reference_plan(rows: tuple[str, ...], key: str, quotes: list[str]) -> list[str]:
    if RSI12 in rows and key == "meet-instructor":
        return quotes[:1]
    if OREP2 in rows and key == "organization":
        return [*quotes, "Your account in iNaturalist is separate from your campus account."]
    return quotes


def control_plan(rows: tuple[str, ...], key: str, quotes: list[str]) -> list[str]:
    """Reference run 3. It loses on RSI 12 what run 2 loses, and on GSOV 3 what no run does."""
    if RSI12 in rows and key == "meet-instructor":
        return quotes[:1]
    if GSOV3 in rows and key == "start-here":
        return []
    return quotes


# ---------------------------------------------------------------------------------------------
# The synthetic set


def test_synthetic_set_covers_every_routed_row() -> None:
    """Every row the packs route, and no other. ``test_promptset_routing.py`` checks that this
    pack-level routing is the routing the batch hands the extract stage."""
    found = synthetic.load()
    requests = routed_requests()
    assert list(found.rows) != [] and set(found.rows) == set(requests)
    assert len(found.rows) == len(set(found.rows))
    # Every row has a quote to find and a passage to find nothing in.
    for group in found.groups:
        document = found.documents[group.documents[0]]
        keys = [item.id for item in document.bodies()]
        for row in group.rows:
            quoted = {span.passage for span in found.expected[row]}
            assert quoted, row
            assert set(keys) - quoted, row


def test_a_quote_not_in_its_passage_is_refused(tmp_path: Path) -> None:
    raw = yaml.safe_load(synthetic.SET_FILE.read_text(encoding="utf-8"))
    raw["rows"]["uccs-oscqr-rsi:1"]["cases"][0]["quotes"] = ["A sentence the passage never had."]
    path = tmp_path / "set.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(PromptSetError, match="not in passage"):
        synthetic.load(path)


def test_a_routed_row_missing_from_the_set_is_refused(tmp_path: Path) -> None:
    raw = yaml.safe_load(synthetic.SET_FILE.read_text(encoding="utf-8"))
    del raw["rows"]["uccs-oscqr-3-1-3:MOB 9"]
    del raw["passages"][[p["id"] for p in raw["passages"]].index("chunked")]
    path = tmp_path / "set.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(PromptSetError, match=r"Missing: \['uccs-oscqr-3-1-3:MOB 9'\]"):
        synthetic.load(path)


def test_the_scoring_self_test_passes_and_compares_both_ways() -> None:
    assert score_self_test() == []
    a, b = Span("p", 0, 10), Span("p", 20, 30)
    assert compare([a, b], [b, Span("p", 40, 50)]) == {
        "reference": 2,
        "candidate": 2,
        "kept": 1,
        "lost": 1,
        "gained": 1,
    }


def test_the_synthetic_runner_scores_a_planted_fake_model_exactly() -> None:
    found = synthetic.load()
    # Every call of run 3 is resumed from another number of cached tokens than in runs 1 and 2.
    first = ask(found, perfect, cached=5)
    second = ask(found, second_reference_plan, cached=5)
    third = ask(found, control_plan, cached=48)
    candidate = ask(found, candidate_plan)
    counts = report(found, reference_runs=(first, second, third), candidate=candidate)

    def row(name: str, reference: int, **changes: int) -> dict[str, int]:
        base = dict.fromkeys(ROW_FIGURES, 0)
        calls = first.rows[name].calls
        base.update(reference=reference, candidate=reference, kept=reference)
        base.update(measurable=1, control_calls=calls, control_moved=calls)
        base.update(changes)
        return base

    start_here = sum(span.passage == "start-here" for span in (found.expected or {})[GSOV3])
    assert start_here

    planted = {
        # GSOV 1 and ENIN 1 repeat RSI 3's and RSI 12's criteria, but since item 86 the RSI rows
        # also ask their checklist's questions, so the four are asked apart and the plans below,
        # which name the RSI rows, reach only those.
        RSI3: row(RSI3, 2, candidate=1, kept=1, lost=1, lost_1=1, lost_2=1, candidate_beyond=1),
        RSI4: row(RSI4, 2, candidate=3, gained=1),
        "uccs-oscqr-3-1-3:GSOV 4": row("uccs-oscqr-3-1-3:GSOV 4", 2, candidate=3, gained=1),
        COAL4: row(COAL4, 1, candidate=2, gained=1),
        # The control loses here what neither reference run loses: the rule picks it out.
        GSOV3: row(
            GSOV3,
            3,
            discarded=1,
            control_lost=start_here,
            control_lost_1=start_here,
            control_lost_2=start_here,
            control_beyond=1,
        ),
        MOB9: row(
            MOB9,
            1,
            candidate=0,
            kept=0,
            lost=1,
            failed=1,
            lost_1=1,
            lost_2=1,
            candidate_beyond=1,
        ),
        # The control loses here only what run 2 loses, so the rule does not.
        RSI12: row(RSI12, 2, noise_lost=1, control_lost=1, control_lost_1=1),
        # Run 2's extra quote is one every other run is without, run 1 included.
        OREP2: row(OREP2, 1, noise_gained=1, lost_2=1, control_lost_2=1, noise_lost_2=1),
    }
    expected = found.expected or {}
    assert set(counts["rows"]) == set(found.rows)
    for name, figures in counts["rows"].items():
        assert figures == planted.get(name, row(name, len(expected[name]))), name
    total = sum(len(spans) for spans in expected.values())
    calls = sum(answer.calls for answer in third.rows.values())
    assert counts["totals"] == {
        "reference": total,
        "candidate": total + 1,
        "kept": total - 2,
        "lost": 2,
        "gained": 3,
        "discarded": 1,
        "failed": 1,
        "noise_lost": 1,
        "noise_gained": 1,
        "control_lost": 1 + start_here,
        "control_gained": 0,
        "lost_1": 2,
        "lost_2": 3,
        "control_lost_1": 1 + start_here,
        "control_lost_2": 1 + start_here,
        "noise_lost_2": 1,
        "measurable": len(found.rows),
        "candidate_beyond": 2,
        "control_beyond": 1,
        "control_calls": calls,
        "control_moved": calls,
    }
    printed = render(counts)
    assert f"  candidate 2 ({RSI3}, {MOB9})" in printed
    assert f"  control   1 ({GSOV3})" in printed
    assert f"The host resumed {calls} of the control's {calls} comparable call(s)" in printed
    assert "does not show how often" not in printed
    assert counts["reference"] == "expected quotes"
    assert (counts["model"], counts["model_digest"]) == (MODEL, DIGEST)
    # Rows with the same prompt are asked once: one call per passage of each distinct prompt.
    assert sum(answer.calls for answer in first.rows.values()) > found.calls()
    assert found.calls() == sum(
        len(found.documents[group.documents[0]].pages)
        + len(found.documents[group.documents[0]].assignments)
        + len(found.documents[group.documents[0]].quizzes)
        + len(found.documents[group.documents[0]].discussions)
        + len(found.documents[group.documents[0]].announcements)
        + (1 if found.documents[group.documents[0]].syllabus else 0)
        for group in found.groups
    )


def test_a_reference_for_another_set_is_refused() -> None:
    found = synthetic.load()
    first = ask(found, perfect, rows=[RSI3])
    first.set_digest = "0" * 64
    with pytest.raises(PromptSetError, match="different synthetic set"):
        report(found, reference_runs=(first, first, first), candidate=first)


def test_the_rule_reads_both_reference_runs() -> None:
    a, b = Span("p", 0, 10), Span("p", 20, 30)
    assert beyond([a, b], [a], [a]) is False  # loses what run 2 loses
    assert beyond([a, b], [a, b], [a]) is True
    assert beyond([], [], [a]) is None
    # Run 1's one quote covers both of run 2's: only run 2's side shows the loss.
    whole = Span("p", 0, 30)
    assert beyond([whole], [a, b], [a]) is True
    assert beyond([whole], [a, b], [a, b]) is False


def test_a_control_call_counts_as_moved_only_where_neither_other_run_resumed() -> None:
    def answer(*resumed: tuple[str, int | None]) -> RowAnswer:
        return RowAnswer(resumed=list(resumed))

    one = answer(("x", 5), ("y", 5), ("z", 5), ("x", 9))
    two = answer(("x", 5), ("y", 48), ("z", None), ("x", 9))
    # x moved the first time it was asked and not the second, y is where run 2 was, z cannot be
    # placed because run 2's host did not say, and w was not asked in the other runs.
    assert moved(one, two, answer(("x", 48), ("y", 48), ("z", 7), ("x", 9), ("w", 1))) == (3, 1)
    assert moved(one, two, answer(("x", None))) == (0, 0)


def test_a_control_that_could_not_differ_is_said_to_show_nothing() -> None:
    found = synthetic.load()
    same = ask(found, perfect, cached=5, rows=[RSI3])
    silent = ask(found, perfect, rows=[RSI3])
    printed = render(report(found, reference_runs=(same, same, same), candidate=same))
    assert "The host resumed 0 of the control's" in printed
    assert "does not show how often the rule picks out an unchanged prompt" in printed
    printed = render(report(found, reference_runs=(same, same, silent), candidate=same))
    assert "no cached-token numbers to compare" in printed


def test_only_the_asked_rows_are_answered() -> None:
    found = synthetic.load()
    answers = ask(found, perfect, rows=[RSI3])
    assert set(answers.rows) == {RSI3}
    with pytest.raises(PromptSetError, match="Not rows of the synthetic set"):
        ask(found, perfect, rows=["uccs-oscqr-rsi:99"])


# ---------------------------------------------------------------------------------------------
# The command line


@pytest.fixture
def cli_root(monkeypatch: pytest.MonkeyPatch, data_root: Path) -> Iterator[Path]:
    monkeypatch.setenv("SIGHTLINE_DATA_DIR", str(data_root))
    reset_settings_cache()
    yield data_root
    reset_settings_cache()


def fake_client(monkeypatch: pytest.MonkeyPatch, prompt_set: PromptSet, plans: list[Plan]) -> None:
    """Each client the command opens answers by the next plan."""
    queue = list(plans)

    class Client(OllamaClient):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            plan = queue[0] if len(queue) == 1 else queue.pop(0)
            super().__init__(*args, transport=FakeModel(prompt_set, plan).transport(), **kwargs)

    monkeypatch.setattr(cli, "OllamaClient", Client)


def test_the_command_records_a_reference_and_writes_counts_only(
    cli_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    found = synthetic.load()
    host = ["--model", MODEL, "--endpoint", EXAMPLE_ENDPOINT]
    rows = ["--rows", RSI3, MOB9]
    fake_client(monkeypatch, found, [perfect])
    assert cli.main(["reference", "--set", "synthetic", *host, *rows]) == 0
    recorded = json.loads(
        (cli_root / "runs" / "prompt-set" / "synthetic" / "reference.json").read_text("utf-8")
    )
    assert recorded["format"] == REFERENCE_FORMAT and len(recorded["runs"]) == 3
    fake_client(monkeypatch, found, [candidate_plan])
    capsys.readouterr()
    assert cli.main(["run", "--set", "synthetic", *host, *rows]) == 0
    printed = capsys.readouterr()
    assert "uccs-oscqr-rsi:3" in printed.out and "calls a run at most" in printed.err
    assert cli.main(["run", "--set", "synthetic", *host, *rows, "--json"]) == 0
    counts = json.loads(capsys.readouterr().out)
    assert counts["format"] == COUNTS_FORMAT
    assert counts["rows"][RSI3]["lost"] == 1 and counts["rows"][MOB9]["failed"] == 1
    assert set(counts["rows"]) == {RSI3, MOB9}
    written = sorted(p.name for p in (cli_root / "runs" / "prompt-set" / "synthetic").iterdir())
    assert written[0].startswith("candidate-") and written[-1] == "reference.json"
    assert any(name.startswith("counts-") for name in written)


def test_a_two_run_reference_is_refused_before_any_call_and_can_be_replaced(
    cli_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    found = synthetic.load()
    paths = DataPaths.from_setting(cli_root).ensure()
    old = ask(found, perfect, rows=[RSI3]).to_dict()
    del old["rows"][RSI3]["resumed"]  # as item 89 wrote it
    paths.save_text(
        *("runs", "prompt-set", "synthetic", "reference.json"),
        text=json.dumps({"format": "sightline-prompt-set/reference/1", "runs": [old, old]}),
    )
    fake_client(monkeypatch, found, [perfect])
    host = ["--set", "synthetic", "--model", MODEL, "--endpoint", EXAMPLE_ENDPOINT]
    for command in ("run", "reference"):
        assert cli.main([command, *host, "--rows", RSI3]) == 2
        err = capsys.readouterr().err
        assert "does not hold three reference runs" in err and "--replace" in err
        assert "calls a run at most" not in err  # refused before anything is asked
    assert cli.main(["reference", *host, "--rows", RSI3, "--replace"]) == 0
    assert cli.main(["run", *host, "--rows", RSI3]) == 0
    # A second partial recording merges into all three runs.
    assert cli.main(["reference", *host, "--rows", MOB9]) == 0
    assert all(set(run.rows) == {RSI3, MOB9} for run in cli.read_reference(paths, found))


def test_the_command_refuses_while_a_run_is_active(
    cli_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    store = RunStore.open(DataPaths.from_setting(cli_root))
    store.create_run(["101"], rubric_pack="uccs-oscqr-rsi")
    store.engine.dispose()
    found = synthetic.load()
    fake = FakeModel(found, perfect)

    class Client(OllamaClient):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, transport=fake.transport(), **kwargs)

    monkeypatch.setattr(cli, "OllamaClient", Client)
    argv = ["reference", "--set", "synthetic", "--model", MODEL, "--endpoint", EXAMPLE_ENDPOINT]
    assert cli.main(argv) == 2
    assert "active or waiting" in capsys.readouterr().err
    assert fake.chats == 0


def test_a_run_without_a_reference_is_refused(
    cli_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["run", "--set", "synthetic", "--model", MODEL, "--endpoint", EXAMPLE_ENDPOINT]
    assert cli.main(argv) == 2
    assert "No reference is recorded for the synthetic set" in capsys.readouterr().err


def test_check_needs_no_host(cli_root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["check"]) == 0
    printed = capsys.readouterr().out
    found = synthetic.load()
    assert f"synthetic: {len(found.rows)} rows in {len(found.groups)} prompt groups" in printed
    assert "pilot: no set recorded" in printed


# ---------------------------------------------------------------------------------------------
# The pilot set


def test_a_missing_pilot_set_is_a_clear_error_not_an_empty_pass(
    cli_root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    paths = DataPaths.from_setting(cli_root).ensure()
    with pytest.raises(PromptSetError, match="No pilot set at runs/prompt-set/pilot/set.json"):
        pilot.load(paths)
    argv = ["run", "--set", "pilot", "--model", MODEL, "--endpoint", EXAMPLE_ENDPOINT]
    assert cli.main(argv) == 2
    err = capsys.readouterr().err
    assert "No pilot set" in err and "python -m sightline.promptset select" in err
    # A set file that holds nothing is refused the same way, never read as a set of no passages.
    paths.save_text(
        *pilot.SET_PARTS,
        text=json.dumps(
            {
                "format": pilot.SET_FORMAT,
                "rule": pilot.RULE,
                "per_course": 2,
                "courses": [{"file": "x.json", "artifacts": []}],
            }
        ),
    )
    with pytest.raises(PromptSetError, match="holds no passages"):
        pilot.load(paths)


#: Planted in every pilot passage; must appear in no file the harness writes.
CANARY = "Zanzibar quokka eleven"


#: One word apart a page, so no two planted pages read the same with numbers and titles aside and
#: none takes another's answer (item 102): each page's quote is the plan's alone.
SUBJECTS = ("anemones", "barnacles", "crabs", "limpets", "mussels", "urchins")


def plant_course(paths: DataPaths, key: str, pages: int = 4) -> Path:
    artifacts = [
        synthetic.artifact(
            f"page-{n}",
            "page",
            f"Week {n}",
            f"{CANARY} course objective {n} is to observe tide pools.\n\n"
            f"Week {n} notes follow on {SUBJECTS[n]}.",
        )
        for n in range(pages)
    ]
    document = CourseDocument(
        base_url="https://canvas.example.edu",
        course=CourseInfo(id=key, name="Planted"),
        pages=tuple(artifacts),
    )
    return paths.save_text("cache", "courses", key, "sig.json", text=document.to_json())


def pilot_plan(
    rows: tuple[str, ...], key: str, _quotes: list[str], *, lose: bool = False
) -> list[str]:
    if "uccs-oscqr-rsi:1" in rows and not (lose and key.endswith("page-0#1")):
        number = key.split("page-")[1].split("#")[0]
        return [f"{CANARY} course objective {number} is to observe tide pools."]
    return []


def test_the_pilot_set_records_hashes_and_writes_no_text(
    cli_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    paths = DataPaths.from_setting(cli_root).ensure()
    plant_course(paths, "course-a")
    plant_course(paths, "course-b")
    assert cli.main(["select"]) == 0
    assert "all: 4 passage(s)" in capsys.readouterr().out
    assert cli.main(["select"]) == 2  # a recorded set is not replaced unasked
    found = pilot.load(paths)
    assert len(found.passages) == 4 and found.expected is None
    assert {len(group.documents) for group in found.groups} == {2}

    host = ["--model", MODEL, "--endpoint", EXAMPLE_ENDPOINT, "--rows", "uccs-oscqr-rsi:1"]
    fake_client(monkeypatch, found, [pilot_plan])
    assert cli.main(["reference", "--set", "pilot", *host]) == 0
    fake_client(monkeypatch, found, [lambda r, k, q: pilot_plan(r, k, q, lose=True)])
    capsys.readouterr()
    assert cli.main(["run", "--set", "pilot", *host, "--json"]) == 0
    printed = capsys.readouterr()
    counts = json.loads(printed.out)
    figures = counts["rows"]["uccs-oscqr-rsi:1"]
    selected = [k for k in found.passages if k.endswith("page-0#1")]
    assert figures["reference"] == 4 and figures["lost"] == len(selected)
    assert counts["reference"] == "reference run 1"

    assert CANARY not in printed.out + printed.err
    written = list((cli_root / "runs" / "prompt-set").rglob("*"))
    assert any(path.name == "set.json" for path in written)
    for path in written:
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            assert CANARY not in text, path
            assert "observe tide pools" not in text, path


def test_a_changed_pilot_passage_is_refused(cli_root: Path) -> None:
    paths = DataPaths.from_setting(cli_root).ensure()
    course = plant_course(paths, "course-a", pages=1)
    pilot.write(paths, pilot.select(paths))
    pilot.load(paths)
    course.write_text(course.read_text(encoding="utf-8").replace("Week 0 notes", "Week 0 note"))
    with pytest.raises(PromptSetError, match="no longer matches the hash"):
        pilot.load(paths)


def test_the_sample_rule_is_a_hash_of_identifiers(cli_root: Path) -> None:
    paths = DataPaths.from_setting(cli_root).ensure()
    plant_course(paths, "course-a", pages=6)
    payload = pilot.select(paths, per_course=2)
    (course,) = payload["courses"]
    ranked = sorted(
        (f"page-{n}" for n in range(6)), key=lambda item: pilot.rank(course["file"], item)
    )
    assert [entry["id"] for entry in course["artifacts"]] == ranked[:2]
    assert json.dumps(payload).count(CANARY) == 0


# ---------------------------------------------------------------------------------------------
# What may be committed


def test_a_report_with_text_in_it_is_refused() -> None:
    found = synthetic.load()
    first = ask(found, perfect, rows=[RSI3])
    payload = report(found, reference_runs=(first, first, first), candidate=first)
    assert_counts_only(payload)
    # A report made before item 107 is still counts only, with the figures it had and no others.
    old = {name: payload["totals"][name] for name in ROW_FIGURES_1}
    before = {**payload, "format": COUNTS_FORMAT_1, "rows": {RSI3: old}, "totals": old}
    assert_counts_only(before)
    with pytest.raises(PromptSetError, match="counts only"):
        assert_counts_only({**payload, "format": COUNTS_FORMAT_1})
    for change in (
        {"quote": "You will need a computer with a webcam."},
        {"model": "a sentence from a course page"},
        {"rows": {RSI3: {**payload["rows"][RSI3], "kept": "1"}}},
        {"rows": {"Read the iNaturalist privacy policy": payload["rows"][RSI3]}},
    ):
        with pytest.raises(PromptSetError, match="counts only"):
            assert_counts_only({**payload, **change})


SKIP_DIRS = {".git", ".venv", "venv", "data", "__pycache__", ".pytest_cache", ".ruff_cache"}


def repository_files() -> Iterator[Path]:
    for root, dirs, files in os.walk(REPO):
        dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
        for name in files:
            yield Path(root) / name


def test_no_committed_file_holds_pilot_text() -> None:
    """Every prompt-set file in the repository is a counts report, and passes the counts check.

    A pilot set file, a reference or a candidate run (answers) is data-volume only. And when the
    pilot host's data root is named (``SIGHTLINE_PROMPTSET_SCAN_DATA_DIR``), the pilot set's own
    passages are read from it and no file in the repository may hold a sentence of one.
    """
    seen = 0
    for path in repository_files():
        if path.suffix != ".json":
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, ValueError):
            continue
        marker = payload.get("format") if isinstance(payload, Mapping) else None
        if not isinstance(marker, str) or not marker.startswith("sightline-prompt-set/"):
            continue
        seen += 1
        assert marker in (
            COUNTS_FORMAT,
            COUNTS_FORMAT_1,
        ), f"{path.relative_to(REPO)} is a {marker} file"
        assert_counts_only(payload)

    root = os.environ.get("SIGHTLINE_PROMPTSET_SCAN_DATA_DIR")
    if not root:
        pytest.skip("no pilot data root named; the format scan above ran")
    recorded = pilot.load(DataPaths.from_setting(root))
    sentences = {
        piece.strip()
        for passage in recorded.passages.values()
        for piece in passage.text.replace("\n", ". ").split(". ")
        if len(piece.strip()) >= 40
    }
    for path in repository_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        leaked = [sentence for sentence in sentences if sentence in text]
        assert not leaked, f"{path.relative_to(REPO)} holds {len(leaked)} pilot sentence(s)"


def test_answers_hold_spans_never_text() -> None:
    found = synthetic.load()
    answers = ask(found, perfect, rows=[RSI3]).to_dict()
    assert answers["format"] == ANSWERS_FORMAT
    dumped = json.dumps(answers)
    assert "webcam" not in dumped and "privacy policy" not in dumped
    assert answers["rows"][RSI3]["spans"][0][0] == "technology-requirements"
