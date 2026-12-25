"""The phrase bank: loading it, holding it to its contract, and choosing a variant.

The bank is data — ``phrases.yaml`` beside this module — so the project's voice can be read and
revised by someone who does not write Python. This module is what stops an edit to it from quietly
breaking a promise:

* **Every shape the renderer uses exists, and no other.** :data:`SHAPES` is the renderer's side of
  the contract: the placeholders each shape is handed. A bank missing a shape, or carrying one
  nothing renders, is refused at load.
* **Every variant of a shape uses exactly the shape's placeholders.** Variety is in how a fact is
  introduced, never in which facts are stated. A variant that dropped ``{examined}`` would have
  dropped the count that tells a detector that passed from one that broke (SPEC §11).
* **Every variant passes the register lint** (:mod:`sightline.voice.lint`). A hedged Tier A
  variant fails the load, not a test that somebody might skip.

ROTATION IS A PURE FUNCTION OF A STABLE KEY
-------------------------------------------
:meth:`PhraseBank.variant` picks by hashing the shape name and a key the caller builds from the
criterion's code and the finding's own identity. Never ``random``, never the clock, and never a
counter. A counter is the trap: if the variant chosen for GSOV 4 depended on how many sentences
were rendered before it, fixing one defect in Module 2 would reword unrelated criteria on the next
run and two reviews of the same course could no longer be diffed. ``random.seed(0)`` at import is
the same counter with extra steps. ``tests/test_voice.py`` renders a subset and a superset and
asserts the rows they share are byte-identical.
"""

from __future__ import annotations

import hashlib
import re
import string
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

from ..model import ArtifactKind
from .lint import REGISTERS, Register, Violation, default_register

#: The shipped bank, beside this module.
PHRASES_FILENAME = "phrases.yaml"

#: The fewest variants a sentence shape may carry. Three is the floor below which a 68-row report
#: reads as a form letter.
MIN_VARIANTS = 3

#: Which register a narrative shape is read in. The first three slots state computed aggregates, in
#: the register of Tier A. The fourth lives under ``D`` in the bank, because it states a limit.
NARRATIVE_REGISTER = "A"

