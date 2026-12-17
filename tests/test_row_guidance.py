"""Item 87: per-row search guidance in the pack, sent only where it is switched on.

What the item asks for, and where each is held here:

- a pack without guidance gives byte-identical prompts: every routed row of both shipped packs,
  with its guidance stripped and with its drafts left unswitched, asks exactly what the row pass
  asked before guidance existed (the template is written out below, as it stood);
- with guidance switched on, the prompt carries it under its fixed label after the ask and before
  the rules, one line a bullet, through the batch pipeline itself;
- the schema bounds it (one to three lines, each one line of at most 160 characters, ``send``
  required and boolean, nothing else), in the pack and in the mapping file;
- the register lint passes on every shipped line, read in its row's tier, and refuses a line that
  grades (the lint's own self-test, so a pass is not a lint that reads nothing);
- guidance stays out of the bindings fingerprint, so editing a draft never orphans an accepted
  bindings state;
- the prompt test set asks with the shipped guidance, none, or every draft, and its answer files
  and reports name the rows asked with guidance.

Nothing reaches a model host: the host is a fake that records the prompts it is sent.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

import detector_fixtures as fx
import ollama_recordings as recordings
from sightline.batch import CourseWork, ReviewPipeline
from sightline.batch.stages import ORDER
from sightline.extract.base import prompt_for
from sightline.extract.passages import passages_for
from sightline.extract.runner import RowExtractor
from sightline.llm.client import OllamaClient
from sightline.model import CourseDocument
from sightline.promptset.core import (
    PACKS,
    Answers,
    PromptSetError,
    RowAnswer,
    assert_counts_only,
    routed_requests,
)
from sightline.rubric.coverage import pack_coverage
from sightline.rubric.mapping import MappingError
from sightline.rubric.mapping import loads as load_mapping
from sightline.rubric.pack import Guidance, RubricPack, RubricPackError, loads
from sightline.rubric.proposals import fingerprint
from sightline.rubric.routing import (
    GUIDANCE_LABEL,
    ExtractionRequest,
    extraction_request,
    routes_to_extraction,
)
from sightline.rubric.shipped import shipped_pack
from sightline.voice.lint import default_register
from test_answer_store import MODEL, CountingHost

RSI = "uccs-oscqr-rsi"
REPO = Path(__file__).resolve().parents[1]

#: The routed RSI rows item 87 drafted guidance for (Tier B and C; the Tier A rows a detector
#: answers do not route).
DRAFTED = ("1", "2", "3", "4", "12", "13", "14", "15", "16", "17", "18")


def ask_before_guidance(request: ExtractionRequest) -> str:
    """The row pass's ask exactly as it stood before item 87, written out rather than imported."""
    return (
        "The criterion this course is being read against is:\n"
        f"    “{request.text}”\n\n"
        "Find every passage in the document above that bears on that criterion — a passage a "
        "reviewer would point at when deciding it. Quote the passage itself.\n\n"
        f"{request.expects}"
    )


def stripped(pack: RubricPack) -> RubricPack:
    """The pack with every row's guidance removed: a pack written before guidance existed."""
    return dataclasses.replace(
        pack,
        criteria=tuple(dataclasses.replace(row, guidance=None) for row in pack.criteria),
    )


def switched(pack: RubricPack, *codes: str) -> RubricPack:
    """The pack with the drafts of ``codes`` switched on and every other row's switched off."""
    return dataclasses.replace(
        pack,
        criteria=tuple(
            (
                dataclasses.replace(
                    row,
                    guidance=dataclasses.replace(row.guidance, send=row.code in codes),
                )
                if row.guidance is not None
                else row
            )
            for row in pack.criteria
        ),
    )


def routed(pack: RubricPack) -> list[ExtractionRequest]:
    """The requests the batch builds for ``pack``, by the function the batch calls."""
    coverage = {row.code: row.coverage for row in pack_coverage(pack).rows}
    requests = []
    for criterion in pack.rendered_criteria():
        state = coverage[criterion.code]
        if not routes_to_extraction(criterion.tier, state):
            continue
        row = SimpleNamespace(
            code=criterion.code,
            section=criterion.section,
            text=criterion.text,
            tier=criterion.tier,
            coverage=state,
        )
        requests.append(extraction_request(row, guidance=criterion.sent_guidance))
    return requests


