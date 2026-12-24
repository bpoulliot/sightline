"""Stated objectives are read from the prose, the syllabus file included (roadmap item 94).

An empty Canvas Outcomes tool used to read as "no objectives": RSI 1, COAL 1 and COAL 2 were bound
to D11 (``outcomes_defined``), which counts the outcomes a course records in Canvas, and a course
stating its objectives in its syllabus and module overviews was proposed a revision band for not
using the tool. Its syllabus was a Word file, and no row pass read files.

Decided 2026-12-17 (operator): D11 is unbound from those three rows and stays as RSI 2's computed
check. D48 (``objectives_stated``, a parser, no model) locates stated objectives in the syllabus,
pages, assignment and quiz bodies and Word and PDF text. Located: the row is proposed Sufficiently
Present, the objectives are its evidence and their wording is the reviewer's to read. None located:
the row pass decides, reading Word and PDF text too. Neither: a priced observation naming what was
searched. The parser none and the row pass quoting: No Response with the quotes.

Every course here is synthetic, built in this file.
"""

from __future__ import annotations

import dataclasses
import json
import zlib
from collections.abc import Sequence
from datetime import UTC, datetime

import detector_fixtures as fx
import ollama_recordings as recordings
from sightline.detect import run_detectors
from sightline.detect.base import ResultState, Tier
from sightline.detect.doctext import HEADING, ITEM, TEXT, docx_text, pdf_text
from sightline.detect.html_scan import scan
from sightline.detect.objectives import (
    BY_OPENER,
    LABEL,
    UNDER_HEADING,
    Line,
    ObjectivesStated,
    body_lines,
    locate,
)
from sightline.detect.runner import DetectionReport
from sightline.detect.sources import MappingFileSource
from sightline.detect.structure import ModuleOverview, OutcomesDefined, SyllabusPresence
from sightline.extract.base import Corpus, ExtractorResult, FailureKind
from sightline.extract.runner import RowExtraction, RowExtractor, answer_requests
from sightline.llm.client import OllamaClient
from sightline.model import CourseDocument
from sightline.report import build_report
from sightline.report.loader import LoadedReview
from sightline.rubric.project import PENDING_ROW_PASS, Projection, RowResult, project, settle
from sightline.rubric.routing import manifest, questions_of
from sightline.rubric.shipped import shipped_pack
from sightline.rubric.states import Rating
from sightline.voice import default_register, render_row
from test_answer_store import MODEL, CountingHost

#: The checks these tests run: D48, D11 (which these rows no longer bind), and two that give the
#: course something to fix. Not the whole registry, so no test here is a registry sweep, which the
#: integrity guard credits to no detector.
CHECKS = (ObjectivesStated(), OutcomesDefined(), SyllabusPresence(), ModuleOverview())

RSI = "uccs-oscqr-rsi"
REFERENCE = "uccs-oscqr-3-1-3"
OBJECTIVE_ROWS = ((RSI, "1"), (REFERENCE, "COAL 1"), (REFERENCE, "COAL 2"))

#: Objectives a synthetic Word syllabus states, and nothing else in the course does.
WORD_SYLLABUS = (
    ("ENGL 1000 Syllabus", "heading"),
    ("Course Learning Objectives", "heading"),
    ("Analyze the rhetorical choices a writer makes for an audience.", "numbered"),
    ("Compose arguments that answer an opposing view.", "numbered"),
    ("Course Schedule", "heading"),
    ("Week 1: rhetorical situations", None),
)

#: A module overview stating the module's own objectives in prose.
MODULE_PROSE = (
    "<h2>Module 2 overview</h2>"
    "<p>By the end of this module, you will be able to:</p>"
    "<ul><li>Identify the three classical appeals in a short text.</li>"
    "<li>Compare two arguments on the same issue.</li></ul>"
)


def lines(*entries: tuple[str, str]) -> tuple[Line, ...]:
    return tuple(Line(text=text, kind=kind, number=n) for n, (text, kind) in enumerate(entries, 1))


def texts(found: Sequence[object]) -> list[str]:
    return [entry.text for entry in found]  # type: ignore[attr-defined]


