"""D33, material-type variety per module, against synthetic courses (roadmap item 63).

Both directions, as for every detector: a one-kind module is found and a mixed module is not. And
the third outcome this detector has to keep apart from both — a module with nothing in it, or one
whose answer turns on an embed nobody recognised — is never reported clean.

Every course here is synthetic and assembled in code; nothing traces to a real course or person.
"""

from __future__ import annotations

import pytest

from detector_fixtures import (
    artifact_id_for_page,
    codes,
    course,
    course_file,
    module,
    module_item,
    page,
    quiz,
    refused,
)
from sightline.detect.base import NothingExamined, ResultState, Severity, Tier
from sightline.detect.integrity import empty_document
from sightline.detect.materials import (
    AUDIO,
    DOCUMENT,
    PDF,
    SLIDES,
    SPREADSHEET,
    VIDEO,
    MaterialTypeVariety,
    file_kind,
)

YOUTUBE = '<iframe src="https://www.youtube.com/embed/abc123XYZ" title="Lecture 1"></iframe>'
UNKNOWN_PLAYER = '<iframe src="https://widgets.example.org/w/42" title="A widget"></iframe>'


def _page_item(canvas_id: str, slug: str, *, module_id: str, position: int = 1):
    return module_item(
        canvas_id,
        slug.replace("-", " ").title(),
        module_id=module_id,
        target_id=artifact_id_for_page(slug),
        position=position,
    )


def one_kind_and_mixed():
    """The fixture the item names: a module of pages only, and a module of several kinds."""
    pages = [
        page("reading-1", "<p>Read this.</p>", title="Reading 1"),
        page("reading-2", "<p>And this.</p>", title="Reading 2"),
        page("week-2-intro", f"<p>Watch first.</p>{YOUTUBE}", title="Week 2 intro"),
    ]
    files = [course_file("5101", "week2-slides.pptx"), course_file("5102", "case-study.pdf")]
    modules = [
        module(
            "3101",
            "Week 1",
            _page_item("41001", "reading-1", module_id="module:3101"),
            _page_item("41002", "reading-2", module_id="module:3101", position=2),
        ),
        module(
            "3102",
            "Week 2",
            _page_item("42001", "week-2-intro", module_id="module:3102"),
            module_item(
                "42002",
                "week2-slides.pptx",
                module_id="module:3102",
                item_type="File",
                target_id="file:5101",
                position=2,
            ),
            module_item(
                "42003",
                "case-study.pdf",
                module_id="module:3102",
                item_type="File",
                target_id="file:5102",
                position=3,
            ),
            module_item(
                "42004", "Week 2 quiz", module_id="module:3102", item_type="Quiz", position=4
            ),
        ),
    ]
    return course(pages, files=files, modules=modules)


def test_d33_a_one_kind_module_is_found_and_a_mixed_module_is_not() -> None:
    result = MaterialTypeVariety().run(one_kind_and_mixed())

    assert result.state is ResultState.EXAMINED
    assert codes(result) == ["module_offers_one_kind_of_material"]
    finding = result.findings[0]
    assert finding.location.artifact_id == "module:3101"
    assert finding.location.canvas_path.endswith("/modules#module_3101")
    assert finding.tier is Tier.A
    assert finding.severity is Severity.ADVISORY
    assert finding.observed == "2 item(s), all of one kind (course page): 'Reading 1', 'Reading 2'"
    assert finding.context["kinds"] == {"course page": ["Reading 1", "Reading 2"]}
    assert finding.context["unrecognised_embeds"] == 0
    assert not result.undetermined
    # Two modules, two files, one embed opened; six items counted inside the modules.
    assert result.examined == 5
    assert result.subjects == 6


def test_d33_a_recognised_video_embed_is_a_kind_of_its_own() -> None:
    document = course(
        [page("lecture", f"<p>Watch.</p>{YOUTUBE}", title="Lecture")],
        modules=[module("3201", "Week 1", _page_item("43001", "lecture", module_id="module:3201"))],
    )
    result = MaterialTypeVariety().run(document)
    assert result.clean
    assert result.examined == 2  # the module and the embed


def test_d33_reports_every_module_of_one_kind_separately() -> None:
    document = course(
        files=[course_file("5201", "a.pdf"), course_file("5202", "b.pdf")],
        modules=[
            module(
                "3301",
                "One",
                module_item(
                    "1", "a.pdf", module_id="module:3301", item_type="File", target_id="file:5201"
                ),
                module_item(
                    "2",
                    "b.pdf",
                    module_id="module:3301",
                    item_type="File",
                    target_id="file:5202",
                    position=2,
                ),
            ),
            module(
                "3302",
                "Two",
                module_item("3", "Quiz", module_id="module:3302", item_type="Quiz"),
                module_item(
                    "4", "Talk", module_id="module:3302", item_type="Discussion", position=2
                ),
            ),
        ],
    )
    result = MaterialTypeVariety().run(document)
    assert [finding.location.artifact_id for finding in result.findings] == [
        "module:3301",
        "module:3302",
    ]
    assert "all of one kind (PDF)" in result.findings[0].observed
    assert "all of one kind (interactive item)" in result.findings[1].observed


