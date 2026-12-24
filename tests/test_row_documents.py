"""The row passes read PDF and Word files, and a keyword filter chooses which (roadmap item 95).

Decided 2026-12-17 (operator): the text of Word and PDF files, from the extraction item 26 wires
and item 94 reads (no model call to read them), becomes a passage source for routed rows. Each
routed row's pack map names keyword terms; a file reaches the row only if its name or text matches
one, and a file that matches none is recorded as *not asked: no term matched*, never as nothing
found. ``filter: false`` sends a row every file.

Every course and every file here is synthetic, built in this file.
"""

from __future__ import annotations

import copy
import dataclasses
import json
import zlib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

import detector_fixtures as fx
import ollama_recordings as recordings
from form_clients import FormClient as TestClient
from sightline.acquire.bundle import load_bundle
from sightline.app import create_app
from sightline.batch.pipeline import estimated_calls
from sightline.detect import run_detectors
from sightline.detect.base import ResultState, Tier
from sightline.detect.objectives import ObjectivesStated
from sightline.detect.sources import FileSource, MappingFileSource
from sightline.detect.structure import ModuleOverview, SyllabusPresence
from sightline.extract.base import Corpus, ExtractorResult, NotAsked
from sightline.extract.runner import RowExtraction, RowExtractor, answer_requests
from sightline.extract.terms import NO_TERM_MATCHED, matched_terms, matches
from sightline.llm.client import OllamaClient
from sightline.model import CourseDocument
from sightline.promptset.core import routed_requests
from sightline.rubric.mapping import MappingError
from sightline.rubric.mapping import load as load_mapping
from sightline.rubric.pack import DocumentTerms
from sightline.rubric.project import project, settle
from sightline.rubric.routing import ExtractionRequest, manifest, questions_of
from sightline.rubric.shipped import shipped_pack
from sightline.rubric.states import Coverage, Rating
from sightline.voice import default_register, render_row
from test_answer_store import MODEL, CountingHost
from test_review_screen import category, finished_course
from test_review_screen import payload as payload  # noqa: F401  (the module-scoped fixture)

#: The checks these tests run: D48 and two structure checks. Not the whole registry, so no test
#: here is a registry sweep, which the integrity guard (item 21) credits to no detector. Which rows
#: route depends on the packs and the build's detectors, never on which of them ran.
CHECKS = (ObjectivesStated(), SyllabusPresence(), ModuleOverview())

RSI = "uccs-oscqr-rsi"
REFERENCE = "uccs-oscqr-3-1-3"
REPO = Path(__file__).resolve().parents[1]

#: The rows whose evidence the RSI pack expects in a syllabus: the course objectives (1), the
#: technology and support information (3), getting to know the instructor (12) and the instructor's
#: interaction expectations (14). Item 100's drafted scopes name the syllabus for the same four.
RSI_SYLLABUS_ROWS = {"1", "3", "12", "14"}
#: The 3.1.3 rows that name the syllabus in their own text, and the four above's equivalents.
REFERENCE_SYLLABUS_ROWS = {
    "COAL 1",
    "GSOV 1",
    "ENIN 1",
    "ENIN 4",
    "GSOV 7",
    "GSOV 8",
    "GSOV 9",
    "GSOV 10",
}

#: A Word syllabus whose text matches no row's terms: only its name says it is the syllabus.
QUIET_SYLLABUS = (("Readings", "heading"), ("Chapter one, pages 1 to 20.", None))


def _requests(
    pack_id: str,
    document: CourseDocument,
    *,
    files: FileSource | None = None,
    terms: bool = True,
    every_check: bool = False,
) -> dict[str, ExtractionRequest]:
    """The requests the batch's projection stage builds; ``terms=False`` as before item 95.

    ``every_check`` runs the whole registry, as the batch does: only a test that takes a fixture
    may (see :data:`CHECKS`).
    """
    pack = shipped_pack(pack_id)
    report = run_detectors(document, files=files, only=None if every_check else CHECKS)
    rows = project(pack, report).rows
    plan = manifest(
        rows,
        questions=questions_of(pack),
        guidance=pack.sent_guidance(),
        documents=pack.document_terms() if terms else None,
    )
    return {request.criterion: request for request in plan.requests}


def _reads(document: CourseDocument, request: ExtractionRequest, files: FileSource) -> set[str]:
    corpus = Corpus(document, RowExtractor(request), files=files)
    return {passage.artifact.title for passage in corpus.passages()}


