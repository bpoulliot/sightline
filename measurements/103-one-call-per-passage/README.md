# Item 103: every row's question about one passage in one call

**Outcome: not built.** On real course pages the combined call drops quotes that one call per row
finds, on most rows, both times it was run, and by more than one-row calls vary among themselves.
It makes 91 % fewer calls and takes about 40 % less time.

Counts and row codes only. The passages and every answer stay out of the repository.

## Setup

- **Sets:** item 89's two frozen sets. Synthetic: 49 invented passages. Pilot: 17 passages of 8 cached
  courses, read only.
- **Model:** `qwen4:35b-a3b-q4_K_M` (digest `2590105c1e3f`), Ollama 0.40.21, `num_ctx` 32768, thinking
  pinned as the batch pins it, one call at a time, no Sightline run active. 2026-12-23, 15:06 to
  21:47 local.
- **Per row (the reference):** the shipped prompt, one call per row and passage. The self-test captures
  what the shipped row pass sends and requires the harness to send the same.
- **Combined, `scoped`:** one call per passage and pack, holding every row whose scope (item 100) holds
  the passage, 4 to 23 rows a call on the pilot set. This is what a build would send. Every word of
  each row's own prompt is in it, and the answer is an object with one list of findings per row.
- **Combined, `pack`:** the same with all 11 RSI rows on every pilot passage. The pilot passages fall in
  few RSI scopes, so this is where most RSI rows are measured at all.
- **The synthetic set has no modules**, so an invented page counts as being at every scope position, the
  widest call a build would send (5 to 29 rows). Only the pairs the set defines are scored.

