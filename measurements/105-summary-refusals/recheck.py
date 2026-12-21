"""Item 105 (a): re-check stored summary drafts with the check before and after item 105. No model.

Reads every course's ``review.json`` in one run of the data directory, rebuilds each criterion's
evidence digest from it exactly as the review screen does, and runs the summary check over the
drafts the run stored, twice: as it stood before item 105 (*old*), and as installed (*new*). It
prints **counts only**: drafts, refused, and refusal notes per code, as the run recorded them, old
and new; and how many drafts refused by the old check pass the new one (and the reverse). Nothing
of a draft, a quote, a title or an id is printed: :func:`assert_counts_only` refuses any report
that holds anything but counts under known keys, as item 89's report gate does.

**Old** is the installed check with item 105's four changes put back (each one named in
:func:`old_check`): the figure pattern that kept a trailing comma, the quote match without the
closing-punctuation and cut-mark readings, titles and the criterion's code matched anywhere rather
than as whole words, and no number read as part of a name. A self-test proves the emulation before
anything is reported, on the drafts it reads: *old* must reproduce every note the run recorded
(the run's check was item 97's), and *new* must differ from *old* on a planted quote where item 105
says it does and agree where it says it does not (an id written in a sentence). A failure ends the
run unreported.

**The run-time half.** ``other_place`` (a Canvas item of the course the evidence does not hold) is
checked at run time against every title in the course, which the review file does not hold. It is
not re-checked here: the notes the run recorded are carried into both *old* and *new*, so a draft
refused for it stays refused in both columns.

Run in place, read-only, in the app's container (it must hold item 105's build: on an older one the
script stops and says so)::

    docker exec -i sightline python - --run RUN_ID < measurements/105-summary-refusals/recheck.py

or against a candidate image with the data volume mounted read-only (see the README). On the
synthetic sample (item 97's drafts put on the committed sample review, in memory)::

    uv run python measurements/105-summary-refusals/recheck.py --sample
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from sightline.report.loader import load_review
from sightline.summary import build_digest, check_draft, rating_words
from sightline.summary import check as check_module
from sightline.summary.check import DraftSentence, Refusal, RefusalNote
from sightline.summary.draft import CriterionSummary, SummaryState

#: Refusal codes the run-time half of the check alone decides; carried, never re-checked.
CARRIED = frozenset({Refusal.OTHER_PLACE.value})

COLUMNS = ("recorded", "old", "new")


class ReportError(RuntimeError):
    pass


# -- the old check -------------------------------------------------------------------------------

_OLD_FIGURE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w])")


def _old_held(phrase: str, quotes: Sequence[str], titles: Any) -> bool:
    """Item 97's quote match: as written, or equal to a title; nothing else."""
    if not phrase.strip():
        return False
    folded = " ".join(phrase.split()).casefold()
    if any(folded == " ".join(title.split()).casefold() for title in titles):
        return True
    return any(check_module.verify(phrase, quote) is not None for quote in quotes)


@contextlib.contextmanager
def old_check() -> Iterator[None]:
    """The installed check with item 105's four changes put back, for the length of the block."""
    saved = {
        name: getattr(check_module, name)
        for name in ("_FIGURE", "_held", "_whole", "_code_pattern")
    }
    holds = check_module._Names.holds
    # 1. A figure kept a trailing comma (``4,``), and a comma between digits joined them.
    check_module._FIGURE = _OLD_FIGURE
    # 2. A quote matched only as written: no closing punctuation dropped, no cut mark read.
    check_module._held = _old_held
    # 3. A title matched anywhere, and the code anywhere and in its own case.
    check_module._whole = re.escape  # type: ignore[assignment]
    check_module._code_pattern = lambda code: "(?-i:" + re.escape(code) + ")"  # type: ignore
    # 4. No number read as part of a name.
    check_module._Names.holds = lambda self, text, start, end: False  # type: ignore[method-assign]
    try:
        yield
    finally:
        for name, value in saved.items():
            setattr(check_module, name, value)
        check_module._Names.holds = holds  # type: ignore[method-assign]


# -- counting ------------------------------------------------------------------------------------


