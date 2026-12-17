"""Item 87: which RSI rows' search guidance may be switched on, from the pilot prompt test set.

Reads the pilot set's reference (two runs recorded with ``--guidance none``) and one candidate run
recorded with ``--guidance drafts``, both from the data volume, and prints counts only (row codes
and integers, checked by :func:`sightline.promptset.core.assert_counts_only`'s rules for a row key).

    docker run --rm --mount type=volume,src=<data volume>,dst=/data,readonly <branch image> \\
        python /work/decide.py /data/runs/prompt-set/pilot/reference.json \\
        /data/runs/prompt-set/pilot/candidate-<stamp>.json

THE RULE, written before the guided run was read. Per row, with item 33's overlap rule
(:func:`sightline.promptset.core.compare`):

* ``lost_vs_1`` = reference run 1's quotes the guided run does not overlap; the noise beside it is
  run 2's loss against run 1 (``noise_lost_1``). ``lost_vs_2`` and ``noise_lost_2`` are the same
  with the two reference runs swapped, so neither reference run is privileged.
* A row is **switched on** when ``lost_vs_1 <= noise_lost_1`` and ``lost_vs_2 <= noise_lost_2``:
  guidance loses nothing beyond what two unguided runs lose against each other.
* A row whose reference runs hold **no quote at all** is **not measurable** on this set (nothing
  could be lost), and stays off. That is a reading of "loses nothing" this script makes on
  purpose: a vacuous pass is not evidence.
* Otherwise it stays off.

Gained quotes are reported and do not decide: they are verified quotes, and the item's bar is loss.

The self-test runs first and refuses to report on any failure: the scoring's own self-test, each
reference run scored against itself loses and gains nothing, a run scored against an empty run
loses every quote, and the rule itself switches off a planted row that loses one quote more than
the noise and switches on one that loses exactly the noise.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping, Sequence
from typing import Any

from sightline.promptset.core import Answers, Span, compare, score_self_test

ROW = re.compile(r"\A[a-z0-9-]+:[A-Z]{0,5} ?\d{1,3}\Z")


def decide(figures: Mapping[str, int]) -> str:
    if figures["reference_1"] == 0 and figures["reference_2"] == 0:
        return "not measurable"
    if figures["lost_vs_1"] <= figures["noise_lost_1"] and (
        figures["lost_vs_2"] <= figures["noise_lost_2"]
    ):
        return "on"
    return "off"


def row_figures(one: Sequence[Span], two: Sequence[Span], guided: Sequence[Span]) -> dict[str, int]:
    vs_1 = compare(one, guided)
    vs_2 = compare(two, guided)
    return {
        "reference_1": len(one),
        "reference_2": len(two),
        "guided": len(guided),
        "kept_vs_1": vs_1["kept"],
        "lost_vs_1": vs_1["lost"],
        "gained_vs_1": vs_1["gained"],
        "noise_lost_1": compare(one, two)["lost"],
        "noise_gained_1": compare(one, two)["gained"],
        "kept_vs_2": vs_2["kept"],
        "lost_vs_2": vs_2["lost"],
        "gained_vs_2": vs_2["gained"],
        "noise_lost_2": compare(two, one)["lost"],
    }


def self_test(first: Answers, second: Answers) -> list[str]:
    failed = list(score_self_test())
    for name, run in (("run 1", first), ("run 2", second)):
        for row, answer in run.rows.items():
            same = compare(answer.spans, answer.spans)
            if same["lost"] or same["gained"]:
                failed.append(f"{name} {row} against itself")
            if compare(answer.spans, [])["lost"] != len(answer.spans):
                failed.append(f"{name} {row} against nothing")
    a, b = Span("p", 0, 10), Span("p", 20, 30)
    noisy = {**row_figures([a, b], [a], [a]), "lost_vs_2": 0}  # loses 1, as the noise does
    worse = {**row_figures([a, b], [a, b], [a]), "lost_vs_2": 1}  # loses 1, noise loses 0
    if decide(noisy) != "on" or decide(worse) != "off":
        failed.append("the rule")
    if decide(row_figures([], [], [a])) != "not measurable":
        failed.append("an empty reference")
    return failed


def main(argv: Sequence[str]) -> int:
    reference_path, candidate_path = argv
    with open(reference_path, encoding="utf-8") as handle:
        reference = json.load(handle)
    with open(candidate_path, encoding="utf-8") as handle:
        candidate = Answers.from_dict(json.load(handle))
    first, second = (Answers.from_dict(run) for run in reference["runs"])
    if {first.set_digest, second.set_digest} != {candidate.set_digest}:
        raise SystemExit("The reference and the candidate were made for different sets.")
    if first.guided or second.guided:
        raise SystemExit("A reference run was asked with guidance; record it with --guidance none.")
    failed = self_test(first, second)
    if failed:
        raise SystemExit(f"Self-test failed, nothing reported: {failed}")
    rows: dict[str, Any] = {}
    for row in candidate.rows:
        if row not in candidate.guided:
            raise SystemExit(f"{row} was not asked with guidance in the candidate run.")
        figures = row_figures(
            first.rows[row].spans, second.rows[row].spans, candidate.rows[row].spans
        )
        figures["discarded"] = candidate.rows[row].discarded
        figures["failed"] = candidate.rows[row].failed
        figures["calls"] = candidate.rows[row].calls
        rows[row] = {**figures, "decision": decide(figures)}
    for row, figures in rows.items():
        assert ROW.match(row), row
        for name, value in figures.items():
            assert name == "decision" or (isinstance(value, int) and value >= 0), (row, name)
    payload = {
        "item": 87,
        "rule": "on when lost_vs_1 <= noise_lost_1 and lost_vs_2 <= noise_lost_2; "
        "not measurable when neither reference run holds a quote",
        "set_digest": candidate.set_digest,
        "model": candidate.model,
        "model_digest": candidate.model_digest,
        "context_tokens": candidate.context_tokens,
        "rows": rows,
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
