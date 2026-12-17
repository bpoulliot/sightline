# Item 87 — per-row search guidance, measured on the pilot prompt test set

**Outcome: guidance is switched on for RSI rows 1 and 15 and left off for the other nine.** The
operator approves the drafts and this decision in review (PR #108); nothing here is a release.

## Setup

- **Set:** item 89's pilot set, chosen by rule `pilot-1` for this item on 2026-12-16 (the first time
  it was chosen): 8 cached pilot courses, 2 artifacts each, **17 passages**. The set file lives in
  the data volume only (`runs/prompt-set/pilot/set.json`), by identifier and hash.
- **Rows:** the 11 routed RSI rows (1, 2, 3, 4, 12, 13, 14, 15, 16, 17, 18), so at most 187 calls a
  run. 3.1.3 has no drafts and was not asked.
- **Host and model:** the Jetson, Ollama 0.40.21, `qwen4:35b-a3b-q4_K_M` (digest `2590105c1e3f…`),
  `num_ctx` 32768, thinking pinned by capability as the batch pins it. Concurrency 1, no Sightline run
  active (the command checks the run store and refuses otherwise).
- **Reference:** `promptset reference --set pilot --guidance none`, recorded with an image built from
  origin/main at `7c098b0`. That code had no guidance, and its 57 routed asks hash identically to this
  branch's under `--guidance none`. Two runs, 23:12 to 00:09 UTC.
- **Candidate:** `promptset run --set pilot --guidance drafts`, from this branch's image, every draft
  sent whether switched on or not. One run, 00:10 to 00:37 UTC.
- **Scoring:** item 33's overlap rule (`promptset.core.compare`). A reference quote is *kept* when a
  guided quote in the same passage overlaps its span.

`counts.json` is the harness's own counts-only report (guided run against reference run 1, with run 2
against run 1 as the noise). `decision.json` is `decide.py`'s output. `decide.py` scores the guided
run against **both** reference runs, applies the rule below, and runs a self-test in both directions
first. The rule was written into `decide.py` before the guided run was read. `decide.py` was
reformatted by black after it ran; no line of its logic changed.

## The rule

A row is switched on when it loses no more of reference run 1's quotes than run 2 loses against
run 1, **and** no more of run 2's than run 1 loses against run 2. A row whose reference runs hold no
quote is *not measurable* and stays off. No row was in that state here.

## Results

**The two unguided runs were span-identical on every row** (0 lost, 0 gained, either way). Both took
about 28 minutes of host time, so run 2 asked the host and did not replay run 1. The noise floor is
therefore **zero**, and a row passes only if guidance loses no quote at all.

| RSI row | tier | reference quotes (run 1 = run 2) | guided quotes | kept | lost | gained | decision |
|---|---|---|---|---|---|---|---|
| 1 | B | 11 | 6 | 11 | 0 | 1 | **on** |
| 2 | B | 10 | 3 | 3 | 7 | 0 | off |
| 3 | B | 21 | 10 | 14 | 7 | 0 | off |
| 4 | B | 38 | 25 | 23 | 15 | 1 | off |
| 12 | B | 1 | 0 | 0 | 1 | 0 | off |
| 13 | B | 16 | 12 | 12 | 4 | 0 | off |
| 14 | B | 11 | 7 | 10 | 1 | 0 | off |
| 15 | C | 36 | 49 | 36 | 0 | 11 | **on** |
| 16 | C | 11 | 10 | 9 | 2 | 1 | off |
| 17 | B | 25 | 18 | 17 | 8 | 2 | off |
| 18 | B | 7 | 6 | 6 | 1 | 0 | off |
| **all** | | **187** | **146** | **141** | **46** | **16** | 2 on, 9 off |

One passage's answer had a quote discarded by verification in the guided run (row 4). No passage
failed in any run.

**What it says, as counts.** With guidance, the model returned fewer quotes on 10 of 11 rows (all but
15) and lost some of the reference's on 9. On row 1 it returned 6 quotes where the reference had 11, and the 6
overlap all 11: they are longer spans covering the same places. On row 15 (Tier C) it kept all 36
and returned 11 more. Guidance as drafted mostly **narrows**. That is what *Does not count* lines
ask for, and the item's bar counts every narrowing that drops a reference quote as a loss.

## What this could not determine

- **Whether a lost quote was one a reviewer would have wanted.** The reference is the unguided
  prompt's answer, not a judged truth; item 88's gold set is the instrument for that, and it does
  not exist yet. A lost quote may be one the *Does not count* line was written to exclude.
- **Whether a gained quote bears on the row.** Gains are verified quotes, but nobody has read them.
- **The guided prompt's own run-to-run variation.** One guided run was made. The two unguided runs
  were identical, which suggests this host and model are repeatable at these settings, but that
  was not measured for the guided prompt.
- **Sample size.** 17 passages from 8 courses. A row that lost 1 quote (12, 14, 18) lost it on one
  passage, and a row's decision rests on few passages.
- **Anything about 3.1.3.** No 3.1.3 drafts were written and none were measured.

## Re-running it

```sh
# in the app's data volume, from a build of this branch
python -m sightline.promptset reference --set pilot --model <model> --guidance none --rows <RSI rows>
python -m sightline.promptset run --set pilot --model <model> --guidance drafts --json --rows <RSI rows>
python measurements/87-row-guidance/decide.py <data>/runs/prompt-set/pilot/reference.json \
    <data>/runs/prompt-set/pilot/candidate-<stamp>.json
```

The candidate file this decision was made from is `candidate-20261217T003713Z.json` in the pilot data
volume. It holds spans and counts, no text.
