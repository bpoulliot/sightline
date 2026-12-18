"""Item 96: one colour for the course, from the reviewer's recorded ratings, shown as a stoplight.

The rule (roadmap item 96, decided 2026-12-17): the denominator is the rated criteria, less those
the **reviewer** recorded Not Applicable; red at Major Revision on 15 % or more of them; else yellow
at any Major Revision or at Moderate and Major together on 20 % or more; else green; nothing while
any criterion is unrated. Each boundary is tested at both row counts the shipped packs carry (18 for
RSI, 68 for 3.1.3). The screen tests run the committed synthetic sample review (68 rows, one
proposed Not Applicable) through the app; nothing here calls a model host or Canvas.
"""

from __future__ import annotations

import io
import re
from collections.abc import Iterator, Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import openpyxl
import pytest

from form_clients import FormClient as TestClient
from sightline.app import create_app
from sightline.config import Settings
from sightline.paths import DataPaths
from sightline.report import parse_review
from sightline.review.screen import ReviewScreen
from sightline.rubric import shipped_packs
from sightline.rubric.colour import (
    RED_MAJOR_SHARE,
    YELLOW_MODERATE_MAJOR_SHARE,
    Colour,
    course_colour,
)
from sightline.rubric.overrides import MachineProposal, record_override, reviewer_ratings
from sightline.rubric.states import Rating
from sightline.voice import default_register
from sightline.voice.bank import PhraseBankError, load_bank
from sightline.workbook import build_workbook, to_xlsx
from test_review_screen import OPENED, SAMPLE, finished_course, main_of
from test_review_screen import payload as payload  # noqa: F401  (the module-scoped fixture)

REPO = Path(__file__).resolve().parents[1]
VOICE_DIR = REPO / "src" / "sightline" / "voice"
TOKENS = REPO / "docs" / "tokens.css"
RSI = "uccs-oscqr-rsi"
REFERENCE = "uccs-oscqr-3-1-3"
REVIEWER = "Pat Example"
COLOUR_WORD = re.compile(r"\b(?:red|yellow|green)\b", re.IGNORECASE)

SP, MIN, MOD, MAJ = Rating.SUFFICIENTLY_PRESENT, Rating.MINOR, Rating.MODERATE, Rating.MAJOR
NA, NR = Rating.NOT_APPLICABLE, Rating.NO_RESPONSE


def codes_of(pack: str) -> tuple[str, ...]:
    return tuple(shipped_packs()[pack].codes)


def ratings(codes: Sequence[str], *, major=0, moderate=0, na=0, rest=SP) -> dict[str, Rating]:
    """Every criterion rated: ``na`` Not Applicable, then Major, then Moderate, then ``rest``."""
    out: dict[str, Rating] = {}
    for index, code in enumerate(codes):
        if index < na:
            out[code] = NA
        elif index < na + major:
            out[code] = MAJ
        elif index < na + major + moderate:
            out[code] = MOD
        else:
            out[code] = rest
    return out


# -- the rule ------------------------------------------------------------------------------------


def test_the_packs_carry_the_row_counts_the_rule_is_written_for() -> None:
    assert len(codes_of(RSI)) == 18
    assert len(codes_of(REFERENCE)) == 68


def test_the_thresholds_are_the_entrys_constants() -> None:
    assert Fraction(15, 100) == RED_MAJOR_SHARE
    assert Fraction(20, 100) == YELLOW_MODERATE_MAJOR_SHARE


