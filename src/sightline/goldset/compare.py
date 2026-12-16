"""The gold set's comparison (roadmap item 88): machine proposals against a reviewer's ratings.

The operator reviews a few pilot courses by hand on the review screen (``docs/GOLD-SET.md``):
every row rated, a note where the review pass missed something or over-reached, and the minutes
the review took. This module reads those records **in place**, beside the review file each course's
run saved, and reduces them to counts. It is the yardstick items 12b, 52, 66, 75 and 86 measure
against; it is not a score of Sightline, of a course or of anybody (SPEC §01, §11), and nothing in
it adds counts up into one.

**Counts and row codes only.** The review file holds verbatim course text (quotes, titles, a
course name) and a note can hold anything a reviewer typed. None of it is copied into the report:
a row contributes booleans and ratings, the course is ``course 1``, ``course 2``… in the order
given, and :func:`assert_counts_only` refuses a report with a field it does not know or a string
where a count belongs before anything is printed.

**What is compared, per reviewed row** (a row with a recorded rating; the latest record wins, as on
the review screen):

* the proposal the record retained against the reviewer's rating, as exactly one of
  :data:`OUTCOMES` (the band scale is Sufficiently Present, Minor, Moderate, Major; No Response and
  Not Applicable are not on it, so a difference involving either is its own outcome);
* whether the review pass located anything for the row (a detector finding or a verified quote:
  ``machine_evidence``) against the reviewer's note, read for the checklist's two tags only:
  a note starting ``Missed:`` (the pass did not locate something the reviewer counted) or
  ``Over-reached:`` (it located or proposed something the reviewer did not count). Nothing else of a
  note is read.

A course with **no recorded rating** is refused: there is nothing to compare, and a zero-row
comparison would read as agreement.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ..paths import DataPaths
from ..report.loader import ReviewFileError, review_path
from ..rubric.overrides import latest_overrides
from ..rubric.states import Rating
from ..store import RunStore

FORMAT = "sightline-gold-set-comparison-1"

#: Where each rating sits on the band scale. No Response and Not Applicable are not on it.
SCALE: Mapping[str, int] = {
    Rating.SUFFICIENTLY_PRESENT.value: 0,
    Rating.MINOR.value: 1,
    Rating.MODERATE.value: 2,
    Rating.MAJOR.value: 3,
}

#: Exactly one of these per reviewed row; together they sum to ``reviewed``.
OUTCOMES: tuple[str, ...] = (
    # The reviewer recorded the proposal (a confirmation counts: SPEC §09, item 16).
    "agree",
    # Both on the band scale, one step apart.
    "one_band",
    # Both on the band scale, two or more steps apart.
    "more_than_one_band",
    # The pass left the row at No Response and the reviewer rated it (anything but No Response).
    "no_response_rated",
    # The pass proposed something other than No Response and the reviewer recorded No Response.
    "reviewer_no_response",
    # Every other difference: one side Not Applicable, the other on the band scale.
    "not_applicable_differs",
)

#: The evidence-against-notes figures, per reviewed row.
NOTE_FIGURES: tuple[str, ...] = (
    # The pass located something for the row: a detector finding or a verified quote.
    "machine_evidence",
    # The reviewer left a note of any kind.
    "noted",
    # The note starts with the ``Missed:`` tag.
    "noted_missed",
    # The note starts with the ``Over-reached:`` tag.
    "noted_over_reached",
    # A ``Missed:`` note on a row the pass located nothing for.
    "missed_without_evidence",
)

FIGURES: tuple[str, ...] = ("reviewed", *OUTCOMES, *NOTE_FIGURES)

TIERS: tuple[str, ...] = ("A", "B", "C", "D")

COURSE_FIGURES: tuple[str, ...] = ("rows", "reviewed", "unrated", "agree", "minutes")

#: The note tags, lower-cased, and the figure each one counts under.
NOTE_TAGS: Mapping[str, str] = {
    "missed:": "noted_missed",
    "over-reached:": "noted_over_reached",
    "overreached:": "noted_over_reached",
}

_ROW_KEY = re.compile(r"\A[a-z0-9-]{1,64}:[A-Z]{0,5} ?\d{1,3}\Z")
_PACK = re.compile(r"\A[a-z0-9-]{1,64}\Z")
_COURSE = re.compile(r"\Acourse \d{1,3}\Z")


class GoldSetError(ValueError):
    """A comparison that cannot be made, or a report that is not counts only."""


@dataclass(frozen=True, slots=True)
class ReviewedRow:
    """One row of one course: what the pass did, and what the reviewer recorded, as facts only."""

    key: str
    tier: str
    machine_evidence: bool
    #: ``None`` when nobody recorded a rating for the row.
    machine_rating: str | None
    human_rating: str | None
    #: The figure the note's tag counts under, ``"noted"`` for an untagged note, or ``None``.
    note_tag: str | None


@dataclass(frozen=True, slots=True)
class CourseReview:
    """One course's rows and the minutes its review took, labelled by position, never by name."""

    label: str
    pack_id: str
    rows: tuple[ReviewedRow, ...]
    minutes: int | None

    @property
    def reviewed(self) -> int:
        return sum(row.human_rating is not None for row in self.rows)