def syllabus_course() -> tuple[CourseDocument, MappingFileSource]:
    """A course whose syllabus is a Word file, beside a reading no row's terms match."""
    document = fx.course(
        [fx.page("week-1", "<h2>Week 1</h2><p>Read chapter one.</p>")],
        syllabus=fx.syllabus("<p>The syllabus is attached as a Word file.</p>"),
        files=[
            fx.course_file("5101", "ENGL 1000 Syllabus Spring.docx"),
            fx.course_file("5102", "Chapter 1 Rhetoric.pdf"),
        ],
    )
    files = MappingFileSource(
        {
            "ENGL 1000 Syllabus Spring.docx": fx.docx_paragraphs(QUIET_SYLLABUS),
            "Chapter 1 Rhetoric.pdf": _text_pdf(["Rhetoric is the art of persuasion."]),
        }
    )
    return document, files


def _text_pdf(lines: Sequence[str]) -> bytes:
    """A one-page PDF whose content stream shows ``lines`` in a simple font."""
    shown = b" ".join(
        b"BT /F1 12 Tf 72 %d Td (%s) Tj ET" % (700 - 14 * n, line.encode("latin-1"))
        for n, line in enumerate(lines)
    )
    return _pdf(shown, b"<< /Type /Font /Subtype /TrueType /BaseFont /Arial >>")


def _pdf(content: bytes, *fonts: bytes) -> bytes:
    """A one-page PDF, as ``test_objectives_stated`` builds one: content stream, then fonts."""
    stream = zlib.compress(content)
    names = " ".join(f"/F{n} {4 + n} 0 R" for n in range(1, len(fonts) + 1))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 /Resources << /Font << "
        + names.encode()
        + b" >> >> >>",
        b"<< /Type /Page /Parent 2 0 R /Contents 4 0 R >>",
        b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(stream) + stream + b"\nendstream",
        *fonts,
    ]
    body = b"".join(
        b"%d 0 obj\n" % (n + 1) + entry + b"\nendobj\n" for n, entry in enumerate(objects)
    )
    return b"%PDF-1.4\n" + body + b"trailer << /Root 1 0 R >>\n%%EOF"


# -- the matching rule ----------------------------------------------------------------------------


def test_a_term_matches_whole_words_with_a_plural_and_a_star_matches_longer_words() -> None:
    assert matches(["objective"], "Course Objectives")
    assert matches(["objective"], "objective")
    assert not matches(["objective"], "objectively speaking")
    assert matches(["clo"], "CLO #3: Evaluate")
    assert not matches(["clo"], "close the door")
    assert matches(["assess*"], "Assessments")
    assert not matches(["assess*"], "reassessment")
    assert matches(["class"], "small classes")


def test_a_phrase_matches_its_words_in_order_and_a_file_name_reads_as_words() -> None:
    assert matches(["learning outcome"], "Learning-Outcomes and more")
    assert not matches(["learning outcome"], "outcome learning")
    assert matches(["syllabus"], "ENGL_1000-Syllabus_Spring.docx")
    assert matches(["q a"], "Course Q&A forum")
    assert matches(["office hours"], "Office hours: Tuesday")
    assert matched_terms(["syllabus", "grading", "late"], "Syllabus", "Late work") == (
        "syllabus",
        "late",
    )
    assert not matches([], "anything at all")


# -- the pack and its map -------------------------------------------------------------------------


#: The rows the pilot measurement switched to ``filter: false``: their terms lost quotes on the
#: pilot courses' files (``measurements/95-documents/pilot.json``), and the 3.1.3 rows of the same
#: text follow them.
UNFILTERED = {
    f"{RSI}:2",
    f"{RSI}:13",
    f"{RSI}:15",
    f"{RSI}:18",
    f"{REFERENCE}:COAL 5",
    f"{REFERENCE}:ENIN 3",
    f"{REFERENCE}:ENIN 7",
    f"{REFERENCE}:ASFE 4",
}


def test_every_routed_row_of_the_shipped_packs_carries_document_terms() -> None:
    """A row that starts routing without terms would read no file at all: the suite says so."""
    unfiltered = set()
    for key, request in routed_requests().items():
        assert request.documents, f"{key} reads no Word or PDF file"
        if not request.terms:
            unfiltered.add(key)
    assert unfiltered == UNFILTERED
    # Each switched-off row keeps its drafted terms in the pack, for a later revision.
    for key in UNFILTERED:
        pack_id, code = key.split(":")
        documents = shipped_pack(pack_id).criterion(code).documents
        assert documents is not None and not documents.filter and documents.terms