#: THE RENDERER'S SIDE OF THE CONTRACT. Shape -> the placeholders it is handed. A bank variant must
#: use exactly these, no more and no fewer.
SHAPES: Mapping[str, frozenset[str]] = {
    name: frozenset(fields)
    for name, fields in {
        "A.clean": ("code", "checks", "examined"),
        "A.findings": ("code", "checks", "examined", "found", "artifacts"),
        "A.findings_partial": ("tags",),
        "A.unreadable": ("code", "checks", "examined", "unreadable", "label"),
        # A row whose only open matter is a file Sightline read no text from (roadmap item 106).
        "A.text_not_read": ("code", "checks", "examined", "files", "label"),
        "A.not_examined": ("code", "names", "label"),
        "A.partial": ("code", "tags", "label"),
        "A.check": ("title", "detector", "examined", "subjects", "found"),
        "A.check_unreadable": ("title", "detector", "examined", "subjects", "found", "unreadable"),
        # The review screen's condensed check line (roadmap item 97).
        "A.check_condensed": ("title", "detector", "examined", "found", "items", "top"),
        "A.check_condensed_unreadable": (
            "title",
            "detector",
            "examined",
            "found",
            "items",
            "top",
            "unreadable",
        ),
        "A.check_not_examined": ("title", "detector", "reason"),
        "A.check_crashed": ("title", "detector"),
        "A.finding": ("place", "observed"),
        "A.finding_source": ("place", "observed", "evidence"),
        # A fact stated beside a satisfied check, naming its place (roadmap item 109).
        "A.stated": ("place", "observed"),
        "A.reading_placeholder": ("label", "hours"),
        "A.reading_calibrated": ("label", "hours"),
        "A.reading_clean": ("label",),
        "B.findings": ("code", "checks", "examined", "found", "artifacts"),
        "B.clean_checks": ("code", "checks", "examined", "label"),
        # A row whose detector locates what the criterion asks for (roadmap item 94).
        "B.located": ("code", "checks", "examined", "located", "places"),
        "B.located_item": ("place", "level", "quote"),
        "B.not_located": ("code", "checks", "examined", "label"),
        "B.quotes": ("code", "passages", "examined", "quotes"),
        "B.quote": ("place", "quote"),
        "B.quotes_none": ("code", "passages", "examined"),
        "B.quotes_none_incomplete": ("code", "unread", "passages", "examined"),
        "B.quotes_incomplete": ("unread", "passages"),
        "B.quotes_no_text": ("code", "examined"),
        "B.quotes_nothing_examined": ("code",),
        "B.quotes_nothing_in_scope": ("code", "scope"),
        "B.quotes_not_run": ("code",),
        # A row's checklist (roadmap item 86), :mod:`sightline.voice.checklist`.
        "B.checklist_quotes": ("quotes", "passages"),
        "B.checklist_none": ("passages",),
        "B.checklist_none_incomplete": ("unread", "passages"),
        "B.checklist_none_scoped": ("passages", "scope"),
        "B.checklist_none_incomplete_scoped": ("unread", "passages", "scope"),
        "B.checklist_not_asked": (),
        "B.checklist_not_read": (),
        "B.quotes_crashed": ("code",),
        "B.quotes_shared": ("reusing", "holding"),
        "B.quotes_shared_template": ("reusing", "holding"),
        # A row that stopped once evidence was in enough places (roadmap item 101).
        "B.quotes_stopped": ("places", "not_asked"),
        "B.quotes_stopped_per_module": ("places", "modules", "not_asked"),
        "B.files_not_asked": ("files", "names"),
        "C.question": ("code", "quotes", "artifacts", "distribution"),
        "C.question_none": ("code", "passages", "examined"),
        "C.question_none_incomplete": ("code", "unread", "passages", "examined"),
        "C.question_checks": ("code", "checks", "examined", "found", "unreadable_count"),
        "C.question_incomplete": ("unread", "passages"),
        "C.question_no_text": ("code", "examined"),
        "C.question_nothing_examined": ("code",),
        "C.question_nothing_in_scope": ("code", "scope"),
        "C.question_not_run": ("code",),
        "C.question_crashed": ("code",),
        # A file whose text Sightline could not read, asked of the reviewer (roadmap item 106).
        "C.question_file_text": ("place", "reason"),
        "D.limit": ("code", "label"),
        "D.not_yet_implemented": ("code", "tags"),
        "D.no_deterministic_coverage": ("code",),
        "D.unresolved": ("code", "tags"),
        "D.held": ("label",),
        "D.checklist_not_run": ("tag",),
        "D.checklist_no_detector": ("tag",),
        "D.checklist_unknown_tag": ("tag",),
        "D.narrative_not_yet_implemented": ("rows", "codes"),
        "D.narrative_unbound": ("rows", "codes"),
        "D.narrative_not_gathered": ("rows", "codes"),
        "D.narrative_judgement": ("rows", "codes"),
        "D.narrative_out_of_scope": ("rows", "codes"),
        "D.narrative_unread": ("rows", "codes"),
        "D.narrative_crashed": ("checks", "names"),
        "D.narrative_evidence_crashed": ("rows", "codes"),
        "D.narrative_limits_none": (),
        "narrative.strong": ("rows", "label", "items"),
        "narrative.strong_none": ("label",),
        "narrative.work": ("rows", "groups"),
        "narrative.work_none": (),
        "narrative.first": ("items",),
        "narrative.first_none": (),
    }.items()
}