# -- the parser, on synthetic lines ---------------------------------------------------------------


def test_a_list_under_an_objectives_heading_is_located_item_by_item() -> None:
    found = locate(
        lines(
            ("Course Learning Objectives", HEADING),
            ("By the end of the course:", TEXT),
            ("1. Analyze rhetorical choices.", TEXT),
            ("Students will be able to compose arguments.", ITEM),
            ("Critically evaluate sources.", ITEM),
            ("Grading", HEADING),
            ("Write weekly responses.", ITEM),
        )
    )
    assert texts(found) == [
        "1. Analyze rhetorical choices.",
        "Students will be able to compose arguments.",
        "Critically evaluate sources.",
    ]
    assert {entry.how for entry in found} == {UNDER_HEADING}
    assert {entry.under for entry in found} == {"Course Learning Objectives"}
    assert all(entry.names_course for entry in found)


def test_a_topic_list_states_no_objective_and_is_not_counted() -> None:
    """Under a heading naming objectives or not: a list of topics opens with no task verb."""
    topics = (
        ("Rhetorical situations", ITEM),
        ("Rhetoric and the design of arguments", ITEM),
        ("Supply chains", ITEM),
    )
    assert locate(lines(("Course objectives", HEADING), *topics)) == ()
    assert locate(lines(("Topics", HEADING), *topics)) == ()
    # And the other direction, so the empty answers above are the rule and not a dead parser.
    assert len(locate(lines(("Course objectives", HEADING), ("Apply the method.", ITEM)))) == 1


def test_an_opener_states_an_objective_or_introduces_the_list_of_them() -> None:
    sentence = "By the end of this module, you will be able to identify three appeals."
    found = locate(lines((sentence, TEXT)))
    assert texts(found) == [sentence] and found[0].how == BY_OPENER
    assert found[0].names_course is False

    listed = locate(
        lines(
            ("Upon completion of this course, students will be able to:", TEXT),
            ("apply the method to a new case", ITEM),
            ("Week 2 reading", ITEM),
        )
    )
    assert texts(listed) == ["apply the method to a new case"]
    assert listed[0].names_course is True
    # An opener with no task after it states nothing.
    assert locate(lines(("By the end of this course, the final paper is due.", TEXT))) == ()


def test_a_labelled_objective_is_located_wherever_it_is() -> None:
    found = locate(lines(("CLO #3: Evaluate choices made in rhetorical analysis.", TEXT)))
    assert texts(found) == ["CLO #3: Evaluate choices made in rhetorical analysis."]
    assert found[0].how == LABEL and found[0].names_course is True
    assert locate(lines(("CLO #3: Rhetoric and audience.", TEXT))) == ()


def test_a_sentence_about_the_objectives_is_not_a_heading_for_the_list_after_it() -> None:
    assert (
        locate(
            lines(
                ("Review the course objectives in the syllabus before you begin.", TEXT),
                ("Read chapter 3", ITEM),
                ("Write a draft", ITEM),
            )
        )
        == ()
    )


def test_a_body_is_read_as_headings_items_and_text() -> None:
    read = body_lines(scan(MODULE_PROSE))
    assert [(line.kind, line.text) for line in read] == [
        (HEADING, "Module 2 overview"),
        (TEXT, "By the end of this module, you will be able to:"),
        (ITEM, "Identify the three classical appeals in a short text."),
        (ITEM, "Compare two arguments on the same issue."),
    ]
    assert len(locate(read)) == 2


# -- reading the text of a Word or PDF file --------------------------------------------------------


def test_a_word_document_is_read_paragraph_by_paragraph_with_its_kinds() -> None:
    read = docx_text(fx.docx_paragraphs(WORD_SYLLABUS))
    assert read.readable
    assert [(line.kind, line.text) for line in read.lines[:4]] == [
        (HEADING, "ENGL 1000 Syllabus"),
        (HEADING, "Course Learning Objectives"),
        (ITEM, "Analyze the rhetorical choices a writer makes for an audience."),
        (ITEM, "Compose arguments that answer an opposing view."),
    ]
    refused = docx_text(b"not a zip")
    assert not refused.readable and "zip" in (refused.reason or "")