def test_the_terms_stay_out_of_the_prompt_and_out_of_the_bindings_fingerprint() -> None:
    from sightline.rubric.proposals import fingerprint

    request = routed_requests()[f"{RSI}:1"]
    plain = dataclasses.replace(request, documents=False, terms=())
    assert RowExtractor(request).ask == RowExtractor(plain).ask
    pack = shipped_pack(RSI)
    stripped = dataclasses.replace(
        pack,
        criteria=tuple(dataclasses.replace(c, documents=None) for c in pack.criteria),
    )
    assert fingerprint(pack) == fingerprint(stripped)


def test_a_map_refuses_a_filter_without_terms_a_repeated_term_and_an_unknown_key(
    tmp_path: Path,
) -> None:
    source = (REPO / "rubrics" / "maps" / "uccs-oscqr-rsi.yaml").read_text(encoding="utf-8")
    good = source.replace(
        "    documents:\n      terms: [syllabus, objective,",
        "    documents:\n      filter: false\n      terms: [syllabus, objective,",
        1,
    )
    assert good != source
    path = tmp_path / "map.yaml"
    path.write_text(good, encoding="utf-8")
    assert load_mapping(path).criteria["1"].documents == DocumentTerms(
        terms=load_mapping(path).criteria["1"].documents.terms, filter=False
    )
    for broken in (
        source.replace("terms: [objective, outcome, CLO, SLO,", "filter: true\n      x: [", 1),
        source.replace("terms: [objective, outcome,", "terms: [objective, objective,", 1),
        source.replace("terms: [objective, outcome,", "filter: maybe\n      terms: [outcome,", 1),
    ):
        assert broken != source
        path.write_text(broken, encoding="utf-8")
        with pytest.raises(MappingError):
            load_mapping(path)
    with pytest.raises(ValueError):
        DocumentTerms(terms=())
    assert DocumentTerms(terms=(), filter=False).sent == ()


# -- which files reach which rows ------------------------------------------------------------------


def test_a_docx_syllabus_reaches_the_rows_that_read_the_syllabus() -> None:
    document, files = syllabus_course()
    for pack_id, expected in ((RSI, RSI_SYLLABUS_ROWS), (REFERENCE, REFERENCE_SYLLABUS_ROWS)):
        requests = _requests(pack_id, document, files=files)
        reached = {
            code
            for code, request in requests.items()
            if "ENGL 1000 Syllabus Spring.docx" in _reads(document, request, files)
        }
        # By its name alone: its text matches none of these rows' terms.
        assert expected <= reached, sorted(expected - reached)
        assert reached == {
            code
            for code, r in requests.items()
            if "syllabus" in r.terms or (r.documents and not r.terms)
        }
        # Without terms, as before item 95, only the locating rows read it (items 94 and 104).
        before = _requests(pack_id, document, files=files, terms=False)
        assert {
            code
            for code, request in before.items()
            if "ENGL 1000 Syllabus Spring.docx" in _reads(document, request, files)
        } == ({"1"} if pack_id == RSI else {"COAL 1", "COAL 2", "GSOV 9"})


def test_a_file_whose_text_matches_a_term_reaches_the_row_whatever_its_name() -> None:
    document, _ = syllabus_course()
    files = MappingFileSource(
        {
            "ENGL 1000 Syllabus Spring.docx": fx.docx_paragraphs(QUIET_SYLLABUS),
            "Chapter 1 Rhetoric.pdf": _text_pdf(["Meet the instructor in office hours."]),
        }
    )
    requests = _requests(RSI, document, files=files)
    assert "Chapter 1 Rhetoric.pdf" in _reads(document, requests["12"], files)
    assert "Chapter 1 Rhetoric.pdf" not in _reads(document, requests["1"], files)


def test_filter_false_sends_every_file() -> None:
    document, files = syllabus_course()
    request = _requests(RSI, document, files=files)["4"]
    assert "Chapter 1 Rhetoric.pdf" not in _reads(document, request, files)
    every = dataclasses.replace(request, terms=())
    assert every.documents
    assert {"ENGL 1000 Syllabus Spring.docx", "Chapter 1 Rhetoric.pdf"} <= _reads(
        document, every, files
    )
    # And through the pack: a row whose filter is off sends no terms.
    pack = shipped_pack(RSI)
    off = dataclasses.replace(
        pack,
        criteria=tuple(
            dataclasses.replace(c, documents=DocumentTerms(filter=False)) if c.code == "4" else c
            for c in pack.criteria
        ),
    )
    rows = project(off, run_detectors(document, files=files, only=CHECKS)).rows
    plan = manifest(rows, documents=off.document_terms())
    (row_4,) = [r for r in plan.requests if r.criterion == "4"]
    assert row_4.documents and row_4.terms == ()
    assert "Chapter 1 Rhetoric.pdf" in _reads(document, row_4, files)
    # And as shipped: the rows the pilot measurement switched off read every file.
    assert "Chapter 1 Rhetoric.pdf" in _reads(
        document, _requests(RSI, document, files=files)["2"], files
    )


