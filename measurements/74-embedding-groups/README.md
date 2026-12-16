# Item 74: do embeddings group paraphrased passages correctly, and how fast?

Instrument: `measurements/74-embedding-groups/measure.py` (its docstring defines every count).
`aggregates.json` is the measurement: counts only, and `aggregate` refuses to write it if any quote
text appears in it. The raw runs, the hand-check sheet and its key hold quotes and stay in the
ignored run directory (`~/docker/overnight/projects/sightline/runs/74-2026-12-16/`).

**The outcome waits on the operator's marks.** This file reports what each model and cut-off
merges and how fast; whether the merges are *the same passage* is the operator's call, on the
179-pair sheet below. Nothing is built.

## Setup

- 2026-12-16, 06:01–06:08 MST (outside 23:45–00:30). Model host Ollama 0.40.21; `bge-m3:567m`
  (digest `790764642607`, 1,024 dimensions) and `nomic-embed-text:latest` (`0a109f422b47`, 768
  dimensions, with the `clustering: ` task prefix it is trained with). `num_ctx` 8192, batches of
  32 texts, one call at a time. `qwen4` was loaded on the host throughout; whether the pilot was
  generating at the same moment was not recorded, but each of the 630 calls' client wall time is within
  0.03 s of the host's own `total_duration` (median 0.013 s), so the calls did not queue.
- **What is embedded:** each passage group's shown text (item 73's
  `sightline.extract.groups.group_passages`, the verbatim quote at its first place). Clustering is
  within one criterion's groups only.
- **Clustering:** *leader* (the way a build would print a cluster, *one member verbatim, and N
  similar passages*): groups in 73's order join the most similar existing leader at or above the
  cut-off, so every member is at least the cut-off from the member a reader sees. *Single linkage*
  (connected components) is reported only to show chaining. *Containment* is a no-model
  comparison: one group's normalized text is a whole-word run inside another's.