A quote is *kept* when the other run has an overlapping quote in the same passage (item 33's rule).

## The rule and its control

Written before any answer was read, from the entry's own condition: a row *holds* when the combined
call loses no more of reference run 1's quotes than run 2 does, and no more of run 2's than run 1
does. A row with no reference quote is not measurable.

The two reference runs turned out to differ a good deal, so a **control** was added after seeing that: a
third per-row run judged in the combined call's place. The rows it fails are the ones the rule fails
when nothing changed.

## Pilot set

| | rows that lose | of measurable | lost of run 1's quotes | lost of run 2's | places left with no quote |
|---|---|---|---|---|---|
| **scoped**, combined, run 1 | **19** | 30 | 138 of 325 | 151 of 324 | 7 of 74 |
| scoped, combined, run 2 | **20** | 30 | 149 of 325 | 155 of 324 | 10 of 74 |
| scoped, control (per row, run 3) | 5 | 30 | 70 of 325 | 52 of 324 | 11 of 74 |
| scoped, reference runs, each against the other | | | 87 of 325 | 91 of 324 | 10 of 74 |
| **pack** (RSI), combined, run 1 | **9** | 11 | 49 of 175 | 66 of 205 | 9 of 61 |
| pack, combined, run 2 | **7** | 11 | 48 of 175 | 65 of 205 | 8 of 61 |
| pack, control | 4 | 11 | 22 of 175 | 24 of 205 | 7 of 61 |
| pack, reference runs, each against the other | | | 20 of 175 | 33 of 205 | 5 of 61 |

- **It is the same rows.** 17 rows lose in both scoped runs, and the control holds on 14 of them: RSI 15,
  16 and 18; GSOV 1; OREP 1 and 2; ENIN 6, 7, 8 and 10; ASFE 3, 4 and 5; MOB 9. In `pack`, RSI 4, 13
  and 18 lose both times where the control holds.
- **What goes is the number of quotes, not the place.** The combined call leaves about as many (row,
  passage) places empty as a repeat run does. It quotes less from the places it does quote.
- **The more rows in a call, the more it loses.** In calls of 14 or more rows it lost 58 and 60 of run 1's
  130 quotes, the control 11. In calls of 4 or 5 rows, all RSI, it lost 10 and 15 of 51 and the control
  10, so the total is near the noise there; but RSI 15, 16 and 18, which are asked only in those calls,
  lose both times and the control holds on all three.
- **It gains quotes**, 128 and 142 in `scoped` against the control's 74. Whether a gained quote bears on
  its row is not measured. The quote check discarded 35 and 26, against the control's 5.

Per row, scoped, quotes of reference run 1 lost (rows with any reference quote):

| Row | run 1 / run 2 quotes | noise | combined 1 | combined 2 | control | combined, both runs |
|---|---|---|---|---|---|---|
| RSI 2 | 2 / 2 | 0 | 0 | 0 | 0 | holds |
| RSI 3 | 4 / 0 | 4 | 0 | 0 | 4 | holds |
| RSI 15 | 19 / 23 | 2 | 3 | 6 | 1 | loses |
| RSI 16 | 10 / 10 | 1 | 3 | 1 | 0 | loses |
| RSI 17 | 10 / 17 | 3 | 2 | 6 | 5 | one of two |
| RSI 18 | 6 / 7 | 0 | 2 | 2 | 0 | loses |
| COAL 4 | 31 / 27 | 10 | 8 | 12 | 4 | one of two |
| COAL 5 | 5 / 3 | 1 | 1 | 0 | 1 | one of two |
| COAL 6 | 18 / 16 | 2 | 7 | 9 | 2 | loses; so does the control |
| COAL 7 | 16 / 15 | 0 | 2 | 0 | 0 | one of two |
| GSOV 1 | 3 / 4 | 0 | 1 | 1 | 0 | loses |
| GSOV 3 | 0 / 4 | 0 | 0 | 0 | 0 | holds |
| GSOV 6 | 12 / 11 | 2 | 3 | 4 | 3 | loses; so does the control |
| OREP 1 | 44 / 43 | 13 | 30 | 28 | 13 | loses |
| OREP 2 | 26 / 8 | 18 | 11 | 20 | 13 | loses |
| OREP 4 | 17 / 5 | 17 | 11 | 2 | 17 | holds |
| OREP 6 | 0 / 1 | 0 | 0 | 0 | 0 | holds |
| OREP 10 | 1 / 1 | 0 | 0 | 0 | 0 | holds |
| ACD 10 | 4 / 5 | 0 | 0 | 1 | 0 | one of two |
| ENIN 5 | 6 / 2 | 5 | 3 | 3 | 0 | holds |
| ENIN 6 | 12 / 16 | 1 | 10 | 10 | 0 | loses |
| ENIN 7 | 12 / 13 | 1 | 5 | 6 | 0 | loses |
| ENIN 8 | 10 / 10 | 1 | 3 | 3 | 0 | loses |
| ENIN 10 | 6 / 5 | 1 | 3 | 4 | 0 | loses |
| ASFE 1 | 1 / 3 | 0 | 0 | 0 | 0 | holds |
| ASFE 2 | 10 / 17 | 3 | 6 | 6 | 5 | loses; so does the control |
| ASFE 3 | 11 / 9 | 2 | 8 | 8 | 2 | loses |
| ASFE 4 | 6 / 7 | 0 | 3 | 3 | 0 | loses |
| ASFE 5 | 7 / 8 | 0 | 3 | 3 | 0 | loses |
| MOB 9 | 16 / 32 | 0 | 10 | 11 | 0 | loses |

## Synthetic set

54 of 57 rows hold. All five quotes the other three lost went to answers that could not be read, not to
quotes the model left out:

- **One runaway call.** A 28-row call on one page generated 30,944 tokens until the context window was
  full (691 s) and returned no answer. All 28 rows failed on that passage, and three expected quotes
  went with them (OREP 3). Asked again, the same call finished in 86 s and returned all three. It is the
  only runaway in 140 combined calls.
- **Ten row answers in four other calls** did not fit the schema, though the call finished; two held an
  expected quote (OREP 10, ENIN 6). Three of the four calls were asked again: one row failed, for a
  stated location over the 200-character limit, and the rest were read. The reason for the first
  failures was not kept.

None of the 1,631 per-row calls failed either way. Reference run 2 missed one expected quote and run 1 none.
Short, plainly worded passages with one or two expected quotes a row do not show the loss that real
pages do.

## Calls and time

| | per row | combined |
|---|---|---|
| Pilot, scoped, the same 247 questions | 237 calls, 2,572 and 2,660 s | 21 calls, 1,530 and 1,435 s |
| Pilot, RSI pack, the same 187 questions | 187 calls, 2,165 and 2,195 s | 17 calls, 1,315 and 1,357 s |
| Synthetic | 148 calls for 159 questions, 556 s | 63 calls for 1,340 questions, 3,832 s |

Time follows the tokens generated (98,671 against 65,137 in scoped run 1), so 91 % fewer calls saves
about 40 % of the time. The synthetic columns ask different numbers of questions and do not compare.
Six pilot calls that would hold one row are the shipped call already and are left out of both sides.

`courses.json` counts the calls on the 12 cached courses, no model asked, before row stops (item 101) and
template sharing (102). RSI: 4,326 → 1,543 with files, 1,387 → 494 on bodies alone. The course matching
ENGL 4870 (12): 196 → 70 on bodies, near the entry's 250 → 80, and 557 → 208 with files.

## What this does not say

- 17 pilot passages. 16 of the 46 scoped rows had no reference quote and are not measured there.
- One combined prompt was tried. Another wording might lose less.
- Losing a quote is not losing one a reviewer wants. Only the gold set (item 88) can say that.
- The synthetic combined pass was run once; four of its calls were asked again.

## The reference runs differ, and item 87 took them not to

Item 87 found its two reference runs identical and judged each draft against a noise floor of zero. Here,
with the same model digest, window, set and (for these rows) the same prompt by hash, RSI 17's 25 quotes
of that reference lost 11 and 5 in this item's two runs, and RSI 4's 38 lost 10 and 10. Filed as roadmap
item 107.

## Files and commands

- `combined.py`: the harness; its docstring has the commands. It resumes from one line per call, holding
  spans and counts. Before any call or report it runs a self-test in both directions: equal answers lose
  nothing; dropping, moving, inventing or omitting one row's quotes fails that row alone.
- `counts.json`: its report, checked for counts only before printing.
- `course_calls.py`, `courses.json`: the calls per course.