def passage() -> object:
    document = fx.course(syllabus=fx.syllabus("<h2>Contact</h2><p>I reply within a day.</p>"))
    return passages_for(document.syllabus)[0]


# -- a pack without guidance prompts as before ----------------------------------------------------


@pytest.mark.parametrize("pack_id", PACKS)
def test_a_pack_without_guidance_gives_byte_identical_prompts(pack_id: str) -> None:
    shipped = shipped_pack(pack_id)
    unswitched = switched(shipped)  # every draft present, none switched on
    sample = passage()
    before = routed(stripped(shipped))
    after = routed(unswitched)
    assert before and [r.criterion for r in before] == [r.criterion for r in after]
    for old, new in zip(before, after, strict=True):
        assert old == new
        assert not new.guidance
        assert RowExtractor(new).ask == ask_before_guidance(old)
        assert prompt_for(RowExtractor(new), sample) == prompt_for(RowExtractor(old), sample)
        assert GUIDANCE_LABEL not in RowExtractor(new).ask
        # Serialized as a request was before the field existed: a review file keeps its bytes.
        assert "guidance" not in new.to_dict()


def test_a_draft_left_unswitched_is_not_sent() -> None:
    pack = switched(shipped_pack(RSI))
    drafted = [row for row in pack.criteria if row.guidance is not None]
    assert [row.code for row in drafted] == list(DRAFTED)
    assert pack.sent_guidance() == {}
    assert all(row.sent_guidance == () for row in drafted)


# -- with guidance, under its label after the ask --------------------------------------------------


def test_the_ask_carries_guidance_under_its_label_after_the_ask_and_before_the_rules() -> None:
    pack = switched(shipped_pack(RSI), "14")
    request = next(r for r in routed(pack) if r.criterion == "14")
    lines = pack.criterion("14").guidance.lines
    assert request.guidance == lines
    ask = RowExtractor(request).ask
    block = GUIDANCE_LABEL + "\n" + "\n".join(f"- {line}" for line in lines)
    assert ask == ask_before_guidance(request) + "\n\n" + block
    user = prompt_for(RowExtractor(request), passage())[1]["content"]
    assert user.index(ask_before_guidance(request)) < user.index(GUIDANCE_LABEL)
    assert user.index(lines[-1]) < user.index("Rules:")
    assert user.count(GUIDANCE_LABEL) == 1
    # The request round-trips with its guidance, so item 11's recorded set re-runs it as asked.
    payload = json.loads(json.dumps(request.to_dict()))
    assert payload["guidance"] == list(lines)
    assert ExtractionRequest.from_dict(payload) == request


async def test_the_batch_sends_switched_on_guidance_and_only_that() -> None:
    """Through the pipeline: row 14's prompts carry its lines; every other row's carry none."""
    pack = switched(shipped_pack(RSI), "14")
    document = fx.course(
        syllabus=fx.syllabus("<h2>Contact</h2><p>I reply to email within one school day.</p>"),
        pages=[fx.page("week-1", "<p>Week one begins with introductions.</p>")],
    )
    host = CountingHost(
        digest=None, reply=lambda _prompt: recordings.chat_response(MODEL, '{"findings": []}')
    )

    class Source:
        async def acquire(self, _reference: str) -> tuple[CourseDocument, str]:
            return document, "read from a fixture"

    state = CourseWork(reference="fixture", course_id="course-1", ordinal=0)
    async with OllamaClient(recordings.EXAMPLE_ENDPOINT, transport=host.transport()) as client:
        pipeline = ReviewPipeline(source=Source(), pack=pack, client=client, model=MODEL)
        for stage in ORDER:
            await pipeline.run(stage, state)

    requests = {request.criterion: request for request in state.routing.requests}
    assert requests["14"].guidance == pack.criterion("14").guidance.lines
    assert all(not request.guidance for code, request in requests.items() if code != "14")
    sent = [
        "\n".join(str(message.get("content", "")) for message in payload["messages"])
        for payload in host.chat_payloads()
    ]
    asked_14 = [prompt for prompt in sent if "Expectations for timely and regular" in prompt]
    assert asked_14 and all(GUIDANCE_LABEL in prompt for prompt in asked_14)
    assert sum(GUIDANCE_LABEL in prompt for prompt in sent) == len(asked_14)
    routing = state.routing.to_dict()["requests"]
    assert [entry["criterion"] for entry in routing if "guidance" in entry] == ["14"]


