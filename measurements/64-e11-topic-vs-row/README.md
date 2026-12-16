# Item 64: E11's topic pass against the row pass for ASFE 1 and RSI 2

Instrument: `scripts/measure_topic_vs_row.py` (its docstring says what each count means). Course:
the synthetic sample course, `examples/sample-course`, only. Model: `qwen4:35b-a3b-q4_K_M`, digest
`2590105c1e3f…`, thinking pinned on, on the shared model host, Ollama 0.40.21, 2026-12-15 between
18:13 and 20:10 MST. Concurrency 1. Each subject runs the shipped code: E11 through
`run_extractors(only=["E11"])`, each row through `answer_request` with the request the shipped pack
routes on the sample course.

Files: `run1.json` and `run2.json` are the measurement, `control1.json` is the positive control.
Each was assembled with `merge` from parts run per body collection (`--keep`), so that one command
fits the session's ten-minute limit on a host about 60 s a call; a part's calls are the whole
pass's calls for those passages, and `merge` refuses parts that do not cover every collection once.
`run1`'s E11 part ran over the whole course before `--keep` existed; its `kept` field was filled in
by hand with every collection, which is what it ran over.

## The measurement (`compare run1.json run2.json`)

| run | subject | calls | failed calls | call s | verified | discarded | completion tokens |
|---|---|---|---|---|---|---|---|
| 1 | E11 | 3 | 0 | 163.8 | 0 | 0 | 204 |
| 1 | ASFE 1 (row pass) | 15 | 0 | 1003.5 | 0 | 0 | 2209 |
| 1 | RSI 2 (row pass) | 15 | 0 | 1016.8 | 0 | 0 | 2645 |
| 2 | E11 | 3 | 0 | 187.4 | 0 | 0 | 204 |
| 2 | ASFE 1 (row pass) | 15 | 0 | 1030.8 | 0 | 0 | 2209 |
| 2 | RSI 2 (row pass) | 15 | 0 | 1055.6 | 0 | 0 | 2645 |

All three answer "no evidence found", in both runs, with no discard. The completion-token counts are
identical between the runs, so the two runs agree token for token in length; the seconds differ by
2–15 %, which is the shared host, not the work.

**This null is correct.** The sample course's three assessment bodies with text (Reflection 1, Lab
Report, Module 2 Quiz; Final Project has none) state what to submit and how it is marked, and name
no objective. Nothing else in the course does either: a case-insensitive search of every body for
"objective", "outcome" and "able to" finds 0 matches. So the null on this course is a measurement of
a course with nothing to find, which is why the control below exists.

## The positive control (`--plant`, `control1.json`)

Two invented sentences appended in memory to two assessment bodies (`PLANTED` in the script):
an objective named in the Lab Report and a "you will be able to" in the Module 2 Quiz.

| subject | calls | call s | verified | discarded |
|---|---|---|---|---|
| E11 | 3 | 171.9 | 2 | 0 |
| ASFE 1 (row pass) | 15 | 1021.5 | 2 | 0 |
| RSI 2 (row pass) | 15 | 1035.2 | 2 | 0 |

Each subject quoted both planted sentences, exactly, and nothing else. E11's two quotes are both
in each row pass (2 / 2 by span overlap), and each row pass's two are both in E11's.

## What it says, and what it cannot

* **On this course and its control, E11 adds no quote the row pass lacks, and misses none the row
  pass has** on E11's own ground (assignments and quizzes). Its difference is price: 3 calls against
  15 per row, about a sixth of the seconds. It reads the 3 assessment passages; a row pass reads all
  15.
* **What E11 cannot do by design:** a row pass may quote an objective from a page or the syllabus
  that bears on the row; E11 never will, because a page is not an assessment's information. On this
  course no row pass quoted anything outside an assessment, so the difference did not arise.
* **Not determined.** Sample size is one synthetic course with three assessment passages, two
  planted positives, and one model. Whether E11's narrower question finds statements the row pass
  passes over, or rejects the row pass's off-target quotes, needs assessments that state objectives
  in more varied ways than two planted sentences; a pilot course is where that would show, and no
  pilot data was used here. The per-call seconds (55–70 s) are well above item 68's pilot median
  of 18 s; another client's model (`bge-m3`) was resident on the host during the run, and queueing
  behind it is inside every latency here.
