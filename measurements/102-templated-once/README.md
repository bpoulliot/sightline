# Item 102: calls before and after asking templated pages once

No model is called. Every routed row of a pack, with its shipped scope, documents and stop, runs
through the real row loop (`sightline.extract.runner.answer_requests`) against an in-process fake
host, twice:

* **Before:** the runner with `template_key` switched off, which is item 81's exact-text sharing
  alone, as a pass cost before item 102;
* **After:** as shipped.

Each against two hosts, which bound what a real model does:

* **`nothing`** quotes nothing. Every templated match then shares, since an empty answer verifies the
  same everywhere: **the most item 102 can save.**
* **`first_line`** quotes the first line of every passage (at least 21 characters, verbatim), as item
  101's harness does. A templated page's first line is often its heading, which holds its number or
  title, so it does not verify on the other page and that page is asked on its own.

`calls_before − calls_after` is the calls saved. `templated` counts the passages whose record names
a first place with `template: true`. It can exceed the calls saved, because an exact copy of a
templated place, which item 81 would also have shared, now names the first place as templated.

**Self-test, both directions, before anything is reported:** on a synthetic course of two overview
pages from one template, the `nothing` host must ask 1 of 2 passages (the harness can see a templated
share) and a host quoting the numbered sentence must ask 2 of 2 (it cannot carry a quote to a page
it is not on). On every course measured, the `first_line` host's evidence must be the same before and
after, quote for quote and place for place. A failure ends the run unreported. **Cross-check:**
*before* with `first_line` on the sample course is item 101's *after* for the same course
(`measurements/101-stop-after/`): RSI 50 and 3.1.3 283 calls a pass.

## The sample course (`calls.json`)

`uv run python measurements/102-templated-once/calls.py > measurements/102-templated-once/calls.json`

| Pack | Routed rows | `nothing` before → after | `first_line` before → after |
|---|---|---|---|
| `uccs-oscqr-rsi` | 11 | 51 → 51 | 50 → 50 |
| `uccs-oscqr-3-1-3` | 46 | 284 → 284 | 283 → 283 |

The sample course has no templated pages (its one *Module 1 Overview* has no sibling), so the item
saves nothing there and changes nothing. `tests/test_templated_once.py` asserts the same.

## The pilot courses, RSI pack (`pilot.json`)

Run 2026-12-18, inside an image built from this branch (`docker build --target dev`), the app's data
volume mounted read-only, no network:

    docker run --rm -i --network none --memory 4g \
        --mount type=volume,src=docker_sightline_data,dst=/data,readonly \
        -e SIGHTLINE_DATA_DIR=/data sightline:candidate python - pilot < calls.py

The 9 cached courses, by ordinal (the cache directories in sorted order), each with its Word and PDF
files read through its export, as the batch does. Course 9 is the one item 100's measurement matched
to ENGL 4870.

| Course | `nothing` calls | templated | `first_line` calls | templated |
|---|---|---|---|---|
| 1 | 79 → 67 | 12 | 66 → 54 | 12 |
| 2 | 372 → 367 | 5 | 212 → 207 | 5 |
| 3 | 671 → 666 | 5 | 590 → 585 | 5 |
| 4 | 203 → 188 | 15 | 132 → 117 | 15 |
| 5 | 119 → 119 | 0 | 54 → 54 | 0 |
| 6 | 1,481 → 1,481 | 0 | 201 → 201 | 0 |
| 7 | 165 → 165 | 0 | 107 → 107 | 0 |
| 8 | 161 → 156 | 10 | 138 → 138 | 0 |
| 9 | 557 → 547 | 20 | 176 → 176 | 0 |
| **All** | **3,808 → 3,756** | 67 | **1,676 → 1,639** | 37 |

**The saving is small: at most 52 calls a pass of 3,808 (1.4 %).** Item 81's exact-text sharing and
item 100's scopes had already removed most repeats, and the pilot's module overview pages differ in
more than numbers and titles (their topics, readings and dates in words), so few templated pairs
remain: 4 of 9 courses hold any, saving 1 to 3 calls a row on RSI 1, 2, 3, 12, 14, 15, 16, 17 and
18. On courses 8 and 9 a first-line quote holds the number or title, so every templated page is asked
on its own and nothing is saved. A real model saves between the two columns.

*Not determined:* the saving with a real model, which depends on whether it quotes the numbered or
titled sentence. With no model call made, no quote is measured as kept or lost. The `first_line`
check above shows that the loop moves none.
