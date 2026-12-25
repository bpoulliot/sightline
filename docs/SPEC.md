# Sightline — build specification

**Rev B · 8 September 2026**

An automated first pass over online Canvas courses against the UCCS OSCQR 3.1.3 rubric, a local
adaptation of SUNY OSCQR. It gathers
evidence, computes remediation effort, and hands an instructional designer a pre-populated action
plan. **It does not grade courses and it does not grade faculty.**

The shareable rendering of this document lives at
<https://claude.ai/code/artifact/d9f97cbe-ba46-420c-b6bb-057c81454cdb>. This file is canonical.

---

## §01 The verdict, and the condition on it

Buildable, and the rubric in use is unusually well suited to it — but only if the product never
issues a verdict on a subjective item.

The risk was never that a language model can't judge whether a course develops higher-order
thinking. It's that a model *will* judge it, fluently, and be wrong often enough that faculty
discard the whole report — including the forty-odd findings that were arithmetic. One bad call on a
pedagogical item costs every alt-text finding in the document.

> **Design rule.** The model produces checkable artifacts, never verdicts. Every machine-authored
> line is a computed count, a verbatim quote with a location, or an explicit statement that no
> evidence was found. A reviewer can falsify any of those in seconds. A rating cannot be falsified
> without redoing the review, which is why a wrong one is so expensive.

> **Decided 2026-12-17 (operator; roadmap items 97 and 98).** Two outputs are exempt from "never prose": a
> per-criterion **evidence summary** the model drafts at run time from verified quotes and computed counts, with
> every place it names checked in code against the evidence (97), and **revision suggestions** the model drafts when
> the reviewer saves a rating, which reach a report only after the reviewer accepts them (98). Neither carries a
> rating; ratings stay the reviewer's, and proposals stay computed. Both are built: see the two *As built* notes below.