- **Files.** The synthetic sample course (`examples/sample-report/review.json`, 3.1.3 pack), and the
  pilot host's six review files, read in place (`docker exec -i sightline python -`, the harness on
  stdin with 73's `groups.py` inlined byte for byte, since the deployed image `v0.1.3` predates
  item 73; it opens each file read-only and writes only to stdout). All six are the RSI pack.
  Numbered as item 73 numbered its three (pilot-1 to 3: 542, 1,484 and 3,366 quotes; the 73–76
  entry's two courses are pilot-2 and pilot-3); pilot-4 to 6 were written after 73 measured.
  73's grouping inside the container gave exactly 73's group counts (478, 1,251, 2,830), and the
  inlined source's SHA-256 (`983b04cdfec9…`) equals `origin/main`'s.
- **Self-test, passed on every run** (the run refuses to report otherwise): fast cosine against a
  naive one; leader and single linkage against brute-force references, including cut-offs above 1
  (nothing merges) and below −1 (one cluster); 73's grouping joins a planted pair; for each model,
  one text embedded twice has cosine 1.000, and a paraphrase is closer than an unrelated sentence
  (bge-m3 0.914 against 0.388; nomic 0.986 against 0.639). The `score` step was checked on
  throwaway marks: all *same* gives 1.0 at every cut-off, all *not* gives 0.0, and a mark that
  follows a similarity threshold gives a monotone rise.

## Share of groups merged, the six pilot files pooled (7,912 groups from 10,790 quotes)

`(groups − clusters) / groups`. *Worst pair* is the lowest similarity between two members of one
single-linkage cluster; *largest* is the most groups in one leader cluster; *containment pairs* is
how many leader merges are also a containment.

| | 0.80 | 0.85 | 0.88 | 0.90 | 0.92 | 0.94 | 0.95 | 0.96 | 0.97 |
|---|---|---|---|---|---|---|---|---|---|
| bge-m3, leader | 19.9 % | 11.4 % | 8.2 % | 6.4 % | 4.8 % | 3.6 % | 3.0 % | 2.4 % | 1.9 % |
| bge-m3, single linkage | 24.2 % | 13.1 % | 9.0 % | 6.9 % | 5.1 % | 3.8 % | 3.1 % | 2.6 % | 2.0 % |
| bge-m3, worst pair (single) | 0.41 | 0.57 | 0.66 | 0.66 | 0.75 | 0.79 | 0.86 | 0.86 | 0.93 |
| bge-m3, largest leader cluster | 13 | 8 | 8 | 7 | 6 | 5 | 5 | 5 | 4 |
| bge-m3, containment pairs | 284 | 202 | 151 | 127 | 97 | 79 | 69 | 56 | 39 |
| nomic, leader | 66.3 % | 45.8 % | 32.1 % | 23.6 % | 15.9 % | 10.0 % | 7.6 % | 5.8 % | 4.2 % |
| nomic, single linkage | 87.3 % | 63.5 % | 43.9 % | 30.6 % | 19.2 % | 11.2 % | 8.6 % | 6.3 % | 4.7 % |
| nomic, worst pair (single) | 0.43 | 0.46 | 0.52 | 0.60 | 0.72 | 0.82 | 0.82 | 0.86 | 0.88 |
| nomic, largest leader cluster | 63 | 34 | 14 | 10 | 9 | 9 | 8 | 7 | 5 |
| nomic, containment pairs | 275 | 328 | 332 | 323 | 254 | 193 | 151 | 114 | 82 |

Containment alone, no model: **10.6 %** (7,912 → 7,070).

## Groups → clusters, per file (leader)

| file | pack | quotes | groups | containment | bge 0.85 | bge 0.90 | bge 0.95 | nomic 0.85 | nomic 0.90 | nomic 0.95 |
|---|---|---|---|---|---|---|---|---|---|---|
| sample | 3.1.3 | 290 | 281 | 255 | 278 | 281 | 281 | 254 | 272 | 279 |
| pilot-1 | RSI | 542 | 478 | 458 | 439 | 460 | 468 | 340 | 423 | 454 |
| pilot-2 | RSI | 1,484 | 1,251 | 1,190 | 1,161 | 1,191 | 1,229 | 882 | 1,090 | 1,196 |
| pilot-3 | RSI | 3,366 | 2,830 | 2,556 | 2,524 | 2,679 | 2,765 | 1,305 | 2,058 | 2,655 |
| pilot-4 | RSI | 144 | 143 | 143 | 143 | 143 | 143 | 125 | 140 | 143 |
| pilot-5 | RSI | 1,375 | 936 | 808 | 833 | 883 | 909 | 457 | 690 | 854 |
| pilot-6 | RSI | 3,879 | 2,274 | 1,915 | 1,907 | 2,047 | 2,159 | 1,180 | 1,647 | 2,009 |

Every cut-off, both clusterings and every row are in `aggregates.json`
(`files[].models[model].cutoffs[cut]`).

## Groups → clusters per row, the entry's two courses (leader)

| row | pilot-2 quotes → groups | containment | bge 0.85 / 0.90 / 0.95 | nomic 0.85 / 0.90 / 0.95 | pilot-3 quotes → groups | containment | bge 0.85 / 0.90 / 0.95 | nomic 0.85 / 0.90 / 0.95 |
|---|---|---|---|---|---|---|---|---|
| RSI 1 | 107 → 103 | 98 | 96 / 100 / 101 | 72 / 90 / 100 | 236 → 142 | 123 | 128 / 134 / 139 | 63 / 102 / 131 |
| RSI 2 | 80 → 65 | 63 | 60 / 64 / 64 | 49 / 58 / 64 | 136 → 116 | 92 | 97 / 105 / 107 | 54 / 79 / 101 |
| RSI 3 | 54 → 47 | 44 | 46 / 46 / 47 | 38 / 42 / 47 | 148 → 135 | 127 | 124 / 129 / 134 | 84 / 108 / 129 |
| RSI 4 | 333 → 304 | 295 | 287 / 290 / 300 | 200 / 267 / 292 | 646 → 516 | 428 | 448 / 485 / 503 | 199 / 343 / 482 |
| RSI 5 | 239 → 213 | 207 | 208 / 210 / 212 | 162 / 198 / 210 | 505 → 448 | 410 | 398 / 426 / 437 | 206 / 333 / 421 |
| RSI 12 | 12 → 10 | 9 | 9 / 10 / 10 | 8 / 8 / 10 | 28 → 17 | 17 | 14 / 16 / 17 | 11 / 14 / 15 |
| RSI 13 | 35 → 21 | 19 | 19 / 20 / 20 | 16 / 18 / 20 | 111 → 100 | 98 | 91 / 95 / 96 | 44 / 71 / 95 |
| RSI 14 | 41 → 14 | 10 | 10 / 12 / 13 | 7 / 9 / 13 | 54 → 38 | 38 | 30 / 33 / 36 | 20 / 29 / 34 |
| RSI 15 | 285 → 235 | 219 | 213 / 219 / 230 | 168 / 202 / 221 | 790 → 679 | 624 | 612 / 649 / 671 | 308 / 504 / 642 |
| RSI 16 | 127 → 99 | 95 | 81 / 85 / 95 | 64 / 75 / 85 | 251 → 232 | 222 | 210 / 224 / 227 | 109 / 169 / 220 |
| RSI 17 | 145 → 114 | 105 | 106 / 109 / 111 | 78 / 99 / 108 | 355 → 319 | 294 | 291 / 300 / 313 | 167 / 243 / 301 |
| RSI 18 | 26 → 26 | 26 | 26 / 26 / 26 | 20 / 24 / 26 | 106 → 88 | 83 | 81 / 83 / 85 | 40 / 63 / 84 |

## How fast

Calls of up to 32 texts; no measured call loaded a model (largest `load_duration` 0.012 s).

| file | groups | bge calls | bge median / max s per call | bge ms per text | bge s per course | nomic calls | nomic median / max s per call | nomic ms per text | nomic s per course |
|---|---|---|---|---|---|---|---|---|---|
| sample | 281 | 32 | 0.18 / 0.89 | 28 | 7.9 | 32 | 0.09 / 0.44 | 14 | 4.0 |
| pilot-1 | 478 | 20 | 0.92 / 1.01 | 30 | 14.4 | 20 | 0.46 / 0.54 | 15 | 7.3 |
| pilot-2 | 1,251 | 46 | 0.96 / 1.12 | 31 | 38.4 | 46 | 0.48 / 0.51 | 15 | 18.9 |
| pilot-3 | 2,830 | 95 | 0.97 / 1.10 | 30 | 86.4 | 95 | 0.48 / 0.57 | 15 | 43.1 |
| pilot-4 | 143 | 12 | 0.39 / 0.79 | 30 | 4.3 | 12 | 0.20 / 0.40 | 16 | 2.2 |
| pilot-5 | 936 | 35 | 0.90 / 1.04 | 30 | 27.7 | 35 | 0.44 / 0.50 | 14 | 13.5 |
| pilot-6 | 2,274 | 75 | 0.93 / 1.08 | 30 | 67.2 | 75 | 0.47 / 0.53 | 15 | 33.6 |

The similarities and both clusterings, in pure Python with `math.sumprod` (no numpy in the image),
added about 10 s to files 1–3 together and 6 s to files 4–6 (run wall time less the calls' sum).
For scale: item 68 measured 4,473 s of model time for 16 routed rows of the sample course. Speed
does not decide this item.

## What it shows, before the marks

- **Single linkage is out.** It chains: at 0.80 it puts pairs at 0.41 (bge-m3) and 0.43 (nomic)
  into one cluster, and even at 0.95 pairs at 0.86 and 0.82. A build would print one member and
  say *and N similar passages*, which is only true when every member is near the one printed; the
  leader clustering guarantees that, so the sheet samples leader pairs.
- **The two models' scales differ.** nomic puts an unrelated sentence at 0.64 from the self-test's
  anchor where bge-m3 puts it at 0.39, and its pairs sit higher throughout: nomic at 0.95 merges
  about what bge-m3 does at 0.88 (7.6 % against 8.2 %). The same cut-off is not the same claim on
  the two models.
- **The volume at stake is small at the cut-offs a reader could trust.** Item 73 already took
  10,790 pilot quotes to 7,912 groups. bge-m3 takes a further 6.4 % at 0.90 and 3.0 % at 0.95.
  Containment alone, with no model, takes 10.6 %; its merges were not in the hand-check sample.
- **No pilot PDF changes either way today.** The RSI pack prints no criterion in full (item 78),
  so clusters would reach the workbook and the review screen only, until 78 is decided.

## The hand-check sample (not committed)

`runs/74-2026-12-16/sheet.csv`: **179 pairs** of a leader and a member that a model merges at some
cut-off, from the six pilot files, stratified by similarity band (`[0.80, 0.85)` … `[0.97, 1.0]`),
10 per model and band (seed 74, one pair drawn for both). The sheet shows only the row and the two
texts, in shuffled order; `key.csv` holds the file, both models' similarities, the cut-offs each
model merges the pair at and the model it was drawn for. The operator marks each pair `same` or
`not` (*would a reader take these as the same passage?*). Then:

    uv run python measurements/74-embedding-groups/measure.py score \
        --sheet runs/74-2026-12-16/sheet.csv --key runs/74-2026-12-16/key.csv \
        --aggregates measurements/74-embedding-groups/aggregates.json

reports, per model and cut-off, the marked pairs and the share of merges estimated *same*: each
band's marked share, weighted by that band's count among the cut-off's pilot merges
(`pilot_merged_pairs_by_band`). Ten pairs a band gives a coarse estimate (one mark moves a band by
0.1); a band whose share is in doubt can be widened by raising `PER_BAND` and re-running
`aggregate`, which draws the same first pairs again.

## What it could not determine

- Whether any merge is correct: that is the marks.
- Whether containment merges are correct: not sampled.
- Whether the host was serving the pilot's own calls during the run (timing is "a shared host on
  a weekday morning", one run).
- Thresholds below 0.80, which the entry did not ask for; bge-m3 placed the self-test's paraphrase
  at 0.914.