#: Fixed fragments. Same rule: exactly these placeholders.
FORMATS: Mapping[str, frozenset[str]] = {
    name: frozenset(fields)
    for name, fields in {
        "place": ("title",),
        "place_within": ("title", "within"),
        "place_line": ("title", "line"),
        "place_within_line": ("title", "within", "line"),
        "list_separator": (),
        "scope_examined": ("examined", "parts"),
        "kind_count": ("quotes", "artifacts"),
        "strong_item": ("code", "examined"),
        "work_group": ("label", "codes"),
        "work_separator": (),
        "first_item": ("code", "priority", "label"),
        "no_priority": (),
        "heading_strong": (),
        "heading_work": (),
        "heading_first": (),
        "heading_limits": (),
        "effort_placeholder": ("hours",),
        "effort_calibrated": ("hours",),
        "near_boundary": ("hours", "distance", "below", "above", "threshold", "margin"),
        "action_plan_more": ("lines", "code"),
        "passage_count": ("passages", "places", "items"),
        "passage_group": ("quote", "places"),
        "passage_group_aside": ("quote", "places", "aside"),
        "passage_aside_numbers": (),
        "passage_aside_form": (),
        "passage_aside_both": (),
        "passage_line": ("group", "places"),
        "passage_more": ("passages", "places", "workbook"),
        "evidence_more": ("passages", "code", "places"),
        "agreement_range": ("low", "high", "pairs", "courses"),
        "agreement_scope": ("courses", "majors", "instances"),
        "agreement_pair": ("passes", "rated", "identical"),
        "agreement_disagreements": ("disagreements", "at_lowest"),
        "agreement_limit_small_sample": ("courses",),
        "agreement_limit_major_boundary": ("majors", "instances"),
        "agreement_limit_pairings_differ": ("pairs",),
        "agreement_source": ("measured", "courses", "instrument", "instances"),
        "near_boundary_legend": ("between", "lowest", "at_lowest", "disagreements"),
        "near_boundary_legend_level": ("between", "lowest", "at_lowest", "disagreements"),
        "near_boundary_fact": ("marker",),
        "report_title": ("course", "instrument"),
        "report_instrument": ("instrument", "version"),
        "report_opened": ("date",),
        "report_about": ("instrument",),
        "report_full_heading": ("title",),
        "report_compact_intro": ("workbook",),
        "report_running": ("course", "instrument"),
        "report_proposed_reading": ("label",),
        "report_reviewer_reading": ("label",),
        "report_does_intro": ("label", "workbook"),
        "review_unresolved_count": ("questions",),
        "review_jump": ("code", "title"),
        "review_recorded": ("rating", "reviewer", "date"),
        "review_note": ("note",),
        "review_records_as": ("reviewer",),
        "review_saved": ("code", "rating"),
        "review_choose_question": ("code",),
        "review_shown": ("rows",),
        "review_previous": ("title",),
        "review_next": ("title",),
        "review_minutes_recorded": ("minutes", "reviewer", "date"),
        "review_minutes_saved": ("minutes",),
        "checklist_cites": ("cites",),
        "checklist_tag": ("tag",),
        "checklist_question": ("question",),
        "checklist_more": ("lines", "code"),
        "howto_source": ("url",),
        # The evidence summary and the condensed screen (roadmap item 97).
        "report_summary_saved": ("text",),
        "summary_saved_by": ("reviewer", "date"),
        "summary_saved": ("code",),
        "summary_refused": ("code", "reason"),
        "summary_failed": ("code",),
        "summary_reason_count": ("value",),
        "summary_reason_long": ("value",),
        "summary_reason_empty": ("sentence",),
        "summary_reason_no_source": ("sentence",),
        "summary_reason_unknown_source": ("sentence", "value"),
        "summary_reason_id_in_text": ("sentence", "value"),
        "summary_reason_other_place": ("sentence", "value"),
        "summary_reason_number": ("sentence", "value"),
        "summary_reason_quote": ("sentence",),
        "summary_reason_rating": ("sentence", "value"),
        "summary_reason_register": ("sentence",),
        "summary_reason_stale": (),
        # Revision suggestions (roadmap item 98).
        "suggestions_pending": ("code",),
        "suggestions_running": ("code",),
        "suggestions_refused": ("code", "reason"),
        "suggestions_failed": ("code", "detail"),
        "suggestions_none_drafted": ("code",),
        "suggestions_not_drafted": ("code",),
        "suggestions_deleted": ("count",),
        "suggestion_accepted_by": ("reviewer", "date"),
        "suggestion_edited_by": ("reviewer", "date"),
        "suggestion_deleted_by": ("reviewer", "date"),
        "suggestion_saved": ("code",),
        "report_suggestion": ("text",),
        "report_suggestion_optional": ("text",),
        "condensed_item": ("title", "count"),
        "review_examples": ("shown",),
        "review_examples_full": ("workbook",),
        # The course colour (roadmap item 96) and the Not Applicable warning on a row.
        "colour_intro": ("not_applicable",),
        "colour_rule": ("major", "moderate", "red_share", "yellow_share"),
        "colour_counts": ("major_count", "rated", "major", "moderate_count", "moderate"),
        "colour_excluded": ("not_applicable", "codes"),
        "colour_excluded_none": ("not_applicable",),
        "colour_pending": ("unrated", "codes"),
        "colour_all_excluded": ("not_applicable",),
        "review_na_proposed": ("not_applicable",),
        "review_na_recorded": ("not_applicable",),
        # The two PDFs (roadmap item 99): the evidence report's title, and the course report's
        # words. register.yaml's `course_report` list is read in every course report entry.
        "evidence_report_title": ("course", "instrument"),
        "course_report_title": ("course", "instrument"),
        "course_report_running": ("course", "instrument"),
        "course_report_colour_intro": ("not_applicable",),
        "course_report_proposal": ("label",),
        "course_report_rating": ("label",),
        "course_report_comment": ("text",),
        "course_report_summary": ("text",),
        "course_report_revision_head": ("code", "label"),
        "course_report_revisions_intro": ("label",),
        "course_report_strengths_intro": ("label",),
        "course_report_strengths_none": ("label",),
        "course_report_enhancement": ("text",),
    }.items()
}