# (pack, Not Applicable, Major, Moderate, colour). Each pair sits either side of a boundary; the
# rows marked "exact" land on it, where a float could have tipped the comparison.
BOUNDARIES = [
    # 18 rows, all counted: 15 % of 18 is 2.7, 20 % is 3.6.
    (RSI, 0, 3, 0, Colour.RED),
    (RSI, 0, 2, 0, Colour.YELLOW),
    (RSI, 0, 1, 0, Colour.YELLOW),
    (RSI, 0, 0, 4, Colour.YELLOW),
    (RSI, 0, 0, 3, Colour.GREEN),
    (RSI, 0, 0, 0, Colour.GREEN),
    # 18 rows, 3 left out: 15 counted; 3 Moderate is exactly 20 %.
    (RSI, 3, 0, 3, Colour.YELLOW),  # exact
    (RSI, 3, 0, 2, Colour.GREEN),
    (RSI, 3, 3, 0, Colour.RED),
    (RSI, 3, 2, 0, Colour.YELLOW),
    # 18 rows, 8 left out: 10 counted, so 2 Major is 20 % (red) and 1 is 10 % (yellow).
    (RSI, 8, 2, 0, Colour.RED),
    (RSI, 8, 1, 0, Colour.YELLOW),
    (RSI, 8, 0, 2, Colour.YELLOW),  # exact 20 %
    (RSI, 8, 0, 1, Colour.GREEN),
    # 68 rows, all counted: 15 % is 10.2, 20 % is 13.6.
    (REFERENCE, 0, 11, 0, Colour.RED),
    (REFERENCE, 0, 10, 0, Colour.YELLOW),
    (REFERENCE, 0, 1, 0, Colour.YELLOW),
    (REFERENCE, 0, 0, 14, Colour.YELLOW),
    (REFERENCE, 0, 0, 13, Colour.GREEN),
    (REFERENCE, 0, 0, 0, Colour.GREEN),
    # 68 rows, 8 left out: 60 counted; 9 Major is exactly 15 %, 12 Moderate exactly 20 %.
    (REFERENCE, 8, 9, 0, Colour.RED),  # exact
    (REFERENCE, 8, 8, 0, Colour.YELLOW),
    (REFERENCE, 8, 0, 12, Colour.YELLOW),  # exact
    (REFERENCE, 8, 0, 11, Colour.GREEN),
]


@pytest.mark.parametrize(("pack", "na", "major", "moderate", "expected"), BOUNDARIES)
def test_each_boundary(pack, na, major, moderate, expected) -> None:
    codes = codes_of(pack)
    result = course_colour(codes, ratings(codes, na=na, major=major, moderate=moderate))
    assert result.colour is expected
    assert result.rated == len(codes) - na
    assert (result.major, result.moderate) == (major, moderate)
    assert result.excluded == codes[:na]
    assert result.unrated == ()


@pytest.mark.parametrize("pack", [RSI, REFERENCE])
def test_minor_and_no_response_are_counted_and_light_nothing(pack) -> None:
    codes = codes_of(pack)
    for rest in (MIN, NR):
        result = course_colour(codes, ratings(codes, rest=rest))
        assert result.colour is Colour.GREEN
        assert result.rated == len(codes)


@pytest.mark.parametrize("pack", [RSI, REFERENCE])
def test_a_reviewer_not_applicable_leaves_a_criterion_out(pack) -> None:
    codes = codes_of(pack)
    # One Major short of red with every row counted; leaving rows out as Not Applicable shrinks
    # the denominator until the same Major count is red.
    major_at = len(codes) * 15 // 100  # one short of red with every row counted
    base = ratings(codes, major=major_at)
    assert course_colour(codes, base).colour is Colour.YELLOW
    left_out = dict(base)
    rest = [code for code in codes if base[code] is SP]
    needed = next(
        n for n in range(len(rest)) if Fraction(major_at, len(codes) - n) >= RED_MAJOR_SHARE
    )
    for code in rest[:needed]:
        left_out[code] = NA
    result = course_colour(codes, left_out)
    assert result.colour is Colour.RED
    assert result.excluded == tuple(rest[:needed])
    assert result.rated == len(codes) - needed


@pytest.mark.parametrize("pack", [RSI, REFERENCE])
def test_unrated_means_no_colour_and_names_what_is_unrated(pack) -> None:
    codes = codes_of(pack)
    every = ratings(codes)
    assert course_colour(codes, {}).colour is None
    assert course_colour(codes, {}).unrated == codes
    for missing in (codes[0], codes[-1]):
        partial = {code: rating for code, rating in every.items() if code != missing}
        result = course_colour(codes, partial)
        assert result.colour is None
        assert result.unrated == (missing,)


def test_a_proposal_of_not_applicable_excludes_nothing() -> None:
    # The function is handed only what the reviewer recorded. A row the review pass proposed Not
    # Applicable that the reviewer has not rated is simply unrated: it holds the colour back and
    # leaves nothing out.
    codes = codes_of(RSI)
    recorded = dict.fromkeys(codes[1:], SP)
    result = course_colour(codes, recorded)
    assert result.colour is None
    assert result.excluded == ()
    assert result.unrated == (codes[0],)


