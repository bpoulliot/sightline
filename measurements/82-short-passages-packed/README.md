# Item 82: several short passages for one row in one call

**Outcome: closed, not built.** No pack size kept the quotes within what two one-passage runs differ
by, in either of its two runs. It is close, and it rests on one row (below). The most it could have
saved is about 9 % of an RSI pass's model time.

Counts, row codes and artifact kinds only. The passages and answers stay out of the repository.

## Setup

- **Asked:** the 11 RSI rows the pack routes, over the passages of 200 words or fewer in each row's
  scope, on 12 cached pilot courses, read only. Identical text once (item 81); row stops (item 101)
  not applied.
- **Packed:** calls of up to `k` = 2, 4 or 8 passages of one course, row and kind, each under its own
  header, the answer one list of findings per passage. The harness finds each quote in the passages'
  own text.
- **Model:** `qwen4:35b-a3b-q4_K_M` (digest `2590105c1e3f`), Ollama 0.40.21, `num_ctx` 32768, thinking
  on, one call at a time, no Sightline run active. 2026-12-23 23:29 to 2026-12-24 05:01 local.
- **Sample:** 772 of the 829 short questions can be packed. 108 blocks of up to 8 passages (492
  questions) were drawn, spread over rows and kinds. The first timed run stopped by the clock after
  **37 blocks, 162 questions**, 9 of them full blocks of 8. So a `k` = 8 call holds 4.4 passages on
  average.

A quote is *kept* when the other run has an overlapping quote in the same passage (item 33's rule).

## The result

The two reference runs are one passage a call: the shipped request, and the same request with one
newline more (why: next section). A `k` holds when it loses no larger a share of their quotes than the
larger of the losses they show against each other, **11.3 %**, in both its runs.

| | calls | quotes | lost of both runs' quotes | gained | passages left with no quote | |
|---|---|---|---|---|---|---|
| one passage, run 1 | 162 | 168 | 14 of 177 (7.9 %) | 19 | 4 of 65 | |
| one passage, newline run | 162 | 177 | 19 of 168 (11.3 %) | 14 | 5 of 66 | |
| `k` = 2, run 1 / newline run | 87 | 170 / 174 | 43 / 43 of 345 (12.5 / 12.5 %) | 61 / 62 | 5 / 7 of 131 | loses / loses |
| `k` = 4 | 51 | 161 / 176 | 62 / 42 of 345 (18.0 / 12.2 %) | 43 / 63 | 3 / 7 of 131 | loses / loses |
| `k` = 8 | 37 | 177 / 164 | 51 / 47 of 345 (14.8 / 13.6 %) | 44 / 33 | 3 / 8 of 131 | loses / loses |

- **It is close.** Drawing the 37 blocks again with replacement, `k` = 2 holds in 43 % and 46 % of 1,000
  draws, `k` = 4 in 12 % and 48 %, `k` = 8 in 25 % and 39 %. The sample does not show that packing
  loses more; it fails to show that it does not.
- **One row carries it.** RSI 17 has 6 passages here. The packs quoted 1 to 3 times from them, the
  one-passage runs 4 to 18. Without RSI 17, `k` = 2 and `k` = 8 would hold in both runs. Leaving out any
  other single row changes nothing.
- **Misattributed quotes: none**, in 1,036 returned by packed runs. Every quote found in a call was in
  the passage the model named.
- **What goes is quotes, not places**, as in item 103.

## By kind

Share lost of both reference runs' quotes. A kind that holds alone was ruled no outcome beforehand.

| Kind | passages | quotes, run 1 / newline | larger reference loss | `k` = 2 | `k` = 4 | `k` = 8 |
|---|---|---|---|---|---|---|
| announcement | 10 | 5 / 5 | 0 % | 0 / 0 % | 0 / 0 % | 0 / 0 % |
| assignment | 31 | 35 / 41 | 23 % | 33 / 41 % | 43 / 43 % | 47 / 43 % |
| page | 54 | 69 / 68 | 12 % | 7 / 4 % | 7 / 4 % | 7 / 4 % |
| quiz | 51 | 59 / 62 | 10 % | 7 / 5 % | 16 / 2 % | 4 / 7 % |
| Word or PDF file | 16 | 0 / 1 | too few | | | |

Assignments lose in all six packed runs. They are half of the time short passages take. The entry put
announcements first; since row scopes (item 100) only RSI 12 reads them, and 5 quotes say little.

## Time

| | calls | tokens generated | seconds, on the 30 blocks where no call waited for another client |
|---|---|---|---|
| one passage, run 1 / newline run | 162 | 69,110 / 68,412 | 1,590 / 1,521 |
| `k` = 2 | 87 | 52,222 / 58,789 | 1,149 / 1,305 (28 % / 14 % less) |
| `k` = 4 | 51 | 39,456 / 76,596 | 836 / 1,709 (47 % less / 12 % more) |
| `k` = 8 | 37 | 39,068 / 37,585 | 807 / 760 (49 % / 50 % less) |

- **One runaway call.** In `k` = 4's second run a 4-passage call generated until the window was full
  (747 s) and answered nothing. Item 103 met the same.
- **The prize is small.** In the pilot run on `v0.3.0` (11 reviews, `pilot_share.py`) short passages are 535
  of 3,541 timed calls and 1.6 of 8.7 model-hours, **18 %**. Half of that is 9 % of a pass; `k` = 2 saves
  3 to 5 %.

## Why the reference has a newline

The rule was changed twice, each time before the new runs' answers were read (the commits show it), but
after the packs' first run had been tabulated.

1. The first rule took three one-passage runs made back to back. They lost 0 to 2 quotes against each
   other, and every `k` failed by far (10 to 16 %).
2. A run made hours later lost 6 %. So did one in reverse order: those two matched call for call.
3. The host's log explains it. **Answers repeat exactly while the host reuses the same number of
   leading prompt tokens from its cache, and change when that number changes.** It went from 5 to 17 at
   00:55, and the answers changed inside the block being asked then. The order of the calls and the
   hours between did nothing. So back-to-back repeats hide how much an answer can vary.
4. No request sets that number. One newline after the system message changes the evaluation of every
   prompt and no word of it: 11 of 162 calls then generated as many tokens as in run 1. That gives two
   one-passage runs that can differ on every block, which is the entry's own yardstick.

On the 22 blocks asked on both sides of 00:55, without the newline, the one-passage runs lost 10 and 12
of 98 quotes against each other; `k` = 2 lost 10 and 12, `k` = 4 and 8 lost 15 and 15.

This bears on items 84 (another order changes what is reused), 85 (a seed) and 107 (reference runs that
agree).

## What this does not say

- 162 questions. Rows 12, 13, 14 and 16 had 1 to 6 quotes a run.
- One packed prompt was tried.
- Losing a quote is not losing one a reviewer wants. Only the gold set (item 88) can say that.
- That the reused length causes the change is read from the log's timing, not from a controlled test.

## Files

- `packed.py`: the harness, with every rule in its docstring. It resumes from one line per call, holding
  spans and counts, and runs a self-test in both directions before any command.
- `counts.json`: its report. `nudged` is the comparison that decides, `in_block` and `apart` the earlier two.
- `pilot_share.py`, `pilot_share.json`: the time short passages take in a recorded pilot run.
