"""Roadmap item 105: the summary check reads the course as written; the prompt names places.

Item 97's check refused three drafts in four on the first real courses. The diagnosis sorted the
refusals: the model wrote the digest's ids into its sentences (a draft fault, fixed in the prompt:
the digest now names every place by its title and keeps the ids apart), and the check misread
punctuation, numbers in names and quotes (fixed here, in the check). Every text below is synthetic.

Each check test fails on origin/main before the fix; the prompt tests import what the fix adds.
Nothing here admits what the check refuses on purpose: an id written in a sentence, a figure the
evidence does not state (a *CLO 7* the evidence does not hold), an ellipsis, a quote the evidence
does not hold.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from sightline.detect.base import Tier
from sightline.report import parse_review
from sightline.summary import (
    DraftSentence,
    EvidenceDigest,
    Refusal,
    Source,
    build_digest,
    check_draft,
)
from sightline.summary.digest import PLACE, QUOTE_SHOWN

REPO = Path(__file__).resolve().parents[1]
SAMPLE = REPO / "examples" / "sample-report" / "review.json"

#: A course passage, invented, holding a name with a number and the course's own *must*.
OUTCOMES = (
    "Students meet CLO 4 in the final paper. You must post by Friday each week. Read the course "
    "content first."
)
#: A passage longer than the digest shows, so it is cut at a word with the mark.
LONG = " ".join(f"Week {n} covers reading set {n} and its discussion prompt." for n in range(1, 12))


def digest(
    *,
    code: str = "ENIN 7",
    figures: tuple[int, ...] = (3, 9),
    titles: tuple[str, ...] = ("Unit Outcomes", "Mini Analysis 1: Instructions"),
    quotes: tuple[str, ...] = (OUTCOMES, LONG),
) -> EvidenceDigest:
    """A synthetic digest. Its figures are the counts it states, padded with the first."""
    padded = (*figures, *(figures[0],) * 4)[:4]
    return EvidenceDigest(
        code=code,
        criterion="Synthetic criterion text for the check.",
        tier=Tier.B,
        checks=(),
        groups=(),
        groups_total=padded[0],
        quotes_total=padded[1],
        places_total=padded[2],
        items_total=padded[3],
        examined=None,
        passages=None,
        located=(),
        sources=tuple(
            Source(id=f"P{index}", kind=PLACE, title=title)
            for index, title in enumerate(titles, start=1)
        ),
        quotes=quotes,
    )


def check(*texts: str, evidence: EvidenceDigest | None = None):
    """The check's notes for a draft of ``texts``, each sentence citing P1."""
    held = evidence or digest()
    sentences = tuple(DraftSentence(text=text, sources=("P1",)) for text in texts)
    return check_draft(sentences, held, rating_words=("Major Revision", "Sufficiently Present"))


GOOD = "Unit Outcomes holds 3 quotes in 9 places."


def reasons(notes) -> list[Refusal]:
    return [note.reason for note in notes]


def test_the_synthetic_digest_passes_a_plain_draft_and_states_its_figures() -> None:
    assert digest().numbers() == frozenset({0, 3, 9})
    assert check(GOOD, "Unit Outcomes is one of the places.") == ()


# -- figures ----------------------------------------------------------------------------------


def test_a_figure_is_read_without_the_comma_that_follows_it() -> None:
    """``3,9`` is two figures the evidence states, not 39; and a figure the evidence does not
    state is recorded as written, without the comma after it."""
    assert check(GOOD, "Unit Outcomes holds 3,9 of them.") == ()
    notes = check(GOOD, "Unit Outcomes holds 5, then more.")
    assert reasons(notes) == [Refusal.NUMBER]
    assert notes[0].value == "5"
    # A thousands comma still makes one figure.
    many = digest(figures=(1200, 9))
    assert (
        check(
            "Unit Outcomes holds 1,200 quotes in 9 places.",
            GOOD.replace("3", "1,200"),
            evidence=many,
        )
        == ()
    )


