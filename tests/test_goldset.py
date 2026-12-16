"""Item 88: the gold set's instrument — the counts-only comparison, and minutes per course.

The courses are the committed synthetic sample review (``examples/sample-report/review.json``),
saved into a run store as the batch runner saves it, twice (two runs), with planted reviewer
ratings, notes and minutes. Every expected count below is worked out by hand from the plan in
:data:`PLANTED`, never computed by the module under test.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest

from form_clients import FormClient as TestClient
from sightline.app import create_app
from sightline.batch import (
    BatchRunner,
    CourseWork,
    Stage,
    StageOutcome,
    create_batch_run,
    pipeline_factory,
)
from sightline.config import Settings, reset_settings_cache
from sightline.goldset import (
    FIGURES,
    GoldSetError,
    assert_counts_only,
    compare,
    note_tag,
    outcome,
    read_course,
    render,
)
from sightline.goldset.__main__ import main
from sightline.paths import DataPaths
from sightline.rubric import Rating
from sightline.rubric.overrides import MachineProposal, record_override
from sightline.store import REVIEW_MINUTES_MAX, RunStore

REPO = Path(__file__).resolve().parents[1]
SAMPLE = REPO / "examples" / "sample-report" / "review.json"
PACK = "uccs-oscqr-3-1-3"

# Notes carry text that must never reach the report.
SECRET_NOTE = "Missed: the syllabus line 'Office hours are Tuesdays at nine' was not quoted"

#: (code, the reviewer's ratings in the order recorded, the note on the last record).
PLANTED: dict[int, list[tuple[str, list[str], str | None]]] = {
    1: [
        # A, SP proposed, nothing located -> agree.
        ("GSOV 2", ["sufficiently_present"], None),
        # A, minor, located -> moderate: one band.
        ("ACD 1", ["moderate"], None),
        # A, minor, located -> SP: one band; an over-reach note.
        ("ACD 2", ["sufficiently_present"], "Over-reached: the third image's alt text is fine"),
        # A, minor, located -> major: two bands.
        ("MOB 1", ["major"], None),
        # B, No Response, nothing located -> rated: a miss with no evidence.
        ("COAL 3", ["moderate"], SECRET_NOTE),
        # B, No Response, a quote located -> rated: a miss (lower case tag) with evidence.
        ("COAL 4", ["minor"], "missed: the quiz reminder counts"),
        # C, No Response, quotes located -> No Response recorded: agree; an untagged note.
        ("COAL 7", ["no_response"], "A plain remark about the verbs"),
        # B, minor, located -> the reviewer records No Response.
        ("ENIN 1", ["no_response"], None),
        # D, Not Applicable -> minor.
        ("MOB 5", ["minor"], None),
        # A, minor, located: changed their mind; the latest (minor) is what counts -> agree.
        ("MOB 7", ["major", "minor"], None),
    ],
    2: [
        ("ACD 1", ["minor"], None),
        ("COAL 3", ["no_response"], None),
    ],
}

#: Minutes recorded per course, in order; the latest counts. Course 1 records none.
MINUTES: dict[int, list[int]] = {1: [], 2: [45, 50]}


class SavedReviewPipeline:
    def __init__(self, review: Mapping[str, Any]) -> None:
        self.review_payload = review

    async def run(self, stage: Stage, work: CourseWork) -> StageOutcome:
        return work.record(
            StageOutcome(stage=stage, examined=1, statement=f"{stage.value}: examined 1.")
        )

    def review(self, work: CourseWork) -> Mapping[str, Any]:
        return self.review_payload


@pytest.fixture(scope="module")
def payload() -> dict[str, Any]:
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def finished_course(store: RunStore, paths: DataPaths, review: Mapping[str, Any]) -> str:
    run_id = create_batch_run(store, ["examples/sample-course"], rubric_pack=PACK)
    asyncio.run(
        BatchRunner(store, paths, pipeline_factory(SavedReviewPipeline(review))).execute(run_id)
    )
    run = store.get_run(run_id)
    assert run is not None
    return run.courses[0].id


def plant(store: RunStore, course_id: str, review: Mapping[str, Any], number: int) -> None:
    for code, ratings, note in PLANTED[number]:
        proposal = MachineProposal.from_review(review["projection"], code)
        for position, rating in enumerate(ratings):
            record_override(
                store,
                course_id=course_id,
                proposal=proposal,
                human=Rating(rating),
                reviewer="Pat Example",
                note=note if position == len(ratings) - 1 else "an earlier, replaced note",
            )
    for minutes in MINUTES[number]:
        store.record_review_minutes(course_id, minutes=minutes, reviewer="Pat Example")


@pytest.fixture
def reviewed(paths: DataPaths, payload) -> Iterator[tuple[RunStore, list[str]]]:
    store = RunStore.open(paths)
    try:
        ids = []
        for number in (1, 2):
            course_id = finished_course(store, paths, payload)
            plant(store, course_id, payload, number)
            ids.append(course_id)
        yield store, ids
    finally:
        store.dispose()


def run_main(monkeypatch, paths: DataPaths, capsys, *argv: str) -> tuple[int, str, str]:
    monkeypatch.setenv("SIGHTLINE_DATA_DIR", str(paths.root))
    monkeypatch.chdir(paths.root)  # no .env from a checkout
    reset_settings_cache()
    try:
        code = main(list(argv))
    finally:
        reset_settings_cache()
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def figures(**counts: int) -> dict[str, int]:
    return {name: counts.get(name, 0) for name in FIGURES}


# -- the counts ----------------------------------------------------------------------------------


def test_the_counts_on_planted_reviews_are_exact(reviewed, paths) -> None:
    store, ids = reviewed
    courses = [read_course(store, paths, cid, label=f"course {n}") for n, cid in enumerate(ids, 1)]
    report = compare(courses)

    assert report["courses"] == [
        {
            "course": "course 1",
            "pack_id": PACK,
            "rows": 68,
            "reviewed": 10,
            "unrated": 58,
            "agree": 3,
            "minutes": None,
        },
        {
            "course": "course 2",
            "pack_id": PACK,
            "rows": 68,
            "reviewed": 2,
            "unrated": 66,
            "agree": 2,
            "minutes": 50,
        },
    ]
    assert report["totals"] == figures(
        reviewed=12,
        agree=5,
        one_band=2,
        more_than_one_band=1,
        no_response_rated=2,
        reviewer_no_response=1,
        not_applicable_differs=1,
        machine_evidence=8,
        noted=4,
        noted_missed=2,
        noted_over_reached=1,
        missed_without_evidence=1,
    )
    assert report["tiers"] == {
        "A": figures(
            reviewed=6, agree=3, one_band=2, more_than_one_band=1, machine_evidence=5,
            noted=1, noted_over_reached=1,
        ),
        "B": figures(
            reviewed=4, agree=1, no_response_rated=2, reviewer_no_response=1,
            machine_evidence=2, noted=2, noted_missed=2, missed_without_evidence=1,
        ),
        "C": figures(reviewed=1, agree=1, machine_evidence=1, noted=1),
        "D": figures(reviewed=1, not_applicable_differs=1),
    }  # fmt: skip
    rows = report["rows"]
    assert list(rows) == [
        f"{PACK}:{code}"
        for code in (
            "ACD 1", "ACD 2", "COAL 3", "COAL 4", "COAL 7", "ENIN 1", "GSOV 2", "MOB 1", "MOB 5",
            "MOB 7",
        )
    ]  # fmt: skip
    assert rows[f"{PACK}:ACD 1"] == {
        "tier": "A",
        **figures(reviewed=2, agree=1, one_band=1, machine_evidence=2),
    }
    assert rows[f"{PACK}:COAL 3"] == {
        "tier": "B",
        **figures(
            reviewed=2, agree=1, no_response_rated=1, noted=1, noted_missed=1,
            missed_without_evidence=1,
        ),
    }  # fmt: skip
    assert rows[f"{PACK}:MOB 7"] == {
        "tier": "A",
        **figures(reviewed=1, agree=1, machine_evidence=1),
    }
    assert rows[f"{PACK}:MOB 5"] == {"tier": "D", **figures(reviewed=1, not_applicable_differs=1)}
    # Every reviewed row falls in exactly one outcome.
    for entry in [*rows.values(), *report["tiers"].values(), report["totals"]]:
        assert entry["reviewed"] == sum(
            entry[name]
            for name in (
                "agree", "one_band", "more_than_one_band", "no_response_rated",
                "reviewer_no_response", "not_applicable_differs",
            )
        )  # fmt: skip


def test_the_command_prints_the_same_counts_and_no_course_text(
    reviewed, paths, payload, monkeypatch, capsys
) -> None:
    store, ids = reviewed
    code, out, err = run_main(monkeypatch, paths, capsys, *ids, "--json")
    assert code == 0, err
    printed = json.loads(out)
    assert_counts_only(printed)
    expected = compare(
        [read_course(store, paths, cid, label=f"course {n}") for n, cid in enumerate(ids, 1)]
    )
    assert printed == expected

    code, table, err = run_main(monkeypatch, paths, capsys, *ids)
    assert code == 0, err
    assert "Tier A" in table and f"{PACK}:COAL 3 (B)" in table and "not recorded" in table

    quotes = [
        evidence["quote"]
        for row in payload["extraction"]["rows"]
        for evidence in row["result"].get("evidence") or ()
    ]
    observed = [
        finding["observed"]
        for row in payload["projection"]["rows"]
        for contribution in row.get("contributions") or ()
        for finding in contribution.get("findings") or ()
    ]
    notes = [note for plan in PLANTED.values() for _, _, note in plan if note]
    secrets = [
        *quotes,
        *observed,
        *notes,
        "an earlier, replaced note",
        "Office hours",
        "Pat Example",
        *ids,
    ]
    course_name = payload["course"].get("name")
    if course_name:
        secrets.append(course_name)
    assert quotes and observed, "the sample must carry quotes for this test to mean anything"
    # A one- or two-word quote ("1", "Week 2") could match a count or a heading by chance; every
    # quote of a few words or more is checked.
    secrets = [secret for secret in secrets if len(secret) >= 12]
    assert len(secrets) > 50
    for text in (out, table, err):
        for secret in secrets:
            assert secret not in text, f"{secret[:40]!r} reached the output"


def test_a_course_with_no_recorded_ratings_is_refused(
    paths, payload, monkeypatch, capsys, reviewed
) -> None:
    store, ids = reviewed
    bare = finished_course(store, paths, payload)
    with pytest.raises(GoldSetError, match="no recorded ratings"):
        read_course(store, paths, bare, label="course 1")
    # Minutes alone are not a review either.
    store.record_review_minutes(bare, minutes=30, reviewer="Pat Example")
    with pytest.raises(GoldSetError, match="no recorded ratings"):
        read_course(store, paths, bare, label="course 1")

    code, out, err = run_main(monkeypatch, paths, capsys, ids[0], bare)
    assert code == 2
    assert out == ""
    assert "course 2 has no recorded ratings" in err
    assert bare not in err


def test_refusals_unknown_course_duplicates_and_no_store(
    reviewed, paths, monkeypatch, capsys, tmp_path
) -> None:
    _, ids = reviewed
    code, out, err = run_main(monkeypatch, paths, capsys, ids[0], "no-such-course")
    assert (code, out) == (2, "") and "course 2 is not a course" in err
    code, out, err = run_main(monkeypatch, paths, capsys, ids[0], ids[0])
    assert (code, out) == (2, "") and "named twice" in err
    empty = DataPaths.from_setting(tmp_path / "empty-root").ensure()
    code, out, err = run_main(monkeypatch, empty, capsys, ids[0])
    assert (code, out) == (2, "") and "no run store" in err
    assert not empty.database.exists(), "the command must not create a store"


# -- the pieces ----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("machine", "human", "expected"),
    [
        ("minor", "minor", "agree"),
        ("no_response", "no_response", "agree"),
        ("sufficiently_present", "minor", "one_band"),
        ("major", "moderate", "one_band"),
        ("sufficiently_present", "major", "more_than_one_band"),
        ("minor", "major", "more_than_one_band"),
        ("no_response", "sufficiently_present", "no_response_rated"),
        ("no_response", "not_applicable", "no_response_rated"),
        ("moderate", "no_response", "reviewer_no_response"),
        ("not_applicable", "no_response", "reviewer_no_response"),
        ("not_applicable", "minor", "not_applicable_differs"),
        ("sufficiently_present", "not_applicable", "not_applicable_differs"),
    ],
)
def test_outcome(machine: str, human: str, expected: str) -> None:
    assert outcome(machine, human) == expected


def test_outcome_refuses_a_label() -> None:
    with pytest.raises(GoldSetError):
        outcome("Minor Revision", "minor")


def test_note_tags() -> None:
    assert note_tag(None) is None
    assert note_tag("   ") is None
    assert note_tag("Missed: x") == "noted_missed"
    assert note_tag("  MISSED: x") == "noted_missed"
    assert note_tag("Over-reached: x") == "noted_over_reached"
    assert note_tag("overreached: x") == "noted_over_reached"
    assert note_tag("I missed lunch") == "noted"
    assert note_tag("missed it") == "noted"


def _good(reviewed, paths) -> dict[str, Any]:
    store, ids = reviewed
    return compare([read_course(store, paths, ids[0], label="course 1")])


@pytest.mark.parametrize(
    "spoil",
    [
        lambda p: p.update(note="Missed: some text"),
        lambda p: p["courses"][0].update(course="Intro to Biology"),
        lambda p: p["courses"][0].update(minutes="forty"),
        lambda p: p["courses"][0].update(pack_id="A Course Name With Spaces"),
        lambda p: p["rows"].update(
            {"Office hours are Tuesdays": dict(p["rows"][next(iter(p["rows"]))])}
        ),
        lambda p: p["rows"][next(iter(p["rows"]))].update(note="text"),
        lambda p: p["rows"][next(iter(p["rows"]))].update(agree="three"),
        lambda p: p["rows"][next(iter(p["rows"]))].update(tier="a quote"),
        lambda p: p["totals"].update(reviewed=True),
        lambda p: p["tiers"].pop("D"),
    ],
)
def test_the_counts_only_gate_refuses_text(reviewed, paths, spoil) -> None:
    report = json.loads(json.dumps(_good(reviewed, paths)))
    assert_counts_only(report)
    spoil(report)
    with pytest.raises(GoldSetError, match="counts only"):
        assert_counts_only(report)
    with pytest.raises(GoldSetError):
        render(report)


def test_compare_refuses_nothing() -> None:
    with pytest.raises(GoldSetError):
        compare([])


# -- minutes on the review screen -----------------------------------------------------------------


@pytest.fixture
def client(settings: Settings, paths: DataPaths, payload) -> Iterator[tuple[TestClient, str]]:
    store = RunStore.open(paths)
    try:
        course_id = finished_course(store, paths, payload)
    finally:
        store.dispose()
    with TestClient(create_app(settings)) as test_client:
        yield test_client, course_id


def test_store_refuses_minutes_that_are_not_a_whole_number_in_range(reviewed) -> None:
    store, ids = reviewed
    for bad in (0, -5, REVIEW_MINUTES_MAX + 1, 1.5, True, "30"):
        with pytest.raises(ValueError):
            store.record_review_minutes(ids[0], minutes=bad, reviewer="Pat Example")  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        store.record_review_minutes(ids[0], minutes=10, reviewer="  ")
    with pytest.raises(KeyError):
        store.record_review_minutes("no-such-course", minutes=10, reviewer="Pat Example")
    latest = store.latest_review_minutes(ids[1])
    assert latest is not None and latest.minutes == 50
    assert store.latest_review_minutes(ids[0]) is None


def test_the_review_index_records_minutes_per_course(client) -> None:
    test_client, course = client
    # Before the review is opened, nothing is recorded.
    early = test_client.post(f"/review/{course}/minutes", data={"minutes": "30"})
    assert early.status_code == 409

    page = test_client.get(f"/review/{course}").text
    assert "Time this review took" in page
    assert "No minutes are recorded for this review yet." in page
    assert (
        'action="/review/' not in page.split('id="minutes"')[1].split("</section>")[0]
    ), "no form is offered without a reviewer name"
    refused = test_client.post(f"/review/{course}/minutes", data={"minutes": "30"})
    assert refused.status_code == 409
    assert "No reviewer name is set" in refused.text

    response = test_client.post(
        "/settings/reviewer", data={"reviewer": "Pat Example"}, follow_redirects=False
    )
    assert response.status_code == 303
    page = test_client.get(f"/review/{course}").text
    assert f'action="/review/{course}/minutes"' in page
    assert 'name="minutes" type="number"' in page

    for bad in ("", "0", "abc", "12.5", "-3", str(REVIEW_MINUTES_MAX + 1), "٣"):
        response = test_client.post(f"/review/{course}/minutes", data={"minutes": bad})
        assert response.status_code == 400, bad
        assert "nothing was recorded" in response.text

    store: RunStore = test_client.app.state.store  # type: ignore[attr-defined]
    assert store.latest_review_minutes(course) is None

    done = test_client.post(
        f"/review/{course}/minutes", data={"minutes": " 95 "}, follow_redirects=False
    )
    assert done.status_code == 303
    assert done.headers["location"].endswith("?timed=1#minutes")
    page = test_client.get(done.headers["location"]).text
    assert "Recorded: 95 minutes." in page
    assert "95 minutes, recorded by Pat Example on" in page

    test_client.post(f"/review/{course}/minutes", data={"minutes": "1"})
    page = test_client.get(f"/review/{course}").text
    assert "1 minute, recorded by Pat Example" in page
    latest = store.latest_review_minutes(course)
    assert latest is not None and latest.minutes == 1
