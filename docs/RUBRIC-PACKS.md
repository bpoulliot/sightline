# Rubric packs

**Sightline reviews the course. The rubric is only the lens.**

Detectors emit facts about course artifacts — *"12 images have no alt text, at these locations."* A
**rubric pack** decides how those facts are reported and rated. UCCS OSCQR 3.1.3 is the reference
instrument; it is not the schema, not a required intermediate, and not something your rubric has to
be aligned to. Quality Matters, an internal departmental checklist, or an instrument you wrote last
week loads unchanged and gets a working review. Nothing here requires a pack to be an OSCQR
derivative, to carry an OPEN SUNY number, or to be crosswalked to anything.

A pack is one YAML file. Adding a rubric costs a mapping file, not code.

---

## The shortest useful pack

```yaml
schema_version: 1
id: departmental-checklist
name: Departmental Online Course Checklist
version: "2026.1"

sections:
  - code: A
    title: Before the term starts

criteria:
  - code: A1
    section: A
    text: The course shell is published before the first day of class.
    tier: B
```

That is valid and it runs. Its one row has no binding, so it comes back
`NO_DETERMINISTIC_COVERAGE` and is routed to the extraction layer for a quoted passage with a
location. **That is the ordinary state for a rubric Sightline does not ship a mapping for, and it
is a success case, not a degraded one.**

Check what a pack can answer before you point it at a course:

```
python -m sightline.rubric coverage --pack path/to/pack.yaml
```

```
Departmental Online Course Checklist 2026.1: 0 of 1 criteria have deterministic coverage,
1 are evidence-only.
```

## The two packs Sightline ships

```
rubrics/source/   the blank instruments, committed
rubrics/maps/     the authored mapping files — tags, tiers, section flags
rubrics/packs/    the generated packs, committed
```

| Pack | Rows | Instrument |
|---|---|---|
| `uccs-oscqr-3-1-3` | 68 in 7 categories | The UCCS adaptation of OSCQR. Ten sheets, a category column, a composite code, an OPEN SUNY number, an origin flag, a priority flag. |
| `uccs-oscqr-rsi` | 18 in 6 sections | The short-form RSI review. One sheet, section headings sitting in the index column, **none** of those identifiers, and a file `openpyxl` refuses to open in its default mode. |

**They are peers.** Neither is a default, neither is expressed in terms of the other, and no
crosswalk exists in either direction. The RSI instrument's criterion 8 binds `link_text` because
its own text is about link text — it reaches the same capability the other instrument's ACD 5
reaches, independently. A test asserts that neither pack file mentions the other's numbering.

```
python -m sightline.rubric packs
```

```
uccs-oscqr-3-1-3
  UCCS OSCQR 3.1.3 3.1.3: 10 of 68 criteria have deterministic coverage, 18 are evidence-only,
  39 are bound to a capability no detector implements yet, 1 are not determinable from course
  artifacts.
```

**The middle number is the interesting one and it is meant to shrink.** 39 rows bind a capability
this build does not implement yet; roadmap items 07 and 08 are what move them into the first
column. Until then those rows read `NOT_YET_IMPLEMENTED`, which is neither covered nor
evidence-only, and the report never adds the three together.

### Regenerating them

```
./scripts/build-packs.sh
```

One command, no arguments. It reads the workbooks in `rubrics/source/` and the mapping files in
`rubrics/maps/`, and writes `rubrics/packs/`. **Re-running it is byte-identical** — the import date
lives in the mapping file rather than coming off the clock — so `git diff rubrics/packs` after a
run is the check: an empty diff means the committed packs are what the inputs produce today, and a
non-empty one is the review.

---

## The mapping file

A rubric workbook carries criterion text and the instrument's own identifiers. It carries nothing
about what Sightline can compute — **no rubric workbook has a column naming a detector** — so an
import produces a pack with empty bindings, and everything an author knows beyond the file goes in
a mapping file beside it.

```yaml
pack: uccs-oscqr-3-1-3
name: UCCS OSCQR 3.1.3
version: "3.1.3"
imported_at: 2026-09-17
join_key_column: F

sections:
  MOB:
    optional: true
    note: The mobile standards apply to a course reviewed for mobile delivery.

criteria:
  ACD 8:
    tier: A
    bindings: [alt_text]
  ENIN 6:
    tier: C
```

```
python -m sightline.rubric import --workbook "my-rubric.xlsx" --map my-rubric-map.yaml > my-rubric.yaml
```

