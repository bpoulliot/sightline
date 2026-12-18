# Item 100: calls per course before and after the row scopes

Counts only, and no model is called. A row's calls are the passages it is asked about
(`sightline.batch.pipeline.passages_by_row`). *Before* is the request set the batch builds with
every scope removed; *after* is the same set with the shipped scopes. Every check runs, as in the
batch. `distinct` also counts each row's passages with identical text once, as item 81's sharing
asks them, so it is the number of calls a pass makes.

**Self-test, both directions, on every course measured before anything is reported:** a scope
naming one kind present asks fewer passages than no scope, and a scope naming every kind asks
exactly the bodies no scope asks. The pilot report must hold counts only (scope names aside) or it
is refused.

## The sample course (`calls.json`)

`uv run python measurements/100-row-scopes/calls.py > measurements/100-row-scopes/calls.json`

| Pack | Routed rows | Scoped | Calls before → after |
|---|---|---|---|
| `uccs-oscqr-rsi` | 11 | 11 | 165 → 51 |
| `uccs-oscqr-3-1-3` | 46 | 39 | 690 → 284 |

The bundle carries no file bytes, so no Word or PDF text is read either way. The sample has no
repeated text, so `distinct` equals the calls. Each row's figures are in `calls.json`.

## The pilot courses, RSI pack (`pilot.json`)

Run 2026-12-18, inside an image built from this branch (`docker build --target dev`), the app's data
volume mounted read-only, no network:

    docker run --rm -i --network none --memory 4g \
        --mount type=volume,src=docker_sightline_data,dst=/data,readonly \
        -e SIGHTLINE_DATA_DIR=/data sightline:candidate python - pilot < calls.py

The 9 cached courses, by ordinal (the cache directories in sorted order). `rsi` reads each course's
Word and PDF files through its export, as the batch does (item 95); `rsi_bodies_only` reads none, as
every row did before item 95. Course 9's composition (90 pages, 19 assignments, 5 quizzes, 27
announcements) is the one item 100's entry gives for ENGL 4870.

| Course | With files, passages | With files, calls (distinct) | Bodies only, passages | Bodies only, calls (distinct) |
|---|---|---|---|---|
| 1 | 306 → 89 | 284 → 79 | 187 → 49 | 165 → 39 |
| 2 | 3,997 → 651 | 3,314 → 372 | 3,091 → 471 | 2,552 → 226 |
| 3 | 2,427 → 671 | 2,419 → 671 | 330 → 97 | 330 → 97 |
| 4 | 1,308 → 203 | 1,308 → 203 | 1,045 → 140 | 1,045 → 140 |
| 5 | 964 → 191 | 789 → 119 | 737 → 127 | 605 → 67 |
| 6 | 5,630 → 1,528 | 5,517 → 1,481 | 429 → 118 | 330 → 73 |
| 7 | 1,745 → 165 | 1,745 → 165 | 1,683 → 149 | 1,683 → 149 |
| 8 | 957 → 181 | 913 → 161 | 957 → 181 | 913 → 161 |
| **9 (the entry's)** | 3,032 → 572 | 2,999 → 557 | 1,562 → 211 | **1,529 → 196** |
| **All** | 20,366 → 4,251 | 19,288 → 3,808 | 10,021 → 1,543 | 9,152 → 1,148 |

Course 9, bodies only, reproduces the entry's 1,529 calls exactly (11 rows × 139 distinct body
texts); the entry estimated about 250 after, and the shipped scopes give 196. With its files, which
item 95 now sends, 2,999 → 557: RSI 1, 3 and 14 name `document` and read 100 to 130 file passages
each there. Course 6's files dominate it in the same way (5,517 → 1,481 with them, 330 → 73 without).

**Not determined here:** how many verified quotes the scopes lose. This counts what is asked, not
what is found. Item 95's pilot (`measurements/95-documents/pilot.json`) found 146 of its 210 quotes
in files on rows whose shipped scope names no `document` (RSI 2, 4, 12, 13, 15, 16, 17 and 18). Those
rows now read a file only where it is named a syllabus or sits at one of their positions, so some of
those quotes will not be found. Adding `document` to a row's kinds restores them; whether to is the
operator's call.
