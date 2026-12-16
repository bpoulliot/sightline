"""Item 78: which sections the PDF prints in full is the pack's to say, by a ``full`` flag.

The reference pack sets it on ACD and ENIN (so its PDF does not move: ``test_sample_report.py``
holds the committed sample byte for byte); the RSI pack on its sections ``4`` and ``5``. A pack
that sets it nowhere — uploaded, or written before the key — loads and prints every criterion as
one compact line. A ``full`` that is not a boolean is refused at load, naming its path.

The course is the synthetic sample with the suite's scripted stand-in extractions
(``tests/voice_fixtures.py``); nothing here calls a model or Canvas.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from pdf_reader import read_pdf
from sightline.batch import CourseWork
from sightline.batch.pipeline import BundleSource, ReviewPipeline
from sightline.extract.groups import group_passages
from sightline.report import build_report, load_review, to_pdf
from sightline.report.model import PDF_PASSAGE_GROUPS
from sightline.rubric import shipped_packs
from sightline.rubric.mapping import MappingError
from sightline.rubric.mapping import loads as load_mapping_text
from sightline.rubric.pack import RubricPackError, loads
from sightline.rubric.shipped import packs_dir
from voice_fixtures import sample_document, sample_projection, stand_in_extractions

REFERENCE = "uccs-oscqr-3-1-3"
RSI = "uccs-oscqr-rsi"
OPENED = datetime(2026, 9, 1, 12, 30, tzinfo=UTC)
REPO = Path(__file__).resolve().parents[1]

#: The stand-in's answers for RSI rows, by code: sentences the synthetic sample course carries
#: verbatim (the same ones ``voice_fixtures.STAND_IN`` uses for 3.1.3). RSI 14 and 15 are in
#: section 5, so they print in full; RSI 14's six distinct quotes are one more than
#: ``PDF_PASSAGE_GROUPS``, so its pointer line prints. RSI 2 is in section 1, so it stays compact.
RSI_STAND_IN: Mapping[str, tuple[str, ...]] = {
    "14": (
        "I will respond to messages as soon as I can.",
        "Grades are posted in the Canvas gradebook.",
        "Late work is accepted at the instructor's discretion.",
        "Reply to at least two classmates.",
        "Submit your lab report as a PDF.",
        "Reply to one classmate who took the other position.",
    ),
    "15": ("Reply to at least two classmates.",),
    "2": ("Submit your lab report as a PDF.",),
}


def _payload(pack_id: str, codes: Mapping[str, tuple[str, ...]]) -> dict[str, Any]:
    """The sample course's review file through ``pack_id``, as the batch runner saves it."""
    document = sample_document(REPO)
    projection, report = sample_projection(document, pack_id)
    extractions = asyncio.run(stand_in_extractions(projection, document, codes))
    work = CourseWork(
        reference="examples/sample-course",
        course_id="run-store-course",
        ordinal=0,
        document=document,
        detection=report,
        projection=projection,
        rows=tuple(extractions.values()),
    )
    pipeline = ReviewPipeline(source=BundleSource(), pack=shipped_packs()[pack_id])
    return json.loads(json.dumps(pipeline.review(work), sort_keys=True, default=str))


@pytest.fixture(scope="module")
def rsi_payload() -> Mapping[str, Any]:
    return _payload(RSI, RSI_STAND_IN)


@pytest.fixture(scope="module")
def rsi_loaded(rsi_payload):
    return load_review(rsi_payload)


@pytest.fixture(scope="module")
def rsi_model(rsi_loaded):
    return build_report(rsi_loaded, created=OPENED)


# -- the shipped packs say which sections print in full ------------------------------------------


def test_the_shipped_packs_flag_the_decided_sections_and_no_others() -> None:
    packs = shipped_packs()
    flagged = {
        pack_id: [section.code for section in packs[pack_id].sections if section.full]
        for pack_id in (REFERENCE, RSI)
    }
    assert flagged == {REFERENCE: ["ACD", "ENIN"], RSI: ["4", "5"]}
    titles = {section.code: section.title for section in packs[RSI].sections}
    assert [titles["4"], titles["5"]] == ["Accessible Course Design", "Engagement and Interaction"]


def test_through_the_rsi_pack_sections_4_and_5_print_in_full_and_the_rest_compact(
    rsi_model, rsi_loaded
) -> None:
    assert [section.code for section in rsi_model.full] == ["4", "5"]
    rows = {row.code: row for row in rsi_loaded.projection.rows}
    full = {detail.code for section in rsi_model.full for detail in section.details}
    compact = {line.code for section in rsi_model.compact for line in section.lines}
    assert full == {code for code, row in rows.items() if row.section in {"4", "5"}}
    assert full, "sections 4 and 5 hold no row of the sample review"
    assert compact == set(rows) - full
    assert [section.code for section in rsi_model.compact] == ["1", "2", "3", "6"]