> **As built (item 97).** The summary is `sightline.summary`, drafted by the *summarize* stage (§04) with one model
> call per criterion that has something located or counted, from that criterion's evidence digest only: its checks'
> counts and top items, the row pass's counts and its most repeated passage groups, each place and check under an
> id the answer must cite. **Code decides whether anyone sees it** (`sightline.summary.check`): two to four
> sentences, every cited id in the evidence, no Canvas item of the course named that the evidence does not hold, no
> figure the evidence does not state, no quoted words a verified quote does not hold, no rating word, and the
> register lint (register B's lists and a `summary` list of verdict, praise and recommendation words). A refused
> draft is kept in the review file and never shown; the row says why and its count lines stand in. The review screen
> checks a stored draft again against the evidence rebuilt from the same file before showing it, labelled as the
> model's draft with each sentence's places as links. The reviewer's saved text, recorded with who saved it, is what
> the PDF prints; a draft nobody saved is never printed. What the check cannot catch, and the label exists for: a
> true count attached to the wrong thing, a cited place that holds evidence but not the evidence the sentence
> describes, a paraphrase that bends a quote.

> **As built (item 98).** Revision suggestions are `sightline.suggest`. **Saving a rating queues a draft job** (a
> first rating, a changed one, or the same rating again after a draft failed or was refused; none for Not
> Applicable), and one model call drafts it from that criterion's brief: item 97's evidence digest, the other Canvas
> items the review file names (so a suggestion to add something has somewhere to put it), the criterion's summary
> (the reviewer's saved text, else the model's checked draft), the reviewer's rating in the instrument's word and
> their comment. It asks for **one to three** concrete suggestions, or for Sufficiently Present **at most one
> optional enhancement**, each naming the Canvas items it concerns and citing their ids. **Code decides whether
> the draft is kept** (`sightline.suggest.brief.check_suggestions`): the count for the rating, at most 400
> characters each, every suggestion citing at least one id the brief holds and naming one of them in its words, no
> id written into the words, no figure the evidence, comment and summary do not state, no quoted words a verified
> quote or the reviewer's words do not hold, no rating word, and the register lint's `suggestion` list (judgement and
> praise of the criterion, the course or its author; a suggestion may recommend, so register B's grading list and
> the colour words do not apply). A refused or failed draft is not shown, and the row says why. **The reviewer acts on
> each suggestion**: accept as written, edit (which accepts the edited text) or delete, each appended with who did
> it (and the subject in sign-in mode). **Only accepted or edited text of the current rating's draft is exported**;
> a draft, a deleted suggestion and one drafted for a rating since changed (stale: listed, never exported, not
> actionable) never are. What the check cannot catch, and acceptance exists for: a suggestion that names the right
> item and proposes the wrong change.

### Why redundancy doesn't rescue the subjective items

Majority-voting over N samples works on maths and code because those have a ground-truth attractor:
correct answers concentrate, wrong ones scatter. Rubric judgment has no attractor. Five samples
recover the model's prior, not the right answer — so a mildly agreeable model returns five confident
agreements on a weak discussion prompt, with zero variance. That manufactures high confidence in a
wrong call, strictly worse than one uncertain call. Verbalized self-confidence fares worse; small
local models cluster at the top of any scale offered them.

Redundancy earns its place as a **router, not a validator**. See §06 and roadmap item 11.

### What replaces judgment

Decompose each subjective criterion into extraction questions that are individually near-objective,
then let a deterministic rule or a person judge. ENIN 5 — *"Activities help learners develop
higher-order thinking and problem-solving skills, such as critical reflection and analysis"* — is
built like this:

1. **Extract.** Every graded activity, with the verbatim sentence stating what the student must
   produce, and its Canvas location.
2. **Extract.** The task verb from each sentence.
3. **Compute.** Map verbs against a Bloom's table in code. Produce a distribution.
4. **Present.** "17 activities: 12 identify/describe/summarize, 3 apply, 2 analyze, 0
   evaluate/create" — every item linked to source.

The model extracted, a lookup table judged, a human decided.

---

## §02 Determinacy tiers

Every criterion carries a tier. The tier governs how the finding is computed, how confidently it is
worded, and whether Sightline may pre-select a rating at all.

| Tier | Name | Handling |
|---|---|---|
| **A** | Deterministic | Computed by a parser. No model. Rating pre-selected, stated declaratively. |
| **B** | Evidenced | Model locates and quotes the passage. Rating proposed, worded as evidence. |
| **C** | Judgment | Pedagogical decision. Context assembled, question drafted, **never** pre-rated. Left at `No Response`. |
| **D** | Out of scope | Not determinable from artifacts. Defaults to `N/A` with a note. |

Ink density encodes tier throughout the UI (see `docs/tokens.css`): filled is computed, washed is
evidenced, dashed is judgment, dotted is unreachable.

### Coverage

| Tier | Criteria |
|---|---|
| A — deterministic | 29 |
| B — evidenced | 21 |
| C — judgment | 14 |
| D — out of scope | 2 |
| Unmapped, human-only for now | 2 |
| **Total** | **68** |

> **This table does not reconcile with §05 and has not been rewritten.** Roadmap item 05 authored a
> tier for every row of both shipped packs and could not reproduce these counts under any mechanical
> reading of §05's detector inventory: taking the strongest tier reaching each criterion gives
> 41 / 16 / 9 / 1, taking the weakest gives 34 / 23 / 9 / 1, and §05's own "human-only" pair is
> given tiers C and D there while appearing here as a separate row of 2. The packs ship at
> **23 / 35 / 9 / 1**, by the rule stated at the top of `rubrics/maps/uccs-oscqr-3-1-3.yaml`: a row
> is Tier A only where the capabilities bound to it, run clean, answer the criterion as written.
> That is the conservative direction — demoting a row adds located evidence and never manufactures
> a clean reading. Reconciling this table is a judgement call left to a human. §05 also maps neither
> a detector nor an extractor to **GSOV 3**, the one criterion of the 68 with neither.

Tier A is large because the accessibility and mobile clusters — ACD 1–11 and MOB 1–9, twenty
criteria — are almost entirely parser work. Those are also where reviewers currently spend the most
tedious time. That's the wedge, and it is roadmap item 06.

> **Presentation constraint.** Tier A findings and Tier C prompts must never share a visual channel.
> Separate blocks in the PDF, distinct treatment in the workbook, different language registers.
> Blending them transfers the uncertainty of the weakest finding onto the strongest.

**As built (item 86): a checklist of observable facts on a pack row.** Decided 2026-12-16
(operator): a pack row may carry a `checklist` (`rubric/pack.py` `Check`), at most eight checks,
each one observable fact in plain words with `cites`, the words of its own row it comes from
(refused at load unless they are in the row's text: item 79's rule, a row's own wording and never
another instrument's). A check is **computed** (`tag`: it shows what the detectors behind that
capability recorded in the run, each line with its place) or a **question** (`question`: asked of
every passage in the row pass beside the criterion, in the same call; each finding then carries
`checks`, the ids it answers, from that row's list only, and the check shows the row's verified
quotes the model named for it). A review made before a row had a checklist says *not asked*, never
*nothing quoted* (`RowExtraction.checks_asked`). The review screen shows each check's evidence under
the row, the workbook in a `Checklist` column a pack without checklists does not get
(`voice/checklist.py`), and the register lint reads every check's own words. **A checklist is
structured evidence and nothing else:** no rating follows from it, no tier changes, and a check's
tag is not a binding, so it adds no effort and moves no band. Whether a row's rating may follow
from its checks is decided per row against the gold set (item 88), as item 66 does for RSI 14. The
RSI pack carries drafts on rows 2, 3, 12 and 13, for the operator's approval in review.

---

## §03 What the rubric actually is

Read directly from the workbooks committed at `rubrics/source/`. The reference instrument is
**UCCS OSCQR 3.1.3** — a local adaptation, **not** stock SUNY OSCQR 4.0 — carrying **68 criteria
across 7 categories**, not 50. The differences are load-bearing.

| Code | Category | Criteria |
|---|---|---|
| COAL | Course Alignment | 7 |
| GSOV | Getting Started & Overviews | 12 |
| OREP | Organization & Representation | 11 |
| ACD | Accessible Course Design | 11 |
| ENIN | Engagement & Interaction | 12 |
| ASFE | Assessment & Feedback | 6 |
| MOB | Mobile Standards | 9 |

### Three properties that make this automate well

**The rating scale is denominated in effort, not quality.** *Sufficiently Present / Minor Revision /
Moderate Revision / Major Revision / Not Applicable*, with bands: ≤ ½ hour, ½–2 hours, 2+ hours.
Materially better for automation than a quality scale — for Tier A the rating becomes arithmetic,
and arithmetic is defensible to a skeptical faculty member in a way a quality score never is.

**The crosswalk already exists.** Every criterion row carries a sequential number, a letter, a
composite key (`20a`), an OPEN SUNY number, a reviewer origin flag, and a category code with a
within-category index.

**The instrument already wants evidence.** There is a *Course Example/Evidence of Compliance*
column, an *Action Plan* column, an *Additional Narrative* block, and an `Essential`/`Important`
flag per criterion. The default cell state is `NR / No Response` — abstention is native to the
sheet. Sightline fills columns that already exist.

### Findings from the files

- **ASFE skips index 6.** The category runs 1, 2, 3, 4, 5, 7. The importer must key on the
  composite code, never on positional index.
- **The two CSV exports use different encodings.** The `Instructional Designer` sheet is clean
  UTF-8 with curly quotes intact; the RSI export contains mojibake (`?click here?`). Spreadsheet
  exports are authoritative; CSV is a lossy fallback.
- **`UCCS OSCQR RSI Review.xlsm` will not open in openpyxl at all.** It raises on a malformed
  `mergeCell` range — already unreadable by the standard Python toolchain, which is independent
  confirmation that macro-free, UTF-8, CSV-clean output is correct rather than merely preferred.
  It also carries a 4.6 KB compiled `vbaProject.bin`, which Sightline neither reads nor reproduces.
- **Mobile criteria carry no Essential/Important flag.** Only the UCCS-origin criteria are
  prioritised; the integrated mobile set has a blank priority column. Action-plan ordering must
  tolerate a null priority rather than assuming one.

### Sheet inventory and disposition

| Sheet | State | Extent | Disposition |
|---|---|---|---|
| Course Profile | visible | A1:J23 | Blank metadata template — import as run metadata |
| **Instructional Designer** | visible | A1:AD531 | **Canonical criterion source** |
| Faculty | visible | A1:AD531 | Duplicate — ignore |
| Reviewer | visible | A1:AD531 | Duplicate — ignore |
| Reviewer 2 | hidden | A1:AD532 | Duplicate — ignore |
| Action Plan | visible | A1:AF1001 | Aggregate — regenerate, don't import |
| Self-Assessment | hidden | A1:AD522 | Ignore |
| Self-Assessment Action Plan | hidden | A1:AF984 | Ignore |
| CONFIG | hidden | A1:EU1919 | Cross-reference only — never a source |
| Change Log | hidden | A2:C9 | Ignore |

`CONFIG` holds defined names including `RubricConversion`, `timeToFix`, `PriorityList`, `standNum`
and `scale` — a crosswalk and an effort model already present as data. It is **a cross-reference,
never a source**: hand-maintained, and it drifts from the working sheet. Disagreement between the
two is reported rather than silently resolved.

The workbooks contain no personal data. A scan across every sheet found zero email addresses, and
`Course Profile` is an unfilled template; the apparent name hints in `CONFIG` are dropdown options
(*Current instructor*, *Previous instructor*), not people.

### The RSI rubric is a separate instrument, not 3.1.3 at lower resolution

`UCCS OSCQR RSI Review` has 18 criteria. Some reuse 3.1.3's wording: its criterion 8 is ACD 5
verbatim, and its criterion 6 folds together ACD 2 and part of ACD 3. That many-to-one relationship
is what dictates §04 — detectors are primary and rubrics are projections over them.

**Corrected 2026-12-16 (operator; roadmap item 79).** This heading said *the same instrument at lower
resolution*. It is not: the RSI indicators (regular and substantive interaction) were introduced with
OSCQR 4.0, which 3.1.3, a local adaptation of an earlier edition, predates. An RSI reading derived
through 3.1.3's rows is therefore a crosswalk estimate, not an equivalence. Sightline never reads RSI
through 3.1.3: both packs project the same detector findings, and the RSI pack describes itself as
*complete on its own terms*. Decided with item 79 (closed): an RSI review uses the RSI wording,
and a pack's bindings and row passes read that pack's own text, never another instrument's. The correction is recorded rather
than quietly applied because the old heading is cited in earlier items.

---

## §04 Architecture

### Detectors are primary; rubrics are projections

The naive shape — one routine per criterion — forces a rewrite per rubric and makes user-uploaded
rubrics impossible. Invert it. Build ~50 detectors once, each producing typed findings. A **rubric
pack** is a mapping from detector findings onto its own rows.

One `link_text` detector fires once. The 3.1.3 pack renders it at ACD 5; the RSI pack at criterion
8; an uploaded rubric wherever its mapping says. Adding a rubric costs a mapping file, not code.

A detector declares a **capability tag** — a course-quality concept from a closed, committed
vocabulary — and never a criterion; a pack binds each of its rows to zero or more tags. **An
unbound row is normal**, and routes to the extraction layer rather than reading as clean, so a
rubric nobody has written a mapping for still produces a review. The pack format, the vocabulary
and the three coverage states are documented in `docs/RUBRIC-PACKS.md` (roadmap item 04).

### Pipeline

| # | Stage | Detail |
|---|---|---|
| 1 | Acquire | Canvas API + content export. Reuse the AccessLens fetch/unzip layer. |
| 2 | Normalize | One document model: pages, files, assignments, modules, embeds — each with a Canvas deep link. |
| 3 | Detect | Deterministic parsers. No model. Typed findings with locations and examined counts. |
| 4 | Project | Map findings onto the selected rubric's rows, and decide which rows need a model. |
| 5 | Extract | Model-backed extractors. JSON schema, verified quotes only, 3× for routing. |
| 6 | Summarize | One model call per criterion drafts a short evidence summary, checked in code (item 97). |
| 7 | Score | Effort model turns defect counts into revision tiers. |
| 8 | Review | Designer confirms, overrides, annotates. |
| 9 | Emit | XLSX workbook + PDF course report + narrative. |

**Project precedes Extract, and this table said otherwise until item 17 built the runner.** The
routing contract (item 04, `sightline.rubric.routing`) decides which rows are handed to a model
from each row's *coverage*, and coverage does not exist until the detection report has been
projected onto the pack. Extracting first would mean asking about every row of the instrument, or
deciding coverage a second time somewhere else. The correction is recorded rather than quietly
applied because the old order is cited in earlier items.

The six stages a batch runs unattended are 1–7, with Normalize inside Acquire — acquisition
returns a normalized document and there is nothing to observe between them. **Review and Emit are
not stages a run performs**, which is the whole of "nothing exports unattended" below.

### Runtime

Single FastAPI process, SQLite for run state, asyncio for background work. No Celery, no Redis, no
worker container. At 1–16 courses the work is I/O-bound against Ollama and there is nothing to
distribute. Run state persists to SQLite so a restart resumes. Follows the van1sh footprint
deliberately.

A run that is executing records its **owner**: host name, process id, and a heartbeat the owner
refreshes while it works. The app and a command-line run can be different processes, or different
containers sharing the data volume. A restart therefore takes over only a run whose owner is gone:
a dead process id on the same host, or a stale heartbeat on any host. A process id means nothing
across hosts. Roadmap item 43; the rule is `sightline.ownership`.

One run executes at a time. A run started in the app while another is active is recorded
`queued`, and one asyncio task in the background runner starts the oldest queued run when nothing
is ahead of it. The queue is the store's `queued` rows in creation order, so it survives a restart.
Roadmap item 46.

A run that has started can be cancelled by the process executing it, and a cancelled run is
terminal: never resumed, by a restart or by `batch resume`. The cancel is written to the store
first, as a compare-and-set against the run finishing on its own, and then the run's task is
cancelled, which abandons the in-flight model call. Shutdown's cancellation still means
*interrupted*. Roadmap item 69.

A resume is per course: a course a restart cut short starts again at its first stage. **What makes
that cheap is the answer store** (roadmap item 80): each model call's complete, parsed answer is
kept under the data root (`cache/answers/`), keyed on everything that decides it, so the course's
second attempt asks the host only for the calls the first never finished, and a re-run of an
unchanged course on an unchanged model asks nothing. §06 *Kept answers* has the rule.

**Backups are of Sightline's state, never of Canvas content** (roadmap item 50). The run store is
copied through SQLite's online backup API, because it runs in WAL mode and a file copy of a live
store is not a backup; beside it go `runs/`, `rubrics/`, `reports/` and `private/` under the data
root. `exports/` and `cache/` are left out: they can be fetched again and hold course content that
should not travel off the host. So is `secrets/`: the master key is backed up through the host's
secrets handling, never beside the data it decrypts. A schedule is the host's job, and restoring is
a documented procedure rather than a command.

### Nothing institution-specific is compiled in

Sightline is intended to be reusable and open source. Every deployment-specific value is
configuration, entered and tested in the UI with an environment-variable fallback: Canvas base URL,
Canvas API token, Ollama endpoint, optional OpenAI-compatible endpoint. Rubric packs ship as data
files, not code. Each connection setting gets a **Test connection** action reporting which host
answered, what it returned, and what to change if it didn't.

---

## §05 Detector inventory

`D` detectors are deterministic parsers; `E` detectors are model-backed extractors returning quotes
with locations. Criteria are given by category code and within-category index.

### Canvas structure — API (item 07)

| ID | Detector | Criteria | Tier |
|---|---|---|---|
| D01 | Syllabus present and non-empty | GSOV 7–10 | A |
| D02 | Syllabus printable; PDF tagged and sectioned | GSOV 12 | A |
| D03 | Module overview present per module | GSOV 4 · OREP 3 | A |
| D04 | Course schedule with dated activities | GSOV 5 | A |
| D05 | Welcome announcement posted | GSOV 6 | A |
| D06 | Navigation menu pruned of unused tools | OREP 11 | A |
| D07 | Gradebook structure; group weights total 100 | ASFE 7 | A |
| D08 | Graded assignment has an attached rubric | ASFE 2 | A |
| D09 | Assignment has description, due date, submission types | ACD 11 | A |
| D10 | Due-date coverage across graded items | GSOV 5 · ACD 11 | A |
| D11 | Outcomes recorded in Canvas's Outcomes tool | RSI 2's check *c* | A |
| D12 | External tool and LTI inventory | GSOV 1 · ACD 1 | A |
| D13 | Campus policy links resolve | GSOV 2 | A |
| D14 | Student support resource links present | GSOV 11 | A |
| D15 | Timed assessments flagged to learners | ACD 10 | B |
| D16 | Ungraded / low-stakes formative opportunities exist | ASFE 4 | A |
| D17 | Discussion inventory, graded and ungraded | ENIN 3 | A |
| D18 | Instructor presence artifacts — bio, intro media | ENIN 1 | B |
| D19 | Scaffolded long-duration assessments | ASFE 5 | B |
| D20 | Course feedback mechanism present | ENIN 11 | A |
| D48 | Objectives stated in the course's own text: syllabus, pages, assessments, Word and PDF files | COAL 1–2 · GSOV 9 · RSI 1 | A |

**As built (item 94): D48, stated objectives.** Decided 2026-12-17 (operator). D11 counts the
outcomes a course records in Canvas's Outcomes tool, and a course that states its objectives in its
syllabus and module overviews and never opens the tool read as "no objectives" on RSI 1, COAL 1 and
COAL 2. D11 is unbound from those three rows, and since item 104 from GSOV 9, so no row binds it (RSI 2
keeps it as its computed check *c*, which adds no effort and moves no band). **D48 (`objectives_stated`)** is a
parser, with no model, over the syllabus body, every page, every assignment and quiz body, and the
text of every Word and PDF file whose bytes were acquired (`sightline.detect.doctext`: Word by
paragraph and style, PDF from its content streams through each font's `ToUnicode` map, standard
library only; a file it cannot read is recorded as not searched, never as holding nothing). It
locates a **list under a heading or short label naming** objectives, learning outcomes, CLOs, SLOs
or competencies; a **labelled objective** anywhere (*CLO #3:*); and an **opener** (*students will be
able to*, *by the end of this module*, *upon completion of this course*) or the list it introduces.
Each item must open with a task verb from the Bloom table (`sightline.extract.bloom`), after its
label and an optional *students will (be able to)* or one adverb, which keeps a topic list out.
Each located objective is recorded with its place, its words as written, how it was found and its
**level**: *course* where its place is the syllabus or is named as one, or its heading, label or
opener names the course or a CLO; *module* otherwise. Located objectives are a separate record on
the detector's result (`located`), never observations: nothing is priced for them. When none is
located, one observation names what was searched (*no stated objectives were found in the
syllabus, N pages, N assignments, N quizzes and N Word or PDF documents*). Whether an objective
describes a single, discrete, measurable behaviour is not decided here; it is the reviewer's
reading, and the review says so. **The id.** Item 94's entry names this detector D46, but this
section already reserves D46 and D47 for the content cluster's stale-content and module-naming
detectors (OREP 1, OREP 2), so it was built as D48 rather than renumbering those.

### Content accessibility — HTML and documents (item 06)

| ID | Detector | Criteria | Tier |
|---|---|---|---|
| D21 | Image alt text: missing, empty on meaningful, filename-as-alt, over-long, decorative marking | ACD 8 | A |
| D22 | Heading structure: presence, order, skipped levels, bold-as-heading | ACD 3 · OREP 5 | A |
| D23 | Link text: "click here", bare URLs, duplicate labels | ACD 5 | A |
| D24 | Table semantics: headers, scope, caption, summary, layout misuse | ACD 6 · MOB 2 | A |
| D25 | Contrast ratio from inline and sheet styles | ACD 2 | A |
| D26 | Colour as sole carrier of meaning | ACD 7 | B |
| D27 | Caption track present on media and embeds | ACD 9 | A |
| D28 | Font family sans-serif, size ≥ 12pt in documents | ACD 2 | A |
| D29 | Text rendered as image (density heuristic, no vision model) | ACD 3 | B |
| D30 | Document accessibility: PDF tagging and OCR, DOCX styles, PPTX layouts, unique slide titles, non-automatic transitions | ACD 3–4 | A |
| D31 | Attribution or licence text near materials | OREP 6 | B |
| D32 | OER signals: known repositories and licences | **OREP 8** | B |
| D33 | Material-type variety per module | OREP 9 | A |
| D34 | HTML as primary delivery vs attached files | OREP 7 | A |
| D35 | Content chunking: page length and section breaks | OREP 5 · MOB 9 | A |
| D36 | Documents printable and downloadable | ACD 4 | A |
| D37 | Page titles present, descriptive, unique | OREP 4 | A |
| D38 | Accessibility statement for each external tool | ACD 1 | B |
| D46 | Extraneous / prior-semester content present | OREP 1 | B |
| D47 | Module naming and structural consistency | OREP 2 | A |

**Of D31–D38 and D46–D47, D33 is built (item 63).** Per module, the kinds of learning material its
items are: course page; document, slides, spreadsheet, PDF, audio and video files (by extension,
then content type, then the item's title); audio, video, document and interactive embeds recognised
by element or provider; external links; interactive items (assignments, quizzes, discussions,
external tools, H5P); and any other file or item type, named by its extension or type. A module of
one kind is a finding. An empty module is recorded as not examined, never clean; an embed no
recognised player names counts as an external link, and a module that reads as mixed only because
of such embeds is recorded as undetermined, saying so.

**As built (item 106): D30 asks about a PDF whose text Sightline cannot read.** Decided 2026-12-23
(operator). D30's probe looks for the objects a text layer is drawn with; the extractor (§06, Word
and PDF files) reads the words. A file can satisfy the first and give the second nothing: its fonts
map no glyph to a character, or its text is drawn where Sightline does not look. That is a limit of
the reader and not an observation about the file, so D30 records a **question**, apart from its
findings: Tier C, on D30's rows, naming the file and the extractor's reason, and saying what to
check. No wording says the file is inaccessible or needs a fix. A file D30 already reports, as a PDF
with no text layer or as one it could not read, is not asked about. Measured on the 11 courses of
the first RSI batch (`measurements/106-unread-files/`): of 37 acquired PDFs that gave no text, D30
reported 19 and was silent on 18, and now asks about those 18.

**As built (item 109): a file named as the syllabus satisfies D01.** Decided 2026-12-24 (operator).
Where the Syllabus screen has no body or an empty one, D01 looks for a document (`.pdf`, `.doc`,
`.docx`, `.odt`, `.rtf`) whose name carries the words it already reads in a page's name, *syllabus*
or *course information*, with an underscore read as a space. Where there is one, D01 records no
observation and **states** a fact, apart from its findings and its questions: the Syllabus screen is
empty, and this file is named as the syllabus. Where acquisition could not read the screen, the
statement says so rather than calling it empty. The name is all that is read: whether the file is
the syllabus is for the reviewer to see, one link away. A course with neither reads as before.

### Mobile (item 08)

Section renders only when the rubric pack enables it. Of the nine, four carry real independent
value; D40 duplicates ACD 6, MOB 9 duplicates OREP 5 via D35, D43 targets Flash, and MOB 5–6 are
largely undetectable.

| ID | Detector | Criteria | Tier |
|---|---|---|---|
| D39 | Embedded content accompanied by a hyperlink | MOB 1 | A |
| D40 | Layout tables and nested indent levels | MOB 2 | A |
| D41 | Text floated beside images | MOB 3 | A |
| D42 | Fixed pixel widths instead of percentages | MOB 4 | A |
| D43 | Legacy or non-mobile embeds | MOB 7 | A |
| D44 | Attachment format census | MOB 8 | A |
| D45 | Required app platform availability | MOB 6 | C |
| — | Tested on multiple mobile devices | MOB 5 | D |

**How D40's overlap with D24 was resolved, item 08.** MOB 2 reads "the course avoids the use of
tables and multiple levels of indents", and the *tables* half is already computed by D24, whose
criteria column above is `ACD 6 · MOB 2`. Both detectors declare the same `table_semantics`
capability, so a row bound to it receives from both and their effort sums — which makes an overlap
a double charge rather than a duplicate line. D40 therefore computes the **indent** half, from the
module items' own `indent` field and from markup nesting, plus the one table fact D24 structurally
cannot reach: a table *inside* another table, reported on the inner table where D24 reports the
outer one. Neither detector names the same element twice.

**D45 emits no findings.** The course names the tool; whether an app for it is published on both
platforms is answered by two app stores and by no course artifact. Each place the course sends a
learner outside Canvas is recorded as something opened and not readable, carrying the context and
the question, which is what tier C asks for and what keeps a rating from being pre-selected.

### Model-backed extraction (item 10)

Each returns JSON conforming to a fixed schema: a list of findings, each with `quote` and
`location`, and nothing else. No ratings, no prose, no summarization. **An empty list is a valid and
expected answer.**

| ID | Extractor | Criteria | Tier |
|---|---|---|---|
| E01 | Objectives and their task verbs | COAL 1–3 · ENIN 5 | B |
| E02 | Alignment references between content, activity, assessment and objective | COAL 4–6 | B |
| E03 | Interaction expectations and response-time commitments | ENIN 2 · ENIN 4 | B |
| E04 | Community-building activities | ENIN 3 | B |
| E05 | Real-world / authentic task framing | ENIN 6 | C |
| E06 | Complexity progression across modules | ENIN 9 | C |
| E07 | Source and author diversity in materials | OREP 10 | C |
| E08 | Evaluation criteria and exemplars | ASFE 2 | B |
| E09 | Grading and late-submission policy | GSOV 10 | B |
| E10 | Technical-skill scaffolding and guided practice | ENIN 12 | B |
| E11 | Objectives stated within assessment information | ASFE 1 | B |
| E12 | Varied engagement options and interaction modes | ENIN 7 · ENIN 8 | C |
| E13 | Learner contribution of outside resources | ENIN 10 | C |
| E14 | Multiple means of demonstrating achievement | ASFE 3 | C |

**E01–E10 are built (item 10), E11 (item 64) and E12 (item 65); E13–E14 are not.** The criteria column is
documentation of the reference pack, not a property of an extractor: an extractor names no
criterion and declares no capability tag, and reaches a row through the routing contract in `sightline.rubric.routing`.

**E11 as built (item 64).** It reads assignment and quiz bodies only: the question is what an
assessment's own information states, and a page or the syllabus saying the same thing elsewhere is
not that. It asks for the sentence naming an objective, outcome, goal or competency the assessment
serves, or listing what completing it lets a learner do, and not for instructions about what to
submit (those are E01's). Each verified quote carries the assessment's kind and the task verb read
off it by the Bloom table; the summary is two counts, statements and distinct assessments, never a
share. Like every topic extractor it runs from `python -m sightline.extract` and not in the batch
(item 67), so on a pack whose row already gets a row pass (ASFE 1, RSI 2) it adds a targeted pass,
not coverage. What that pass adds over the row pass, measured on the sample course, is in item 64's
roadmap entry.

**E12 as built (item 65).** Tier C. It reads course pages, the syllabus and the activity kinds
(assignments, quizzes, discussions) and not announcements, and asks for the sentence describing how
learners take part in an activity (on their own, with one other person, in a small group, with the
whole class) or a choice they are given. The counts are computed from the verified quotes by word
tables, never asked of the model: quotes per interaction mode (self-reflection, one-on-one, small
group, whole class, every mode present at zero, a quote naming two counted under both, one naming
none counted as such and never guessed into one), and quotes naming the instructor, peers, or a
choice. It drafts the question and proposes no rating. It runs from `python -m sightline.extract`
and not in the batch (item 67); what its pass adds over the ENIN 7 · ENIN 8 and RSI 15 · 16 row
passes on the sample course is in item 65's roadmap entry.

#### How extraction works, as built

- **One artifact per call.** The model is sent one page, one assignment, one syllabus, and is never
  asked which page a sentence came from. A page over the word budget is **split, never truncated**.
- **The location is computed, not believed.** The schema requires the model to say where it looked,
  and that string is never rendered. Asked the same question about the same page, three models on
  the target host answered `"Course policies (page)"`, `"page"` and `"Week 2 overview"`. What is
  rendered is the artifact the harness sent, the source line of the block the verified quote landed
  in, and the heading above it.
- **Every quote is string-matched against the document before acceptance**, and what is kept is the
  *source's* text at the match rather than the model's string. Normalization folds entities,
  typography, whitespace and case. Nothing approximate: a changed number, a dropped word or an
  ellipsis splice is discarded and logged.
- **Verification catches invention, not irrelevance.** A quote that is on the page but bears on
  nothing is verified and shown, with its location, for a reviewer to dismiss in seconds. That is
  the falsifiability §01 asks for, and it is why no extractor may skip to a rating.
- **Four outcomes are kept apart**: *no evidence found* (sent, answered, verified, nothing bears on
  it), *nothing was examined*, *nothing carried any text*, and *could not be read*. The last is
  never worded as the first.
- **The thinking pin is on where the model reports the capability**, because with it off a thinking
  model's reasoning arrives inside `message.content` — which is what the extractor parses. The
  response schema also goes to the host in `format`, which constrains generation; the response is
  validated regardless, since a constraint the host promises is not a constraint this code checked.
- **Nothing retries an answer.** A second sample at the same temperature is a second answer to the
  same question. Item 11 is a router over three runs, not a validator. A call that brought **no**
  answer back is another matter (roadmap item 83): a connection the host refused or dropped, or a
  5xx, is sent again up to three times, after 30 s, 2 min and 5 min, each retry logged and shown as
  the course's step. A read timeout (item 72's limit) and a 4xx are not retried. Only after the last
  retry does the batch stop, and it says which of the three happened: the host refused or dropped
  the connection, answered with an error, or did not answer within the limit.

### Human-only, no detector

| Criterion | Text | Tier |
|---|---|---|
| COAL 7 | Technology tools clearly support learner achievement and elevate learner engagement | C |
| MOB 5 | The course is tested on multiple mobile devices | D |

---

## §06 The model layer

Target host is an AGX Orin 64GB running Ollama (0.20.6 when item 09 measured it, 0.34.2 when item
33 did; its installed models change too). **The endpoint is configuration, never
hardcoded.** Concurrency defaults to 1. Every call logs latency, token counts and the serving model
from the first commit — the failure mode that killed an earlier local-AI pipeline on this network
was silent, not loud.

### Model selection is by capability, not by exclusion

Filtering out vision models is wrong and would remove the best available model. `/api/show` reports
`gemma4:e4b` as `['completion','vision','audio','tools','thinking']` — it is multimodal. Select on
what the work needs instead:

> **Require `completion` and `tools`; exclude `embedding`.**

That admits gemma4, rejects `llava:13b` (no `tools`) as a side effect, and leaves
`nomic-embed-text` available for background embedding exactly as intended.

### Discovery and recommendation

- **Installed models:** `/api/tags`, then `/api/show` per model for `capabilities`. Live and
  authoritative.
- **Not-yet-installed:** Ollama exposes no library-search endpoint, so recommendations ship as a
  curated manifest in the repo — 8–12 candidates sized for this host, not a 170-model browser.
- **Installing:** `/api/pull` with progress in the UI. `/api/delete` exists and is deliberately not
  wired up.
- **Third-party catalogues are unreliable.** The community mirror at `ollama-models.zwz.workers.dev`
  serves 170 models and does not contain `gemma4` — the model currently running on the target host.
  Usable as a seed for the manifest, never as a runtime source. The freshness test is exactly that:
  probe it for models known to exist.
- `thinking` is pinned explicitly per call site rather than left to model defaults, since it changes
  output determinism.

### Measured on the target host, 2026-09-17 (item 09)

Three behaviours were measured while building the client. They do not change the design above; they
say what a correct implementation of it has to do, and item 10 depends on all three.

- **A request must pin its context window.** Ollama 0.20.6 sizes its allocation from the model's
  *declared* context length unless told otherwise, so `llama3.2:3b` — a 2 GB model declaring a
  131,072-token window — is refused with *"model requires more system memory (52.2 GiB) than is
  available (48.7 GiB)"*. The same call with `num_ctx: 8192` answers in 3.7 s. `OLLAMA_NUM_CTX`
  is pinned on every call for this reason and is not a quality setting.
- **The thinking pin is capability-aware.** `think: true` against a model with no `thinking`
  capability is an HTTP 400, not an ignored field. The field is sent only when the model reports
  the capability, and omitted — not sent as `false` — when it does not.
- **Thinking off does not mean no thinking.** On `gemma4:e4b`, twice each way at `temperature: 0`:
  with `think: true` the reasoning arrives in `message.thinking` and `message.content` holds the
  answer alone; with `think: false` the reasoning arrives *inside* `message.content` ahead of the
  answer, once trailed by a `<channel|>` control token. An extractor reading `content` from a
  thinking model with the pin off therefore reads prose reasoning. Item 10 chooses the pin per
  call site with this in front of it; `ChatResult` keeps the two fields apart either way.

### The 3× router, built 2026-09-17 (item 11)

Each extraction runs three times and the runs are compared **on the extracted spans, after
normalization** — not on prose, not on a count of findings, and never on a rating. A subject whose
runs returned different spans is marked *needs attention*.

- **Agreement is not marked.** Not "confident", not `agreed: true`, not a run count beside a quote.
  A subject whose runs agreed carries exactly what one run produced. The zero-variance failure in
  the section above is the reason: three identical confident answers is what a mildly agreeable
  model returns on a weak prompt, so a marker for it would be strongest exactly where it is most
  wrong.
- **The evidence downstream is the union, never the intersection.** Every span was string-matched
  against the source before acceptance, so a span one run returned is a passage that demonstrably
  exists. Filtering by how many runs agreed would be variance used as a truth signal, which is the
  thing the router exists not to do.
- **Three run outcomes per span, kept apart**: returned, read-and-not-returned, and *the artifact
  was unreadable in that run*. The third is not a disagreement — a run that could not read a page
  did not fail to find a sentence in it, and counting it as one reports a single failure twice and
  as the wrong kind of thing.
- **A span's identity is its position as well as its text.** One sentence can appear twice in one
  artifact — a policy restated under two headings is ordinary in a syllabus — and extraction
  verifies and locates each occurrence separately, so one run legitimately returns two quotes of
  the same text. Keyed on text alone the union keeps the first and drops the second: a verified
  quote, with a location a reviewer could have opened, lost to the comparison rather than to any
  filter. The position is safe to key on because the *harness* computes it and not the model; the
  model's own account of where it looked is kept apart and never read here.
- **The counts and the Tier C question are recomputed over the union**, not taken from a run. A
  single run's summary describes that run's evidence, so printing it beside the union's quotes
  would put a count next to a list it does not count — a machine-authored line a reviewer
  falsifies by counting what is under it. Both are pure functions of the evidence and neither goes
  near a model, so this is arithmetic and not a second opinion. Three runs of a Tier C criterion
  are still three extractions and none of them is a rating.
- **Cost is linear and is not amortized.** Concurrency is 1, so three runs take three times as
  long. Measured over the synthetic sample course on `llama3.1:8b`: **127 model calls a pass, 381
  for three runs**. That is the number a per-extractor selection UI would exist to reduce, and it
  is why the router is asked for by `--runs` rather than being the default.
- **The disagreement set is recorded as a document** — per flagged subject, the extractor id or the
  whole rubric-row request, plus exactly the artifacts that differed — so escalation re-runs that
  subset rather than the course.
- **Where the flag is surfaced.** The extraction screen names it, and the serialized comparison
  carries a `needs_attention` object — present only when the runs differed, absent rather than
  false when they agreed, so a renderer cannot read the key as a boolean to sort on. A batch runs
  one pass and never builds a `Comparison`, so a review file holds no such payload and the review
  screen (item 16) renders none; if a later item puts one in the review file, it renders
  `ATTENTION_NOTE` with it.

### What a routed row costs, measured 2026-09-28 (item 33)

A routed row is answered **one passage per call, one row per call, over every passage of the
course**, and that stays the design (a passage whose text another passage already holds is not
asked again, item 81, nor one reading the same as an answered one with numbers and titles aside
where every quote verifies alike, item 102; a Word or PDF file is read only where the row's terms match it, item 95; a
row with a scope reads only the kinds of item and places it names, item 100; all below). Item 33
measured the three ways of making fewer calls against the current behaviour as ground truth, on
one model (`qwen3-coder:30b`) over the synthetic sample course, and every one lost verified quotes
well beyond two identical runs' disagreement with each other:

- **Several rows per call** loses a third or more of the evidence at two rows per call and
  attaches quotes to rows they do not bear on (an instructor-response sentence filed under
  "getting to know the instructor" and "formative feedback"). It was also **slower**: a call's
  time is mostly the tokens it generates (about 25 ms each), not the call, so halving the calls
  and generating more saved nothing.
  Item 103 measured it again on 2026-12-23, with `qwen4:35b-a3b-q4_K_M`, thinking on, and only the rows
  in scope (item 100) in each call: on the pilot prompt set 19 and 20 of 30 rows lost more quotes than
  two reference runs disagree, where a repeat of the one-row calls failed 5. It was faster this time,
  by about 40 %, and it is still not built (`measurements/103-one-call-per-passage/`).
- **Several short passages for one row per call** (item 82, 2026-12-24, the same model, passages of at
  most 200 words) lost 12 to 18 % of the quotes at 2, 4 and 8 passages a call, where two one-passage
  runs lose at most 11 % of each other's. It is close, and it is not built: short passages take 18 % of a
  pass's model time, and a call of 8 halves that (`measurements/82-short-passages-packed/`).
- **A word-overlap pre-filter** and **embedding similarity** narrow a row's corpus, and a row whose
  evidence is spread across the course — a Tier C row such as "varied types of activities" had
  quotes in 12 of 15 passages — loses it wherever the filter looked away. Keeping two thirds of the
  passages by embedding rank still lost quotes on 13 of 47 reference rows and emptied 3.

**What this means for a later change.** A narrowing that ships anyway must say on the row how much
of the course it read ("5 of 15 passages examined"), because a row that looked at a third of the
course and reports nothing is not the same artifact as one that read all of it. Asking about the
same passage twice and picking an answer is ruled out by §01. The numbers, and the instrument that
reproduces them, are in `docs/ROADMAP.md` under item 33.

### Kept answers, built 2026-12-16 (item 80)

**Each model call's answer is kept, and an identical request is answered from it rather than
asked again.** The key is a SHA-256 over the request exactly as it is sent (model name, the full
messages, `think`, `format`, `stream` and every option, `temperature` and `num_ctx` among them),
**the model's digest as the host reports it in `/api/tags`**, and a store version. A re-pulled
model under the same name has a new digest and misses; a host that reports no digest bypasses the
store, and every call is asked as before. The digest is read at the start of each course's extract
stage. The answers live under the data root (`cache/answers/<2 hex>/<key>.json`, written
atomically) and never in the repository, and `cache/` is left out of backups (§04).

- **Only a complete, parsed, successful answer is kept.** The extraction loop keeps an answer once
  the schema parse has accepted it. A host error, a timeout, a 5xx after item 83's retries, an
  unparseable reply and a reply the host says stopped for any reason but `stop` are never kept, so
  each is asked again next time.
- **A kept answer is the answer this exact request got.** It is not a second opinion, and nothing
  picks between two (§01): one key holds one answer, the first complete one. A hit hands back the
  raw answer, and everything after the model runs on it as on a fresh one: the parse, the quote
  check against *this* passage, and location. Reused evidence is byte for byte the fresh evidence.
- **A reused call costs nothing and says so.** Its call record carries `reused: true` and no
  latency or tokens. The extract stage's statement and detail count calls made apart from answers
  reused, the run page's step does the same, and item 70's median call time is made of calls the
  host answered only.
- **The 3× router never reads the store.** Its runs exist to ask the same question three times and
  report the difference; a run answered from a kept answer would report agreement nobody measured.
  The topic extractors' command-line pass does not use it either.
- **Identical passage text under different headers** has a different prompt, so a different key:
  the store never matches it. That is item 81, below.

### The same text, asked once per routed row, built 2026-12-16 (item 81)

**Within one course, a routed row asks about a passage's text once, however many places hold it.**
A course repeats itself (the same contact block on a page in every module), and the header that names
the place (title, kind, module path) makes each copy a different request, so kept answers save none
of them. Decided 2026-12-16 (operator): reuse on identical text although the headers differ.

- **Identical means identical.** Two passages share an answer only when their `text`, the passage
  exactly as it is sent and checked, is the same string. No normalization: a passage differing by
  one character is asked itself, unless item 102's templated sharing (below) takes it, under its
  own check.
- **Asked under the first place's header, in course order.** For each routed row, the first passage
  in course order holding a text is asked; every later passage holding it is not sent. If the first
  copy could not be read (a host error, an answer that fails the schema), the next copy is asked
  itself and is the one later copies use.
- **Verified and located in every place.** The answer is checked word for word against each
  passage that shares the text, and each verified quote is located in that passage, so every place
  keeps its own verified locations and links and is in the review exactly as if it had been asked.
  Nothing is dropped; a quote that fails verification is discarded at each place, as it would be.
- **Each reusing place says whose answer it used.** Its call record carries `answer_from` (the
  first place's label and artifact id), no latency and no tokens. The row says it in the phrase
  bank's words (`B.quotes_shared`: every variant says *asked once*, linted at load), and the extract
  stage's statement and the run page's step count these passages apart from calls made and answers
  reused.
- **Only a routed row does this.** The 3x router's runs (item 11) and the topic extractors' command-
  line pass ask every passage: the router exists to ask the same question again and compare.
- **Measured on the pilot's 8 cached courses** (read in place, counts only,
  `scripts/measure_same_text.py`): 79 of 816 passages repeat an earlier passage's text, 0 to 49 a
  course; at 11 routed rows that is 869 of 8,976 calls a pass, 539 of 3,091 on the largest course.

### Templated pages, asked once per routed row, built 2026-12-18 (item 102)

**Within one course, a routed row asks once about passages that read the same with their numbers
and their own titles set aside.** Module overview pages built from one template differ in their
numbers and titles, so item 81 asks each. Decided 2026-12-17 (operator).

- **The key.** Item 73's normalization (`extract.groups.passage_key`: case-folded, every run of
  whitespace and punctuation one separator, every run of digits one placeholder), with every
  whole-word occurrence of the passage's own item title, normalized the same way, removed
  (`extract.groups.template_key`). A passage left with nothing to compare (its title only, or
  punctuation) has no key and is never matched this way.