def test_a_criterion_code_of_digits_does_not_mask_the_digits_of_a_figure() -> None:
    """The RSI pack's codes are bare numbers. Code ``1`` matched anywhere took the 1 out of 186 and
    the check refused ``86``: the draft whose figures read 186, 0 and 72."""
    rsi = digest(code="1", figures=(186, 0, 72))
    assert (
        check(
            "Unit Outcomes holds 186 quotes, 0 located items and 72 places.",
            "Unit Outcomes is one of them.",
            evidence=rsi,
        )
        == ()
    )
    # The code is still the instrument's words after "criterion"; a bare 1 is a figure.
    assert (
        check(
            "Criterion 1 reads Unit Outcomes in 72 places.", "Unit Outcomes is one.", evidence=rsi
        )
        == ()
    )
    notes = check("Unit Outcomes holds 1 passage.", "Unit Outcomes is one.", evidence=rsi)
    assert reasons(notes) == [Refusal.NUMBER] and notes[0].value == "1"


def test_a_title_is_course_words_only_as_whole_words() -> None:
    """A title "Week 1" does not mask the start of "Week 12": 12 is read as the figure it is."""
    weeks = digest(titles=("Week 1",), figures=(3, 2))
    notes = check("Week 12 holds 3 quotes.", "Week 1 holds 2 places.", evidence=weeks)
    assert reasons(notes) == [Refusal.NUMBER] and notes[0].value == "12"


# -- numbers in names --------------------------------------------------------------------------


def test_a_number_in_a_name_the_evidence_holds_verbatim_is_not_a_figure() -> None:
    assert check(GOOD, "Unit Outcomes names CLO 4 in a passage.") == ()
    assert check(GOOD, "Unit Outcomes names CLO 4, CLO 4 and the final paper.") == ()
    # A name that is part of a place's title, not all of it.
    assert check(GOOD, "Mini Analysis 1 is described in Unit Outcomes.") == ()


def test_a_number_in_a_name_the_evidence_does_not_hold_is_still_refused() -> None:
    notes = check(GOOD, "Unit Outcomes names CLO 7 in a passage.")
    assert reasons(notes) == [Refusal.NUMBER] and notes[0].value == "7"
    notes = check(GOOD, "Unit Outcomes names CLO 4, CLO 5 and CLO 7.")
    assert [note.value for note in notes] == ["5", "7"]
    # Not a name: a count after a lower-case word, though "4" stands in the evidence's "CLO 4".
    notes = check(GOOD, "Unit Outcomes holds 4 passages.")
    assert reasons(notes) == [Refusal.NUMBER] and notes[0].value == "4"
    # Not a name: the sentence's first word is capitalised because it starts the sentence.
    held = digest(quotes=("Submit it in 2 weeks.",))
    notes = check("In 2 places Unit Outcomes holds 3 quotes.", GOOD, evidence=held)
    assert reasons(notes) == [Refusal.NUMBER] and notes[0].value == "2"


# -- quotes ------------------------------------------------------------------------------------


def test_a_quote_is_matched_without_the_punctuation_inside_its_closing_mark() -> None:
    assert check(GOOD, 'Unit Outcomes states "Read the course content,"') == ()
    assert check(GOOD, 'Unit Outcomes states "Students meet CLO 4 in the final paper,"') == ()
    # Still refused: words the course does not hold, and an ellipsis however it ends.
    notes = check(GOOD, 'Unit Outcomes states "Read the course outline,"')
    assert reasons(notes) == [Refusal.QUOTE]
    notes = check(GOOD, 'Unit Outcomes states "Read the course content..."')
    assert reasons(notes) == [Refusal.QUOTE]
    notes = check(GOOD, 'Unit Outcomes states "Students meet … final paper."')
    assert reasons(notes) == [Refusal.QUOTE]


def test_the_course_words_of_a_matched_quote_are_not_read_by_the_register_lint() -> None:
    """Most ``register`` notes followed a failed quote: the course's own *must* was read as the
    model's. Matched, the quote is masked; the model's own *must* is still refused."""
    assert check(GOOD, 'Unit Outcomes states "You must post by Friday,"') == ()
    notes = check(GOOD, "Unit Outcomes says students must post by Friday.")
    assert reasons(notes) == [Refusal.REGISTER]