def test_an_rsi_criterion_in_full_prints_its_quotes_as_item_73_built_them(
    rsi_model, rsi_loaded
) -> None:
    """A count line, at most PDF_PASSAGE_GROUPS groups, and the pointer only when there are more."""
    grouped: dict[str, bool] = {}
    for section in rsi_model.full:
        for detail in section.details:
            passages = [b.passages for b in detail.blocks if b.passages is not None]
            extraction = rsi_loaded.extractions.get(detail.code)
            evidence = extraction.result.evidence if extraction is not None else ()
            if not evidence:
                assert passages == []
                continue
            (only,) = passages
            assert only.count.text
            assert only.total == len(group_passages(evidence))
            assert len(only.groups) == min(only.total, PDF_PASSAGE_GROUPS)
            assert (only.more is None) == (only.total <= PDF_PASSAGE_GROUPS)
            grouped[detail.code] = only.more is not None
    # Both shapes are exercised: a criterion with more groups than print, and one with fewer.
    assert grouped == {"14": True, "15": False}, grouped


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_the_rsi_pdf_prints_section_5_quotes(rsi_model) -> None:
    text = _flat("\n".join(page.text for page in read_pdf(to_pdf(rsi_model))))
    for section in rsi_model.full:
        assert _flat(section.title.text) in text
    # RSI 14 is in section 5, so its quotes print; RSI 2 is in section 1 and prints one line.
    assert "I will respond to messages as soon as I can." in text
    assert "2" in {line.code for s in rsi_model.compact for line in s.lines}


# -- a pack without the key ----------------------------------------------------------------------


def _without_full(text: str) -> str:
    lines = text.splitlines(keepends=True)
    kept = [line for line in lines if line.strip() != "full: true"]
    assert len(lines) - len(kept) == 2, "the RSI pack no longer carries exactly two full flags"
    return "".join(kept)


def test_a_pack_without_the_key_loads_and_prints_nothing_in_full(rsi_payload, tmp_path) -> None:
    """An uploaded pack, or one written before item 78, has no ``full`` anywhere."""
    source = (packs_dir() / f"{RSI}.yaml").read_text(encoding="utf-8")
    stripped = _without_full(source)
    assert "full" not in loads(stripped).to_yaml()
    pack = loads(stripped, origin="no-full.yaml")
    assert not any(section.full for section in pack.sections)

    older = tmp_path / "packs"
    older.mkdir()
    (older / f"{RSI}.yaml").write_text(stripped, encoding="utf-8")
    loaded = load_review(rsi_payload, packs_dir=older)
    model = build_report(loaded, created=OPENED)
    assert model.full == ()
    assert {line.code for s in model.compact for line in s.lines} == {
        row.code for row in loaded.projection.rows
    }


# -- a full flag that is not a boolean is refused ------------------------------------------------


@pytest.mark.parametrize("value", ['"yes"', "1", "null", '"true"', "[true]"])
def test_a_non_boolean_full_is_refused_at_load_naming_its_path(value: str) -> None:
    source = (packs_dir() / f"{RSI}.yaml").read_text(encoding="utf-8")
    flagged = source.replace("  full: true\n", f"  full: {value}\n", 1)
    assert flagged != source
    with pytest.raises(RubricPackError) as raised:
        loads(flagged, origin="bad-full.yaml")
    assert raised.value.path == "$.sections[3].full"


def test_a_boolean_full_loads_either_way() -> None:
    source = (packs_dir() / f"{RSI}.yaml").read_text(encoding="utf-8")
    off = source.replace("  full: true\n", "  full: false\n", 1)
    assert [s.code for s in loads(off).sections if s.full] == ["5"]
    assert [s.code for s in loads(source).sections if s.full] == ["4", "5"]


def test_a_mapping_refuses_a_non_boolean_full_and_carries_a_boolean_one() -> None:
    base = "pack: tiny\ncriteria: {}\n"
    mapping = load_mapping_text(base + "sections:\n  A:\n    full: true\n", origin="m.yaml")
    assert mapping.sections["A"].full is True
    with pytest.raises(MappingError, match="full must be true or false"):
        load_mapping_text(base + "sections:\n  A:\n    full: 'yes'\n", origin="m.yaml")