def test_every_criterion_left_out_gives_no_colour() -> None:
    codes = codes_of(RSI)
    result = course_colour(codes, dict.fromkeys(codes, NA))
    assert result.colour is None
    assert result.rated == 0
    assert result.unrated == ()
    assert result.excluded == codes


def test_a_rating_for_a_row_not_in_the_course_is_ignored() -> None:
    codes = codes_of(RSI)
    result = course_colour(codes, {**ratings(codes), "NOT-A-ROW": MAJ})
    assert result.colour is Colour.GREEN
    assert result.major == 0


# -- the screen ----------------------------------------------------------------------------------


@pytest.fixture
def course(paths: DataPaths, payload) -> str:  # noqa: F811
    return finished_course(paths, payload)


@pytest.fixture
def client(settings: Settings, course: str) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def store(client: TestClient):
    return client.app.state.store  # type: ignore[attr-defined]


@pytest.fixture(scope="module")
def loaded():
    return parse_review(SAMPLE.read_text(encoding="utf-8"))


def record_all(store, course: str, payload, chosen: Mapping[str, Rating]) -> None:  # noqa: F811
    for code, rating in chosen.items():
        record_override(
            store,
            course_id=course,
            proposal=MachineProposal.from_review(payload["projection"], code),
            human=rating,
            reviewer=REVIEWER,
        )


def colour_section(client: TestClient, course: str):
    main = main_of(client.get(f"/review/{course}").text)
    found = [node for node in main.walk() if node.attrs.get("id") == "colour"]
    assert len(found) == 1
    return found[0]


def proposed_na(loaded) -> str:
    (code,) = [row.code for row in loaded.projection.rows if row.rating is NA]
    return code


def test_the_sample_carries_what_these_tests_need(loaded) -> None:
    rows = loaded.projection.rows
    assert len(rows) == 68
    assert sum(row.rating is NA for row in rows) == 1
    assert sum(row.rating is MIN for row in rows) > 10, "proposals that would colour if read"


def test_with_no_rating_recorded_there_is_no_colour_and_no_lamp(client, course, loaded) -> None:
    section = colour_section(client, course)
    assert "data-colour" not in section.attrs
    assert section.find_all("span", **{"class": "lamp"}) == []
    assert not [node for node in section.walk() if node.has_class("lamp")]
    text = section.text()
    assert "No colour until the reviewer has recorded a rating on every criterion" in text
    assert "68 criteria" in text


def test_never_computed_from_a_proposal(
    client, course, store, loaded, payload
) -> None:  # noqa: F811
    # Every proposal on the sample is left as it is; the reviewer records Sufficiently Present on
    # every row. A colour read from the proposals would not be green, and with no record at all
    # there would be one; there is not.
    codes = [row.code for row in loaded.projection.rows]
    record_all(store, course, payload, dict.fromkeys(codes, SP))
    section = colour_section(client, course)
    assert section.attrs["data-colour"] == "green"
    # And a Major rating the reviewer records moves it, where the proposals did not.
    record_all(store, course, payload, dict.fromkeys(codes[:11], MAJ))
    assert colour_section(client, course).attrs["data-colour"] == "red"
    assert course_colour(codes, reviewer_ratings(store, course)).colour is Colour.RED


def test_the_stoplight_shows_three_lamps_one_lit_with_its_word_and_the_counts(
    client, course, store, loaded, payload  # noqa: F811
) -> None:
    codes = [row.code for row in loaded.projection.rows]
    na = proposed_na(loaded)
    chosen = dict.fromkeys(codes, SP)
    chosen[na] = NA
    for code in [c for c in codes if c != na][:2]:
        chosen[code] = MAJ
    for code in [c for c in codes if c != na][2:5]:
        chosen[code] = MOD
    record_all(store, course, payload, chosen)
    section = colour_section(client, course)
    assert section.attrs["data-colour"] == "yellow"
    lamps = [node for node in section.walk() if node.has_class("lamp")]
    assert [lamp.attrs["data-lamp"] for lamp in lamps] == ["red", "yellow", "green"]
    lit = [lamp for lamp in lamps if lamp.has_class("lit")]
    assert [lamp.attrs["data-lamp"] for lamp in lit] == ["yellow"]
    assert lit[0].text() == "Yellow"
    assert all(lamp.text() == "" for lamp in lamps if lamp is not lit[0])
    text = section.text()
    assert "2 of 67 rated criteria at Major Revision; 3 at Moderate Revision." in text
    assert f"left out of the count: {na}." in text
    assert "Red at Major Revision on 15% or more of the rated criteria" in text