def _pdf(content: bytes, *fonts: bytes) -> bytes:
    """A one-page PDF: the content stream compressed, then each font object in turn."""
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


SIMPLE_FONT = b"<< /Type /Font /Subtype /TrueType /BaseFont /Arial >>"


def test_a_pdf_is_read_line_by_line_from_its_content_streams() -> None:
    cmap = (
        b"begincmap\n1 begincodespacerange\n<0000> <FFFF>\nendcodespacerange\n"
        b"1 beginbfrange\n<0041> <0042> <0058>\nendbfrange\n1 beginbfchar\n<0043> <0021>\n"
        b"endbfchar\nendcmap"
    )
    mapped = b"<< /Type /Font /Subtype /Type0 /BaseFont /X /ToUnicode 7 0 R >>"
    cmap_object = b"<< /Length %d >>\nstream\n" % len(cmap) + cmap + b"\nendstream"
    content = (
        b"BT /F1 12 Tf 72 700 Td (Learning Objectives) Tj 0 -14 Td "
        b"[(1. Ev)20(aluate)-300(claims \\(fairly\\))] TJ ET "
        b"BT /F2 12 Tf 1 0 0 1 72 600 Tm <00410042> Tj 1 0 0 1 120 600 Tm <0043> Tj ET"
    )
    read = pdf_text(_pdf(content, SIMPLE_FONT, mapped, cmap_object))
    assert read.readable and read.undecoded == 0
    assert [line.text for line in read.lines] == [
        "Learning Objectives",
        "1. Evaluate claims (fairly)",
        "XY !",
    ]


def test_a_pdf_whose_text_cannot_be_decoded_says_so() -> None:
    glyphs = b"<< /Type /Font /Subtype /Type0 /BaseFont /NoMap >>"
    read = pdf_text(_pdf(b"BT /F1 12 Tf 72 700 Td <00410042> Tj ET", glyphs))
    assert not read.readable and read.undecoded == 2
    assert "no map back to characters" in (read.reason or "")
    assert not pdf_text(b"not a pdf").readable
    assert "encrypted" in (pdf_text(fx.encrypted_pdf()).reason or "")


# -- D48 over a course --------------------------------------------------------------------------


def word_syllabus_course(*, outcomes: Sequence[object] = ()) -> CourseDocument:
    """Objectives only in a Word syllabus; the Syllabus screen and the pages state none, and the
    Outcomes tool holds ``outcomes`` (none, by default)."""
    return fx.course(
        [
            fx.page("week-1", "<h2>Week 1</h2><ul><li>Rhetorical situations</li></ul>"),
            fx.page("course-schedule", "<p>Week 1: introductions.</p>"),
        ],
        syllabus=fx.syllabus("<p>The syllabus is attached as a Word file.</p>"),
        files=[fx.course_file("5101", "ENGL 1000 Syllabus Spring.docx")],
        assignments=[fx.assignment("9101", "Essay 1", body="<p>Submit a draft.</p>")],
        quizzes=[fx.quiz("8101", "Reading check", body="<p>Ten questions.</p>")],
        outcomes=outcomes,
    )


def word_syllabus_bytes() -> MappingFileSource:
    return MappingFileSource({"ENGL 1000 Syllabus Spring.docx": fx.docx_paragraphs(WORD_SYLLABUS)})


def test_d48_locates_objectives_stated_only_in_a_word_syllabus_at_course_level() -> None:
    result = ObjectivesStated().run(word_syllabus_course(), files=word_syllabus_bytes())
    assert result.state is ResultState.EXAMINED and result.findings == ()
    assert [entry.evidence for entry in result.located] == [
        "Analyze the rhetorical choices a writer makes for an audience.",
        "Compose arguments that answer an opposing view.",
    ]
    assert {entry.context["level"] for entry in result.located} == {"course"}
    assert {entry.location.title for entry in result.located} == {"ENGL 1000 Syllabus Spring.docx"}
    assert [entry.location.within for entry in result.located] == [
        "under “Course Learning Objectives”, paragraph 3",
        "under “Course Learning Objectives”, paragraph 4",
    ]
    assert result.subjects == 2 and result.clean
    # Round-trips through a review file.
    assert type(result).from_dict(json.loads(json.dumps(result.to_dict()))) == result