def test_d33_an_empty_module_is_nothing_examined_for_that_module_never_clean() -> None:
    document = course(
        [page("reading", "<p>Read.</p>")],
        modules=[
            module("3401", "Empty"),
            module(
                "3402",
                "Headings only",
                module_item("5", "Overview", module_id="module:3402", item_type="SubHeader"),
            ),
            module(
                "3403",
                "Mixed",
                _page_item("6", "reading", module_id="module:3403"),
                module_item("7", "Quiz", module_id="module:3403", item_type="Quiz", position=2),
            ),
        ],
    )
    result = MaterialTypeVariety().run(document)
    assert not result.clean
    assert not result.findings
    located = [entry.location.artifact_id for entry in result.undetermined]
    assert located == ["module:3401", "module:3402"]
    assert "holds no items" in result.undetermined[0].reason
    assert "1 sub-heading(s) only" in result.undetermined[1].reason


def test_d33_a_course_with_no_modules_is_not_examined_and_not_clean() -> None:
    document = course([page("orphan", "<p>Not in a module.</p>")])
    result = MaterialTypeVariety().run(document)
    assert result.state is ResultState.NOT_EXAMINED
    assert not result.clean
    assert "modules" in (result.not_examined_because or "")


def test_d33_a_refused_modules_collection_is_reported_not_passed() -> None:
    document = course(examinations=[refused("modules")])
    result = MaterialTypeVariety().run(document)
    assert result.state is ResultState.NOT_EXAMINED
    assert [entry.collection for entry in result.unreadable] == ["modules"]


def test_d33_refuses_a_document_with_nothing_in_it() -> None:
    with pytest.raises(NothingExamined):
        MaterialTypeVariety().run(empty_document())


def test_d33_an_unrecognised_embed_is_counted_as_a_link_and_says_so() -> None:
    """A module of quizzes whose only other content is an embed nobody recognised. Counted as a
    link it makes the module read as mixed; the detector records that the answer turns on it."""
    document = course(
        quizzes=[quiz("6101", "Check-in", body=f"<p>Try it.</p>{UNKNOWN_PLAYER}")],
        modules=[
            module(
                "3501",
                "Week 5",
                module_item(
                    "8",
                    "Check-in",
                    module_id="module:3501",
                    item_type="Quiz",
                    target_id="quiz:6101",
                ),
                module_item("9", "Quiz 2", module_id="module:3501", item_type="Quiz", position=2),
            )
        ],
    )
    result = MaterialTypeVariety().run(document)
    assert not result.findings
    assert not result.clean
    (entry,) = result.undetermined
    assert entry.location.artifact_id == "module:3501"
    assert "all of one kind (interactive item)" in entry.reason
    assert "1 embed(s)" in entry.reason
    assert "counted as external links" in entry.reason


def test_d33_an_h5p_embed_is_recognised_as_interactive() -> None:
    h5p = '<iframe src="https://h5p.example.org/h5p/embed/9" title="Drag and drop"></iframe>'
    document = course(
        quizzes=[quiz("6201", "Check-in", body=f"<p>Try it.</p>{h5p}")],
        modules=[
            module(
                "3601",
                "Week 6",
                module_item(
                    "10",
                    "Check-in",
                    module_id="module:3601",
                    item_type="Quiz",
                    target_id="quiz:6201",
                ),
            )
        ],
    )
    result = MaterialTypeVariety().run(document)
    assert codes(result) == ["module_offers_one_kind_of_material"]
    assert result.findings[0].context["kinds"] == {
        "interactive item": ["Check-in", "Check-in (iframe embed)"]
    }


def test_d33_two_unlisted_file_types_are_two_kinds() -> None:
    document = course(
        files=[course_file("5301", "diagram.png"), course_file("5302", "dataset.zip")],
        modules=[
            module(
                "3701",
                "Week 7",
                module_item(
                    "11",
                    "diagram.png",
                    module_id="module:3701",
                    item_type="File",
                    target_id="file:5301",
                ),
                module_item(
                    "12",
                    "dataset.zip",
                    module_id="module:3701",
                    item_type="File",
                    target_id="file:5302",
                    position=2,
                ),
            )
        ],
    )
    assert MaterialTypeVariety().run(document).clean


@pytest.mark.parametrize(
    ("filename", "content_type", "expected"),
    [
        ("notes.docx", None, DOCUMENT),
        ("deck.pptx", None, SLIDES),
        ("grades.csv", None, SPREADSHEET),
        ("handout.PDF", None, PDF),
        ("podcast.mp3", None, AUDIO),
        ("lecture.mp4", None, VIDEO),
        ("recording", "video/mp4", VIDEO),
        ("clip", "audio/mpeg", AUDIO),
    ],
)
def test_d33_classifies_a_file_by_extension_then_content_type(
    filename: str, content_type: str | None, expected: str
) -> None:
    kind, _ = file_kind(course_file("1", filename, content_type=content_type), filename)
    assert kind == expected


def test_d33_a_file_item_with_no_file_record_is_classified_by_its_title() -> None:
    assert file_kind(None, "week3-reading.docx") == (DOCUMENT, ".docx")
    assert file_kind(None, "Week 3 reading") == ("other file", "")