| Field | Notes |
|---|---|
| `pack`, `name`, `version`, `description`, `source_title`, `sheet` | The pack's identity, so regeneration takes no arguments. A command-line flag still wins over any of them. |
| `imported_at` | Fixed, not read off the clock. This is what makes regeneration byte-identical. |
| `join_key_column` | The spreadsheet column that identifies a row across sheets and across a re-import. Checked on import: a column that repeats or is blank on any row is refused. |
| `sections[CODE]` | `title`, `optional`, `enabled`, `full`, `note`. `optional`, `enabled` and `full` must be `true` or `false`. |
| `criteria[CODE]` | `tier`, `bindings`, `note`, `checklist`, `guidance`, `documents`, `scope`, `stop_after`. A row named with no body keeps its imported defaults. |

**A mapping naming a row the import did not produce is fatal.** That is the point of keeping the
bindings in a separate file: when an instrument is revised and a criterion is renumbered or
removed, the binding written against it now points at nothing, and §11's rubric drift must not pass
quietly. The reverse — a row the mapping says nothing about — is *reported*, not fatal: a new row
on a revised instrument imports unbound, which is a perfectly good state for it to be in.

An unrecognised capability tag is **not** refused here. The mapping file feeds the pack side of the
joint, so it inherits the pack side's rule: reported, and the row degrades.

**A key written twice is refused, naming the line.** YAML permits a duplicated key and keeps the
last one silently, which in a hand-edited file 68 rows long would drop the earlier `ACD 5:` block —
its tier, its bindings, its note — with nothing downstream able to notice: the row is still there
and the counts are still right. The same rule applies at every level of the file, and to a tag
listed twice inside one row, where the duplicate would otherwise double that row's effort inside a
sum that is then banded.

### The join key, and the plausible wrong answer

On the reference instrument, the obvious key is the category code plus the within-category index —
`COAL` and `1`. It is wrong. That index column mixes `float` and `int` **inside one sheet**, and
differently between sheets, so `COAL 1.0` and `COAL 1` both occur in the raw data. Joining the
canonical sheet to its duplicate on that pair matches **7 rows of 69**. Column F, which holds the
instrument's own composite code as a string, matches **69 of 69**.

The row *codes* in the pack are still `COAL 1`, because that is what the instrument prints and what
a reviewer reads; the importer normalizes an integral float before building one. Display and join
are different jobs, and `source_ids.join_key` carries the second.

---

## Importing a workbook

```
python -m sightline.rubric import --workbook "my-rubric.xlsx" --id my-rubric --name "My rubric" \
    --version 2026.1 > my-rubric.yaml
```

The pack goes to standard output and the report to standard error, so the command pipes. There is
no `--out`: `src/sightline/paths.py` is the only module in the package allowed to create a writable
path, and `tests/test_paths.py` enforces that structurally.

The importer finds the columns rather than assuming them, and it reports what it decided — which
column held the criterion text, which held the codes, how many rows, and anything it could not
find. Read that report; it is what an import is checked against. An import that yields **zero rows
is an error**, every time: a zero-row pack reported as an empty rubric would be a course reviewed
against nothing.

What comes out has **no bindings**, and it is finished. No rubric workbook has a column naming a
detector, so no import can produce one.

```
python -m sightline.rubric import --csv "my-rubric.csv" ...
```

Pass `--map` to apply a mapping file on the way through; see above.

CSV is a lossy fallback for a file no spreadsheet reader can open. The report says so every time,
and it counts any replacement characters the export has already lost.

---

## Proposed bindings, confirmed by you

An imported pack has no bindings and is finished; binding is an accelerator. When you want one, a
local model can **propose** tag bindings from the capability catalogue and each criterion's text,
and you decide. Once per rubric pack, never per course, and no course is involved.

```
python -m sightline.rubric propose --pack my-rubric.yaml --model qwen4:35b-a3b-q4_K_M > proposals.yaml
python -m sightline.rubric review --proposals proposals.yaml
python -m sightline.rubric accept --proposals proposals.yaml --pack my-rubric.yaml --accept 3 \
    --accept 7 > my-rubric-map.yaml
python -m sightline.rubric import --workbook "my-rubric.xlsx" --map my-rubric-map.yaml > my-rubric.yaml
```