- **Exact text first.** A passage whose text an answered passage holds exactly takes that answer
  as item 81 says, unchanged. Only a passage with no exact copy answered is matched by the key.
- **Every quote is checked in each place, both ways.** The first answered passage holding a key
  supplies its answer to a later one only where every quote in it verifies verbatim in the later
  passage exactly as it did at the first place: verified at both, or at neither. A quote that
  verified there and does not here (*Module 3 runs for two weeks* on Module 4's page), or one that
  verifies only here, means the answer does not carry: that place is **asked on its own**, and
  nothing from the first answer is recorded there. So no quote is ever located on a page it is not
  on, and the evidence is what asking every passage would give, place for place.
- **The record.** A place that took the answer has `answer_from` naming the first place (its label
  and artifact id), with `template: true`; an item 81 record serializes as before, without the key.
  No latency, no tokens. An exact copy of a place that took a templated answer takes the same
  answer and names the same first place, recorded as templated: that is where the answer was given.
  The row says it in the bank's words (`B.quotes_shared_template`: every
  variant says *numbers and titles aside*, linted at load), counted apart from item 81's
  `B.quotes_shared`; the extract statement and the stage detail (`templated`) count it apart too.
  The run page's step counts both as passages *not asked again, reading the same as another*.
- **Only a routed row does this**, as item 81: the router's runs and the topic extractors ask every
  passage. The prompt sets (item 89) share within a document as the row pass does.