def test_d48_names_what_it_searched_when_the_course_states_no_objectives() -> None:
    files = MappingFileSource(
        {"ENGL 1000 Syllabus Spring.docx": fx.docx_paragraphs((("Office hours", None),))}
    )
    result = ObjectivesStated().run(word_syllabus_course(), files=files)
    assert result.located == () and [f.code for f in result.findings] == [
        "no_stated_objectives_found"
    ]
    observed = result.findings[0].observed
    assert observed.startswith(
        "no stated objectives were found in the syllabus, 2 pages, 1 assignment, 1 quiz and "
        "1 Word or PDF document"
    )
    assert result.findings[0].location.artifact_id == f"course:{fx.COURSE_ID}"


def test_d48_records_a_file_it_could_not_read_and_does_not_count_it_as_searched() -> None:
    result = ObjectivesStated().run(word_syllabus_course())  # no bytes acquired
    assert [entry.location.title for entry in result.undetermined] == [
        "ENGL 1000 Syllabus Spring.docx"
    ]
    assert "bytes were not acquired" in result.undetermined[0].reason
    assert "and 0 Word or PDF documents" in result.findings[0].observed
    assert not result.clean


# -- the three rows: projection, the row pass, and settling ----------------------------------------


def projected(
    document: CourseDocument, files: MappingFileSource | None = None
) -> tuple[DetectionReport, dict[tuple[str, str], RowResult], dict[str, Projection]]:
    report = run_detectors(document, files=files, only=CHECKS)
    projections = {pack: project(shipped_pack(pack), report) for pack in (RSI, REFERENCE)}
    rows = {
        (pack, row.code): row for pack, projection in projections.items() for row in projection.rows
    }
    return report, rows, projections


def test_objectives_only_in_a_docx_syllabus_propose_sufficiently_present_on_rsi_1_and_coal_1() -> (
    None
):
    _, rows, _ = projected(word_syllabus_course(), word_syllabus_bytes())
    for key in ((RSI, "1"), (REFERENCE, "COAL 1")):
        row = rows[key]
        assert row.rating is Rating.SUFFICIENTLY_PRESENT, key
        assert row.bindings == ("objectives_stated",) and row.tier.value == "B"
        assert len(row.located) == 2 and not row.findings
        assert any("reviewer's reading" in note for note in row.notes)
        assert row.needs_extraction  # the row pass still gathers quotes beside them
    # COAL 2 asks about module objectives; a syllabus's course objectives are not its evidence.
    coal2 = rows[(REFERENCE, "COAL 2")]
    assert coal2.rating is Rating.NO_RESPONSE and coal2.located == ()


def test_module_objectives_in_prose_propose_sufficiently_present_on_coal_2() -> None:
    document = fx.course([fx.page("module-2-overview", MODULE_PROSE)])
    _, rows, _ = projected(document)
    assert rows[(REFERENCE, "COAL 2")].rating is Rating.SUFFICIENTLY_PRESENT
    assert rows[(REFERENCE, "COAL 1")].rating is Rating.NO_RESPONSE