def test_none_left_out_is_said(client, course, store, loaded, payload) -> None:  # noqa: F811
    codes = [row.code for row in loaded.projection.rows]
    record_all(store, course, payload, dict.fromkeys(codes, SP))
    text = colour_section(client, course).text()
    assert "No criterion is left out of the count" in text
    assert "1 of 68" not in text and "0 of 68 rated criteria at Major Revision" in text


def test_every_row_proposed_or_rated_not_applicable_carries_a_warning(
    client, course, store, loaded, payload  # noqa: F811
) -> None:
    na = proposed_na(loaded)
    other = next(row for row in loaded.projection.rows if row.rating is MIN)

    def warnings() -> dict[str, str]:
        found: dict[str, str] = {}
        for section in {row.section for row in loaded.projection.rows}:
            main = main_of(client.get(f"/review/{course}/category/{section}").text)
            for node in main.walk():
                if node.has_class("na-warning"):
                    found[node.attrs["data-na-warning"]] = node.text()
        return found

    before = warnings()
    assert set(before) == {na}
    assert before[na].startswith("Proposed Not Applicable. A proposal leaves nothing out")
    record_all(store, course, payload, {other.code: NA})
    after = warnings()
    assert set(after) == {na, other.code}
    assert after[other.code].startswith("Recorded by the reviewer as Not Applicable")
    # A proposed Not Applicable the reviewer rated otherwise is still flagged as proposed.
    record_all(store, course, payload, {na: SP})
    assert warnings()[na].startswith("Proposed Not Applicable")


def screen(loaded, chosen: Mapping[str, Rating]) -> ReviewScreen:
    records = {
        code: SimpleNamespace(
            human_rating=rating.value, reviewer=REVIEWER, note=None, created_at=None
        )
        for code, rating in chosen.items()
    }
    return ReviewScreen(
        course_id="c1", review=loaded, opened=OPENED, records=records, reviewer=REVIEWER
    )


def test_every_criterion_left_out_says_so_and_lights_nothing(loaded) -> None:
    block = screen(loaded, {row.code: NA for row in loaded.projection.rows}).colour_block()
    assert block.colour is None and block.lamps == ()
    assert block.pending is not None and "every criterion as Not Applicable" in block.pending.text


@pytest.mark.parametrize("colour", list(Colour))
def test_the_block_passes_the_register_lint_in_every_colour(loaded, colour) -> None:
    codes = [row.code for row in loaded.projection.rows]
    chosen = dict.fromkeys(codes, SP)
    if colour is Colour.RED:
        chosen.update(dict.fromkeys(codes[:11], MAJ))
    elif colour is Colour.YELLOW:
        chosen[codes[0]] = MAJ
    page = screen(loaded, chosen).index()
    assert page.colour is not None and page.colour.colour == colour.value
    assert page.violations() == []


# -- not in the workbook; the colour words only in the colour block --------------------------------


def _cells(loaded, overrides) -> list[str]:
    model = build_workbook(
        loaded.projection,
        loaded.pack,
        base_url=loaded.base_url,
        created=OPENED,
        report=loaded.report,
        extractions=loaded.extractions,
        course_id=loaded.course_id,
        overrides=overrides,
    )
    workbook = openpyxl.load_workbook(io.BytesIO(to_xlsx(model)))
    return [
        str(cell.value)
        for sheet in workbook.worksheets
        for row in sheet.iter_rows()
        for cell in row
        if cell.value is not None
    ]


def test_the_colour_is_absent_from_the_workbook(loaded) -> None:
    # Every criterion rated, eleven at Major: a red course. The workbook carries the ratings and
    # nothing of the colour: any colour word in it is one it carried with no rating recorded at all
    # (course text, and item 91's how-to for D26, which quotes "the items in red").
    codes = [row.code for row in loaded.projection.rows]
    chosen = dict.fromkeys(codes, SP)
    chosen.update(dict.fromkeys(codes[:11], MAJ))
    assert course_colour(codes, chosen).colour is Colour.RED
    rated = _cells(loaded, chosen)
    baseline = _cells(loaded, None)
    assert rated
    assert not [cell for cell in rated if "Course colour" in cell or "rated criteria" in cell]
    words = sorted(cell for cell in rated if COLOUR_WORD.search(cell))
    assert words == sorted(cell for cell in baseline if COLOUR_WORD.search(cell))