def note_tag(note: str | None) -> str | None:
    """The figure a note counts under: its tag's, ``"noted"`` for any other note, else ``None``."""
    if note is None or not note.strip():
        return None
    head = note.strip().lower()
    for tag, figure in NOTE_TAGS.items():
        if head.startswith(tag):
            return figure
    return "noted"


def outcome(machine: str, human: str) -> str:
    """Which one of :data:`OUTCOMES` a proposal and a reviewer's rating make."""
    for value in (machine, human):
        if value not in {rating.value for rating in Rating}:
            raise GoldSetError(f"{value!r} is not a rating name")
    if machine == human:
        return "agree"
    if machine in SCALE and human in SCALE:
        return "one_band" if abs(SCALE[machine] - SCALE[human]) == 1 else "more_than_one_band"
    if machine == Rating.NO_RESPONSE.value:
        return "no_response_rated"
    if human == Rating.NO_RESPONSE.value:
        return "reviewer_no_response"
    return "not_applicable_differs"


def _evidence_by_code(review: Mapping[str, Any]) -> dict[str, bool]:
    located: dict[str, bool] = {}
    for row in review["projection"].get("rows", ()):
        findings = sum(
            len(contribution.get("findings") or ())
            for contribution in row.get("contributions") or ()
        )
        located[str(row["code"])] = findings > 0
    extraction = review.get("extraction") or {}
    for row in extraction.get("rows") or ():
        code = str(row.get("criterion"))
        quotes = len((row.get("result") or {}).get("evidence") or ())
        located[code] = located.get(code, False) or quotes > 0
    return located


def read_course(store: RunStore, paths: DataPaths, course_id: str, *, label: str) -> CourseReview:
    """One course's review file and recorded ratings, as :class:`CourseReview`. Reads only.

    Refuses a course the store does not know, one with no review file, and one nobody recorded a
    rating for.
    """
    try:
        text = review_path(paths, store, course_id).read_text(encoding="utf-8")
    except KeyError as exc:
        raise GoldSetError(f"{label} is not a course in this run store.") from exc
    except ReviewFileError as exc:
        raise GoldSetError(f"{label} has no review file to compare against.") from exc
    review = json.loads(text)
    projection = review.get("projection") or {}
    pack_id = str(projection.get("pack_id", ""))
    if not _PACK.match(pack_id):
        raise GoldSetError(f"{label}'s review file names no rubric pack.")
    records = latest_overrides(store, course_id)
    if not records:
        raise GoldSetError(
            f"{label} has no recorded ratings, so there is nothing to compare. Rate every row on "
            "its review screen first (docs/GOLD-SET.md)."
        )
    located = _evidence_by_code(review)
    codes = [str(row["code"]) for row in projection.get("rows", ())]
    unknown = sorted(set(records) - set(codes))
    if unknown:
        raise GoldSetError(
            f"{label} has {len(unknown)} recorded rating(s) for rows its review file does not "
            "have; the records and the review do not belong together."
        )
    rows = []
    for row in projection.get("rows", ()):
        code = str(row["code"])
        key = f"{pack_id}:{code}"
        if not _ROW_KEY.match(key):
            raise GoldSetError(f"{label} has a row code the report cannot carry.")
        record = records.get(code)
        rows.append(
            ReviewedRow(
                key=key,
                tier=str(row["tier"]),
                machine_evidence=located.get(code, False),
                machine_rating=record.machine_rating if record else None,
                human_rating=record.human_rating if record else None,
                note_tag=note_tag(record.note) if record else None,
            )
        )
    latest = store.latest_review_minutes(course_id)
    return CourseReview(
        label=label,
        pack_id=pack_id,
        rows=tuple(rows),
        minutes=latest.minutes if latest is not None else None,
    )


