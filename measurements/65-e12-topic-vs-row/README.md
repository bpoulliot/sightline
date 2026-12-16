# Item 65: E12's topic pass against the row pass for ENIN 7 · ENIN 8 and RSI 15 · 16

Instrument: `scripts/measure_topic_vs_row.py --item 65` (its docstring says what each count means).
Course: the synthetic sample course, `examples/sample-course`, only. Model: `qwen4:35b-a3b-q4_K_M`,
digest `2590105c1e3f…`, thinking pinned on, on the shared model host, Ollama 0.40.21, 2026-12-15
between 20:26 and 23:18 MST. Concurrency 1. Each subject runs the shipped code: E12 through
`run_extractors(only=["E12"])`, each row through `answer_request` with the request the shipped pack
routes on the sample course.

Files: `run1.json` is the measurement, `control1.json` the positive control, `run2-e12.json` a
second run of E12 alone. `run1` and `control1` were assembled with `merge` from one part per
subject, each over every body collection, so that each command fit the session's limits on a host
about 65 s a call.

## The measurement (`compare run1.json`)

| subject | calls | failed calls | call s | verified | discarded | completion tokens |
|---|---|---|---|---|---|---|
| E12 | 13 | 0 | 828.4 | 17 | 0 | 5679 |
| ENIN 7 (row pass) | 15 | 0 | 965.5 | 17 | 0 | 8388 |
| ENIN 8 (row pass) | 15 | 0 | 931.3 | 6 | 0 | 4780 |
| RSI 15 (row pass) | 15 | 0 | 1007.9 | 17 | 0 | 8388 |
| RSI 16 (row pass) | 15 | 0 | 942.6 | 6 | 0 | 4780 |

| row | E12's quotes the row pass also has | row quotes E12 also has (all in kinds E12 reads) |
|---|---|---|
| ENIN 7 / RSI 15 | 13 / 17 | 11 / 17 |
| ENIN 8 / RSI 16 | 8 / 17 | 6 / 6 |

**ENIN 7 and RSI 15 are one subject twice, and so are ENIN 8 and RSI 16.** Each pair's criterion
text is word for word the same (RSI is 3.1.3 at lower resolution, SPEC §03), so the row pass sends
the same prompts; the two returned the same spans and the same completion tokens, call for call
(`replicate run1.json run1-rsi15.json` and the same for 16). That makes each pair a run-to-run
replicate of the row pass on this host: 17 / 17 and 6 / 6 both ways, no difference to explain.

**What E12 has that no row pass has** (4): "Read this page in full before starting the debate"
(the week 3 Overview page), "Submit your lab report as a PDF" and "Use the report template from
the module 2 materials" (Lab Report), "You may consult the reading while you work" (Module 2 Quiz).
The last is the only one that is an option given to a learner; the other three are instructions.

**What the ENIN 7 / RSI 15 row pass has that E12 does not** (6): the four activity names in the
Course Schedule's table ("Reflection 1", "Module 2 Quiz", "Debate post", "Final project"), "Office
hours are listed on the Modules page and are subject to change" (Start Here) and "Read the attached
document before attempting the quiz" (Week 2 Materials). All six are in kinds E12 reads; it passed
over them. None names a mode of interaction or a choice. The row pass also quotes the Reflection 1
and Week 3 Debate instructions as one span each where E12 quotes each sentence apart; span overlap
counts those as shared.

**The ENIN 8 / RSI 16 row pass's 6 quotes are all in E12's 17.**

**E12's computed counts on run 1** (the word tables applied to its verified quotes): 17 statements
across 8 artifacts; by mode self-reflection 2, one-on-one 0, small group 0, whole class 0, no mode
named by the table 15; naming the instructor 0, peers 4, a choice 1 ("Everything else is
optional."). "You may consult the reading" is not counted as a choice: "may" is not in the table,
because it is too common a word to read as an option offered. Those counts are what a reviewer sees
beside the quotes, and they describe this course correctly: it asks for reflection and replies to
classmates and names no group, partner or whole-class activity.

## The positive control (`--plant`, `control1.json`)

Two invented sentences appended in memory to two bodies (`STUDIES["65"].planted`): a small group in
the Week 3 Debate discussion, and a choice offered together with a one-on-one call with the
instructor in the Lab Report.

| subject | calls | call s | verified | discarded | planted sentences quoted |
|---|---|---|---|---|---|
| E12 | 13 | 829.7 | 18 | 0 | 2 |
| ENIN 7 (row pass) | 15 | 1017.3 | 20 | 1 | 2 |
| ENIN 8 (row pass) | 15 | 942.4 | 8 | 1 | 2 |
| RSI 15 (row pass) | 15 | 979.6 | 20 | 1 | 2 |
| RSI 16 (row pass) | 15 | 1004.2 | 8 | 1 | 2 |

Every subject quoted both planted sentences, exactly. E12's counts moved as the tables say they
should: one-on-one 0 → 1, small group 0 → 1, a choice 1 → 2, the instructor 0 → 1. Each row pass's
one discard is the prompt's own header line for the Week 3 Debate ("Week 3 Debate — a course
discussion, in 3. Analysis"), quoted back by the model and correctly refused: it is not in the
passage. Planting moved other quotes in the two changed bodies as well, since one changed body
changes that call's whole answer: E12 dropped "Use the report template …" from the Lab Report; the
row passes stopped quoting the Week 3 Debate's instructions as one two-sentence span and quoted its
sentences apart (ENIN 7 / RSI 15 both sentences, ENIN 8 / RSI 16 only "Reply to one classmate …").
Nothing outside the two changed bodies moved, in any subject.

## E12 run to run (`replicate run1.json run2-e12.json`)

| subject | quotes (1 / 2) | discarded (1 / 2) | completion tokens (1 / 2) | 2's quotes in 1 | 1's quotes in 2 |
|---|---|---|---|---|---|
| E12 | 17 / 17 | 0 / 0 | 5679 / 5679 | 17 / 17 | 17 / 17 |

Run 2 took 814.5 s of calls against run 1's 828.4. With the two row-pass pairs above, every subject
here answered the same twice on this host, so the noise floor is zero, and every difference in the
tables above is a difference between the passes, not between samples.

## What it says, and what it cannot

* **E12's pass and the row passes overlap but are not the same pass.** Against the ENIN 8 / RSI 16
  row (varied learner interactions), E12 has everything the row pass has, and 9 quotes more.
  Against the ENIN 7 / RSI 15 row (varied activities and options), each has quotes the other lacks: E12 has 4
  the row lacks, the row has 6 E12 lacks, and none of those 10 names a mode of interaction.
* **What E12 adds that no row pass can:** the computed counts by mode, people and choice. On this
  course they read "self-reflection 2, every other mode 0", the observation a reviewer of ENIN 8
  needs. A row pass returns quotes and no counts.
* **Price:** 13 calls against 15 per row, about 830 s against 930–1010 s on this host. E12 sends no
  announcement. For a 3.1.3 review E12 is one pass where ENIN 7 and ENIN 8 are two; for an RSI
  review the same holds for rows 15 and 16. Since item 67 E12 runs only from
  `python -m sightline.extract`, so this price is paid only when someone runs it.
* **Not determined.** Sample size is one synthetic course with 15 passages, two planted positives,
  and one model. Whether the word tables count real courses' interaction language correctly (a
  "breakout room", a "think-pair-share", a "peer review" with no named partner) needs real
  activities, which this course does not have; no pilot data was used here. The per-call seconds
  (about 55–80 s) include queueing on the shared host.
