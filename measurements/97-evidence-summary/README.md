# Item 97: evidence summaries on the model host, and the screen height they buy

`draft_sample.py` drafts the evidence summaries of the committed sample review
(`examples/sample-report/review.json`, the synthetic sample course through the 3.1.3 pack) on a real
model host exactly as the summarize stage does, and counts what the check made of each draft. The
course is synthetic, so the drafts are committed beside it (`drafts.json`).

## Drafts on the model host (2026-12-18)

Host: the local Ollama host, version 0.40.21, model `qwen4:35b-a3b-q4_K_M` (the one loaded), thinking
on (the model has the capability), concurrency one, no answer store. 55 of the sample review's 68
rows have something located or counted; 10 were drafted (a bounded sample, chosen as the first
three rows in the pack's order and then the seven rows with the most quotes or checks: ENIN 7, GSOV
4, ASFE 3, OREP 2, GSOV 7, ENIN 8, GSOV 5).

| | Rows | Shown (passed the check) | Refused | Unreadable |
|---|---:|---:|---:|---:|
| First three (COAL 1, 2, 4) | 3 | 3 | 0 | 0 |
| The seven heaviest | 7 | 6 | 1 (GSOV 4: the ids P1–P3 written into a sentence) | 0 |
| All | 10 | 9 | 1 | 0 |

Call time: median 65.9 s, from 47.9 s to 82.3 s (10 calls). At that pace a summary adds about a
minute per criterion with evidence to a course's run: about 60 minutes for the sample course's 55
on 3.1.3, about 18 minutes for the RSI pack's 18 rows. Every number, quote and place in the nine
shown drafts was checked by the code; a reading by eye found them evidence-bound and plain (see
`drafts.json`). The three COAL drafts were made before the digest's row-pass line was reworded
("Read by the row pass: …"), so they are not in `drafts.json`; their counts are in the table.

What this does not establish: the refusal rate on a real course (the pilot's reviews hold hundreds
of quotes a row), on another model, or with thinking off; and whether a shown draft says something
true about the wrong thing, which no code check can catch (SPEC §01, *As built (item 97)*).

## Screen height for one routed row (ENIN 7, the sample review)

Measured with headless Chrome over the dev image of `origin/main` (before) and of the item's
branch (after), serving the sample review with ENIN 7's real draft added; the row's
`getBoundingClientRect().height`, expanders closed. `scrollWidth <= innerWidth` at both widths.

| Width | Before | After | Cut | After, examples open |
|---:|---:|---:|---:|---:|
| 1400 px | 3,569 px | 1,376 px | 61% | 2,169 px |
| 390 px | 5,501 px | 2,149 px | 61% | 3,285 px |

Text lines in the row (`p` and `li`): 91 before, 25 after. The ENIN category page: 18,301 px to
13,987 px at 1400, 28,667 px to 21,189 px at 390. With the reviewer's text saved in place of the
draft, the row is 1,131 px at 1400.