- **Measured** (`measurements/102-templated-once/`, no model, the real loop against a fake host,
  before = item 81 alone): the sample course has no templated pages and saves no call
  (RSI 51 → 51, 3.1.3 284 → 284); the pilot's 9 cached courses, RSI pack, read-only, save at most
  52 calls a pass (3,808 → 3,756), 37 (1,676 → 1,639) against a host quoting each passage's first
  line.

### The frozen prompt test sets, built 2026-12-16 (item 89)

**A change to a prompt, a model or a setting is judged on the same passages every time.** Decided
2026-12-16 (operator): two sets, one harness (`python -m sightline.promptset`; the commands are in
`docs/DEVELOPMENT.md`).

- **The synthetic set is committed.** It holds invented passages for every row the shipped packs
  route, with the quotes each must yield, plus three course readings every row must yield nothing
  on. Its reference is those quotes. CI proves the harness on it with a fake model: the scoring,
  the quote check and the report. Which rows route is computed from the packs and this build's
  detectors alone, as the coverage report computes it, and the set must hold exactly those rows.
- **The pilot set never leaves the data volume.** It is a fixed sample of the cached pilot
  courses' passages, chosen by a committed rule: per course, the newest cached document, and its
  artifacts ranked by a hash of identifiers, never of text. It records each passage by identifier
  and the SHA-256 of its text. A passage that no longer matches its hash refuses the set, and a
  missing set file is an error, never an empty pass. Its reference is the current prompt's first
  recorded run.
- **Every call goes through the shipped row pass** (`answer_request`), with the thinking pin the
  model's capabilities choose. No kept answer is read (item 80), because a reference run answered
  from the other's answers would report agreement nobody measured. Rows whose prompts are
  identical over the same passages are asked once.
- **Answers are spans and the report is counts.** An answer keeps each verified quote as a
  passage and offsets, never the text. Per row, the report gives quotes kept, gained and lost
  against the reference (item 33's overlap rule), plus discards and unreadable passages. Beside
  them it puts reference runs 1 and 2's disagreement with each other, since a smaller difference
  is not a difference between prompts (§01, item 10). The report is checked for counts only
  before it is printed or written, and it is the only output a later item commits. Nothing here
  rates a row, a prompt or a model.
- **It refuses to run beside a Sightline run** that is going or waiting, since both would share
  the model host.
- **A third reference run is the control** (*as built, item 107, 2026-12-24*). `reference` records the
  current prompt three times. A run is *beyond* the reference runs' disagreement on a row when it loses
  more of run 1's quotes than run 2 does, or more of run 2's than run 1 does (the rule of items 87 and
  103). Run 3 is put through that rule in the candidate's place, and the report names the candidate's
  rows and the control's side by side: the control's are what the rule picks out when nothing changed.
- **The report says whether the control could have differed.** At temperature 0 a request repeats its
  answer while the host resumes it from the same number of cached prompt tokens (items 82, 84, 85). Each
  answer keeps that number per call (`prompt_eval_cached_count`), with a hash of the prompt. The
  report counts the control's calls resumed from another number than in both other runs. With
  none, it says that the control does not show how often the rule picks out an unchanged prompt.

### Per-row search guidance, built 2026-12-16 (item 87)

**A pack row may tell its row pass what counts for it and what does not.** Decided 2026-12-16
(operator): the guidance is drafted in a PR, the operator approves it, and it is measured on the
pilot prompt test set before it reaches a prompt.

- **What it is.** An optional `guidance` on a pack row: one to three single lines of at most 160
  characters, and a required `send` flag. The schema bounds both, in the pack and in the mapping
  file it is written in (`rubrics/maps/<pack>.yaml`). Each line opens *Counts:* or *Does not
  count:*, and is drawn from that row's own wording (for 3.1.3, also its own *Course
  Example/Evidence of Compliance* column), never another instrument's (item 79's rule). It passes
  the register lint in its row's tier. It narrows where the model looks. It is never a rating, a
  band or a score, and it changes no verification: every quote is still checked against its
  passage.