# -- the schema bounds it ------------------------------------------------------------------------

PACK = """
schema_version: 1
id: example
name: Example instrument
version: "1"
sections:
  - code: A
    title: Section A
criteria:
  - code: A1
    section: A
    text: The instructor states when they reply.
    tier: B
{guidance}
"""


def pack_with(guidance: object) -> RubricPack:
    block = yaml.safe_dump({"guidance": guidance}, width=1000) if guidance is not None else ""
    indented = "\n".join("    " + line for line in block.splitlines())
    return loads(PACK.format(guidance=indented), origin="example.yaml")


def test_a_bounded_guidance_loads_and_round_trips() -> None:
    lines = ["Counts: a stated reply time.", "Does not count: a due date.", "x" * 160]
    pack = pack_with({"lines": lines, "send": True})
    assert pack.criterion("A1").guidance == Guidance(lines=tuple(lines), send=True)
    assert loads(pack.to_yaml(), origin="again.yaml") == pack
    assert pack_with(None).criterion("A1").guidance is None


@pytest.mark.parametrize(
    "guidance",
    [
        {"lines": ["one", "two", "three", "four"], "send": False},  # more than three lines
        {"lines": [], "send": False},  # none at all
        {"lines": ["x" * 161], "send": False},  # longer than 160 characters
        {"lines": [""], "send": False},  # an empty line
        {"lines": ["first line\nsecond line"], "send": False},  # not one line
        {"lines": ["a line"]},  # send left to a default
        {"lines": ["a line"], "send": "yes"},  # send not a boolean
        {"lines": ["a line"], "send": False, "rating": "Minor Revision"},  # anything else
        ["a line"],  # not a mapping
    ],
)
def test_the_schema_refuses_an_unbounded_guidance(guidance: object) -> None:
    with pytest.raises(RubricPackError) as raised:
        pack_with(guidance)
    assert "guidance" in raised.value.path


MAPPING = """
pack: example
criteria:
  "1":
    tier: B
    guidance: {guidance}
"""


def test_the_mapping_file_reads_guidance_and_bounds_it() -> None:
    good = {"lines": ["Counts: a stated reply time."], "send": False}
    read = load_mapping(MAPPING.format(guidance=json.dumps(good)), origin="map.yaml")
    assert read.criteria["1"].guidance == Guidance(lines=tuple(good["lines"]), send=False)
    for bad in (
        {"lines": ["a", "b", "c", "d"], "send": False},
        {"lines": ["x" * 161], "send": False},
        {"lines": ["a line"]},
        {"lines": ["a line"], "send": 1},
        {"lines": "a line", "send": False},
    ):
        with pytest.raises(MappingError):
            load_mapping(MAPPING.format(guidance=json.dumps(bad)), origin="map.yaml")


def test_guidance_bounded_in_code_as_in_the_schema() -> None:
    with pytest.raises(ValueError):
        Guidance(lines=("a", "b", "c", "d"))
    with pytest.raises(ValueError):
        Guidance(lines=("x" * 161,))
    with pytest.raises(ValueError):
        Guidance(lines=())


# -- the register lint passes on it --------------------------------------------------------------


def shipped_lines() -> list[tuple[str, str, str]]:
    return [
        (f"{pack_id}:{row.code}", row.tier.value, line)
        for pack_id in PACKS
        for row in shipped_pack(pack_id).criteria
        if row.guidance is not None
        for line in row.guidance.lines
    ]


def test_the_register_lint_passes_on_every_shipped_guidance_line() -> None:
    register = default_register()
    lines = shipped_lines()
    assert len({where for where, _tier, _line in lines}) == len(DRAFTED)
    violations = [
        violation.line()
        for where, tier, line in lines
        for violation in register.lint(line, tier, where=where, sentence=False)
    ]
    assert violations == []


@pytest.mark.parametrize(
    ("tier", "line"),
    [
        ("B", "Counts: a passage stating how the work is scored."),
        ("B", "Does not count: a passage about quality in general."),
        ("C", "Counts: an activity that meets the criterion."),
    ],
)
def test_the_lint_refuses_a_guidance_line_that_grades(tier: str, line: str) -> None:
    """The self-test: the lint that passes the shipped lines does read a line, and refuses one."""
    assert default_register().lint(line, tier, where="probe", sentence=False)


