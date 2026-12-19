"""Item 73: a criterion's repeated passages are grouped; the PDF prints a few of them with counts.

Decided 2026-12-15 (operator): group, then filter. One grouping function
(:func:`sightline.extract.groups.group_passages`) is shared by the PDF, the workbook and the review
screen. The PDF prints a count line, at most ``PDF_PASSAGE_GROUPS`` groups each with how many places
it is in and its links, then one line naming how many more there are and where every one is listed.
Nothing is dropped.

The fixture is synthetic: the committed sample review (itself made from the synthetic sample
course) with one Engagement and Interaction row's verified quotes replaced by invented ones — one
sentence planted in twelve modules with its numbers varying, and thirty distinct quotes.
"""

from __future__ import annotations

import csv
import dataclasses
import io
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest

from pdf_reader import read_pdf
from sightline.batch import ExportGate, create_batch_run
from sightline.detect.base import Location, Tier
from sightline.extract import groups as groups_module
from sightline.extract.base import Evidence
from sightline.extract.groups import PassageGroup, group_passages, passage_key
from sightline.model import ArtifactKind
from sightline.report import (
    COURSE_REPORT_FILENAME,
    EVIDENCE_FILENAME,
    build_report,
    parse_review,
    to_pdf,
)
from sightline.report import export as export_module
from sightline.report.export import export_course
from sightline.report.loader import LoadedReview
from sightline.report.model import PDF_PASSAGE_GROUPS, ReportModel, RowDetail
from sightline.review.screen import ReviewScreen, View
from sightline.rubric.overrides import MachineProposal, record_override
from sightline.store import RunStore
from sightline.voice import Voice
from sightline.voice import render as render_module
from sightline.voice.render import render_passages
from sightline.workbook import CELL_LIMIT, WORKBOOK_FILENAME, build_workbook, to_xlsx

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample-report" / "review.json"
OPENED = datetime.fromisoformat("2026-12-15T12:00:00+00:00")
#: The Tier B and the Tier C row of the sample's Engagement and Interaction section the fixtures
#: plant quotes in. Both are routed in the committed sample review.
TIER_B_ROW = "ENIN 5"
TIER_C_ROW = "ENIN 7"

#: Thirty invented topics. No digit in any, so no two read the same once numbers are set aside.
TOPICS = (
    "glacier",
    "harbor",
    "lantern",
    "meadow",
    "orchard",
    "quarry",
    "ravine",
    "summit",
    "tundra",
    "valley",
    "willow",
    "canyon",
    "delta",
    "estuary",
    "fjord",
    "geyser",
    "isthmus",
    "lagoon",
    "mesa",
    "oasis",
    "prairie",
    "reef",
    "savanna",
    "steppe",
    "terrace",
    "upland",
    "wetland",
    "atoll",
    "bayou",
)
assert len(TOPICS) == 29 and len(set(TOPICS)) == 29


def _location(index: int, *, title: str, within: str | None = None, exact: bool = True) -> Location:
    return Location(
        artifact_id=f"page-{index}",
        artifact_kind=ArtifactKind.PAGE,
        title=title,
        canvas_path=f"/courses/4410/pages/page-{index}",
        link_exact=exact,
        within=within,
    )


def _quote(text: str, location: Location, *, tier: Tier = Tier.B, stated: str = "") -> Evidence:
    return Evidence(
        extractor="row",
        tier=tier,
        quote=text,
        location=location,
        stated_location=stated or "the model's own guess at a place",
    )


