# Item 68: thinking off on qwen4, against thinking on

Instrument: `measurements/68-thinking-off/measure.py` (its docstring defines every count). Course:
the synthetic sample course, `examples/sample-course`, only. Model: `qwen4:35b-a3b-q4_K_M`, digest
`2590105c1e3f…`, on the shared model host, Ollama 0.40.21, `num_ctx` 32768 pinned on every call,
concurrency 1, temperature 0 (the shipped client's). 2026-12-16, first subject started 00:40 MST,
last row finished 05:31 MST; nothing ran between 23:45 and 00:30.

Each subject is one routed row passed over the course by the shipped loop
(`run_extractor` over a `RowExtractor`, the batch's call path) with the thinking pin set to `ON` or
`OFF`, which is the only argument that differs from `answer_request`. Order within a row: on 1,
off 1, on 2, off 2, back to back.

Files: `aggregates.json` is the measurement (`aggregate` over the run's `subjects.jsonl`, which
stays in the ignored run directory with the per-call cache); `probe.jsonl` is the diagnostic below.

## Coverage, and what it is not

16 distinct rows: all 11 rows the RSI pack routes on the sample course, and the first 5 of the 35
3.1.3 rows whose prompts differ from every RSI row's (COAL 2, 3, 4, 6, 7). Eleven 3.1.3 rows send
the same prompts as an RSI row, call for call (`plan`), so the 16 answer **27 of the 57** routed
rows. The other 30 3.1.3 rows (GSOV 3 onward) were not run: at about 25 minutes a row on the
contended host, the whole plan did not fit one session, and the run stopped starting rows at
05:30 by design (`--no-new-row-after`). 15 passages a row, 240 calls per pin and run, 960 in all.

## The measurement

| pin, run | calls | verified | discarded | schema failures | host failures | reasoning in `content` | `thinking` returned | completion tokens | median / mean tokens per call | median host s per call (prompt + generation) | wall s (sum) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| on 1 | 240 | 76 | 1 | 0 | 0 | 0 | 240 | 58 517 | 137 / 244 | 3.9 | 4 473 |
| on 2 | 240 | 78 | 1 | 0 | 0 | 0 | 240 | 58 306 | 135 / 243 | 3.8 | 4 544 |
| off 1 | 240 | 48 | 0 | 0 | 0 | 0 | 0 | 3 573 | 7 / 15 | 0.9 | 3 573 |
| off 2 | 240 | 48 | 0 | 0 | 0 | 0 | 0 | 3 573 | 7 / 15 | 0.9 | 3 395 |

| recall (quotes of the second kept by the first) | quotes |
|---|---|
| on 2 of on 1 | 76 / 76 |
| on 1 of on 2 | 75 / 78 |
| off 2 of off 1 | 48 / 48 |
| **off 1 of on 1** | **42 / 76** |
| off 2 of on 1 | 42 / 76 |
| off 1 of on 2 | 42 / 78 |
| on 1 of off 1 | 37 / 48 |

| row (rows with the same prompts) | tier | verified on 1 / on 2 / off 1 / off 2 | on 1's quotes off 1 keeps | completion tokens on 1 / off 1 |
|---|---|---|---|---|
| RSI 1 (COAL 1) | B | 0 / 0 / 0 / 0 | — | 2 470 / 105 |
| RSI 2 (COAL 5) | B | 0 / 0 / 0 / 0 | — | 2 228 / 105 |
| RSI 3 (GSOV 1) | B | 2 / 2 / 0 / 0 | 0 of 2 | 3 116 / 105 |
| RSI 4 (GSOV 4) | B | 24 / 24 / 8 / 8 | 11 of 24 | 8 319 / 370 |
| RSI 12 (ENIN 1) | B | 0 / 0 / 0 / 0 | — | 1 306 / 105 |
| RSI 13 (ENIN 3) | B | 4 / 6 / 3 / 3 | 3 of 4 | 2 819 / 204 |
| RSI 14 (ENIN 4) | B | 3 / 3 / 1 / 1 | 1 of 3 | 2 486 / 133 |
| RSI 15 (ENIN 7) | C | 17 / 17 / 13 / 13 | 11 of 17 | 8 770 / 588 |
| RSI 16 (ENIN 8) | C | 5 / 4 / 4 / 4 | 4 of 5 | 4 626 / 276 |
| RSI 17 (ASFE 2) | B | 17 / 17 / 8 / 8 | 11 of 17 | 5 602 / 473 |
| RSI 18 (ASFE 4) | B | 0 / 0 / 0 / 0 | — | 2 248 / 105 |
| COAL 2 | B | 0 / 0 / 0 / 0 | — | 2 822 / 105 |
| COAL 3 | B | 2 / 2 / 0 / 0 | 0 of 2 | 2 617 / 105 |
| COAL 4 | B | 0 / 1 / 10 / 10 | — | 3 450 / 543 |
| COAL 6 | B | 2 / 2 / 1 / 1 | 1 of 2 | 3 788 / 146 |
| COAL 7 | C | 0 / 0 / 0 / 0 | — | 1 850 / 105 |

RSI alone: on 1 has 72 quotes, off 1 keeps 41 of them.

## What it shows

**No leak.** Not one of the 480 thinking-off calls put reasoning in `message.content`, and none
returned a `thinking` field: each `content` was the schema's JSON and nothing else. The gemma4
failure of SPEC §06 does not occur on qwen4 under the format constraint. Nor did it in the probe
without it (below). Every one of the 960 calls ended `stop`; no schema failure, no host failure.

**Thinking off does not keep the quotes.** Off keeps 42 of thinking on's 76 run-1 quotes and loses
34 (45 %). The on-against-on difference is 0 lost one way and 3 the other (on 2 has two more in
RSI 13 and one in COAL 4), so the loss is about ten times the run-to-run floor. It is not one
row: in every one of the 9 rows where on 1 quoted anything, off lost at least one quote, and in
RSI 3 and COAL 3 it lost them all. What off passes over is plainly on the criterion, for example
RSI 3's "All work is submitted through this Canvas site." and the help-desk line on Start Here,
RSI 14's "Office hours are listed on the Modules page and are subject to change.", RSI 13's
"Reply to one classmate who took the other position."

**What off adds is mostly one row.** Off has 11 quotes on lacks: 10 in COAL 4 ("Learning materials
and activities demonstrably support the achievement of module and course objectives"), where it
quotes the week 3 reading's sentences one by one and on quotes none of them in run 1 and one in
run 2; and one in RSI 15 (the reflection rubric's description).

**Thinking off is exactly repeatable; thinking on nearly so.** The two off runs returned the same
quotes and the same completion tokens on all 240 calls. The two on runs matched completion tokens
on 184 of 240 calls and their quotes on all but 3.

**The tokens fall sixteen-fold; the time on a shared host falls about a quarter.** Per run, off
generates 3 573 completion tokens against about 58 400 (a median 7 a call, `{"findings": []}`,
against 136). The host's own prompt-plus-generation time falls from a median 3.9 s a call to 0.9 s
and from about 1 560 s to 262 s a run. The wall time, which is what a batch waits, fell only from
about 4 500 s to 3 500 s a run (−23 %): most of every call's wall time was queueing behind the
host's other clients. Another `/api/chat` client on this machine (the production Sightline
container was running) and a `/v1/chat/completions` client called the host throughout, by its
request log, and Ollama's `load_duration` read 0, so
the queue wait sits inside `total_duration` and is not separable per call. A quiet host would
show a larger cut in wall time. This run cannot say how much.

## The probe: thinking off without the format constraint

On the 12 passages where off 1 missed a quote of on 1's (28 of on 1's quotes between them), the
same prompts with thinking off and **no** `format` field (`probe`):

| | on 1's quotes kept | schema failures | reasoning in `content` | median completion tokens |
|---|---|---|---|---|
| off, with the format constraint (the run) | 10 / 28 | 0 | 0 | 7 |
| off, no format constraint (the probe) | 11 / 28 | 5 / 12 | 0 / 12 | 73 |

So the format grammar is not what makes thinking off pass the quotes over. Without it, off still
keeps about as few, and 5 of the 12 replies break the schema (findings that carry `passage` in
place of `quote`). Still no reasoning in `content`.

## What it cannot show

One synthetic course, 15 passages, 16 of 46 distinct rows. The 30 3.1.3 rows not run, real
courses' longer and less tidy pages, and any other model are not measured. The seconds are a
contended host's and do not separate queueing from work beyond the host's own durations. Whether
some other way of turning thinking down (a smaller thinking budget, a different prompt) keeps
the quotes was not asked; this measures the pin, `think: false`, only. No pilot data, no Canvas.

## Reproduce

    uv run python measurements/68-thinking-off/measure.py selftest
    uv run python measurements/68-thinking-off/measure.py run --model qwen4:35b-a3b-q4_K_M \
        --endpoint <host> --num-ctx 32768 --no-new-row-after <YYYY-MM-DDTHH:MM> \
        --stop-starting-after 330 --out <run dir>/subjects.jsonl    # repeat until it stops
    uv run python measurements/68-thinking-off/measure.py probe <run dir>/subjects.jsonl \
        --model qwen4:35b-a3b-q4_K_M --endpoint <host> --num-ctx 32768 --out <run dir>/probe.jsonl
    uv run python measurements/68-thinking-off/measure.py aggregate <run dir>/subjects.jsonl \
        --json measurements/68-thinking-off/aggregates.json

`--stop-starting-after` ends a command between calls, never during one, and the per-call cache
resumes the subject it stopped in; it is how the run fitted a session's command time limit
without abandoning a call queued behind another client.