- **How it reaches a prompt.** The routing request carries a row's lines only when `send` is true
  (`RubricPack.sent_guidance`, read by the batch's projection stage). The row pass appends them
  to its ask, after the expectations and after a row's checklist questions (item 86), and before
  the rules, under one fixed label (*What counts
  for this criterion, and what does not:*), one bullet a line. A row without guidance, or with
  `send: false`, prompts byte for byte as before item 87, and its request serializes without the
  key. A review file therefore keeps its bytes.
- **It is not a binding.** Guidance stays out of the bindings fingerprint (item 22), so editing a
  draft never orphans an accepted bindings state.
- **How a draft is switched on.** `python -m sightline.promptset run --guidance drafts` asks the
  pilot set with every draft against a reference recorded with `--guidance none`. A row is
  switched on only where its guided run loses no more of the reference's quotes than the second
  reference run loses against the first (item 89's yardstick). Item 87 had no control beside that
  figure; a reference recorded since item 107 has one. The nine drafts left off stay off until the
  gold set (item 88) says whether the quotes they drop are wanted (operator, 2026-12-24).

### Word and PDF files, chosen by keyword, built 2026-12-17 (item 95)

**A routed row's pass reads the course's Word and PDF files as well as its bodies, and a keyword
filter chooses which.** Decided 2026-12-17 (operator), narrowed the same day to files only (item 100
scopes the bodies). The text comes from the extraction item 26 wires and item 94 reads
(`sightline.detect.doctext`, the standard library, no model call), split into passages like any
body; a course's files are read once for every row.

- **The terms are pack data.** Each routed row's mapping entry carries `documents: terms:`, words
  and short phrases drawn from the row's own criterion text, its guidance (item 87) and its
  checklist questions (item 86). Both shipped packs give every routed row terms, and the suite fails
  when a routed row has none. `filter: false` sends a row every file. The terms never reach a
  prompt, are not a binding and stay out of the bindings fingerprint (item 22). The operator waived
  the review of the drafted terms on 2026-12-17 and approved them in advance.
- **The rule is in code, and checkable** (`sightline.extract.terms`). A file reaches a row only if a
  term matches its name or its text: whole words, case folded, a plural `s`/`es` allowed; a term
  ending in `*` also matches longer words it begins; a phrase matches its words in order; any run
  of characters that is not a letter or a digit reads as one space, so a file name's underscores and
  hyphens separate words. Nothing approximate, nothing asked of a model.
- **A file the filter skips is not asked, and the row says so.** It is kept on the row's result
  (`ExtractorResult.not_asked`, each with its place and the reason *no term matched*), counted in
  the row's statement, and named in one sentence on the review screen, the PDF and the workbook
  (`B.files_not_asked`, which says *no term matched* in every variant). It is never counted among
  the passages searched and never worded as a place where nothing was found. This is the narrowing
  item 33 warned of, and it ships saying on the row what was not read.
- **A file that cannot be read is named as unreadable, whatever its name** (item 94's record):
  what its text would have matched is not known, so *no term matched* would claim more than was read.
  D30 asks the reviewer about a PDF whose text could not be read (§05, item 106).
- **The locating rows** (items 94 and 104: RSI 1, COAL 1, COAL 2, GSOV 9) read the files their terms send. Where the
  row pass quoted nothing and the parser's observation is priced (`settle`), the row's note says how
  many files the row pass did not read; the parser's own search read every file it could. A row in
  an uploaded pack with no `documents` reads no files, unless it is bound to a locating capability,
  which reads every file as before.
- **Measured on the sample course** (`measurements/95-documents/`, no model): the bundle carries no
  bytes, so 165 and 690 calls stay 165 and 690; with synthetic text for its three files, 168 → 183
  (RSI) and 696 → 726 (3.1.3).
- **Measured on the pilot courses' files** (`measurements/95-documents/pilot.json`, counts only):
  21 document passages sampled from 16 files of the 8 pilot-set courses by a hash of identifiers,
  each asked of the 11 routed RSI rows with the filter off (231 calls, `qwen4:35b-a3b-q4_K_M`). The
  drafted terms sent 162 of the 231 pairs; of 210 verified quotes, **185 were in pairs the terms
  send and 25 in pairs they skip**, all 25 on RSI 2 (4), 13 (2), 15 (11) and 18 (8). By the
  decided rule those four rows, and their 3.1.3 copies COAL 5, ENIN 3, ENIN 7 and ASFE 4, ship
  `filter: false` and read every file; their drafted terms stay beside it. The other seven RSI rows
  lost no quote on this sample. A sample of 21 passages cannot show that they never will.

### Each routed row reads its scope, built 2026-12-18 (item 100)

**A routed row's pass reads only the kinds of item and the places in the course its evidence lives
in.** Decided 2026-12-17 (operator). Before item 100 every routed row asked every item: on ENGL
4870, 11 RSI rows × 139 body passages, 1,529 calls.

- **The scope is pack data.** A routed row's mapping entry may carry `scope: {kinds, positions}`
  (`rubric/pack.py` `Scope`, the schema, the mapping file; validated at load, an unknown name refused
  by name). *Kinds:* `syllabus` (the course's syllabus, and a Word or PDF file whose name says
  *syllabus*), `page`, `assignment`, `quiz`, `discussion`, `announcement`, `document` (a Word or PDF
  file). *Positions*, whatever an item's kind: `course_home` (the front page, and the syllabus where
  it is the course's home view), `first_module` (every item of the module with the lowest position
  that points at an item of the course), `module_overview` (each module's first such item, and any
  of its items whose title reads as an overview by D03's own words). `sightline.extract.scope` says
  exactly what each holds. Nothing there calls a model: whether an item is in scope is a fact
  anyone can check by opening the course.
- **The scope chooses which passages are asked, never what is asked.** A passage inside the scope is
  prompted byte for byte as before; one outside it is not opened, not counted as examined and not
  listed. Item 95's terms still choose among the files inside the scope; a scope naming `document`
  or `syllabus` reads files even where the row has no terms. The scope never reaches a prompt, is
  not a binding, and stays out of the bindings fingerprint. The prompt sets (item 89) ask their own
  fixed passages and carry no scope.
- **Out of scope is never reported as absent.** The row's result counts what each part of its scope
  held (`ExtractorResult.scope`, zeros included, each item under the first part that holds it), and
  every statement that nothing was found names it: the extract stage's statement (*examined 4
  artifact(s) in this row's scope (1 syllabus, 1 announcement and 2 items in the first module)*), the
  row's evidence sentence, a checklist question with no quote (`B.checklist_none_scoped`), a scope
  that held nothing (`B.quotes_nothing_in_scope`, `C.question_nothing_in_scope`, which add that items
  outside it were not searched), and `settle`'s note. `register.yaml` requires *this row's scope* in
  every variant.
- **A row with no scope reads every passage**, as before; its request and result serialize as before.
- **The shipped scopes** (`rubrics/maps/`; drafted, and the operator waived their review and approved
  them in advance on 2026-12-17): RSI 1, the syllabus, documents and module overviews; RSI 2, 15, 16,
  17 and 18, assignments, quizzes and discussions; RSI 3 and 14, the syllabus, documents and the
  first module; RSI 4, the course home and module overviews; RSI 12, the syllabus, announcements and
  the first module; RSI 13, discussions and the first module. 3.1.3's rows of the same text carry the
  same scope; 39 of its 46 routed rows carry one, by the same reading of their text, and COAL 4,
  COAL 6, COAL 7, OREP 1, OREP 2, ENIN 11 and MOB 9 (evidence spread across the course) carry none.
- **Measured** (`measurements/100-row-scopes/`, no model): sample course 165 → 51 calls (RSI) and
  690 → 284 (3.1.3). Pilot, RSI, counts only, 9 cached courses: 20,366 → 4,251 passages asked; the
  course matching the entry's ENGL 4870 composition, bodies only with item 81's sharing, 1,529 → 196
  (with its Word and PDF files, 2,999 → 557).
- **What a scope gives up.** Item 95's pilot found verified quotes in Word and PDF files on rows whose
  shipped scope names no `document` (RSI 2, 4, 12, 13, 15, 16, 17, 18: 146 of the 210 quotes on its
  21 sampled passages). Those rows now read a file only where it is named a syllabus or sits at one
  of their positions. Adding `document` to a row's kinds restores the rest.

### A presence row stops once evidence is in five places, built 2026-12-18 (item 101)

**A row whose criterion asks whether something is present stops asking once quotes are verified in
five places.** Decided 2026-12-17 (operator). On ENGL 4870, RSI 1 verified 257 quotes in 66 items,
and a reviewer reads a handful.

- **The stop is pack data.** A routed row's mapping entry may carry `stop_after: 5`, or
  `stop_after: {places: 5, per: module}` (`rubric/pack.py` `Stop`, the schema, the mapping file;
  validated at load: a whole number of places, at least 1). The stop never reaches a prompt, is not a
  binding and stays out of the bindings fingerprint. The prompt sets (item 89) carry none.
- **A row with a stop asks in a fixed likely-first order:** the syllabus (and a Word or PDF file
  named as one), Word and PDF files, the first module, module overview items, then everything else,
  each group in course order (`sightline.extract.scope.likely_first`). An item two groups hold takes
  the earlier. A row without a stop asks in course order, as before.
- **It stops once quotes are verified in that many distinct items.** A quote that does not verify is
  no place. With `per: module` each module is counted apart (by the module that holds the item, the
  lowest-positioned where several do), a module stops on its own, and an item in no module is always
  asked. Item 81's sharing still applies to what is asked.
- **What is not asked is counted, never described.** `ExtractorResult.stopped` (`Stopped`: places,
  passages not asked, and for a per-module stop the modules that reached it) is recorded only where
  a passage went unasked. The extract statement adds *stopped after evidence in 5 places; 40
  passage(s) not asked*, and the row says so on the review screen and in the evidence report
  (`B.quotes_stopped`, `B.quotes_stopped_per_module`, register B, role `evidence`). `register.yaml`
  requires *not asked* in every variant and forbids the clean-result wording in them: no line says
  nothing else exists. Items not reached are not counted as examined. The batch's call estimate is
  still every passage a row may ask.
- **The shipped stops** (`rubrics/maps/`; drafted, and the operator waived their review and approved
  them in advance on 2026-12-17): RSI 1, 3, 12 and 14 at 5 places, RSI 4 at 5 places per module, and
  the 3.1.3 rows of the same text (COAL 1, GSOV 1, ENIN 1, ENIN 4; GSOV 4 per module). Rows that must
  check every item carry none (RSI 2, 17, 18; RSI 11 is Tier A and not routed).
- **Measured** (`measurements/101-stop-after/`, no model, the real loop against a fake host that
  quotes every passage, so the most a stop saves): sample course, the stopping rows 22 → 21 calls in
  each pack (only RSI 12 / ENIN 1 hold more than five items there). Pilot, RSI, counts only, 9 cached
  courses with their files: 3,148 → 1,016; the course matching the entry's ENGL 4870, 445 → 64. RSI 4's
  per-module stop was reached in no module of any course: a module holds one or two overview items.

### Escalation

An OpenAI-compatible adapter lets a higher-capability model re-run *only the disagreement set* from
the 3× router — typically a handful of criteria per course. Configured through the same UI. **Held
as blocked** pending confirmation of ChatGPT Edu API access; the app functions fully without it.

---

## §07 Effort model and ratings

| Rating | Band | Assigned when |
|---|---|---|
| Sufficiently Present | — | No qualifying defects found, on a **Tier A** criterion; or stated objectives located on RSI 1, COAL 1 or COAL 2 (item 94, below) |
| Minor Revision | ≤ 0.5 h | Rolled-up cost within the first band |
| Moderate Revision | 0.5–2 h | Rolled-up cost within the second band |
| Major Revision | 2 h + | Rolled-up cost above the second band |
| Not Applicable | — | Tier D, or the feature is absent by design |
| No Response | — | **Every Tier C criterion.** Never pre-selected. Also a Tier B criterion whose detectors found nothing |

> **Decided 2026-12-17 (operator; roadmap item 96).** The faculty report carries one **course colour** (red,
> yellow or green), computed only from the reviewer's recorded ratings, in proportion to the rated criteria (96).
> It is the one course-level figure. No hours are summed, and no colour is drawn from a proposal.
>
> *As built (item 96):* `sightline.rubric.colour.course_colour` is the one function, its thresholds the two
> constants beside it (`RED_MAJOR_SHARE`, `YELLOW_MODERATE_MAJOR_SHARE`), compared as exact fractions. It is
> handed only the reviewer's latest ratings, so a proposal cannot reach it; a criterion with no recorded rating
> withholds the colour, and a proposal of Not Applicable is such a criterion. A recorded No Response counts among
> the rated criteria. The review screen's index shows it as a stoplight (only the lit lamp carries its word) with
> the counts and the criteria the reviewer left out; every row proposed or recorded Not Applicable carries a
> warning. The workbook does not carry it; the faculty report prints it in item 99. The register lint's `colour`
> list allows the colour words only in the colour block's entries.

**As built (item 94): the one exception to item 28's rule, for RSI 1, COAL 1 and COAL 2.** Decided
2026-12-17 (operator). A Tier B row bound **only** to a locating capability (`objectives_stated`,
D48; `sightline.rubric.routing.LOCATING_CAPABILITIES`) reads **Sufficiently Present** when D48
located a stated objective at the level the row's own text names: *module* for a criterion opening
"Module objectives" (COAL 2), *course* otherwise (RSI 1, COAL 1). The row stays Tier B: the
located objectives, each with its place, are its evidence, the review says whether each describes a
single discrete, measurable behaviour is the reviewer's reading, and the row pass still gathers
quotes beside them. **None located** leaves the row at No Response and holds D48's "none found"
back from it (`Contribution.withheld`), because the row pass decides, and for these rows the row
pass reads the text of Word and PDF files as passages too (`ExtractionRequest.documents`; item 95
widens that to every row). After the row pass, `sightline.rubric.project.settle` (the batch's score
stage) settles each such row: where the row pass **quoted** passages, it stays at No Response with
those quotes as its evidence (confirmed by the operator 2026-12-17); where it read every passage and
quoted **nothing**, D48's observation naming what was searched is put on the row and priced like
any other, and the row is banded. A row pass that did not run, crashed or left a passage unread
settles nothing. Settling is idempotent. Objectives located only at the other level settle nothing
either: the row stays at No Response with its located passages.

**As built (item 104): the exception extends to GSOV 9.** Decided 2026-12-23 (operator). GSOV 9
("Syllabus features measurable, student-focused course objectives prominently") binds
`objectives_stated` in place of `outcomes_defined`, beside `syllabus_presence`, which it keeps. A
locating row may therefore bind a syllabus check beside its locating capability
(`LOCATING_COMPANIONS`), and nothing else. Its criterion opens by naming the syllabus, so only an
objective located **in the syllabus** is its evidence: the Syllabus screen's body, or a page or
file named as the syllabus. One stated on another page, *CLO 3:* included, leaves it at No
Response. Located objectives read Sufficiently Present only where D01 recorded nothing: with an
observation of D01's (none is recorded where a file is named as the syllabus, item 109) the row is
banded from it, as before, with the located objectives listed beside it. Where D48 located none anywhere, its observation waits for the row pass as on the other
three rows, and joins D01's on a row already banded.

Action-plan ordering is two-axis: the `Essential`/`Important` flag crossed with the computed band.
Essential + Major sorts to the top. MOB criteria have no priority flag, so ordering must tolerate a
null.

> **The bands above are the instrument's own and need no calibration.** They are printed on the
> `Instructional Designer` sheet as column headers: row 3 carries the rating names, row 4 the
> ranges directly beneath them — `T4` "1/2 hour or less", `U4` "1/2-2 hours", `V4` "2+ hours". The
> RSI instrument prints the same three on its rows 6–7. Sufficiently Present has no band, because
> it is "no qualifying defects found" rather than zero hours.
>
> **The per-defect cost table is a different matter and remains uncalibrated.** Nothing in either
> workbook prices a defect. `CONFIG`'s `timeToFix` (`CONFIG!$H$15:$K$19`) is **not** the effort
> table an earlier revision of this spec claimed it was: it maps **rating → hours**, the inverse of
> what Sightline computes, and its `VALUE` column (Major 1, Moderate 2, Minor 3, SP 4) is an
> inverted scale that exists to be averaged — precisely the aggregate score §11 forbids. Do not
> seed costs from it. Costs ship as a labelled placeholder (roadmap item 12a); bands display as
> estimates and are trivially overridable until item 12b fits them.

**As built (item 12a).** The cost table is keyed on the **detector id** — cost follows the work,
which the detector's check fixes far better than the finding's learner-facing severity does — and
lives in one file, `src/sightline/rubric/costs.yaml`, overridable by `SIGHTLINE_EFFORT_COSTS`. An
unpriced detector costs a documented non-zero default and is named in the pack coverage report. A
banded row carries a **near-boundary marker** when its hours fall within a margin of a threshold,
with a wider margin at Sufficiently Present / Minor, where independent human reviewers disagree
most; it is a computed distance, never a confidence. Item 24 renders the persisted marker with the
proposal's effort in the PDF and on the review screen, explained by one templated legend. Overrides
persist beside the machine proposal
in the run store's `rating_overrides` table (§09). No course-level total of hours is computed: a
sum of effort across rows is an aggregate score with a clock face on it (§11).

**As built (item 28).** A pack binding says a capability is *relevant* to a row; the row's tier says
whether it *settles* it. §02's "A: rating pre-selected" against "B: rating proposed" is read
literally: only a Tier A row can read Sufficiently Present, and a Tier B row whose detectors found
nothing stays at No Response with a note naming what was examined. A Tier B row whose detectors did
find something is proposed a band, noted as covering only what they can see. A Tier A row's
bindings settle it *together*: while one of them examined nothing (no detector yet, unknown to the
build, or absent from the run), the others finding nothing leaves it at No Response too. Item 94
makes the one exception, for a Tier B row bound to a locating capability, and item 104 extends it
to GSOV 9 (above).

**As built (item 109).** A fact a check states (§05) is never priced and is no line of the action
plan, and it does not keep the check from being clean, because the check is satisfied. It is
printed under each of the check's rows on every surface, in register A with the place linked. So
GSOV 7, 8 and 10 stay at No Response with their located passages, and GSOV 9 reads its objectives.

**As built (item 106).** A question a check asks (§05) is never priced: it adds no hours, moves no
band and is no line of the PDF's action plan. It does keep a row from reading clean. A row whose
checks recorded nothing and left a question open stays at No Response, saying so, because
Sufficiently Present is for a row whose checks found nothing they could not account for.

---

## §08 Outputs and voice

### Two artifacts

The two artifacts are the **workbook**, the exhaustive review of record in the rubric's shape, and the
**report**, which is two PDFs (roadmap item 99, decided 2026-12-17, operator): a short **course report** addressed
to the faculty member, and the **evidence report** for the instructional designer. One export writes all three
(`course-report.pdf`, `evidence-report.pdf`, `review.xlsx`) through the gate (§09), and **only once the reviewer
has recorded a rating on every criterion**; until then it is refused, naming each unrated criterion, and nothing is
written. Not Applicable and No Response are ratings. The course report is written from the reviewer's record; the
evidence report and the workbook print the proposals beside it.

> **As built (item 99).** `sightline.report.course` builds the course report and `report/templates/course.html` with
> `report/course.css` prints it; `sightline.report.export.export_course` writes the three files, refusing first with
> `UnratedCriteriaError` while `unrated_criteria` names any. The evidence report is the PDF described below under
> *PDF evidence report* with its title block changed and nothing else: *Evidence report* above the course name and
> in the document's title (`evidence_report_title`; the review screen keeps `report_title`). Measured on the
> committed sample in the dev image, the 30 pages before and after differ only in that line on page 1, and the
> report's HTML outside its title block hashes the same as on origin/main for the sample and for a fully rated
> review. The workbook does not change. The review screen's export control says what is written and when.

> **As built (item 97).** The review screen's row: its fields; the evidence summary (§01's *As built*), or the
> reviewer's saved text labelled as theirs, with a collapsed form to edit and save it; then its blocks, in which each
> check that recorded observations is one condensed line (its count, how many Canvas items hold it, and the three
> items holding the most, each with its count: `sightline.rubric.condense`, worded by the bank's
> `A.check_condensed`), observations and located items are not listed, and quotes are the count line and the pointer
> to the workbook; then **one expander of at most five examples** — passage groups first, most places first, each
> with every place's link, then located items and observations, the item holding the most first. A row's checklist
> (item 86) is still listed in full, because the workbook's Checklist cell names the review screen for lines it cannot
> hold. The evidence report prints the reviewer's saved summary with each criterion, in full or compact, labelled
> *as saved by the reviewer*, and nothing for a criterion nobody saved one for (the committed sample is unchanged by
> it); since item 99 the course report prints it too, as the approved summary. The PDF's pointer line now names the
> workbook alone.

> **As built (item 105).** The summary's digest names every place by its title and keeps the ids apart: each
> evidence line ends with the ids it may be cited by under a `sources` label, and the list of places gives the title
> first and the id after it. The prompt states the rule beside its JSON example and again after the evidence, so the
> model has a name to write and no id to copy; an id written in a sentence is still refused. The check reads the
> course as it is written, never looser: a figure ends at its digits (*CLO 4,* states 4); a number with the
> capitalised words before it is a name, not a figure, only where that whole name stands verbatim in a place's title
> or a verified quote (*CLO 7* the evidence does not hold is refused); a quote matches without one mark of
> punctuation inside its closing quotation mark, never an ellipsis, and a quote that stops at the digest's `[cut]`
> mark matches the words shown before it; the criterion's code and the titles are course words only as whole words,
> and a code of digits only after *criterion* (the RSI code `1` had masked the 1 of `186`). A summary drafted from
> an earlier digest reads as stale and is not shown.

> **As built (item 98).** Under the reviewer's rating, a rated row shows its **revision suggestions**: the drafts,
> labelled as the model's and as exported only once accepted, each with the Canvas items it concerns as links and
> three controls (*Accept as written*, *Delete*, and a collapsed *Edit* that saves and accepts the edited text); an
> accepted or edited one says by whom and when, and an optional enhancement is labelled so. A queued draft reads
> *queued*, one being drafted *being drafted*, and a refused or failed one says why; suggestions drafted for an
> earlier rating sit in a collapsed *Drafted for an earlier rating* list with no controls. **The evidence report
> prints each accepted suggestion with its criterion**, in full or compact, labelled *Revision suggestion, accepted
> by the reviewer* (or *Optional enhancement, …*), and nothing where none was accepted (the committed sample is
> unchanged by it); since item 99 the course report lists them in its summary of revisions and its strengths. The
> workbook does not change.

- **XLSX workbook** — every criterion on the selected rubric, with proposed rating, evidence column
  filled with quotes and counts, action-plan column filled with the located items (the reviewer
  writes the plan), and a Canvas link per finding. Macro-free, UTF-8, single header row per sheet, no merged cells. Must survive a
  round-trip through CSV without loss, which the current instrument does not.

  **As built (item 13).** `sightline.workbook`: a `Criteria` sheet (one row per criterion, in the
  pack's order) and a regenerated `Action Plan` sheet (one line per located item, with its Canvas
  link, in §07's order). Every cell is text — nothing to average, and nothing that can become a
  formula — and the suite proves the CSV round-trip cell for cell on hostile course text. Tier and
  coverage are columns, never colours. **The action-plan column carries the located items, not
  remediation steps:** no source for remediation wording exists, and §01 does not allow a machine
  to compose one. Decided 2026-10-29 (roadmap item 35): the reviewer writes the plan.
  *Amended by item 86:* where the pack carries a row checklist (§02), a `Checklist` column after
  Evidence lists each check and its evidence; a pack with none gets no column.
  *Amended by item 91 (decided 2026-12-16):* the Action Plan sheet gains a *How to fix in Canvas*
  column. For a line a check located, it carries that check's how-to from the phrase bank's `fixes`
  section — one to three plain sentences on how to make that kind of fix in Canvas — and a line per
  source it cites (*Source: <url>*). Every other line, and a line from a check the bank holds no
  entry for, says no how-to is written for it; no generic instruction stands in. The entries are
  written by a person from the WCAG technique or Canvas guide page each cites, and approved by the
  operator before they are committed. They are fixed text, the same in every report, and never
  composed at review time, so §01's rule on machine-authored lines is not relaxed: no line a machine
  writes about a course says how to fix it. The reviewer still writes the plan.
- **PDF course report** (`course-report.pdf`, item 99) — short, addressed to the faculty member, in this order: the
  course, the rubric and the course colour (§07, item 96) as a stoplight with only the lit lamp carrying its word,
  the counts it came from, the criteria the reviewer recorded Not Applicable and the rule; **criterion by
  criterion**, in the instrument's order under its category titles, one compact entry each — the criterion's code
  and text, the automated proposal (a Tier C row has none, and says the call is the reviewer's), the reviewer's
  rating, the reviewer's comment (the note recorded with the rating) and the summary the reviewer approved (item 97;
  a criterion with none prints the comment alone); **a summary of revisions**, the suggestions the reviewer accepted
  (item 98) by criterion, in the instrument's priority, then by the reviewer's rating with the largest band first,
  then in the instrument's order; and **strengths**, each criterion the reviewer rated Sufficiently Present with any
  optional enhancement the reviewer accepted. A part with nothing in it says so in one line. No methodology
  preamble, no tier, coverage, near-boundary or effort-hours vocabulary, no quote list and no link but the course's.
  Every word is the reviewer's, the instrument's, the course's name or a phrase-bank entry, and each bank entry it
  prints is named in `register.yaml`'s `course_report` list (those words, *quote*, *passage*, *workbook*, *model* and
  *Sightline* among them), which is read at load; the build refuses an entry the list does not name. The fixed
  words are linted like every report's, and the reviewer's own words are inserted verbatim and masked, as a quote
  is. US Letter at 8.5 pt, the light palette pinned, byte-identical on a rerun and dated when the review was
  opened. The page budget is the operator's (2026-12-17): the synthetic sample's RSI review, every criterion rated
  and commented below Sufficiently Present, an approved summary on each of the 14 criteria with evidence at the
  median length item 97 measured (595 characters) and one accepted suggestion per criterion needing revision at
  item 98's median (224), prints on **four pages**; two accepted per criterion run to five.
- **PDF evidence report** (`evidence-report.pdf`; the one *PDF course report* until item 99) — summary, what the
  course already does (item 92), prioritized action plan, accessibility and interaction sections in full (the
  sections the pack marks `full`; item 78), and the closing narrative. Addressed to the designer; since item 99 its
  title block says *Evidence report* and nothing else in it changed.

  **As built (item 14).** `sightline.report`, exported by `python -m sightline.report export
  COURSE` through the gate and only through it. A course is read back from its run's review file
  (`sightline.report.loader`) and nothing is re-run. Addressed to the designer and forwardable
  unchanged: *what this document is*, counts by category and reading with nothing added up, the
  action plan (one entry per criterion with something located, in §07's order, linking to its
  entry below; by Canvas item since item 90, below), the sections the pack marks `full` in full (3.1.3's ACD and ENIN; amended by item
  78, below), one line for every other criterion with a link to each Canvas
  item something was located in, and the closing narrative. Inside a criterion in full, sentences
  are set in one block per register, so a Tier A count and a Tier C question never share one.
  *Amended by item 73 (decided 2026-12-15):* a criterion in full prints its verified quotes as
  **passage groups**, not one sentence per quote. Two quotes are one group when they match after
  case-folding, collapsing whitespace and punctuation, and replacing each run of digits with one
  placeholder — never on containment or paraphrase. A group shows the verbatim quote at its first
  place in course order, how many places it is in and a link to each, and says how its members
  differ where they do (*the same wording, numbers aside*). The located-evidence block prints one
  count line (distinct passages, places and Canvas items, for that criterion only), at most
  `PDF_PASSAGE_GROUPS = 5` groups (most places first, then course order), then one line naming how
  many further groups the workbook lists; five groups or fewer print without it. The workbook's
  Evidence cell lists every group (the review screen did too until item 97, which shows at most
  five); the Action Plan sheet keeps one line per place. An Evidence cell that would pass Excel's 32,767-character limit keeps
  whole lines under it, then names how many further groups, in how many places, the Action Plan
  sheet lists (item 77); nothing is cut mid-line and nothing is dropped. Grouping is done at render time and nothing is added to the review
  file.
  *Amended by item 78 (decided 2026-12-16):* which sections print in full is the **pack's** to say,
  not a code constant. Each section carries a `full` flag, false by default and refused at load
  unless it is a boolean. The 3.1.3 pack sets it on `ACD` and `ENIN`, so its PDF did not move (the
  sample report is byte-identical); the RSI pack sets it on `4` (*Accessible Course Design*) and `5`
  (*Engagement and Interaction*), so an RSI review's PDF now prints those two sections in full as
  item 73 built it. A pack that sets the flag nowhere — an uploaded one, or one written before the
  key — prints every criterion as one line, and a section a review holds rows for but the pack
  does not declare prints compactly. Grouping is at render time, so a stored RSI review exported
  again prints its sections 4 and 5 in full. (Before item 78, an RSI PDF printed no criterion in
  full: `FULL_SECTIONS = ("ACD", "ENIN")` named 3.1.3's codes and the RSI pack's are `1`–`6`.)
  *Amended by item 90 (decided 2026-12-16):* the PDF's action plan lists **Canvas items**, not
  criteria, so faculty fix a page at a time. Each item a check located an observation on is listed
  with every observation located there — the criterion's code and priority, and the observation's
  sentence, which names the place — a link to the item and, where Canvas has one, a link to its
  edit screen (below). Observations located on the course as a whole form the first group. Items
  follow by the highest priority of any observation on them, then course order; within an item,
  observations follow the instrument's priority, then the criterion's proposed band (§07's
  severity order), then course order. A *fix* is an observation a check located, the thing a band
  is priced from: verified quotes are evidence and Tier C questions are the reviewer's, so neither
  is in the plan — both stay under their criterion and in the workbook. *Course order* is what the
  review file records of it, since it keeps no copy of the course: each check's observations and
  each criterion's quotes in the order they were made, merged into one order (where two disagree,
  the item met first in the file goes first). **The workbook does not change**: its Action Plan
  sheet stays by criterion, in §07's order, because it keeps the rubric's shape and is the review of
  record. Every word is the voice layer's, and the suite reads the PDF back to prove the template adds
  none. HTML through WeasyPrint, US Letter, the light palette pinned, vendored fonts; the same
  review gives the same bytes, dated when the review was opened.
  *Amended by item 92 (decided 2026-12-16):* after the summary, a *what the course already does*
  section lists the criteria **the reviewer rated** Sufficiently Present — the latest rating the
  reviewer recorded (Q2), never the proposal: a row the pass proposed Sufficiently Present and nobody
  rated is not listed, and nor is one the reviewer rated otherwise. In the pack's order, each entry
  carries the criterion's code (leading to its entry below), its text, and at most
  `DOES_PASSAGE_GROUPS = 2` of its verified passage groups (item 73's, in item 73's order) with a
  link to every place; a row with no verified quote says no passage was quoted. Every word is the
  bank's (`report_does_*`) or the course's, quoted; the register lint reads it, and a `praise` list
  in `register.yaml`, scoped to those entries, refuses a praise word at load. Nothing ranks the
  entries or counts them. A review with no such rating prints no section and no heading, so a report
  nobody rated — the committed sample among them — is unchanged. The section is the PDF's only: the
  review screen and the workbook do not carry it.
  *Amended by item 91 (decided 2026-12-16):* after the last Canvas item, the action plan prints
  *How to make these fixes in Canvas*: one entry for each check the plan lists a fix from and the
  phrase bank holds a how-to for (above, under the workbook), once however many fixes the check
  located, in the order the plan first lists one. Each entry carries the check's title and id, the
  criteria the plan lists its fixes under, the how-to and each source as a link. A check with no
  entry prints nothing, and a plan with no such check prints no heading. Each entry is linted in its
  register when the bank loads; the sources are URLs and are printed verbatim.

### Canvas links

Every finding links to the page or item in the Canvas UI, built from the configured base URL.
Item-level, not the editor. The only other links in an output are the public pages the how-to
entries cite (item 91), printed beside the entry that cites them.

*Amended by item 90 (decided 2026-12-16):* the PDF's action plan, which lists Canvas items for
faculty to fix one at a time, also links each item's **edit screen** where Canvas has one of its
own: a page, an assignment, a quiz, a discussion or announcement (`<item path>/edit`, built only by
`sightline.model.edit_path`). The syllabus is edited in place, and files, modules, module items and
outcomes have no edit screen, so those carry the item link alone; so does a file found by search.
The item link stays beside the edit link, and every other link in every output stays item-level.

### The voice contract

Hedging is proportional to determinacy, not applied globally. Constant hedging reads as evasive and
gets tiresome; hedging nothing reads as a machine grading a colleague. Register is a function of
tier, and it is testable.

| Tier | Register | Example |
|---|---|---|
| A | Declarative. States the count and location. No hedge. | "38 images across 12 pages have no alt text. Module 3 accounts for 21 of them." |
| B | Attributed to evidence. Quotes the source, names what was searched. | "The syllabus states a 48-hour response commitment for email. No equivalent commitment appears for discussion replies." |
| C | Poses the question. Presents the distribution, asks for the call. | "Of 17 graded activities, 12 use recall-level verbs and none reach evaluate or create. Whether that suits a 1000-level survey is your call." |
| D | States the limit plainly. | "Device testing can't be checked from course materials." |

Phrasing variety comes from a per-tier phrase bank with rotation, not from letting the model
freestyle — freestyle produces inconsistent register, which is the thing the contract exists to
prevent. The closing narrative is honest and short: what is strong, what needs work, what to do
first, and what Sightline could not determine.

**As built (item 15).** One layer, `sightline.voice`, turns findings into sentences, and every
surface calls it. The phrase bank is committed YAML keyed by tier and by the shape of the fact; the
register lint's word lists sit beside it, and both are enforced when they load. Rotation is a hash
of the criterion's code and the finding's own identity, never a counter, so a subset of rows renders
byte-identically to the same rows in the full run. The narrative is assembled from computed
aggregates through the same bank — the model writes no prose anywhere — in four slots: rows reading
Sufficiently Present with what they examined, banded rows listed by code and never summed, the
start of the action plan (priority crossed with band, a null priority sorting last), and what could
not be determined. Two word choices the table above implies but does not state: "graded" and the
Bloom level "evaluate" are *not* grading vocabulary, because the Tier C example above uses both;
and a clean Tier A row always states what it examined, never "no issues found" (§11).

---

## §09 Interface decisions

Server-rendered HTML with light progressive enhancement. No SPA framework — four screens and a small
deployment footprint is a priority. All colour comes from `docs/tokens.css`.

| Screen | Purpose |
|---|---|
| Settings | Canvas URL and token, Ollama endpoint, model picker, escalation endpoint. Every field has **Test connection**. |
| New run | Paste course URLs or IDs, upload a CSV, pick a rubric. Batch capped at 16. |
| Run progress | Per-course, per-stage. Live log. Failures visible, never silent. |
| Review | Criterion by criterion. Evidence, Canvas links, proposed rating, override, notes. |

### Decisions taken

- **Tier is visible in the review UI** with a consistent visual token, so a designer always knows
  whether they are confirming arithmetic or making a judgment.
- **Tier C criteria open at `No Response`** with evidence shown and no rating pre-selected. There is
  no bulk-accept for them.
- **Overrides are first-class and persisted**, with the original machine proposal retained. That
  record is the calibration data for the effort model.
- **Rubric selection is per run**, defaulting to OSCQR 3.1.3. RSI ships as a selectable alternative.
- **Nothing exports until a human has opened the review.** No unattended report generation. Held as
  a gate rather than a convention since item 17: `sightline.batch.gate.ExportGate` is the only way
  to a path under `reports/`, it refuses for a course whose review nobody opened, and a structural
  test fails the build if any other module names that directory.
  *Amended by item 99 (decided 2026-12-17):* nor until the reviewer has recorded a rating on every
  criterion. The export refuses before it builds anything, naming each unrated criterion (§08).
- **Progress is per course and per stage, and a stage that examined nothing is a failure.** The
  surfaces are the run-progress screen (`/runs/{id}`), `GET /api/runs/{id}` and
  `python -m sightline.batch status`. The run-progress screen and the New run screen are roadmap
  item 36 — split from item 16 by operator decision on 2026-09-25, which made item 16 the review
  screen only.
- **An uploaded rubric runs unmapped.** Rows with no binding fall through to extraction-only, and a
  rubric with no bindings at all loads, runs and produces a usable review. There is no mapping
  screen before first use. Bindings, when wanted, are proposed by a model and confirmed once per
  rubric, never per course. Decided 2026-09-08. Roadmap item 04 built the format and the three
  coverage states; item 22 built the proposals with a command-line review
  (`python -m sightline.rubric propose` / `review` / `accept`); the confirmation screen attaches
  to the New run screen's rubric picker, which item 36 built. Item 19 is superseded.
- **Binding proposals are made, confirmed and reverted on a screen.** The screen runs the
  proposals in the background; accepting applies the bindings to the app's copy of the pack
  (never the shipped file), recorded with who and when, and revertible; a run may start with
  proposals unconfirmed and uses only confirmed bindings, with the picker saying so. A run
  records which bindings it ran with. Decided 2026-10-30; roadmap item 22 part 2.
- **The review screen groups by rubric category, in the instrument's own order.** Severity is a
  sort and a filter within a category, never a second grouping. Decided 2026-09-08; roadmap
  item 16.
- **No comparison view.** Multi-course runs stay strictly one report per course. Decided
  2026-09-08; roadmap item 20.

- **An override records the *Reviewer* setting.** It is set once on the Settings screen, and the
  override form refuses until it is. Decided 2026-10-29; roadmap item 16. In sign-in mode the
  signed-in identity replaces it (item 44).
- **Exports carry the reviewer's rating where one was recorded**, labelled as the reviewer's,
  beside the unchanged machine proposal and its effort figures. A row with no override carries the
  proposal, labelled as proposed. Decided 2026-10-29; roadmap item 16.

**As built (item 16).** `sightline.review`, at `/review/<run-store course id>`: an index of the
categories in the pack's order, with counts by proposed reading and the number of questions with no
rating recorded, and one page per category, sorted and filtered by query parameters. The first
request for any page opens the review (`ExportGate.open_review`). Every row carries its tier chip,
its coverage in the bank's words, its proposal, its sentences in one block per register, its latest
override record, and one form recording one rating for that row; a Tier C row's form arrives with
nothing selected and refuses a submission without a choice. Recorded ratings go through
`record_override`, with the reviewer from `sightline.review.identity.current_reviewer`, the one
lookup. The export control calls `sightline.report.export.export_course`, as the command does.
Exports print a recorded rating in a *Reviewer's rating* field, fact or column that exists only
when one was recorded, so a course nobody overrode exports exactly as before. Two choices the
decisions above leave open, made here: the exports carry the reviewer's rating and not their name
(the record keeps the name); and Tier A, B and D rows open with the proposal selected, so recording
it unchanged records a confirmation.

**As built (item 88).** *The gold set's instrument.* The review index records **the minutes a
course's review took** (`POST /review/<id>/minutes`): a whole number from 1 to
`REVIEW_MINUTES_MAX`, under the reviewer's name, in the run store's append-only `review_minutes`
table, the latest record by id being the figure; refused before the review is opened and without
a reviewer, as a rating is. `python -m sightline.goldset COURSE_ID ...` reads, in place, each
course's review file and its latest recorded ratings and prints **counts and row codes only**:
per course (rows, reviewed, unrated, agree, minutes) and per row, per tier and in total, each
reviewed row's one outcome (agree; one band; more than one band; No Response rated; reviewer No
Response; Not Applicable differs) and the evidence against the notes (rows the pass located
something for; notes; notes tagged `Missed:` or `Over-reached:`; a `Missed:` note where nothing was
located). Courses are `course N` in the order given. A course with no recorded rating is refused,
and `assert_counts_only` refuses a report holding anything but codes, pack ids, positions and
counts. It writes nothing. The checklist is `docs/GOLD-SET.md`. Nothing sums the counts into one
figure (§11).