def test_every_line_is_drawn_from_its_own_row_and_says_what_counts_or_does_not() -> None:
    """Each line opens with what it is, and none names another instrument's row (item 79)."""
    for where, _tier, line in shipped_lines():
        assert line.startswith(("Counts: ", "Does not count: ")), where
        for other in ("OSCQR", "3.1.3", "ACD", "OPEN SUNY", "crosswalk"):
            assert other not in line, (where, other)


# -- guidance is not a binding -------------------------------------------------------------------


def test_guidance_stays_out_of_the_bindings_fingerprint() -> None:
    pack = shipped_pack(RSI)
    assert fingerprint(pack) == fingerprint(stripped(pack))
    assert fingerprint(pack) == fingerprint(switched(pack, *DRAFTED))


# -- the prompt test set measures it -------------------------------------------------------------


def test_the_prompt_set_asks_with_shipped_guidance_none_or_every_draft() -> None:
    shipped = routed_requests(guidance="shipped")
    none = routed_requests(guidance="none")
    drafts = routed_requests(guidance="drafts")
    pack = shipped_pack(RSI)
    assert all(not request.guidance for request in none.values())
    for key, request in shipped.items():
        pack_id, code = key.split(":")
        assert request.guidance == shipped_pack(pack_id).criterion(code).sent_guidance
    guided = [key for key, request in drafts.items() if request.guidance]
    assert guided == [f"{RSI}:{code}" for code in DRAFTED]
    for code in DRAFTED:
        assert drafts[f"{RSI}:{code}"].guidance == pack.criterion(code).guidance.lines
    with pytest.raises(PromptSetError):
        routed_requests(guidance="some")


def test_an_answer_file_names_its_guided_rows_and_only_when_there_are_some() -> None:
    plain = Answers("pilot", "d", MODEL, None, 8192, {"uccs-oscqr-rsi:14": RowAnswer()})
    assert "guided" not in plain.to_dict()
    guided = dataclasses.replace(plain, guided=("uccs-oscqr-rsi:14",))
    assert guided.to_dict()["guided"] == ["uccs-oscqr-rsi:14"]
    assert Answers.from_dict(guided.to_dict()) == guided
    assert Answers.from_dict(plain.to_dict()).guided == ()


def test_a_report_names_guided_rows_by_code_only() -> None:
    figures = dict.fromkeys(
        (
            "reference",
            "candidate",
            "kept",
            "lost",
            "gained",
            "discarded",
            "failed",
            "noise_lost",
            "noise_gained",
        ),
        0,
    )
    payload = {
        "format": "sightline-prompt-set/counts/1",
        "set": "pilot",
        "set_digest": "abc",
        "reference": "reference run 1",
        "reference_model": MODEL,
        "reference_model_digest": None,
        "model": MODEL,
        "model_digest": None,
        "context_tokens": 8192,
        "passages": 1,
        "guided": ["uccs-oscqr-rsi:14"],
        "reference_guided": [],
        "rows": {"uccs-oscqr-rsi:14": figures},
        "totals": figures,
    }
    assert_counts_only(payload)
    with pytest.raises(PromptSetError):
        assert_counts_only({**payload, "guided": ["Counts: a stated reply time."]})


def test_the_shipped_map_and_pack_agree_on_every_draft() -> None:
    """The RSI map file is where the drafts are written; the pack carries them as written."""
    mapping = yaml.safe_load((REPO / "rubrics" / "maps" / f"{RSI}.yaml").read_text("utf-8"))
    pack = shipped_pack(RSI)
    for code in DRAFTED:
        written = mapping["criteria"][code]["guidance"]
        assert pack.criterion(code).guidance == Guidance(
            lines=tuple(written["lines"]), send=written["send"]
        )


def test_guidance_is_switched_on_exactly_where_the_measurement_says() -> None:
    """The pack sends guidance for the rows ``measurements/87-row-guidance`` decided "on", only."""
    decision = json.loads(
        (REPO / "measurements" / "87-row-guidance" / "decision.json").read_text("utf-8")
    )
    measured_on = sorted(
        row.split(":", 1)[1]
        for row, figures in decision["rows"].items()
        if figures["decision"] == "on"
    )
    assert sorted(shipped_pack(RSI).sent_guidance()) == measured_on
    assert sorted(decision["rows"]) == sorted(f"{RSI}:{code}" for code in DRAFTED)
