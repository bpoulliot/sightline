"""A frozen prompt test set: the same passages, every time a prompt, model or setting changes.

Roadmap item 89 (decided 2026-12-16: both). Without a fixed set, a change to the row pass's
prompt, the model or a host setting is judged on whatever course happened to be to hand, against
whatever the last run happened to return, and a difference between two runs reads as a difference
between two prompts (item 10 measured that the host is not deterministic at ``temperature: 0``).
This package fixes the passages and the reference answers, and reports the difference as counts.

**Two sets, one harness.**

* **The synthetic set** (:mod:`sightline.promptset.synthetic`, ``synthetic.yaml`` beside it) is
  committed. Invented passages for every row the shipped packs route, each with the quotes it must
  yield, and passages every row must yield nothing on. Its reference is those quotes. CI runs it
  with a fake model to prove the harness: the scoring, the quote check and the report.
* **The pilot set** (:mod:`sightline.promptset.pilot`) lives only in the data volume. A fixed sample
  of the cached pilot courses' passages, chosen by a committed rule and recorded by identifier and
  hash, never by text. Its reference is the current prompt's answers, the first of three runs.

**What a run is.** Each routed row is asked over the set's passages through the shipped call path,
:func:`sightline.extract.runner.answer_request`: the row's own ask, the thinking pin the model's
capabilities choose, the schema, the quote check. No kept answer is read (item 80): a reference run
answered from another's answers would report agreement nobody measured. Rows whose prompts are
identical over the same passages are asked once and the answer counted for each of them.

**What is kept, and where.** An answer is a set of spans per passage (start and end offsets), never
the quoted text. Reference and candidate answers are written under the data root
(``runs/prompt-set/<set>/``), and the report is counts only: per row, quotes kept, gained and lost
against the reference, beside the first two reference runs' disagreement with each other and the
third's figures as a control (item 107), the reference prompt judged as a candidate is.
:func:`~sightline.promptset.core.assert_counts_only` refuses anything else before a report is
printed or written, so the report is what a later item commits and nothing else is.

**What it is not.** Nothing here rates a row, a prompt or a model. A kept quote is a quote the
candidate returned where the reference had one; whether either bears on the criterion is the
reviewer's question (SPEC §01), and for the pilot set the reference is the current prompt, not a
person's answer (item 88 is that).
"""

from __future__ import annotations

from .core import (
    COUNTS_FORMAT,
    Answers,
    Group,
    PromptSet,
    PromptSetError,
    RowAnswer,
    Span,
    ask_set,
    assert_counts_only,
    compare,
    report,
    routed_requests,
    score_self_test,
)

__all__ = [
    "COUNTS_FORMAT",
    "Answers",
    "Group",
    "PromptSet",
    "PromptSetError",
    "RowAnswer",
    "Span",
    "ask_set",
    "assert_counts_only",
    "compare",
    "report",
    "routed_requests",
    "score_self_test",
]