**As built (item 36).** *New run* is the course screen extended: `POST /courses` resolves what
was pasted or uploaded, and the courses Canvas resolved come back with a Start form — each course
ticked where its content can be read, and a rubric picker over the shipped packs with
`uccs-oscqr-3-1-3` selected. `POST /runs` records the batch with `create_batch_run` (the cap and
its message are the batch runner's) and submits it to the background runner. A run is not started,
and the form says why and names Settings, without a Canvas credential, a model host or a chosen
model. Item 36 also refused a start **while another run was running**; item 46 replaced that refusal
with a queue (below). What counts as running is this process's tasks, or a run the store records as
`running` whose owner is live, which is how a command-line run in another process shows (item 43:
a `running` row whose owner is gone holds nothing up). Bundles stay on the command
line. *Run progress* is `/runs` (the recent runs) and `/runs/{id}`: per course and per stage, what
each stage examined and its statement, never a percentage in the page's words; a running course's step
inside its stage, as counts (item 70, below); a failed stage's summary and remedy; the run's own
failures from its log; the run log itself; for each course with a result a link to its
review; and beside each course nobody has opened, a closed export control with the gate's own
reason. An interrupted run names `python -m sightline.batch resume <id>` and has no resume button.
The live log is the page re-read: an optional script polls `GET /api/runs/{id}` while a run is
going and reloads when it changes. One wording choice: the stored stage name `score` is never
shown — every stage is shown by its title (`Roll up effort and order the action plan`), because
§11 keeps "score" out of the vocabulary.

**As built (item 22, part 2).** *Rubrics* (`sightline.rubric_screens`) is `/rubrics`, a page per
shipped pack at `/rubrics/{pack}`, and a confirmation screen per proposal set at
`/rubrics/{pack}/proposals/{set}`. *Propose bindings* runs part one's `propose()` as a background
task (`sightline.proposing`) with the review model from Settings, through item 09's client at
concurrency 1; its progress is rows to ask, rows asked and rows that could not be asked. It is
refused while a run is executing (item 36's check, with item 43's live owner), Start is refused
while it runs, and each refusal names the other. A finished set is kept under the data root; a
task that stops keeps nothing and says why. The confirmation screen keeps part one's order and
every 2026-09-08 decision: boxes unchecked, *check all* never touches a conflict, conflicts listed
apart with their own boxes, what / why / how per proposal, Tier D *not asked*, a failed row *could
not be asked*. **Accept is offered only after the coverage delta of exactly the checked set has
been shown** — `accept()`'s own delta, computed without writing — and a set that changed since is
shown again, not accepted. Accepting needs the Reviewer setting and records it
(`current_reviewer`), the time, the proposal numbers and the delta. A set made over another state
of the pack is refused with *propose again*; accepting changes the pack, so a set is accepted once,
as a unit, and reverting that acceptance opens it again. `sightline.rubric.accepted` keeps
`rubrics/<pack>/` under the data root: the sets, each accepted state immutably under its sha256
digest (an edited state file is refused), and an append-only history; a revert undoes the latest
standing acceptance. **`resolve_pack` is the one resolver**: the New run screen and
`python -m sightline.batch run` record the digest in force on the run (since item 48, the
starter's own, and the command line's only with `--bindings`) (`runs.bindings_digest`,
an added column), the batch service and the command's bundle path resolve a run by that digest, so
a resumed run keeps its bindings, and the review file names it (`pack.bindings`) for
`sightline.report.loader`. A run or a review file with none reads the shipped pack. An accepted
state made over a shipped pack this build no longer ships is not applied to new runs and the page
says so. The picker shows *bindings proposed, not confirmed* with a link, and which accepted
bindings runs use; it never blocks Start. Two readings taken here: accepting and reverting are
refused without a Reviewer, as an override is; and for a pack imported with a join key (both
shipped packs) the base mapping `accept()` needs is the shipped `rubrics/maps/<pack>.yaml` with
the bindings in force written in.

### Sign-in and multiple users (decided 2026-10-30, roadmap item 40)

Everything above describes the local single-user mode, which stays the default. In sign-in mode:

- **Sign-in happens in front of the app.** A self-hosted identity provider federates the
  institution's SSO; an auth proxy passes a verified identity; the app refuses any request that
  did not come through the proxy. Three containers, one process each. Item 44, item 47.
- **The reviewer is the signed-in subject**, recorded by its stable id with the display name
  beside it. Item 44.
- **Every form post carries a CSRF token**, in both modes. Item 44.
- **Users see their own runs; an admin sees every run** and alone changes instance settings.
  Admin is an identity-provider group. Item 45.
- **Each user's own Canvas token**, encrypted at rest; a run reads and exports as its starter.
  Item 45.
- **A run started while another is active waits in a first-in-first-out queue**, showing its
  position, cancellable by its starter or an admin. Item 46.
- **A run that has started is cancellable too**, by the same people, through a confirm step;
  the courses it reviewed keep their reviews, and it is never resumed. Item 69.
- **Sessions last 8 hours and end when the browser closes**, held by the proxy. Item 47; the
  reference deployment is `docker-compose.signin.yml` and `docs/SIGN-IN.md`.

**As built (item 44).** `sightline.signin` and `sightline.csrf`, two pure ASGI middlewares that run
before any route. With `SIGHTLINE_SIGNIN` on, a request is refused with 401 and a body that names no
header when the shared secret header is missing or wrong (constant-time compare), when the secret
or an identity header arrives twice, or when the subject is missing; `GET /healthz` alone answers
without the proxy, with `{"status": …}` and nothing else. Settings refuses to start sign-in mode
without a secret of at least 32 characters, or with two header names the same. Header names are
configuration (`SIGHTLINE_SIGNIN_*_HEADER`, `SIGHTLINE_SIGNIN_GROUPS_SEPARATOR`); the defaults are
Authentik's outpost headers and a Sightline-named secret header, and the suite runs the same checks
with oauth2-proxy's header set. `current_reviewer` returns a `Reviewer` (display name, subject id)
from the identity, and an override records `reviewer_subject` beside `reviewer` (an added column;
older records and local-mode records have none). The display name falls back to the subject when
the proxy sends none. Groups are read and kept on the identity; nothing decides anything from them
until item 45. The Settings screen's Reviewer section shows the signed-in name instead of the field,
and a post to the Reviewer setting is refused. CSRF, in both modes: the token is an HMAC of a cookie
nonce and the subject under a per-process key, accepted as the `csrf_token` field or an
`X-CSRF-Token` header; a missing or wrong token is refused with 403 and a page that says to reload.
Three readings taken here: the acceptance and revert history of the rubric screens records the
display name only, as before — the subject id is recorded on overrides, which is what this item
names; a restart invalidates rendered forms once (the key is never stored); and the cookie is set
only on a response that rendered a form, so a first page load's parallel stylesheet requests cannot
replace the nonce the page's forms carry.

**As built (item 45).** `sightline.access` is the one lookup: `viewer(request)` answers who is
asking and whether they are an admin. Local mode is `LOCAL`, one implicit user who is the admin, so
every screen reads as before. In sign-in mode a run records `starter_subject` and `starter_name`
(added columns; neither goes into the run's events), and the run list, `/`, `/runs/{id}`,
`GET /api/runs/{id}` and every `/review/{course}` route — pages, a rating posted, the export and
its downloads — answer only the starter or an admin. Anybody else gets 404 with the same words as
an id that names nothing, checked before the review is read, so the second person cannot open the
review and so cannot satisfy the export gate. The run list is filtered in the query, not after it.
Admin is exact membership of `SIGHTLINE_SIGNIN_ADMIN_GROUP` in item 44's groups; with it unset
nobody is an admin. Only an admin posts the Canvas base URL, the export preference, the model host
(save and forget), the model and a model install. Anybody else is refused with 403 and changes
nothing, including a token riding on the same post as a base URL, and Settings shows them each
setting's state and no form. Each person's token is an `app_secrets` row named by a digest of
their subject, encrypted with the existing key. `CredentialStore.canvas_for(subject)` returns the
instance base URL with that person's token and never the instance's or the environment's token.
The batch service reads the subject off the run each time it builds a pipeline. A run is therefore
its starter's on the screen, after a restart resumes it, and under `python -m sightline.batch
resume`. Start, the course lookup and the connection test use the same credential.
Four readings taken here:
- **A starter with no token stops the run** before any Canvas client is built, with a remedy
  naming Settings. The run is left *interrupted*, not *failed*: that is the batch runner's rule for
  every missing credential, because nothing is wrong with the courses.
- **A run with no starter** (every run recorded before this item, and every command-line run)
  reads Canvas with the instance credential, as before, and is visible to an admin only.
- **Somebody else's active run** blocks Start and Propose bindings as before (one model host). It
  is named as another person's run, with no id and no link.
- **Proposing, accepting and reverting rubric bindings is not admin-only.** The decision names the
  model host, the model and the Canvas base URL as instance settings, and the item adds the export
  preference. *Decided 2026-11-02 (operator): bindings are per user*; item 48 below builds it.

**As built (item 48).** Bindings belong to the person who accepts them. `sightline.rubric.accepted`
keeps each signed-in person's proposal sets and history under
`rubrics/<pack>/people/<key>/`, where `key` is a blake2b digest of the subject id (the construction
item 45 names a person's Canvas token by), so no identity-provider id is a path; `owner.json` there
holds the subject and the latest display name, and a directory whose owner file names another
subject is refused as edited. Local mode's one user keeps the record at the pack's own level,
which is where item 22 kept everything, so nothing accepted before this item moved and a local
install reads exactly as before. **States stay shared**: `rubrics/<pack>/states/<hex>.json`,
immutable and resolvable by digest alone, so every recorded `runs.bindings_digest` resolves
whoever's history it came from. `resolve_pack(..., starter=)` reads the starter's bindings in
force; the New run screen's Start passes the signed-in subject, and the picker, `/rubrics`, the
rubric's page, its confirmation screens, accept and revert all read and write the signed-in
person's own record (`BindingStore(paths, subject)`). Another person's set id answers 404 with the
words of an id that names nothing. In sign-in mode the pages say *Your runs* and that each person
keeps their own. **An admin** gets an *Other people's bindings* section on each rubric's page and
`/rubrics/{pack}/people/{key}` (`local` for the local-mode user), read-only: the bindings their
runs use, coverage, the number of kept sets, and the history. Anybody else gets 404 there. There is
no route that acts on another person's record. **Proposing stays one task at a time**, whoever
proposes (items 22 and 46): the registry keys a task by person and pack, its progress is shown on
its proposer's page only, the set is kept in the proposer's record, and somebody else's proposing
refuses a second proposer and a Start as *Another person is proposing bindings for …*, with no link.
**`python -m sightline.batch run` reads the shipped pack** unless `--bindings <digest>` names an
accepted state (`resolve_named`), which is refused when it was made over a pack this build no
longer ships, as the screen refuses applying one. Two readings taken here:
- **The local-mode user's record is shown to an admin in sign-in mode** as *the local-mode user*,
  read-only, beside everybody else's; no signed-in person owns it, as no signed-in person owns a
  run with no starter.
- **An admin's own bindings are their own**, kept like anybody's; being an admin changes what they
  can read, not whose bindings their runs use.

**As built (item 51).** Sign-in admits only members of a users group, or the admin group.
`SIGHTLINE_SIGNIN_USER_GROUP` (`Settings.signin_user_group`; blank is unset, as for the admin
group) is matched exactly against item 44's groups. The check is `SignInConfig.admits`, called once
by `SignInMiddleware` right after `identify` succeeds, so it runs after the proxy-secret checks (a
request that did not come through the proxy is still refused with 401 before membership is looked
at) and before CSRF and every route. In sign-in mode with the setting present, an identity in
neither the users group nor the admin group gets **403** and `signin_refused.html`: the heading
*You are signed in, but you are not in the group that may use Sightline.*, a remedy naming the users
group, and no navigation, link, form, run, course or setting. The admin group alone admits; being
admitted as a user changes nothing about what item 45 lets a person see. The log line is
`signin_not_a_member`, with the method and nothing of the identity. Unset, every proxied identity is
admitted as before, and the lifespan logs one `signin_any_identity_admitted` warning at startup.
Local mode never installs the middleware, so it ignores the setting. The setting is not required in
sign-in mode. Three readings taken here:
- **The two stylesheets are served to a person outside the groups** (`/assets/tokens.css`,
  `/static/app.css`, `GET`/`HEAD` only), so the refusal page reads as a Sightline page. Everything
  else under `/static` is refused like any route.
- **`GET /healthz` answers such a person as it answers a request nobody signed in made**: the status
  alone, without the data root or the run counts.
- **The refusal names the users group, never the admin group.** The person needs to know which
  group to request; item 45 already declined to name the admin group to non-admins.
Refusing somebody deletes nothing: their runs, bindings and token stay in the store, an admin still
sees their runs, and they see them again once they are back in the group.

**As built (item 98): the suggestion queue.** Revision-suggestion jobs (§01's *As built (item 98)*) are drafted by
one task, `SuggestionQueue`, one call at a time and **behind any run, never beside one**: it takes the oldest
`pending` job only when nothing is ahead of the run queue, no run is queued, and bindings are not being proposed;
while its one call is in flight `BackgroundRunner.drafting` says so, and a Start then is queued behind it (the run
queue waits on it too). Between two jobs it looks again, so a run queued meanwhile goes first. A job is
`pending`, `running`, then `drafted`, `refused`, `failed` or `superseded` (a later rating's job exists); a restart
puts a `running` job back to `pending`. The tables are `suggestion_jobs` (the queue, updated in place),
`suggestions` and `suggestion_actions` (append-only). A command-line run in another process does not know this
queue, as it does not know the bindings proposer. A pending job reads *queued* on the review screen; nothing
estimates when it will run.

**As built (item 46).** A Start while a run is active, or while runs are queued, records the run
with status `queued` (`RunStatus.QUEUED`, label *Queued*; neither resumable nor terminal) instead of
refusing it; the other blockers — no credential, no model host, no model, bindings being proposed —
still refuse. `BackgroundRunner` owns the queue: one task that starts the oldest queued run
(`RunStore.queued_runs`, by creation time) when `ahead_of_queue()` is empty — this process's tasks,
the runs a restart has still to resume, and a store-`running` run whose owner is live. It is woken
when one of this process's runs ends and looks again every five seconds for what it cannot be woken
by, a command-line run finishing. It also waits while bindings are proposed (`held_by`), and
proposing is refused while runs are queued, so a queued run is never held up behind a proposer it
was not told about. Taking a run (`take_queued`, queued → pending) and cancelling it
(`cancel_queued`, queued → cancelled) are compare-and-sets on the status, so exactly one lands. A
restart resumes what it was executing first, then carries on with the queue in its order; shutdown
leaves queued runs queued. The Start form shows a notice — not a refusal — naming the run that is
executing (when the person may see it) and how many runs are ahead. A queued run's page and the run
list read *Queued, N ahead*; `GET /api/runs/{id}` carries `queue_ahead`, so the page's script
reloads when the run moves up. *Cancel this run* (`POST /runs/{id}/cancel`) answers the starter or
an admin (`viewer(request).can_see(run)`) and 404 to anybody else, as every other run route does;
item 46 cancelled only a queued run, and item 69 (below) added a run that has started. The run records
who cancelled it (`cancelled_by_subject`, `cancelled_by_name`, added columns; in local mode the
Reviewer setting's name and no subject); its log says *Cancelled while queued* and not who. There
is no priority, no reordering and no estimate of when a run starts. Three readings taken here:
- **The run page names the canceller as its reader is entitled to see it:** *you* to whoever did
  it, the recorded name to an admin, and *an admin* to a starter whose run an admin cancelled.
- **`python -m sightline.batch resume` refuses a queued run** (exit 2): executing it there would
  overtake every run started before it. `python -m sightline.batch run` is unchanged and starts at
  once in its own process; the app's queue then waits behind it.
- **Proposing bindings is refused while runs are queued**, not only while one runs: a queued run
  starts as soon as the host is free, and a proposer started in that moment would hold it up.

**As built (item 69).** *Cancel this run* also answers a `pending` or `running` run, for the same
people and recorded on the same columns. The running run's page links to a confirm page,
`GET /runs/{id}/cancel`, which says what stops and what is kept, in counts and a stage: the course in
progress stops at its stage and gets no review, the courses not reached are not run, and the
courses already reviewed keep their reviews and export controls. `POST /runs/{id}/cancel` cancels a
started run only with the confirm page's `confirm=yes`; without it, it answers the confirm page. A
queued run is still cancelled in one step. `RunStore.cancel_started` is the compare-and-set
(`pending`/`running` → `cancelled`, under the owner record that was read); once it lands,
`set_run_status` does not move the run and `set_course_status` does not move its courses, so a
cancel and the run finishing on its own cannot both land — a run that finished first answers 409,
saying how it ended. `BackgroundRunner.cancel_started` then cancels the run's task with its own
signal (the run in `_cancelling`); the task ends quietly and the queue starts its next run. The
course in progress is `cancelled` at the stage it reached. The log says *Cancelled while running,
during the extract stage of course 2* and not who; the page says *Cancelled by X, while it was
running*, naming the canceller as item 46 does. A restart does not resume a cancelled run, and
`python -m sightline.batch resume` refuses one (exit 2, saying it was cancelled). A run another live
process owns (item 43) is not cancellable from the app: its page names the process (pid and host)
and offers no button, and a post answers 409 naming it. Two readings taken:
- **An interrupted run is not cancellable.** The item names pending and running; an interrupted run
  is not executing anything.
- **A queued run keeps its one-step cancel.** The confirm step exists because a cancelled run cannot
  be resumed, and a queued run has done nothing to lose.

**As built (item 70).** *A running course says where it is inside its stage.* Amended by the
operator's decision of 2026-12-14: **a bar is allowed on a running course's run progress, and
nowhere else** — labelled an estimate and always beside the counts it is drawn from; never on a
review, a report, a finished run in the run list, or anything that describes the course. The rule
it amends ("never a percentage") guards against anything that reads as a score of the course; the
bar is about the work. As built: the stages record their **step** in the run store as they go
(`run_courses.progress`, a JSON column; `sightline.batch.steps`), so a restart keeps it. *Acquire*
records page bodies read of pages to read, then each check while Canvas builds a requested export
and how long it has waited. *Extract* records the routed row and the passage within it (row 4 of
12, passage 31 of 142), the model calls made of the calls expected, and the median of the call
times **this run** has recorded **on this model** (`run_call_times`, append-only, read by
`RunStore.call_times(run_id, model)` and nothing else). Detect, project and score never yield while
they work, so they show as the stage running and then its statement. The page and
`GET /api/runs/{id}` show the step of a course that is running — and, as *Stopped at*, of one that
was interrupted or cancelled — and nothing for a finished course, whose stage table says the rest;
a step recorded by an earlier stage is not shown as where the course is. A running extract step adds
*Estimate: at the median call time so far (19 s, over the 612 call(s) this run has made on
qwen4:…), about 5 h 40 min left in this stage*, or says there is no estimate until this run's first
call on this model comes back; a run resumed on another model starts its estimate again. A call
answered from the answer store (item 80) is counted apart: never among the calls made, never in the
median, but among the work done, so the line reads *1,000 of about 1,704 model call(s) answered:
388 made, 612 reused from identical earlier calls* and the estimate and the bar count both. **The one
bar** is a `<progress>` of calls made over calls expected, drawn only for a running course in
extract on a live run: its label (*Estimated progress of this stage, in model calls*) is its
accessible name, its `aria-valuetext` and fallback content are the counts, it is described by the
counts line printed above it, and it is one colour at every length. Writing a step is advisory: one
that cannot be written is logged and dropped, and never fails a row or a course. A course that
starts again (a resume) clears its step and starts it again; its earlier attempt's call times are
still this run's and stay in the median.

**As built (item 47).** `docker-compose.signin.yml` and `docs/SIGN-IN.md`. Two containers, not
three: the operator's decision attaches the deployment to an Authentik that already exists, so the
file runs the app and an Authentik proxy outpost (`ghcr.io/goauthentik/proxy`, tagged
`AUTHENTIK_TAG` to match the server), and the runbook links to Authentik's own installation
instructions where there is none. The app publishes no port and joins two networks: `proxy`,
`internal`, shared with the outpost alone, and `egress`, its way to the model host and Canvas, on
the pinned `SIGHTLINE_SUBNET`. The outpost publishes on the loopback by default, for a TLS
terminator in front. Secrets come from two environment files, `.env` for the app (with
`SIGHTLINE_SIGNIN_SECRET`, required at config time) and `.env.outpost` for the outpost's URL and
token, so neither container holds the other's credential; the outpost has no `environment:` block,
because one would override its env file. Authentik adds the shared secret through a scope mapping
(`ak_proxy` → `additionalHeaders`), and the session is the User Login stage's *Session duration*
`seconds=0` with the provider's *Token validity* `hours=8`. The second worked example is
oauth2-proxy v7.13.0 in front of Entra ID, through its alpha configuration, the only way it injects
a static header; the subject is the Entra object id (`userIDClaim: oid`), and the admin group is a
group object id. `tests/test_signin_compose.py` checks that the file parses, that the app publishes
no port and shares a network only with the outpost, that the shared one is internal, that the
egress subnet is the local file's, and that no secret-shaped value is a literal; each check is also
fired against a broken copy. Three readings taken here:
- **oauth2-proxy cannot give both halves of the session decision.** `--cookie-expire` is a duration
  (survives a closed browser) or `0` (a session cookie with no age limit). The example takes `8h`
  and says so.
- **Whether Authentik's outpost cookie is itself a session cookie was not determined** without a
  live instance. The runbook gives both settings and a check to run after deploying, and names the
  8-hour token validity as the bound to rely on.
- **oauth2-proxy's documentation shows header values nested under `claimSource:` and
  `secretSource:`; v7.13.0 refuses that** and takes the flat form, which is what the runbook shows.
  Checked by starting that version with no network.

**As built (item 50).** Pilot readiness, in three parts. (1) **The master key from the
environment.** In sign-in mode `Settings` refuses to start unless `SIGHTLINE_SECRET_KEY` holds a
valid Fernet key; the message names the variable, gives the one-line command that generates one,
and says that a different key means every person enters their Canvas token again. Blank is unset,
and a malformed key is refused at startup rather than at the first token saved. Local mode is
unchanged: unset, the key file under `secrets/`. Every settings refusal now hides its input
(`hide_input_in_errors`), because a startup refusal prints outside redaction and pydantic would
otherwise append a truncated repr of the environment to it. `docker-compose.signin.yml` requires the
variable at config time, as it requires the proxy secret. Key rotation is not built. (2) **`python
-m sightline.backup DEST`** writes `DEST/sightline-backup-<UTC stamp>/`, owner-only, built under a
`.partial` name and renamed when complete, through a gate in `sightline.paths` that refuses a
destination inside the data root (symlinks resolved) or a name that exists. The store is copied from
a read-only connection through the backup API and rewritten as one rollback-journal file, so a
snapshot opens on its own; the kept directories are walked without following any symlink, which is
skipped and named in the manifest; `.partial` files and the store's own `-wal`/`-shm` are not state
and are not copied. `MANIFEST.json` lists every file with its size and SHA-256. **`--check
SNAPSHOT`** opens a snapshot read-only and immutable and needs no configuration: it verifies every
file against the manifest, refuses a left-out directory or an unlisted file, runs SQLite's integrity
check, and lists the runs by id, status, course count and creation time, with aggregate counts —
never a course reference, which can carry the Canvas host. The backup prints the same check of
what it wrote. (3) **`docs/PILOT.md`**, the operator's runbook for the first live runs: deploy by
`docs/SIGN-IN.md`, the master key and backups, then the checklist, each step naming what to send
back to the roadmap as aggregates. Two readings taken here:
- **`private/` holds what the pilot keeps**, the workbooks and action plans that come back edited
  (item 25), one directory per run id. The app never reads or writes it; only the backup reads it.
- **The check lists run ids and statuses, not course references or starters.** Its output is meant
  to be shown to whoever helps with a restore; a course reference is a URL on the institution's
  host.

---

## §10 Roadmap

See `docs/ROADMAP.md`. It is canonical for item status; this document is canonical for design.

---

## §11 Risks

### Adoption, not accuracy, is the real risk

The tool can be technically correct and still fail if faculty read it as automated grading. Three
guards, all product decisions rather than engineering ones: the vocabulary throughout is *review*
and *refresh*, never *evaluation* or *score*; there is no aggregate course score anywhere in the
output; and nothing exports until a designer has opened the review.

> **Decided 2026-12-17 (operator; roadmap item 96).** One exception to "no aggregate course score": the
> **course colour** (§07), computed only from the reviewer's recorded ratings and printed with the counts it came
> from. It is the reviewer's figure, not Sightline's; nothing proposed by the review pass enters it.

### Silent under-detection

The dangerous failure is a detector that finds nothing because it broke, reported as a course with
nothing wrong. Every detector reports **what it examined** alongside what it found, and a detector
that examined zero artifacts is an error, not a pass. Enforced in the framework (item 06) and proven
by a guard that is deliberately fired (item 21). Same class of bug as a test suite that collects
nothing and exits green. A detector that *crashes* is reported the same way — by name, as a detector
that could not run, never clean — and the rest of the review still runs; the exception's message
goes to the log and not into the report, because it can quote course content (item 27). An
*extractor* that crashes, over the topic pass (`python -m sightline.extract`) or a routed row (the batch, which since item 67 runs routed rows only), is reported the same way, never as
"no evidence found", and the other extractors and rows still run; a model-host condition still ends
the run (item 56). A stage crash that its own layer does not contain fails that one course, and the
course's failure reason (the run page, the stored status, the `stage_failed` event) names the
exception type and its code location; the message and traceback go to the log only (item 57).

### Quote fabrication

An extractor that invents a plausible quote is the failure that would destroy trust fastest, because
a fabricated quote looks exactly like the evidence the design depends on. Mitigation is mechanical:
every returned quote is string-matched against the source document before acceptance, and a
non-matching quote is discarded and logged, never rendered. Part of item 10's definition of done,
and built there — `sightline.extract.verify`, with the normalizations it allows and the two things
it deliberately does not rescue documented in the module itself.

### Scope creep toward AccessLens

Sightline evaluates against rubric criteria only. It checks that alt text exists, is not a filename,
and is not empty on a meaningful image. It does not judge whether the alt text is *good*, and it
feeds no images to a vision model. That boundary keeps the workload feasible on this host and the
output within what the rubric asks.

### Working data never enters the repository

The repository is **public on Gitea, with no GitHub remote**. Three rules follow.

The **Canvas base URL is treated as a secret** alongside the token, because it identifies the
institution. Docs, tests, fixtures and `.env.example` all use `canvas.example.edu`.

**Course exports never enter the repository.** A Canvas content export carries no student
submissions or grades, but it does carry instructor-authored content, page text naming real people,
and unpublished drafts. Everything downloaded or generated lives under `SIGHTLINE_DATA_DIR`
(default `./data`), which is gitignored in full. What ships instead is `examples/` — a synthetic
sample course carrying deliberate defects, and a sample report generated from it, so a new user sees
the shape of both without a Canvas token.

**The rubric workbooks are committed on purpose.** They sit at `rubrics/source/` and are a blank
review template with no personal data. Publishing them and the packs derived from them is settled;
the packs may later be revised toward stock OSCQR 3.1 and 4.0, and the versioned-pack design in
*Rubric drift* below is what makes that a data change rather than a code change.

### Rubric drift

The reference instrument is maintained by another department and will change. Rubric packs are versioned
data files retaining the source workbook's own identifiers, so a re-import diffs cleanly rather than
silently renumbering criteria.