def test_an_empty_outcomes_tool_with_prose_objectives_prices_no_d11_fix() -> None:
    """The first reviewed RSI course's shape: CLOs in module overviews, nothing in Outcomes."""
    document = fx.course(
        [
            fx.page(
                f"module-{n}-overview",
                "<h2>Overview</h2><p>CLO #3: Evaluate choices made in rhetorical analysis and "
                "writing processes.</p>",
            )
            for n in (1, 2, 3)
        ],
        syllabus=fx.syllabus("<p>See the modules.</p>"),
        modules=[
            fx.module(
                f"300{n}",
                f"Module {n}",
                # Module 3 opens with a reading, which gives the plan a fix that is not D11's.
                fx.module_item(f"310{n}", "Overview" if n < 3 else "Reading", module_id=f"300{n}"),
                position=n,
            )
            for n in (1, 2, 3)
        ],
    )
    report, rows, projections = projected(document)
    d11 = report.by_detector("D11")
    assert d11 is not None and [f.code for f in d11.findings] == ["no_outcomes_recorded"]

    rsi1 = rows[(RSI, "1")]
    assert rsi1.rating is Rating.SUFFICIENTLY_PRESENT
    assert "D11" not in {entry.detector for entry in rsi1.contributions}
    for pack, code in OBJECTIVE_ROWS:
        assert all(f.detector != "D11" for f in rows[(pack, code)].findings), code
    # RSI 2 keeps D11 as its computed check, and it is not a binding: no effort, no band.
    rsi2 = rows[(RSI, "2")]
    assert rsi2.bindings == () and rsi2.findings == ()

    # And nothing in the PDF's action plan comes from D11.
    review = LoadedReview(
        course_id=fx.COURSE_ID,
        course_name="Synthetic Studies 101",
        base_url=fx.BASE_URL,
        pack=shipped_pack(RSI),
        projection=projections[RSI],
        report=report,
        extractions={},
    )
    model = build_report(review, created=datetime(2026, 12, 17, tzinfo=UTC))
    fixes = [fix for item in model.plan for fix in item.fixes]
    assert fixes, "the plan is empty, so the absence of D11 below would prove nothing"
    assert all(fix.detector != "D11" for fix in fixes)
    assert all(fix.code != "1" for fix in fixes)


def _extraction(row: str, evidence: Sequence[object] = (), *, passages: int = 4) -> RowExtraction:
    return RowExtraction(
        criterion=row,
        section=row.split()[0],
        tier=Tier.B,
        reason="routed",
        result=ExtractorResult(
            extractor=f"ROW {row}",
            title="Passages",
            tier=Tier.B,
            state=ResultState.EXAMINED,
            examined=passages,
            passages=passages,
            answered=passages,
            evidence=tuple(evidence),  # type: ignore[arg-type]
        ),
    )


def no_objectives_course() -> CourseDocument:
    return fx.course(
        [fx.page("week-1", "<p>Read chapter 1.</p>"), fx.page("week-2", "<p>Read chapter 2.</p>")],
        syllabus=fx.syllabus("<p>Office hours by appointment.</p>"),
        assignments=[fx.assignment("9101", "Essay 1", body="<p>Submit a draft.</p>")],
    )


def test_no_objectives_anywhere_is_a_priced_finding_naming_what_was_searched() -> None:
    report, rows, projections = projected(no_objectives_course())
    pending = rows[(RSI, "1")]
    # Before the row pass has answered: held, not priced, and said so.
    assert pending.rating is Rating.NO_RESPONSE and pending.hours is None
    assert pending.findings == () and PENDING_ROW_PASS in pending.notes

    settled = settle(projections[RSI], report, [_extraction("1")])
    row = next(r for r in settled.rows if r.code == "1")
    assert row.rating.is_band and row.hours == 0.1
    assert [f.code for f in row.findings] == ["no_stated_objectives_found"]
    assert row.findings[0].observed.startswith(
        "no stated objectives were found in the syllabus, 2 pages, 1 assignment, 0 quizzes and "
        "0 Word or PDF documents"
    )
    assert PENDING_ROW_PASS not in row.notes
    # Idempotent: settling a settled projection changes nothing.
    assert settle(settled, report, [_extraction("1")]) == settled


def test_the_parser_finding_none_and_the_row_pass_quoting_leaves_no_response_with_quotes() -> None:
    report, _, projections = projected(no_objectives_course())
    quote = object()
    settled = settle(projections[RSI], report, [_extraction("1", [quote])])
    row = next(r for r in settled.rows if r.code == "1")
    assert (row.rating, row.hours, row.findings) == (Rating.NO_RESPONSE, None, ())
    assert any("quoted 1 passage" in note for note in row.notes)