`propose` needs a model host (`OLLAMA_BASE_URL` or `--endpoint`) and makes one call per row. It
prints a **proposal file** to standard output and the review to standard error, and it changes
nothing: every proposal in the file starts unaccepted. The file records the model, the host
version and the time, because the host is not deterministic at temperature 0 — a second run can
return a different set, so the file is the record of one run rather than a property of the rubric.

For every proposal the review shows:

* **what** — the criterion text beside the tag, the tag's one-line summary, and what each detector
  behind it reports;
* **why** — the words of the criterion the proposal rests on, **verified verbatim** against the
  criterion text by the same string match every quote in a review passes, or *no supporting span*.
  A span that is not in the criterion text is discarded and never shown, and no model-written
  explanation exists to show;
* **how it changes the review** — computed from the row's tier and coverage. On a Tier A row a
  binding to an implemented capability makes the row deterministic: answered by count, no longer
  sent to the model, and able to read Sufficiently Present. On Tier B the observations are counted
  and banded beside the quotes, and a clean run still reads No Response. **A Tier C row stays at
  No Response whatever it binds to.** A tag no detector implements yet changes nothing computed.
  Tier D rows are not asked: they read Not Applicable bound or not.

There is **no confidence signal** of any kind — no score, rank or ordering by one. Proposals are
listed in the instrument's order and alphabetically within a row.

`accept` is the only way anything is accepted, and it takes an affirmative act: proposals named by
number with `--accept`, or `--accept-all` over the file in front of you. **A proposal on a row
already bound to other tags is a conflict**: `--accept-all` leaves it out and it needs
`--accept-conflict` with its number. Accepting only ever adds a tag; an existing binding is never
replaced or removed. A tag outside the vocabulary is dropped and reported when proposed, and
refused at acceptance if one has been written into the file by hand. A proposal file made against
a different state of the pack is refused.

What `accept` prints is a **mapping file** — the format above — carrying everything the pack
already said that a mapping can say, plus the accepted tags, and on standard error the coverage
before and after and the rows that moved between buckets:

```
3 row(s) moved from evidence-only to deterministic; 15 remain evidence-only.
```

A pack imported with a declared join key does not record which column that was, so `accept`
needs the mapping file it was built from (`--map`), and checks it against the pack first. The
mapping printed has none of that file's comments; they are not data.

### The same, on the Rubrics screen

For the shipped rubrics the app does all of this on a screen (*Rubrics* in the navigation, and a
link from the New run screen's rubric picker). **Propose bindings** asks the review model chosen in
Settings, in the background, one row at a time; it is refused while a review run is going, and a
run is refused while proposals are being made, because both ask the same model host. The
confirmation screen shows every proposal with the same what, why and how, every box unchecked;
*Check all* checks every proposal that is not a conflict, and each conflict needs its own box. The
coverage change of exactly the checked proposals is shown before **Accept** is offered.

Accepting applies to your copy of the rubric, never to the shipped file. With sign-in on, each
person has their own: what one person proposes and accepts applies to the runs they start and
nobody else's, and an admin can read everybody's history but change none of it. Each acceptance is
kept under the data root (`rubrics/<pack id>/`) with who accepted it and when, the proposal
numbers and the coverage change, and the latest one can be reverted; nothing is removed from the
history. Every run started afterwards from the app uses its starter's accepted bindings and records
their digest, so its reports read the same bindings after a later acceptance or revert. A run
started with `python -m sightline.batch run` uses the shipped rubric's own bindings unless
`--bindings <digest>` names an accepted state; the digest is on the rubric's page. A run may start while proposals wait: it uses only confirmed bindings, and
the picker says *bindings proposed, not confirmed* beside the rubric.

---

## Bindings, and the three states

A pack binds each row to zero or more **capability tags** — names for course-quality concepts, from
the closed vocabulary in [`src/sightline/capabilities.yaml`](../src/sightline/capabilities.yaml).

```yaml
  - code: ACD 8
    section: ACD
    text: Images have meaningful alternative text.
    tier: A
    priority: Essential
    bindings: [alt_text]
```

A tag is never a detector id and never a criterion. `python -m sightline.rubric tags` prints the
vocabulary with the detectors behind each concept.

Three states come out of a binding, and Sightline keeps them apart everywhere:

| State | What it means | Normal? |
|---|---|---|
| `deterministic` | A bound capability a detector implements, and it ran | — |
| `not_yet_implemented` | The capability exists; no detector implements it yet | Transient |
| `no_deterministic_coverage` | No usable binding. Routes to the extraction layer | **Yes, permanently** |

Only a `deterministic` **Tier A** row whose detectors actually examined something and found nothing
reads **Sufficiently Present**. Nothing else can, ever. An unbound row or an absent detector
producing a clean reading would mean Sightline reporting a course clean on a criterion it never
examined.

**A binding says a capability is *relevant*; the tier says whether it *settles* the row.** GSOV 7
asks what the syllabus states, and binds `syllabus_presence` because a course with no syllabus is a
finding against it — but a presence check run clean says nothing about what the syllabus states.
So a Tier B row is *proposed* a band when its detectors found something and stays at `No Response`
when they found nothing, with a note saying what was examined; only Tier A, whose bindings answer
the criterion as written, can read clean. The tier is therefore the one place that claim is made:
promoting a row to Tier A is asserting that its bindings, run clean, settle it (roadmap item 28).

The claim is about **all** of a Tier A row's bindings together. ACD 1 binds the tool inventory and
the tools' accessibility statements; while one of those has no detector (or is not in this build's
vocabulary, or did not run), the other finding nothing leaves the row at `No Response`, naming the
binding nothing examined. Findings from the bindings that did run still propose a band.