def recheck(loaded: Any) -> list[dict[str, Any]]:
    """Each stored draft of one course: its recorded, old and new notes, as code lists."""
    words = rating_words(loaded.projection.rating_scale or loaded.pack.rating_scale)
    out = []
    for row in loaded.projection.rows:
        summary: CriterionSummary | None = loaded.summaries.get(row.code)
        if summary is None or summary.state not in (SummaryState.DRAFTED, SummaryState.REFUSED):
            continue
        digest = build_digest(
            row, report=loaded.report, extraction=loaded.extractions.get(row.code)
        )
        carried = [note for note in summary.refusals if note.reason.value in CARRIED]
        new = list(check_draft(summary.sentences, digest, rating_words=words)) + carried
        with old_check():
            old = list(check_draft(summary.sentences, digest, rating_words=words)) + carried
        out.append({"recorded": list(summary.refusals), "old": old, "new": new})
    return out


def tally(drafts: Sequence[Mapping[str, list[RefusalNote]]]) -> dict[str, Any]:
    """Counts for a set of drafts: per column, refused and notes per code; and the moves."""
    out: dict[str, Any] = {"drafts": len(drafts)}
    for column in COLUMNS:
        codes: Counter[str] = Counter()
        for draft in drafts:
            codes.update(note.reason.value for note in draft[column])
        out[column] = {
            "refused": sum(1 for draft in drafts if draft[column]),
            "notes": dict(sorted(codes.items())),
        }
    out["refused_old_pass_new"] = sum(1 for d in drafts if d["old"] and not d["new"])
    out["passed_old_refused_new"] = sum(1 for d in drafts if not d["old"] and d["new"])
    out["old_differs_from_recorded"] = sum(
        1 for d in drafts if _key(d["old"]) != _key(d["recorded"])
    )
    return out


def _key(notes: Sequence[RefusalNote]) -> list[tuple[str, int | None, str]]:
    return sorted((note.reason.value, note.sentence, note.value) for note in notes)


# -- the gate ------------------------------------------------------------------------------------

_CODES = frozenset(reason.value for reason in Refusal)
_COUNT_KEYS = frozenset(
    {
        "drafts",
        "refused",
        "refused_old_pass_new",
        "passed_old_refused_new",
        "old_differs_from_recorded",
        "courses",
    }
)
_GROUP_KEYS = frozenset({*COLUMNS, "notes", "per_course", "all"})


def assert_counts_only(payload: Any, path: str = "report") -> None:
    """Refuse a report holding anything but counts under known keys: no text leaves the volume."""
    if isinstance(payload, bool) or payload is None:
        raise ReportError(f"{path} is not a count")
    if isinstance(payload, int):
        if payload < 0:
            raise ReportError(f"{path} is a negative count")
        return
    if not isinstance(payload, Mapping):
        raise ReportError(f"{path} is a {type(payload).__name__}, not a count")
    for key, value in payload.items():
        allowed = (
            key in _COUNT_KEYS
            or key in _GROUP_KEYS
            or key in _CODES
            or (isinstance(key, str) and key.isdigit() and len(key) <= 4)
        )
        if not isinstance(key, str) or not allowed:
            raise ReportError(f"{path} holds a key that is not a known count")
        assert_counts_only(value, f"{path}.{key}")


# -- the self-test -------------------------------------------------------------------------------