def planted(tier: Tier = Tier.B, *, modules: int = 12, distinct: int = 30) -> tuple[Evidence, ...]:
    """One sentence in ``modules`` modules, numbers varying, among ``distinct`` distinct quotes, in
    course order: each module's planted line, then two distinct quotes, then any left over. With
    the defaults: forty-two quotes in forty-two places, thirty-one passage groups."""
    texts = [
        # Shares its opening words with the planted sentence: a prefix or containment merge would
        # take it into the planted group. It is a different wording and must stay its own group.
        "Email me or call the department office.",
        *(f"Reflect on the {topic} reading and reply to two classmates." for topic in TOPICS),
    ][:distinct]
    others = [
        _quote(text, _location(100 + index, title=f"Discussion {index + 1}"), tier=tier)
        for index, text in enumerate(texts)
    ]
    out: list[Evidence] = []
    for module in range(1, modules + 1):
        page = _location(module, title=f"Module {module} Overview")
        out.append(
            _quote(
                f"Email me or use the Teams chat with questions about week {module}.",
                page,
                tier=tier,
            )
        )
        out.extend(others[2 * (module - 1) : 2 * module])
    out.extend(others[2 * modules :])
    assert len(out) == modules + len(texts)
    return tuple(out)


def _with_evidence(loaded: LoadedReview, code: str, evidence: Sequence[Evidence]) -> LoadedReview:
    extraction = loaded.extractions[code]
    result = dataclasses.replace(extraction.result, evidence=tuple(evidence))
    extractions = dict(loaded.extractions)
    extractions[code] = dataclasses.replace(extraction, result=result)
    return dataclasses.replace(loaded, extractions=extractions)