**Several detectors may share a tag, and a row may bind several tags.** Both directions work at
once. A row fed by several detectors sums their effort and bands the total — one rule for every
row, so there is one effort model to calibrate rather than sixty-eight.

### An unknown tag is a warning, not a failure

If a pack binds a tag this build does not recognise, the row degrades to
`no_deterministic_coverage`, a warning names the row and the tag, and the pack still loads and still
runs. This is deliberately **not** symmetrical with the detector side, where an unknown tag is a
hard build failure: we write the detectors, and a rubric you uploaded must never be able to
hard-fail the tool.

---

## The fields

### Top level

| Field | Required | Notes |
|---|---|---|
| `schema_version` | yes | `1` |
| `id` | yes | Lower-case slug. Chosen once and never renumbered, so a re-import diffs against it. |
| `name` | yes | What to call the instrument in the interface and the report. |
| `version` | yes | The instrument's own version, as a string — instruments are numbered like `3.1.3`. |
| `description` | no | |
| `source` | no | Where the rows came from: `title`, `workbook` (filename only), `sheet`, `imported_at`, `key_source`, `notes`. |
| `priority_order` | no | The instrument's own priority labels, most important first. |
| `rating_scale` | no | Defaults to the reference instrument's printed bands. |
| `sections` | yes | At least one. |
| `criteria` | yes | At least one. |

### `sections[]`

| Field | Required | Notes |
|---|---|---|
| `code` | yes | What criteria point at. |
| `title` | yes | |
| `optional` | no | Whether this section **may** be switched off. Default `false`. |
| `enabled` | no | Whether this pack switches it on. Default `true`. Requires `optional: true` to be `false`. |
| `full` | no | Whether the PDF prints this section's criteria **in full**. Default `false`. A boolean; anything else is refused at load. |
| `note` | no | Why it is optional, or why it is off. Shown beside the omission. |

`optional` is the optional-render flag. A block that applies only to some courses — a
mobile-standards section, say — declares itself optional, and only then may `enabled: false` drop
its rows. A mandatory block cannot be switched off by a typo, and rows dropped this way are
*reported* as omitted rather than vanishing.

`full` decides how the PDF report prints a section (roadmap item 78). A criterion in a section
marked `full: true` prints every sentence the voice layer gives it, its verified quotes as passage
groups: one count line, at most five groups with their places and links, and a line saying how many
more the workbook and the review screen list. Every other criterion prints as one compact line.
The workbook and the review screen carry everything either way. The 3.1.3 pack marks `ACD` and
`ENIN`; the RSI pack marks `4` and `5`, the same two subjects. A pack that marks nothing — an
uploaded one, or one written before the key existed — loads unchanged and prints every criterion
as one line. Set it in the mapping file (`sections[CODE].full`) so a regenerated pack keeps it.

### `criteria[]`