def _empty() -> dict[str, int]:
    return dict.fromkeys(FIGURES, 0)


def _add(figures: dict[str, int], row: ReviewedRow) -> None:
    assert row.machine_rating is not None and row.human_rating is not None
    figures["reviewed"] += 1
    figures[outcome(row.machine_rating, row.human_rating)] += 1
    figures["machine_evidence"] += row.machine_evidence
    if row.note_tag is not None:
        figures["noted"] += 1
        if row.note_tag != "noted":
            figures[row.note_tag] += 1
        if row.note_tag == "noted_missed" and not row.machine_evidence:
            figures["missed_without_evidence"] += 1


def compare(courses: Sequence[CourseReview]) -> dict[str, Any]:
    """The counts-only report over reviewed courses; refuses none, or a course with no rating."""
    if not courses:
        raise GoldSetError("Name at least one reviewed course.")
    rows: dict[str, dict[str, Any]] = {}
    tiers = {tier: _empty() for tier in TIERS}
    totals = _empty()
    lines = []
    for course in courses:
        if course.reviewed == 0:
            raise GoldSetError(f"{course.label} has no recorded ratings.")
        agree = 0
        for row in course.rows:
            if row.human_rating is None:
                continue
            if row.tier not in tiers:
                raise GoldSetError(f"{course.label} has a row of an unknown tier.")
            entry = rows.setdefault(row.key, {"tier": row.tier, **_empty()})
            if entry["tier"] != row.tier:
                raise GoldSetError(f"{row.key} has a different tier in {course.label}.")
            for figures in (entry, tiers[row.tier], totals):
                _add(figures, row)
            agree += outcome(row.machine_rating or "", row.human_rating) == "agree"
        lines.append(
            {
                "course": course.label,
                "pack_id": course.pack_id,
                "rows": len(course.rows),
                "reviewed": course.reviewed,
                "unrated": len(course.rows) - course.reviewed,
                "agree": agree,
                "minutes": course.minutes,
            }
        )
    payload = {
        "format": FORMAT,
        "courses": lines,
        "rows": dict(sorted(rows.items(), key=lambda item: _row_order(item[0]))),
        "tiers": tiers,
        "totals": totals,
    }
    assert_counts_only(payload)
    return payload


def _row_order(key: str) -> tuple[str, str, int]:
    pack, _, code = key.partition(":")
    prefix, _, number = code.rpartition(" ")
    return (pack, prefix, int(number or code))


