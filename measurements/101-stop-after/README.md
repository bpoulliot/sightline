# Item 101: calls before and after the presence rows' stops

No model is called. Each row with a shipped stop (RSI 1, 3, 4, 12 and 14; in 3.1.3 COAL 1,
GSOV 1, GSOV 4, ENIN 1 and ENIN 4) runs through the real row loop
(`sightline.extract.runner.answer_requests`) against an in-process fake host, with the shipped
scopes (item 100). Every other row asks what it did before item 101; the suite checks that
(`tests/test_row_stop.py`).

* **Before:** the row's request with its stop removed. Every passage of its scope in course order,
  each text asked once (item 81): what a pass costs without the stop.
* **After:** the shipped stop, against a host that quotes the first line of every passage it is
  asked (a line of at least 21 characters, verbatim, so it verifies). Every passage then holds
  evidence, so five places are reached as early as they can be. **This is the most a stop can
  save.** A real model quotes fewer passages, reaches five places later, and asks more: a run with
  the stops costs between *after* and *before*.

**Self-test, both directions, before anything is reported:** on a synthetic course of a syllabus
and eight quoting pages in the first module, the stop must ask 5 passages of 9 (it can see a
stop); and on every course measured, every stopping row against a host that quotes nothing must ask
exactly what it asks without a stop (it cannot invent one). A failure ends the run unreported.

**Cross-check:** *before* equals item 100's independent count of each row's distinct passage
texts (`measurements/100-row-scopes/pilot.json`, `distinct_after`) for every row of every pilot
course, so the loop and the static count agree on what a row asks.

## The sample course (`calls.json`)

`uv run python measurements/101-stop-after/calls.py > measurements/101-stop-after/calls.json`

| Pack | Stopping rows | Calls before → after |
|---|---|---|
| `uccs-oscqr-rsi` | 5 | 22 → 21 (the pack's routed rows, 51 → 50) |
| `uccs-oscqr-3-1-3` | 5 | 22 → 21 (the pack's routed rows, 284 → 283) |

The sample's scopes are small: only RSI 12 and ENIN 1 (a syllabus, two announcements and the
first module) hold more than five items, so the stop saves one call there and none elsewhere.

## The pilot courses, RSI pack (`pilot.json`)

Run 2026-12-18, inside an image built from this branch (`docker build --target dev`), the app's data
volume mounted read-only, no network:

    docker run --rm -i --network none --memory 4g \
        --mount type=volume,src=docker_sightline_data,dst=/data,readonly \
        -e SIGHTLINE_DATA_DIR=/data sightline:candidate python - pilot < calls.py

The 9 cached courses, by ordinal (the cache directories in sorted order), each with its Word and PDF
files read through its export, as the batch does. Course 9 is the one item 100's measurement
identified by the composition item 100's entry gives for ENGL 4870.

| Course | RSI 1 | RSI 3 | RSI 4 (per module) | RSI 12 | RSI 14 | Stopping rows |
|---|---|---|---|---|---|---|
| 1 | 11 → 10 | 11 → 10 | 1 → 1 | 20 → 10 | 11 → 10 | 54 → 41 |
| 2 | 70 → 11 | 42 → 9 | 21 → 21 | 28 → 8 | 62 → 14 | 223 → 63 |
| 3 | 187 → 168 | 192 → 163 | 8 → 8 | 10 → 6 | 192 → 163 | 589 → 508 |
| 4 | 20 → 11 | 26 → 13 | 13 → 13 | 50 → 11 | 22 → 12 | 131 → 60 |
| 5 | 21 → 9 | 21 → 9 | 4 → 4 | 34 → 5 | 21 → 9 | 101 → 36 |
| 6 | 456 → 36 | 450 → 36 | 33 → 33 | 28 → 11 | 465 → 36 | 1,432 → 152 |
| 7 | 24 → 11 | 16 → 7 | 17 → 17 | 35 → 7 | 19 → 11 | 111 → 53 |
| 8 | 19 → 5 | 5 → 5 | 19 → 19 | 14 → 5 | 5 → 5 | 62 → 39 |
| **9 (the entry's)** | 117 → 21 | 134 → 9 | 16 → 16 | 40 → 9 | 138 → 9 | **445 → 64** |
| **All** | 925 → 282 | 897 → 261 | 132 → 132 | 259 → 72 | 935 → 269 | **3,148 → 1,016** |

What the numbers show:

* **RSI 4's per-module stop was reached in no module of any course** (132 → 132). Its scope is the
  course home page and each module's first or overview item, one or two items a module, so five
  places in one module cannot happen. The stop is shipped as the entry decided; whether RSI 4
  should count across the course instead is the operator's call.
* **A long Word or PDF file asked first holds the stop back.** Course 3's RSI 1, 3 and 14 asked 163
  to 168 of their 187 to 192 calls: their scopes read files first, and a file of many passages
  counts as one place however many of its passages hold a quote. The stop counts distinct items,
  as decided, not passages.
* Where a quote never verifies (the fake's first line is over the 1,500-character quote limit, or
  a passage has no line of 21 characters), that passage is not a place, as for a real model.

**Not determined here:** how many quotes a real model returns before the fifth place, so the real
saving lies between these two counts; and whether the five places a stop keeps are the ones a
reviewer would pick. The stop asks likely places first, but a sixth place that is not asked could
hold a better passage. The review says how many passages were not asked, so a reviewer can tell.