def test_a_file_that_could_not_be_read_is_named_unreadable_whatever_its_name() -> None:
    document, _ = syllabus_course()
    request = _requests(RSI, document)["2"]
    corpus = Corpus(document, RowExtractor(request), files=MappingFileSource({}))
    assert not [p for p in corpus.passages() if p.artifact.kind.value == "file"]
    assert {item.filename for item, _ in corpus.unreadable} == {
        "ENGL 1000 Syllabus Spring.docx",
        "Chapter 1 Rhetoric.pdf",
    }
    assert corpus.not_asked == []


# -- a file not asked, recorded and shown ----------------------------------------------------------


async def _answered(request: ExtractionRequest, document: CourseDocument, files: FileSource):
    def reply(prompt: str) -> dict[str, object]:
        return recordings.chat_response(MODEL, json.dumps({"findings": []}))

    host = CountingHost(digest=None, reply=reply)
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        (answered,) = await answer_requests([request], document, client, MODEL, files=files)
    return answered, host


async def test_a_file_matching_no_term_is_not_asked_and_is_listed() -> None:
    document, files = syllabus_course()
    request = _requests(RSI, document, files=files)["1"]
    answered, host = await _answered(request, document, files)
    result = answered.result
    assert [item.location.title for item in result.not_asked] == ["Chapter 1 Rhetoric.pdf"]
    assert result.not_asked[0].reason == NO_TERM_MATCHED == "no term matched"
    assert result.not_asked[0].location.artifact_id == document.files[1].id
    # Never asked about, never counted among the passages searched, never a failure.
    prompts = [
        json.loads(call.content)["messages"][1]["content"]
        for call in host.calls
        if call.url.path == "/api/chat"
    ]
    assert not any("Chapter 1 Rhetoric.pdf" in prompt for prompt in prompts)
    assert any("ENGL 1000 Syllabus Spring.docx" in prompt for prompt in prompts)
    assert not result.failures
    assert "1 file(s) not asked: no term matched" in result.statement()
    # The record round-trips, and a result with none serializes as before.
    restored = ExtractorResult.from_dict(json.loads(json.dumps(result.to_dict())))
    assert restored.not_asked == result.not_asked
    assert "not_asked" not in dataclasses.replace(result, not_asked=()).to_dict()


async def test_the_row_names_each_file_not_asked_and_says_nothing_of_its_content() -> None:
    document, files = syllabus_course()
    pack = shipped_pack(RSI)
    report = run_detectors(document, files=files, only=CHECKS)
    rows = {row.code: row for row in project(pack, report).rows}
    request = _requests(RSI, document, files=files)["14"]
    answered, _ = await _answered(request, document, files)
    rendered = render_row(rows["14"], extraction=answered)
    lines = [s for s in rendered.sentences if s.shape == "B.files_not_asked"]
    assert len(lines) == 1
    assert "no term matched" in lines[0].text
    assert "Chapter 1 Rhetoric.pdf" in lines[0].text
    assert "found" not in lines[0].text
    register = default_register()
    for sentence in rendered.sentences:
        assert sentence.lint(register) == [], sentence.text


def test_every_variant_of_the_not_asked_sentence_says_no_term_matched() -> None:
    from sightline.voice.bank import default_bank

    variants = default_bank().shapes["B.files_not_asked"]
    assert len(variants) >= 2
    for variant in variants:
        assert "no term matched" in variant
        assert "not asked" in variant.lower() or "did not read" in variant


def _with_not_asked(review: Mapping[str, Any], code: str, title: str) -> dict[str, Any]:
    changed = copy.deepcopy(dict(review))
    for row in changed["extraction"]["rows"]:
        if row["criterion"] == code:
            location = {
                "artifact_id": "file:99001",
                "artifact_kind": "file",
                "title": title,
                "canvas_path": "/courses/4410/files/99001",
                "link_exact": True,
            }
            row["result"]["not_asked"] = [{"location": location, "reason": NO_TERM_MATCHED}]
            return changed
    raise AssertionError(f"{code} has no extraction in the sample review")


def test_the_review_screen_lists_a_file_not_asked(paths, settings, payload) -> None:  # noqa: F811
    review = _with_not_asked(payload, "GSOV 7", "Week 9 handout.pdf")
    course = finished_course(paths, review)
    with TestClient(create_app(settings)) as client:
        html = category(client, course, "GSOV")
    assert "Week 9 handout.pdf" in html
    assert "no term matched" in html