| Field | Required | Notes |
|---|---|---|
| `code` | yes | **The key every lookup uses.** Never a position — see below. |
| `section` | yes | A section code declared above. |
| `text` | yes | The criterion as written on the instrument, verbatim. |
| `tier` | yes | `A` computed, `B` located and quoted, `C` judgement (never pre-rated), `D` not determinable. |
| `priority` | no | The instrument's own label, **or null**. |
| `bindings` | no | Capability tags. Zero is normal. |
| `note` | no | A statement carried into the report beside this row. |
| `source_ids` | no | The source instrument's own identifiers, verbatim. |
| `checklist` | no | Observable facts the row's evidence is laid out against. See below. |
| `guidance` | no | Up to three short lines on what counts for a routed row, and `send`, whether its pass sends them (roadmap item 87; SPEC §06). |
| `documents` | no | Which Word and PDF files a routed row's pass reads: keyword `terms`, or `filter: false`. See below. |
| `scope` | no | Which kinds of item and which places in the course a routed row's pass reads (roadmap item 100). See below. |
| `stop_after` | no | When a presence row's pass stops asking: once quotes are verified in that many places (roadmap item 101). See below. |

**Codes, not positions.** The reference instrument's assessment category runs 1, 2, 3, 4, 5, **7** —
it skips an index. Anything walking positions misaligns criteria silently, which is the quietest
possible way to report a finding against the wrong row.

**`priority` is nullable and null is not a gap.** The reference instrument's mobile block carries no
priority flag at all. Ordering tolerates null and sorts it after every labelled priority; nothing
fills it in with a default.

**`source_ids` is free-form on purpose.** A third-party instrument's identifiers are its own
business. Keeping them verbatim is what lets a re-import of a revised edition diff cleanly instead
of silently renumbering criteria.

### `checklist`

A row may carry a short checklist of **observable facts** (roadmap item 86), each one in plain
words, so its evidence is laid out against the parts of the criterion rather than as one pile of
quotes. At most eight checks:

```yaml
    checklist:
      - id: f
        check: A passage links to or names a privacy policy.
        cites: links to privacy policies
        question: Does the passage link to or name a privacy policy?
      - id: e
        check: Links to learner support services, where they are, and whether the syllabus carries any.
        cites: support resources
        tag: support_resource_links
```

| Field | Required | Notes |
|---|---|---|
| `id` | yes | One or two lower-case letters, unique in the row. Shown after the row code: `3.f`. |
| `check` | yes | The fact, in plain words. Read by the register lint like every word Sightline writes. |
| `cites` | yes | The words of **this row** the check comes from, as the instrument prints them. Refused at load if they are not in the row's text, so a check can only rest on its own row's wording. |
| `tag` | one of | A **computed** check: a capability tag. It shows what the detectors behind that tag recorded in the run, each observation with its place. |
| `question` | one of | A **question** check: a narrow question the row pass asks of every passage beside the criterion, in the same call. Each quote then names the checks it answers, and the check shows the verified quotes named for it. |

**A checklist is structured evidence and nothing else.** No rating follows from it and it changes
no tier. A check's `tag` is **not a binding**: nothing reads it when the row is rated, so it adds no
effort, moves no band, and an unbound row with a computed check stays unbound. Whether a row's
rating may ever follow from its checks is decided per row, against completed reviews. A Tier D row
may not carry one. An unrecognised tag is reported on the check, as a binding's is, and never
worded like a clean result.

The review screen shows each check's evidence under its row; the workbook adds a `Checklist` column
when the pack carries any checklist. A review made before a row had one says the question was
*not asked*, never that nothing was found. Set it in the mapping file
(`criteria[CODE].checklist`) so a regenerated pack keeps it.

### `documents`

A routed row's pass reads the course's bodies and, with this, the text of its Word and PDF files
(roadmap item 95). **A file reaches the row only if its name or its text matches one of the row's
terms**:

```yaml
    documents:
      terms: [syllabus, objective, outcome, CLO, "competenc*", "will be able to"]
```

| Field | Required | Notes |
|---|---|---|
| `terms` | unless `filter: false` | Words and short phrases from the row's own text, guidance and checklist questions. Whole words, case folded, a plural `s`/`es` allowed; a term ending in `*` also matches longer words it begins; a phrase matches its words in order. At most 40, none repeated. |
| `filter` | no | `false` sends the row every file, whatever its terms. Defaults to `true`. |

A file no term matches is **not asked**, and the row lists it by name with the reason, *no term
matched*: never as a place where nothing was found. A file whose text could not be read is named as
unreadable, whatever its name. The terms choose what is read; they never reach a prompt, are not a
binding and stay out of the bindings fingerprint. A row with no `documents` reads no files, unless
it is bound to a locating capability (`objectives_stated`), which reads every file as it did before
the filter existed. Set it in the mapping file (`criteria[CODE].documents`); both shipped packs give
every routed row terms, and the suite fails when a routed row has none.