@pytest.fixture(scope="module")
def sample() -> LoadedReview:
    return parse_review(SAMPLE.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def twelve(sample) -> LoadedReview:
    return _with_evidence(sample, TIER_B_ROW, planted())


def _detail(model: ReportModel, code: str) -> RowDetail:
    return next(d for section in model.full for d in section.details if d.code == code)


def _passages(model: ReportModel, code: str):
    (passages,) = [b.passages for b in _detail(model, code).blocks if b.passages is not None]
    return passages


# -- the grouping function ------------------------------------------------------------------------


def test_the_key_folds_case_spacing_punctuation_and_digit_runs_and_nothing_else() -> None:
    assert passage_key("Email me,  or   Teams chat!") == passage_key("email me or teams chat")
    assert passage_key("Due in Week 3 (by 11:59)") == passage_key("due in week 12 — by 9.00")
    assert passage_key("Week 1") != passage_key("Week")
    # Containment and paraphrase never merge: that is item 74's measurement.
    assert passage_key("Email me") != passage_key("Email me or use Teams chat")
    assert passage_key("Write to me") != passage_key("Email me")
    # A quote of punctuation alone is its own key, never every other run of punctuation's.
    assert passage_key("...") != passage_key("!!!")
    assert passage_key("...") == passage_key("...")


def test_the_planted_sentence_is_one_group_of_twelve_places_with_numbers_aside() -> None:
    evidence = planted()
    found = group_passages(evidence)
    assert len(found) == 31
    first = found[0]
    assert len(first.places) == 12 and len(first.members) == 12
    assert first.shown is evidence[0]  # the first place in course order, verbatim
    assert first.numbers_differ and not first.form_differs
    assert [len(g.places) for g in found[1:]] == [1] * 30
    # Equal places, then course order.
    assert [g.first for g in found[1:]] == sorted(g.first for g in found[1:])


def test_two_members_at_one_place_are_one_place_whatever_the_model_said() -> None:
    """The place is the verified location. The model's own unverified statement of where it looked
    (``model_stated_location_unverified``) neither splits a place nor names one."""
    page = _location(7, title="Start Here")
    other = _location(8, title="Syllabus", exact=False)
    evidence = (
        _quote("Office hours are on Tuesdays.", page, stated="Module 1, top of page"),
        _quote("office hours are on tuesdays", page, stated="the syllabus, I think"),
        _quote("Office hours are on Tuesdays.", other, stated="Start Here page"),
    )
    (group,) = group_passages(evidence)
    assert group.places == (page, other)
    assert group.form_differs and not group.numbers_differ
    rendered = render_passages(evidence, base_url="https://canvas.example.edu")
    assert rendered is not None
    (entry,) = rendered.groups
    assert entry.head.text == (
        "“Office hours are on Tuesdays.” appears in 2 places "
        "(the same wording, capitals, spacing and punctuation aside)"
    )
    assert [p.link_exact for p in entry.places] == [True, False]  # the search link stays marked
    everything = rendered.count.text + entry.line(Voice()).text
    assert "I think" not in everything and "top of page" not in everything
    assert rendered.count.text == "1 distinct passage in 2 places across 2 Canvas items"


def test_equal_inputs_give_equal_output() -> None:
    assert group_passages(planted()) == group_passages(planted())
    assert render_passages(planted()) == render_passages(planted())


# -- a mutant that drops places or merges two wordings goes red ------------------------------------


def _audit(evidence: Sequence[Evidence], found: Sequence[PassageGroup]) -> list[str]:
    """What a correct grouping guarantees, checked from the evidence rather than from the code."""
    problems = []
    members = [id(m) for g in found for m in g.members]
    if sorted(members) != sorted(id(e) for e in evidence):
        problems.append("a quote is in no group, or in two")
    for group in found:
        expected = tuple(dict.fromkeys(m.location for m in group.members))
        if group.places != expected:
            problems.append(f"group {group.key!r} lists {len(group.places)} of {len(expected)}")
        if len({passage_key(m.quote) for m in group.members}) != 1:
            problems.append(f"group {group.key!r} merges two different wordings")
    return problems


def _drops_places(evidence: Sequence[Evidence]) -> tuple[PassageGroup, ...]:
    return tuple(dataclasses.replace(g, places=g.places[:1]) for g in group_passages(evidence))


def _merges_on_prefix(evidence: Sequence[Evidence]) -> tuple[PassageGroup, ...]:
    real = groups_module.passage_key
    try:
        groups_module.passage_key = lambda text: real(text)[:12]  # type: ignore[assignment]
        return group_passages(evidence)
    finally:
        groups_module.passage_key = real


def _twelve_module_problems(model: ReportModel) -> list[str]:
    """The decided shape of the twelve-module fixture, as a list of what differs."""
    problems = []
    passages = _passages(model, TIER_B_ROW)
    if len(passages.groups) != PDF_PASSAGE_GROUPS:
        problems.append(f"{len(passages.groups)} groups printed")
    head = passages.groups[0]
    if len(head.places) != 12 or "appears in 12 places" not in head.text.text:
        problems.append(f"the planted group prints {len(head.places)} places: {head.text.text}")
    if "(the same wording, numbers aside)" not in head.text.text:
        problems.append("the planted group does not say its numbers differ")
    if any("appears in 1 place" not in g.text.text for g in passages.groups[1:]):
        problems.append("a following group is not one place")
    if passages.total != 31:
        problems.append(f"{passages.total} groups in all")
    if (
        passages.more is None
        or "26 further distinct passages, in 26 places" not in passages.more.text
    ):
        problems.append(f"the pointer line reads {passages.more}")
    return problems


def test_the_audit_and_the_shape_pass_the_real_function_and_fail_each_mutant(
    sample, monkeypatch
) -> None:
    evidence = planted()
    assert _audit(evidence, group_passages(evidence)) == []
    assert _audit(evidence, _drops_places(evidence))
    assert _audit(evidence, _merges_on_prefix(evidence))

    loaded = _with_evidence(sample, TIER_B_ROW, evidence)
    assert _twelve_module_problems(build_report(loaded, created=OPENED)) == []
    for mutant in (_drops_places, _merges_on_prefix):
        monkeypatch.setattr(render_module, "group_passages", mutant)
        assert _twelve_module_problems(build_report(loaded, created=OPENED)), mutant.__name__
        monkeypatch.undo()


# -- the PDF -------------------------------------------------------------------------------------


def test_the_pdf_prints_one_group_of_twelve_four_more_and_26_more(twelve) -> None:
    model = build_report(twelve, created=OPENED)
    assert _twelve_module_problems(model) == []
    passages = _passages(model, TIER_B_ROW)
    assert passages.count.text == "31 distinct passages in 42 places across 42 Canvas items"
    assert passages.more is not None
    assert passages.more.text == (
        "The workbook review.xlsx also lists 26 further distinct passages, in 26 places."
    )
    # Every place of a printed group is a link, and the model lists it among the report's links.
    links = {url for code, url in model.links() if code == TIER_B_ROW}
    for entry in passages.groups:
        assert {place.url for place in entry.places} <= links
    text = "\n".join(page.text for page in read_pdf(to_pdf(model)))
    flat = " ".join(text.split())
    assert "Teams chat with questions about week 1.” appears in 12 places" in flat
    assert "26 further distinct passages, in 26 places" in flat
    assert flat.count("appears in") >= PDF_PASSAGE_GROUPS
    # The groups past the fifth are not printed: their topics are absent from the PDF.
    printed = {t for t in TOPICS if f"the {t} reading" in flat}
    assert len(printed) == PDF_PASSAGE_GROUPS - 2  # the planted group and the e-mail line take two


def test_five_groups_or_fewer_print_every_one_and_no_pointer_line(sample) -> None:
    five = planted(modules=5, distinct=4)  # the planted group and four distinct quotes
    found = group_passages(five)
    assert len(found) == PDF_PASSAGE_GROUPS
    model = build_report(_with_evidence(sample, TIER_B_ROW, five), created=OPENED)
    passages = _passages(model, TIER_B_ROW)
    assert len(passages.groups) == passages.total == PDF_PASSAGE_GROUPS
    assert passages.more is None
    six = planted(modules=5, distinct=5)
    assert len(group_passages(six)) == PDF_PASSAGE_GROUPS + 1
    model = build_report(_with_evidence(sample, TIER_B_ROW, six), created=OPENED)
    assert _passages(model, TIER_B_ROW).more is not None
    text = " ".join("\n".join(p.text for p in read_pdf(to_pdf(model))).split())
    assert "1 further distinct passage, in 1 place." in text


def test_tier_a_and_tier_c_blocks_never_share_one_with_the_groups(sample) -> None:
    loaded = _with_evidence(
        _with_evidence(sample, TIER_B_ROW, planted()), TIER_C_ROW, planted(Tier.C)
    )
    model = build_report(loaded, created=OPENED)
    for code in (TIER_B_ROW, TIER_C_ROW):
        for block in _detail(model, code).blocks:
            registers = {s.register for s in block.sentences}
            if block.passages is not None:
                assert block.register == "B"
                registers |= {block.passages.count.register}
                registers |= {entry.text.register for entry in block.passages.groups}
            assert registers == {block.register}
    question = _detail(model, TIER_C_ROW)
    assert [b.register for b in question.blocks if b.passages is not None] == ["B"]
    assert any(
        s.role == "question" for b in question.blocks if b.register == "C" for s in b.sentences
    )


def test_the_same_review_gives_the_same_pdf_bytes(twelve) -> None:
    assert to_pdf(build_report(twelve, created=OPENED)) == to_pdf(
        build_report(twelve, created=OPENED)
    )


def test_a_row_whose_quotes_and_evidence_disagree_is_refused(twelve) -> None:
    """The groups stand for exactly the quotes the renderer printed, or the report is not built."""
    from sightline.report.model import ReportError, passages_of

    rendered = twelve.render().row(TIER_B_ROW)
    assert rendered is not None and len(rendered.by_role("quote")) == 42
    extraction = twelve.extractions[TIER_B_ROW]
    short = dataclasses.replace(
        extraction, result=dataclasses.replace(extraction.result, evidence=planted()[:-1])
    )
    with pytest.raises(ReportError, match="42 passage"):
        passages_of(rendered, short, Voice(), base_url=twelve.base_url)
    whole = passages_of(rendered, extraction, Voice(), base_url=twelve.base_url)
    assert whole is not None and whole.total == 31


# -- the workbook --------------------------------------------------------------------------------


def _workbook(loaded: LoadedReview):
    return build_workbook(
        loaded.projection,
        loaded.pack,
        base_url=loaded.base_url or "",
        created=OPENED,
        report=loaded.report,
        extractions=loaded.extractions,
        course_id=loaded.course_id,
    )


def _via_csv(data: bytes, where: Path) -> list[tuple[str, list[list[str]]]]:
    book = openpyxl.load_workbook(io.BytesIO(data))
    out = []
    for index, sheet in enumerate(book.worksheets):
        path = where / f"sheet{index}.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerows(
                [
                    ["" if c is None else str(c) for c in row]
                    for row in sheet.iter_rows(values_only=True)
                ]
            )
        with path.open(newline="", encoding="utf-8") as handle:
            out.append((sheet.title, [list(row) for row in csv.reader(handle)]))
    return out