def test_a_quote_that_stops_at_the_cut_mark_is_matched_against_the_words_shown() -> None:
    text = " ".join(LONG.split())
    assert len(text) > QUOTE_SHOWN
    shown = text[:QUOTE_SHOWN].rsplit(" ", 1)[0]
    tail = shown[-60:].split(" ", 1)[1]
    assert check(GOOD, f'Unit Outcomes states "{tail} [cut]"') == ()
    assert check(GOOD, f'Unit Outcomes states "{shown} [cut]."') == ()
    # The mark after words that do not end the shown text is refused: they are not where it cut.
    early = shown[:60].rsplit(" ", 1)[0]
    notes = check(GOOD, f'Unit Outcomes states "{early} [cut]"')
    assert reasons(notes)[0] is Refusal.QUOTE  # and its unmasked figures after it
    # A quote that was never cut has no mark to stop at.
    notes = check(GOOD, 'Unit Outcomes states "Students meet CLO 4 [cut]"')
    assert reasons(notes) == [Refusal.QUOTE]


# -- ids ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "In P2, passages state the outcomes.",
        "Passages sit in several places, including P1, P2, P3 and P4.",
        "The check C1 recorded 3 observations.",
    ],
)
def test_an_id_written_in_a_sentence_is_still_refused(text: str) -> None:
    evidence = digest(titles=("Unit Outcomes", "Schedule", "Syllabus", "Week 1"))
    notes = check(GOOD, text, evidence=evidence)
    assert Refusal.ID_IN_TEXT in reasons(notes)


# -- the prompt --------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def sample_digest() -> EvidenceDigest:
    loaded = parse_review(SAMPLE.read_text(encoding="utf-8"))
    row = loaded.projection.row("GSOV 4")
    assert row is not None
    return build_digest(row, report=loaded.report, extraction=loaded.extractions.get("GSOV 4"))


def test_the_digest_names_each_place_by_its_title_and_keeps_its_id_apart(sample_digest) -> None:
    from sightline.summary.digest import place_line

    prompt = sample_digest.prompt()
    places = [source for source in sample_digest.sources if source.kind == PLACE]
    assert len(places) >= 3 and sample_digest.checks
    for source in places:
        assert place_line(source) in prompt
        assert place_line(source).startswith(f"- {source.title} (")
        assert place_line(source).endswith(f"; id {source.id}")
    # Each check's top items are named by title, and every group's places too.
    line = next(text for text in prompt.splitlines() if text.startswith("- Modules with no"))
    for place_id in sample_digest.checks[0].top:
        source = sample_digest.source(place_id)
        assert source is not None and f"{source.title} (" in line
    # Outside the list of places, an id stands only under the "sources" label.
    for text in prompt.splitlines():
        if text.endswith(tuple(f"; id {source.id}" for source in places)):
            continue
        bare = re.sub(r"\[sources: [PC]\d+(?:, [PC]\d+)*\]$", "", text)
        assert not re.search(r"(?<!\w)[PC]\d+(?!\w)", bare), text


def test_the_prompt_states_the_id_rule_beside_the_example_and_after_the_evidence(
    sample_digest,
) -> None:
    from sightline.summary.draft import SYSTEM_PROMPT, user_turn

    example = SYSTEM_PROMPT.split("Answer with JSON only", 1)[1]
    assert 'never in "text"' in example
    assert '"text": "The Course Schedule page' in example and '"sources": ["P1"]' in example
    turn = user_turn(sample_digest)
    assert turn.startswith(sample_digest.prompt())
    after = turn[len(sample_digest.prompt()) :]
    first = next(source for source in sample_digest.sources if source.kind == PLACE)
    assert f"for example {first.title}" in after and f"never by its id ({first.id})" in after
    assert 'go only in "sources"' in after
    # The rule comes after every line of evidence, the list of places included.
    assert turn.rindex(f"; id {first.id}") < turn.rindex("never by its id")