# -- the locating rows ----------------------------------------------------------------------------


def test_settle_says_the_row_pass_did_not_read_a_file_its_terms_held_back() -> None:
    document, files = syllabus_course()
    pack = shipped_pack(RSI)
    report = run_detectors(document, files=files, only=CHECKS)
    projection = project(pack, report)
    (row,) = [r for r in projection.rows if r.code == "1"]
    assert row.rating is Rating.NO_RESPONSE
    held_back = Corpus(document, RowExtractor(_requests(RSI, document)["1"])).location(
        document.files[1], within=None, line=None
    )
    result = ExtractorResult(
        extractor="ROW 1",
        title="Passages bearing on 1",
        tier=Tier.B,
        state=ResultState.EXAMINED,
        examined=3,
        passages=3,
        answered=3,
        not_asked=(NotAsked(location=held_back),),
    )
    extraction = RowExtraction(criterion="1", section="1", tier=Tier.B, reason="r", result=result)
    settled = settle(projection, report, [extraction])
    (after,) = [r for r in settled.rows if r.code == "1"]
    assert any("did not read 1 file(s) because no term matched" in note for note in after.notes)


# -- calls per course, before and after ------------------------------------------------------------

#: Synthetic text for the sample course's three Word and PDF files (``examples/sample-course``
#: records them and carries no bytes, as a bundle never does).
SAMPLE_FILES: dict[str, bytes] = {
    "syllabus.pdf": _text_pdf(
        [
            "Course Syllabus",
            "Learning objectives: students will be able to explain the water cycle.",
            "Grading: late work loses ten points a day.",
            "Office hours: Tuesday afternoons; I reply to email within two business days.",
        ]
    ),
    "week2-reading.docx": fx.docx_paragraphs(
        [("Week 2 reading", "heading"), ("Rivers carry sediment to the sea.", None)]
    ),
    "orphaned-rubric.docx": fx.docx_paragraphs(
        [("Essay rubric", "heading"), ("Criteria: thesis, evidence, organization.", None)]
    ),
}


def sample_calls(repo_root: Path = REPO) -> dict[str, dict[str, int]]:
    """Estimated calls a course on each shipped pack, before item 95 and after, on the sample
    course as a bundle (no bytes) and with :data:`SAMPLE_FILES` for its three files. Every check
    runs, as in the batch."""
    document = load_bundle(repo_root / "examples" / "sample-course")
    out: dict[str, dict[str, int]] = {}
    for pack_id in (RSI, REFERENCE):
        for label, files in (("bundle", None), ("with_files", MappingFileSource(SAMPLE_FILES))):
            before = _requests(pack_id, document, files=files, terms=False, every_check=True)
            after = _requests(pack_id, document, files=files, every_check=True)
            out[f"{pack_id}/{label}"] = {
                "before": estimated_calls(document, list(before.values()), files=files),
                "after": estimated_calls(document, list(after.values()), files=files),
            }
    return out


#: Measured by :func:`sample_calls` when item 95 was built; ``measurements/95-documents/`` prints
#: the same figures. A bundle carries no bytes, so no file is ever read and nothing changes.
#: *Before* was 696 there for the 3.1.3 pack: item 104 made GSOV 9 a locating row, which with no
#: terms reads all three files. With its terms, as shipped, it reads what it did.
SAMPLE_CALLS = {
    f"{RSI}/bundle": {"before": 165, "after": 165},
    f"{RSI}/with_files": {"before": 168, "after": 183},
    f"{REFERENCE}/bundle": {"before": 690, "after": 690},
    f"{REFERENCE}/with_files": {"before": 699, "after": 726},
}


def test_calls_per_course_before_and_after_on_the_sample_course(repo_root: Path) -> None:
    # Takes a fixture because it runs every detector, as test_promptset_routing.py explains.
    measured = sample_calls(repo_root)
    assert measured == SAMPLE_CALLS
    for key, calls in measured.items():
        if key.endswith("/bundle"):
            assert calls["before"] == calls["after"]
        else:
            assert calls["after"] > calls["before"]


def test_the_routed_requests_name_no_coverage_they_did_not_have() -> None:
    """Item 95 changes what a row reads, never whether it routes."""
    document, files = syllabus_course()
    for pack_id in (RSI, REFERENCE):
        after = _requests(pack_id, document, files=files)
        before = _requests(pack_id, document, files=files, terms=False)
        assert after.keys() == before.keys()
        assert all(r.coverage in tuple(Coverage) for r in after.values())