def test_the_workbook_lists_every_group_and_keeps_every_place_on_the_action_plan(
    twelve, tmp_path
) -> None:
    model = _workbook(twelve)
    (criteria_name, criteria), (_, plan) = model.values()
    header = criteria[0]
    row = next(r for r in criteria[1:] if r[header.index("Code")] == TIER_B_ROW)
    evidence = row[header.index("Evidence")].split("\n")
    assert "31 distinct passages in 42 places across 42 Canvas items" in evidence
    groups = [line for line in evidence if "” appears in " in line]
    assert len(groups) == 31  # every group, not five
    assert groups[0].count("Module ") == 12  # the planted group names all twelve places
    assert all(line.count("Discussion ") == 1 for line in groups[1:])
    # The Action Plan sheet keeps one line per located quote, as before.
    plan_header = plan[0]
    lines = [p for p in plan[1:] if p[plan_header.index("Code")] == TIER_B_ROW]
    assert len(lines) == 42
    # ...and the whole workbook survives the CSV round trip cell for cell.
    assert _via_csv(to_xlsx(model), tmp_path) == model.values()
    assert criteria_name == "Criteria"


# -- the review screen ---------------------------------------------------------------------------


def test_the_review_screen_shows_five_groups_as_examples_and_points_at_the_workbook(twelve) -> None:
    """Item 97 replaced item 73's every-group list: the row keeps the count line and the pointer,
    and its one expander holds the first five groups, most places first, each with every place."""
    screen = ReviewScreen(
        course_id="c", review=twelve, opened=OPENED, records={}, reviewer="A Reviewer"
    )
    page = screen.category("ENIN", View())
    row = next(r for r in page.rows if r.code == TIER_B_ROW)
    (passages,) = [b.passages for b in row.blocks if b.passages is not None]
    assert passages.total == 31
    assert passages.groups == ()
    assert passages.count.text == "31 distinct passages in 42 places across 42 Canvas items"
    assert passages.more is not None
    assert passages.more.text == (
        "The workbook review.xlsx also lists 26 further distinct passages, in 26 places."
    )
    assert [len(example.places) for example in row.examples] == [12, 1, 1, 1, 1]
    assert all(place.url for example in row.examples for place in example.places)
    assert not any(s.role == "quote" for b in row.blocks for s in b.sentences)