def test_the_colour_words_are_only_in_the_colour_block() -> None:
    bank = load_bank()
    allowed = default_register().colour_allowed_in
    for name, (_, text) in bank.labels.items():
        if COLOUR_WORD.search(text):
            assert f"labels.{name}" in allowed, name
    for name, (_, text) in bank.formats.items():
        if COLOUR_WORD.search(text):
            assert f"formats.{name}" in allowed, name
    for shape, variants in bank.shapes.items():
        assert not any(COLOUR_WORD.search(v) for v in variants), shape


@pytest.mark.parametrize(
    ("section", "name", "planted"),
    [
        ("labels", "review_lede", "Green means the course is ready."),
        ("labels", "review_export_heading", "Export the red rows"),
        ("formats", "review_saved", "Recorded for {code}: {rating}, now yellow."),
    ],
)
def test_the_lint_refuses_a_colour_word_planted_outside_the_block(
    tmp_path, section, name, planted
) -> None:
    import yaml

    payload_ = yaml.safe_load((VOICE_DIR / "phrases.yaml").read_text(encoding="utf-8"))
    payload_[section][name]["text"] = planted
    path = tmp_path / "phrases.yaml"
    path.write_text(yaml.safe_dump(payload_, allow_unicode=True), encoding="utf-8")
    with pytest.raises(PhraseBankError, match=r"colour rule"):
        load_bank(path)


def test_the_lint_reads_colour_words_only_outside_the_entries_it_names() -> None:
    rules = default_register()
    assert rules.lint("Green", "A", where="t", shape="labels.colour_green", sentence=False) == []
    refused = rules.lint("Green", "A", where="t", shape="labels.review_lede", sentence=False)
    assert [v.rule for v in refused] == ["colour"]


# -- the palettes ----------------------------------------------------------------------------------


def _luminance(hex_colour: str) -> float:
    value = hex_colour.lstrip("#")
    channels = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(a: str, b: str) -> float:
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def palettes() -> dict[str, dict[str, str]]:
    """The light palette, and the two dark blocks, read from docs/tokens.css."""
    text = TOKENS.read_text(encoding="utf-8")
    light = text.split("@media (prefers-color-scheme: dark)", 1)[0]
    media = text.split("@media (prefers-color-scheme: dark)", 1)[1].split(":root[data-theme", 1)[0]
    stamped = text.split(':root[data-theme="dark"] {', 1)[1].split("}", 1)[0]
    pattern = re.compile(r"(--[a-z0-9-]+)\s*:\s*(#[0-9A-Fa-f]{6})\s*;")
    base = dict(pattern.findall(light))
    return {
        "light": base,
        "dark (system)": {**base, **dict(pattern.findall(media))},
        "dark (chosen)": {**base, **dict(pattern.findall(stamped))},
    }


def test_the_contrast_probe_tells_good_from_bad() -> None:
    assert contrast("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast("#777777", "#777777") == pytest.approx(1.0)
    assert contrast("#F2C230", "#FFFFFF") < 3  # yellow on white needs its edge
    assert contrast("#8A6400", "#FFFFFF") >= 3


@pytest.mark.parametrize("theme", ["light", "dark (system)", "dark (chosen)"])
@pytest.mark.parametrize("colour", [c.value for c in Colour])
def test_each_lamp_is_legible_in_each_palette(theme, colour) -> None:
    tokens = palettes()[theme]
    fill, ink, edge = (tokens[f"--lamp-{colour}{suffix}"] for suffix in ("", "-ink", "-edge"))
    assert contrast(ink, fill) >= 4.5, f"{theme} {colour}: the word on the lit lamp"
    assert contrast(edge, tokens["--surface"]) >= 3, f"{theme} {colour}: the lamp's edge"
    assert contrast(edge, tokens["--lamp-housing"]) >= 3, f"{theme} {colour}: edge on housing"


def test_the_dark_blocks_agree() -> None:
    sets = palettes()
    lamps = {k: v for k, v in sets["dark (system)"].items() if k.startswith("--lamp")}
    assert lamps and lamps == {
        k: v for k, v in sets["dark (chosen)"].items() if k.startswith("--lamp")
    }
    assert lamps != {k: v for k, v in sets["light"].items() if k.startswith("--lamp")}