#: Fixed words with no placeholders: a tabular surface's sheet names, column headers and the
#: values of its categorical columns (roadmap item 13). A header is exactly where "Score" or
#: "Overall" would slip in because it "isn't prose", so each one is a bank entry, in a register,
#: linted at load.
LABELS: frozenset[str] = frozenset(
    {
        "sheet_criteria",
        "sheet_action_plan",
        "col_category",
        "col_code",
        "col_criterion",
        "col_priority",
        "col_determinacy",
        "col_coverage",
        "col_rating",
        "col_effort",
        "col_near_boundary",
        "col_evidence",
        "col_action_plan",
        "col_link",
        "col_link_kind",
        "tier_A",
        "tier_B",
        "tier_C",
        "tier_D",
        "coverage_deterministic",
        "coverage_not_yet_implemented",
        "coverage_no_deterministic_coverage",
        "effort_none",
        "near_none",
        "near_not_banded",
        "action_none",
        "link_item",
        "link_search",
        "link_none",
        "report_about_heading",
        "report_summary_heading",
        "report_summary_intro",
        "report_summary_question",
        "report_plan_heading",
        "report_plan_intro",
        "report_plan_none",
        "report_plan_course",
        "report_plan_edit",
        "report_col_located",
        "report_col_where",
        "report_compact_heading",
        "report_narrative_heading",
        "report_block_A",
        "report_block_B",
        "report_block_C",
        "report_block_D",
        "report_reading_question",
        "report_no_check_ran",
        "report_not_gathered",
        "report_nothing_to_link",
        "col_reviewer_rating",
        "reviewer_none",
        "report_reviewer_intro",
        "report_does_heading",
        "report_does_no_quote",
        "review_lede",
        "review_index_heading",
        "review_index_intro",
        "review_col_unresolved",
        "review_jump_none",
        "review_export_heading",
        "review_export_intro",
        "review_export_button",
        "review_exported",
        "review_export_files",
        "review_minutes_heading",
        "review_minutes_intro",
        "review_minutes_field",
        "review_minutes_submit",
        "review_minutes_none",
        "review_sort",
        "review_sort_instrument",
        "review_sort_severity",
        "review_filter_reading",
        "review_filter_tier",
        "review_filter_any",
        "review_filter_unresolved",
        "review_apply",
        "review_rows_none",
        "checklist_heading",
        "checklist_intro",
        "col_checklist",
        "checklist_none",
        "review_back",
        "review_unresolved",
        "review_form_rating",
        "review_form_note",
        "review_form_submit",
        "summary_heading",
        "summary_drafted",
        "summary_not_drafted",
        "summary_none",
        "summary_edit",
        "summary_edit_hint",
        "summary_edit_submit",
        "summary_cites",
        # Revision suggestions (roadmap item 98).
        "suggestions_heading",
        "suggestions_label",
        "suggestion_optional",
        "suggestion_concerns",
        "suggestion_accept",
        "suggestion_edit",
        "suggestion_edit_submit",
        "suggestion_delete",
        "suggestions_stale_heading",
        "suggestions_stale_hint",
        "suggestion_reason_count",
        "suggestion_reason_long",
        "suggestion_reason_empty",
        "suggestion_reason_no_place",
        "suggestion_reason_unknown_place",
        "suggestion_reason_unnamed",
        "suggestion_reason_id_in_text",
        "suggestion_reason_number",
        "suggestion_reason_quote",
        "suggestion_reason_rating",
        "suggestion_reason_register",
        "review_form_hint_question",
        "review_form_hint_proposal",
        "review_needs_reviewer",
        "review_settings_link",
        "review_unknown_course",
        "agreement_heading",
        "report_howto_heading",
        "report_howto_intro",
        "report_howto_source",
        "report_howto_codes",
        "col_how_to_fix",
        "howto_none",
        "colour_heading",
        "colour_red",
        "colour_yellow",
        "colour_green",
        # The two PDFs (roadmap item 99).
        "evidence_report_kind",
        "course_report_kind",
        "course_report_criteria_heading",
        "course_report_no_proposal",
        "course_report_revisions_heading",
        "course_report_revisions_none",
        "course_report_strengths_heading",
    }
)