# -- stored review files -------------------------------------------------------------------------


def test_a_stored_review_file_loads_unchanged_and_carries_no_groups() -> None:
    """Grouping happens at render time; the file is read exactly as before."""
    text = SAMPLE.read_text(encoding="utf-8")
    assert "passage_group" not in text and "distinct passage" not in text
    loaded = parse_review(text)
    for code, extraction in loaded.extractions.items():
        evidence = extraction.result.evidence
        found = group_passages(evidence)
        assert sum(len(g.members) for g in found) == len(evidence), code


# -- a criterion whose groups overflow the Evidence cell (roadmap item 77) -----------------------

#: Enough distinct long quotes that their group lines run well past Excel's cell limit.
OVERFLOW_QUOTES = 200
OVERFLOW_FILLER = (
    "Post your reflection to the discussion board, read what two classmates wrote, and reply to "
    "each of them with a question about the method they chose and the evidence they gathered."
)


def overflowing(tier: Tier = Tier.B) -> tuple[Evidence, ...]:
    """``OVERFLOW_QUOTES`` distinct invented quotes, each in its own place, with no digit in any
    text so no two read the same once numbers are set aside."""
    pairs = [(a, b) for a in TOPICS for b in TOPICS if a != b][:OVERFLOW_QUOTES]
    assert len(pairs) == OVERFLOW_QUOTES
    return tuple(
        _quote(
            f"Compare the {a} field notes with the {b} survey. {OVERFLOW_FILLER}",
            _location(1000 + index, title=f"Field Study {a.title()} and {b.title()}"),
            tier=tier,
        )
        for index, (a, b) in enumerate(pairs)
    )