def self_test(loaded: Sequence[Any], drafts: Sequence[Mapping[str, list[RefusalNote]]]) -> None:
    """Prove the emulation and the gate in both directions before anything is reported.

    *Old* must reproduce every note the run recorded (the run's check was item 97's), on drafts
    that hold at least one refusal; *new* must pass a planted quote with a comma inside its closing
    mark that *old* refuses, both must refuse a planted id in a sentence, and neither may refuse a
    planted sentence that states only the evidence. The gate must pass a report of counts and
    refuse one holding text.
    """
    if not drafts:
        raise ReportError("there are no stored drafts to re-check")
    if not any(draft["recorded"] for draft in drafts):
        raise ReportError("no stored draft was refused, so the emulation proves nothing")
    if any(_key(draft["old"]) != _key(draft["recorded"]) for draft in drafts):
        raise ReportError(
            "the emulated old check does not reproduce the notes the run recorded: the drafts "
            "were checked by another build's check, and nothing is reported"
        )

    review = next(item for item in loaded if item.summaries)
    words = rating_words(review.projection.rating_scale or review.pack.rating_scale)
    planted = False
    for row in review.projection.rows:
        digest = build_digest(
            row, report=review.report, extraction=review.extractions.get(row.code)
        )
        places = [source for source in digest.sources if source.id.startswith("P")]
        if not places or not digest.quotes:
            continue
        place = places[0]

        def both(
            *texts: str, place: Any = place, digest: Any = digest
        ) -> tuple[list[RefusalNote], list[RefusalNote]]:
            sentences = tuple(DraftSentence(text=text, sources=(place.id,)) for text in texts)
            new = list(check_draft(sentences, digest, rating_words=words))
            with old_check():
                old = list(check_draft(sentences, digest, rating_words=words))
            return old, new

        good = f"{place.title} holds {min(digest.numbers())} of them."
        if any(both(good, good)):
            continue
        for quote in digest.quotes[:50]:
            words_of = " ".join(quote.split()).rstrip(check_module.CLOSING_PUNCTUATION + " ")
            if len(words_of.split()) < 3 or words_of.endswith(("...", "…")):
                continue
            old, new = both(good, f'{place.title} states "{words_of},"')
            if old and not new:
                break
        else:
            continue
        old, new = both(good, f"{place.title} is cited as {place.id} here.")
        if not (Refusal.ID_IN_TEXT in {note.reason for note in old} and _key(old) == _key(new)):
            raise ReportError("old and new do not both refuse an id written in a sentence")
        planted = True
        break
    if not planted:
        raise ReportError(
            "no criterion let the self-test plant a quote that old and new read apart"
        )

    assert_counts_only({"drafts": 1, "new": {"notes": {"number": 2}}})
    for bad in ({"drafts": "1"}, {"note": 1}, {"new": {"notes": {"Syllabus": 1}}}, {"drafts": -1}):
        try:
            assert_counts_only(bad)
        except ReportError:
            continue
        raise ReportError("the counts-only gate let through a report it must refuse")


# -- loading -------------------------------------------------------------------------------------


def sample(repo: Path) -> Any:
    """The committed synthetic sample review, with item 97's ten drafts as its summaries."""
    payload = json.loads((repo / "examples/sample-report/review.json").read_text(encoding="utf-8"))
    drafts = json.loads(
        (repo / "measurements/97-evidence-summary/drafts.json").read_text(encoding="utf-8")
    )
    payload["summaries"] = drafts
    return load_review(payload)


def run_reviews(root: Path, run_id: str) -> list[Path]:
    from sightline.paths import DataPaths

    paths = DataPaths.from_setting(root)
    courses = paths.resolve("runs", run_id, "courses")
    if not courses.is_dir():
        raise ReportError("the run has no courses directory in this data root")
    return sorted(path for path in courses.glob("*/review.json") if path.is_file())


def main() -> None:
    parser = argparse.ArgumentParser(description="Re-check stored summary drafts, old and new.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--run", help="a run id in the data root")
    target.add_argument("--sample", action="store_true", help="item 97's drafts on the sample")
    parser.add_argument("--root", default=os.environ.get("SIGHTLINE_DATA_DIR", ""))
    args = parser.parse_args()

    if not hasattr(check_module, "_Names"):
        raise SystemExit(
            "The installed check predates item 105, so there is no new check to run: run this "
            "in an image of item 105's build (see the README)."
        )
    loaded: list[Any] = []
    if args.sample:
        loaded.append(sample(Path(__file__).resolve().parents[2]))
    else:
        if not args.root:
            raise SystemExit("No data root: set SIGHTLINE_DATA_DIR or pass --root.")
        from sightline.paths import DataPaths

        paths = DataPaths.from_setting(args.root)
        for path in run_reviews(Path(args.root), args.run):
            payload = json.loads(path.read_text(encoding="utf-8"))
            loaded.append(load_review(payload, paths=paths) if payload.get("summaries") else None)
    per_course: dict[str, Any] = {}
    every: list[dict[str, Any]] = []
    for ordinal, review in enumerate(loaded, start=1):
        if review is None:
            continue
        drafts = recheck(review)
        per_course[str(ordinal)] = tally(drafts)
        every.extend(drafts)
    self_test([review for review in loaded if review is not None], every)
    report = {"courses": len(per_course), "per_course": per_course, "all": tally(every)}
    assert_counts_only(report)
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
