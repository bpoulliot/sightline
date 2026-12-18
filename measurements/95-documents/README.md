# Item 95 — the document filter: calls, and quotes kept and lost

Two measurements. Neither commits course text: `calls.json` is from the synthetic sample course,
and `pilot.json` is counts only, by course ordinal and row code.

## Calls per course on the sample course (`calls.py`, no model)

`uv run python measurements/95-documents/calls.py > measurements/95-documents/calls.json`

*Before* is the request set as origin/main built it before item 95 (only the locating rows read
files, and all of them); *after* is this branch with the shipped terms. The bundle carries no file
bytes, so nothing can be read and nothing changes; the second run gives the sample's three files
synthetic text (`tests/test_row_documents.py`, `SAMPLE_FILES`). A self-test refuses to report if the
bundle moves or the run with files does not.

| Pack | Bundle, before → after | With files, before → after |
|---|---|---|
| `uccs-oscqr-rsi` | 165 → 165 | 168 → 183 |
| `uccs-oscqr-3-1-3` | 690 → 690 | 696 → 726 |

With files, the locating rows (RSI 1, COAL 1, COAL 2) read fewer passages than before (18 → 16:
their terms send the syllabus and not the reading or the rubric); every other row reads more.
`calls.json` has each row's passages and the files it reads and does not ask.

## Quotes the filter keeps and loses on the pilot courses (`pilot_documents.py`)

- **Run:** 2026-12-18 05:10–05:44 UTC, image built from this branch, the app's data volume mounted
  read-only, no Sightline run active (`active_runs` 0), the Jetson (Ollama 0.40.21),
  `qwen4:35b-a3b-q4_K_M` (digest `2590105c1e3f…`), `num_ctx` 32768, thinking pinned by capability,
  concurrency 1, no kept answers. 231 calls in 2,016 s.
- **Sample (rule `docs-1`):** the 8 courses of item 89's pilot set; in each, every passage of every
  readable Word and PDF file ranked by `sha256(cache path NUL file id NUL part)`, the first 3. That
  is 21 passages in 16 files, 3 from each of the 7 courses with a readable file (course 7 of the
  set has none; `pilot.json` `courses`). Each passage was asked of the 11 routed RSI rows
  alone (the corpus restricted to it on the read side), **with the filter off**. Whether the
  shipped terms send the pair was computed apart, from the whole file's name and text.
- **Scoring:** a verified quote in a pair the terms send is *kept*; one in a pair they skip is
  *lost*. The filter decision is deterministic, so one run classifies every quote; run-to-run
  variation moves how many quotes there are, not which side they fall on. Whether a lost quote is
  one a reviewer wants is not known (item 88's gold set will say).
- **Self-test, both directions:** a synthetic file named for row 1's term is sent, one matching no
  term is not, and with the filter off both are; the report is refused unless it is counts only.

| Row | Pairs sent / skipped | Kept | Lost |
|---|---|---|---|
| 1 | 18 / 3 | 15 | 0 |
| 2 | 11 / 10 | 0 | **4** |
| 3 | 14 / 7 | 30 | 0 |
| 4 | 16 / 5 | 48 | 0 |
| 12 | 14 / 7 | 9 | 0 |
| 13 | 13 / 8 | 16 | **2** |
| 14 | 19 / 2 | 19 | 0 |
| 15 | 17 / 4 | 15 | **11** |
| 16 | 14 / 7 | 13 | 0 |
| 17 | 15 / 6 | 20 | 0 |
| 18 | 11 / 10 | 0 | **8** |
| **All** | **162 / 69** | **185** | **25** |

**Decision, by the entry's rule** ("a row that loses quotes gets terms added or `filter: false`"):
RSI 2, 13, 15 and 18 ship `filter: false`, and so do their 3.1.3 copies (COAL 5, ENIN 3, ENIN 7,
ASFE 4), whose text and terms are the same. Adding terms instead would need the lost quotes' words,
which a counts-only report does not carry; their drafted terms stay in the maps beside
`filter: false` for a later revision. The other seven rows lost nothing on 21 passages, which does
not show they never will. 3.1.3's other rows were not asked here.

### Re-running

```sh
docker build --target dev -t sightline:candidate .
docker run --rm --name sl-pilot-docs --memory 2g \
  --mount type=volume,src=<the app's data volume>,dst=/data,readonly \
  --mount type=bind,src="$PWD/measurements/95-documents",dst=/m,readonly \
  -e SIGHTLINE_DATA_DIR=/data -e OLLAMA_BASE_URL=<host> -e OLLAMA_NUM_CTX=32768 \
  sightline:candidate python /m/pilot_documents.py --model <model> [--dry-run]
```

The JSON report goes to stdout, progress to stderr. `--dry-run` prints the call count and stops.
Note that `pilot_documents.py` measures the terms the image ships: with the four rows now
`filter: false`, a re-run counts those rows' pairs as sent.