@pytest.fixture(scope="module")
def overflow(sample) -> LoadedReview:
    return _with_evidence(sample, TIER_B_ROW, overflowing())


def test_the_overflow_fixture_really_overflows_the_cell() -> None:
    """Self-test: one line per group, every line in full, would be past the limit."""
    rendered = render_passages(overflowing(), base_url="https://canvas.example.edu")
    assert rendered is not None and len(rendered.groups) == OVERFLOW_QUOTES
    voice = Voice()
    full = "\n".join([rendered.count.text, *(g.line(voice).text for g in rendered.groups)])
    assert len(full) > CELL_LIMIT + 10_000


def test_an_overflowing_evidence_cell_keeps_whole_lines_and_names_the_rest(
    overflow, tmp_path
) -> None:
    model = _workbook(overflow)
    (_, criteria), (_, plan) = model.values()
    header = criteria[0]
    row = next(r for r in criteria[1:] if r[header.index("Code")] == TIER_B_ROW)
    cell = row[header.index("Evidence")]
    assert len(cell) <= CELL_LIMIT
    lines = cell.split("\n")
    rendered = render_passages(overflowing(), base_url=overflow.base_url)
    assert rendered is not None
    voice = Voice()
    every = [g.line(voice).text for g in rendered.groups]
    assert rendered.count.text in lines
    # Whole group lines, in group order, none cut: a prefix of the full list.
    kept = [line for line in lines if "” appears in " in line]
    assert 0 < len(kept) < OVERFLOW_QUOTES
    assert kept == every[: len(kept)]
    # The closing line names the rest, in how many places, and where each place is listed.
    rest = OVERFLOW_QUOTES - len(kept)
    assert lines[-1] == (
        f"The Action Plan sheet lists {rest} further distinct passages for {TIER_B_ROW}, "
        f"in {rest} places, with a line for each place."
    )
    # Nothing dropped: the Action Plan sheet has a line for every place.
    plan_header = plan[0]
    listed = [p for p in plan[1:] if p[plan_header.index("Code")] == TIER_B_ROW]
    assert len(listed) == OVERFLOW_QUOTES
    text = "\n".join(p[plan_header.index("Action plan")] for p in listed)
    for evidence in overflowing():
        assert evidence.quote in text
    assert model.violations() == []
    assert _via_csv(to_xlsx(model), tmp_path) == model.values()


def test_a_cell_under_the_limit_is_unchanged(twelve) -> None:
    model = _workbook(twelve)
    (_, criteria), _ = model.values()
    header = criteria[0]
    row = next(r for r in criteria[1:] if r[header.index("Code")] == TIER_B_ROW)
    assert "Action Plan sheet lists" not in row[header.index("Evidence")]


def test_export_course_writes_every_file_for_an_overflowing_review(
    overflow, paths, monkeypatch
) -> None:
    store = RunStore.open(paths)
    try:
        run_id = create_batch_run(store, ["one"], rubric_pack=overflow.pack.id)
        run = store.get_run(run_id)
        assert run is not None
        course_id = run.courses[0].id
        ExportGate(store, paths).open_review(course_id)
        # The read side is patched: the review file the store names is the overflow fixture.
        monkeypatch.setattr(export_module, "read_review", lambda *_args, **_kw: overflow)
        # An export is refused until every criterion is rated (roadmap item 99).
        for row in overflow.projection.rows:
            record_override(
                store,
                course_id=course_id,
                proposal=MachineProposal.from_projection(overflow.projection, row.code),
                human=row.rating,
                reviewer="Test reviewer",
            )
        written = export_course(store, paths, course_id)
    finally:
        store.dispose()
    assert sorted(path.name for path in written) == sorted(
        [COURSE_REPORT_FILENAME, EVIDENCE_FILENAME, WORKBOOK_FILENAME]
    )
    assert all(path.is_file() and path.stat().st_size > 0 for path in written)
