# Item 85: does a fixed `seed` make qwen4 with thinking on repeat its answers?

**Outcome: closed, not built.** At the shipped temperature of 0 the seed does nothing. Of the 40
questions whose three unseeded answers were not identical, the seeded answers were identical for
**none**. The host does honour a seed at temperature 1, where it samples. At 0 it takes the likeliest
token and has nothing to draw. What moves the answers is the state of the host's prompt cache.

Counts and row codes only. The answers stay out of the repository.

## Setup

- **Asked:** item 68's 240 thinking-on requests: 16 rows, 15 passages each, the synthetic sample
  course. 150 of them could be checked by hash against the requests item 68 sent, and all 150 match;
  its cache does not hold the other 90, which the same code builds.
- **Conditions:** three runs with no seed and three with `options.seed` = 85, everything else as shipped.
- **Model:** `qwen4:35b-a3b-q4_K_M` (digest `2590105c1e3f`), Ollama 0.40.21, `num_ctx` 32768, one call
  at a time, no Sightline run active. 2026-12-24, 14:42 to 17:52 local, 1,584 calls.
- **Two host states, set on purpose.** Items 82 and 84 found that a request repeats exactly while the
  host resumes from the same number of cached prompt tokens. Plain reruns would have agreed with or
  without a seed. So runs 1 and 3 were made with the host resuming every prompt from token 5, and run 2
  from token 48. `seed.py` says how. Nine calls that another client moved were asked again.

## Three runs, with and without a seed

| of 240 questions, three identical answers | no seed | seed 85 |
|---|---|---|
| `content`, byte for byte | 200 | 200 |
| `content` and `thinking`, byte for byte | 14 | 14 |
| verified quotes | 220 | 222 |
| verified quotes in runs 1 / 2 / 3 | 90 / 79 / 90 | 90 / 79 / 89 |

By the rule, written before any call: *it repeats* fails (0 of 40, where 95 % was asked), *it loses
nothing* holds (79 against 79).

| pairs of runs | same `content` | and same `thinking` | same quotes | quotes lost, each of the other's |
|---|---|---|---|---|
| no seed, same state (1 and 3) | 237 | 227 | 239 | 0 of 90, 0 of 90 |
| no seed, other state (1 and 2) | 200 | 14 | 221 | 15 of 90, 8 of 79 |
| seed 85, same state (1 and 3) | 233 | 227 | 239 | 1 of 90, 0 of 89 |
| seed 85, other state (1 and 2) | 200 | 14 | 223 | 14 of 90, 7 of 79 |
| **seed against none, same state** (runs 1, 2, 3) | 236, 237, 236 | 234, 237, 233 | 238, 240, 238 | 0 or 1 of 79 to 90 |
| item 68, thinking on, 1 and 2 | | | | 0 of 76, 3 of 78 |

- **A seeded answer is the unseeded answer.** In one state they match to the last byte of the reasoning
  for 704 of 720 calls (98 %). Either condition matches its own rerun for 227 of 240 (95 %).
- **The state moves everything.** From 5 to 48, 226 of 240 answers reason differently and 40 end
  differently. One row carries most of the change in quotes: COAL 2 has 13, 4 and 13.
- **Item 68's reruns were mostly in one state.** Its call cache (`seed.py before`) holds both runs of
  135 thinking-on requests: 109 resumed from the same number and all 109 are identical; of the 26 that
  did not, 1 is. So its 76 / 76 and 75 / 78 understate how much an answer varies.

## Does the host honour a seed at all?

| | questions | same `content` | and same `thinking` |
|---|---|---|---|
| temperature 0, another seed, same state | 48 | 48 | 48 |
| temperature 1, same seed, same state | 24 | 24 | 24 |
| temperature 1, another seed, same state | 24 | 23 | 0 |
| temperature 1, same seed, other state | 24 | 20 | 0 |

Yes, where it samples. Even there a seed repeats an answer only while the host's state holds. Most of
the 24 are questions with nothing to quote, so their `content` agrees whatever the reasoning.

## The state is more than a number

Answers were first compared by the number of tokens the host resumed from. That is not enough: three
ways of leaving a state at token 48 gave one question three answers, since the state itself is computed
in different steps. Setting both states by one procedure gave the same answers each time it was tried.
About 3 % of same-state pairs still differ in some byte. They are not gathered just after a state was
set, and their cause was not found.

## What changed during the run

The schedule changed twice before any seeded answer was read; the commits show it, and the rule stayed.

1. Run 2 was first an immediate repeat. It came back identical 12 times in 12: the host resumes 4 tokens
   before the prompt's end and repeats the same arithmetic.
2. The states were then set loosely, and half of the first seeded run resumed from 8, not 5. Those 541
   calls are not counted.

The report was read once at 60 questions, to check the harness. Nothing was changed after it.

## What this does not say

- One synthetic course of short passages, one model, one host. The mechanism (temperature 0 draws
  nothing) does not depend on the course.
- Whether the host can be made to start every prompt from one state, which is what would make answers
  repeat, was not tried.

## Files

- `seed.py`: the harness, with the rule in its docstring. It resumes from one line per call and runs a
  self-test in both directions before any command.
- `counts.json`: its report.