def test_a_row_pass_that_left_a_passage_unread_settles_nothing() -> None:
    report, _, projections = projected(no_objectives_course())
    unread = _extraction("1")
    unread = dataclasses.replace(unread, result=dataclasses.replace(unread.result, answered=3))
    assert settle(projections[RSI], report, [unread]) == projections[RSI]
    assert settle(projections[RSI], report, []) == projections[RSI]


# -- the row pass reads Word and PDF text for these rows ------------------------------------------


def _requests(pack: str, document: CourseDocument, files: MappingFileSource | None = None):  # type: ignore[no-untyped-def]
    report = run_detectors(document, files=files, only=CHECKS)
    rows = project(shipped_pack(pack), report).rows
    return manifest(rows, questions=questions_of(shipped_pack(pack))).requests


def test_the_objectives_rows_and_only_they_read_documents() -> None:
    requests = {r.criterion: r for r in _requests(RSI, word_syllabus_course())}
    assert requests["1"].documents is True
    assert [code for code, r in requests.items() if r.documents] == ["1"]
    reference = {r.criterion: r for r in _requests(REFERENCE, word_syllabus_course())}
    assert sorted(code for code, r in reference.items() if r.documents) == [
        "COAL 1",
        "COAL 2",
        "GSOV 9",  # item 104
    ]


def test_a_docx_syllabus_reaches_the_objectives_row_pass_as_passages() -> None:
    document = word_syllabus_course()
    request = next(r for r in _requests(RSI, document) if r.criterion == "1")
    reading = [
        p.artifact.title
        for p in Corpus(document, RowExtractor(request), files=word_syllabus_bytes()).passages()
    ]
    assert "ENGL 1000 Syllabus Spring.docx" in reading
    plain = dataclasses.replace(request, documents=False)
    assert "ENGL 1000 Syllabus Spring.docx" not in [
        p.artifact.title
        for p in Corpus(document, RowExtractor(plain), files=word_syllabus_bytes()).passages()
    ]


async def test_the_row_pass_quotes_from_the_word_file_and_names_a_file_it_could_not_read() -> None:
    document = word_syllabus_course()
    document = dataclasses.replace(
        document, files=(*document.files, fx.course_file("5102", "Reading list.pdf"))
    )
    request = next(r for r in _requests(RSI, document) if r.criterion == "1")
    quoted = "Analyze the rhetorical choices a writer makes for an audience."

    def reply(prompt: str) -> dict[str, object]:
        found = [{"quote": quoted, "location": "syllabus"}] if quoted in prompt else []
        return recordings.chat_response(MODEL, json.dumps({"findings": found}))

    host = CountingHost(digest=None, reply=reply)
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        (answered,) = await answer_requests(
            [request], document, client, MODEL, files=word_syllabus_bytes()
        )
    evidence = answered.result.evidence
    assert [e.quote for e in evidence] == [quoted]
    assert evidence[0].location.title == "ENGL 1000 Syllabus Spring.docx"
    assert evidence[0].location.within == "under “Course Learning Objectives”"
    unread = [f for f in answered.result.failures if f.kind is FailureKind.UNREADABLE]
    assert [f.passage for f in unread] == ["Reading list.pdf"]


# -- the words ------------------------------------------------------------------------------------


def test_every_sentence_of_the_three_new_states_passes_the_register_lint() -> None:
    _, found_rows, _ = projected(word_syllabus_course(), word_syllabus_bytes())
    report, none_rows, projections = projected(no_objectives_course())
    settled = settle(projections[RSI], report, [_extraction("1")])
    rows = [
        found_rows[(RSI, "1")],
        none_rows[(RSI, "1")],
        next(r for r in settled.rows if r.code == "1"),
    ]
    shapes: set[str] = set()
    register = default_register()
    for row in rows:
        rendered = render_row(row, report=report)
        for sentence in rendered.sentences:
            assert sentence.lint(register) == [], sentence.text
            shapes.add(sentence.shape)
    assert {"B.located", "B.located_item", "B.not_located", "B.findings"} <= shapes
    located = [s for s in render_row(rows[0]).sentences if s.role == "located"]
    assert len(located) == 2 and all("course level" in s.text for s in located)
    assert "single discrete, measurable behaviour" in render_row(rows[0]).sentences[0].text