### `scope`

A routed row's pass reads every passage of the course unless the row names a **scope**: the kinds
of item and the places in the course its evidence lives in (roadmap item 100; SPEC §06). A passage
reaches the row only if its item is one of `kinds` or sits at one of `positions`:

```yaml
    scope: {kinds: [syllabus, announcement], positions: [first_module]}
```

| Field | Values |
|---|---|
| `kinds` | `syllabus` (the course's syllabus, and a Word or PDF file whose name says *syllabus*), `page`, `assignment`, `quiz`, `discussion`, `announcement`, `document` (a Word or PDF file). |
| `positions` | `course_home` (the front page, and the syllabus where it is the course's home view), `first_module` (every item of the first module), `module_overview` (each module's first item, and any item whose title reads as an overview). |

At least one of the two, each name once; an unknown name is refused at load. What lies outside the
scope is not asked and not listed, and every statement that nothing was found names the scope that
was searched, part by part with its count: out of scope is never worded as absent. A `documents`
filter still chooses among the files inside the scope. The scope chooses what is read; it never
reaches a prompt, is not a binding and stays out of the bindings fingerprint. Set it in the mapping
file (`criteria[CODE].scope`).

### `stop_after`

A routed row's pass asks every passage of its scope unless the row names a **stop** (roadmap item
101; SPEC §06). For a criterion that asks whether something is *present*, as distinct from every item
having it:

```yaml
    stop_after: 5                          # stop once quotes are verified in 5 items
    stop_after: {places: 5, per: module}   # 5 items in each module, each module on its own
```

A row with a stop asks in a fixed likely-first order (the syllabus, Word and PDF files, the first
module, module overview items, then course order) and stops once quotes are verified in that many
distinct items; per module, an item in no module is always asked. The row records and says how many
passages it did not ask, never what they hold. `places` is a whole number, at least 1; `per` may only
be `module`. A row that must check every item carries none. The stop never reaches a prompt, is not a
binding and stays out of the bindings fingerprint. Set it in the mapping file
(`criteria[CODE].stop_after`).

### `rating_scale`

```yaml
rating_scale:
  sufficiently_present: Sufficiently Present
  not_applicable: Not Applicable
  no_response: No Response
  bands:
    - {rating: minor,    label: Minor Revision,    up_to_hours: 0.5,  range_label: 1/2 hour or less}
    - {rating: moderate, label: Moderate Revision, up_to_hours: 2.0,  range_label: 1/2-2 hours}
    - {rating: major,    label: Major Revision,    up_to_hours: null, range_label: 2+ hours}
```

**Band thresholds are pack data; per-defect costs are not.** The bands belong to the instrument —
the reference one prints these three ranges as column headers, and the RSI instrument prints the
same three. The per-defect costs summed into them are one global effort model, calibrated once, and
they are currently an obvious, uncalibrated placeholder in `src/sightline/rubric/costs.yaml`, keyed
on the detector id and overridable with `SIGHTLINE_EFFORT_COSTS` (README, *The effort model*). A
band shows as an estimate while that is true. A pack does not carry costs.

`up_to_hours` is an *inclusive* ceiling — "1/2 hour or less" includes a half hour — and must be
`null` on the last band, which is open-ended. Sufficiently Present has no band, because it means
"no qualifying defects found" rather than zero hours — and `rating` accepts only `minor`,
`moderate` and `major`, so no band can be named after it.

---

## Validation

Packs are validated on load against the JSON Schema committed at
[`src/sightline/rubric/pack.schema.json`](../src/sightline/rubric/pack.schema.json). A failure names
the offending path:

```
my-rubric.yaml: $.criteria[37].tier: 'E' is not one of ['A', 'B', 'C', 'D']
```

Beyond the schema, the loader also rejects: a duplicate row code, a duplicate section code, a row
in a section the pack does not declare, `enabled: false` without `optional: true`, bands that do
not ascend, a closed top band, and in a checklist a repeated check id, a `cites` that is not in the
row's text, or a checklist on a Tier D row.

An unrecognised capability tag is **not** in that list. It is reported and the row degrades.

---

## What is not in a pack

- **Detector ids.** A pack binds to concepts, so it survives a detector refactor.
- **Per-defect costs.** One global effort model, not sixty-eight.
- **Any other instrument's numbering.** No crosswalk is needed, wanted, or read.
- **A rating for anything.** Ratings are computed from findings at review time, and a Tier C row
  never gets one at all.