#: How many sentences a how-to may run to (roadmap item 91): one to three plain sentences.
FIX_MAX_SENTENCES = 3

#: How many sources one how-to may cite.
FIX_MAX_SOURCES = 3

#: A detector id, as the registry names it.
_DETECTOR_ID = re.compile(r"^D\d{2}$")

#: A cited source: an ``https`` URL with a host, no whitespace and nothing a cell or a PDF link
#: would have to escape.
_SOURCE_URL = re.compile(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/[^\s\"'<>]*)?$")

#: Where one sentence ends and the next begins, in a how-to.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=\S)")


@dataclass(frozen=True, slots=True)
class FixHowTo:
    """How to make one check's kind of fix in Canvas (roadmap item 91).

    Written by a person from the pages it cites and approved by the operator before it was
    committed; never composed at review time. The text is Sightline's own words and is linted in
    its register; the sources are URLs, printed as they are.
    """

    register: str
    text: str
    sources: tuple[str, ...]


#: The nouns the renderer counts with.
NOUNS: frozenset[str] = frozenset(
    {
        "artifact",
        "criterion",
        "rated_criterion",
        "canvas_item",
        "check",
        "distinct_passage",
        "further_passage",
        "item",
        "item_of_interest",
        "observation",
        "passage",
        "place",
        "question",
        "quote",
        "row",
        "unreadable",
    }
)

_FORMATTER = string.Formatter()


class PhraseBankError(ValueError):
    """The bank breaks its contract or its register. Raised at load time, naming every problem."""

    def __init__(self, origin: str, problems: list[str]) -> None:
        self.origin = origin
        self.problems = tuple(problems)
        listed = "\n  ".join(problems)
        super().__init__(f"{origin}: {len(problems)} problem(s)\n  {listed}")


def placeholders(template: str) -> frozenset[str]:
    """The ``{names}`` a template uses. A positional ``{}`` or a format spec is not allowed."""
    names: set[str] = set()
    for _, name, spec, conversion in _FORMATTER.parse(template):
        if name is None:
            continue
        if not name or not name.isidentifier() or spec or conversion:
            raise ValueError(f"placeholder {{{name}}} must be a bare {{name}}")
        names.add(name)
    return frozenset(names)


def register_of(shape: str) -> str:
    """The register a shape is read in: its tier, or Tier A's for the narrative."""
    head = shape.split(".", 1)[0]
    return NARRATIVE_REGISTER if head == "narrative" else head


def choose(count: int, shape: str, key: str) -> int:
    """Which of ``count`` variants a sentence uses. A pure function of ``shape`` and ``key``."""
    if count <= 0:
        raise ValueError("no variants to choose from")
    digest = hashlib.sha256(f"{shape}\x1f{key}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % count


@dataclass(frozen=True, kw_only=True, slots=True)
class PhraseBank:
    """The loaded bank. Immutable; one per process is plenty."""

    shapes: Mapping[str, tuple[str, ...]]
    formats: Mapping[str, tuple[str, str]]
    nouns: Mapping[str, tuple[str, str]]
    kinds: Mapping[str, tuple[str, str]]
    #: Label name -> ``(register, text)``. See :data:`LABELS`.
    labels: Mapping[str, tuple[str, str]] = field(default_factory=dict)
    #: Detector id -> how to make its kind of fix in Canvas. A detector with no entry has none, and
    #: every surface prints nothing for it rather than a generic line (roadmap item 91).
    fixes: Mapping[str, FixHowTo] = field(default_factory=dict)

    def variant(self, shape: str, key: str) -> str:
        variants = self.shapes[shape]
        return variants[choose(len(variants), shape, key)]

    def fmt(self, name: str) -> tuple[str, str]:
        """``(register, template)`` for a fixed fragment."""
        return self.formats[name]

    def label(self, name: str) -> tuple[str, str]:
        """``(register, text)`` for a fixed label."""
        return self.labels[name]

    def fix(self, detector: str) -> FixHowTo | None:
        """The how-to for ``detector``'s fixes, or ``None`` when the bank holds none for it."""
        return self.fixes.get(detector)

    def noun(self, name: str, count: int) -> str:
        singular, plural = self.nouns[name]
        return singular if count == 1 else plural

    def kind(self, kind: str, count: int) -> str:
        singular, plural = self.kinds[kind]
        return singular if count == 1 else plural


def _pair(value: Any, where: str, problems: list[str]) -> tuple[str, str] | None:
    if (
        isinstance(value, list)
        and len(value) == 2
        and all(isinstance(item, str) and item for item in value)
    ):
        return value[0], value[1]
    problems.append(f"{where} must be [singular, plural]")
    return None


def parse_bank(
    payload: Any,
    *,
    origin: str = PHRASES_FILENAME,
    register: Register | None = None,
    shapes: Mapping[str, frozenset[str]] = SHAPES,
    formats: Mapping[str, frozenset[str]] = FORMATS,
    labels: frozenset[str] = LABELS,
) -> PhraseBank:
    """Build a bank from parsed YAML, or raise :class:`PhraseBankError` listing every problem."""
    rules = register or default_register()
    problems: list[str] = []
    if not isinstance(payload, Mapping):
        raise PhraseBankError(origin, ["the top level must be a mapping"])

    found: dict[str, tuple[str, ...]] = {}
    for head in (*REGISTERS, "narrative"):
        section = payload.get(head)
        if not isinstance(section, Mapping):
            problems.append(f"section {head!r} is missing or is not a mapping")
            continue
        for name, variants in section.items():
            shape = f"{head}.{name}"
            if not isinstance(variants, list) or not all(isinstance(v, str) for v in variants):
                problems.append(f"{shape} must be a list of strings")
                continue
            found[shape] = tuple(variants)

    for shape in sorted(set(shapes) - set(found)):
        problems.append(f"{shape} is missing: the renderer uses it")
    for shape in sorted(set(found) - set(shapes)):
        problems.append(f"{shape} is not a shape the renderer uses")

    for shape, variants in sorted(found.items()):
        expected = shapes.get(shape)
        if expected is None:
            continue
        if len(variants) < MIN_VARIANTS:
            problems.append(f"{shape} has {len(variants)} variant(s); at least {MIN_VARIANTS}")
        if len(set(variants)) != len(variants):
            problems.append(f"{shape} repeats a variant")
        for index, template in enumerate(variants):
            where = f"{origin} {shape}[{index}]"
            try:
                used = placeholders(template)
            except ValueError as exc:
                problems.append(f"{where}: {exc}")
                continue
            if used != expected:
                missing = ", ".join(sorted(expected - used)) or "none"
                extra = ", ".join(sorted(used - expected)) or "none"
                problems.append(
                    f"{where}: placeholders differ from the shape's (missing: {missing}; "
                    f"not handed to this shape: {extra})"
                )
            problems.extend(
                violation.line()
                for violation in rules.lint_template(
                    template, register_of(shape), where=where, shape=shape, sentence=True
                )
            )

    fixed: dict[str, tuple[str, str]] = {}
    raw_formats = payload.get("formats")
    if not isinstance(raw_formats, Mapping):
        problems.append("section 'formats' is missing or is not a mapping")
        raw_formats = {}
    for name in sorted(set(formats) - set(raw_formats)):
        problems.append(f"formats.{name} is missing: the renderer uses it")
    for name in sorted(set(raw_formats) - set(formats)):
        problems.append(f"formats.{name} is not a format the renderer uses")
    for name, entry in sorted(raw_formats.items()):
        where = f"{origin} formats.{name}"
        if (
            not isinstance(entry, Mapping)
            or entry.get("register") not in REGISTERS
            or not isinstance(entry.get("text"), str)
        ):
            problems.append(f"{where} must be {{register: A|B|C|D, text: ...}}")
            continue
        template = entry["text"]
        if name in formats:
            try:
                used = placeholders(template)
            except ValueError as exc:
                problems.append(f"{where}: {exc}")
                continue
            if used != formats[name]:
                problems.append(f"{where}: placeholders differ from the format's")
        problems.extend(
            violation.line()
            for violation in rules.lint_template(
                template, entry["register"], where=where, shape=f"formats.{name}", sentence=False
            )
        )
        fixed[name] = (entry["register"], template)

    nouns: dict[str, tuple[str, str]] = {}
    raw_nouns = payload.get("nouns") if isinstance(payload.get("nouns"), Mapping) else {}
    for name in sorted(NOUNS - set(raw_nouns)):
        problems.append(f"nouns.{name} is missing: the renderer counts with it")
    for name, value in sorted(raw_nouns.items()):
        pair = _pair(value, f"nouns.{name}", problems)
        if pair is not None:
            nouns[name] = pair
            for word in pair:
                problems.extend(
                    violation.line()
                    for violation in rules.lint(
                        word, "A", where=f"{origin} nouns.{name}", sentence=False
                    )
                )

    kinds: dict[str, tuple[str, str]] = {}
    raw_kinds = payload.get("kinds") if isinstance(payload.get("kinds"), Mapping) else {}
    for kind in sorted({member.value for member in ArtifactKind} - set(raw_kinds)):
        problems.append(f"kinds.{kind} is missing: every artifact kind needs a name")
    for name, value in sorted(raw_kinds.items()):
        pair = _pair(value, f"kinds.{name}", problems)
        if pair is not None:
            kinds[name] = pair

    named: dict[str, tuple[str, str]] = {}
    raw_labels = payload.get("labels")
    if not isinstance(raw_labels, Mapping):
        problems.append("section 'labels' is missing or is not a mapping")
        raw_labels = {}
    for name in sorted(labels - set(raw_labels)):
        problems.append(f"labels.{name} is missing: a surface uses it")
    for name in sorted(set(raw_labels) - labels):
        problems.append(f"labels.{name} is not a label any surface uses")
    for name, entry in sorted(raw_labels.items()):
        where = f"{origin} labels.{name}"
        if (
            not isinstance(entry, Mapping)
            or entry.get("register") not in REGISTERS
            or not isinstance(entry.get("text"), str)
            or not entry["text"].strip()
        ):
            problems.append(f"{where} must be {{register: A|B|C|D, text: <non-empty>}}")
            continue
        try:
            used = placeholders(entry["text"])
        except ValueError as exc:
            problems.append(f"{where}: {exc}")
            continue
        if used:
            problems.append(f"{where}: a label takes no placeholders; use a format")
            continue
        problems.extend(
            violation.line()
            for violation in rules.lint(
                entry["text"],
                entry["register"],
                where=where,
                shape=f"labels.{name}",
                sentence=False,
            )
        )
        named[name] = (entry["register"], entry["text"])

    fixes = _parse_fixes(payload.get("fixes"), origin, rules, problems)

    if problems:
        raise PhraseBankError(origin, problems)
    return PhraseBank(
        shapes=found, formats=fixed, nouns=nouns, kinds=kinds, labels=named, fixes=fixes
    )


def _parse_fixes(
    raw: Any, origin: str, rules: Register, problems: list[str]
) -> dict[str, FixHowTo]:
    """The ``fixes`` section: detector id -> ``{register, text, sources}``, each held to its rules.

    The section must be present (it may be empty). Each entry is one to
    :data:`FIX_MAX_SENTENCES` sentences with no placeholders, passes the register lint in its
    register, and cites one to :data:`FIX_MAX_SOURCES` ``https`` URLs.
    """
    out: dict[str, FixHowTo] = {}
    if not isinstance(raw, Mapping):
        problems.append("section 'fixes' is missing or is not a mapping")
        return out
    for name, entry in sorted(raw.items(), key=lambda item: str(item[0])):
        where = f"{origin} fixes.{name}"
        if not isinstance(name, str) or not _DETECTOR_ID.match(name):
            problems.append(f"{where}: the key must be a detector id such as D21")
            continue
        if (
            not isinstance(entry, Mapping)
            or set(entry) != {"register", "text", "sources"}
            or entry.get("register") not in REGISTERS
            or not isinstance(entry.get("text"), str)
            or not entry["text"].strip()
            or not isinstance(entry.get("sources"), list)
        ):
            problems.append(
                f"{where} must be {{register: A|B|C|D, text: <non-empty>, sources: [<url>, ...]}}"
            )
            continue
        text = entry["text"].strip()
        try:
            used = placeholders(text)
        except ValueError as exc:
            problems.append(f"{where}: {exc}")
            continue
        if used:
            problems.append(f"{where}: a how-to takes no placeholders")
            continue
        sentences = _SENTENCE_END.split(text)
        if len(sentences) > FIX_MAX_SENTENCES or not text.endswith("."):
            problems.append(
                f"{where}: one to {FIX_MAX_SENTENCES} sentences, each ending in a full stop "
                f"(found {len(sentences)})"
            )
        sources = entry["sources"]
        if not 1 <= len(sources) <= FIX_MAX_SOURCES:
            problems.append(f"{where}: cite one to {FIX_MAX_SOURCES} sources")
        bad = [s for s in sources if not isinstance(s, str) or not _SOURCE_URL.match(s)]
        if bad:
            problems.append(f"{where}: a source must be an https URL: {bad!r}")
        if len(set(sources)) != len(sources):
            problems.append(f"{where}: a source is cited twice")
        problems.extend(
            violation.line()
            for violation in rules.lint(
                text, entry["register"], where=where, shape=f"fixes.{name}", sentence=True
            )
        )
        out[name] = FixHowTo(register=entry["register"], text=text, sources=tuple(sources))
    return out


def lint_bank(
    payload: Any, *, register: Register | None = None, origin: str = "bank"
) -> list[Violation]:
    """Every register violation in a bank-shaped mapping, **without** the structural checks.

    For a fragment of a bank — the suite's planted phrases — where the contract with the renderer
    is not the thing under test. Reads the four tier sections and ``narrative``.
    """
    rules = register or default_register()
    out: list[Violation] = []
    if not isinstance(payload, Mapping):
        return out
    for head in (*REGISTERS, "narrative"):
        section = payload.get(head) or {}
        for name, variants in section.items():
            shape = f"{head}.{name}"
            for index, template in enumerate(variants or ()):
                out.extend(
                    rules.lint_template(
                        template,
                        register_of(shape),
                        where=f"{origin} {shape}[{index}]",
                        shape=shape,
                        sentence=True,
                    )
                )
    return out


def load_bank(path: Path | str | None = None, *, register: Register | None = None) -> PhraseBank:
    """The bank at ``path``, or the shipped one. Refused whole if any part of it breaks a rule."""
    if path is None and register is None:
        return default_bank()
    if path is None:
        text = resources.files(__package__).joinpath(PHRASES_FILENAME).read_text(encoding="utf-8")
        origin = PHRASES_FILENAME
    else:
        text = Path(path).read_text(encoding="utf-8")
        origin = str(path)
    return parse_bank(yaml.safe_load(text), origin=origin, register=register)


@cache
def default_bank() -> PhraseBank:
    """The shipped bank, loaded and checked once."""
    text = resources.files(__package__).joinpath(PHRASES_FILENAME).read_text(encoding="utf-8")
    return parse_bank(yaml.safe_load(text))


__all__ = [
    "FORMATS",
    "LABELS",
    "MIN_VARIANTS",
    "NOUNS",
    "SHAPES",
    "FIX_MAX_SENTENCES",
    "FIX_MAX_SOURCES",
    "FixHowTo",
    "PhraseBank",
    "PhraseBankError",
    "choose",
    "default_bank",
    "lint_bank",
    "load_bank",
    "parse_bank",
    "placeholders",
    "register_of",
]