def _count(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def assert_counts_only(payload: Mapping[str, Any]) -> None:
    """Refuse a report holding anything but row codes, pack ids, course labels and counts.

    The report is what may leave the pilot host, so this is the gate that keeps course text and a
    reviewer's notes out of it: an unknown field, a string where a count belongs, or a string that
    is not a row code, a pack id, a tier or a ``course N`` label is refused.
    """

    def fail(reason: str) -> None:
        raise GoldSetError(f"A gold-set report must hold counts only: {reason}.")

    if set(payload) != {"format", "courses", "rows", "tiers", "totals"}:
        fail(f"its fields are {sorted(payload)}")
    if payload["format"] != FORMAT:
        fail("its format is not this module's")
    for line in payload["courses"]:
        if not isinstance(line, Mapping) or set(line) != {"course", "pack_id", *COURSE_FIGURES}:
            fail("a course line's fields are not the course figures")
        if not isinstance(line["course"], str) or not _COURSE.match(line["course"]):
            fail("a course is named by anything but its position")
        if not isinstance(line["pack_id"], str) or not _PACK.match(line["pack_id"]):
            fail("a pack id is not an id")
        for name in COURSE_FIGURES:
            if name == "minutes" and line[name] is None:
                continue
            if not _count(line[name]):
                fail(f"a course's {name} is not a count")
    rows = payload["rows"]
    if not isinstance(rows, Mapping):
        fail("rows is not a mapping")
    for key, figures in rows.items():
        if not isinstance(key, str) or not _ROW_KEY.match(key):
            fail(f"{key!r} is not a row code")
        if not isinstance(figures, Mapping) or set(figures) != {"tier", *FIGURES}:
            fail(f"{key}'s figures are not the row figures")
        if figures["tier"] not in TIERS:
            fail(f"{key}'s tier is not a tier")
        if not all(_count(figures[name]) for name in FIGURES):
            fail(f"{key} has a figure that is not a count")
    tiers = payload["tiers"]
    if not isinstance(tiers, Mapping) or set(tiers) != set(TIERS):
        fail("tiers are not the four tiers")
    for figures in (*tiers.values(), payload["totals"]):
        if not isinstance(figures, Mapping) or set(figures) != set(FIGURES):
            fail("a tier's or the totals' figures are not the row figures")
        if not all(_count(figures[name]) for name in FIGURES):
            fail("a tier or total has a figure that is not a count")


#: Short column headings for the text table, in :data:`FIGURES` order.
HEADINGS: Mapping[str, str] = {
    "reviewed": "rev",
    "agree": "agree",
    "one_band": "1band",
    "more_than_one_band": "2+band",
    "no_response_rated": "NR>rated",
    "reviewer_no_response": "rated>NR",
    "not_applicable_differs": "NA-diff",
    "machine_evidence": "evid",
    "noted": "notes",
    "noted_missed": "missed",
    "noted_over_reached": "over",
    "missed_without_evidence": "missed-no-evid",
}


def render(payload: Mapping[str, Any]) -> str:
    """The report as a plain table: courses, then tiers, then rows, then totals. Counts only."""
    assert_counts_only(payload)
    out = ["courses", "  course      pack                rows  rev  unrated  agree  minutes"]
    for line in payload["courses"]:
        minutes = "not recorded" if line["minutes"] is None else str(line["minutes"])
        out.append(
            f"  {line['course']:<10}  {line['pack_id']:<18}  {line['rows']:>4}  "
            f"{line['reviewed']:>3}  {line['unrated']:>7}  {line['agree']:>5}  {minutes:>7}"
        )
    head = "  ".join(f"{HEADINGS[name]:>{max(len(HEADINGS[name]), 3)}}" for name in FIGURES)

    def table(title: str, entries: Iterable[tuple[str, Mapping[str, Any]]], width: int) -> None:
        out.append("")
        out.append(title)
        out.append(f"  {'':<{width}}  {head}")
        for name, figures in entries:
            cells = "  ".join(f"{figures[key]:>{max(len(HEADINGS[key]), 3)}}" for key in FIGURES)
            out.append(f"  {name:<{width}}  {cells}")

    table("by tier", ((f"Tier {tier}", payload["tiers"][tier]) for tier in TIERS), 6)
    keys = list(payload["rows"])
    width = max([len(key) + 4 for key in keys] + [5])
    table(
        "by row (tier)",
        ((f"{key} ({payload['rows'][key]['tier']})", payload["rows"][key]) for key in keys),
        width,
    )
    table("totals", (("all", payload["totals"]),), 3)
    return "\n".join(out) + "\n"


__all__ = [
    "FIGURES",
    "FORMAT",
    "NOTE_TAGS",
    "OUTCOMES",
    "CourseReview",
    "GoldSetError",
    "ReviewedRow",
    "assert_counts_only",
    "compare",
    "note_tag",
    "outcome",
    "read_course",
    "render",
]
