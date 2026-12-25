# Sightline — roadmap

Canonical for item status. `docs/SPEC.md` is canonical for design.

Labels: **READY** · **NEEDS DISCUSSION** · **NEEDS MEASUREMENT** · **BLOCKED**.
Nothing unready enters the queue. One item per conversation, one PR per item.

Queue lives at `~/docker/overnight/projects/sightline/` (moved from `~/docker/overnight-sightline/`
on 2026-09-22). Next free item number: **116** (113–115 filed 2026-12-24 by item 109's session; 111 and 112 filed 2026-12-24 by item 107's session; 110 filed 2026-12-24 by item 85's session; 108 and 109 filed 2026-12-23 by item 104's session; 107 filed 2026-12-23 by item 103's session; 105 and 106 filed 2026-12-21 by the operator; 104 filed 2026-12-17 by item 94's session; 94–103 filed 2026-12-17 by the operator, interactive, from the first reviewed RSI course; 79–92 filed 2026-12-16 by the operator; 77–78 filed 2026-12-15 by item 73's session, from its pilot measurement; 73–76 filed 2026-12-15 by the operator, from the pilot's first course reports; 72 filed 2026-12-15 by the operator, from the pilot; 69–71 filed 2026-12-14 by the operator; 67–68 filed 2026-12-14 by the operator; 63–66 filed 2026-12-14 by the operator; 62 filed 2026-12-14 by the operator; 61 filed 2026-12-14 by the operator's decision; 60 filed 2026-11-30 by item 59's measurement; 59 filed 2026-11-30; 54–58 filed 2026-11-27; 53 filed 2026-11-21; 51–52 filed 2026-11-04; 48–50 filed 2026-11-02; 41 was filed by PR #40; 42 and 43 were filed
by item 36's session, PR #43; 44–47 split from item 40 on 2026-10-30).

---

## Status

| # | Item | Tier | Label | Status |
|---|---|---|---|---|
| 01 | Repo skeleton, config, run store, **container** | 0 | READY | **DONE** — PR #1 |
| 02 | Canvas connector and connection test | 0 | READY | **DONE** — PR #2 |
| 03 | Acquisition and normalization | 0 | READY | **DONE** — PR #3 |
| 04 | Rubric pack format + capability tags | 0 | READY | **DONE** — PR #9 |
| 05 | Ship the two rubric packs | 0 | READY | **DONE** — PR #10 |
| 06 | Detector framework + accessibility cluster | 0 | READY | **DONE** — PR #7 |
| 07 | Canvas structure detectors D01–D20 | 1 | READY | **DONE** — PR #11 |
| 08 | Mobile detectors + optional-section flag | 1 | READY | **DONE** — PR #12 |
| 09 | Ollama client, capability filter, model picker | 1 | READY | **DONE** — PR #14 |
| 10 | Extraction layer with verified quotes | 1 | READY | **DONE** — PR #15 |
| 11 | Three-run disagreement router | 1 | READY | **DONE** — PR #17 |
| 12a | Effort model — ship it | 1 | READY | **DONE** — PR #20 |
| 12b | Effort model — fit the costs | 1 | **NEEDS MEASUREMENT** — decided 2026-11-04: on the pilot's runs of the calibration-corpus courses (item 50's checklist), not before; the costs come from the gold set's reviews and minutes (88, 2026-12-16) | — |
| 13 | XLSX writer | 2 | READY | **DONE** — PR #28 |
| 14 | PDF course report | 2 | READY | **DONE** — PR #31 |
| 15 | Narrative generator and voice contract | 2 | READY | **DONE** — PR #27 |
| 16 | Review UI | 2 | READY — Q1 (a) and Q2 (b) decided 2026-10-29 | **DONE** — PR #42. The review screen; the Reviewer setting (Q1); exports carry a recorded rating as the reviewer's (Q2) |
| 17 | Batch runner | 2 | READY | **DONE** — PR #18 |
| 18 | Escalation adapter | 3 | **PARKED** 2026-10-29 — ChatGPT Edu API not available; the Ollama route is measured as item 52 | — |
| 19 | Uploaded-rubric mapping screen | 3 | **SUPERSEDED by 22** | — |
| 20 | Multi-course comparison view | 3 | **DECIDED — not building it** | see 25 |
| 21 | Detector integrity guard | 0 | READY | **DONE** — PR #8 |
| 22 | Model-proposed bindings, human-confirmed | 3 | **DONE** | **DONE** — part 1 PR #32 (proposal engine + command-line review); part 2 PR #49 (the Rubrics screens: propose, confirm, revert; runs record the bindings they used) |
| 23 | Canvas-requested content export | 1 | READY | **DONE** — PR #6 |
| 24 | Agreement and near-boundary transparency | 2 | READY | **DONE** — PR #29 (data, guard, docs) and PR #45 (the statement and the marker in the PDF and on the review screen) |
| 25 | Returned-review ingestion | 3 | **BLOCKED** — needs reviews delivered and returned; the pilot keeps what comes back (item 50, decided 2026-11-04) | — |
| 26 | Wire document bytes from the export to the detectors | 1 | READY | **DONE** — PR #21 |
| 27 | One detector's crash must not take the whole review with it | 1 | READY | **DONE** — PR #22 |
| 28 | A binding says *relevant*; rating reads it as *sufficient* | 1 | READY | **DONE** — PR #23 |
| 29 | `Scan.text` fuses two words at every block seam | 1 | READY | **DONE** — PR #13 |
| 30 | Every HTML detector re-parses every body | 2 | READY | **DONE** — PR #24 |
| 31 | `plain_text()` reads a tag with a regex, and two shapes of course HTML defeat it | 1 | READY | **DONE** — PR #25 |
| 32 | The suite reads the developer's `.env`; the fixture that promises it does not, does not | 1 | READY | **DONE** — PR #16 |
| 33 | A routed row costs one call per passage, and nothing bounds the total | 2 | MEASURED | **DONE** — PR #26. Outcome (d): nothing changes |
| 34 | Acquisition drops every outcome when it records an export note | 1 | READY | **DONE** — PR #33 |
| 35 | The workbook's action plan holds located items; SPEC §08 promises remediation steps | 2 | DECIDED (a) 2026-10-29 | **DONE** — SPEC §08 corrected in this PR |
| 36 | Run-progress and New run screens | 2 | READY — item 16, the review screen it links to, is DONE (PR #42) | **DONE** — PR #43. Start form on `/courses` with a rubric picker; `/runs` and `/runs/{id}` per course and per stage |
| 37 | Host `__pycache__` ships in locally built images, carrying the developer's home path | 1 | READY | **DONE** — PR #34. 177 → 0 files in the dev image, 94 → 0 in runtime |
| 38 | A bound Tier D row is counted in two coverage buckets, and `coverage` exits 1 calling it a bug | 1 | READY | **DONE** — PR #35. Tier first; 42 → 41 of 68, exit 1 → 0 |
| 39 | Every other bare pattern in `.dockerignore` is root-only too | 3 | READY | **DONE** — PR #41. Planted nested files 19 → 0 in the dev image, 15 → 0 in runtime |
| 40 | Sign-in (SSO) and multiple users | 3 | **DECIDED** 2026-10-30 — split into 44–47 | Nothing to build under this number; the decisions are its entry |
| 41 | A cancelled CI `image` job leaves its sample-report `docker run` running on the shared DinD daemon | 0 | READY | **DONE** — PR #55. Named, cleaned up and capped at 512m; merged 2026-11-09 on the indirect cancel evidence (operator) |
| 42 | A run that completed with failures records no finish time | 1 | READY — filed 2026-10-29 by item 36 | **DONE** — PR #44. Every terminal status stamps `finished_at`; `interrupted` stays unset |
| 43 | The app's restart recovery takes over a run another process is executing | 1 | **READY** — (a) an owner record, decided 2026-10-30 | **DONE** — PR #48. Runs record host, pid and a heartbeat; recovery, shutdown and Start read them |
| 44 | Signed-in identity behind a trusted proxy | 3 | READY | **DONE** — PR #50 (sign-in mode behind a proxy secret, the subject on overrides, CSRF on every form post) |
| 45 | Runs per user, an admin role, and per-user Canvas tokens | 3 | READY | **DONE** — PR #51 (a run is its starter's, 404 to anyone else; admin group alone changes instance settings; each person's own Canvas token) |
| 46 | Queue a run behind the active one | 3 | READY | **DONE** — PR #52 (a Start while a run is active is queued FIFO; *Queued, N ahead*; starter or admin cancels, recorded; survives a restart; waits behind a live command-line run) |
| 47 | Reference deployment: identity provider, proxy and app | 3 | READY — 44 DONE (PR #50); Authentik decided 2026-10-30 | **DONE** — PR #53 (`docker-compose.signin.yml`: the app behind an Authentik outpost, no app port, an internal network; `docs/SIGN-IN.md`, with oauth2-proxy + Entra ID as a second example) |
| 48 | Rubric bindings belong to the person who accepts them | 3 | **READY** — decided 2026-11-02 (operator) | **DONE** — PR #56. Sets and history per subject id; states shared by digest; admin reads all, read-only |
| 49 | A pushed version tag builds the image and publishes it to the Gitea registry | 3 | **READY** — 2026-11-10: the operator's `REGISTRY_TOKEN` (`write:package`) pushes from casper (run 3561); the job token is refused (401, 2026-11-05) | **DONE** — PR #63 (`release.yml` on casper; dry run 3567 green; retention keeps all three names, unchanged). **`v0.1.0` published** (run 3575): `0.1.0`, `0.1`, `latest` = `sha256:4e8ca48a50743de232885b127601ec7dd65375964213e1f02290b4e6d6ac25d2`; Gitea release created |
| 50 | Pilot readiness: the master key from the environment, a state backup, and a pilot runbook | 3 | **READY** — decided 2026-11-02 (operator); checklist amended 2026-11-04 | **DONE** — PR #58. Sign-in mode refuses to start without `SIGHTLINE_SECRET_KEY`; `python -m sightline.backup` (online backup API, `--check`); `docs/PILOT.md` |
| 51 | Sign-in admits only members of a users group (or the admin group) | 3 | **READY** — decided 2026-11-04 (operator) | **DONE** — PR #57. `SIGHTLINE_SIGNIN_USER_GROUP`, exact; anybody in neither group gets a 403 page naming it; unset admits all and logs so |
| 52 | Does a larger model on the existing model host settle the disagreement set? | 3 | **NEEDS MEASUREMENT** — on the pilot's corpus runs, as 12b; filed 2026-11-04 | — |
| 53 | A docs-only PR runs a light CI lane; two roadmap items sharing a number fail CI | 0 | **READY** — `~/docker` I295 (operator, 2026-11-21) | **DONE** — PR #65 (the workflow, full lane), PR #66 (the docs-only proof). Required contexts unchanged; `secrets`, the number check and the Markdown-reading tests run in both lanes |
| 54 | The near-boundary legend never says the lowest margin is wider when an override makes it equal or narrower | 3 | **READY** — filed 2026-11-27 by the operator's decision | **DONE** — PR #67. `near_boundary_legend` picks a second bank phrase (`near_boundary_legend_level`) unless `lowest > between_bands`; the default text is unchanged |
| 55 | The register lint reads the pages only sign-in mode renders | 3 | **READY** — filed 2026-11-27 by the operator's decision | **DONE** — PR #68. 13 pages, 347 elements read; no page broke the register, so no wording changed (tests only) |
| 56 | One extractor's crash no longer takes the whole extraction with it | 3 | **READY** — filed 2026-11-27 by the operator's decision | **DONE** — PR #69. Probe beside the 10 shipped extractors: 0 of 11 → 11 of 11; a crashing routed row: 0 of 3 → 3 of 3; the batch keeps the course and its 37 detector results |
| 57 | A stage crash's exception message is stored as the course's failure reason | 3 | **READY** — decided 2026-11-30 (operator): type and location, as item 27 | **DONE** — PR #73. A probe crash in detect, project or score: the sentinel message in the reason and on the run page 3 of 3 → 0 of 3; type and `raised_at` location shown; message and traceback in the `stage_crashed` log, scrubbed |
| 58 | CI's plain pytest step runs with `pytest-xdist -n 4` | 0 | **READY** — filed 2026-11-27 by the operator's decision (`~/docker` I66) | **DONE** — PR #70. The `pytest` step: 8m07s / 5m06s / 9m38s serial → 2m38s, 2m22s and 2m35s with `-n 4` (all casper: the PR's two runs and the first push run on `main`); counts identical |
| 59 | Acquire a course from a Canvas export file alone, with no Canvas API | 3 | MEASURED | **DONE** — PR #74. Outcome (a): 13 of 14 collections carried (no outcomes); 35 of 37 detectors and 10 of 10 extractors match `--bundle` on the sample course read from its own export; build filed as 60 |
| 60 | `--export <file>`: acquire a course from a Canvas export with no API | 3 | **NEEDS DISCUSSION** — one decision: item-level links for objects an export names only by a hashed identifier (filed 2026-11-30 by item 59) | — |
| 61 | The shared model host's model and context window: `qwen4` in the recommended list and the examples, `OLLAMA_NUM_CTX=32768` documented | 3 | **READY** — decided 2026-12-14 (operator; `~/docker` I333 part 3, I335) | **DONE** — PR #75. `qwen4:35b-a3b-q4_K_M` replaces `qwen3:30b` in the recommended list and names the examples; `OLLAMA_NUM_CTX=32768` on a shared host documented (`.env.example`, README, PILOT); code default unchanged |
| 62 | `test_resume_all_works_through_what_a_restart_found_one_at_a_time` waits a fixed 50 ms for two runs and fails under CI load | 0 | **READY** — filed 2026-12-14 (operator) | **DONE** — PR #84. The test waits for both runs to reach a terminal status (30 s ceiling) instead of 50 ms; the same shape in `test_ownership.py` fixed too; under load 43/800 failures before, 0/800 after; runner unchanged |
| 63 | D33: material-type variety per module (`material_type_variety`) | 1 | **READY** — filed 2026-12-14 (operator) | **DONE** — PR #88. A module of one kind is a finding; an empty module or one mixed only by an unrecognised embed is undetermined, never clean; coverage RSI 13 → 14, 3.1.3 41 → 42 deterministic |
| 64 | E11: objectives stated within assessment information | 2 | **READY** — filed 2026-12-14 (operator) | **DONE** — PR #89. Assignment and quiz bodies only; on the sample course E11 and the ASFE 1 / RSI 2 row passes quote the same (0 and 0; 2 and 2 with two planted), at 3 calls against 15 per row |
| 65 | E12: varied engagement options and interaction modes | 2 | **READY** — filed 2026-12-14 (operator) | **DONE** — PR #90. Tier C, counts by interaction mode from word tables; on the sample course it holds all of the ENIN 8 / RSI 16 row pass's quotes and overlaps ENIN 7 / RSI 15 (4 and 6 apart), at 13 calls against 15 per row |
| 66 | Row 14's criterion decomposed into four computed components (RSI 14, ENIN 2 · ENIN 4): measure, then decide B-with-checklist or Tier A | 2 | **NEEDS MEASUREMENT** — decided 2026-12-14 (operator): on the pilot's reviewed courses, not before | — |
| 67 | The batch runs the ten topic extractors over every passage and nothing reads their results | 1 | **READY** — filed 2026-12-14 (operator), from the pilot | **DONE** — PR #79. The extract stage answers routed rows only; `extraction.topics` is always `null`; pilot course 1 spent its first 148 calls (~1 h) on them |
| 68 | Does thinking off on qwen4 keep the quotes and cut the time? | 2 | MEASURED | **DONE** — PR #91. No: the pin stays on, and nothing is built. Thinking off keeps 42 of thinking on's 76 quotes (on vs on: 76 / 76 and 75 / 78), with reasoning in `content` in 0 of 480 calls; completion tokens ÷16, wall time −23 % on the contended host; 27 of 57 routed rows on the sample course |
| 69 | Cancel a run that has started, not only a queued one | 3 | **READY** — filed 2026-12-14 (operator), from the pilot | **DONE** — PR #86. A pending or running run is cancelled through a confirm step (compare-and-set, its own signal; shutdown stays *interrupted*); the model call's connection is closed; reviewed courses keep their reviews; never resumed; a command-line run's page names its process |
| 70 | Show each course's current step and an estimated progress indicator on the run page | 3 | **READY** — decided 2026-12-14 (operator): text and a bar; SPEC §09 and item 36 amended in the same PR, on run progress only | **DONE** — PR #87. Acquire and extract record their step in the store as counts (a restart keeps it); extract adds an estimate from this run's own calls on this model and one labelled bar of calls made, on a running course only; SPEC §09 and item 36 amended |
| 71 | The home page's settings table reads the environment only, so settings saved in the app show as *not configured* | 0 | **READY** — filed 2026-12-14 (operator), from the pilot | **DONE** — PR #81. Each row names its source (environment, saved in Settings, the reader's own token, cannot be read); a *Review model* row; the startup log names the environment's answer and the store's apart |
| 72 | A model call's 300 s limit counts time queued behind other clients of a shared host, so one burst aborts the batch | 0 | **READY** — filed and decided 2026-12-15 (operator, interactive): 15 minutes, overridable by `OLLAMA_TIMEOUT`; release and deploy authorized | **DONE** — see the entry. Default 900 s, `OLLAMA_TIMEOUT` (30–7200), connect stays 15 s; released as `v0.1.3` |
| 73 | Group a criterion's repeated passages, and print a few of them with counts | 1 | **READY** — decided 2026-12-15 (operator), from the pilot: one course's Engagement and Interaction section printed at 145 pages | **DONE** — PR #85. One grouping function for the PDF, the workbook and the review screen; a criterion in full prints a count line, 5 groups and a pointer. The RSI pack prints no criterion in full, so the pilot's PDFs are unchanged (78) |
| 74 | Do embeddings group paraphrased passages correctly, and how fast? | 2 | MEASURED 2026-12-16 — **the outcome waits on the operator's marks** (179 pairs, `runs/74-2026-12-16/sheet.csv`) | Measured — PR #92, not DONE until the marks are scored. Pilot, leader clustering: bge-m3 merges 6.4 % of 7,912 groups at 0.90 and 3.0 % at 0.95; nomic 23.6 % and 7.6 %; containment alone 10.6 %. 15–30 ms a text; seconds per course |
| 75 | A relevance pass: which passage groups answer the criterion directly? | 2 | **NEEDS MEASUREMENT** — filed 2026-12-15 (operator); after 73, on a sample the operator labels; not queued | — |
| 76 | Two thinking-off runs, escalated to thinking on where they disagree (not on a confidence score) | 2 | **CLOSED** 2026-12-16 — by its entry's rule, on 68's result | — Not measured. 68: thinking off loses 45 % of the quotes, and two thinking-off runs returned the same tokens on 240 of 240 calls, so the disagreement trigger would never fire |
| 77 | A criterion whose quotes overflow the workbook's Evidence cell refuses the whole export, PDF included | 0 | **READY** — filed 2026-12-15 by item 73's session; two of the pilot's three review files cannot be exported | **DONE** — PR #93. The Evidence cell keeps whole lines under `CELL_LIMIT`, then names the further groups and places on the Action Plan sheet; a cell under the limit is unchanged |
| 78 | The RSI pack prints no criterion in full: its section codes are not `ACD` or `ENIN` | 1 | **READY** — decided 2026-12-16 (operator): a per-pack *full* flag on sections; RSI sets it on `4` and `5` | **DONE** — PR #96. A `full` flag on a pack's sections, boolean, default false, read by the report; 3.1.3 sets `ACD` and `ENIN` (sample PDF byte-identical), RSI `4` and `5`. The sample course's RSI PDF: 5 → 9 pages |
| 79 | An RSI row read through a 3.1.3 crosswalk is an estimate: say so, or bind RSI on its own text | 2 | **CLOSED** 2026-12-16 — decided (operator): an RSI review uses the RSI wording; already as built | — The RSI map binds from RSI's own text (no crosswalk), and a row pass sends the row's own criterion text |
| 80 | Keep each model call's answer, so a resumed or re-run course pays only for calls it has not made | 1 | **READY** — filed and decided 2026-12-16 (operator) | **DONE** — PR #100. `sightline.llm.answers`: kept under `cache/answers/`, keyed on the request as sent plus the host's digest; kept only once parsed; a reused call says `reused` with no latency or tokens; the router bypasses it |
| 81 | Ask a routed row about identical passage text once, however many places hold it | 1 | **READY** — decided 2026-12-16 (operator): reuse on identical text although the headers differ; after 80 | **DONE** — PR #101. Per routed row, a passage whose text exactly matches one already answered is not sent; the answer is verified and located in each place; the record's `answer_from` names the first place; `B.quotes_shared` says *asked once*. Pilot: 869 of 8,976 calls a pass (79 of 816 passages) |
| 82 | Several short passages for one row in one call: do the quotes hold, and how much time does it save? | 2 | **CLOSED, not built** — measured 2026-12-24 under the entry's own outcome rule (filed 2026-12-16, operator) | **DONE** — PR #128. `measurements/82-short-passages-packed/`. No `k` holds in either run: packs lose 12 to 18 % of the quotes, two one-passage runs at most 11 %. Close, and one row (RSI 17) carries it. At most about 9 % of a pass's time |
| 83 | One broken model call aborts the batch, and its message says nothing answered | 0 | **READY** — filed and decided 2026-12-16 (operator): 3 retries after 30 s, 2 min, 5 min | **DONE** — PR #99. A dropped connection or a 5xx is retried 3× (30 s, 2 min, 5 min; `RETRY_WAITS`), logged and shown as the course's step; a read timeout and a 4xx are not; the abort names refused/dropped, answered with an error, or no answer within the limit; a cancel interrupts a wait; a 5xx that outlasts its retries now ends the run |
| 84 | Ask every routed row about one passage in a row: does the host's prompt cache save time? | 2 | **CLOSED, not built** — measured 2026-12-24 under the entry's own outcome rule (filed 2026-12-16, operator) | **DONE** — PR #129. `measurements/84-passage-major-order/`. The order cuts prompt evaluation 13 to 17 %, which is 1.2 and 1.4 % of a pass; the large course's pass was not faster. Quotes stay within the variation |
| 85 | Does a fixed `seed` make qwen4 with thinking on repeat its answers? | 2 | **CLOSED, not built** — measured 2026-12-24 under the entry's own outcome rule (filed 2026-12-16, operator) | **DONE** — PR #130. `measurements/85-fixed-seed/`. No: at temperature 0 the seed changes nothing (0 of 40 differing questions repaired; a seeded answer is the unseeded one). The host's prompt-cache state is what moves answers |
| 86 | A checklist of observable facts on the RSI rows that end in No Response (2, 3, 12, 13) | 2 | **READY** — decided 2026-12-16 (operator): drafted in a PR, the operator approves; no rating follows from it here | **DONE** — PR #107; the drafted checklists approved as written by the operator 2026-12-17. The `checklist` key, both kinds of check on the review screen and in the workbook, and drafts for RSI 2, 3, 12 and 13 |
| 87 | Per-row search guidance in the pack, measured before it reaches a prompt | 2 | **READY** — decided 2026-12-16 (operator): drafted in a PR, the operator approves; after 89 | **DONE** — PR #108; the drafts, the measurement and the per-row switches approved as written by the operator 2026-12-17. Drafts for the 11 routed RSI rows; on the pilot set (17 passages) two unguided runs were span-identical, and guidance lost no quote only on RSI 1 and 15, so those two are switched on and nine stay off. In the row pass's ask the checklist's questions (item 86) come first and the guidance last |
| 88 | The gold set: the operator's hand review of three pilot RSI courses, and the counts-only comparison | 1 | **READY** — decided 2026-12-16 (operator): three courses; the reviews are the operator's | **DONE** — PR #103. `docs/GOLD-SET.md`; minutes per course on the review index (`review_minutes`); `python -m sightline.goldset` (counts and row codes only, run in place). **Remaining: the operator's three reviews** on the pilot host, on a release that includes this |
| 89 | A frozen prompt test set: synthetic in the repository, pilot in the data volume | 1 | **READY** — decided 2026-12-16 (operator): both | **DONE** — PR #102. `python -m sightline.promptset`: the synthetic set covers 57 routed rows (46 prompts, 49 passages, 88 expected quotes), and CI scores it with a fake model; the pilot set is kept in the data volume by rule `pilot-1` (2 artifacts a course, by identifier and hash); the report is counts only, beside two reference runs' disagreement. First run against the host by item 87 (2026-12-16): the pilot set chosen (17 passages, 8 courses) and a reference recorded for the 11 RSI rows |
| 90 | The PDF's action plan by Canvas item; the workbook keeps the rubric's shape | 2 | **READY** — decided 2026-12-16 (operator) | **DONE** — PR #104. The plan lists Canvas items, each with every observation on it and an edit link where Canvas has one; course-level first. Workbook byte-identical. Sample PDF 24 → 27 pages |
| 91 | A short how-to for each computed check's fix, from WCAG and Canvas documentation | 2 | **READY** — decided 2026-12-16 (operator): drafted in a PR, the operator approves | **DONE** — PR #106; the drafted text approved as written by the operator 2026-12-17. 20 entries in the bank's `fixes`; the PDF prints each once at the end of its plan, the workbook in a *How to fix in Canvas* column |
| 92 | *What the course already does*: reviewer-confirmed Sufficiently Present rows in the PDF | 2 | **READY** — decided 2026-12-16 (operator): in the PDF, after the summary | **DONE** — PR #105. After the summary, each criterion the reviewer rated Sufficiently Present with at most two verified passage groups and their links; no section when there are none; a scoped `praise` list in the register lint. Sample PDF unchanged (it records no ratings) |
| 93 | A sign-in test makes its "wrong" token equal to the right one about one run in 1,024 | 0 | **READY** — filed 2026-12-16 by item 87's session; test-only | **DONE** — PR #133. The wrong token replaces the right one's first character with one chosen to differ, and the test asserts that before it sends it |
| 94 | Stated objectives are read from the prose, the syllabus file included; an empty Outcomes tool no longer prices the objectives rows | 1 | **READY** — filed and decided 2026-12-17 (operator) | **DONE** — PR #111. D48 `objectives_stated` (the id D46 was already reserved in SPEC §05) locates stated objectives in bodies and Word/PDF text; RSI 1, COAL 1 and COAL 2 bind it instead of D11; located at the row's level → Sufficiently Present; none → the row pass decides (reading documents), and `settle` prices D48's searched-and-not-found observation only where it quotes none |
| 95 | The row passes read PDF and Word documents; a keyword filter chooses which files a row reads | 1 | **READY** — decided 2026-12-17 (operator); narrowed the same day to files only, as 100 scopes the rest | **DONE** — PR #112; the drafted terms approved in advance by the operator 2026-12-17 (review waived). Every routed row reads the Word and PDF files whose name or text matches its terms; a file matching none is listed on the row as *not asked: no term matched*. Pilot files (21 passages × 11 RSI rows): 185 quotes kept, 25 lost, all on RSI 2, 13, 15 and 18, which with their 3.1.3 copies ship `filter: false` |
| 96 | A course colour (red, yellow, green) from the reviewer's ratings, in proportion to the rubric | 2 | **READY** — decided 2026-12-17 (operator); overrides SPEC §07/§11's no-aggregate rule for this one figure | **DONE** — PR #116. `rubric.colour.course_colour` from the reviewer's latest ratings only; a stoplight on the review index with its counts and the reviewer's Not Applicable exclusions named; a warning on every row proposed or recorded Not Applicable; a scoped `colour` list in the register lint. Not in the workbook; the report prints it in 99 |
| 97 | A short evidence summary per criterion, drafted at run time, and a condensed review screen | 1 | **READY** — decided 2026-12-17 (operator); overrides SPEC §01's no-model-prose rule for this summary | **DONE** — PR #117. `sightline.summary` and a *summarize* stage after extract: one call per criterion with evidence, the draft checked in code (cited ids, Canvas items named, figures, quoted words, rating words, the register lint) and refused whole on a failure. The screen shows the checked draft labelled as the model's, or the reviewer's saved text; one condensed line per check with its top three items; one expander of at most five examples. The saved text is what the PDF prints. ENIN 7's row on the sample review: 3,569 → 1,376 px at 1400, 5,501 → 2,149 px at 390. On the model host 9 of 10 drafts passed the check, about 66 s a call |
| 98 | Revision suggestions drafted by the model when a rating is saved, approved by the reviewer | 2 | **READY** — decided 2026-12-17 (operator); after 97; overrides SPEC §01 for approved suggestions | **DONE** — PR #118. `sightline.suggest`: a saved rating queues one draft job, made behind any run and never beside one; one to three suggestions naming their Canvas items (at most one optional enhancement for Sufficiently Present), checked in code and refused whole on a failure. Accept, edit or delete on the review screen, per subject; a changed rating makes the drafts stale and queues a fresh one; only accepted text of the current rating's draft is printed in the PDF. On the model host 7 of 8 drafts passed the check, about 70 s a call |
| 99 | A short faculty report and a separate evidence report | 1 | **READY** — decided 2026-12-17 (operator); after 96, 97 and 98 | **DONE** — PR #119. Export writes `course-report.pdf` (colour, one compact entry per criterion, summary of revisions, strengths), `evidence-report.pdf` (the PDF before, retitled only) and the unchanged workbook, refused until every criterion is rated, naming the unrated. A `course_report` list in the register lint. The sample's RSI course report: 4 pages at the 97/98 medians with one accepted suggestion per criterion; two run to 5 |
| 100 | Each routed row reads only the kinds of item and the modules its evidence lives in | 1 | **READY** — decided 2026-12-17 (operator) | **DONE** — PR #113; the drafted scopes approved in advance by the operator 2026-12-17 (review waived). A routed row's `scope` (item kinds, module positions) is validated at load and its pass asks only in-scope passages; every *nothing found* statement names the scope searched. 11 RSI rows and 39 of 46 3.1.3 rows scoped. Sample course 165 → 51 (RSI), 690 → 284 (3.1.3); ENGL 4870's bodies 1,529 → 196 calls |
| 101 | A row that asks whether something is present stops once evidence is verified in five places | 1 | **READY** — decided 2026-12-17 (operator); after 100 | **DONE** — PR #114; the drafted stops approved in advance by the operator 2026-12-17 (review waived). A routed row's `stop_after` (places, or places per module) is validated at load; its pass asks in the likely-first order and stops once quotes are verified in that many items, recording and saying how many passages it did not ask. RSI 1, 3, 12, 14 at 5, RSI 4 at 5 per module, and the 3.1.3 rows of the same text. Stopping rows, a host quoting every passage: sample 22 → 21 calls a pack; pilot RSI 3,148 → 1,016; ENGL 4870's 445 → 64 |
| 102 | Templated pages that differ only in numbers and titles are asked once | 2 | **READY** — decided 2026-12-17 (operator) | **DONE** — PR #115. A routed row's passage reading the same as an answered one after item 73's normalization with its own title removed takes that answer only where every quote verifies there as at the first place; otherwise it is asked on its own. `answer_from` names the first place with `template: true`; `B.quotes_shared_template` says *numbers and titles aside*. Sample course: no templated pages, 0 saved; pilot RSI, a fake host, at most 3,808 → 3,756 calls a pass |
| 103 | Every row's question about one passage, asked in one call: do the quotes hold? | 2 | **CLOSED, not built** — measured 2026-12-23 under the entry's own condition (decided 2026-12-17, operator) | **DONE** — PR #125. `measurements/103-one-call-per-passage/`. Pilot set, both combined runs: 19 and 20 of 30 rows lose more quotes than the reference runs disagree (a repeat per-row run: 5). 237 calls → 21, about 40 % less time |
| 104 | GSOV 9 still binds `outcomes_defined`, so an empty Outcomes tool still prices it | 1 | **READY** — decided 2026-12-23 (operator, interactive): `objectives_stated` in place of `outcomes_defined`, and item 94's Sufficiently Present exception extends to the row | **DONE** — PR #126. GSOV 9 binds `syllabus_presence` and `objectives_stated`; objectives located in the syllabus read Sufficiently Present where D01 recorded nothing; no row binds D11 now. No other row of either pack moves on the sample course |
| 105 | Item 97's summary drafts are refused three in four on real courses: the model writes source ids, and the check misreads punctuation | 1 | **READY** — decided 2026-12-21 (operator, interactive): fix the ids in the prompt; diagnosed on two pilot courses | **DONE** — PR #123. The digest names every place by its title, ids apart under a `sources` label; the id rule beside the JSON example and again after the evidence. The check: figures end at their digits, a number in a name the evidence holds verbatim is not a figure, a quote matches without one closing punctuation mark or up to the cut mark; the RSI code `1` no longer masks the 1 of `186` (the `86` refusal). Re-check (no model) and re-draft harnesses committed; both on the batch and the host are the operator's |
| 106 | A PDF whose text Sightline cannot extract is reported only when D30's probe also finds no text layer | 2 | **READY** — decided 2026-12-23 (operator): ask the reviewer, a Tier C question naming the file and the reason, never priced; measured first | **DONE** — PR #127. Measured on the batch's 11 courses: 37 acquired PDFs gave no text, D30 reported 19 and said nothing of 18; it now asks about those 18 |
| 107 | The frozen sets' reference runs do not always agree, and item 87 judged its drafts against a noise floor of zero | 2 | **READY** — decided 2026-12-24 (operator, interactive): (a) yes, a third reference run reported as a control; (b) not now, item 87's nine drafts stay off until the gold set (88) says whether the quotes they drop are wanted | **DONE** — PR #131. `promptset reference` records three runs; `run` judges the third as it judges the candidate and names both lists of rows, with how many of the control's calls the host resumed from another state. On a quiet host that is none, so the control shows nothing there (111). The pilot reference has to be recorded again |
| 108 | Settling a row twice repeats its *row pass quoted* note, and a run settles twice | 2 | **READY** — filed 2026-12-23 by item 104's session | — |
| 109 | A course whose syllabus is a Word or PDF file is priced for having no syllabus on GSOV 7–10 | 1 | **READY** — decided 2026-12-24 (operator, interactive): a file named as the syllabus satisfies D01, with a note | **DONE** — PR #132. Where the Syllabus screen is empty, a document named as the syllabus satisfies D01; each of GSOV 7–10 says the screen is empty and names the file, and none is charged. A course with neither reads as it did |
| 110 | The three-run router's runs send one request three times at temperature 0, so they mostly cannot differ | 2 | **NEEDS DECISION** — filed 2026-12-24 by item 85's session | — |
| 111 | Reference runs made back to back on a quiet host cannot differ, so the control shows nothing | 2 | **NEEDS DECISION** — filed 2026-12-24 by item 107's session | — |
| 112 | `promptset reference` finds a mismatched recorded reference only after making every call | 3 | **READY** — filed 2026-12-24 by item 107's session | — |
| 113 | A page named as the syllabus, or a pointer to the file on the Syllabus screen, is still priced on GSOV 7–10 | 1 | **NEEDS DECISION** — filed 2026-12-24 by item 109's session | — |
| 114 | D01 records *no syllabus* when acquisition could not read the Syllabus screen and the course has a page | 1 | **READY** — filed 2026-12-24 by item 109's session | — |
| 115 | D48 does not read a file named with underscores (`SYN_1010_Syllabus.docx`) as the syllabus | 1 | **READY** — filed 2026-12-24 by item 109's session | — |

---

## Queued order

**Batch 1 — foundation. DONE, reviewed, and merged.**

```
01-sightline-item01-skeleton.md            # DONE — PR #1
02-sightline-item02-canvas-connector.md    # DONE — PR #2
03-sightline-item03-acquisition.md         # DONE — PR #3
```

These three establish every convention the rest inherit — config, data-root containment, the
container, the document model, CI. They were reviewed by a human before batch 2 ran, because eight
unsupervised sessions building on a bad session 1 compounds. **The review passed on 2026-09-08:**
data-root containment holds (39 tests, behavioural *and* AST-structural), the secrets CI job was
fired deliberately on a drill branch and was the only job that went red, and every documented
command runs verbatim (490 tests, clean lint and format, container healthy).

**Batch 2 — in `queue/`, released 2026-09-08.**

```
03a-sightline-item23-content-export-request.md  # DONE — PR #6
04-sightline-item06-detector-framework.md       # DONE — PR #7
05-sightline-item21-detector-integrity-guard.md  # DONE — PR #8
05a-sightline-item04-rubric-pack-format.md       # DONE — PR #9. Item 08's stop is cleared.
05b-sightline-item05-rubric-packs.md             # DONE — PR #10. 68 + 18 rows, no new reader.
06-sightline-item07-canvas-structure-detectors.md   # DONE — PR #11
07a-sightline-item29-scan-text-block-seam.md     # DONE — PR #13. Nothing in the suite moved.
07-sightline-item08-mobile-detectors.md          # DONE — PR #12. The pack flag was already there.
08-sightline-item09-ollama-client.md              # DONE — PR #14. Three host behaviours measured.
09-sightline-item10-extraction-layer.md          # DONE — PR #15. 10 extractors, quotes verified.
09a-sightline-item32-dotenv-leaks-into-tests.md  # DONE — PR #16. Two holes, not one.
10-sightline-item11-disagreement-router.md      # DONE — PR #17. Union, not intersection.
11-sightline-item17-batch-runner.md              # DONE — PR #18. The gate landed with it.
11a-sightline-item12a-effort-model.md            # DONE — PR #20. Keyed on the detector, not severity.
```

Item 21 runs immediately after 06 by design: 06 builds the under-detection invariant into the
detector interface, and 21 proves it holds by firing it deliberately. A guard that has never failed
is indistinguishable from a guard that cannot fail.

Item 08's mobile detectors were independent of item 04, but its **optional-section pack flag was
not** — its prompt told the session to stop rather than invent a pack format. Item 04 was queued at
**05a**, which sorts after the detector framework that defines the typed finding shape it projects,
and before the structure and mobile detectors. **The ordering worked and the stop never fired**:
item 04 shipped `sections[].optional` / `sections[].enabled` and the loader that refuses to switch
off a section which has not declared itself optional, item 05 shipped the reference pack with its
mobile block flagged optional and switched on, and item 08 wrote no pack-format code at all —
it exercised the flag through the projection and showed the block appearing and being reported as
omitted. Item 04 also adds a test asserting every registered detector declares a capability tag,
which is what forced items 07 and 08 to comply without their prompts needing to know about tags.

**Batch 3 — output and UI. Composed in `staged/`, decided 2026-09-08.**

```
12-sightline-item15-voice-contract.md    # DONE — PR #27. sightline.voice; the lint is proven to fire
13-sightline-item13-xlsx-writer.md       # DONE — PR #28. sightline.workbook; CSV-clean, all text
14-sightline-item14-pdf-report.md       # SUPERSEDED 2026-09-29 — re-specified, PR #30; ran as 99i-, DONE — PR #31
15-sightline-item16-review-ui.md        # SUPERSEDED 2026-09-29 — re-specified, PR #30; ran as 99q-, DONE — PR #42
16-sightline-item24-agreement-and-uncertainty.md   # PART 1 DONE — PR #29; the rest re-runs after 14 + 16
```

Item 15 leads the batch because the workbook, the PDF and the review screen all render sentences,
and a voice contract written after two of them have shipped is a rewrite rather than a contract.
The XLSX writer sits at `13-`, between the voice contract it depends on and the PDF that defers to
it. Item 16 consumes the voice layer and satisfies the export gate — **which item 17 built rather
than item 14**, because the batch runner is the thing that could have exported unattended, so
items 13 and 14 now write *through* `sightline.batch.gate` instead of inventing it. **Item 24 is
last on purpose**: it annotates the PDF and the review screen that items 14 and 16 build, and it
surfaces the near-boundary marker item 12a computes but deliberately leaves without a UI.

**Item 12a closes batch 2 rather than opening batch 3**, because every artifact in batch 3 renders
a band: the workbook, the PDF and the review screen all read the effort model, and shipping any of
them against a model that does not exist yet would mean three sessions each inventing one.

**Wave 2 — re-specified 2026-09-29 (PR #30).** The `14-` and `15-` prompts above were written on
2026-09-08 and went stale as items 17, 12a, 13 and 15 landed; they are retired, and the queue
carries `99i-` (item 14) and `99j-` (item 16) instead, each gated on its entry under *Notes
carried forward* reading READY. Item 16 does not yet (two questions); item 36 waits on it.

**Wave 3 — released 2026-10-29 (operator).** In order: `99p-` item 39 (the latent bug first),
`99q-` item 16 (re-issued from `99j-` with Q1 and Q2 decided), `99r-` item 36, `99s-` item 24's
re-run (from `99l-`). Each
later HEAD gates on its predecessors being DONE on `main` and stops otherwise. Item 22 part 2 is
not queued: 36 is DONE (PR #43), so part 2 is ready for its own specification pass, which comes
before any queue entry. `99ra-` (item 42, filed by item 36's session) sorted before `99s-` because
it is silent wrongness: a finished run with no finish time. It ran DONE — PR #44. `99s-` (item 24's
re-run) ran DONE — PR #45.

**Wave 4 — composed 2026-10-30, not released.** In order: `99u-` item 43 (the bug first),
`99v-` item 22 part 2, `99w-` item 44, `99x-` item 45, `99y-` item 46. Each gates on its
predecessors being DONE on `main`, then `99z-` item 47 (decided the same day: Authentik). `99u-`
(item 43) ran DONE — PR #48. `99v-` (item 22 part 2) ran DONE — PR #49. `99w-` (item 44) ran
DONE — PR #50. `99x-` (item 45) ran DONE — PR #51. `99y-` (item 46) ran DONE — PR #52. `99z-`
(item 47) ran DONE — PR #53.

**Wave 5 — composed 2026-11-02, re-ordered 2026-11-04, released.** In order: `99za-` item 41
(the bug first), `99zb-` item 48, `99zc-` item 51, `99zd-` item 50 (its runbook describes 48 and 51
as built, so it gates on both), `99ze-` item 49's measurement. Each gates on its own status row on
`main`, so none can run before this PR merges. 12b and 52 have no prompt yet: both wait on the
pilot's corpus runs. `99zb-` (item 48) ran DONE — PR #56. `99zc-` (item 51) ran DONE — PR #57.
`99zd-` (item 50) ran DONE — PR #58. `99za-` (item 41) was held for a cancel no session can issue and merged 2026-11-09 — PR #55. `99ze-` (item 49's measurement) ran — PR #60: the job token is
refused, so item 49 is NEEDS DECISION.

**Wave 6 — composed and released 2026-12-15 (operator, interactive).** In order: `99zm-` item 62 (the bug first), `99zn-` item 73 (the unreadable report), `99zo-` item 69, `99zp-` item 70, `99zq-` item 63, `99zr-` item 64, `99zs-` item 65, `99zt-` item 68's measurement, `99zu-` item 74's measurement (gated on 73 DONE). Each gates on its own status row on `main`. 75 waits on the operator's labels and 76 on 68, so neither has a prompt yet. 66 still waits on the pilot's reviewed courses.

---

## Not queued, and why

**30 is DONE (PR #24)** — measured first, as its prompt required, and the measurement said build
it. See *Notes carried forward*.

**05 and 13 are now queued** — see *Queued order* above. Both were held as "blocked by 04 in code
only", which was never a reason to leave them uncomposed: the queue's own ordering satisfies a
code dependency. `05b-` follows the format it consumes; `13-` follows the voice contract it renders
through.

**12 · MEASURED 2026-09-08, AND SPLIT.** The item asked for per-defect costs and band thresholds
"calibrated against reviews already completed by hand". Reading the source workbooks answered half
of it and disproved the premise of the other half.

**The bands were never a guess and need no calibration.** They are printed on the instrument as
column headers — `Instructional Designer` row 3 carries the rating names and row 4 the ranges
directly beneath them: `T4` "1/2 hour or less", `U4` "1/2-2 hours", `V4` "2+ hours", under Minor,
Moderate and Major. Sufficiently Present has no band at all, because it is "no qualifying defects
found" rather than zero hours. The RSI instrument prints the same three ranges on its rows 6–7, a
second independent corroboration, and `timeToFix`'s point estimates fall inside them exactly. §07's
table is the instrument's own published scale.

**The spec is wrong about `timeToFix` and the correction is in the log below.** It is
`CONFIG!$H$15:$K$19` and it holds RATING → HOURS, the inverse of what Sightline computes. Nothing
in either workbook prices a defect.

- **12a — ship the effort model · READY, queued `11a-`.** Bands from the instrument, per-defect
  costs as an explicit, labelled, trivially-overridable placeholder exactly as §07 anticipates,
  one global sum-then-band roll-up rule, and the override capture that makes 12b possible. It also
  computes a **near-boundary marker** — with a wider margin at the Sufficiently Present / Minor
  boundary, because that is where humans actually disagree — and deliberately ships no UI for it.
  Item 24 surfaces it.
- **12b — fit the costs · NEEDS MEASUREMENT, on the pilot (decided 2026-11-04).** It was held
  BLOCKED on items 06/07/08; those have all landed, so that reason is spent. What remains is that
  the corpus courses must be acquired again, which is a live Canvas call no session makes: the
  operator runs them on the pilot as a step of item 50's checklist. A later session then fits the
  table from those runs' recorded detector results against the corpus's human ratings, reading
  them on the pilot host and committing only the fitted table, the harness and aggregates — never
  a course, a passage, a person or the institution. Its prompt is written when the runs exist.
  The original reasoning follows. A calibration corpus of real completed
  reviews exists outside the repository. It records outcomes, not inputs: no file states how many
  defects a rating was based on, and none records time actually spent. So the costs cannot be read
  off it. What it supplies is a *target* — fit the table so computed bands reproduce the human
  ratings on the same courses — which needs the detectors to exist and those courses to still be
  acquirable. It is not blocked on months of usage, and it is not a measurement question.

**14 / 15 / 16 — output and UI · READY, decided 2026-09-08 as one cluster.** They were decided
together because they are three answers to one question — how much evidence to show, and in what
register — and deciding them apart reliably produces three inconsistent answers.

**15 — DONE, PR #27.** Built as `sightline.voice`: `phrases.yaml` (the bank, by tier and fact
shape) and `register.yaml` (the lint's word lists), both enforced at load; one renderer every
surface calls; the four-slot narrative from computed aggregates. Items 13, 14 and 16 call
`sightline.voice.render_review` and must not write a sentence of their own. Two things they
inherit: each row's `notes` and each detector's `observed` string are still English written outside
this layer (by the projection and the detectors). The renderer never prints `notes`: it states
the facts behind a rating through the bank, with two known omissions — a pack's own per-row `note`
(four rows of the reference pack, each restating what the row's sentence already says) and the
"priced at the table's default" note for a detector with no cost entry (none today; possible under
a `SIGHTLINE_EFFORT_COSTS` override). It inserts `observed` as a *measured value* — a verbatim
span the lint masks, like a quote — so a surface should give it that treatment rather than style it
as Sightline's prose. Rotation is keyed on the criterion code and the finding's identity; the
Tier C question an extractor drafts (`ExtractorResult.question`) is likewise not rendered — the
bank's `C.question` shapes state the same distribution.

**15 — the narrative is assembled from computed facts; the model does not write prose.** No shipped
artifact contains a sentence a language model composed freely. §01 requires every machine-authored
line to be a computed count, a verbatim quote with a location, or an explicit statement that no
evidence was found, and a written paragraph is none of those — while the closing narrative is the
most quotable part of the report, the part that gets pasted into an email. §08 had already settled
phrase-bank rotation for everything else, so exempting the narrative would have given the document
two voices. This does **not** mean dropping quotes: extraction returns verbatim, string-matched
passages, which are model-*located*, never model-*written*. The item's real deliverable is the
**register lint** — hedge tokens rejected in Tier A, verdict tokens rejected in Tier C, grading
vocabulary and aggregate-score phrasing rejected everywhere — and it must be **proven to fire** on
planted bad phrases, the discipline item 21 applies to the detector guard.

**14 — the PDF is addressed to the designer and written so it can be forwarded to faculty
unchanged.** One document, one register; no separate faculty edition. That constraint is what
actually enforces the no-grading vocabulary in §11 — a document written for an internal audience
drifts toward evaluative shorthand, and then somebody forwards it anyway. Structure is
**action-plan led with evidence tiered**: summary, prioritized action plan, ACD and ENIN in full
with quotes, then one compact line per remaining criterion, then the narrative. The workbook stays
the exhaustive artifact and the PDF says so. §02's presentation constraint is explicit for the PDF:
Tier A and Tier C never share a visual channel. The first page carries a short *what this document
is* block — a review pass, ratings denominated in remediation effort rather than quality, Tier C
items are questions, no aggregate score anywhere — the cheapest guard available against the
adoption risk. **The build contract is item 14's entry under *Notes carried forward*** (re-specified
2026-09-29).

**16 — the review screen groups by rubric category, in the instrument's own order, with severity
as a sort and filter within it.** The screen's job is confirming a rubric and its output is
category-ordered, so the designer walks the instrument they already know; triage already has a home
in the action plan. Grouping by band and grouping by tier were both considered and rejected — the
tier option is the tempting one, since §02 does demand Tier A and Tier C be visually separate, but
that is satisfied by distinct treatment *within* a category rather than by tearing the rubric apart.
**The build contract is item 16's entry under *Notes carried forward*** (re-specified 2026-09-29;
review screen only, per operator decision D2 — the run-progress and New run screens are item 36).

**One thread runs through all three, and it is the same failure §11 names.** Item 04 kept
`NOT_YET_IMPLEMENTED`, `NO_DETERMINISTIC_COVERAGE` and `SUFFICIENTLY_PRESENT` apart in the data
model. Each of these three items is a fresh chance to collapse them at the last moment before a
human reads the result — in a sentence, in a table cell, in a table row. All three prompts carry
that trap explicitly and all three acceptance lists test for it.

**18 — escalation adapter · PARKED 2026-10-29 (operator).** ChatGPT Edu API access is not
available. The app functions fully without it. *Noted, not decided:* the adapter is
OpenAI-compatible and Ollama serves that API, so a larger model on the existing model host could be
the escalation endpoint. Whether one that fits beside the extraction model resolves the
disagreement set better than the three runs is a measurement question against the calibration
corpus, to be filed as its own item if it is wanted. *Filed 2026-11-04 (operator) as item 52;* 18
stays parked until 52 reports.

**19 · SUPERSEDED by 22.** Its premise — that an uploaded rubric needs a mapping screen before it
is usable — is dead. Under item 04 an unbound rubric runs immediately, extraction-only. What remains
worth building is item 22.

**22 — model-proposed bindings, human-confirmed · DONE: part 1 (PR #32) the proposal engine and a
command-line review; part 2 (PR #49) the confirmation screen** (split by operator decision
2026-09-25, recorded with the measurement under *Notes carried forward*). Give the model
the detector catalogue and the uploaded criterion text; it proposes tag bindings a human confirms
**once per rubric, never per course**. An accelerator, not a prerequisite.

**No confidence signal on a proposal — decided 2026-09-08, do not reintroduce.** Proposals are
shown as proposals and every one is freely changeable. A confidence number would have become a
de facto bulk-accept threshold, and §01 holds that verbalized self-confidence is worse than
useless. Without a confidence ranking there is nothing to rubber-stamp selectively: the proposal
set is accepted as a legible unit or edited.

**Bulk acceptance IS provided: checkboxes, check-all, accept-checked.** §09's no-bulk-accept rule
covers **Tier C ratings** and does not transfer here — the stakes differ by an order of magnitude.
A wrong rating is a claim about someone's work; a wrong binding only means a row gets evidence-only
treatment instead of deterministic, once per pack, visible in the coverage report and reversible.
Fifty individual confirmations buys no safety and is bad UX. **What matters is that nothing happens
by inertia**: boxes default to UNCHECKED so acceptance is an affirmative act, not that the act be
tedious. **The assurance belongs in the artifact, not the click** — after accepting, show the
coverage delta ("18 rows moved from evidence-only to deterministic, 25 remain evidence-only"),
which is a checkable artifact that is still true when someone revisits the pack later.

**The screen owes the user three things, and this is the acceptance bar:** *what* they are
selecting (the criterion text beside the tag and the plain-language description of what that
detector finds), *why* it was proposed, and *how it changes the review* — binding a row moves it
from evidence-only Tier B to deterministic Tier A arithmetic, and unbinding moves it back. Showing
the consequence of a control rather than just its label is the established pattern in this
codebase's sibling projects. Confirmation lives on the rubric import/selection path, shown once
per pack, never in the per-run flow.

**20 — multi-course comparison view · DECIDED 2026-09-08. NOT BEING BUILT.** The question was
whether a batch produces anything beyond *n* independent reports. Asked plainly — what would a
designer *do* with the comparison — it has no answer: a cross-course view offers no verification
and builds no knowledge the individual reports do not already carry, and a feature with no use is
not made useful by being cheap to add. Ranking courses against each other is also the closest this
product can get to the aggregate quality score §11 forbids, which is a second reason to decline it.

The condition under which it comes back is specific and worth recording: **if the app can learn
something from comparing courses.** That is a calibration argument, not a UI one, and it is item
12b's territory rather than a screen's. Do not re-open this as a view.

**The real missing signal is what happens to a review AFTER it is handed over** — which is item 25.

**24 — agreement and near-boundary transparency · READY; PART 1 DONE (PR #29), the PDF and review-screen
rendering follows items 14 and 16 — see *Notes carried forward*.** Ship, in the product,
the measured fact that qualified human reviewers rating the same course independently agree between
72% and 91% of the time, that every disagreement observed was exactly one band, and that 29 of 34
were Sufficiently Present versus Minor Revision. Stated with its sample size and its limits, in the
PDF's *what this document is* block, on the review screen, and in the docs — not in the workbook,
which has no honest place for prose.

**The framing is the whole item.** These numbers describe **humans agreeing with each other**, and
therefore the difficulty of the task. They say nothing about how often Sightline is right, and any
sentence implying otherwise is a fabrication rather than a wording problem. §01 holds that
verbalized self-confidence is worse than useless; a measured statement about the task is the
opposite of that, and it is the most disarming true thing the product can say. The item's guard is
a test that plants the forbidden constructions — "Sightline agrees with reviewers 91% of the time",
"accuracy", "confidence", "reliability score" — and proves the check fires on them.

Its second half gives item 12a's near-boundary marker a home in the PDF and the review screen. It
is a computed distance from a threshold, never a percentage, a star, a colour ramp or the word
"unsure".

**25 — returned-review ingestion · NEW, BLOCKED on reviews being delivered and coming back.**
*Decided 2026-11-04 (operator): stays blocked, and the pilot starts the collection.* Item 50's
checklist gains a step: keep each workbook and action plan that comes back edited, beside the run
it came from, outside the repository. 25 is specified once a few exist, against real edits.
Item 16 captures the overrides a designer makes *inside* Sightline, and §09 already calls that
record the calibration data. It is not the whole signal. **What a human changes after the report
leaves the app** — the edits made to a workbook or an action plan on its way to faculty — is the
correction Sightline never sees, and it is a better calibration target than an in-app override
because it reflects what the reviewer was willing to put their name to.

Blocked on nothing technical: it needs real reviews to have been produced and returned. When that
starts, the returned files land outside the repository under `private/` and this item builds the
diff — original machine proposal against the delivered artifact against what came back — with the
same discipline the calibration corpus already carries: **aggregate figures only ever leave that
directory**, and no course, person or institution is ever named in anything committed. It feeds
12b and it does not block anything queued.

**23 — Canvas-requested content export · DONE 2026-09-17, PR #6.** Decided 2026-09-08; the
decisions below stood and were built as written. Item 03 raised this and deliberately declined to
settle it, which was right: it is a product call, not an item's.

Three things the build found that the decision did not anticipate, all recorded here because they
are the kind of thing the next item inherits:

*The export listing had to leave the cache signature.* Sightline's own export appears in the
course's ``content_exports`` listing, that listing feeds the cache signature, and a signature that
moves because Sightline ran is a cache that can never hit — which would mean a **new export in the
course on every single run, for ever**. The fresh path therefore does not list the course's exports
at all, which it can afford because it never reads one it did not ask for. With the request off the
listing is read exactly as item 03 read it, and a test asserts both halves.

*Redaction could not reach the host that serves the bytes.* Canvas hands out a download link on its
own host and redirects it to a storage back end that differs per deployment, which nothing
configures and therefore nothing registers as a secret — and `httpx` logs every request URL by
name. Registration cannot fix that, so `sightline.redaction` now scrubs the **origin of any
absolute URL** as a pattern, keeping the path. The download `verifier` is scrubbed as a
query-string credential alongside it.

*The Canvas permission behind "Export Course Content" is not named anywhere in this repository,*
deliberately. The remedy for a refused export points at the button a person can see in Canvas
rather than asserting a permission constant that could not be verified without an instance to check
it against. Worth confirming against a real Canvas and then naming.

**Sightline requests the export.** It `POST`s to `/api/v1/courses/:id/content_exports`, polls until
the export finishes, and downloads it. That is the normal acquisition path, not an optional extra —
without it the detectors that need a document's own bytes (D02, D30, D36) are dead on arrival for
any course whose teacher has not exported it by hand, and asking a designer to do that for every
course they review is the kind of friction that decides whether a tool gets used.

**Framing worth stating precisely, because the repo currently states something stronger.** This is
not a change to course *content*. Nothing a learner or an instructor sees is altered; an export
artifact appears in the course's export list. The README's "nothing in Sightline writes to Canvas"
becomes "Sightline does not modify course content; it asks Canvas to package a copy of the course
it is reviewing" — a narrower claim, and one that stays true.

**A setting turns it off, and off is a supported configuration**, falling back to item 03's
behaviour: read an export the course already has, and report the steps when there is none. An
institution with a no-writes policy keeps a working tool.

**The scope list stays ONE tuple.** `test_the_scopes_are_all_read_only` inverts rather than
disappearing: it asserts there is **exactly one** non-`GET` scope and that it is the content-export
`POST`. A blanket ban that gets deleted teaches nothing; a count that must stay at one keeps the
next write honest.

**Always request a fresh export; never reuse an existing one.** Item 03 established that Canvas
does not bump a course's `updated_at` when a page inside it is edited, so there is no cheap way to
tell whether an existing export is stale — and a review of yesterday's course reported as today's
is exactly the silent wrongness this project is built to avoid.

**Built on the existing `httpx` client, not `canvasapi`.** Item 02's client carries knowledge the
package does not: `401` discriminated by `WWW-Authenticate`, `403`-as-rate-limit detected in the
body, `404`'s ambiguity between missing and invisible. It is also what base-URL redaction is
registered against and what the recorded-fixture transport intercepts. `canvasapi` uses `requests`,
so adopting it would bypass both. Adding a `POST` and a poll here is small; re-earning those
properties is not.

**Outcomes are not acquired.** D11 (outcomes defined at course and module level) needs
`/api/v1/courses/:id/outcome_group_links`, which item 03 did not normalize — the item's list of
things to normalize does not include outcomes, and inventing an endpoint and a model type for a
detector nobody has written yet would have been guesswork. Whichever item builds D11 adds the
endpoint, the scope row and the model field together. `examples/sample-course/defects.json` records
D11 as `not_covered` for exactly this reason, so it cannot be forgotten quietly.

---

## Deployment

**Containerized, one service.** A multi-stage Dockerfile and a single-service compose file, built by
item 01. No broker, no worker container — one FastAPI process in one container is the whole design.
`SIGHTLINE_DATA_DIR` is a volume so run state and downloads survive a rebuild. `.dockerignore`
mirrors `.gitignore`, because anything copied into a layer ships with the image. CI builds the
image on every PR; a Dockerfile that is never built in CI rots within a month.

There is no production deployment and no cutover — `docker compose up` on a developer machine is the
entire story until that changes.

**Decided 2026-11-02 (operator): the pilot runs on the operator's own host**, behind the SWAG and
Authentik instances already running there, in sign-in mode. The host-specific compose and SWAG
configuration live in that host's own repository, not here; this repository keeps the reference
file and runbook item 47 wrote, host-agnostic. The operator deploys; a session never does. Item 50
is what the pilot needs from this repository first. Releases are cut by the operator pushing a
`vMAJOR.MINOR.PATCH` tag, never by a merge; item 49 makes that tag build and publish the image. Access is by identity-provider group: an admin group and a users
group, bound at the provider and checked by the app (item 51, decided 2026-11-04).

**Item 40 (decided 2026-10-30) changes the story without changing the rule.** A shared instance
is three containers — a self-hosted identity provider, an auth proxy and the app — one process
each. Item 47 wrote the reference compose file (`docker-compose.signin.yml`: the app and an
Authentik proxy outpost, attached to an existing Authentik) and its runbook (`docs/SIGN-IN.md`),
host-agnostic; the pilot runs on the operator's host (decided 2026-11-02, above), and a session never deploys it. Without the proxy the app keeps
today's single-user local mode.

**The compose network subnet is pinned**, and later items should not unpin it. Sightline has to
reach a model host on the LAN, and host firewalls commonly allow container egress by source range —
typically the whole of `172.16.0.0/12`. Docker's default pool hands out `172.17`–`172.31` as /16s
and then falls back to `192.168.0.0/16`; a container that lands in the fallback is dropped by such
a firewall, and the only symptom is a connection **timeout at the first model call**. This was
observed and fixed during item 01, not theorised. Override with `SIGHTLINE_SUBNET` where the
default `/24` collides.

## Repository and disclosure

**This repository is public on Gitea. There is no GitHub remote and none is to be added.**

- The **Canvas base URL is a secret** alongside the token — it identifies the institution. Docs,
  tests and `.env.example` use `canvas.example.edu`.
- **Course exports never enter the repo.** They carry instructor-authored content, page text naming
  real people, and unpublished drafts, even though a content export has no submissions or grades.
  Everything downloaded or generated lives under `SIGHTLINE_DATA_DIR` (default `./data`),
  gitignored in full. `examples/` ships a synthetic sample course and sample report instead.
- **The rubric workbooks at `rubrics/source/` are committed on purpose** — a blank template with no
  personal data, confirmed by a scan across every sheet. Publishing them and the derived packs is
  settled; a later move toward stock OSCQR 3.1 / 4.0 is a pack change, not a code change.

## Notes carried forward

**73–76 · FILED 2026-12-15 by the operator (interactive), from the pilot's first course reports.** The PDF for
one pilot course printed its Engagement and Interaction section (RSI 12–16, the RSI pack's only section in full)
at **145 pages** *(corrected by item 73's session: the code prints no RSI section in full, and no report had been
exported on the pilot host; see 77 and 78)*, more than the course itself, and none of those rows carries a rating (Tier B rows proposed none
on the evidence; RSI 15 and 16 are Tier C). Measured on the pilot host's two review files, read in place, counts
only:

| | Course 1 | Course 2 |
|---|---|---|
| Verified quotes over the 12 routed rows | 1,484 | 3,366 |
| Words quoted | 34,664 | 76,399 |
| RSI 12–16 quotes (the printed section) | 500 | 1,234 |
| Largest single row (RSI 15) | 285 quotes, 5,783 words | 790 quotes, 16,542 words |
| Distinct after case, punctuation and digits are ignored | 84% | 84% |

So exact and near-exact repeats, such as RSI 12's *email me or Teams chat* line (12 copies in course 2), are
**about 16% of the volume** (two thirds on one small row, RSI 14 in course 1). The rest is the row pass doing what it is asked to do: `RowExtractor` asks for *every
passage bearing on the criterion*, every quote is verified verbatim, and a verified quote can still bear on the
criterion only lightly. The report then prints every one of them (SPEC §08, *ACD and ENIN in full*).

*Decided (operator, 2026-12-15):*
- **Group, then filter.** First group with no model (73). Then group paraphrases with embeddings (74, the
  operator's suggestion: embedding calls are quick). Then a model pass keeps the passages that answer the
  criterion directly (75). Passages left out of the PDF are kept, never dropped, and the workbook and the review
  screen still carry them.
- **The PDF shape: a few quotes and the counts.** A count line, then up to about five distinct passages, each
  with *appears in N places* and its links, then *N more passages are in the workbook and on the review screen*.
- **A fast first pass, escalated on disagreement, not on confidence (76).** The operator asked for a thinking-off
  review that forwards rows to a thinking-on review *by a confidence score*. SPEC §01 rules that out (small
  models cluster at the top of any confidence scale offered them; *verbalized self-confidence fares worse*), and
  so does the development rule. The operator chose the alternative: two thinking-off runs, and a row whose runs
  disagree goes to the thinking-on pass. That is item 11's router (*a router, not a validator*), with the cheap
  runs first. Item 68 found thinking off loses 45 % of the quotes and never disagrees with itself, so 76
  closed with it (2026-12-16).

**73 · READY (decided 2026-12-15, operator). Group a criterion's repeated passages, and print a few of them
with counts.** *What it does:*
- **One grouping function** for the PDF, the workbook and the review screen, pure and deterministic. Two
  verified quotes for one criterion are one *passage group* when their texts match after case-folding,
  collapsing whitespace and punctuation, and replacing each run of digits with one placeholder. Nothing else
  merges here: no containment, no paraphrase (that is 74). The group's shown text is the verbatim quote at its
  first location in course order. Its places are every location of every member, de-duplicated. A group whose
  members differ only in numbers says so (*the same wording, numbers aside*), so the shown text is never
  passed off as verbatim at a place where it is not.
- **Order within a criterion:** most places first, then the first place in course order. Equal inputs give
  equal output.
- **The PDF**, for a criterion in full: one count line (*N passages in M places across K Canvas items*,
  counts only, never added across criteria), then at most `PDF_PASSAGE_GROUPS = 5` groups, each with its place
  count and every link (compact, as the one-line criteria print them), then one line naming how many further
  groups and passages are in the workbook and on the review screen. A criterion with five groups or fewer
  prints them all and no pointer line. Tier A blocks and Tier C questions stay in their own blocks (SPEC §02).
- **The workbook** carries every group: the Criteria sheet's evidence cell lists groups instead of repeats
  (which also brings a long row back under `CELL_LIMIT` more often), and every location keeps its line on the
  Action Plan sheet as today.
- **The review screen** shows every group, each with its places listed under it. Reviewed at desktop and 390 px.
- Every new word comes from the phrase bank and passes the register lint. The same review gives the same PDF
  bytes. Stored review files load unchanged; grouping happens at render time, not in the stored file.
- SPEC §08's *As built (item 14)* paragraph and *ACD and ENIN in full* are amended in the same PR to say what a
  criterion in full now prints.
*Evidence the PR carries:* a synthetic fixture with one sentence planted in 12 modules (numbers varying) and 30
distinct quotes for one row prints 1 group with 12 places, 4 more groups and *26 more*; the sample course's PDF
page count before and after; and quotes → groups for each row of the pilot's two review files, read in place
(`docker exec`, read-only, counts only, nothing copied out). *Traps:* a quote's location may be the model's
own unverified one (`model_stated_location_unverified`), which must stay marked as such in a group; two members
at the same location are one place. *Not here:* paraphrase grouping (74), relevance (75), any change to
what is extracted or stored.
*Built (PR #85), DONE.* `sightline.extract.groups.group_passages` is the one grouping function;
`sightline.voice.render.render_passages` puts it in the bank's words for all three surfaces;
`sightline.report.model.PDF_PASSAGE_GROUPS = 5`. Nine new bank entries (a count line, a group line,
three *aside* fragments, the workbook's one-line form, the pointer line, four nouns), each linted at
load. *One reading beyond the words above:* the entry names *numbers aside*; a group whose members
differ in case, spacing or punctuation says so too (*capitals, spacing and punctuation aside*), by the
entry's own reason that the shown text is never passed off as verbatim where it is not. A place is the
verified location; `model_stated_location_unverified` is never read, and a search link stays marked.
*Evidence.* The synthetic fixture (one sentence in 12 modules, numbers varying; 30 distinct quotes)
prints *31 distinct passages in 42 places across 42 Canvas items*, the group of 12 places *(the same
wording, numbers aside)*, 4 more groups and *26 further distinct passages, in 26 places*; five groups
or fewer print no pointer line; a mutant that keeps one place per group, and one that merges on a
12-character prefix, each turn the fixture's checks red; the workbook round-trips through CSV. The
sample course's PDF went from **27 to 24 pages** (re-rendered from the committed `review.json` in the
dev image, whose environment matches `render.json`). *The pilot's review files, read in place*
(`docker exec sightline python -`, read-only, counts only; three files on the host, all RSI pack;
files 2 and 3 are the entry's two, at 1,484 and 3,366 quotes):

| Row | File 2 quotes → groups | File 3 quotes → groups |
|---|---|---|
| RSI 1 | 107 → 103 | 236 → 142 |
| RSI 2 | 80 → 65 | 136 → 116 |
| RSI 3 | 54 → 47 | 148 → 135 |
| RSI 4 | 333 → 304 | 646 → 516 |
| RSI 5 | 239 → 213 | 505 → 448 |
| RSI 12 | 12 → 10 | 28 → 17 |
| RSI 13 | 35 → 21 | 111 → 100 |
| RSI 14 | 41 → 14 | 54 → 38 |
| RSI 15 | 285 → 235 | 790 → 679 |
| RSI 16 | 127 → 99 | 251 → 232 |
| RSI 17 | 145 → 114 | 355 → 319 |
| RSI 18 | 26 → 26 | 106 → 88 |
| All | 1,484 → 1,251 | 3,366 → 2,830 |

(File 1: 542 → 478.) **Printed in the PDF: none, before or after.** The RSI pack's section codes are
`1`–`6` and `FULL_SECTIONS` is `("ACD", "ENIN")`, so every RSI criterion prints as one compact line with
no quote (checked on the synthetic course through both packs: RSI in full `[]`, 3.1.3 `['ACD', 'ENIN']`).
The 145-page document was not this build's PDF of an RSI review; where it came from could not be
determined from the host, which holds no exported report (77). Filed: **77** (the export is refused)
and **78** (which RSI sections print in full).

**77 · READY (filed 2026-12-15 by item 73's session). A criterion whose quotes overflow the workbook's
Evidence cell refuses the whole export, PDF included.** `build_workbook` refuses any cell over
`CELL_LIMIT` (32,767 characters). The Criteria sheet's *Action plan* cell keeps whole lines and says how
many further lines are on the Action Plan sheet (item 13); the *Evidence* cell has no such step, so a row
whose quotes run past the limit raises `WorkbookError`. `export_course` builds the PDF and the workbook
before writing either, so the review screen answers *Nothing was exported* and no file is written.
*Evidence:* on origin/main, 200 synthetic quotes (44,290 characters) in one row raise *Criteria row 47
column 10 holds 48520 characters; the limit is 32767*. On the pilot host the three RSI review files hold
rows with up to 16,238 (file 1), 53,422 (file 2) and 99,040 (file 3) characters of quote text alone; after
item 73's grouping the largest are 47,709 and 89,445, still over. The host holds no exported report.
*Fix:* the Evidence cell keeps whole lines — its sentences, the passage count line, whole group lines —
under `CELL_LIMIT` with a margin, as the Action plan cell does, then closes with one line from the bank
naming how many further groups, in how many places, for that code are on the Action Plan sheet (one line
per place). Nothing is cut mid-line and nothing is dropped. *Tests:* the overflow fixture builds, its
Evidence cell is under the limit and names the rest, the Action Plan sheet carries every place, the CSV
round trip holds; and `export_course` writes both files for that review. *Not here:* which sections
print in full (78).
*Built (PR #93), DONE.* `_Builder.evidence_cell` keeps its sentences, the count line and whole
group lines under `CELL_LIMIT` less the margin the Action plan cell already used (now
`_CELL_MARGIN = 200`, shared by both), then closes with one new bank line, `evidence_more`
(*The Action Plan sheet lists N further distinct passages for CODE, in M places, with a line for each
place.*), linted at load. A cell under the limit is built exactly as before, so the committed sample
workbook does not move. *Evidence:* a synthetic row of 200 distinct invented quotes in 200 places
(57,933 characters of Evidence cell on origin/main, refused) now builds; its cell is under the limit,
its group lines are a whole-line prefix of the full list, its closing line names the rest; the Action
Plan sheet carries all 200 places and every quote; the CSV round trip holds; and `export_course` writes
`report.pdf` and `review.xlsx` for that review. Both of those tests fail on origin/main with the
*holds 57933 characters* refusal. The pilot's review files were not re-read (the fix is a cell shape,
and the deployed image predates it).

**78 · DONE (PR #96; filed 2026-12-15 by item 73's session, decided 2026-12-16). The RSI pack prints no criterion in full.**
`FULL_SECTIONS = ("ACD", "ENIN")` names 3.1.3's section codes (decided 2026-09-08 for the reference
instrument: accessibility and interaction). The RSI pack's sections are coded `1`–`6`, so its PDF prints
every criterion as one compact line — counts and links, no quote — and item 73's PDF change cannot reach
it. The 73–76 note assumed RSI 12–16 printed in full. *Decision needed:* should the RSI pack's
*Accessible Course Design* (`4`) and *Engagement and Interaction* (`5`) sections print in full, as 3.1.3's
do (for instance a per-pack list, or a `full` flag on the pack's sections, rather than a code constant);
and, if the 145-page document was the review screen's category page printed, whether that screen should
also fold a criterion's groups after the first few. *Measured:* item 73's table above (RSI 12–16 is
section `5`).
*Decided (operator, 2026-12-16):* **a per-pack flag, and RSI prints sections `4` and `5` in full.** The
code constant `FULL_SECTIONS` gives way to a `full` flag on a pack's sections, read from the pack file:
3.1.3 sets it on `ACD` and `ENIN` (so its PDF does not move), RSI on `4` (*Accessible Course Design*) and `5`
(*Engagement and Interaction*). A criterion in full prints as item 73 built it: a count line, at most five
passage groups with their places, and a pointer to the workbook and the review screen. A pack that sets the
flag nowhere prints every criterion as one line, as today. *Evidence the PR should carry:* the sample
course's PDF through both packs, before and after (3.1.3 byte-identical; RSI gains sections 4 and 5); the
pack schema and `docs/RUBRIC-PACKS.md` amended; an uploaded pack with no flag still loads. Grouping is at
render time, so a stored RSI review re-exported after this prints its sections 4 and 5 in full. *Not here:*
the review screen's folding (the second half of the question above, not decided); 79.
*Built (PR #96), DONE.* `Section.full` in `sightline.rubric.pack`, in the pack schema (a boolean,
default false; anything else is refused at load, naming `$.sections[i].full`) and as a mapping override
(`sections[CODE].full`), so `scripts/build-packs.sh` regenerates it from `rubrics/maps/`. The regenerated
packs each gain exactly two `full: true` lines. `build_report` reads the flag from the review's pack, and
`FULL_SECTIONS` is gone. A section the review holds rows for but the pack does not declare prints
compactly. *Evidence:*
- `tests/test_report_full_sections.py`, 12 tests, every one red on origin/main:
  - through RSI, `4` and `5` print in full and `1 2 3 6` compact;
  - RSI 14, with six stand-in quotes, prints five groups and the pointer; RSI 15 prints one group and no pointer;
  - the RSI pack with its flags removed loads (through `load_review(packs_dir=…)`) and prints nothing in full;
  - five non-boolean values are refused at load, in the pack and in a mapping.
- 3.1.3 did not move: `tests/test_sample_report.py` passes in the dev image built from the branch (the
  `render.json` environment, 7 passed, none skipped), so the committed 24-page sample is byte-identical.
- The sample course's RSI PDF (synthetic course, the suite's stand-in extractions): **5 → 9 pages** with the
  default stand-in (18 compact rows → 11 in full and 7 compact), and 6 → 10 pages with RSI quotes planted.

The pilot's review files were not re-read: the deployed image predates this.

**79 · NEEDS DISCUSSION (filed 2026-12-16, operator). An RSI row read through a 3.1.3 crosswalk is an
estimate.** The operator: the RSI indicators were introduced with OSCQR 4.0, so an RSI reading derived
through 3.1.3 can only be an estimate, by crosswalk. SPEC §03 said *the RSI rubric is the same instrument at
lower resolution*; that is corrected the same day (the RSI pack's own description already said it is
*complete on its own terms … not read through another rubric*). Detectors are primary and both packs are
projections over them (SPEC §04), so a detector finding at an RSI row is not itself a crosswalk. What may be:
an RSI row's capability-tag binding chosen because a 3.1.3 row with that tag looked equivalent, rather than
from the RSI row's own text. *To discuss:* (a) audit the RSI pack's 14 bindings against each RSI row's own
text, and record per binding whether it rests on that text or on a 3.1.3 analogue; (b) whether a binding that
rests on a 3.1.3 analogue is marked as a crosswalk on the review screen, the workbook and the PDF, in the
phrase bank's words; (c) leave the bindings and note it in the pack only. Whatever is chosen stays
evidence, not a verdict: no score of how good a crosswalk is.
*Decided (operator, 2026-12-16), CLOSED:* **an RSI review uses the RSI wording.** That is already how it is
built: `rubrics/maps/uccs-oscqr-rsi.yaml` reads every binding off the RSI row's own text (*there is no crosswalk in
either direction*), and a routed row's pass sends the model the row's own criterion text (the routing contract).
Nothing is built. The rule stands: a pack's bindings and row passes read that pack's own wording, never another
instrument's.

**80 · READY (filed and decided 2026-12-16, operator). Keep each model call's answer.** A resume is per course
(`batch/runner.py`, *RESUME IS PER COURSE*), so a course interrupted mid-extract re-asks every call it had
already made: 2026-12-16's pilot batch lost a course in progress when the host's Ollama restarted, and the
pilot's courses take 0.4 to 14.9 model-hours (the 7 reviewed: 204 to 3,372 calls). *Build:* a store of answers
under the data directory, keyed on a hash of everything that decides the answer (model name and the host's
digest for it, the full messages, `think`, `format`, every option). Only a complete, parsed, successful answer
is stored. A hit runs everything after the model (parsing, verification against this passage, location) as a
fresh answer does, and its call record says *reused*, with no latency or tokens attributed; item 70's estimate
and any cost measure (12b) count reused calls apart. The 3x router's runs (item 11) never answer each other. A
reused answer is the answer this exact request got; it is not a second opinion and nothing picks between two
(SPEC §01). *Not here:* identical text under different headers (81).
*Done (PR #100).* `sightline.llm.answers` (`AnswerStore`, `ModelAnswers`, `answer_key`); SPEC §06 *Kept
answers*. The key is a SHA-256 over the request exactly as `OllamaClient.chat` sends it (model, messages,
`think`, `format`, `stream`, every option), the digest `/api/tags` reports (`OllamaClient.digest`, read at the
start of each course's extract stage), and `STORE_VERSION`. A host that reports no digest bypasses the store.
`chat(answers=)` looks up and, on a miss, hands back the key; the extraction loop keeps the answer only after
`parse_response` accepts it, and never one the host says stopped for anything but `stop`. The router passes no
store (*either way* in the entry: bypass, the simpler). The extract stage's statement, its `detail.reused`, the
run step's `reused` and its text count reused answers apart from calls made; neither the median nor the call
times include them. Two readings taken: the store sits in the client's `chat` and the loop rather than as a
wrapper, so the key is made from the payload actually sent and cannot drift from it; and a digest read that
fails bypasses the store for that course rather than ending it, since the calls themselves meet item 83's
retries. `tests/test_answer_store.py`.

**81 · READY (decided 2026-12-16, operator). Ask a routed row about identical passage text once.** Measured on
the pilot's 8 cached courses (read in place, counts only): **79 of 816 passages (9.7 %) repeat another
passage's text exactly** (0 to 49 a course; the largest course 49 of 281, about 590 of its 3,372 calls), and
**none of the 79 repeats the whole prompt**, because the header names the place (title, kind, module path). So
item 80 alone saves none of them. *Decided:* reuse on identical text although the headers differ (the operator
chose this over measuring header sensitivity first). The answer is asked under the first place's header in
course order, then verified and located in every passage holding the text, so each place keeps its own verified
locations; each reusing record names the place whose answer it used, and the row's statement counts it. After 80.
*Done (PR #101).* `answer_request` passes `share_text=True` to the one extraction loop. Within a row, the first
passage in course order that is *answered* for a text supplies the answer to every later passage whose `text` is
the same string. The parsed answer is verified, located and annotated in that later passage, and its discards are
recorded there too. If a first copy fails (host or schema), the next copy is asked itself. A reusing record
carries `answer_from` (`AnswerFrom`: label and artifact id), `ok`, no latency and no tokens. A record that was
asked serializes as before. `ExtractorResult.shared`/`shared_texts`; `made` excludes shared passages. The row's
sentence is the bank's `B.quotes_shared` (register B, role `evidence`, Tier C rows too, as quotes are), and
`register.yaml` requires *asked once* in every variant. The extract stage's statement and detail carry
`shared`. The run page's step counts `shared` toward the work done, never as time (`call_shared` on the
observer). The router calls `run_extractor` directly and never shares. SPEC §06 *The same text, asked once per
routed row*. `tests/test_same_text_once.py` (10 tests, all of which fail on origin/main);
`scripts/measure_same_text.py`. *Pilot, read in place* (`docker exec -i sightline`, image v0.1.4, whose
passage code matches main; counts only, by ordinal): passages / repeats / calls saved at 11 routed rows are
17/2/22, 281/49/539, 30/0/0, 67/12/132, 39/9/99, 153/0/0, 87/4/44 and 142/3/33. In all, 79 of 816 passages
and **869 of 8,976 calls a pass**. The entry's *about 590 of 3,372* was at 12 routed rows. D33 (item 63)
moved RSI 5 to Tier A, so it is 539 of 3,091 now.

**82 · NEEDS MEASUREMENT (filed 2026-12-16, operator). Several short passages for one row in one call.** Model
time is mostly generated tokens, and a short passage (pilot announcements and quizzes average roughly 100-150
words) pays a whole call's instructions and reasoning for little text. Item 33 measured several *rows* per call
(lost a third of the evidence) and narrowing filters (lost quotes), not several *passages* for one row.
*Measure:* on the pilot's cached courses, RSI pack, qwen4 with thinking on, one passage a call as ground truth
against packs of k = 2, 4 and 8 passages of at most 200 words each, each passage marked off with its own header;
the harness verifies and locates every quote against each passage's own text. Report quotes kept, gained and
lost against ground truth beside two ground-truth runs' disagreement (item 68's yardstick), misattributed
quotes, calls, completion tokens and wall time, per k and per artifact kind (announcements first). *Outcome:* a
READY build item at the largest k that loses no more than two ground-truth runs differ by, or closed. Not beside
a pilot run: the host has one slot.
*Measured 2026-12-24 (PR #128): closed, not built.* `measurements/82-short-passages-packed/` (README, harness,
counts). `qwen4:35b-a3b-q4_K_M`, thinking on; 37 sampled blocks, 162 of the 772 short questions that can be packed.
Two one-passage runs lose 7.9 and 11.3 % of each other's quotes. `k` = 2 loses 12.5 and 12.5 % in its two runs, `k` = 4
18.0 and 12.2 %, `k` = 8 14.8 and 13.6 %, so **none holds**. *It is close:* `k` = 2 holds in 43 and 46 % of resampled
draws, and without RSI 17 (6 passages) `k` = 2 and `k` = 8 would hold. Assignments lose in all six packed runs (33 to 47 %
against 23 %); pages and quizzes stay within the difference in 11 of 12. Announcements lost none of 5 quotes, too few to
say. No quote was attributed to a passage that does not hold it. *Cost:* 162 calls → 87, 51 and 37; about 14 to 28 % less
time at `k` = 2 and half at `k` = 8; one `k` = 4 call ran away until the window was full (747 s). *The most it could
save:* short passages take 18 % of a pilot pass's model time, so half of that is 9 %. *Found on the way:* the same
request gets the same answer while the host reuses the same number of leading prompt tokens from its cache, and another
answer when that number changes (5 to 17 at 00:55 that night, by its log). Back-to-back repeats therefore understate how
much an answer varies; the reference here is one run and one with a newline more. *Not determined:* whether the lost
quotes are ones a reviewer wants (88).

**83–92 · FILED 2026-12-16 by the operator (interactive), from a review of where the pilot's time and
ratings go.** Counts from the seven reviewed RSI pilot courses, read in place: **58 of 126 row ratings (46 %)
are No Response** (rows 2, 13, 14, 15 and 16 in all seven; 3 in six; 12 in five); 6,003 of 8,988 row-pass calls
(67 %) returned nothing; RSI 5 (Tier A) was No Response in all seven only because D33 was not yet built (63,
in `v0.1.4`). The operator asked for performance, accuracy, determinism in interpretation and an actionable
plan; *certainty in ratings* is answered by moving rows toward computed tiers (86, then per row against 88),
never by a confidence score (SPEC §01). Two suggestions are not separate items: moving rows to Tier A is 86's
purpose, and fitting effort levels is 12b, now on the gold set.

**83 · READY (decided 2026-12-16).** A pilot course was lost on 2026-12-16 when the host's Ollama restarted
mid-call (`RemoteProtocolError` after 7.6 s; the host's log shows the restart 4 s later), and the abort said
*Nothing answered at that address* (unfiled since 72). *Fix:* a connection error or a 5xx is retried up to 3
times after 30 s, 2 min and 5 min; a read timeout (72's 15 minutes) and a 4xx are not; each retry is logged and
shown as the course's step; the abort names what happened. Cancel interrupts a wait.
*Done (PR #99).* `RETRY_WAITS` and `DROPPED` in `llm/client.py`; `OllamaClient.chat` retries a
`ModelHostConnectionError` (refused, reset, `RemoteProtocolError`, connect timeout) or any 5xx, logs
`model_call_retry` (attempt, wait, error type) and tells an `on_retry` callback, which the extract
stage writes into the step (*Waiting 2 min to retry a model call (retry 2 of 3): …*). A read timeout
raises `ModelHostTimeoutError` at once; a 4xx is never retried; discovery and health are not retried.
`batch.pipeline.abort_summary` words the abort from the error's class. One consequence the entry did
not spell out: a 5xx that outlasts its retries now ends the run instead of failing one passage,
because the next passage would wait the same 7 min 30 s. The bindings proposer still treats one as a
row's failure (it gets the retries, not the abort). `tests/test_model_call_retry.py`.

**84 · NEEDS MEASUREMENT.** The prompt puts the passage before the ask, and the host reuses an evaluated prompt
prefix, but the extract stage goes row by row across passages, so each call evaluates its passage afresh.
Measure row-major against passage-major on two cached pilot courses: prompt-evaluation time, cached tokens,
wall time, and verified quotes beside two same-order runs. *Outcome:* the order is built only if it saves time
and changes no answer beyond run-to-run variation.
*From item 82 (2026-12-24):* answers changed when the number of leading prompt tokens the host reuses changed, and another
order changes that number. Two same-order runs can agree exactly and still understate the variation.
*Measured 2026-12-24 (PR #129): closed, not built.* `measurements/84-passage-major-order/` (README, harness, counts).
`qwen4:35b-a3b-q4_K_M`, thinking on, RSI pack, two cached pilot courses of 79 and 372 questions, the same requests in both
orders. *Time:* prompt evaluation fell from 109 to 90 s and from 527 to 457 s, but it is only 7 and 11 % of a pass, so the
order saves **1.2 and 1.4 %**. The whole pass was faster on the small course (1,482 s against 1,528 and 1,529) and not on the
large (4,918 against 4,890), so the rule's time half fails. *Why so little:* this model resumes only from states the host
saves, one 1,024 tokens before a prompt's end and one at its end, so only a passage over about 600 words is partly
reused; reusing everything shared would save 3 to 4 %. *Quotes:* they hold. Passage order loses 9.4 and 5.8 % of the row
pass's quotes; two row-order passes lose 11 to 18 % and 14 % of each other's (on the large course, with a newline added
to one, since a plain repeat there came back identical). *Found on the way:* where the host reused the same number of prompt tokens in both
orders, all 318 answers were identical; where it did not, 54 of 417 quotes were lost. *Not determined:* another host or
model, or the question placed before the passage.

**85 · CLOSED, not built (measured 2026-12-24).** Thinking on is not repeatable (68: 76/76 and 75/78 quotes on reruns). Measure
whether a fixed `seed` makes item 68's requests repeat byte for byte and by quotes, and whether the host honours
it. *Outcome:* pin it (and add it to 80's key) if it does, with no quotes lost; else close.
*From item 82 (2026-12-24):* without a seed, requests already repeat exactly (162 of 162 token counts) while the host
reuses the same number of leading prompt tokens, and stop when that changes. A seed has to be tested across such a change
(the host's log prints `cached n_tokens`), not by back-to-back repeats.
*From item 84 (2026-12-24):* confirmed call by call: 318 of 319 requests answered identically where the host reused the same
number of prompt tokens, 12 of 133 with the same length where it did not. Each answer reports that number
(`prompt_eval_cached_count`), and asking in passage order changes it for long passages, which is a ready test for a seed.
*Measured 2026-12-24 (PR #130).* `measurements/85-fixed-seed/` (README, harness, counts). Item 68's 240 requests, three runs
without a seed and three with one; runs 1 and 3 with the host resuming each prompt from token 5, run 2 from 48. *The seed does
nothing at temperature 0:* all three answers identical for 200 of 240 questions without it and 200 with it, and for none of the
40 that differed without it. In one state a seeded answer is the unseeded one to the last byte, reasoning included, 704 times in
720. Quotes 90 / 79 / 90 against 90 / 79 / 89. *The host honours a seed where it samples:* at temperature 1 the same seed repeated
24 of 24 and another seed 0 of 24, but not across a change of state. *What moves answers is the host's state:* same state, 239
of 240 with the same quotes; other state, 221, with 15 of 90 and 8 of 79 quotes lost. The resumed number alone does not make a
state: three ways of leaving one at 48 gave one question three answers. *Not determined:* why about 3 % of same-state pairs
differ in some byte, and whether the host can be made to start every prompt from one state.

**86 · READY (decided 2026-12-16): drafted in a PR, the operator approves.** A pack row may carry a
`checklist`: observable facts in plain words, each computed (a capability tag) or a narrow question for the row
pass, shown as structured evidence on the review screen and in the workbook. Drafts for RSI 2, 3, 12 and 13 from
each row's own wording (79's rule). Row 14 is item 66's; 15 and 16 are Tier C and stay the reviewer's judgement.
**No rating follows from a checklist here.** Whether one may, per row, is decided against the gold set (88), as
66 does for row 14; that is how a row becomes more determinate, not by a score.
*Drafted (PR #107, HOLD): awaiting the operator's approval of the drafted checklists; the PR lists them row by
row.* SPEC §02 *As built (item 86)* and `docs/RUBRIC-PACKS.md` (`checklist`) describe the build. A check is
`id`, `check` (plain words, linted), `cites` (its own row's words, refused at load if not in the row's text) and
one of `tag` (computed: what that capability's detectors recorded) or `question` (asked in the row pass, in the
same call; each finding names the check ids it answers, and the check shows the verified quotes named for it).
A check's tag is not a binding, so projection, effort and tiers are untouched (asserted: the RSI pack projects
the same with and without its checklists). The review screen shows each check under its row; the workbook adds
a `Checklist` column only for a pack with a checklist. Drafting calls left to the operator: RSI 3's privacy check
is a question rather than D13 (which counts any policy link); intent words (2's *measure progress towards*, 13's
*build a sense of class community*, *establish trust*) are not checks; three questions carry plain-word examples
of the drafter's. *Not measured:* the four rows' asks change, and the pilot-set comparison with and without the
questions (89's rule for a prompt change) needs the pilot host; the synthetic set gives the 3.1.3 rows that
repeat these criteria (COAL 5, GSOV 1, ENIN 1, ENIN 3) their own cases.

**87 · READY (decided 2026-12-16): drafted in a PR, the operator approves; after 89.** A pack row may carry
`guidance`, at most three short lines on what counts and what does not, from the row's own wording (and
3.1.3's own evidence column), appended to the row pass's ask under a fixed label. Measured on 89's pilot set
with and without; it is switched on only for rows where it loses nothing beyond run-to-run variation.
*Built (PR #108), awaiting the operator's approval; not merged (decided 2026-12-16).* `Guidance` on a pack row
(`rubric/pack.py`, `pack.schema.json`, the mapping file): 1 to 3 single lines of at most 160 characters and a
required `send`. The routing request carries the lines only when `send` is true (`RubricPack.sent_guidance`, read
by the projection stage). `RowExtractor` appends them after the ask's expectations under `GUIDANCE_LABEL` (*What
counts for this criterion, and what does not:*). A row without guidance, or not switched on, prompts byte for byte
as before, and its request serializes without the key. Guidance stays out of the bindings fingerprint. Drafts
for the 11 routed RSI rows are in `rubrics/maps/uccs-oscqr-rsi.yaml`, from each row's own text (the RSI
workbook's evidence column is empty); there are no 3.1.3 drafts. `promptset --guidance {shipped,none,drafts}`;
answer files and reports name guided rows. SPEC §06 *Per-row search guidance*. `tests/test_row_guidance.py`.
*Measured* (`measurements/87-row-guidance/`): item 89's pilot set was chosen for the first time (8 courses,
17 passages), with the RSI rows only, `qwen4:35b-a3b-q4_K_M` with thinking, `num_ctx` 32768. **Two unguided
reference runs were span-identical on all 11 rows**, so the noise floor is zero. The guided run kept 141 of the
reference's 187 quotes, lost 46 and gained 16. It lost none only on **RSI 1** (11 kept by 6 longer quotes) and
**RSI 15** (36 kept, 11 gained). Those two ship `send: true`. Rows 2, 3, 4, 12, 13, 14, 16, 17 and 18 lost 1 to 15
each and stay `send: false`. *Readings taken, open to the operator:* the rule scores against both reference
runs; a row whose reference holds no quote would stay off as not measurable (none did); a lost quote counts
as a loss even where a *Does not count* line was written to exclude it, because nothing yet says which
quotes a reviewer wants (88). The 3.1.3 rows whose text is RSI 1's and RSI 15's (COAL 1 and ENIN 7) now send
different prompts from them, so the synthetic set gives them cases of their own (copies) and asks them separately. *Overlaps HOLD #107 (item
86)* in the pack, mapping, routing request and the ask; whichever merges second is refreshed onto the other.

**88 · READY (decided 2026-12-16: three courses).** Nothing measures accuracy until a person has reviewed
courses by hand. The operator reviews three of the seven reviewed RSI pilot courses (small, middle, large) on
the review screen, rating every row, noting misses, and recording minutes per course. The build is the
checklist (`docs/GOLD-SET.md`) and a counts-only comparison of machine proposals against those ratings, run in
place. It unblocks 12b, 52, 66, 75 and 86's next step.
*Done (PR #103): the instrument; the reviews themselves are the remaining step, and the operator's.*
`docs/GOLD-SET.md` is the checklist (which courses; rate every row, a confirmation included; a note
tagged `Missed:` or `Over-reached:`; the minutes). The review index records **minutes per course**
(`POST /review/<id>/minutes`, 1 to `REVIEW_MINUTES_MAX` = 2400, append-only `review_minutes`, the
latest by id counts; refused before opening and without a reviewer). `python -m sightline.goldset
COURSE_ID ... [--json]` reads the run store and the review files in place and writes nothing: per
course rows, reviewed, unrated, agree and minutes; per row, per tier and in total one outcome per
reviewed row (agree, one band, more than one band, No Response rated, reviewer No Response, Not
Applicable differs) and the evidence against the notes. Courses are `course N` in the order given;
a course with no recorded rating is refused; `assert_counts_only` gates every report. Two calls the
entry left open, made here and open to the operator: notes are counted by their leading tag only
(nothing else in a note is read), and the agreement scale is the band scale, with No Response and
Not Applicable differences counted as outcomes of their own. The pilot host needs a release with
this before the reviews start (none made here). `tests/test_goldset.py` (31 tests).

**89 · READY (decided 2026-12-16: both).** A synthetic set in the repository (CI proves the harness with a fake
model) and a pilot set kept only in the data volume (identifiers and hashes recorded, never text), with a command
that reports quotes kept, gained and lost per row against reference answers, beside two reference runs'
disagreement. Every later prompt, model or setting change is judged on it.
*Done (PR #102).* `sightline.promptset`, commands in `docs/DEVELOPMENT.md`, design in SPEC §06 *The frozen
prompt test sets*. Which rows route is computed from the packs and the build's detectors, as `coverage` computes
it (the sample course's batch routing matches it, tested): 11 RSI rows and 46 3.1.3 rows, 57 in all, sending 46 distinct
prompts. *Synthetic* (`src/sightline/promptset/synthetic.yaml`, an invented course): one passage per distinct
prompt with 1 to 3 expected quotes (88 in all), and three course readings every row reads and must quote nothing
from. That is 184 calls a run. The loader refuses a set that misses a routed row, a quote not found in its passage
by the shipped check, or a passage that is not one call. *Pilot* (`runs/prompt-set/pilot/set.json`, data volume
only): rule `pilot-1` takes per course the newest cached document, then its readable artifacts ranked by
`sha256(cache path NUL artifact id)`, the first 2 (`PER_COURSE`); it records part numbers and the SHA-256 of each
passage's text, and a changed hash refuses the set. About 46 calls a passage a run. *The harness:* every call goes
through `answer_request` (thinking pin by capability, no kept answers, item 81's sharing within a document); answers
are spans, never text; kept, lost and gained use item 33's overlap rule, against the expected quotes (synthetic) or
reference run 1 (pilot), beside run 2 against run 1; a scoring self-test and `assert_counts_only` gate every report.
`reference` and `run` refuse while a run is pending, queued or running with a live owner. `tests/test_promptset.py`
(18 tests) and `tests/test_promptset_routing.py` (1; apart, because it runs every detector and item 21's ledger
reads a fixture-free one as a registry sweep); the module does not exist on origin/main. `run --json` prints the
counts for a later item to commit. *Not done here:* neither set has been run against the model
host, and no pilot set has been chosen; both are the operator's to start on a quiet host (`select`, then
`reference --set pilot`). Item 87 is the first to use it.

**90 · READY (decided 2026-12-16).** Faculty fix a page at a time, and the PDF lists its plan by criterion.
The PDF's plan becomes per Canvas item, each with its fixes and an edit link, Essential first, then effort band,
then course order; course-level fixes first. **The workbook keeps the rubric's shape**, which is the review of
record (operator).
*Built (PR #104), DONE.* `sightline.report.model`: `PlanItem` / `PlanFix` replace the per-criterion
`PlanEntry`; `sightline.model.edit_path` is the one place an editor link is built (a page, an assignment, a quiz,
a discussion or announcement: `<path>/edit`; none for the syllabus, files, modules, module items, outcomes or a
search link). Two bank labels (*The course as a whole*, *Edit in Canvas*), the plan's intro and empty line
reworded, all linted. SPEC §08 *As built (item 14)* and *Canvas links* amended. *Readings taken, each reversible:*
a **fix is an observation a check located** (the thing the band is priced from): verified quotes and Tier C
questions are not in the plan, and stay under their criterion and in the workbook, so a row at No Response with
only quotes, or a Tier C row, no longer appears in the PDF's plan. *Course order* is what the review file records,
since it keeps no copy of the course: each check's observations and each criterion's quotes, merged into one
order (`course_order`; where two disagree, the item met first goes first). Within an item, *course order* is the
observation's source line. Item 16's reviewer-rating column left the plan, which prints no reading for it to sit
beside; a recorded rating is still in the rows in full, the compact lines and both workbook sheets.
*Evidence.* `tests/test_report_plan_by_item.py` (9; 8 fail on origin/main, the workbook guard passes there by
design): three criteria on two pages give two page groups in the decided order with their edit links; a
course-level observation is the first group; the sample review's workbook is byte-identical to the committed one
(sha256 `bb39996a…` on origin/main and on the branch); the sample PDF re-rendered in the dev image, **24 → 27
pages** (24 Canvas-item groups, 80 observations). *Not here:* fix wording per detector (91).

**91 · READY (decided 2026-12-16): drafted in a PR, the operator approves.** One to three plain sentences per
fix-type detector on how to fix it in Canvas, citing the WCAG technique or Canvas guide it comes from, in the
phrase bank; never written by a model at review time; in the PDF's plan once per detector and as a workbook
Action Plan column.
*Built (PR #106), awaiting the operator's approval of the text; not merged.* `phrases.yaml` gains `fixes`, keyed
by detector id: `{register, text, sources}`, one to three sentences, one to three `https` sources, no
placeholders, linted in its register at load (`sightline.voice.bank.FixHowTo`, `PhraseBank.fix`). **20 entries:**
D06, D07, D08, D09, D10, D11, D13, D15, D21–D27, D29, D30, D39, D40, D42, each citing WCAG 2.2 techniques and/or
Canvas guide pages (now at `community.instructure.com/en/en/kb/articles/…`; the old `community.canvaslms.com/t5/`
links 404), every URL fetched on 2026-12-16; the PR lists every entry with its sources. *No entry, on purpose:*
D01–D05, D12, D14, D16–D20 (a gap in what the course says or offers, a teaching decision rather than an edit); D28,
D33, D41, D43, D44 (no WCAG technique or Canvas guide page states the fix); D45 (no observations). *PDF:* after
the last Canvas item, *How to make these fixes in Canvas*, one entry per check the plan lists a fix from and the
bank holds a how-to for, once however many fixes, in the order the plan first lists one; title, id, the criteria
its fixes sit under, the how-to, each source linked. *Workbook:* the Action Plan sheet's *How to fix in Canvas*
column; a line with no check behind it, or from a check with no entry, reads *No how-to is written for this line*
(no cell may be blank; no generic instruction). *Readings taken, each reversible:* "a column" read as a column of
the Action Plan sheet, not the Criteria sheet's *Action plan* cell; the PDF block sits at the end of the plan
rather than inline at a check's first fix. The sample PDF re-rendered from the committed review, **27 → 30 pages**.
*Evidence:* `tests/test_fix_howto.py` (7, all fail on origin/main).

**92 · READY (decided 2026-12-16).** After the PDF's summary, the criteria **the reviewer rated** Sufficiently
Present, each with at most two verified quotes and links, in the bank's words; no model prose, no praise
adjectives; no section when there are none; not on the review screen.
*Built (PR #105), DONE.* `ReportModel.does` (`sightline.report.model.Does`), built from the reviewer's
latest ratings only (`overrides`), in the pack's order; each entry's quotes are `passages_of(..., shown=
DOES_PASSAGE_GROUPS)` with `DOES_PASSAGE_GROUPS = 2`, so they are item 73's first groups with every place
linked; a row with no verified quote says so (`report_does_no_quote`). Three bank entries. *One reading beyond
the words above:* "no praise adjectives" is enforced, not just observed — a `praise` list in `register.yaml`
is read in exactly those three entries at bank load (scoped, because the narrative's *What is strong* heading is
SPEC §08's); to scope it, the bank now names a fixed entry's shape `formats.<name>` / `labels.<name>` when it
lints one. *Evidence:* `tests/test_report_already_does.py` — two reviewer-confirmed rows beside two machine-only
proposals print two entries; three reviews with no recorded Sufficiently Present print no heading; quotes and
links match item 73's groups and appear in the PDF; a planted praise word fails the bank load. The committed
sample records no ratings, so its PDF is byte-identical (CI's image job).

**93 · READY (filed 2026-12-16 by item 87's session). A sign-in test fails about one run in 1,024.**
`tests/test_signin.py::test_a_wrong_token_and_a_token_without_its_cookie_are_refused` makes its wrong token as
`token[:-2] + "AA"`. A token is the unpadded base64url of a 32-byte HMAC (`csrf.py` `CsrfTokens.token`), 43
characters: the last carries 4 bits (16 values, `A` among them) and the one before it 6, so the "wrong" token
equals the right one whenever the right one already ends `AA`, one time in 16 × 64 = 1,024, and the request is
accepted. Seen once, 2026-12-16, in item 87's start gate on an extract of origin/main (1 failed under `-x`); the
file passed alone (125 passed) and the full suite passed on a rerun (2,584 passed, 5 skipped). The test is
parametrized, so CI meets it more than once a run. *Fix:* make the wrong token differ by construction (replace
the first character with a different one, chosen from the token itself), and assert it differs before it is
sent. Test-only; nothing in `csrf.py` changes. Shares the cause: none — one test's own arithmetic.
*Built (PR #133), DONE.* As specified: the first character becomes `A`, or `B` where it already is `A`. *Evidence:*
with every token forced to end `AA`, the old test failed in both modes (2 failed) and the new one passed in both
with the token's first character forced to `A`, `B` and `z`; over all 64 possible first characters the new
replacement never returns the original. No other test builds a token this way.

**94 · READY (filed and decided 2026-12-17, operator, interactive). An empty Outcomes tool reads as "no
objectives", and the syllabus file is never read.** On the first reviewed RSI course (ENGL 4870, run `3366ef63…`),
RSI 1 was proposed *Minor Revision* from one computed observation, D11's *the course records 0 learning outcomes
across 15 module(s)*. It was the first line of the PDF's plan, with item 91's how-to telling the instructor to create
Outcomes. The course states its objectives in prose: the row pass verified 257 quotes in 66 items (*"CLO #3: Evaluate
choices made in rhetorical analysis and writing processes"* in 14 module overviews), and the reviewer rated it
Sufficiently Present. The syllabus is a Word file (`… Syllabus Spring 2026.docx`; the Syllabus tool's body is empty),
and **no row pass reads files**: every routed row asked the syllabus body, 90 pages, 19 assignments, 5 quizzes and 27
announcements, and none of the 67 files. *Decided:* (1) D11 (`outcomes_defined`) is unbound from **RSI 1, COAL 1 and
COAL 2**. It stays as RSI 2's computed check `c` (item 86), which adds no effort and moves no band. (2) A new parser
detector, **D46 `objectives_stated`**, Tier A, with no model, looks for stated objectives in the syllabus body, pages,
assignment and quiz bodies, and the text of PDF and Word files (the bytes item 26 already wires). It looks for headings
(*objectives*, *learning outcomes*, *CLO*, *SLO*, *competencies*), the numbered or bulleted lists under them, and
openers such as *students will be able to* and *by the end of this (course|module)*. It records each located
objective with its place, at course level (the syllabus, or a page or file named as the syllabus) and at module level.
D46 is bound to RSI 1, COAL 1 and COAL 2. (3) **Found → the row is proposed Sufficiently Present**, with the located
objectives as its evidence and a note that whether each describes a single discrete, measurable behaviour is the
reviewer's reading. This deliberately overrides item 28's "only Tier A reads Sufficiently Present" for these three
rows. (4) Parser finds none → the row pass decides, and it now reads PDF and Word text for these rows (item 95 widens
that to every row). (5) **Both find none →** a finding that says what was searched (*No stated objectives were found
in the syllabus, N pages, N assignments and N documents*), priced like any finding. It is a search result, not a
verdict. *Confirmed by the operator 2026-12-17:* where the parser finds none but the row pass quotes objectives, the
row stays at No Response with the quotes, as today. *Acceptance:* a synthetic course with objectives only in a `.docx` syllabus
proposes SP on RSI 1 and COAL 1; one with an empty Outcomes tool and prose objectives carries no D11 fix under RSI 1
or in the PDF's plan; one with no objectives anywhere gets the searched-and-not-found finding; the coverage report
and both packs' tier counts are updated; SPEC §05 (D46), §07 (the item 28 exception) and the packs' maps are amended.
*Built (PR #111).* **The id is D48**: SPEC §05 already reserves D46 and D47 (stale content, module naming), so
the new detector took the next free id rather than renumbering those. `sightline.detect.doctext` reads Word
(paragraphs, heading and list styles) and PDF (content streams through each font's `ToUnicode` map, object
streams included) with the standard library; an unreadable file is named, never read as empty. D48
(`detect/objectives.py`, Tier A) locates lists under objective headings or short labels, labelled objectives
(*CLO #3:*) and openers; each item must open with a Bloom-table task verb, which keeps a topic list out. Located
objectives are a separate `located` record (never priced); none located gives one observation naming what was
searched. *Reading taken:* each row counts objectives at the level its own text names (COAL 2 "Module
objectives", RSI 1 and COAL 1 "Course objectives"), from the acceptance's "SP on RSI 1 and COAL 1". Parser none →
No Response with D48's observation held back (`Contribution.withheld`); the row pass reads Word and PDF text for
these rows (`ExtractionRequest.documents`); `rubric.project.settle`, in the score stage, leaves No Response where it
quoted and prices the observation (0.1 h, uncalibrated) where it read everything and quoted nothing. D11 stays
bound to GSOV 9 and as RSI 2's check *c*; its how-to text is unchanged (it describes D11's own fix, and the
misleading part was the binding). Coverage report and tier counts re-measured: unchanged (RSI 14/18 deterministic,
A7/B9/C2/D0; 3.1.3 42/7/19, A23/B35/C9/D1), because the rows moved between implemented tags. SPEC §05 (D48) and
§07 (*As built*) amended. *Evidence:* `tests/test_objectives_stated.py` (22; on origin/main the module does not
collect, and by hand an empty-Outcomes course with prose CLOs read Minor Revision on RSI 1 and COAL 1 from D11).
Suite 2,641 → 2,664 passed. Review screen QA'd at 1400 and 390 px.

**104 · READY (filed 2026-12-17 by item 94's session; decided 2026-12-23, operator, interactive). GSOV 9 still binds
`outcomes_defined`.** GSOV 9
reads "Syllabus features measurable, student-focused course objectives prominently" and binds `syllabus_presence`
and `outcomes_defined`, so a course with an empty Outcomes tool gets D11's `no_outcomes_recorded` on it, and its
how-to (create Outcomes), however its syllabus states its objectives. That is item 94's defect on one more 3.1.3
row, which item 94 did not name. *Decision needed:* whether GSOV 9 binds `objectives_stated` (course level, located
in the syllabus) in place of, or beside, `outcomes_defined`, and whether item 94's Sufficiently Present exception
extends to it. *Decided 2026-12-23 (operator, interactive; "Objectives in the syllabus"):* GSOV 9 binds
`objectives_stated` **in place of** `outcomes_defined`, and item 94's Sufficiently Present exception extends to it.
*Built (PR #126), DONE.* The map and pack bind `[syllabus_presence, objectives_stated]`; the rebuilt pack is
byte-identical to the committed one. *Readings taken:* (1) GSOV 9 keeps D01, which the decision leaves in place, so
`routing.locates` now accepts a row that binds a syllabus check beside its locating capability, and nothing else.
(2) An observation of D01's still bands the row, because a row carrying an observation is never read clean; D48's
*none found* then waits for the row pass and is added to it or kept off. (3) "Located in the syllabus" is read
strictly (`objectives.in_the_syllabus`): a *CLO 3:* on another page is COAL 1's evidence and not GSOV 9's, and a course
that states objectives only outside its syllabus leaves GSOV 9 at No Response with the row pass's quotes. D11 is bound
to no row now; it stays RSI 2's computed check *c*. *Evidence:* `tests/test_gsov9_objectives.py` (15), on the synthetic
sample course with its syllabus and Outcomes tool varied: with an empty Outcomes tool and objectives in the syllabus the
row was a band from D11 and is Sufficiently Present; with no objectives in the syllabus the searched-and-not-found
observation reaches it at 0.1 h, Outcomes tool filled or not; over six variants, before and after settling, GSOV 9 is
the only 3.1.3 row that differs. Coverage reports unchanged for both packs, and so is the shipped number of calls.
Suite in the dev image: 2,847 → 2,862 passed; the one failure in both runs is `test_row_guidance` reading
`measurements/`, which the image leaves out (28 passed with it mounted). SPEC §05, §06 and §07 amended.

**108 · READY (filed 2026-12-23 by item 104's session). Settling a row twice repeats its note.** `project.settle` says
it is idempotent, and `batch/pipeline.py` relies on that: the summarize stage settles and keeps the result, then the
score stage settles again. Where the row pass quoted something on a locating row, `_settled` drops the pending note and
appends *The row pass quoted N passage(s) for this row…* each time, and the row stays held, so the second call appends
it again. Measured on the sample course with one quote on COAL 1 and on GSOV 9: `settle(settle(p)) != settle(p)`, and
each row carries the note twice. No rating, hours or observation changes. *Fix:* leave the note once, and test the
quoted case, as `tests/test_objectives_stated.py` tests only the case that quotes nothing. Shares the cause: none — one
function's own note handling. Not queued.

**110 · NEEDS DECISION (filed 2026-12-24 by item 85's session). The three-run router's runs mostly cannot differ.** Item 11's
router (`sightline.extract.router`, run by `python -m sightline.extract --runs 3`; no batch runs it) sends the same request three
times at temperature 0 and marks a subject where the runs quote different text. Item 85 measured what makes such runs differ:
the state of the host's prompt cache. In one state 239 of 240 questions had the same quotes; after a change of state, 221. So the
flag mostly records whether another client or another prompt moved the host between runs, and three runs on a quiet host cost
three times one and flag almost nothing. The router never reads agreement as a sign of being right, so nothing it says is false;
it says little. *Decision needed:* leave it as a tool nobody's review depends on; make its runs able to differ (a state set
between runs, as `measurements/85-fixed-seed/seed.py` does, or one newline more, item 82); or retire it. *Recommended:* leave it,
and decide before anything renders its flag (item 16's note). Shares the cause: none — no other project's process compares
repeat runs of this router. Not queued.

**109 · DONE (PR #132; filed 2026-12-23 by item 104's session; decided 2026-12-24, operator, interactive). A course whose syllabus is a Word or PDF file is priced
for having no syllabus.** D01 (`syllabus_presence`) reads the Syllabus screen's body and counts pages named like a
syllabus; it does not look at files. A course with an empty Syllabus screen and its syllabus posted as a file (the shape
item 94 records for the first reviewed RSI course) gets `syllabus_absent` or `syllabus_empty` on GSOV 7, 8, 9 and 10. On
GSOV 9 the row then lists the objectives located in that file and still reads a band, from D01
(`tests/test_gsov9_objectives.py::test_an_observation_on_the_row_is_never_read_clean` holds this as built).
*Decision needed:* whether a file named as the syllabus satisfies D01, or D01 keeps its observation (a learner who opens
the Syllabus screen finds nothing there) and names the file beside it. Shares the cause: none — one detector's scope.
*Decided 2026-12-24 (operator, interactive):* **a file named as the syllabus satisfies D01, with a note.** The report says
that the Syllabus screen is empty and names the file. No revision hours are charged on GSOV 7 to 10 for a missing
syllabus in that case. A course with neither still reads as it does today.
*Built (PR #132).* `DetectorResult.stated` is a fourth kind of record beside findings, located and questions: a fact with
its place, never priced, asked or planned, and no bar to `clean`. D01 states one for each such file, and the report (in
full and in one line), the workbook's evidence cell and the review screen print it under each of the four rows.
*Readings taken:* (1) the name is matched by the words D01 reads in a page's name, in the file's title or filename, with an
underscore read as a space, because filenames join words with it where page addresses use hyphens. (2) Documents only, by
the extensions D02 already takes as a printable syllabus, so `syllabus.png` is not one. (3) A Syllabus screen holding a few
words keeps its *shorter than a syllabus* observation: the decision is about an empty screen (113). (4) Files are looked up
by name and only a match is counted, so with neither, D01's whole result is equal to the one with no file, its count of
artifacts included. *Changed on purpose:* `test_an_observation_on_the_row_is_never_read_clean` held the old behaviour with
a Word syllabus; that case is now `test_a_word_syllabus_satisfies_the_syllabus_check_with_a_note` (Sufficiently Present,
0 h), and the rule the old name states is held with a page named as the syllabus, which still does not satisfy D01.
*Evidence:* `tests/test_syllabus_file.py`. SPEC §05 and §07 amended.

**113 · NEEDS DECISION (filed 2026-12-24 by item 109's session). Two more shapes of a course with a syllabus are priced for
it.** Item 109 covers a file and an empty Syllabus screen. Measured on synthetic courses: (a) an empty screen and a
**page** named *Syllabus* that holds the whole text still gets `syllabus_absent`, which counts the page in its own sentence
and is priced on GSOV 7–10; (b) a screen reading only *See the file*, with the file present, still gets
`syllabus_shorter_than_a_syllabus`, priced on the same rows. *Decision needed:* whether each satisfies D01 with a note, as a
file does. *Recommended:* both, for the reason 109 was decided. Shares the cause: none — one detector's scope. Not queued.

**114 · READY (filed 2026-12-24 by item 109's session). D01 says a course has no syllabus when it could not read the Syllabus
screen.** Where acquisition records the syllabus as refused or skipped and the course has a page, D01 examines the page and
records `syllabus_absent` (*no syllabus body on the course's Syllabus screen*), priced on GSOV 7–10. Measured on a synthetic
course: syllabus refused with a 403, one page, one observation. With no page it correctly reads as not examined
(`test_d01_reports_a_refused_syllabus_rather_than_a_missing_one` covers only that case). A refusal is not an absence (SPEC
§11). *Fix:* where the syllabus examination is not usable and no file stands in, record it as undetermined with
acquisition's reason, never as an observation; test it with a page present. Shares the cause: other detectors that read
several collections with one refused were not checked; the fix should look. Not queued.

**115 · READY (filed 2026-12-24 by item 109's session). D48 does not read `SYN_1010_Syllabus.docx` as the syllabus.** Its
`_SYLLABUS_NAME` needs a word boundary and an underscore is not one, so objectives in that file are recorded at module
level and not in the syllabus, and GSOV 9 says none was located there. Measured on synthetic files: the same document named
with spaces is course level and in the syllabus. D01 reads the underscore as a space since item 109, so the two checks now
disagree about the file. *Fix:* one shared reading of the name for both, in `ObjectivesStated._record` and
`in_the_syllabus`; it moves RSI 1, COAL 1, COAL 2 and GSOV 9 on such courses. Shares the cause: none — one pattern. Not queued.

**106 · DONE (PR #127; filed 2026-12-21 by the operator, interactive; decided 2026-12-23, operator, interactive). A PDF whose text Sightline cannot extract is
reported only when D30's probe also finds no text layer.** Since item 95 the row passes read PDF and Word files, so a
file whose text cannot be extracted is now counted on each row that would have read it: pilot course 3 of run
`a81bbbf4` (`v0.3.0`) recorded **41 passages that could not be read**, against 1 on `v0.2.0`, which read no files.
Read in place (review file; counts and item ids only), they are **13 files** (79 attached; 40 passages, plus one model
answer over the location limit): **11 PDFs where `detect/doctext.pdf_text` found no text on any page** (*it may be
scanned images, or text drawn in a form Sightline does not read*) and **2 whose fonts map glyphs to no characters**.
D30 (Tier A, ACD 3–4) reports `pdf_without_a_text_layer` on **6 of the 11**. Its probe (`detect/documents.py`) looks for
the objects a text layer is drawn with and finds them in the other 5, which still give no text. It reports neither of
the 2 font files on that count. So for **7 of 13 files the report says nothing about their text**. The row passes
record them as *not read*, which stays true: never *nothing found*.
*Why it matters:* a file whose text cannot be recovered may also be unusable with a screen reader. But Sightline's
failure to extract text is a heuristic, not a test of assistive technology: an extractor's limit, a vector-drawn
heading and a scanned page all look alike to it. **A heuristic absence is not a conclusive claim** (AGENTS.md), and
SPEC's *Silent under-detection* is the opposite risk: 7 files about which the report is silent.
*Decision needed:* what a file the row passes could not read becomes on the report and the review screen. (a) A
**Tier C question** on D30's rows (*Sightline could not read text from this file; check whether it is a scanned image
or uses fonts without a text mapping*), naming the file and the extractor's reason, never priced as a fix. (b) Make
D30's probe agree with the extractor, so a PDF with no extractable text counts as `pdf_without_a_text_layer` (Tier A).
That turns an extractor's limit into a definite claim, so it would need the probe's disagreements measured first. (c)
Leave it as now: listed per row as *not read*, absent from the report. *Before any build, measure:* across the batch's
reviewed courses, in place and counts only, the files the extractor read no text from, by reason, against D30's
verdict on each. Shares the cause: none (item 95 surfaced it; D30's probe and `pdf_text` answer different questions).
*Decided 2026-12-23 (operator, interactive; "Ask the reviewer"):* **(a)**, a Tier C question on D30's rows naming the
file and the extractor's reason, never priced as a fix. The measurement runs first. The wording never claims the
file is inaccessible: it says what Sightline could not do and what to check. A file D30 already reports is not asked
about twice.
*Measured 2026-12-23* (`measurements/106-unread-files/`; run `a81bbbf4`, its 11 reviewed courses, 366 PDF and Word files,
read in place, counts only). The run's own records and a re-read of every file agree cell for cell. No text was read from
105 files. **68 were never acquired** (two courses with no file bytes), and D30 already records each as not read. Of the
**37 acquired PDFs**, D30 reports `pdf_without_a_text_layer` on **19** and says nothing about the text of **18**: 13 whose
fonts map glyphs to no characters (all 13 of that reason) and 5 where no text was found (of 24). The 18 are in 3 of the
11 courses. The premise holds.
*Built (PR #127).* A check's result can carry **questions**, apart from its findings; D30 asks one per PDF its probe
accepts and the extractor reads no text from. They render in the Tier C register under D30's rows (RSI 7, ACD 3, ACD 4)
in the PDF, the workbook and the review screen, each naming the file, the reason and what to check, with its link.
*Readings taken:* (1) An open question keeps a row from reading Sufficiently Present: with no observation recorded the row
stays at No Response and says why. The rule was already that a clean check leaves nothing unaccounted for. (2) A pack
that prints the section compactly prints each question in full, since a count would not name the file. (3) The evidence
summary's prompt is unchanged, so the model is not told of the questions: that would be a prompt change, judged on the
frozen sets (89). (4) D30 and D48 now share one read of each file's words, because reading them is most of the detect
stage's time on a course with many PDFs. *Evidence:* on the same 11 courses the branch asks about exactly the 18 and
about none D30 reports. `tests/test_unread_files.py` (17). Suite 2,907 → 2,924 passed
(item 93's chance failure met once in it, and passed on a rerun). Review screen QA'd at 1400 and
390 px. A review made before this build shows no question until the course is run again.

**105 · READY (filed 2026-12-21 by the operator, interactive; diagnosed and decided the same day). Item 97's check refuses three summary
drafts in four on a real course.** The first course of the 11-course RSI batch on `v0.3.0` (run `a81bbbf4`, pilot
course 1) drafted 16 summaries and **4 passed the check; 12 were refused**, against item 97's measurement of 9 passed
and 1 refused. The refusal codes, as logged (`summary_refused`; a draft can carry several): `number` 7, `long` 4,
`id_in_text` 4, `register` 3, `other_place` 2, `quote` 1. A refused draft loses no evidence: the review screen asks the
reviewer for the text, and item 99's course report prints the reviewer's comment alone. But at this rate the
reviewer writes most summaries by hand, which is the work 97 and 99 meant to save. The same course on `v0.3.0` ran in
40 min 26 s (311 model calls; the summarize stage 16 calls, about 7 minutes).
*Measure, on the batch's reviewed courses, read in place* (`docker exec`, counts and codes only, nothing copied out;
the drafts and their refusals are in each review file, so no model call is needed): per course and per row, drafts
made, passed and refused, and the count of each code. Then, by hand on a sample of refused drafts the operator reads
on the review screen, sort each refusal into **a draft that is wrong** (the check did its job) and **a draft that is
right but refused** (for example a figure stated in the evidence in another form, a number in a title not marked as a
verbatim span, or a correct draft just over `SUMMARY_MAX`). Report both per code. *Outcome:* a READY item for whichever
side the refusals fall on (the drafting prompt, or one named rule in `summary/check.py`), judged on the frozen prompt
sets (89) as any prompt change is; or closed if the refusals are the check working. Never by loosening the check
until a refused draft is shown to be right: what it refuses is what would reach faculty unchecked (SPEC §01).
*Diagnosed (2026-12-21), pilot courses 1 and 2 of run `a81bbbf4`, refusal notes read in place (codes and the check's
recorded values; nothing copied out).* Course 2 drafted 16 and refused 13. The two courses' 25 refused drafts carry **160
refusal notes**: `id_in_text` 105, `number` 22, `quote` 10, `register` 9, `long` 8, `other_place` 6. Sorted by cause:
(1) **The model writes the digest's source ids (P1, P2, C1 …) in its sentences**, as lists (*including P1, P2, P3 and
P4*) and as names (*In P2, passages state …*), though `summary/draft.py`'s prompt already says *Do not write the ids
in the sentence itself*. This is the largest cause and a draft fault: the check is right to refuse it. (2) **The figure
check misreads punctuation**: `_FIGURE` keeps a trailing comma, so *CLO 4, CLO 5* records `4,`, which the evidence never
states; and one draft whose figures read 186, 0 and 72 was refused on `86`, cause not yet found. (3) **Numbers inside
names** (*CLO 4*, *Mini Analysis 1*) are read as figures where the name is not a verbatim span. (4) **The quote check
fails on punctuation inside the closing mark** (*"… course content,"*) and on quotes copied up to the digest's own cut
mark (`QUOTE_SHOWN`), and a quote that fails is then not masked, so the course's own words (*must*, *need to*, *grade*)
fail the register lint as the model's: most `register` notes follow a failed quote. (5) `long` (over `SUMMARY_MAX`) is
the model's. (6) `other_place` (*the Syllabus*, *Grades*) is not yet sorted.
*Decided (operator, 2026-12-21):* **the ids are fixed in the prompt**, not by turning ids written in text into links.
Since the rule is already stated and ignored, restating it is not the fix: change how the digest presents its sources
so the model has a name to write and no id to copy (for example each place listed by its title, with its id kept
apart, the rule placed beside the JSON example with a sentence that names a page by title, and the rule repeated after
the evidence). **The check's own misreadings (2)–(4) are fixed in the check**, none of them by admitting anything it
refuses today on purpose: a figure is compared without trailing punctuation; a number counts as part of a name only
where that name appears verbatim in the evidence; a quote is matched without the punctuation inside its closing mark,
and a quote that stops at the digest's cut mark is matched as a prefix of the shown text. `register` is re-read only
after the quote fix, as most of it follows a failed quote.
*Acceptance:* the check fixes each fail first on origin/main with a test from synthetic text; the prompt change keeps
item 97's tests; the check, run again over the stored drafts of the batch's reviewed courses in place (no model call;
counts only), reports refusals per code before and after, and drafts refused before that pass after. The prompt's
effect is measured with a committed harness on the frozen summary evidence (item 97's
`measurements/97-evidence-summary/`) against the model host **by the operator, when the host is quiet**: refused
drafts and `id_in_text` per draft, before and after, beside two runs of the old prompt.
*Built (PR #123), DONE.* **Prompt** (`summary/draft.py`, `summary/digest.py`): every evidence line names its places
by title (a check's top items, a passage group's places, a located item's place) and ends with the ids it may be
cited by, under a `[sources: …]` label named as the answer's field; the list of places gives each title and kind
first and its id after (`- Syllabus (syllabus); id P1`, `digest.place_line`); the system prompt says to name an item
by its title and puts the rule beside the JSON example, whose sentence names a page by its title (*The Course
Schedule page lists …*); and `draft.user_turn` repeats the rule after the evidence with the digest's own first title
and id (*write each place by its title (for example Syllabus), never by its id (P1)*). The `sources` field and every
id the check reads are unchanged. Item 98's brief embeds the digest and lists its other items in the same form.
**Check** (`summary/check.py`): (1) a figure ends at its digits, thousands commas only before three digits, so *CLO 4,*
records `4` and *3,4* is two figures, not 34; (2) a number is part of a name, and not a figure, where the capitalised
words directly before it (up to four, never the sentence's first word alone) with the number stand verbatim, as whole
words, in a place's title or a verified quote (case and spacing folded as item 10 folds a quote): *CLO 4* where a
quote holds *CLO 4* passes, *CLO 7* the evidence does not hold is refused, and *4 passages* is a count; (3) a quote is
matched without one mark of punctuation inside its closing quotation mark (never an ellipsis, which stays refused),
and a quote that stops at `[cut]` (`digest.CUT_MARK`) is matched when its words end the words the digest showed
before the mark; (4) **the `86`:** the RSI pack's criterion codes are bare numbers, and the check masked the row's code
as course words wherever its characters stood, so on RSI 1 the `1` of `186` was masked and `86` was refused. The code
is now course words only as whole words, and a code of digits only after the word *criterion*; titles likewise only
as whole words (*Week 1* no longer masks the start of *Week 12*). `id_in_text` is unchanged and still a refusal.
*Readings taken, open to the operator:* (a) the diagnosis's "`_FIGURE` keeps a trailing comma, so *CLO 4, CLO 5*
records `4,`" was the recorded value only: the comparison already dropped the comma (`int("4")`), so those refusals
were the name rule's (3), now fixed; the comma fix changes the recorded value and digit-comma-digit runs. (b) (4)
and the whole-word titles are **stricter** than before: a bare figure equal to an RSI code was never checked, and is
now. (c) `register`, re-read after the quote fix: a matched quote is masked, so the course's own *must*, *need to* and
*grade* inside it are no longer read as the model's; the model's own still are (tested). No other change to it.
`other_place` was not sorted further. (d) `DIGEST_VERSION` is 2 (the digest's docstring rule: how it is written
changed), so **a summary drafted before this build reads as stale on the review screen** and is not shown; the
reviewer's saved text is untouched, and a re-run drafts again. (e) Item 98's suggestion check shares the figure,
quote and whole-word helpers, so it gains (1), (3) and (4); not the name rule, which this entry scoped to summaries.
*Evidence:* `tests/test_summary_refusals.py` (14, synthetic text): 10 fail on origin/main (each check fix, the
digest's titles, the rule after the evidence); 4 pass on both, as they must (a clean draft, and an id written in a
sentence three ways, still refused). Item 97's tests pass; their fake hosts read the new place line (two regexes, one
in 98's tests, and 98's one place-line assertion). Suite on an extract of origin/main 2,877 passed, 5 skipped
(serial); on the branch 2,892 passed, 4 skipped (`-n 6`). *Harnesses* (`measurements/105-summary-refusals/`, commands
in its README): (a) `recheck.py` re-runs the check old (item 105's four changes put back) and new over a run's stored
drafts, no model, counts only (`assert_counts_only`), with a self-test that old reproduces every recorded note and
that old and new read a planted quote apart and both refuse a planted id (mutations of each stop it). **Run on the
synthetic sample only** (item 97's 7 stored drafts): recorded, old and new each 1 refused, `id_in_text` 3, 0 drafts
moved, 0 differing from the record; it proves the harness, not the fix. (b) `redraft.py` drafts the sample's 55
criteria with item 97's prompt (frozen, proven by hash against origin/main) twice and the new prompt once, judged by
the same check, reporting refused and `id_in_text` per draft; its self-test passes without a host. **Not run, the
operator's when the host is quiet** (the RSI batch held the one slot): (a) on the batch's reviewed courses (run
`a81bbbf4`), in place or in a candidate image with the volume read-only; and (b) on the model host.

**95 · READY (decided 2026-12-17, operator, interactive; narrowed the same day). The row passes never read PDF
or Word files.** On ENGL 4870, the syllabus is a Word file and no row read it (94). *Decided:* the text of **PDF and
Word** files, from the extraction item 26 already does (no model call to read them), becomes a passage source for
the rows whose scope (100) includes documents. A **keyword filter** chooses which files reach a row: a file is sent
only if its name or text matches that row's terms. The terms are drawn from the row's criterion text, guidance (87)
and checklist questions (86), and fixed in the pack map, reviewed like 86's and 87's drafts. A file the filter skips
is recorded as *not asked: no term matched*, never as *nothing found*. Built directly (operator); the same PR runs the
synthetic prompt set, and the first pilot-set run with documents records quotes kept and lost. A row that loses quotes
gets terms added or `filter: false`. Other file formats are not in scope.
*Acceptance:* a `.docx` syllabus reaches the rows that read the syllabus; a file matching no term is listed as not
asked on the review screen; calls per course before and after on the sample course.
*Built (PR #112).* **The operator waived the review of the drafted keyword terms on 2026-12-17 and approved them in
advance**, in place of this entry's "reviewed like 86's and 87's drafts"; the PR lists every drafted term so they can
be revisited. A routed row's mapping entry carries `documents: {terms, filter}` (`rubric/pack.py` `DocumentTerms`,
schema, mapping, importer; packs rebuilt); both shipped packs give every routed row terms, and the suite fails when a
routed row has none. The match rule is `sightline.extract.terms` (whole words, case folded, plural `s`/`es`, `term*`
as a prefix, phrases in order, non-alphanumeric runs as spaces; no model). `ExtractionRequest.terms`; the corpus sends
a file only where a term matches its name or text, reads each file once a course (`extract.base.file_text`), and
records a skipped file on `ExtractorResult.not_asked` with *no term matched*; a file whose text cannot be read is
named unreadable whatever its name. The row's sentence is `B.files_not_asked` (every variant says *no term matched*),
on the review screen, PDF and workbook; `settle` notes the files a priced locating row's pass did not read. A row of
an uploaded pack with no `documents` reads no files unless it binds a locating capability (item 94, unchanged). The
terms never reach a prompt and stay out of the bindings fingerprint. *Readings taken:* item 100 is not built, so
every routed row reads files, filtered (the entry's "rows whose scope includes documents" read as every routed row,
as item 94's entry says 95 widens it); the 3.1.3 rows (no guidance, no checklist) were drafted from their criterion
text alone, and rows of the same text in both packs carry the same terms. *Evidence:* `tests/test_row_documents.py`
(16; on origin/main the module does not collect). Sample course (`measurements/95-documents/calls.py`, no model):
the bundle has no bytes, so 165 and 690 calls are unchanged; with synthetic text for its three files, RSI 168 → 183
and 3.1.3 696 → 726. The synthetic prompt set passes (CI; the terms change no prompt). *Pilot* (`pilot_documents.py`,
`pilot.json`, counts only; 2026-12-18, `qwen4:35b-a3b-q4_K_M`, no run active): 21 document passages from 16 files of
the 8 pilot-set courses (rule `docs-1`, a hash of identifiers), each asked of the 11 RSI rows with the filter off,
231 calls. The drafted terms send 162 of 231 pairs; **185 quotes kept, 25 lost**: RSI 2 (4 lost, 0 kept), 13 (2),
15 (11) and 18 (8 lost, 0 kept). By this entry's rule those four rows and their 3.1.3 copies (COAL 5, ENIN 3, ENIN 7,
ASFE 4) ship `filter: false`, their drafted terms kept beside it; the other seven lost none on 21 passages. 3.1.3's
other rows were not measured. Review screen QA'd at 1400 and 390 px. Suite 2,663 → 2,680 passed.

**96 · READY (decided 2026-12-17, operator, interactive). One colour for the course, from the reviewer's ratings
only.** The faculty report (99) carries **red, yellow or green**, computed only from the ratings the reviewer
recorded (Q2), never from the proposals or the effort estimates. *Rule (proportional, so it serves 18-row RSI and
68-row 3.1.3 alike):* the denominator is the rated criteria. A criterion is excluded only where **the reviewer
recorded** Not Applicable (decided 2026-12-17, operator); a proposal of Not Applicable the reviewer has not rated
excludes nothing. **Red** if Major Revision is
≥ 15 % of them; else **yellow** if any is Major Revision or Moderate Revision and Major together are ≥ 20 %; else
**green**. The thresholds are constants in one place, and the report prints the counts the colour came from beside
it (*3 of 17 rated criteria at Major Revision*), so the colour can be checked by hand. Not computed while any
criterion is unrated; export is refused then (99). **Not Applicable carries a warning:** the review screen flags every
row proposed or rated Not Applicable, and the report's colour block names each criterion the reviewer excluded as
Not Applicable, so an exclusion is never silent. **Shown as a stoplight** (decided 2026-12-17, operator): three lamps,
the lit one carrying its word (*Red*, *Yellow*, *Green*) so the colour is never the only signal (RSI 9's own rule);
in print and on screen, light and dark palettes, checked for contrast. **This overrides SPEC §07's and §11's rule that no course-level
figure is computed, for this one figure only** (operator). No hours are summed, and no colour is drawn from a
proposal. *Acceptance:* unit tests at each boundary for 18 and 68 rows; N/A excluded; the colour is absent from the
workbook and from any proposal-only surface; the register lint allows the colour words only in the report's colour
block.
*Built (PR #116), DONE.* `sightline.rubric.colour.course_colour(criteria, ratings)` is the one function; its
thresholds are `RED_MAJOR_SHARE` (15/100) and `YELLOW_MODERATE_MAJOR_SHARE` (20/100) beside it, compared as exact
fractions. It is handed only `reviewer_ratings`, so a proposal cannot reach it. The review index opens with the
colour block (`ReviewScreen.colour_block`): three lamps, only the lit one carrying its word (*Red*, *Yellow*,
*Green*); the counts (*2 of 66 rated criteria at Major Revision; 5 at Moderate Revision*); the criteria the reviewer
recorded Not Applicable, named, or a line saying there are none; the rule in words. While a criterion is unrated,
the block shows no lamp and lists the unrated criteria. Every row proposed or recorded Not Applicable carries a
warning (`review_na_proposed`, `review_na_recorded`). The lamp palettes are tokens in `docs/tokens.css` (light,
and both dark blocks). `register.yaml`'s `colour` list (red, yellow, green, amber, stoplight, traffic light) is
read in every bank entry except the three lamp labels, `formats.colour_rule` and `fixes.D26`, whose how-to quotes
"the items in red" as course wording to rewrite. *Readings taken, open to the operator:* a recorded **No
Response** is a recorded rating, so it counts among the rated criteria at neither band; a course with every
criterion recorded Not Applicable gets no colour, and the block says why; the two threshold figures in the rule
line are put in as spans, so the aggregate rule still reads every word around them. Item 16's index test no
longer finds a percentage anywhere on the page *outside the colour block*. *Evidence:* `tests/test_course_colour.py`
(62; on origin/main the module does not collect). Every boundary at 18 (RSI) and 68 (3.1.3) rows, the exact 15 %
and 20 % hits included (60 counted of 68: 9 Major red, 8 yellow; 12 Moderate yellow, 11 green). A proposed Not
Applicable excludes nothing; a reviewer's does. Unrated gives no colour. On the app over the sample (33 rows
proposed Minor), the reviewer's Sufficiently Present everywhere reads green. The workbook's colour-word cells are
the same with and without a red course's ratings. A planted colour word outside the block fails the bank load.
Every lamp passes the contrast check in every palette (word ≥ 4.5:1, edge ≥ 3:1). Review index and category page
QA'd at 1400 and 390 px, light and dark, with `scrollWidth == innerWidth` on every shot. Suite 2,741 → 2,804
passed.

**97 · READY (decided 2026-12-17, operator, interactive). The review screen is "a Charles Dickens novel".** Each
criterion lists every verified passage group and every observation, hundreds on a real course. *Decided:* (1) **At
run time, one model call per criterion** (about 18 for RSI, 68 for 3.1.3) drafts a **thorough but concise summary of
what was located**: two to four sentences, written from that criterion's verified quotes and computed counts, and
only from them. Every claim must name the place it comes from. The summary is checked in code: every place it names
exists in the evidence, and a sentence with no matching evidence is refused, and the row then shows the templated
count line instead. (2) **Computed findings are condensed without a model:** one line per check, with its count and
the top three items by count (*38 images without alt text across 12 pages; Module 3 holds 21*). (3) **Review screen
layout:** the summary and the count lines are visible, and **one expander holds up to five examples** (the
most-repeated passage groups first, each with its links). The screen holds no full list; the full evidence lives in
the workbook and in the evidence PDF (99). (4) The summary is labelled as drafted by the model, and the reviewer can
edit it; the edited text is what the faculty report prints. **This overrides SPEC §01's "the model writes no prose
anywhere" for this summary** (operator); it is evidence-bound prose, never a rating, and the register lint reads it.
*Acceptance:* the sample review's screen height for one routed row is cut (measured before and after); a planted
summary sentence naming a place not in the evidence is refused; the condensed computed line matches the counts; desktop
and mobile screenshots reviewed.
*Built (PR #117), DONE.* `sightline.summary` (`digest`, `check`, `draft`, `shown`), `sightline.rubric.condense`,
the *summarize* stage (`batch.stages.Stage.SUMMARIZE`, after extract and before score) with its step on the run page
(`batch.steps.SummarySteps`), the review file's `summaries` key, `RunStore.record_summary_edit` and the `summary_edits`
table (append-only, with the display name and the signed-in subject), the `/review/{course}/summary` route, and the
PDF's `report_summary_saved` line. SPEC §01 and §08 carry *As built (item 97)* notes, and §04's table the stage.
**The digest** is what the model may use: each check's counts and top items under a `C` id, the row pass's counts and
its eight most repeated passage groups, located items, and every place under a `P` id. **The check** refuses the whole
draft when a sentence cites nothing or an id the digest does not hold, names a Canvas item of the course the evidence
does not hold, states a figure the evidence does not (digits or a number word from two to twenty), puts in quotation
marks words no verified quote holds (item 10's match), uses one of the instrument's rating words, writes an id into its
words, or breaks the register lint (register B's lists plus a new `summary` list of verdict, praise and recommendation
words); or when it is not two to four sentences or runs past 1,200 characters. **The screen checks a stored draft
again** against the digest rebuilt from the same review file, and does not show one whose evidence now reads
differently. Kept answers (item 80) apply; a parsed answer is kept, refused or not, since the check is code.
*Readings taken beyond the words above:* (1) the stage settles the rows first (item 94's `settle`, idempotent), so a
draft is made from the evidence the review file holds; (2) a criterion with nothing located or counted costs no call
and says so; (3) the reviewer's saved text is their own words, shown and printed verbatim and not linted, as a rating's
note is; (4) *per subject* is read as item 44 reads it for ratings: each save records the signed-in subject beside the
display name, and the latest save for a criterion is the text, whoever saved it; (5) until 99 builds the course
report, the one PDF prints the saved text with each criterion, in full or compact, labelled *as saved by the
reviewer*, and nothing where nobody saved one (the committed sample does not move for it); (6) after the passage
groups, the examples take located items and then observations, the item holding the most first; (7) the edit form sits
in its own collapsed control beside the summary; (8) **a row's checklist (item 86) is still listed in full**, because
the workbook's Checklist cell names the review screen for the lines it cannot hold; condensing it waits for 99 to give
those lines a home; (9) the PDF's pointer line named the review screen as listing every group, which is no longer
true, so it names the workbook alone, and the sample PDF was re-rendered in the dev image (only that line moved).
*Evidence* (`measurements/97-evidence-summary/`): the sample review's ENIN 7 row, expanders closed, went from
**3,569 to 1,376 px at 1400 px and from 5,501 to 2,149 px at 390 px** (61% both; 91 text lines to 25), with
`scrollWidth <= innerWidth` at both; screenshots reviewed at both widths in the drafted, refused, saved and expanded
states. On the local model host (`qwen4:35b-a3b-q4_K_M`, thinking on), 10 of the sample review's 55 criteria with
evidence were drafted: **9 passed the check and 1 was refused** (ids written into a sentence), median 65.9 s a call.
At that pace the stage adds about a minute per criterion with evidence to a course's run (about 18 minutes on an RSI
review, about an hour on the sample course through 3.1.3). The tests (`tests/test_evidence_summary.py`) plant a
place not in the evidence twice (an unknown id; a course title the evidence does not hold) and every other refusal,
prove each `summary` word fires and a quoted course passage does not, check the condensed line against a naive count
on a planted 21/10/4/2 check, run the stage through the pipeline with a fake model, persist two saves (the second by a
signed-in subject) and read the latest in the exported PDF, and cap every row of the sample review at five examples.

**98 · READY (decided 2026-12-17, operator, interactive); after 97. Concrete revision suggestions, drafted when a
rating is saved.** When the reviewer records a rating (and comment) on a criterion, a job is queued against the model
host. It drafts **one to three concrete, actionable suggestions** from that criterion's summary (97), its evidence,
the reviewer's rating and the comment. For a criterion rated Sufficiently Present, it drafts **at most one optional
enhancement**, labelled optional. Suggestions name the Canvas items they concern. They appear on the review screen as
drafts the reviewer accepts, edits or deletes, and **only accepted text reaches the faculty report**. A rating
changed later marks its drafts stale and queues a fresh draft. The queue runs behind an active batch, never beside
it, and a draft that is still pending says so. **This overrides SPEC §01's rule that no machine-written line says how
to fix a course**, for approved suggestions only (operator). Item 91's fixed how-tos stay as they are, in the
evidence report. *Acceptance:* a saved rating produces a draft (fake model in tests); edit, accept and delete
persist per subject; a stale draft is never exported; a criterion with no accepted suggestion prints none.
*Built (PR #118), DONE.* `sightline.suggest` (`brief`, `draft`, `queue`), the `suggestion_jobs` (the queue, updated
in place), `suggestions` and `suggestion_actions` (append-only, with the display name and the signed-in subject)
tables, the `/review/{course}/suggestion` route (accept, edit, delete; CSRF like every form), the review screen's
*Revision suggestions* panel, the register lint's `suggestion` list, and the PDF's `report_suggestion` lines. SPEC §01,
§08 and §09 carry *As built (item 98)* notes. **The brief** is item 97's evidence digest plus up to 30 other Canvas
items the review file names (so a suggestion to add something has somewhere to put it), the summary (the reviewer's
saved text, else the checked draft), the rating in the instrument's word and the comment. **The check** refuses a
draft with the wrong count for the rating, a suggestion over 400 characters, citing no id or an unknown one, not
naming in its words an item it cites, writing an id into its words, stating a figure the evidence, comment and summary
do not, quoting words no verified quote or the reviewer's words hold, using a rating word, or breaking the
`suggestion` list (judgement and praise of the criterion, the course or its author; a suggestion recommends, so
register B's grading list and the colour words do not apply). **The queue** takes a job only when nothing is ahead of
the run queue, no run is queued and bindings are not proposed; while its one call is in flight a Start is queued
behind it; a restart puts a `running` job back; an older job of a criterion with a newer one is superseded with no
call. *Readings taken beyond the words above:* (1) no draft for Not Applicable; (2) a first or changed rating queues
a draft, and the same rating again does only after a failed or refused draft (that is how a reviewer asks again);
(3) "per subject" as for 97: each action records the signed-in subject beside the display name, and the latest action
is the suggestion's state; an edit accepts the edited text, and an accepted suggestion can still be edited or
deleted; (4) stale suggestions are listed collapsed, with no controls, and a post acting on one is refused (409);
(5) until 99 builds the course report, the one PDF prints each accepted suggestion with its criterion, labelled
*accepted by the reviewer* (or *Optional enhancement*), and the committed sample does not move; the workbook does not
change. *Evidence* (`measurements/98-revision-suggestions/`): on the local model host (`qwen4:35b-a3b-q4_K_M`,
thinking on), 8 drafts on the synthetic sample review (6 criteria at Minor Revision, 2 at Sufficiently Present):
**7 passed the check, 1 was refused** (ids written into the text), median 70.6 s a call (max 79.5); every Minor draft
held two or three suggestions and every Sufficiently Present draft one. Screenshots reviewed at 1400 and 390 px, light
and dark, in the drafted, accepted, edited, stale, optional, pending and refused states, with `scrollWidth ==
innerWidth`; review caught the *Concerns* links in the browser's default blue in dark mode, fixed. The tests
(`tests/test_revision_suggestions.py`, fake model) cover each of the acceptance lines above, every refusal, the CSRF
refusal of a tokenless post, the queue waiting while blocked and a run queuing while a draft is in flight.

**99 · READY (decided 2026-12-17, operator, interactive); after 96, 97 and 98. The report is 56 pages and about 22,400
words.** That is ENGL 4870's PDF; its action plan alone runs about 1,570 extracted lines. *Decided:* export produces
**two PDFs**. (1) **The course report**, short and addressed to the **faculty member**. It holds the course, the
rubric and the colour (96) with its counts. For each criterion, one compact entry: the automated proposal, the
reviewer's rating, the reviewer's comment and the approved summary (97). Then **a summary of revisions**: the
accepted suggestions (98), in the instrument's priority and then the reviewer's band. Then the criteria rated
Sufficiently Present as strengths, with any accepted optional enhancement. It carries no methodology preamble, no
tier, coverage, near-boundary or effort-hours vocabulary, and no quote lists. (2) **The evidence report**, which is
today's PDF for the designer, unchanged apart from its title. The workbook does not change. **Export is refused
until every criterion has the reviewer's rating**, and the refusal lists the unrated ones. A criterion with no
approved summary prints the reviewer's comment alone. *Acceptance:* the sample course's course report fits **4 pages
for RSI** (confirmed by the operator 2026-12-17); every word not quoted from the reviewer or approved by them is the bank's
and linted; the evidence PDF is byte-identical to today's apart from its title block; SPEC §08's *Two artifacts*
rewritten.

*Built (PR #119), DONE.* `sightline.report.course` (`build_course_report`, `unrated_criteria`,
`UnratedCriteriaError`), `report/templates/course.html` and `report/course.css`, `pdf.to_course_pdf`, and
`export_course` writing `course-report.pdf`, `evidence-report.pdf` and `review.xlsx`, refusing first while
`unrated_criteria` names any (the CLI and the review screen print it: *Nothing was exported: 2 criteria have no rating
recorded by the reviewer: 4, 16. …*). The course report, in order: the course, the rubric and the colour block (item
96's bank entries, its own intro); criterion by criterion under the category titles, each with code and text, the
automated proposal, the reviewer's rating, comment and approved summary; the summary of revisions; strengths. A new
`course_report` list in `register.yaml` names every bank entry the course report prints, its own and the shared ones,
and refuses tier, coverage, boundary, threshold, band, hours, effort, estimate, quote, passage, located, workbook,
model, method and Sightline in them at load; the build refuses an entry the list does not name. The course report's
own entries also join the `praise` list, except the *Strengths* heading (the operator's word). The evidence report is
the PDF before with *Evidence report* above the course name and in its title (`evidence_report_title`); the review
screen keeps `report_title`. `examples/sample-report/report.pdf` became `evidence-report.pdf`, re-rendered in the dev
image; `scripts/sample_report_inside.py` now renders the evidence report and workbook from the review file (an export
is refused for the unrated sample), not re-run end to end because that needs a model run and replaces `review.json`.
SPEC §08 *Two artifacts* rewritten, §09's export rule amended; README *The two PDF reports*.
*Readings taken, open to the operator:* (1) the comment is the note recorded with the reviewer's latest rating; (2)
an approved summary is the reviewer's saved text (`approved_summaries`); (3) a Tier C row's proposal reads *None: this
criterion is the reviewer's call*; (4) optional enhancements print only under Strengths, never in the summary of
revisions; (5) an empty summary of revisions or strengths prints one line saying so; (6) "unchanged apart from its
title" read literally: the evidence report still prints 97's saved summary and 98's accepted suggestions, and its
*what this document is* still says it can be shared with the instructor; (7) the course report links only the
course; (8) the sample has no committed course report, since it records no rating.
*Evidence* (`tests/test_course_report.py`, 23; the module does not import on origin/main). **Pages:** the synthetic
sample's RSI review (the suite's stand-in review), every criterion rated (yellow: 1 Major, 2 Moderate, 12 Minor, 3
Sufficiently Present), a comment on each criterion below Sufficiently Present (about 130 characters), an approved
summary on each of the 14 criteria with evidence at item 97's measured median (595 characters, from
`measurements/97-evidence-summary/drafts.json`), one accepted suggestion per criterion needing revision at item 98's
median (224, from `measurements/98-revision-suggestions/drafts.json`) and one optional enhancement per Sufficiently
Present criterion: **4 pages** at 8.5 pt (page 4 about 80 % full). At the same sizes, **two accepted suggestions per
criterion run to 5 pages, three to 5**; texts rounded up to whole sentences (about 8 % longer) with one suggestion
also give 5. So the operator's 4-page bar holds at the medians with one accepted suggestion per criterion, and a
heavier review runs to five; tried and rejected: two columns (entries that cannot split left gaps, 6 pages). **Evidence
report:** in the dev image the committed sample is 30 pages before and after, links identical, the one text
difference the *EVIDENCE REPORT* line on page 1; the HTML outside its title block hashes the same on origin/main and
the branch for the sample and for the rated RSI review with summaries and suggestions (pinned in the test, with a
check that fires both ways). **Refusal:** an unrated criterion refuses the CLI and the route, nothing written. **Words:**
every word on the course report's pages is a model piece; every bank entry it prints is in the list; planted *hours*,
*tier*, *Quoted* and *coverage* each fail the bank load; no verified quote and no line of the evidence report's
preamble is printed. **Workbook:** the export's bytes equal `build_workbook` from the same review and ratings;
`workbook.py` untouched. Review screen's export control QA'd at 1400 and 390 px, light and dark, unrated, refused (68
criteria named) and written (three files), `scrollWidth == innerWidth` on every shot. Existing export tests now rate
every criterion first (`tests/export_helpers.py`).

**100 · READY (decided 2026-12-17, operator, interactive). Every routed row asks every item.** On ENGL 4870, 11
routed RSI rows each asked all 142 items: syllabus, 90 pages, 19 assignments, 5 quizzes and 27 announcements, for
1,529 calls, about five hours on the shared host. *Decided:* each routed row's pack map entry gains a **scope**: the
item kinds and module positions its evidence lives in. The row pass asks only passages inside it. *Drafted scopes, for
the operator's approval in the PR:* RSI 1, the syllabus, documents (95) and each module's overview page. RSI 2 and 18,
assignments, quizzes and discussions. RSI 3 and 14, the syllabus, documents and the first (start-here) module. RSI 4,
the course home page and each module's first or overview item. RSI 12, the syllabus, the first module and
announcements. RSI 13, discussions and the first module. RSI 15, 16 and 17, assignments, quizzes and discussions.
3.1.3's routed rows are scoped the same way, by the same reading of their text. An unscoped row keeps today's
behaviour. **Every statement that nothing was found names the scope searched** (*… in the syllabus, 2 documents and
15 module overview pages*). Out of scope is never reported as absent. *Acceptance:* calls on the sample course before
and after, and an estimate from the ENGL 4870 call log (about 1,529 → about 250); the synthetic prompt set passes; a
planted passage outside a row's scope is not asked, and the row's statement names its scope.
*Built (PR #113).* **The operator waived the review of the drafted scopes on 2026-12-17 and approved them in
advance**, in place of this entry's "for the operator's approval in the PR"; the PR lists every drafted value so they
can be revisited. A routed row's mapping entry carries `scope: {kinds, positions}` (`rubric/pack.py` `Scope`, schema,
mapping, importer; packs rebuilt); an unknown kind or position is refused at load, by name. `sightline.extract.scope`
places each item: `course_home` is the front page (and the syllabus where it is the home view); `first_module` every
item of the lowest-positioned module that points at an item of the course; `module_overview` each module's first such
item and any whose title reads as an overview by D03's own words; the `syllabus` kind also takes in a Word or PDF file
named as one. The corpus yields only in-scope passages; an out-of-scope item is not opened, counted or listed, and
item 95's terms still choose among the files inside the scope. `ExtractorResult.scope` counts what each part held
(zeros included); the extract statement, the row's evidence sentence, a checklist question with no quote
(`B.checklist_none_scoped`), a scope that held nothing (`B.quotes_nothing_in_scope`, `C.question_nothing_in_scope`:
*items outside it were not searched*) and `settle`'s note all name it, and `register.yaml` requires *this row's scope*
in every variant. An unscoped row prompts byte for byte as before and serializes without the key; the prompt sets carry
no scope, so the synthetic set is unchanged. SPEC §06 *Each routed row reads its scope*; RUBRIC-PACKS `scope`.
*Drafts:* the RSI rows as above; 3.1.3's rows of the same text carry the same scope, 28 more drafted from their own
text, and COAL 4, COAL 6, COAL 7, OREP 1, OREP 2, ENIN 11 and MOB 9 (evidence spread across the course) carry none.
*Evidence:* `tests/test_row_scope.py` (22; on origin/main the module does not collect). `measurements/100-row-scopes/`
(no model, counts only, self-test both ways on every course): sample course **RSI 165 → 51, 3.1.3 690 → 284**; the
pilot's 9 cached courses (read-only, from an image of this branch), RSI, 20,366 → 4,251 passages; the course matching
this entry's ENGL 4870 composition, bodies only with item 81's sharing, **1,529 → 196** (with the files item 95 now
sends, 2,999 → 557). Review screen QA'd at 1400 and 390 px. *Not measured, open to the operator:* quotes lost. Item
95's pilot found 146 of its 210 quotes in Word and PDF files on rows whose drafted scope names no `document` (RSI 2,
4, 12, 13, 15, 16, 17 and 18), which now read a file only where it is named a syllabus or sits at one of their
positions; adding `document` to a row's kinds restores them.

**101 · READY (decided 2026-12-17, operator, interactive); after 100. A presence row asks past the point of having
an answer.** RSI 1 verified 257 quotes in 66 items, and the review screen now shows five examples (97). *Decided:*
rows whose criterion asks whether something is **present**, as distinct from every assessment having it, carry
`stop_after: 5` in the pack map. Drafted for RSI 1, 3, 4, 12 and 14, and for 3.1.3's equivalents, for the operator's
approval in the PR. The row pass asks its scope's passages in a fixed likely-first order (syllabus, documents, the
first module, module overview pages, then course order). It stops once quotes are verified in five distinct places.
Where a row is per module (RSI 4), the stop applies per module. The record says *stopped after evidence in 5 places;
N passages not asked*, and the review screen and evidence report say so. It never says that nothing else exists. Rows
that must check every item (RSI 2, 11, 17, 18) carry no stop. *Acceptance:* a fake-model test stops at the fifth
place; a per-module row stops per module; the not-asked count is visible; calls before and after on the sample course.
*Built (PR #114).* **The operator waived the review of the drafted stops on 2026-12-17 and approved them in
advance**, in place of this entry's "for the operator's approval in the PR"; the PR lists every drafted value so they
can be revisited. A routed row's mapping entry carries `stop_after: N` or `{places: N, per: module}` (`rubric/pack.py`
`Stop`, schema, mapping, importer; packs rebuilt); anything but a whole number of places of at least 1, or a `per`
other than `module`, is refused at load. `ExtractionRequest.stop` carries it (serialized only when set); it never
reaches a prompt and the prompt sets carry none. A row with a stop asks in the likely-first order
(`extract.scope.likely_first`: the syllabus or a file named as one, Word and PDF files, the first module, module
overview items, then course order) and stops once quotes are verified in that many distinct items; a discarded quote is
no place; per module, each module counts apart and an item in no module is always asked. `ExtractorResult.stopped`
(`Stopped`) records the passages not asked, only where one was; items not reached are not counted as examined. The
extract statement says *stopped after evidence in 5 places; N passage(s) not asked*, and the review screen and the
evidence report say so in `B.quotes_stopped` / `B.quotes_stopped_per_module` (register B, role `evidence`;
`register.yaml` requires *not asked* in every variant and forbids the clean-result words). A row without a stop asks
in course order as before. SPEC §06 *A presence row stops once evidence is in five places*; RUBRIC-PACKS `stop_after`.
*Drafts:* RSI 1, 3, 12 and 14 at 5, RSI 4 at 5 per module; COAL 1, GSOV 1, ENIN 1 and ENIN 4 at 5 and GSOV 4 at 5 per
module (the entry's "3.1.3's equivalents"). GSOV 3, GSOV 11, ENIN 12 and ASFE 7 also read as presence rows and carry
none; adding one is a map line. *Evidence:* `tests/test_row_stop.py` (22; on origin/main the module does not collect).
`measurements/101-stop-after/` (no model: the real loop against a fake host quoting every passage, the most a stop
saves; self-tested both ways; *before* equals item 100's distinct-text counts on every pilot row): sample course,
stopping rows **22 → 21** calls in each pack (RSI 51 → 50, 3.1.3 284 → 283 in all); pilot, RSI, 9 cached courses with
their files, read-only from an image of this branch, **3,148 → 1,016**, the course matching ENGL 4870 **445 → 64**.
*Open to the operator:* RSI 4's per-module stop was reached in no module of any course (one or two overview items a
module), so it saves nothing as drafted; and a long Word or PDF file asked early counts as one place, which held the
stop back on one course (RSI 1, 3, 14: 187 → 168). The real saving with a model lies between the two counts.

**102 · READY (decided 2026-12-17, operator, interactive). Item 81 reuses an answer only on identical text.**
Module overview pages built from one template differ in their numbers and titles and are asked once each. *Decided:*
passages that match after item 73's normalization (case-folded, whitespace and punctuation collapsed, each run of
digits replaced by a placeholder), with the item's own title removed, are asked once per row. The answer is
re-verified against each place's own text, and a quote that does not verify verbatim in a place is not located there.
That place is then asked on its own, so no quote is ever carried to a page it is not on. The record's `answer_from`
names the first place, as 81's does. *Acceptance:* two templated pages that differ only in a module number are asked
once, and a quote holding the number is verified in each place only where it verifies; calls saved on the sample
course.
*Built (PR #115).* `extract.groups.template_key` is `passage_key` with every whole-word occurrence of the item's own
title (normalized the same way) removed; a passage left with nothing to compare has no key. In the row loop
(`share_text=True`, `answer_request` only), exact text (item 81) is checked first and is unchanged; a passage with no
exact copy answered whose key matches an answered passage's takes that answer only if every quote verifies in it
exactly as at the first place: verified at both or at neither. *One reading beyond the words above:* the check runs
both ways, so a quote that failed at the first place and verifies here also sends this place to be asked; otherwise
one page's answer would place a quote on another page. Any mismatch: the place is asked on its own and nothing of the
first answer is recorded there. The record's `answer_from` names the first place with `template: true` (serialized
only then, so item 81 records read as before); an exact copy of a templated place names the same first place.
`ExtractorResult.templated`/`templated_texts`; the statement, the stage detail (`templated`) and the bank's
`B.quotes_shared_template` (register B, role `evidence`; `register.yaml` requires *numbers and titles aside*) count it
apart from item 81's; the run page's step says *not asked again, reading the same as another* for both. SPEC §06
*Templated pages, asked once per routed row*. *Evidence:* `tests/test_templated_once.py` (18; on origin/main the
module does not collect; switching the key off fails 5, removing the verification guard fails the other 5 guard
tests). `tests/test_promptset.py`'s planted pilot pages differed only in their week number, so now shared within a
document as the prompt set intends; each now carries one distinct word. `measurements/102-templated-once/` (no model,
the real loop against a fake host, before = item 81 alone, self-tested both ways, evidence equal before and after):
the sample course has no templated pages, **RSI 51 → 51, 3.1.3 284 → 284**; the pilot's 9 cached courses, RSI, read
only from an image of this branch, **at most 3,808 → 3,756** a pass (a host quoting nothing), **1,676 → 1,639**
against a host quoting each passage's first line; 4 of 9 courses hold any templated pair, ENGL 4870's at most
557 → 547. *Open to the operator:* the saving is small (1.4 % at most), and its real size depends on whether the model
quotes the numbered or titled sentence.

**103 · NEEDS MEASUREMENT (decided 2026-12-17, operator, interactive). All of a passage's row questions in one
call.** After 100, a passage in several rows' scopes is still asked once per row. One call carrying every in-scope
row's question, with answers keyed by row, could take ENGL 4870 from about 250 calls to about 80. Small local models
can drop quotes when asked several questions at once. *The measurement:* on both frozen prompt sets (item 89), the
combined ask against the current per-row reference. Report quotes kept, lost and gained per row, beside the reference
runs' own disagreement, with calls and wall time. Commit the harness under `measurements/103-one-call-per-passage/`.
Build only if no row loses more than the two reference runs disagree. Related to 82 (several passages in one call)
and 84 (the host's prompt cache), which measure different things.
*Measured 2026-12-23 (PR #125): closed, not built.* `measurements/103-one-call-per-passage/` (README, harness,
counts). `qwen4:35b-a3b-q4_K_M`, thinking on, one call at a time. *Pilot set*, the rows in scope of each passage in
one call (4 to 23 rows), run twice: **19 and 20 of 30 measurable rows lose more than the two reference runs
disagree**. The reference runs themselves differ (87 of 325 quotes), so a third per-row run was judged by the same
rule as a control: 5 rows. 17 rows lose in both combined runs and the control holds on 14 of them. In all the combined
call lost 138 and 149 of run 1's 325 quotes, the control 70. It leaves about as many places with no quote at all as a
repeat run does (7 and 10 of 74, against 10 and 11); it quotes less from each. All 11 RSI rows on every pilot passage: 9
and 7 rows lose, the control 4. *Synthetic set:* 54 of 57 rows hold; the three that lose lost answers that could not
be read, one of them in a call that ran away until the context window was full (691 s). *Cost:* 237 calls and 2,572 s
→ 21 calls and 1,530 s, so 91 % fewer calls save about 40 % of the time. The entry's ENGL 4870 estimate holds: 196 →
70 calls on bodies. *Not determined:* whether the lost quotes are ones a reviewer wants (88), and whether another
wording of the combined prompt would lose fewer.

**107 · READY (decided 2026-12-24, operator, interactive; filed 2026-12-23 by item 103's session). The frozen sets' reference runs do not always agree,
and item 87 judged its drafts against a noise floor of zero.** Item 87's two unguided runs were span-identical, so a
draft that lost one quote was left off: nine of eleven. Item 103 asked the same pilot set with the same model digest and
window a week later. Its first two per-row runs disagree on 87 of 325 quotes (scoped pairs) and 20 of 175 (RSI rows).
For the five RSI rows whose prompt is unchanged by hash (4, 14, 16, 17, 18), item 87's own reference lost 0 to 11 quotes
a row against the new runs: 11 and 5 of row 17's 25, 10 and 10 of row 4's 38. Two runs that agree therefore do not show
that the host repeats itself, and three of the nine drafts lost no more than an unchanged prompt did in one of the new runs
(row 17 lost 8 against 11, row 16 two against 3, row 14 one against 1). *To decide:* (a) whether `promptset` records a third reference run and reports it as a control, as item
103's harness does, so a rule's own failure rate is printed beside a candidate's; (b) whether item 87's nine drafts are
judged again on that basis or stay off. *Recommended:* (a) yes, about 75 minutes of host time for the pilot set as item 103
asked it; (b) only after the gold set (88) says whether the quotes the drafts drop are wanted, since a draft written to
exclude a quote is counted as losing it. *From item 85 (2026-12-24):* a fixed seed does not help; it changes nothing at temperature 0. *From item 82 (2026-12-24):* the likely reason two runs
agree is that the host reused the same number of leading prompt tokens in both; one newline more in the system message
gives a run that can differ. *From item 84 (2026-12-24):* so it was for 318 of 319 requests; `prompt_eval_cached_count` in the
host's answer says, per call, whether two runs could have differed. *From item 85:* a different number means they could; the
same number does not quite mean they could not (about 3 % did). Its harness sets two states on purpose, which gives a reference
pair that can differ with no word of the prompt changed. Shares the cause: none — the frozen
sets are this project's own.
*Decided 2026-12-24 (operator, interactive):* **(a) yes:** `promptset` records a third reference run and reports it as
a control, so a rule's own failure rate is beside a candidate's. **(b) not now:** item 87's nine drafts stay off until
the gold set (88) says whether the quotes they drop are wanted.
*Built (PR #131), DONE.* `reference` records three runs (`reference/2`); a two-run file is refused before any call and
replaced with `--replace`, so **the pilot reference has to be recorded again**. `run` reports the third run as
`control_*`, judged as the candidate is. `core.beyond` is the rule of items 87 and 103: a row is *beyond* when the run loses
more of run 1's quotes than run 2 does, or more of run 2's than run 1 does. The report names the candidate's rows beyond it and
the control's. Reports are `counts/2`; committed `counts/1` ones still pass the counts check. *From item 85:* a
repeat proves something only where the host's state moved, so each answer keeps the host's `prompt_eval_cached_count`
per call, and the report counts the control's calls resumed from another number than in both other runs. With none it says the
control does not show how often the rule picks out an unchanged prompt. *Checked on the host, 2026-12-24* (`qwen4:35b-a3b-q4_K_M`,
Ollama 0.40.21, `num_ctx` 32768, a scratch data root): the synthetic set's 11 RSI rows, 44 calls a run. All 132 calls resumed from
token 5 and the three runs' quotes were identical, so the control there shows nothing, and the report said so; that is 111. *Not
done:* the pilot set was not asked (the operator's call); `measurements/87-row-guidance/decide.py` reads a two-run file and is
left as item 87's record. SPEC §06 *The frozen prompt test sets*; `tests/test_promptset.py`.

**111 · NEEDS DECISION (filed 2026-12-24 by item 107's session). Reference runs made back to back cannot differ.** Item 107
records three runs in a row. On a quiet host each prompt follows the same prompt in every run, so the host resumes it from the
same place and answers alike: 132 of 132 calls from token 5 and identical quotes in all three runs (synthetic set, 11 RSI rows).
Item 87's two identical runs fit the same reading, and its noise floor of zero with them. The report now says when a control
could not have differed, but it still has no failure rate to print then. *Decision needed:* (a) leave it, and record a
reference again when the report says so; (b) have `reference` move the host's state between runs, as
`measurements/85-fixed-seed/seed.py` does with primer prompts, no word of the prompt changed; or (c) add one newline to the system message
of runs 2 and 3 (item 82), which is cheap but asks a prompt nobody ships. *Recommended:* (b), before the pilot reference is
recorded again, so that it is recorded once. Its cost is a few short calls a run; its risk is that the primers are fitted to one
model's cache, so the report's count of moved calls has to stay the check. Shares the cause: none — no other project's process
compares repeat runs of a prompt set. Not queued.

**112 · READY (filed 2026-12-24 by item 107's session). A mismatched reference is found only after every call.**
`promptset reference` without `--replace` refuses to merge into a recorded reference made with another set, model, digest or
context window, but checks this in `_write_reference`, after the runs. The answers are then dropped: about 85 minutes of host time
for the RSI rows of the pilot set at item 87's 28 minutes a run. *Fix:* compare the recorded file with the loaded set, the
card, the digest and the window before the first call, and test that no call is made. Shares the cause: none — one
command's order of checks. Not queued.

**74 · FILED 2026-12-15 (operator). MEASURED 2026-12-16 (PR #92); the outcome waits on the operator's marks. Do embeddings group paraphrased passages correctly, and how
fast?** After 73's grouping, near-repeats remain: the same sentence with a word changed, and a short quote
contained in a longer one (*email me* inside *email me or use Teams chat*). The model host already carries two
embedding models, `bge-m3:567m` and `nomic-embed-text`. *The measurement:* a harness under
`measurements/74-embedding-groups/` that takes a review file, applies 73's grouping, embeds each group's text
with each model, and clusters each criterion's groups at cosine-similarity cut-offs from 0.80 to 0.97. It
reports, per model and cut-off: groups → clusters per row, the share merged, seconds per call and per course.
Run it on the synthetic sample course and on the pilot's two review files, read in place, with aggregates
committed. Write a hand-check sample of merged pairs at each cut-off to the ignored data directory, never
committed, for the operator to mark *same passage / not the same*. *Outcome, on the operator's marks:* a READY
build item naming the model and cut-off whose merges the operator accepts; or record why not and close.
*Rules for any build:* a cluster shows one member verbatim and says *and N similar passages*, with every member
still listed in the workbook and on the review screen. The similarity is a computed distance used only to
group. It is never shown to a reviewer and never called a confidence.

*Measured 2026-12-16 (PR #92); the outcome waits on the operator's marks.* Harness, method and every
number in `measurements/74-embedding-groups/` (README and `aggregates.json`, counts only). Nothing is
built. Run on the synthetic sample course and on all **six** review files on the pilot host (73's three
and three written since; all RSI pack), read in place by `docker exec -i sightline python -` with 73's
`groups.py` inlined, since the deployed `v0.1.3` predates 73; inside the container 73's grouping gave
73's own counts. Leader clustering (each group joins the nearest leader at or above the cut-off, so every
member is near the member a build would print); single linkage reported only to show chaining.
- **Merged, the six pilot files pooled** (10,790 quotes → 7,912 groups by 73), leader:

  | | 0.80 | 0.85 | 0.88 | 0.90 | 0.92 | 0.94 | 0.95 | 0.96 | 0.97 |
  |---|---|---|---|---|---|---|---|---|---|
  | bge-m3 | 19.9 % | 11.4 % | 8.2 % | 6.4 % | 4.8 % | 3.6 % | 3.0 % | 2.4 % | 1.9 % |
  | nomic-embed-text | 66.3 % | 45.8 % | 32.1 % | 23.6 % | 15.9 % | 10.0 % | 7.6 % | 5.8 % | 4.2 % |

  Containment alone, no model: 10.6 %. Sample course (3.1.3, 281 groups): bge-m3 2.1 % at 0.80 and
  0 % from 0.90; nomic 24.6 % at 0.80, 3.2 % at 0.90. Per row and per file: the README.
- **Single linkage chains** (pairs at 0.41 and 0.43 in one cluster at 0.80; at 0.86 and 0.82 even at
  0.95), so a build, which prints one member and *and N similar passages*, would cluster by leader.
- **The scales differ:** nomic places an unrelated sentence at 0.64 from the self-test's anchor where
  bge-m3 places it at 0.39; nomic at 0.95 merges about what bge-m3 does at 0.88. A cut-off is not
  the same claim on the two models.
- **How fast:** batches of 32, warm, on the shared host: bge-m3 about 0.95 s a call and 30 ms a text,
  4–86 s per pilot course; nomic about 0.47 s a call and 15 ms a text, 2–43 s per course. Clustering
  adds seconds. Speed does not decide the item.
- **No pilot PDF would change today:** the RSI pack prints no criterion in full (78). *(Item 78, PR #96, has
  since made RSI sections 4 and 5 print in full.)*
- **The marks.** 179 merged leader pairs, 10 per model and similarity band, from the pilot files,
  blind to model and similarity, are at `~/docker/overnight/projects/sightline/runs/74-2026-12-16/sheet.csv`
  (the run directory, never committed; the HEAD named it in place of the data directory), with
  `key.csv` beside it. The operator marks each `same` or `not`; `measure.py score` then gives, per model
  and cut-off, the share of merges estimated *same*. *Not determined:* whether any merge is correct (the
  marks); whether containment merges are (not sampled; a no-model option if the operator wants one).

**75 · NEEDS MEASUREMENT (filed 2026-12-15, operator). A relevance pass: which passage groups answer the
criterion directly?** After grouping, a model pass sees the criterion's text and one passage group, and answers
whether a reviewer deciding that criterion would point at it, quoting the part that answers it. Groups it does
not keep are left out of the PDF, labelled as located but not printed, and stay in the workbook and on the review
screen. This is a per-passage yes or no, recorded and visible, not a score of anything. *Why measure first:* the
costly error is a passage the reviewer needed that the pass leaves out of the PDF. *The measurement needs
labels:* the harness draws a stratified sample of about 150 groups across the routed rows of the pilot's review
files, and writes a labelling sheet to the ignored data directory. The operator marks each group *would point at
it / would not*. Then the pass runs on the same sample (qwen4, thinking on), and the harness reports agreement
and, separately, how many groups the operator would keep that the pass left out. *Outcome, on the numbers:* a
READY build item with the miss rate the operator accepts, or close. Waits on 73 (the groups) and on the
operator's labels. Not queued.

**76 · NEEDS MEASUREMENT (decided 2026-12-15, operator; waits on 68). Two thinking-off runs, escalated to
thinking on where they disagree.** The operator's *non-thinking review, then a thinking review*, with
disagreement as the trigger instead of a confidence score (see 73–76 above). *The measurement,* after 68 reports
that thinking off keeps the quotes with no reasoning leak: on the synthetic sample course's routed rows (RSI and
3.1.3), two thinking-off runs compared with item 11's router comparison. Report the share of rows and passages
that disagree and would escalate, the verified quotes of the off-off-then-on path against today's single
thinking-on pass, and the total model time of each. *Outcome:* a READY build item if the escalated path keeps
the quotes and saves time; otherwise record why and close. If 68 finds thinking off unusable, 76 closes with it.

*Closed 2026-12-16, by the rule above, on 68's result (PR #91).* The measurement's precondition did not hold:
on the sample course thinking off kept 42 of thinking on's 76 quotes, against an on-vs-on floor of 0 to 3. Its
other premise fails too. The two thinking-off runs returned the same completion tokens on all 240 calls and the
same 48 quotes, so two off runs never disagree, and a router comparing them would escalate nothing. Its misses
are therefore invisible to it. Reopening it in another shape (a different first pass, a different trigger) is
the operator's design, not a consequence of 68.

**72 · FILED 2026-12-15 by the operator (interactive), from the pilot. READY, DONE. A model call's limit counted
time queued behind the shared host's other clients.** The pilot's 11-course RSI batch (resumed 2026-12-14 19:27 UTC)
reviewed two courses (5 h 56 min and 4 h 21 min) and stopped in the third, `batch_aborted` at stage `extract` with
`ModelHostUnreachableError` after one `/api/chat` call reached `DEFAULT_TIMEOUT`, 300 s. The host was not down. Its
Ollama log for the minute: at 00:00:29 local another client on the same LAN host sent about 24
`/v1/chat/completions` requests at once; the host serves one request at a time, so Sightline's call (sent 00:00:51)
waited behind them and was closed by Sightline at 00:05:51 (`aborting completion request due to client closing the
connection`, 500 after 4 m 50 s). The burst drained at 00:11:19; that client's own limit is about ten minutes. The
container had no restart, no OOM kill; the host was up 39 days. The other client was not identified from this side.
*Decided (operator):* 15 minutes, overridable per deployment. *Fix:* `DEFAULT_TIMEOUT` 900 s; `OLLAMA_TIMEOUT`
(seconds, 30–7200) on `Settings`, passed to every `OllamaClient` the app and the command-line tools build; the
status row names the limit. The long limit is the read, write and pool limit only: connecting keeps a 15 s ceiling
(`CONNECT_TIMEOUT`), so a host that is really gone still fails in seconds. Discovery (15 s) and pull limits are
unchanged. *Not here:* the abort's message, which says *"Nothing answered at that address… check that Ollama is
running"* for a host that answered and was busy (unfiled); retrying a timed-out call before aborting the batch
(unfiled); which client sent the burst (`~/docker`).

**71 · READY (filed 2026-12-14, operator, from the pilot). The home page's settings table reads the environment
only.** On the pilot instance, sign-in on, the table showed *Canvas base URL* and *Canvas API token* as *not
configured* while a run was reading Canvas: the operator had saved the Canvas setting on the Settings screen and the
token as their own (item 45), so both live in the store (`app_secrets`), not in `CANVAS_BASE_URL` /
`CANVAS_API_TOKEN`. `Config.status_rows()` reports environment presence only, and its column is headed *Environment
variable*, so a correctly configured instance reads as unconfigured. The startup log's `canvas_configured: false`
says the same thing and is accurate about the environment but read the same way. *Fix:* each row says where its
setting comes from, in the precedence the app actually uses: *from the environment*, *saved in Settings*, *each
person's own* (with, for the signed-in reader, whether theirs is saved), or *not configured*. The same for the
model host and model when Settings holds them. Still presence only, never a value, a hostname or a token (the
docstring's rule). The startup log line gains the store's answer beside the environment's, under names that say
which is which. *Traps:* a non-admin reader may learn that the instance setting is saved, not whose token is; local
mode has no per-person row; tests use fake values and `canvas.example.edu`. *Not here:* changing the precedence.
*Done (PR #81).* `Settings.status_rows()` takes the credential the reader's own requests use
(`CredentialStore.canvas_for`) and the model preferences in force; called without them (no run
store) it reads the environment as before. States: *from the environment*, *saved in Settings*,
*yours: saved* / *yours: not saved* (sign-in on; another person's token is never counted), *not
configured*, and *cannot be read* when the stored credential does not decrypt with the current key
(the page still renders). A *Review model* row says whether one is chosen, not which. The startup log's
`canvas_configured` becomes `canvas_configured_in_environment` beside
`canvas_base_url_saved_in_settings`. `tests/test_status_sources.py`.

**69 · READY (filed 2026-12-14, operator, from the pilot). DONE — PR #86. Cancel a run that has started.** Item 46 built
*Cancel this run* for a queued run only (`cancel_queued`; any other state answers 409), and the runner resumes an
interrupted run at startup by design. So the pilot's first RSI run, about 9–10 hours a course on the shared model
host, could not be cancelled: the only way to stop it was to stop the container, and the run resumed when the
container came back. *What it does:* *Cancel this run* also answers a `pending` or `running` run, for the same
people (the starter or an admin; 404 to anybody else) and recorded the same way (`cancelled_by_subject`,
`cancelled_by_name`). It cancels the run's task in this process: the in-flight model call is abandoned (closing the
request; check that Ollama stops generating when the client goes away, and record what it does), the run is marked
`cancelled` (terminal, not resumable), and the course in progress is marked cancelled at the stage it reached.
Courses already reviewed keep their reviews and export controls. A restart does not resume a cancelled run, and
`python -m sightline.batch resume` refuses one (exit 2, saying it was cancelled). The queue then starts its next run.
A run owned by another live process (a command-line run, item 43) cannot be cancelled from the app; the page says so
and names the process, rather than offering a button that does nothing. The run log says *Cancelled while running,
during <stage> of course N*, and not who; the run page names the canceller as item 46 does. The cancel goes through
a confirm step, because a cancelled run cannot be resumed. *Traps:* the cancel and the run finishing on its own race,
so the status change is a compare-and-set as `cancel_queued` is; the `CancelledError` path in `_execute_held` today
means *interrupted* (shutdown) and must stay that, so a user cancel needs its own signal; no live Canvas or model
host in tests. *Not here:* cancelling one course while keeping the rest of the run; pausing a run.

*As built (PR #86).* SPEC §09 *As built (item 69)* is the description. `RunStore.cancel_started` is the
compare-and-set: `pending`/`running` → `cancelled`, only under the owner host and pid the caller read; the course in
progress becomes `cancelled` keeping its stage, courses not reached become `cancelled`, reviewed and failed courses
keep theirs. `set_run_status` no longer moves a cancelled run (and `set_course_status`/`set_course_stage` no longer
move a cancelled course), so whichever of the cancel and the finish lands first is what the run says.
`BackgroundRunner.cancel_started` writes the cancel and then, with no await between, cancels the task, having first
put the run in `_cancelling`: that set, not the exception, is the user-cancel signal, and a task cancelled without it
(shutdown) still marks the run *interrupted*. A `pending` run's task is not cancelled — it has not taken its first
step, so it could not catch the exception and would take the resume loop with it — it begins, finds the run
cancelled, and ends. `GET /runs/{id}/cancel` is the confirm page (what stops, what is kept, in counts and a stage);
`POST` cancels a started run only with `confirm=yes`. `BatchRunner.execute` and `python -m sightline.batch resume`
refuse a cancelled run (exit 2). Tests: `tests/test_run_cancel.py`, 17; on an extract of `origin/main` 16 fail and the
one that passes is the guard that shutdown still yields *interrupted*. Each of five deliberate breakages (no
user-cancel signal, the finish overwriting a cancel, the task not cancelled, no owner check, no confirm step) fails at
least one of them. `resume` refusing a cancelled run has three layers (the command's own check,
`BatchRunner.execute`'s, and `set_run_status` not moving a cancelled run): its test passes with any one or two removed
and fails with all three. Item 46's test that a running run answers 409 now asserts the confirm page.

*What Ollama does when the client goes away — read, not measured.* Measured here, with a local socket standing in
for the host (`SilentModelHost`): when the run's task is cancelled the client closes the connection, and while the
call is waited on it does not. Ollama's side was read from its server source on `main` on 2026-12-15, not from the
host's 0.20.x tag, and partly through a summary of the file rather than verbatim lines: the chat and generate handlers
derive their context from the HTTP request's, and pass it to the call to the runner, so a client that closes the
connection cancels that call. A request still waiting for a slot logs *aborting completion request due to client
closing the connection*; one already generating returns the context's error without a log line. Whether the
llama.cpp server under it stops decoding at once was not read. The shared model host was not used to find out.

*Readings taken, for the operator.* An **interrupted** run is not cancellable: the entry names pending and running,
and an interrupted run is not executing. One that a restart will resume can therefore still only be stopped by
cancelling it once it is running again. A **queued** run is still cancelled in one step, with no confirm page: the
confirm step is there because a cancelled run cannot be resumed, and a queued run has done nothing to lose.

**70 · DONE (PR #87; filed 2026-12-14, operator, from the pilot; decided the same day: option (b), text and a bar). Each
course's current step and an estimated progress indicator.** During the pilot's first run the run page showed *In stage: Extract* for an hour with nothing
else, and the only way to tell how far along it was or when it might finish was to read the container's logs. The
operator asked for each course's current process and an estimated progress bar. *The conflict:* SPEC §09 says run
progress is "per course and per stage, what each stage examined and its statement, never a percentage", item 36's
traps say "no progress bar or completion percentage", and `templates/run.html` repeats it. Those rules guard against
anything that reads as a score of the course; a bar on the run page is about the work, not the course, but it is the
shape the rules name. *The decision:* (a) counts and an estimate, no bar — *Extract: row 4 of 12, passage 31 of 142;
612 of about 1,704 model calls; at the median call time so far (19 s), about 5 h 40 min left*; or (b) the same plus a
bar, with SPEC §09 and item 36 amended to allow a bar on run progress only, never on a review. Recommended: (a). It
gives the same information as text, and a reviewer who reads a long bar will not mistake it for a grade. *Decided
2026-12-14 (operator): (b), text and a bar.* The implementing PR amends SPEC §09 ("never a percentage"), item 36's
trap and the `templates/run.html` comment to say: a bar is allowed on a running course's run progress, labelled an
estimate and always beside the counts it is drawn from; never on a review, a report, the run list's finished runs
or anything that describes the course. The bar has an accessible name and text equivalent (the counts), is not
coloured by how far along it is, and is reviewed at desktop and 390 px.
*Either way:* the extract stage records its progress in the store as it goes (row, passage, calls made, the running
median call time), so the page and `GET /api/runs/{id}` can show it and a restart keeps it; the estimate is labelled
an estimate, recalculated from this run's own calls and never from another run or another model; the other stages
show their step (acquire: artifacts fetched, export waiting) as counts; no percentage on a review, ever. *Not here:*
an estimate of when a queued run starts (item 46 decided there is none).
*Built (PR #87):* see SPEC §09 *As built (item 70)*. Two readings taken: acquire's step is *page bodies read of
pages to read*, then the export checks and seconds waited (the index is a handful of listings and quick, so
"artifacts fetched" is counted where it takes time: the page bodies, one request each); and detect, project and score show no step, because they never yield while they work, so no
page request can see one part-way. `tests/test_run_steps.py` holds the item's tests.

**67 · FILED 2026-12-14 by the operator (interactive), from the pilot. READY, DONE (PR #79). The batch ran the ten
topic extractors and nothing read their results.** The pilot's first course (RSI pack; 370 artifacts, about 142
passages, 12 routed rows, `estimated_calls` 1704) spent its first 148 model calls, 59 minutes of the shared model
host at ~24 s a call, entirely on `extract.E01` (142) and `extract.E02` (6): the topic pass, which
`ReviewPipeline._extract` ran before the routed rows. Its results went to `extraction.topics` in the review file;
`report/loader.py` reads `extraction.rows` alone, and no screen, export or other module reads `topics` (searched).
Projected over the ten extractors, the topic pass was several hours a course of work no reviewer saw. *Fix:* the
extract stage answers routed rows only. The stage statement now leads with the row pass's own call count and model;
`detail` gains `calls` and loses `crashed` (topic extractors only); `extraction.topics` stays in the file, always
`null`, so the file keeps one shape. The topic extractors are unchanged and still run from `python -m
sightline.extract`. `test_the_batch_runs_no_topic_extractor` registers an extractor that crashes if run: the batch
completes and records none. *Not here:* `estimated_calls` (it already counted rows only, so it now matches what
runs); whether a topic extractor's findings should be shown on the review — a design question, unfiled.

**68 · NEEDS MEASUREMENT (filed 2026-12-14, operator). Does thinking off on qwen4 keep the quotes and cut the time?**
The extraction layer pins `think: true` wherever a model reports the capability, because on `gemma4:e4b` `think:
false` moved the reasoning *into* `message.content` (SPEC §06, measured). On qwen4 the pilot's calls generated a
median 760 tokens for a median 544-token prompt (mostly thinking), at a median 18 s and mean 24 s; SPEC §06 measured
a call's time to track the tokens it generates. tycho's notes (`~/docker` `jetson/README.md`, rule 4) say qwen4
honours `think: false` on `/api/chat`. Counter-evidence to respect: tycho's image classifier needed thinking on for
accuracy (I325). *The measurement:* the synthetic sample course on `qwen4:35b-a3b-q4_K_M`, the routed rows of the
RSI pack (and the 3.1.3 pack), thinking on vs off, two runs each: verified quotes per row, discards, schema
failures, whether reasoning text appears in `content` (the gemma4 failure), completion tokens and seconds per call.
Commit the harness and aggregates. *Outcome:* if off keeps the verified quotes within the on-vs-on run-to-run
difference and shows no leak, a READY item to make the pin selectable per model (default unchanged until then); if
not, record why and keep it on. Runs on tycho, so it waits for a quiet time on the shared host.

*Measured 2026-12-16 (PR #91), MEASURED, DONE: keep it on.* Harness, method and every number in
`measurements/68-thinking-off/` (`measure.py`, `README.md`, `aggregates.json`, `probe.jsonl`). The sample course on
`qwen4:35b-a3b-q4_K_M` (digest `2590105c1e3f`), `num_ctx` 32768, one call in flight. 16 distinct rows: all 11 the
RSI pack routes, and the first 5 3.1.3 rows whose prompts no RSI row shares (COAL 2, 3, 4, 6, 7). Eleven more 3.1.3
rows send the RSI rows' prompts call for call, so this answers 27 of the 57 routed rows. The other 30 3.1.3 rows
were not run, because they did not fit the session at about 25 min a row on the contended host. Thinking on and
off, two runs each, 240 calls a run.

| | verified | on 1's quotes kept | reasoning in `content` | schema failures | completion tokens | host s / call (median) | wall s |
|---|---|---|---|---|---|---|---|
| on 1 / on 2 | 76 / 78 | 76 (by on 2) | 0 / 480 | 0 | 58 517 / 58 306 | 3.9 | 4 473 / 4 544 |
| off 1 / off 2 | 48 / 48 | 42 / 42 | 0 / 480 | 0 | 3 573 / 3 573 | 0.9 | 3 573 / 3 395 |

*By the outcome rule:* no leak. qwen4 puts no reasoning in `content` with the pin off and returns no `thinking`
field; gemma4's failure (SPEC §06) does not occur. But off does **not** keep the quotes. It loses 34 of 76
against an on-vs-on difference of 0 one way and 3 the other. It loses at least one in each of the 9 rows where on
quoted anything, all of them in RSI 3 and COAL 3, and what it passes over is on the criterion (RSI 3's "All work
is submitted through this Canvas site."). Off adds 11 quotes on lacks, 10 of them in one row, COAL 4, where it
quotes a reading's sentences one by one. So no READY item follows, and the pin stays on. The time it would have
saved is real: tokens fall sixteen-fold. Wall time fell only 23 % here, because most of each call's wall time was
queueing behind the host's other clients; a quiet host would show more, unmeasured. *A probe* without the
`format` constraint, on the 12 passages where off missed quotes, kept 11 of 28 (10 with the constraint). There were
5 schema failures and still no leak, so the grammar is not why off passes the quotes over. *Not measured:* the 30
remaining 3.1.3 rows, real courses, other models, other ways of reducing thinking than `think: false`. *A note
for whoever next touches `extract.runner`:* its docstring gives gemma4's leak as the reason for the pin on every
thinking model. On qwen4 the reason is the quotes, not a leak. That is not changed here, as a measurement PR
carries no code but its harness.

**63–66 · FILED 2026-12-14 by the operator (interactive), from the pilot's first RSI run.** The run's findings
step read: *1 bound to a capability no detector implements yet; 4 with no binding, gathering evidence instead. 12
row(s) routed for located evidence (1 tier A, 9 tier B, 2 tier C); 6 row(s) not routed.* `python -m
sightline.rubric coverage --pack rubrics/packs/uccs-oscqr-rsi.yaml`: 13 deterministic, 1 not yet implemented (RSI
5), 4 evidence-only (RSI 2, 14, 15, 16). Every one of the 18 rows already produces something: the 6 not routed are
Tier A rows a parser answers (RSI 6–11), and every routed row gets a `RowExtractor` pass that asks the criterion's
own text. `TagIndex`: 37 detectors implement 36 of 46 capability tags; 10 tags have no detector.

**63 · READY. D33, material-type variety per module.** SPEC §05 lists it (OREP 9, Tier A) and the vocabulary carries
its tag, `material_type_variety` ("A module offers more than one kind of learning material"); nothing implements it.
It is the only unimplemented tag the RSI pack binds, so RSI 5 (Tier A) falls back to located evidence today, and
3.1.3's OREP 9 does the same.
*What it does:* per module, the kinds of learning material it carries, each with its locations: course pages (text),
files by kind (document, slides, spreadsheet, PDF), audio and video (uploaded media and recognised embeds), external
links, and interactive items. A finding is a module whose items are all of one kind, located at the module. A course
with no modules, or a module with no items, is *nothing examined* for that module, never a clean result (SPEC §11). It
reads what the normalizer already carries; no new acquisition. A recognised-embed list is a heuristic: an
unrecognised embed is counted as a link, and the detector says so rather than reporting "no video".
*Also:* a `costs.yaml` entry (uncalibrated, as item 12a's table is, until 12b), the integrity guard (item 21), a
synthetic-course fixture with a one-kind module and a mixed module, and the coverage statement for both packs moving
by one row (RSI 13 → 14 deterministic; 3.1.3 by one). *Not here:* any threshold beyond "more than one kind", which
is what the tag says.

*As built 2026-12-15 (PR #88), DONE.* `sightline.detect.materials.MaterialTypeVariety`. Kinds: course page; document,
slides, spreadsheet, PDF, audio, video files (extension, then content type, then the item title); embeds recognised by
element or provider (video, audio, Google document/slides/spreadsheet, H5P and Google Forms as interactive); external
links; interactive items (assignments, quizzes, discussions, external tools); any other file or item type named by its
extension or type. Finding `module_offers_one_kind_of_material` (advisory). An empty or sub-headings-only module is an
undetermined record for that module; a course with no modules is NOT_EXAMINED. An unrecognised embed counts as an
external link, and a module mixed *only* by such embeds is undetermined, saying so. `costs.yaml` D33 0.1 (uncalibrated).
Coverage, `python -m sightline.rubric coverage`: **before** RSI 13 deterministic / 1 not yet implemented / 4
evidence-only, 3.1.3 41 / 8 / 18 / 1 not determinable; **after** RSI 14 / 0 / 4, 3.1.3 42 / 7 / 18 / 1. Two calls made
here for the operator to check: assignments count as interactive items; the sample course's planted D33 row (module
3003, `defect`, "two files and a tool launch") was corrected to `clean`, since by these kinds that module holds
three.

**64 · READY. E11, objectives stated within assessment information** (SPEC §05; 3.1.3 ASFE 1, Tier B). The topic
extractor the reference pack names for ASFE 1, built as E01–E10 were (item 10): one artifact per call over
assignment and quiz bodies, verified quotes only, an empty list a valid answer. *Scope, stated so it is not
over-read:* an extractor names no criterion and reaches a row only through routing, so for the RSI pack, whose row 2
is already answered by a `RowExtractor` pass over its own text, E11 adds a targeted topic pass rather than coverage.
Measure what it adds on the synthetic sample course (verified quotes, discards, calls) against the row pass for the
same row; that comparison is the item's evidence.

*As built 2026-12-15 (PR #89), DONE.* `sightline.extract.extractors.E11AssessmentObjectives`, registered, run
from `python -m sightline.extract --extractor E11`; the batch still runs no topic extractor (item 67). Kinds:
assignment and quiz. It asks for the sentence naming an objective, outcome, goal or competency the assessment
serves, or what completing it lets a learner do, and not for submission instructions (E01's). Each quote carries the
assessment's kind and its task verb (Bloom table); the summary is statements and distinct assessments, counts only.
*The measurement* (`scripts/measure_topic_vs_row.py`, results and method in `measurements/64-e11-topic-vs-row/`):
sample course, `qwen4:35b-a3b-q4_K_M` (digest `2590105c1e3f`), thinking on, two runs plus a positive control.

| subject | calls | seconds (run 1 / run 2) | verified | discarded | with two planted sentences: verified |
|---|---|---|---|---|---|
| E11 | 3 | 164 / 187 | 0 / 0 | 0 / 0 | 2 (both) |
| ASFE 1 row pass | 15 | 1004 / 1031 | 0 / 0 | 0 / 0 | 2 (both) |
| RSI 2 row pass | 15 | 1017 / 1056 | 0 / 0 | 0 / 0 | 2 (both) |

The null is the course's: no body in it names an objective (a search for "objective", "outcome", "able to": 0
matches), so a control planted one objective sentence in the Lab Report and one "you will be able to" in the Module 2
Quiz, in memory. All three subjects quoted both, exactly, and nothing else; E11's quotes and each row pass's overlap
2 / 2 both ways. Completion tokens were identical across the two runs. *What it shows:* on this course E11 adds no
quote over the row pass and misses none on its own ground, at about a sixth of the calls and seconds. *What it
cannot show:* whether the narrower question finds statements the row pass passes over, or leaves out the row pass's
off-target quotes, on real assessments that state objectives in varied ways; one synthetic course and two planted
sentences cannot separate them. Per-call time here (55–70 s) includes queueing on the shared host. No pilot data used.

**65 · READY. E12, varied engagement options and interaction modes** (SPEC §05; 3.1.3 ENIN 7 · ENIN 8, Tier C).
Context for a reviewer's judgement: located passages describing the kinds of interaction an activity offers
(self-reflection, one-on-one, small group, whole class) and the options a learner is given, with counts of their
distribution. Tier C: no rating is proposed or pre-selected, whatever comes back. The same scope note as 64 applies:
RSI 15 and 16 already get a row pass; measure what the topic pass adds over it on the sample course.

*As built 2026-12-15 (PR #90), DONE.* `sightline.extract.extractors.E12EngagementModes`, Tier C, registered, run
from `python -m sightline.extract --extractor E12`; the batch still runs no topic extractor (item 67). Kinds: pages,
the syllabus, assignments, quizzes, discussions; not announcements. It asks for the sentence describing how learners
take part in an activity (on their own, with one other person, in a small group, with the whole class) or a choice
they are given. Each verified quote carries, by word table and never by the model, the modes it names, whether it
names the instructor, peers, a choice; the summary counts quotes per mode (every mode at zero too, a quote naming none
under "no mode named by the table", never guessed into one), and the drafted question proposes no rating.
*The measurement* (`scripts/measure_topic_vs_row.py --item 65`, results and method in
`measurements/65-e12-topic-vs-row/`): sample course, `qwen4:35b-a3b-q4_K_M` (digest `2590105c1e3f`), thinking on,
one run of every subject, a positive control, and a second run of E12.

| subject | calls | seconds | verified | discarded | with two planted sentences: verified (planted) |
|---|---|---|---|---|---|
| E12 | 13 | 828 (run 2: 815) | 17 (run 2: the same 17) | 0 | 18 (both) |
| ENIN 7 row pass | 15 | 966 | 17 | 0 | 20 (both) |
| ENIN 8 row pass | 15 | 931 | 6 | 0 | 8 (both) |
| RSI 15 row pass | 15 | 1008 | 17 | 0 | 20 (both) |
| RSI 16 row pass | 15 | 943 | 6 | 0 | 8 (both) |

ENIN 7 and RSI 15 share their criterion text word for word, as do ENIN 8 and RSI 16, and each pair returned the same
spans and completion tokens; with E12's two identical runs, the run-to-run floor on this host is zero. *Overlap:* the
ENIN 8 / RSI 16 pass's 6 quotes are all in E12's 17. Against ENIN 7 / RSI 15, E12 has 4 the row lacks (three
instructions and "You may consult the reading while you work") and the row has 6 E12 lacks (the Course Schedule's
four activity names, an office-hours line, a reading instruction); none of those 10 names a mode or a choice. E12's
counts on the course: self-reflection 2, one-on-one, small group and whole class 0, no mode named 15; peers 4, a
choice 1. In the control they moved as planted (one-on-one 1, small group 1, a choice 2). Each row pass's one discard
in the control is the prompt's own document header, quoted back and refused. *What it shows:* E12 holds everything
the interaction row finds plus the counts by mode, which no row pass computes, at 13 calls against 15 per row.
*What it cannot show:* whether the word tables read real courses' interaction language (a breakout room, a
think-pair-share, a peer review naming no partner); one synthetic course cannot. No pilot data used. *Also fixed
here, because it turned this PR's CI red:* the detector integrity guard's D99 drill read the once-per-process ledger
inside its registry snapshot, so on a `pytest -n 4` worker that reached the drill first the ledger was built with D99
registered and four registry tests "raised while being observed"; the drill now reads the ledger before defining D99.

**66 · NEEDS MEASUREMENT (decided 2026-12-14, operator). Row 14's criterion, decomposed into computed components.**
RSI 14 ("expectations for timely and regular interaction with the instructor are clearly stated") and 3.1.3's ENIN 2
and ENIN 4 are Tier B and bind no capability; E03 (built) and the row pass locate and quote the passages. The goal is
to move the row toward Tier A as far as measurement supports, and no further.

*Why not Tier A by fiat.* A Tier A row is rated from what a parser finds, and a missing finding is the defect: here,
"no stated expectation". Any detector for this is a pattern heuristic, so its absence is *not found by this
pattern*, never a conclusive claim (development rule), unless its recall is measured to make absence meaningful.

*The decomposition* (SPEC §01: subjective criteria become near-objective extraction questions). "Clearly stated"
splits into four components, each computed with its locations:
1. a **feedback turnaround** for graded work ("graded within 7 days");
2. a **reply window** for messages ("I respond to email within 48 hours");
3. the **channels** for help named (office hours, email, a Q&A forum);
4. **where** they are stated: orientation material (syllabus, start-here, the first module) or later.
The likely shape is a vocabulary tag (e.g. `interaction_expectations`) and a Tier B detector reporting the four
components found / not found by pattern, with locations, beside E03's quotes: **B with a computed checklist**.

*The measurement, when it can run* — on the pilot's runs of courses with completed human reviews (the operator is
supplying them; item 50's corpus). Ideally each reviewed course also records, per component, present yes/no and
roughly where. Records and course data stay on the pilot host; only aggregates are committed.
- **Recall:** on courses rated Sufficiently Present on row 14, the share of credited statements the patterns find.
- **Agreement:** how the component pattern (all four present; how many in orientation material) lines up with the
  human rating, against item 24's human-to-human baseline (72–91%).
*Outcome, decided on the numbers:* (i) B with the checklist, the patterns as specified; or (ii) a proposal to make
row 14 Tier A, with the rule and its measured agreement written into the pack's map; or (iii) not worth a detector,
the row stays as it is. The harness and the aggregates are committed whichever it is.

*The guard on method:* reviewed courses calibrate the detector against human judgement. They are never a template a
course is scored against ("resembles a well-reviewed course"), which would be the ranking SPEC §11 and item 20's
decision rule out. The same method applies to any other Tier B row proposed for promotion.

**62 · FILED 2026-12-14 by the operator (interactive). READY, DONE (PR #84). A runner test that waits a fixed 50 ms
fails under CI load.** `tests/test_runner.py::test_resume_all_works_through_what_a_restart_found_one_at_a_time`
failed once on `main` (push run 5669, at `7bc2414`, PR #75's merge) and passed on the same tree in the PR's run
(5668) and in every run since (5670, 5672). That run's suite took 6 min 14 s against a usual ~2.5 min: casper was
loaded.

*What happens.* The test resumes two runs, awaits the event the handler sets on its **first** call, then sleeps a
fixed `0.05` s and calls `runner.shutdown()`, assuming both runs finished in that time. Under load the second had
not: the captured log reads `resume_cancelled_on_shutdown` then `run_cancelled_on_shutdown` for the second run, and
the assertion found it `INTERRUPTED`, not `SUCCEEDED`. Cancelling a run still in flight at shutdown is the runner's
intended behaviour (the next test, `test_shutdown_stops_the_resume_before_it_reaches_the_next_run`, asserts it), so
the defect is the test's timing assumption, not the runner.

*The fix.* Wait for the condition, not a duration: have the handler signal when it has seen the second run (or wait,
with a generous timeout that fails loudly, until both runs reach a terminal status), then shut down. Grep the suite
for the same shape — an `asyncio.sleep` of a fixed small duration standing in for "the background work finished" —
and fix any other instance in the same PR. *Proof:* the test passes under artificial load (e.g. the suite under
`pytest -n` at several times the CPU count, or a deliberate delay injected in the handler before the second run
completes) where the current version fails.

*Not here:* any change to the runner itself.

*Done (PR #84).* The test now polls the store until both runs are in `TERMINAL_STATUSES`, with a 30 s ceiling
that fails loudly with each run's state, and then shuts down. The runner is unchanged, and
`test_shutdown_stops_the_resume_before_it_reaches_the_next_run` is untouched: it still asserts that shutdown cancels
a run in flight.

*The same shape elsewhere.* In `tests/test_runner.py` the other sleeps are the handler bodies of tests that shut
down mid-run on purpose (`sleep(30)` twice, `sleep(5)`) or a bare yield (`sleep(0)`). None of them assumes
completion. Elsewhere in the suite, `tests/test_ownership.py::test_an_orphaned_run_is_recovered_and_resumed_exactly_once`
had the same shape: `resume_all()`, a fixed `sleep(0.1)`, `shutdown()`, then an assert of `succeeded`. It now
waits the same way. Other top-level fixed sleeps were read and left alone, because none of them waits for work
to finish:
- `test_ownership.py:438` gives two submitters time to contend, and the test passes either way.
- `test_llm_pulls.py:141` sleeps before a shutdown that asserts cancellation.
- `test_run_screens.py:354` and `:371` assert that a run is *still* queued.

*Proof.* Each round ran the test 200 times as parametrized copies under `pytest -n 4`, alongside CPU-burning
processes on a 24-core host. The harness and its outputs are in the lane's `runs/62-2026-12-15/`.

| version | burners | failures / 200 |
|---|---|---|
| old (`origin/main` at 82897a4) | 48 | 2 |
| old | 96 | 16, 12, 13 |
| new | 48 | 0 |
| new | 96 | 0, 0, 0 |

Every old failure was this item's assertion: the second run was `INTERRUPTED`, not `SUCCEEDED`. The ownership test
passed 210 of 210 runs (70 × 3 cases) under 96 burners on both versions, so its fix prevents a failure that was
never observed.

**61 · FILED 2026-12-14 by the operator's decision (interactive). READY, DONE (PR #75). The shared model host's
model and context window.** The model host the pilot uses moved to one shared model,
`qwen4:35b-a3b-q4_K_M`, on 2026-12-10 (`~/docker` I335) and deleted every other model but a few
(I333; `llama3.1:8b`, `gemma4:e4b` and `gpt-oss:20b` are gone). Sightline names no default model —
each instance chooses one on Settings, and that stays — but its examples, its `--model` help text
and its recommended list still named removed models, and nothing told an operator that the host's
clients must match its context window.

*What it does:*
1. **Examples and help text** name `qwen4:35b-a3b-q4_K_M` (the batch, extract and rubric command
   lines, README, RUBRIC-PACKS, the binding-proposals script). **Recorded measurements are not
   rewritten:** a figure measured on `llama3.1:8b` stays a figure about `llama3.1:8b`.
2. **`recommended.yaml`** replaces `qwen3:30b` with `qwen4:35b-a3b-q4_K_M` (the list is at the
   twelve-entry ceiling, and qwen4 takes the same place: the large mixture-of-experts build). Its
   size, 36 981 025 185 bytes, is the layer sum of its registry.ollama.ai manifest, read
   2026-12-14; the target host's `api/tags` reports the same model at 36 981 025 364 (with the
   config blob). `/api/show` on the target host (Ollama 0.40.21) reports `completion, vision,
   tools, thinking` and a declared context of **1 048 576** tokens. The payload is not recorded as a
   fixture, so its evidence stays `expected`.
3. **The context window on a shared host.** The host's rule: a request whose `num_ctx` differs from
   the loaded runner's unloads and reloads the model, which for the shared model evicts it for
   every other client. Its runner is loaded at 32 768. Sightline pins `OLLAMA_NUM_CTX` (default
   8192) on every call, so an instance on that host must set `OLLAMA_NUM_CTX=32768`. Documented in
   `.env.example`, the README's variable table and `docs/PILOT.md`. The code default is unchanged:
   Sightline is host-agnostic, and the pin's reason (an unpinned 1 048 576-token declaration) is
   stronger for qwen4, not weaker. Sightline sends no `keep_alive`, which the host's rules also
   require; that is unchanged.

*Not here:* any measurement on qwen4 (12b and 52 run on the pilot's corpus runs, and are now
qwen4 runs by default); a release (the operator cuts one after this merges, so the image the
pilot deploys carries 56, 57 and this).

**60 · FILED 2026-11-30 by item 59's measurement. NEEDS DISCUSSION: one decision, below.
`--export <file>`: acquire a course from a Canvas export file with no Canvas API.** Item 59
measured what this needs (`measurements/59-export-only/`), and this item builds it. Add
`python -m sightline.acquire --export <file>` and `python -m sightline.batch run --export <file>`
beside `--bundle`. Each reads a Common Cartridge export (`.imscc` or `.zip`) that a person points
at, with no token and no request to Canvas. Each produces the normalized document through the same
`normalize()` the API path uses. Port the mapping in `cc_export.py`; do not import the harness.

*What it must do, each part measured by 59:*
1. **Payloads.** Map every field the normalizer reads as `cc_export.FIELD_MAP` says, including the
   named mappings: module item class names to API types, tab constants to ids and labels, bodies
   out of whole HTML documents, topic text unescaped, `conclude_at` to `end_at`, and the course id
   from `context.xml`. CC identifiers stand where Canvas ids would.
2. **Assignments as the API lists them.** Include the assignment that a graded quiz or graded topic
   embeds (191 in the sample), with its description taken from the quiz or topic. Otherwise D09
   reports them as activities without a description.
3. **Link tokens.** Rewrite `$WIKI_REFERENCE$`, `$CANVAS_COURSE_REFERENCE$`,
   `$CANVAS_OBJECT_REFERENCE$` and `$IMS-CC-FILEBASE$` to course-relative paths, and unquote file
   paths. Tokens appear in 612, 210, 114 and 107 of 1,743 bodies in the sample.
4. **Examination records.** Every record says `source: export` and names its carrier file. A
   missing carrier is `empty`, because Canvas writes none for a course without that collection;
   the detail says the reading assumes a whole-course export. **Outcomes are the exception.** An
   export without `learning_outcomes.xml` records outcomes as `skipped`, with the reason that
   such an export does not say whether the course defines outcomes. 0 of 24 carried the file, so
   D11 is never clean on it.
5. **Gaps are `NOT_EXAMINED`, never clean.** D05 needs posting or update dates and an export
   carries neither. On export input its result is `NOT_EXAMINED`, with the reason. No other
   detector or extractor reads a field the format lacks (59's table).
6. **Deep links**, per the decision below. Whatever it is, the document never holds a path built
   from a CC identifier. Any link that is not item-level is `link_exact=False`.
7. **Bytes and data.** The archive is unpacked by `extract_archive` under `SIGHTLINE_DATA_DIR`,
   and `ExportFileSource` reads it as item 26 does. The base URL is the configured
   `CANVAS_BASE_URL`, as on the API path. `context.xml`'s `canvas_domain` is the institution's
   host and is not read.
8. **Tests are synthetic.** Write `examples/sample-course` as an export (59's `build_export`,
   ported into the suite's fixtures). Through `--export`, every detector must equal `--bundle`
   except D05 (`NOT_EXAMINED`) and the embedded-assignment differences 59 names. Extractor prompts
   must be identical as a multiset. Every location is either item-level or `link_exact=False`.

*The decision: item-level links (SPEC §08) for assignments, quizzes, topics, modules, module items
and files.* An export names these only by `g` + MD5 of the Canvas global asset string.
- **(i) Recover the Canvas id by searching that hash.** Measured: 4,348 of 4,362 identifiers
  across 9 kinds, all below 10⁸, and 8 s for a search to 2 × 10⁷ with 16 workers. It relies on
  Canvas's undocumented identifier scheme. A miss, or a future salt, falls back to (ii).
- **(ii) Link to the collection's index page** (`/courses/{id}/assignments`, …) with
  `link_exact=False`, as an export-only file already does. SPEC §08 would then have to admit
  non-item links for export input.

Until this is decided, the item stays out of the queue.

**59 · FILED 2026-11-30 by the operator's decision (interactive). MEASURED 2026-11-30, DONE (PR #74). Acquire a
course from a Canvas export file alone, with no Canvas API.** Today a course reaches Sightline only
through the API. `python -m sightline.acquire` takes a course id or URL, or `--bundle`, the
normalized format `examples/` uses. A content export is read only as a supplement to the API
(`acquire/archive.py`, ported from AccessLens). AccessLens already holds real course exports and
scans them. Reading an export file directly would let both applications be tested on the same
courses with no live Canvas and no token. It would also let a measurement session use those
courses. It does **not** replace the pilot's corpus runs: 12b and 52 need the calibration courses
and their human ratings.

*The measurement.* Over a sample of real exports held outside the repository, measure what the
export alone gives each part of the pipeline. Take each collection the normalizer builds (pages,
modules and their order, assignments, discussions, quizzes, announcements, the syllabus, files,
course settings, the front page) and each registered detector and extractor. For each, record
whether the export carries what it reads, carries it in a different shape, or does not carry it.
Do the same for the deep links the report needs: can a location be stated without the API's ids?
The sample is the one AccessLens's item 205 drew; its location is in the queue entry, not here.
Then compare: on a synthetic course that `examples/sample-course` can be exported as, run each
detector and extractor with both inputs and compare the results. The harness goes in
`measurements/59-export-only/`. Its self-test pins a synthetic export.

*Outcomes.* (a) The export carries what the detectors and extractors need, give or take named
gaps: a build item follows, `--export <file>`, with every gap shown in the examination states as
`NOT_EXAMINED` and the reason, never as clean. (b) The gaps are too wide: record the numbers and
close the item.

*Constraints.* Nothing committed names a course, page, person, URL, the institution or its Canvas
host: this repository is public. Only aggregate counts per collection and per detector leave the
data directory. The exports are mounted read-only and never copied under `SIGHTLINE_DATA_DIR`'s
committed paths or `examples/`. No live Canvas and no model host. Extractors run with the
recorded-fixture transport only, or are reported by what they would read.

*Measured 2026-11-30 (PR #74): outcome (a).* The harness, its self-tests (each fails both ways
and refuses to report otherwise), `results.json` and the generated `tables.md` are in
`measurements/59-export-only/`; `README.md` there has the method and the limits. The sample: 24
exports, 8.69 GiB uncompressed. Two of them are empty shells. The Canvas course id is in
`context.xml` in 24 of 24.
- **Collections:** 13 of 14 carried. Outcomes are in no export, and whether any of the 24 courses
  defines outcomes is not determinable without the API.
- **Fields the format lacks:** `updated_at` everywhere, `posted_at`, reply counts, tab
  `visibility`, the course's `workflow_state` and `time_zone`, and `page_id`.
- **Detectors:** 35 of 37 give the `--bundle` result exactly on the sample course read from its
  own export. D05 loses posting dates and stops discarding an earlier offering's announcement.
  D06's findings and counts match and only one label's wording differs. D11 reads outcomes.
- **Extractors:** 10 of 10 send identical prompts.
- **Deep links:** item-level from the export alone for the course, the syllabus and pages only.
  Every other object is named by a hash of its Canvas id, which a search recovered for 4,348 of
  4,362. The build is filed as **60**, NEEDS DISCUSSION on that one decision.

Per collection, over the 24 (one row per collection the normalizer builds):

| Collection | Present / empty / absent (of 24) | Items | Fields the format does not carry |
|---|---|---|---|
| announcements | 20 / 0 / 4 | 252 | `discussion_subentry_count`, `posted_at`, `updated_at` |
| assignment_groups | 24 / 0 / 0 | 103 | — |
| assignments | 22 / 0 / 2 | 642 | `updated_at` |
| course | 24 / 0 / 0 | 24 | `time_zone`, `workflow_state` |
| discussions | 13 / 0 / 11 | 86 | `discussion_subentry_count`, `posted_at`, `updated_at` |
| files | 22 / 0 / 2 | 3,318 | `updated_at` |
| front_page | 9 / 13 / 2 | 9 | — |
| modules | 21 / 0 / 3 | 339 | — |
| outcomes | 0 / 0 / 24 | 0 | — |
| pages | 22 / 0 / 2 | 1,055 | `page_id`, `updated_at` |
| quizzes | 14 / 0 / 10 | 127 | `updated_at` |
| rubrics | 15 / 0 / 9 | 106 | — |
| syllabus | 21 / 0 / 3 | 21 | — |
| tabs | 24 / 0 / 0 | 829 | `visibility` |

Per detector (reads from code; parity with link tokens rewritten):

| Detector | Collections it reads | Export-only | Parity on the sample course |
|---|---|---|---|
| D01 | syllabus, pages | runs | identical |
| D02 | syllabus, files | runs | identical |
| D03 | modules | runs | identical |
| D04 | pages, syllabus | runs | identical |
| D05 | announcements | gap: `announcements.posted_at`, `announcements.updated_at` | differs (findings 1 → 1, subjects 1 → 2) |
| D06 | tabs | runs | differs (findings 3 → 3, subjects 13 → 13) |
| D07 | assignment_groups | runs | identical |
| D08 | assignments, rubrics | runs | identical |
| D09 | assignments, quizzes, discussions | runs | identical |
| D10 | assignments, quizzes, discussions | runs | identical |
| D11 | outcomes, modules | gap: `outcomes` | identical |
| D12 | modules, assignments | runs | identical |
| D13 | syllabus, pages | runs | identical |
| D14 | syllabus, pages, announcements | runs | identical |
| D15 | quizzes | runs | identical |
| D16 | quizzes, assignments | runs | identical |
| D17 | discussions | runs | identical |
| D18 | pages, syllabus, announcements, discussions | runs | identical |
| D19 | assignments, quizzes | runs | identical |
| D20 | quizzes, discussions, pages, announcements | runs | identical |
| D21 | pages, assignments, quizzes, discussions, announcements | runs | identical |
| D22 | pages, assignments, quizzes, discussions, announcements | runs | identical |
| D23 | pages, assignments, quizzes, discussions, announcements | runs | identical |
| D24 | pages, assignments, quizzes, discussions, announcements | runs | identical |
| D25 | pages, assignments, quizzes, discussions, announcements | runs | identical |
| D26 | pages, assignments, quizzes, discussions, announcements | runs | identical |
| D27 | embeds, files | runs | identical |
| D28 | pages, assignments, quizzes, discussions, announcements, files | runs | identical |
| D29 | pages, assignments, quizzes, discussions, announcements, files | runs | identical |
| D30 | files | runs | identical |
| D39 | embeds | runs | identical |
| D40 | modules, pages, assignments, quizzes, discussions, announcements | runs | identical |
| D41 | pages, assignments, quizzes, discussions, announcements | runs | identical |
| D42 | pages, assignments, quizzes, discussions, announcements | runs | identical |
| D43 | pages, assignments, quizzes, discussions, announcements | runs | identical |
| D44 | files | runs | identical |
| D45 | modules, pages, assignments, quizzes, discussions, announcements | runs | identical |

Extractors E01–E10 read bodies, titles and module paths of the kinds they declare; all run on
export-only input, and all 10 send identical prompts on the sample course (multiset; the order
differs because artifacts sort by id).

**58 · FILED 2026-11-27 by the operator's decision (interactive), sightline's half of `~/docker`
I66. DONE 2026-11-27 — PR #70. CI's plain pytest step runs with `pytest-xdist -n 4`.**

- **Step duration, from the Actions API (`/actions/runs/{id}/jobs`, the `pytest` step), last 3 green
  full-lane runs on `main`:** run 4495 (`98be99f`) **8m07s** on casper; run 4490 (`b045244`)
  **5m06s** on chromaserv; run 4154 (`6cce74a`) **9m38s** on chromaserv. All over I66's ~3 min
  bar, so the change goes ahead. (The detector guard, re-running one file serially, is a further
  51 s to 1m44s and stays as it is.)
- **Locally, `/tmp/sl-` worktree of origin/main `f826164`, 24 threads:** serial **2333 passed, 3
  skipped, 0 failed in 305 s**; `-n 4`, three runs, **2333 passed, 3 skipped, 0 failed in 82 s, 78
  s, 78 s**. The counts are identical and the same three tests skip (no live token, no `.env`, the
  sample-report byte comparison on another pango). No test failed in parallel, so none was named or
  changed; `grep` finds no fixed port and no shared scratch path in `tests/`. Warnings read 3 →
  12 because each worker prints the same three (a count, not a new warning). Order-dependence
  (`-p randomly`) is out of scope and was not tried. Sample: 1 serial + 3 parallel runs of one
  machine, so the speed-up (3.9x here) is not a prediction of the runner's.
- **The job's CPUs.** The runners' configs: chromaserv's dind is `cpus: 6` with `capacity: 4` job
  slots, casper's `cpus: 5` with `capacity: 3`, so each can give a lone job at least 4 CPUs and
  gives less when its slots are full. The workflow's `pytest` step now prints `nproc` and
  `/sys/fs/cgroup/cpu.max` before it runs. **Reading on casper (PR #70's run): `nproc=8`,
  `cpu.max=max 100000`**: the job container sees the host's 8 threads and no cgroup quota of its
  own, so the 5-CPU bound is the dind's, outside the job; `nproc` is not the budget. chromaserv's
  reading is **not taken**: all three runs of the changed workflow (PR runs 4499 and 4500, the first
  push run 4501) landed on casper, and a run cannot be steered onto a runner. It prints in the log
  of whichever job chromaserv next gets; read it there before raising the 4. The number stays fixed at 4, never `auto` (I66's rule).
- **After, on CI, the same suite (2332 passed, 4 skipped on both):** serial on chromaserv, `main`
  push run 4498 (`f826164`, the base): the `pytest` step **4m53s**; `-n 4` on casper, this PR's run
  4499 (`a0ff337`): **2m38s** (the pytest line says 156.60 s). The runners differ, and casper ran
  8m07s serial on 4495, so the ratio is about 3.1x on casper (8m07s → 2m38s, though 4495 ran
  fourteen fewer tests) and 1.9x across runners; a same-runner pair is not available from one PR.
  The whole `test` job: 4m31s. **The first push run on `main` after the merge
  (run 4501, `3db34de`, casper): `pytest` step 2m35s (152.15 s), 2332 passed, 4 skipped; PR run
  4500 (the second push to the PR, casper): 2m22s (139.97 s), same counts.** Casper's three
  `-n 4` runs: 156.6 s, 140.0 s, 152.2 s, none failed. The dependency-sync step took 4 s, so the
  two new packages cost the job nothing measurable.
- **The change.** `pytest-xdist>=3.6` in the `dev` extra; `uv.lock` gains `pytest-xdist 3.8.0` and
  `execnet 2.1.2` and nothing else (24 added lines; `uv lock` under uv 0.12.10 also dropped twelve
  unrelated `greenlet` wheel entries, which were put back by hand because the lock diff must touch
  only the new packages). `-n 4` on the `pytest` step only; the docs lane's Markdown tests, the
  detector integrity guard and the image job's `docker run` are serial as before. The runtime image
  is unchanged (a `--no-dev` sync installs no pytest, xdist or execnet); the dev image grows by the
  two packages. Dependency licences are read from the lock's packages at merge: both are MIT.
Shares the cause: none — a per-repo CI speed choice; abtidy's half is its PR #144, van1sh and
accesslens are I66's.

**57 · FILED 2026-11-27 by item 56's session. READY — decided 2026-11-30 (operator, interactive). DONE 2026-11-30 — PR #73.** The batch loop's catch-all
(`src/sightline/batch/runner.py`, the `except Exception` after `StageError` in the per-course stage
loop) writes the exception's **message** into the course's failure reason: `f"The {stage} stage
stopped with an unexpected {type}: {exc}"` goes to `set_course_status(..., error=...)`, the
`stage_failed` event's `summary`, and the run page. Measured during item 56 on origin/main `98be99f`:
a probe extractor raising `ValueError("probe: synthetic crash quoting course text")` left the course
`failed` with exactly that text in `course.error`. `scrub` runs on the way into the store, so a
registered host or token does not survive, but course text does, and item 27's rule (SPEC §11,
*Silent under-detection*) is that a crash reaches reviewer surfaces as its type and code location,
never its message. Item 56 removed the extract stage's own crashes from this path; detect, project
and score crashes not contained in their own layer still reach it. The decision: whether the run
page may show a crash's message (it helps whoever debugs it, and the store is local), or whether it
follows item 27 and names the type and `raised_at` location, with the message left in the log.
Shares the cause: none — sightline's own batch loop.

*Decided 2026-11-30 (operator, interactive): follow item 27.* When a stage crashes in a way its own
layer does not contain, the course's failure reason (`course.error`, the `stage_failed` event's
`summary`, the run page) names the exception **type** and its `raised_at` code location. The message
and traceback go to the log only, scrubbed at the call site. Build: change the batch loop's
catch-all in `src/sightline/batch/runner.py`. Tests fail first on origin/main: a probe stage raising
`ValueError` with a sentinel message leaves no trace of the sentinel in the store, the event or the
rendered run page. They show the type and location there, and show the sentinel in the log, scrubbed.
`StageError`'s own reasons, which are composed and not quoted, are unchanged. Stored runs from
before still load and render.

*Built 2026-11-30 (PR #73).* The catch-all now calls `BatchRunner._crashed`. The reason reads `The
{stage} stage stopped with an unexpected {Type}, raised at {raised_at}.` and the remedy says that the
message and traceback are in the run log. `stage_crashed` carries `error_type`, `raised_at`, and the
scrubbed `error` and `traceback`. `tests/test_stage_crash.py` (8) and 3 run-page tests in
`tests/test_run_screens.py`: the 6 probe tests fail on origin/main (the sentinel was on the page and in
`course.error`) and turn red again under a mutant that puts `{exc}` back. The pins cover a
`StageError` reason (byte-identical), `BatchAborted` from a model-host error (the batch is still
interrupted, with no `stage_crashed`), Ctrl-C (it still propagates), and a reason an earlier build
stored (it loads unchanged). The run page was screenshot-QA'd at 1400px and 390px (no overflow).
SPEC §11 *Silent under-detection* names the rule.

**56 · FILED 2026-11-27 by the operator's decision (interactive), from item 27's handoff
(2026-09-28). DONE 2026-11-27 — PR #69. One extractor's crash no longer takes the whole
extraction with it.**

- **Measured first, on an extract of origin/main `98be99f`** (harness:
  `~/docker/overnight/projects/sightline/runs/56-2026-11-27/probe.py`; recorded Ollama transport,
  `examples/sample-course`, one verifiable quote per answer so the quote check ran on every passage).
  A probe extractor `E99` raising `ValueError` beside the 10 shipped extractors: from `accept`,
  `run_extractors` raised and produced **0 of 11** results; from passage selection, **0 of 11**. One
  of three routed rows raising through `answer_requests`: **0 of 3**. Through the batch: the course
  **failed** at the extract stage, **no review was written**, and its **37 detector results** went with
  it. The extract CLI: an uncaught traceback, nothing printed. Nothing above the runner contained it:
  the pipeline catches `ModelHostError` only, and the batch loop's catch-all fails the course (item 57).
- **After: 11 of 11** for both probes, the other 10 results identical (latency aside) to a run without
  the probe; **3 of 3** rows, the other 2 identical; the batch course **succeeds** with all 37
  detector and 11 topic results in its review; the CLI prints all 11 and exits 1.
- **Contained in `run_extractor`, per extractor over one course**, which the topic pass, every routed
  row and every router run go through. Per passage was not needed: the measured loss was every other
  extractor and row, not the rest of one extractor's passages. A crash discards that one extractor's
  partial work: like item 27's detectors, a broken extractor's half-result is not evidence.
  `ModelHostError` (the `FATAL` run conditions among it) and `BaseException` still propagate, both
  pinned by tests.
- **Reported as item 27 reports a detector**: `NOT_EXAMINED`, `found_nothing` and `complete` false,
  with the new `ExtractorResult.crashed` naming the exception type. The reason carries the type and
  code location (`detect.runner.raised_at`, made public for this); the message and traceback go to the
  log as `extractor_crashed`, scrubbed at the call site. `crashed` is written only when set, so
  results stored before this load unchanged and the committed sample's bytes do not move.
- **Named apart everywhere a reviewer reads it.** `ExtractionReport.statement()`: `N crashed and
  could not run (…)` before the call counts. The extract stage's statement and detail (`crashed`,
  `rows_crashed`; `rows_answered` no longer counts a crashed row). A crashed routed row's review line
  is new: `B.quotes_crashed` / `C.question_crashed`. Before this it would have rendered
  `quotes_nothing_examined`, which says the *course* held nothing. The closing narrative's limits now
  name such rows (`D.narrative_evidence_crashed`). Screenshot-QA'd at 1400px and 390px on the review
  screen (no horizontal overflow).
- **Tests**: `tests/test_extract_crash.py` (13) and one in `tests/test_voice.py`. On origin/main 11 of
  the 13 fail (the other 2 pin that a host condition and Ctrl-C still end the run); removing the
  `except Exception` from `run_extractor` turns the same 11 red. A crashed extractor's model calls
  are in the log and not in the report's call count.
- **Recorded, not changed**: the batch loop's catch-all still stores a crash message from other stages
  (item 57).

**55 · FILED 2026-11-27 by the operator's decision (interactive), from item 48's handoff
(2026-11-05): the register lint walked local-mode pages only, so the person page's sentences were
read by hand. DONE 2026-11-27 — PR #68. The register lint now reads item 48's sign-in-only
surfaces.** `tests/test_register_lint_signin.py` renders them as the admin, Alice, Bob and Carol
(the `signin` harness of `tests/test_per_user_bindings.py`, fake people only) and runs the same
element-by-element pass as item 22's (`lint_register`, factored out of
`test_the_register_lint_passes_over_every_new_page` without changing what that test asserts): the
grading, aggregate and self-assessment rules and the percentage check, with the pack's own text and
every person's display name masked as verbatim. The states: the person page for a person with an
accepted acceptance and a reverted one in the history; for a person who only proposed (nothing
accepted); for `local`; for a key that names nothing (404); for bindings made over an earlier build's
rubric (the stale banner); and for a record that cannot be read (500); `/rubrics` and `/rubrics/{pack}`
as the admin with `#people` populated (the people list, the `(everything accepted before sign-in)`
hint, and the unreadable-record banner); both pages as Alice (the signed-in sentences) and as Bob
while Alice is proposing. **13 pages, 347 elements read** (38, 19 and 27 on the three person pages);
a floor of 15 on each person page and 300 overall. No page broke the register, so no template or bank
wording changed. `rubric_person.html` and `_bindings.html` joined the template list of the confidence
scan (`test_no_confidence_shaped_word_is_on_any_page_or_in_any_template`), and the same scan runs over
the rendered pages. Proof it reads: two sentences the register forbids, planted into the rendered person
page's HTML (as a paragraph and as a list item), each fail the pass; dropping the person page, or the
admin's `#people` page, from the walked set fails with "not walked", and a page whose `<main>` is empty
fails with "read nothing". Forcing the person page out of the set by hand failed five of the six new
tests. **Other pages only sign-in mode renders that no lint test reads, recorded and not extended
to:** `signin_refused.html` (item 51's 403 for someone in neither group); `settings.html`'s sign-in
branches (item 44's reviewer section, "Your Canvas API token", the admin-only instance sections, item
45's per-person token); `runs.html`'s sign-in sentences and the admin's "Started by" column (item 45);
`run_missing.html` as a non-owner reaches it; and the New run screen's rubric picker and the proposal
set page (`proposals.html`) in sign-in mode, whose wording is the local mode's but whose data is a
person's own.

**54 · FILED 2026-11-27 by the operator's decision (interactive), from a defect item 24's session
noted and did not file (its handoff, 2026-10-29). DONE 2026-11-27 — PR #67. The near-boundary
legend said the lowest margin is *wider*, and an effort-cost override could make that false.**
`EffortModel` only checks each margin is a finite non-negative number, so an override with
`lowest <= between_bands` loaded and the legend then stated a comparison the applied margins did not
satisfy, on both surfaces that print it (the PDF and the review screen). The legend is now chosen
from the `EffortModel` the marker was computed with: strictly wider keeps the sentence byte for
byte; equal or narrower gets the bank phrase `near_boundary_legend_level`, which states both margins
and the disagreement figure and makes no comparison. An override is still not refused at load time —
the margins are uncalibrated and the operator's to set. Tests: the exact default text, the equal and
inverted cases, and one test through each surface; forcing the "wider" phrase fails five of them.

**53 · FILED 2026-11-21 from `~/docker` TODO I295 (operator, interactive). DONE 2026-11-21 — PR #65
(the workflow) and PR #66 (the docs-only proof). A docs-only pull request runs a light CI lane, and
two roadmap items sharing a number fail CI.** I295's decision is
final: docs PRs land on their own and right away, because this file is the only number registry and
a number filed on an unmerged branch is invisible to the next session. So CI makes them cheap
instead. Six of this repository's 25 merges in the 30 days to 2026-11-21 were Markdown only, and
each ran the full suite (about eleven minutes locally) and both image builds.

*As built.* The template is van1sh's `changes` job.
- **`changes`** (`pull_request` only) runs `scripts/ci_docs_only.py BASE HEAD` on the runner's own
  `python3`. It diffs from the merge base with `--no-renames` (a `.py` renamed to `.md` lists both
  names) and sets `docs_only=true` only when every path is Markdown that nothing reads as input.
  An empty diff, a git failure or a missing sha is `false`, and the script always exits 0.
- **Markdown that counts as code**, found by reading `src/`, `tests/`, `scripts/`, the workflows,
  the Dockerfile and `pyproject.toml` (there is no `tools/`): `README.md` (the package `readme`,
  copied by both images, read by `tests/test_canvas_scopes.py` and `tests/test_agreement.py`);
  `docs/SPEC.md` (copied by the dev image, read by `tests/test_sample_course.py`,
  `tests/test_extract_extractors.py` and `tests/test_agreement.py`); everything under `examples/`
  (`examples/README.md`, `examples/sample-course/README.md`: the sample course is a fixture,
  `tests/test_sample_course.py` reads its README, `tests/test_agreement.py` scans the tree, both
  images copy it); everything under `assets/` (`assets/fonts/README.md`: both images copy the
  directory). `docs/ROADMAP.md` is not on the list: its one reader is the number check, which runs
  in both lanes. `tests/test_ci_docs_only.py` keeps the list true: every Markdown file a Dockerfile
  `COPY` reaches, and the package readme, must classify as code.
- **The five required jobs** (`lint`, `format`, `test`, `secrets`, `image`) keep their names and
  always report: `lint`, `format`, `test` and `image` are `needs: changes` with `if: always()`, and
  only their heavy steps carry `if: needs.changes.outputs.docs_only != 'true'`. A failed or skipped
  `changes` leaves the output empty, which is the full run; a push to `main` never runs `changes`.
  Branch protection's five required contexts were read before and after and did not change.
- **The light lane still runs:** `secrets` in full (it does not depend on `changes`); the number
  check; and, in `test`, the project install and the test files that read Markdown
  (`ci_docs_only.py --markdown-tests`: `test_agreement`, `test_canvas_scopes`, `test_ci_docs_only`,
  `test_dockerignore`, `test_extract_extractors`, `test_roadmap_numbers`, `test_sample_course`).
  A test guards the list: any test file naming a `.md` file in a string literal must be on it. It
  skips `ruff`, `black`, the PDF libraries, the full suite, the detector integrity guard and all of
  `image`'s docker steps.
- **`scripts/check_roadmap_numbers.py`** reads the `## Status` table, the registry: one row per
  item, the first cell a number with an optional sub-letter (`12a` and `12b` are two items). The
  notes repeat numbers on purpose and are not read. A file with no rows there is refused. There
  were no duplicates on `main` when it landed, so its allowlist is empty. It runs in `lint`, both
  lanes, on the runner's `python3` before any install.
- **Tests that failed first:** both test files error with the scripts absent, and nine mutants
  (duplicate threshold, sub-letter dropped, wrong heading, `.md` test, a non-Markdown path
  ignored, the code-Markdown list emptied, an empty diff passing, renames detected, the diff from
  the base tip instead of the merge base) each turned their test red.
- **Proved.** PR #65 (run 4147) ran the full lane: `changes` read 8 paths and said `false`, the
  suite ran (2306 passed, 4 skipped) and both images built. The push run after it (4149) skipped
  `changes` and ran in full. PR #66 changes only this file and is the light lane's proof: its
  timings are in its description and in `~/docker` I295. The comparison is PR #64
  (`docs/RELEASING.md`, `docs/ROADMAP.md`), the last docs-only PR before the change: run 3576 took
  564 s, nearly all of it `test` (562 s on casper). Branch protection's required contexts read
  identically before and after #65 merged.

**22 · DONE. Part 1 2026-09-29 (PR #32): model-proposed bindings with a command-line review.
Part 2 2026-10-30 (PR #49): the screen that proposes, confirms and reverts them.**

*As built (part 2, PR #49).* SPEC §09 *As built (item 22, part 2)* is the description; in short:
- **Screens:** `sightline.rubric_screens` — `/rubrics`, `/rubrics/{pack}` (bindings in force with
  their coverage, revert, *Propose bindings* and its progress, kept sets, history) and
  `/rubrics/{pack}/proposals/{set}` (the confirmation screen). A *Rubrics* entry in the navigation;
  the New run picker links each choice to its page.
- **Propose:** `sightline.proposing` runs `propose()` in the app (new optional `progress`
  callback), review model from Settings, client at concurrency 1. Refused while a run executes
  (`new_run.active_runs`, item 43's live owner); Start refused while proposing
  (`new_run.proposing_blocker`); each names the other. Progress: rows to ask, asked, could not be
  asked.
- **Confirm:** every 2026-09-08 decision as part 1 recorded it; *Accept* is offered only after the
  delta of exactly the checked set is shown (a hidden token compares the two). Accept and revert
  record `current_reviewer`, the time, the numbers and the delta, and are refused without a
  Reviewer.
- **Apply:** `sightline.rubric.accepted` — states under their sha256 digest, an append-only
  history, `resolve_pack` the one resolver (views, `python -m sightline.batch`,
  `sightline.batch.service`, `sightline.report.loader`). `runs.bindings_digest` is an added
  column; the review file names `pack.bindings` only when bindings were accepted, so the committed
  sample is unchanged.
- **Calls made, reversible:** a set is accepted once, as a unit (accepting changes the pack, so
  part 1's fingerprint refuses the rest; a revert reopens it); a state made over a shipped pack
  that has since changed is not applied to new runs, and the page says so; for a join-key pack
  (both shipped packs) `accept()`'s base mapping is `rubrics/maps/<pack>.yaml` with the bindings
  in force written in; part 1's failure prefix "the host failed:" became "the model host
  returned an error:" because the register lint reserves "failed".
- **Not built:** a confidence anything; a bulk accept that covers conflicts; a change to the
  proposal call's context window; anything of items 44–47; proposing from the command line into
  the app's store (the CLI keeps printing files, unchanged).
- **Evidence:** 36 tests in `tests/test_rubric_screens.py`; screenshot QA at 1400 and 390 px, 14
  measurements, all `scrollWidth == innerWidth` after one fix (a set-state chip overflowed at 390).

*2026-10-29 (item 36's session, PR #43): part 2 is now ready for its specification pass.* Item 36
built the New run screen's rubric picker. It is the Start form on `/courses`, and its options are
`sightline.new_run.RubricChoice` values from `rubric_choices()`, one per shipped pack. A
confirmation screen attaches there: for example a per-choice state ("bindings proposed, not
confirmed") and a link from the choice, without rebuilding the picker. The specification pass
decides the rest. Part 2 is not queued until that pass makes it READY.

*Part 2 specified 2026-10-30 (operator, interactive). READY.* Three decisions:
1. **The screen makes the proposals.** A *Propose bindings* action on a rubric runs `propose()`
   in the background with the review model chosen in Settings, through item 09's client at
   concurrency 1. It is refused while a review run is active, and a review run is refused while
   it is going — both name the other, as item 36's start check does. Progress is rows asked and
   rows failed, never a percentage. The command line keeps working unchanged.
2. **Accepting applies to the app's copy of the pack.** `accept()`'s mapping is written under the
   data root, beside the pack id, and every run the app or `python -m sightline.batch` starts
   against that pack uses the shipped pack with the accepted bindings applied. The shipped YAML
   in the repository never changes. Each acceptance is recorded with the reviewer (item 16's
   `current_reviewer`, item 44's identity once it lands), the time, the accepted proposal
   numbers and the coverage before and after, and the latest acceptance can be reverted, which
   restores the bindings before it. History is kept, never rewritten.
3. **A run may start while proposals are unconfirmed.** Bindings are an accelerator, not a
   prerequisite (§09). The picker shows *bindings proposed, not confirmed* beside the choice, with
   a link to the confirmation screen, and the run uses only confirmed bindings.

The screen's contract is the 2026-09-08 decisions above and what part 1 shipped: every box starts
unchecked; check-all and accept-checked exist; each proposal shows what (the tag and the
detectors behind it), why (the verified span, or *no supporting span*) and how (`consequence()`);
the coverage delta of the checked set is shown before it is accepted; conflicts are listed apart,
are never covered by check-all, and each needs its own box; Tier D rows read *not asked* with the
reason; a failed row reads as a failure, never as none proposed. No confidence signal, ranking or
model order anywhere, and the vocabulary scan from part 1 covers the screen.

*A trap the decisions create.* A run records its rubric by pack id, and the report loader reloads
the pack by id. Once bindings can change after a run, an old run's report must still render
against the bindings that run used: each accepted state is stored immutably under its digest, the
run records the digest it ran with, and the loader resolves by it. A run recorded before this item
has no digest and reads the shipped pack, which is what it ran with.

*Left as it is:* the context window for the proposal call (part 1 measured `gpt-oss:20b`
running out of it on 3 of 18 RSI rows). Those rows show as failures; widening the window is a
measurement for later, not part of this screen.

*Operator decision, 2026-09-25 (bitmap, interactive):* **build the proposal engine with a
COMMAND-LINE review now; the confirmation SCREEN comes later.** Why it had to be decided: this entry
put confirmation "on the rubric import/selection path, shown once per pack", and no such screen
exists — `python -m sightline.rubric` was the only rubric surface, and the New run screen, which
carries the rubric picker, is item 36. So the item is split there. **Part 2 (the screen) waits on
item 36's rubric picker**, which itself waits on item 16. When 36 is DONE, part 2 needs its own
specification pass against what part 1 left, not a straight queue: the screen consumes a
`ProposalSet` and `accept()`, and the decisions of 2026-09-08 above (unchecked boxes, check-all,
the three things per proposal, the delta) are its contract.

*What shipped.* `sightline.rubric.proposals`: `propose(pack, client, model)` → `ProposalSet` (one
schema-constrained call per row through item 09's client, concurrency 1, the picker's usability
rule; the thinking pin from `extract.runner.thinking_for`); `review()` → the text a person reads;
`accept(proposals, pack, names=|accept_all=|conflicts=, base=)` → `Acceptance` (the accepted
proposals, a `PackMapping`, the updated pack, and `CoverageDelta` over `pack_coverage` before and
after). `sightline.rubric.mapping.dumps` — the loader's exact inverse, tested on both shipped
mappings. `python -m sightline.rubric propose | review | accept`. Instrument:
`scripts/measure_binding_proposals.py` (`selftest`, `run`, `compare`).

*How each 2026-09-08 decision landed.*
- **No confidence signal.** The response schema has `tag` and `span` and nothing else, and a
  response carrying any other key is refused, not trimmed. Proposals are numbered in instrument
  order and alphabetically within a row, so not even the model's own order survives. A test scans
  every key of the file and every printed word for confidence-shaped vocabulary, and a second test
  proves the scan fires on a planted field.
- **Nothing by inertia.** `propose` changes nothing and prints a proposal file whose every
  proposal is unaccepted. `accept` with no `--accept`, `--accept-all` or `--accept-conflict` is
  refused (exit 2, empty stdout) rather than printing a mapping that looks like a decision.
- **WHY is a checkable artifact.** The span is verified against the criterion text by
  `sightline.extract.verify.verify`; what is kept is the criterion's own words at the match. An
  empty span reads *no supporting span*; a span not in the text is discarded and its words are
  never shown. There is no rationale field.
- **HOW it changes the review** is computed (`consequence()`) from the tier, the coverage before and
  after, and the detectors behind the tag. **The entry's wording "moves a row from evidence-only
  Tier B to deterministic Tier A arithmetic" is not what the code does, and the review says what
  the code does:** a binding never changes a row's tier. A Tier B row that gains a binding becomes
  deterministic in *coverage*, its observations are banded, and a clean run still reads No Response
  (item 28); only a Tier A row gets arithmetic that can read Sufficiently Present. A Tier C row
  stays at No Response whatever it binds to, and the review says so.
- **Existing bindings are never replaced.** Acceptance only adds. A proposal on a row already bound
  to other tags is a conflict: `--accept-all` leaves it out and it needs `--accept-conflict N`.
- **The output is a mapping file** that `import --map` applies. It carries everything the pack
  already said that a mapping can express plus the accepted tags. A pack imported with a declared
  join key records the key's values but not its column, so `accept` refuses it without `--map` and
  checks a supplied mapping against the pack's tiers and bindings first. A proposal file made
  against another state of the pack (a sha256 over id, version and every row's code, text, tier and
  bindings) is refused.

*Readings this session took where the entry left room, each stated so it can be reversed.*
- **Tier D rows are not asked.** A Tier D row reads Not Applicable bound or not, so a proposal could
  change nothing, and binding one tripped item 38 (fixed, PR #35). Each is recorded as *not asked*
  with the reason.
- **The row code is not sent to the model**, only the criterion text: a code the model recognises
  from another rubric is an invitation to answer from memory. Nothing assumes an OSCQR derivative.
- **The catalogue sent is the whole vocabulary**, including tags no detector implements yet, each
  with what its detectors report; a proposal of an unimplemented tag says it changes nothing
  computed and, on Tier A, keeps the row from reading Sufficiently Present.
- **A row whose call failed is a failure, never "none proposed"**, and `propose` exits 1 when any
  row failed, as `python -m sightline.extract` does.

*Measured 2026-09-29, once, against the live host (Ollama 0.34.2; `/api/tags` read first; nothing
pulled or deleted).* Each shipped pack with every binding stripped (tiers, codes and text kept),
proposed over by `propose` exactly as shipped, and scored against the shipped bindings as sets of
(row, tag) pairs. **These are a fact about two models on these packs on this day. They are not a
product claim, the tool prints nothing like them, and the shipped bindings are one author's
reading, not ground truth** — a proposed-not-shipped pair is a disagreement with that reading.
Sample: every row of both packs, one run per model per pack (the host is not deterministic at
temperature 0, so a second run would move these). Re-run: `scripts/measure_binding_proposals.py`.

| Pack (rows, shipped pairs) | Model | Proposed | Proposed & shipped | Proposed, not shipped | Shipped, not proposed | Rows with none | Rows failed | Spans verified / discarded / absent | Wall time |
|---|---|---|---|---|---|---|---|---|---|
| RSI (18, 18) | `qwen3-coder:30b` | 4 | 4 | 0 | 14 | 14 | 0 | 4 / 0 / 0 | 27 s |
| RSI (18, 18) | `gpt-oss:20b` | 19 | 15 | 4 | 3 | 3 | 3 | 14 / 5 / 0 | 1172 s |
| 3.1.3 (68, 58) | `qwen3-coder:30b` | 23 | 18 | 5 | 40 | 46 | 0 | 23 / 0 / 0 | 80 s |
| 3.1.3 (68, 58) | `gpt-oss:20b` | not run to the end — see below | | | | | | | |

What the numbers say, and what they do not:
- **`qwen3-coder:30b` abstains heavily.** It returned an empty list on 14 of 18 and 46 of 67 asked
  rows. What it proposed agreed with the shipped reading 22 times in 27. Fast (~0.6 s per empty
  answer).
- **`gpt-oss:20b` (thinking on) proposes far more and agrees with far more of the shipped reading
  on RSI (15 of 18), at ~65 s a call.** Its 3 failed rows are all `done_reason=length`: reasoning
  used the 8192-token window (up to ~5,800 completion tokens) before the answer. They are recorded
  as failures, not as "none". Whether a wider window for this one call is worth it is a question
  for part 2's specification, not a change made here.
- **The span verifier fired on live output.** `gpt-oss:20b` returned 5 spans that are not in the
  criterion text (RSI 3 ×4, RSI 8 ×1). All were discarded, and those proposals read *no supporting
  span*. No unknown tag was returned by either model: the `enum` in the schema constrained them.
- **`gpt-oss:20b` over the 3.1.3 pack was started and not finished.** It ran 10 of 67 calls
  (2 of them `done_reason=length`) in 11 minutes before the session that ran it hit its time
  limit, and at ~65 s a call the full pass is ~75 minutes, so the next session did not repeat
  it. No number is reported for it. The instrument re-runs it unchanged.
- Not determined: agreement between two runs of one model; any model not on the host today; whether
  a reviewer shown these proposals accepts more, fewer or different ones than the shipped reading.

*The coverage defect this surfaced is item 38*, filed below, not fixed here: `PackCoverage` counts
a bound Tier D row twice.

**38 · DONE 2026-09-29 (PR #35). Filed by item 22's session (PR #32). A Tier D row with a binding
was counted in two coverage buckets, so the report's own arithmetic check failed and `coverage`
exited 1, saying the report had a bug.** The entry below stays as the contract.

*What shipped.* `PackCoverage.deterministic` and `.not_yet_implemented` exclude Tier D, as
`.evidence_only` already did, so the four buckets are disjoint by construction: tier first, then
coverage. `detail()`'s per-section "N of M with coverage" counts the same way, so a bound Tier D row
no longer counts there either, and its pending tags no longer appear under "awaiting a detector".
`RowCoverage.coverage` itself is unchanged: it still says what the row's bindings resolve to, which
is a fact about the bindings, not a bucket. The projection, the pack format, the shipped packs and
item 22's `_bucket` (already tier-first) are untouched; `scripts/build-packs.sh` re-run from the
branch is byte-identical.

*Measured.* The reference pack with MOB 5 bound to `alt_text`, through `python -m sightline.rubric
coverage` in the dev image: on main, 42 of 68 deterministic and exit 1 with the "bug here" line; on
the branch, 41 + 8 + 18 + 1 = 68 and exit 0, the same counts as the unbound pack. Three tests
added, each failing on main and passing on the branch: the reproduction (MOB 5 in exactly one
bucket, `ok` True), the same with a build where no detector implements the tag (the
not-yet-implemented bucket), and `coverage_delta` against `pack_coverage` before and after with MOB
5 and one Tier B row bound together (only the Tier B row moves; every bucket's change equals what
moved in less what moved out). Full suite in the dev image, each from a `git archive` extract: main
1844 passed, 4 skipped; branch 1847 passed, 4 skipped.

*Evidence.* `PackCoverage.deterministic` and `.not_yet_implemented` filter on coverage alone;
`.not_determinable` filters on tier alone; `.evidence_only` is the only bucket that excludes Tier
D. Reproduced on the reference pack by binding its one Tier D row (MOB 5) to `alt_text` in memory:
counts go from 41 + 8 + 18 + 1 = 68 (`ok: True`) to 42 + 8 + 18 + 1 = 69 against 68 criteria
(`ok: False`), and `detail()` prints "the buckets above do not account for every row, which is a
bug here". Not reachable from either shipped pack (MOB 5 is unbound) or from item 22's proposer
(which does not ask about Tier D rows). It is reachable by any hand-written mapping that binds a
Tier D row, which the format allows. It is loud rather than silent: the exit code and the line both
say so.

*Fix.* Tier first, as `evidence_only` already does: a Tier D row is in `not_determinable` whatever
its bindings, and in neither `deterministic` nor `not_yet_implemented`. Test: the reproduction
above reads `ok: True` with the row counted once, under not determinable. Check that the
projection's rating for such a row stays Not Applicable, which `_rate` already does, and that
item 22's `CoverageDelta` still agrees with `coverage` before and after.

**14 · DONE 2026-09-29 (PR #31). The PDF course report, written through the export gate, and
the review file read back.** Built to the re-specified entry below, which stays as the contract.

*What shipped.* `sightline.report`: `loader` (`read_review` / `parse_review` / `load_review` →
`LoadedReview`, which `render()`s through `render_review`), `model` (`build_report(review,
created=)` → `ReportModel`, linted), `pdf` (`to_pdf(model)` → bytes, `export_report(gate, course,
data)` → `ExportGate.save`), and `python -m sightline.report export COURSE`, which writes
`report.pdf` and `review.xlsx`. `from_dict` inverses on `Location`, `Finding`, `Undetermined`,
`DetectorResult`, `DetectionReport`, `Evidence`, `Discarded`, `Failure`, `CallRecord`,
`ExtractorResult`, `RowExtraction`, `Margins`, `NearBoundary`, `Contribution`, `RowResult` and
`Projection` (which takes the pack for `priority_order` and `rating_scale` and refuses another
version). No `to_dict` needed a new key: the renderer reads the effort model's `calibrated` flag,
which the file carries; the per-detector cost table it does not carry is not needed, since every
hour figure is on its row. Fonts vendored under `assets/fonts/` with their licence texts; WeasyPrint
70.0 and the native libraries recorded in the README with versions and licences read from the
packages. `examples/sample-report/` made by `scripts/make-sample-report.sh` (D1).

*Readings this session took where the entry left room, each stated so it can be reversed.*
- **The action plan lists criteria, not items.** One entry per criterion with a located item or a
  question, in `action_plan_order()`, with its priority, reading and a count of what was located,
  linking to its entry below. The items themselves are printed once — in full for ACD and ENIN,
  and in the workbook for everything — rather than twice in the PDF.
- **A compact line's "link" is one link per Canvas item something was located in**, titled with
  the item's name. "No check ran" replaces an observation count on a row nothing examined, and a
  Tier C row's reading is "no rating proposed: the reviewer's call", never No Response.
- **Blocks follow the register, in the order A, B, C, D** — counted, located and quoted, the
  question, the limits of the pass — each with a bank heading and its own tokens treatment.
- **`write_pdf` is guarded when given a target**, not by name: the bare name would refuse the one
  legitimate call. Proven by a planted `document.write_pdf("/tmp/escaped.pdf")` in
  `report/pdf.py`, which failed the guard, before it was removed.
- **SOURCE_DATE_EPOCH.** WeasyPrint 70.0 stamps no clock of its own (dates only from the
  document's `dcterms` metadata, pinned to the opened-at moment; no file identifier). Its
  fontTools fallback subsetter — used where `libharfbuzz-subset` is absent — stamps each embedded
  subset's `head.modified` from the clock unless `SOURCE_DATE_EPOCH` is set, so the render sets it
  to the same moment under a lock and restores it. Two renders differed before that and not after.
- **Byte identity is checked where it can hold.** `render.json` records the render environment
  (pango, harfbuzz, fontconfig, freetype and the Python packages); the comparison runs where it
  matches and is required in the dev image (`SIGHTLINE_SAMPLE_REPORT_REQUIRED`), and CI's image job
  runs it there. The runner-host `test` job skips it, naming what differs.
- **The RSI pack has no ACD or ENIN section**, so a report on it prints every row compactly
  *(until item 78, PR #96: a pack's sections now carry a `full` flag, and RSI sets it on `4` and `5`)*.

*Not done here.* The near-boundary marker and the agreement statement (item 24's re-run), a
reviewer's overrides in exports (item 16, Q2), remediation wording (item 35).

**14 · RE-SPECIFIED 2026-09-29 (PR #30). READY. The PDF course report, written through the export
gate. This entry is the build contract.** The 2026-09-08 decisions under *Not queued, and why* are
where it came from; where the two differ, this entry is newer and wins.

*Operator decision D1, 2026-09-25 (bitmap, interactive) — verbatim, do not re-open:*

> HOW `examples/sample-report/` GETS MADE. Item 14's old prompt says "generate it and commit it",
> but two structural guards make that impossible from inside the package: `tests/test_paths.py`
> fails the build if any module but `paths.py` creates a writable location, and
> `tests/test_export_gate.py` fails it if any module but `paths.py`/`gate.py` names `reports`.
> `examples/README.md` repeats the first guard as a promise.
> DECIDED: (a) the sample course goes through the NORMAL gated export into a SCRATCH data folder (a
> run over `examples/sample-course`, the review opened with `python -m sightline.batch
> open-review`, the export through `ExportGate`), and a script under `scripts/` (outside
> `src/sightline`, so the package guards stay whole) copies the result into
> `examples/sample-report/`. A test re-renders the sample and compares it with the committed copy
> (byte-identical for the PDF; cell-by-cell for the workbook, per item 13's bar).

*Decided 2026-09-08 by a human — do not re-open.*
1. **Audience.** Addressed to the instructional designer and written so it can be forwarded to the
   faculty member unchanged. One document, one register: no faculty edition, no internal edition.
   "Forwardable unchanged" is a test applied to every line, and it is what enforces §11's
   vocabulary.
2. **Structure — action-plan led, evidence tiered**, in this order: (a) *what this document is*;
   (b) a summary of counts by category and by band, with no aggregate of any shape; (c) the
   prioritized action plan, in `Projection.action_plan_order()`; (d) ACD and ENIN **in full** —
   every sentence `render_review` gives those rows, with quotes, counts, locations and links;
   (e) every other row as **one compact line** — composite code, criterion text, rating, number of
   findings, coverage state, link, no quotes — and the section says that the workbook
   (`review.xlsx`) holds everything; (f) the closing narrative.
3. **§02's presentation constraint is explicit for the PDF.** Tier A findings and Tier C questions
   never share a visual channel: separate, labelled blocks, chosen from each `Sentence`'s
   `register` and `role`, never by parsing its text.
4. **Page one carries a short *what this document is* block:** a review pass and not an evaluation
   of the instructor; ratings denominated in remediation effort, not quality; Tier C items are
   questions and carry no rating; no aggregate course score is computed anywhere. One short
   paragraph, from the phrase bank.

*Routine calls already made — build them as stated.*
- **HTML, then WeasyPrint.** No headless browser: one process in one container. **This entry
  authorises, in so many words, adding** `weasyprint` (pinned in `uv.lock`), the system libraries
  it needs in the Dockerfile stages that render and in CI's `test` job, and the vendored fonts
  below. Each is recorded in the PR and the README with its version and its licence as read from
  the package.
- **US Letter.**
- **Light palette, pinned** by stamping `data-theme="light"` on the root element: both dark blocks
  in `docs/tokens.css` (`:root:not([data-theme="light"])` under the media query, and
  `:root[data-theme="dark"]`) exclude it. Every colour comes from a token —
  `tests/test_templates.py` scans every `.css` and `.html` under `src/sightline`.
- **Fonts vendored under `assets/fonts/`** with their licence files: Instrument Serif, IBM Plex
  Sans and IBM Plex Mono (`--f-display`, `--f-body`, `--f-mono` in `tokens.css`), static weights
  only. Read the licence text of what is downloaded; do not take "OFL" on trust. The Dockerfile
  copies no `assets/` today — add it to every stage that renders.
- **Byte-identical re-renders**, with the PDF metadata pinned.
- **Every finding links to the item in Canvas**, not the editor: `Sentence.link`, built by
  `render_review(base_url=…)`. `link_exact` is false when the link finds the item by search.

*What it consumes from `main` (all present at `a76181c`).*
- **The gate, item 17 (PR #18) — not built here.** `sightline.batch.gate.ExportGate`:
  `require_open(course_id)` returns the opened-at timestamp or raises `ReviewNotOpenedError`;
  `save(course_id, filename, data)` writes bytes through `DataPaths.save_bytes`. No module here
  names `reports` as a string or `.reports` as an attribute — `DataPaths.reports` included
  (`tests/test_export_gate.py`).
- **The voice, item 15 (PR #27).** `sightline.voice.render_review(projection, report=,
  extractions=, base_url=, course_id=)` → `RenderedReview` (`rows`, `row(code)`, `narrative`,
  `sentences()`); `RenderedRow.by_role()`; `Sentence.lint()` against `default_register()`.
  Headings and fixed text are `phrases.yaml` entries (`labels`, `formats`; `Voice.label()`,
  `Voice.fragment()`). A template writes no sentence of its own.
- **The workbook, item 13 (PR #28).** `sightline.workbook.build_workbook`, `to_xlsx`,
  `export_workbook(gate, course_id, data)`, `WORKBOOK_FILENAME` (`review.xlsx`).
- **The effort model, item 12a (PR #20).** Each row's `rating`, `label` and `hours`, shown as an
  estimate the way the workbook does (`effort_placeholder` / `effort_calibrated`). The
  near-boundary marker and `sightline.voice.agreement.brief()` are **not** rendered here: item 24's
  re-run adds both to this PDF.
- **The coverage states, item 04 (PR #9).** `Coverage.DETERMINISTIC`, `NOT_YET_IMPLEMENTED`,
  `NO_DETERMINISTIC_COVERAGE`, and `Rating.SUFFICIENTLY_PRESENT`, which only a Tier A row with every
  binding examined can reach (item 28, PR #23).
- **Overrides: none.** Item 14 renders the machine proposal. How a reviewer's override reaches an
  exported artifact is open question Q2 under item 16.

*What item 14 builds.*
1. **Reading a finished course back.** After a run, a course exists only as
   `runs/<run>/courses/<course>/review.json` (`BatchRunner._save_review`). `render_review` takes
   live objects, and nothing on `main` rebuilds them: `Projection`, `RowResult`, `Contribution`,
   `DetectionReport`, `DetectorResult`, `Finding`, `Location`, `Undetermined`, `RowExtraction` and
   `ExtractorResult` have a `to_dict` and no `from_dict`, and `Projection.to_dict` drops
   `priority_order` and `rating_scale`. Follow the answer the code already gives. The review file
   is what a screen reads (`sightline.batch.runner`), a screen works from the persisted dictionary
   (`MachineProposal.from_review`), and persisted shapes round-trip as inverse pairs (`DisagreementSet`
   in `sightline.extract.router`). So:
   - add `from_dict` inverses;
   - take the two dropped fields from the pack the review names (`shipped_pack(review["pack"]["id"])`),
     refusing when its version differs from `review["pack"]["version"]`;
   - add one loader that returns what `render_review` takes.

   A field the renderer needs that `to_dict` drops is added to `to_dict` as a new key. A review
   file without that key is refused with a stated reason, never re-derived. **No stage is re-run at
   export**: not detect, not project, not extract. Item 16 reads through the same loader.
2. **The report model**, pure and testable, then the HTML templates and print stylesheet on
   `tokens.css`, then **the PDF as bytes**: `HTML(...).write_pdf()` with no target, handed to
   `ExportGate.save`.
3. **An export command**, with its own `__main__`, outside `sightline.batch`. That module's
   docstring says it "does not export anything and cannot be made to". The command takes a
   run-store course id, writes the PDF and the workbook through the gate, and prints the gate's own
   message for a course nobody opened. The README documents it.
4. **One timestamp, and not the clock.** The PDF's metadata date, and any date it prints, is the
   value `ExportGate.require_open` returns. It is passed in the same way `build_workbook(created=)`
   takes it. Check whether the installed WeasyPrint honours `SOURCE_DATE_EPOCH`. If it does not,
   pin the metadata explicitly, and the PR says how.
5. **D1's script and test**, below.
6. **`write_pdf` added to `WRITE_CALLS`** in `tests/test_paths.py`, proven by a planted call that
   fails the guard before the plant is removed. `Workbook.save(path)` stays outside the guard:
   `save` itself cannot be listed, because `ExportGate.save` and `book.save(buffer)` are legitimate.
   The rule is to render to bytes (item 13 already does).

*D1, made concrete.*
- **The script** (under `scripts/`) does four things:
  1. Runs `python -m sightline.batch run --bundle examples/sample-course` with `SIGHTLINE_DATA_DIR`
     set to a scratch directory. The bundle is given as a **repo-relative** path, because the
     review file records the reference exactly as typed.
  2. Passes a model host and model through. The extract stage aborts a run without one
     (`ReviewPipeline._model_card`). Read the host's `/api/tags` for what is installed rather than
     naming a model from memory.
  3. Runs `open-review`, then the export command.
  4. Copies into `examples/sample-report/` the PDF, the workbook, the review file, and whatever
     else the re-render reads — at least the opened-at timestamp.

  Nothing in `src/` writes into `examples/`. The model's output varies between runs, so the
  committed review file is the input and only the script regenerates it.
- **The test** re-renders from committed files alone: no model host, no network, no clock. It
  asserts the PDF is byte-identical to the committed copy and the workbook equal cell by cell. A
  second test renders twice and compares the bytes.
- **Nothing committed carries** an absolute path, a home directory, a host other than
  `*.example.edu`, or anything token-shaped. A test greps the committed files for them.
- **`.dockerignore` excludes `examples/sample-report/` today.** Drop that line, or the test crashes
  in the dev image. This is the same trap item 24 hit with `docs/`.
- **Byte identity depends on the native stack** (pango, harfbuzz, fontconfig) as well as on
  `uv.lock`. CI's `test` job runs on the runner host, not in the image. `./scripts/dev.sh` runs the
  dev image with no mounts, and that image does not copy `scripts/`.

  The committed PDF and the comparison must come from **one environment**. The comparison must
  **run, not skip,** in at least one CI job in that environment; the `image` job already builds the
  dev image. If that cannot be made to hold, STOP with the byte diff. Do not lower the bar: it is
  D1's.
- **The base image tag floats.** A pango update can move the bytes with no code change. The remedy
  is to re-run the script, and the README says so.

*Traps.*
- **The coverage states collapsing in a compact line.** `NO_DETERMINISTIC_COVERAGE`,
  `NOT_YET_IMPLEMENTED` and a clean `SUFFICIENTLY_PRESENT` must read differently. So must a Tier B
  row left at No Response (item 28) and a Tier C row at No Response. §11 calls this the worst
  failure available.
- **MOB rows carry a null priority.** `action_plan_order()` sorts null last. Never default it.
- **ASFE skips index 6.** Key on the composite code and never renumber for display.
- **No aggregate of any shape:** no percentage, grand total, completion bar, "N of 68", or
  course-level hours (12a removed `Rollup.hours`). Counts per category and band are counts.
- **No run count beside a quote.** A batch review carries no attention payload in any case (see
  item 16).
- **Long Canvas links and long quotes overflow a paged box.** Look at the sample's pages.
- **No Canvas contact.** Use the sample course only. The configured base URL appears in a generated
  report because that is the report's job; in the sample it is `canvas.example.edu`.
- **The dev image carries `docs/SPEC.md` and `docs/tokens.css` and no other doc.** A test that
  reads another doc crashes there.
- **`./scripts/dev.sh python -` with a heredoc hangs.** Pass `-c`.

*Not item 14's:*
- the review screen (16);
- the run-progress and New run screens (36);
- how overrides appear in exports (item 16, Q2);
- the agreement statement and the near-boundary marker (24's re-run);
- a comparison report (20 is decided: not built);
- remediation wording — item 35, NEEDS DISCUSSION. The action plan lists located items, as the
  workbook does.

*Acceptance — demonstrated, not asserted.*
- The PDF is byte-identical on a rerun.
- The committed sample is byte-identical to a re-render from committed inputs, run in CI as above.
- The workbook matches cell by cell.
- The committed files contain no real host, name, email, absolute path or token.
- Every rendered finding carries an item-level Canvas link, tested over the sample.
- No block holds both Tier A and Tier C lines (tested).
- The three coverage states are distinguishable in the compact section (tested).
- Item 15's lint passes over the PDF's extracted text, and a grep of that text finds no grading
  vocabulary, percentage or total.
- The export command is refused for an unopened course (tested).
- Nothing in the item writes except through `ExportGate.save`.
- `write_pdf` is on the guard list, with the planted-call proof.
- The review-file round trip holds: `render_review` over the loaded file equals `render_review`
  over the live run, sentence for sentence (tested).
- Both images build in CI.
- Page 1 and one evidence page are rendered to PNG and looked at. The 1400/390 rule is for
  screens, not a fixed-width page.
- The full suite is green, ruff and black exit codes are read separately, and all CI jobs are
  green.

**16 · DONE 2026-10-29 — PR #42.** Re-specified 2026-09-29 (PR #30); READY from 2026-10-29, when Q1
and Q2 below were decided.

*As built (PR #42).* `sightline.review` at `/review/<run-store course id>`: an index in the pack's
category order with counts by proposed reading and questions with no rating recorded, a page per
category sorted and filtered by query parameters, one rating form per row, and the export control
(`sightline.report.export.export_course`, which the command now calls too). The Reviewer setting is
on Settings; `sightline.review.identity.current_reviewer` is the one lookup. `build_workbook` and
`build_report` take `overrides`; every Q2 addition is conditional on a recorded rating, so the
committed sample does not move. Two calls the decisions left open, made in the build and open to
the operator: the exports carry the reviewer's *rating* and not their *name* (the record keeps the
name); Tier A, B and D forms open with the proposal selected, so recording it unchanged records a
confirmation, while a Tier C form never has a rating selected. Nothing below is changed by the build.

*Operator decisions, 2026-10-29 (bitmap, interactive). Do not re-open:*
- **Q1: (a).** A *Reviewer* setting on the Settings screen, kept with the other preferences.
  Every override records it. Until it is set, the override form refuses and names Settings, and
  the form says whose name it will record. A reviewer can log an override, with a note, on every
  row. When item 40 (sign-in) lands, the signed-in identity replaces the setting. Build the
  lookup as one function the override path calls, so 40 swaps its source without touching the
  form or the record.
- **Q2: (b), built in item 16.** Where an override was recorded, the workbook and the PDF carry
  the reviewer's latest rating, labelled as the reviewer's, with the machine proposal and its
  effort figures beside it unchanged: never re-banded, never back-computed. A row with no
  override carries the proposal, labelled as proposed. This needs bank labels and an override
  input to `build_workbook` and to item 14's report model. **The earlier build instruction "no
  change to the PDF or workbook beyond gating their export" is lifted to exactly that extent.**
  The committed sample has no overrides, so its bytes, and item 14's byte-identical test, do
  not move.

*Operator decision D2, 2026-09-25 (bitmap, interactive) — verbatim, do not re-open:*

> ITEM 16's SCOPE. SPEC SS09 says the run-progress screen "is part of that item [16] rather than a
> second design", and the "New run" screen is built by no roadmap item.
> DECIDED: (a) item 16 is the REVIEW SCREEN ONLY. File a NEW roadmap item (the next free number,
> read from the roadmap) for the run-progress screen and the New run screen, and correct SPEC
> SS09's sentence to point at it.

That item is **36**, below. Item 16 builds no navigation to a screen that does not exist.

*Q1 — who does an override record?* `record_override(..., reviewer=)` refuses an empty reviewer
(`RunStore.record_override`). The column is documented as "whatever identifier the review screen
has for the person". The screen has none: there is no login, and no preference holds a name.
- (a) A *Reviewer* setting on the Settings screen, kept with the other preferences. Until it is
  set, the override form refuses and says why; the form names who it will record.
- (b) A required free-text field on every override.
- (c) A fixed identifier. This empties the column that items 12b and 25 would join on.

**Recommendation: (a).** Sightline is a single-user local tool (`sightline.views`), so the name is
typed once, and the record still says who.

*Q2 — does an exported artifact carry the reviewer's rating?* Neither `build_workbook` nor the
renderer takes an override. The queued build HEAD for item 16 says to change neither beyond gating
their export.
- (a) Exports carry the machine proposal only, and overrides stay calibration data. Every Tier C
  row then reads No Response in every report ever exported, whatever the designer decided.
- (b) Where an override was recorded, the export carries the reviewer's latest rating, labelled as
  the reviewer's. The machine proposal and its effort figures sit beside it unchanged: never
  re-banded, never back-computed. A row with no override carries the proposal, labelled as
  proposed. This needs bank labels, and an override input to the workbook and to item 14's report
  model. The committed sample has no overrides, so its bytes do not move.
- (c) As (b), but in a separate "reviewer's ratings" section.

**Recommendation: (b), built in item 16.** The build HEAD's "no change to the PDF or workbook" line
then has to be lifted in so many words.

*Answered by existing code or by the operator's queued HEAD — not open.*
- **Opening a review is loading it.** The first request for any page of a course's review calls
  `ExportGate.open_review(course_id)`, which is idempotent and never moves the timestamp. The gate
  docstring says this: "the review screen (roadmap item 16) when it lands". The export endpoint
  refuses an unopened course with the gate's own message; test it by calling the endpoint directly.
  A closed export control, with its reason, is shown where a course is listed but not yet opened —
  item 36's run screen, and `python -m sightline.batch status`, which already prints it.
- **Reached by the run-store course id** — the id that `status` prints and `open-review` takes. The
  path is the build's choice, with no host and no Canvas id in it. `status` prints it for each
  reviewable course. No login, no CSRF token (`sightline.views`, SPEC §09).
- **Read through item 14's review-file loader.** Nothing is re-run.
- **Overrides go through item 12a's record.** `MachineProposal.from_review(review["projection"],
  code)` → `sightline.rubric.overrides.record_override`, which is append-only. The latest record
  is what the screen shows. The note is the record's `note`. A note without a rating change records
  the machine rating as the human one, a confirmation that 12a counts as calibration data. No
  second table. A Tier C row is *unresolved* until a record exists for it.
- **Item 11's attention flag.** The router runs only from `python -m sightline.extract --runs 3`. A
  batch runs one pass and never builds a `Comparison` (grep `sightline.batch`), so a review file
  holds no attention payload. Item 16 renders none, and builds no counterpart for agreement. If a
  later item puts one in the review file, it renders `ATTENTION_NOTE` with it.

*Decided 2026-09-08 by a human — do not re-open.* **Group by rubric category, in the instrument's
order** — COAL → GSOV → OREP → ACD → ENIN → ASFE → MOB (the pack's own order). Severity is a sort
and a filter *within* a category, never a second grouping. Grouping by band and grouping by tier
were considered and rejected. §02's separation is met by distinct treatment within a category.

*SPEC §09's bindings:*
- Tier visible on every row.
- Tier C opens at No Response with evidence shown and nothing pre-selected.
- **No bulk-accept of any kind** for ratings. Item 22's bulk accept is for tag bindings and does not
  transfer.
- Overrides are first-class, with the proposal retained.
- The rubric was chosen per run, before this screen.
- Nothing exports until the review is opened.

*Routine calls already made:*
- Server-rendered HTML with light progressive enhancement: no SPA, no build step. Every action
  works as a form post with JavaScript off, as `sightline.views` does today.
- A review index — the categories the projection carries, with per-category counts by band and
  unresolved Tier C counts — plus one page per category.
- Sort and filter are query parameters, so a view is linkable.
- A jump to unresolved Tier C.
- Ink density encodes tier: the `.tier-a`…`.tier-d` classes in `tokens.css`.
- Sentences come from `render_review`. A missing sentence becomes a bank entry, never template text.
- The export control runs item 14's export (PDF and workbook through the gate) and offers each
  written file back, read through `ExportGate.destination`.

*Consumes from `main`:*
- the gate and the voice, as for item 14;
- item 14's loader and export — **item 14 must be DONE first**;
- `Projection.omitted` — a switched-off optional section is neither shown nor counted as
  unresolved;
- `Coverage` and `Rating` (item 04).

The near-boundary marker and `agreement.brief()` belong to item 24's re-run, not here.

*Traps:*
- the three coverage states collapsing in a row;
- at 390 px a row reflows to a stacked card, with `scrollWidth == innerWidth` measured in the DOM;
- MOB's null priority must survive every sort and filter (nine rows);
- ASFE skips 6;
- no progress bar, completion percentage or course score. A count of unresolved Tier C rows is work
  remaining, and is fine;
- no run count beside a quote;
- an override never re-bands and never back-computes effort, and the action plan keeps the
  machine's figures;
- no Canvas contact — every screen is driven from a run over `examples/sample-course` (`--bundle`)
  and recorded fixtures;
- `templates/index.html`'s lede still says the review screens "arrive with later roadmap items".
  Correct it when this lands.

*Not item 16's:*
- the run-progress and New run screens (36);
- item 22's binding-confirmation screen;
- a comparison view (20);
- the agreement statement and near-boundary marker (24's re-run).

*Acceptance:*
- Categories render in instrument order, with a linkable in-category sort and filter.
- A test shows no Tier C row ships a pre-selected rating and no bulk-accept control exists.
- **The headline test:** an override round-trips through 12a's record, with the machine proposal
  and the human value both readable.
- `NO_DETERMINISTIC_COVERAGE` is distinguishable from `SUFFICIENTLY_PRESENT` in the rendered HTML.
- Export is refused before opening and allowed after, with the reason shown.
- The nine MOB rows survive every sort and filter.
- Item 15's lint passes over the rendered pages.
- Q1's and Q2's answers are tested as they are decided.
- Screenshot QA is done at 1400 px and 390 px on every screen built, with the CDP target closed
  afterwards.
- The full suite is green, ruff and black exit codes are read separately, and all CI jobs are green.

**48 · DONE 2026-11-05 — PR #56.** Filed 2026-11-02 (operator, interactive). **Rubric bindings
belong to the person who accepts them.** *As built:* SPEC §09 *As built (item 48)*. Each signed-in
person's sets and history are under `rubrics/<pack>/people/<digest of subject>/`. Local mode's user
keeps the pack-level record, so nothing moved. States stay shared by digest. An admin reads
everybody's on read-only people pages. `python -m sightline.batch run --bindings <digest>`. One
existing test changed on purpose: the command-line one, whose behaviour reading (d) changes. Item 45 left open whether proposing, accepting and reverting bindings is an
instance setting (admin only). *Decided 2026-11-02 (operator): neither — each user has their own
bindings, stored per user.* One person's accepted bindings never change another person's runs.

*Scope.* Accepted states, their history and proposal sets are keyed by the subject id of the person
who made them (`Run.starter_subject`'s identity, item 45), under the existing
`rubrics/<pack>/` store. `resolve_pack` takes the starter: a run uses its starter's accepted
bindings for that pack, or the shipped pack when they have none, and records the digest exactly as
today (`runs.bindings_digest`), so a resumed or re-exported run keeps what it ran with. The Rubrics
screens and the New run picker show the signed-in person's own bindings and proposals. Proposing
stays serialized against runs as items 22 and 46 built it (one model host), whoever proposes.

*Readings taken here, stated so they can be reversed.* (a) **No sharing in this item**: copying
another person's bindings, or an admin publishing a default set, is a later item if the pilot asks
for it. (b) **An admin sees** every person's history read-only (as with runs) and changes none of
it. (c) **Local mode** is one implicit user, as item 45 made it; bindings accepted before this item
belong to that user, so a local install behaves exactly as now. (d) **A run with no starter**
(command-line and older runs) keeps reading the bindings it recorded; a new command-line run reads
the shipped pack unless `--bindings <digest>` names an accepted state.

*Traps.* The subject id is the key, never the display name (item 40, decision 1). The digest
recorded on a run must still resolve after its starter's bindings change, which the immutable
per-digest store already guarantees; do not key the lookup by person alone. Moving item 22's
store must not orphan an accepted state a recorded run names.

*Acceptance.* Two signed-in people accept different bindings for one pack; each one's run uses
their own digest, and neither sees the other's proposals or accepted state on the Rubrics
screens. An admin sees both histories and cannot accept or revert on another person's behalf. A
run recorded before the change re-exports with its original bindings. Local mode's existing
tests pass unchanged. SPEC §09's *open* bullet under *Sign-in and multiple users* is replaced by
an *As built (item 48)* paragraph. Screens checked at 1400 and 390 px. Suite, ruff and black
green, each exit code read separately.

**49 · FILED 2026-11-02 (operator, interactive). MEASURED 2026-11-05; READY 2026-11-10. A pushed version tag builds the
image and publishes it to the Gitea registry.** Today CI builds the image on every PR and throws
it away; no workflow publishes one (`~/docker` TODO I59 lists Sightline as building nothing).

*Decided 2026-11-02 (operator).* Semantic versions: a patch release (`x.y.N`) for fixes, a minor
(`x.N.0`) for backward-compatible features, a major (`N.0.0`) for breaking changes. **The operator
cuts a release by pushing a `vX.Y.Z` tag; a merge never publishes one**, so unattended queue merges
stay unable to publish, and AGENTS.md's rule stands. CI may *suggest* the next number from the
Conventional Commits since the last tag (`fix` → patch, `feat` → minor, `!`/`BREAKING CHANGE` →
major) but never tags.

*What is known* (xenotag's I59 measurement, 2026-10-10, and I59 itself): the registry is Gitea's
own packages store; a job must push to `gitea:3000` over the job network, plain HTTP, so the DinD
daemon needs it as an insecure registry; **never through `git.bitmapserv.org`**, which is behind
Cloudflare and caps a request at 100 MB. Gitea 1.27.3 serves no anonymous pulls, so the host pulls
with a `read:package` token. *(Corrected 2026-11-05: there is a cleanup rule. `~/docker` I59 records
accesslens item 95's per-owner rule, applied 2026-10-22, which keeps `main`, `v*` and the 10 newest
`sha-*` versions of every `bitmap` container image, so it covers Sightline's too. The build must
check its tag names against that rule.)*

*The measurement, first and alone.* Whether Gitea 1.27.3's automatic job token may push a package
(1.25.5 refused it): one throwaway `workflow_dispatch` push of a tiny image to a scratch package
name, then delete the package. If it is refused, the outcome is a request for the operator to
create a `write:package` secret, not a workaround. Commit the harness under
`measurements/49-registry-push/`, record the result and relabel.

*Measured 2026-11-05 — the job token cannot push* ([`measurements/49-registry-push/`](../measurements/49-registry-push/README.md)).
Three `workflow_dispatch` runs (3276, 3277, 3280) on chromaserv, from throwaway branches that have
since been deleted. The job token is valid: it opens `GET /api/v1/repos/bitmap/sightline` with 200, where
a bogus token gets 401. The registry's token endpoint (`gitea:3000/v2/token`) still returns **401**
for it in every form tried: Basic with the actor or three other usernames, the token as username,
Bearer, and `token`. That is the same answer a bogus password gets. `docker login gitea:3000` with
it exits 1 `unauthorized`, and the push exits 1 `unauthorized` with no layer uploaded. The CI
daemon does need `gitea:3000` as an insecure registry, and it already has it (`docker info`:
`"Secure": false`). The control is the same Gitea at `172.16.250.5:3000`, which is not on the
list: login there fails with *server gave HTTP response to HTTPS client*. A workflow must therefore
use the name `gitea:3000`. Nothing was left behind: no package was created (read-only check of
Gitea's `package` table, 0 rows), and the workflow lived only on the deleted branches.

*The decision this forces (operator).* The job token is not a workaround, so publishing needs a
personal access token:
* **scope:** `write:package` and nothing else (in Gitea's *Generate New Token* form, *package:
  Read and Write*, with every other permission *No access*);
* **owner:** user `bitmap`, the owner the images publish under. A Gitea token cannot be narrowed to
  one package, so it can write every `bitmap` package;
* **where:** a repository Actions secret on `bitmap/sightline` (*Settings → Actions → Secrets*)
  named **`REGISTRY_TOKEN`**, the name accesslens's `build.yml` already uses, and recorded in
  `~/docker/SECRETS.md` (I59). A separate token from accesslens's, so that revoking one does not
  break the other, unless the operator prefers to share it;
* the workflow logs in as `bitmap` to `gitea:3000` with `--password-stdin`.

*Decided and proved 2026-11-10 (operator).* The secret exists: `REGISTRY_TOKEN`, a separate PAT,
recorded in `~/docker/SECRETS.md` §3.21. The build runs on the **casper** runner (`runs-on: casper`),
which since `~/docker` PR #762 allows the dind socket mount. From casper the registry is
**`registry.bitmapserv.org`** over TLS, not `gitea:3000` (a chromaserv-only name): log in as
`bitmap` there; casper's dind resolves it on the LAN (`~/docker` PR #765), so no `--add-host`. Run
3561 proved login, push and delete with the secret. **Push from one job under a `concurrency:`
group**: two concurrent pushes of the same layers raced to `blob unknown` (run 3564). A real
`runtime` build takes ~38 s cold on casper, the same as chromaserv (`measurements/49-registry-push/`).

*The build, once READY.* A workflow on `v*` tags: refuse a tag whose version differs from
`pyproject.toml`'s; build the `runtime` target; run the existing health check against it; push
`:X.Y.Z` and `:X.Y`, and `:latest` only for the highest version. A release note listing the
Conventional Commits since the previous tag. A retention rule (for example the last five patch
versions of each minor) is the operator's to set in Gitea; the item documents it rather than
setting it.

*As built 2026-11-10 (PR #63).* [`docs/RELEASING.md`](RELEASING.md) is the runbook.
`.gitea/workflows/release.yml` is one job on `casper` under the `concurrency:` group
`sightline-release`, the dind socket mounted as in ci.yml's `image` job. It refuses a tag that is not
a plain `vX.Y.Z` or whose version is not `pyproject.toml`'s (`scripts/release.py check-version`),
builds `--pull --target runtime`, runs `scripts/image-healthcheck.sh` (the health check moved out of
ci.yml, which now calls the same script; its `image` job stays on `cserv`), logs in to
`registry.bitmapserv.org` as `bitmap` with `REGISTRY_TOKEN` on stdin, pushes `X.Y.Z` and `X.Y`, and
`latest` only when the version is the highest `vX.Y.Z` tag by version order, then reads every
name's manifest back through the token endpoint and fails unless all serve the pushed digest. The
release note (`scripts/release.py notes`) is the non-merge commits since the previous `vX.Y.Z` tag
by version order, grouped by Conventional Commit type, a breaking-change section first; it goes to
the log, then to a Gitea release created with the job token, where a refusal is a warning rather
than a failure. `workflow_dispatch` is a dry run by default, against `bitmap/sightline-dryrun` with
the single tag `dryrun-<run id>`; it deletes that version and fails unless it then answers 404. A
non-dry dispatch is refused off a `v*` tag ref. `tests/test_release_script.py` covers the
refusals, the `latest` choice and the note (the dev image now carries `scripts/release.py`).

*Proof on the PR branch (head `834aec1`).* Dry run **3567**, casper, success: plan `dry_run=true
tag=v0.1.0`; *v0.1.0 matches pyproject.toml 0.1.0*; build 300,522,209 bytes; `healthy`; *a real
release of v0.1.0 would push: 0.1.0 0.1 latest*; `Login Succeeded`; pushed
`sightline-dryrun:dryrun-3567` `sha256:99da7ceb…f723`, served back with the same digest; the
note (159 commits, no earlier tag); delete *before 200, DELETE 204, after 404*. Refusal **3568**
(`version_tag=v9.9.9`), casper, failure at the version check: *tag v9.9.9 says version 9.9.9,
pyproject.toml says 0.1.0*, exit 1; no build, login or push line in its log. Nothing left behind:
Gitea's `package_version` table holds no `sightline-dryrun` version but the internal `_upload`
row (`is_internal = t`), which Gitea keeps for any package that has received a blob, as
`sightline-measure-49` has since run 3561; it is not a tagged version and the version route
does not reach it. The log prints no token (the secrets are masked, and no step echoes one).

*Retention, read 2026-11-10 (read-only, Gitea DB `package_cleanup_rule`).* Before-state, verbatim:

```
 id | enabled | owner_id |   type    | keep_count | keep_pattern | remove_days | remove_pattern | match_full_name | created_unix | updated_unix
  1 | t       |        1 | container |         10 | ^(main|v.*)$ |           0 | ^sha-          | f               |   1792713489 |   1792713489
```

Owner 1 is `bitmap`; created 2026-10-22, never updated. Gitea 1.27.3's source
(`models/packages/package_cleanup_rule.go`, `services/packages/cleanup/cleanup.go`,
`services/packages/container/cleanup.go`, tag v1.27.3) compiles each pattern as
`(?i)\A<pattern>\z`, slices off the `keep_count` newest versions, and then keeps a version that is
`latest` (always, before any pattern), or matches the keep pattern, or is newer than `remove_days`
(0: none), or does **not** match the remove pattern. **Verdict: all three of Sightline's names are
kept.** `latest` by the container rule; `X.Y.Z` and `X.Y` because they do not match the remove
pattern under either reading of it. They do not match the keep pattern either, so the keep pattern
is not what protects them. **No change was made** and none is needed: the operator's authorisation
was to add keep patterns only if the rule would delete a release name, and it would not.

*Found while reading it (not changed; `~/docker` I59's, filed there).* Anchored as Gitea anchors
it, `^sha-` becomes `(?i)\A^sha-\z`, which matches only a version named exactly `sha-`, so the rule
as stored cannot delete any `sha-<hex>` version. Consistent with that: `accesslens` and
`accesslens-worker` each hold 90 `sha-*` versions (2026-10-19 to 2026-10-31), 80 beyond the keep
count, many older than the rule. Not determined: whether Gitea's `cleanup_packages` cron task has
run since (the session's token has no `read:admin`, and Gitea's log holds no cleanup line). Fixing
it widens a remove pattern, which this item may not do.

*The first release, 2026-11-10 (operator-authorised).* The merge commit of PR #63, `60d3728`, tagged
`v0.1.0` (annotated, the one tag pushed). Tag run **3575**, casper, success: *v0.1.0 matches
pyproject.toml 0.1.0*; build 300,522,321 bytes; `healthy`; pushed `0.1.0`, `0.1` and `latest`, each
`sha256:4e8ca48a50743de232885b127601ec7dd65375964213e1f02290b4e6d6ac25d2`, and the registry served
all three back with that digest through the token endpoint. **The job token may create a
release**: `POST …/releases` → 201, so the Gitea release `v0.1.0` exists with its note (162
non-merge commits, no earlier tag) and the image digest; no NEEDS DECISION. Checked independently
of the run: the releases API returns `v0.1.0` (not a draft, not a pre-release); Gitea's DB holds
versions `0.1.0`, `0.1` and `latest` of `bitmap/sightline`, all three pointing at the manifest blob
`4e8ca48a…25d2`; `docker pull registry.bitmapserv.org/bitmap/sightline:0.1.0` on the host (which
already holds a registry login) reported that digest, and the pulled image answered `/healthz` 200
with `"version":"0.1.0"` (one run, `--rm`, then the image removed).

**50 · FILED 2026-11-02 (operator, interactive). DONE — PR #58 (SPEC §09 *As built (item 50)*).
Pilot readiness: the master key from the environment, a state backup, and a pilot runbook.** What the pilot on the operator's host (see
*Deployment*) needs from this repository before a first live run.

*Decided 2026-11-02 (operator).*
1. **Keys.** Each person enters their own Canvas token and it is encrypted at rest — item 45
   built that. The **master key** that encrypts the tokens comes from `SIGHTLINE_SECRET_KEY` in
   the host's secret environment, never from a file in the data volume: in sign-in mode the app
   refuses to start without it, saying which variable to set and how to generate one. Local mode
   keeps the key file. A per-person passphrase was considered and declined: a queued or resumed
   run must reach Canvas while its starter is away.
2. **Backups are of Sightline's state, not of Canvas exports.** Kept: the run store (runs,
   recorded ratings and overrides, encrypted tokens, preferences), the review files under
   `runs/`, accepted bindings under `rubrics/`, and the delivered artifacts under `reports/`.
   Left out: `exports/` and `cache/`, which can be fetched again and hold course content that
   should not travel off the host. The master key is backed up separately, through the host's
   secrets handling, never beside the data.
3. **A pilot runbook**, `docs/PILOT.md`, for the operator's first live runs.

*Scope.* (1) the startup refusal and its test, the README and `.env.example` lines, and SIGN-IN.md
saying so. A key change is a re-entry of every token, and the runbook says so; key rotation is not
built. (2) `python -m sightline.backup <dest>`: a consistent snapshot of the SQLite store through
its online backup API (the store runs in WAL mode, so a file copy of a live store is not a backup),
plus the kept directories, into a dated directory, and a `--check` that opens a snapshot read-only
and reports what it holds. Restoring is documented, not automated. (3) `PILOT.md`: deploying on a
host with SWAG and Authentik by pointing at SIGN-IN.md; then a checklist the operator runs, in
order, recording what each step showed — Test connection; the content-export request on one course
and the Canvas permission it needed (item 23 left that unnamed, to be confirmed live); Check the
model host; Propose bindings on a live host; one course with known human ratings through Start,
review and export; the Authentik session cookie at browser close (item 47 could not determine it).
Each check names what to send back to the roadmap, as aggregates, never a course, person or the
institution.

*Traps.* No session runs the checklist: it contacts live Canvas, which the rules forbid. The backup
command must refuse a destination inside the data root. Nothing in PILOT.md names the institution
or its Canvas host.

*Acceptance.* The app in sign-in mode exits non-zero with the message when `SIGHTLINE_SECRET_KEY`
is unset, and starts when it is set. A backup taken while a run is writing opens and lists the run;
`exports/` and `cache/` are absent from it; a destination inside the data root is refused. Suite,
ruff and black green, each exit code read separately.

*Amended 2026-11-04 (operator).* The checklist in (3) gains three steps, and SIGN-IN.md's
deployment pointer gains one:
- **Access by group (item 51).** Before the first sign-in: the identity provider's application is
  bound to the users group and the admin group, so nobody else reaches the app;
  `SIGHTLINE_SIGNIN_USER_GROUP` and `SIGHTLINE_SIGNIN_ADMIN_GROUP` are set to those groups. The
  check: one person in each group signs in, and one person in neither is refused by the identity
  provider. PILOT.md names groups only as examples (`sightline-users`, `admins`).
- **The calibration corpus (items 12b and 52).** Run the corpus courses through Start, after the
  one-course check. Send back: how many were acquired and how many failed, by reason.
- **What comes back (item 25).** Keep every workbook and action plan returned edited, beside the
  run it came from, under the data root's `private/` (never `exports/`, which the backup leaves
  out; `private/` is added to the backup's kept directories). Send back: how many came back.

Item 50 lands after 51, so its runbook can describe both groups as built.

**51 · FILED 2026-11-04 (operator, interactive). DONE — PR #57 (SPEC §09 *As built (item 51)*). Sign-in admits only members of a users
group, or the admin group.** Item 45 made a person an admin by group membership; nothing makes a
person a *user*. Today any identity the proxy passes is let in, so the identity provider's
application policy is the only gate. *Decided 2026-11-04 (operator):* both — the identity
provider's application is bound to the two groups (the host's configuration, item 50's runbook),
**and** the app checks, so a loosened policy does not open the app to everyone the provider knows.

*Scope.* `SIGHTLINE_SIGNIN_USER_GROUP`, read from the same groups header item 44 reads and matched
exactly as item 45 matches the admin group. In sign-in mode with it set, a request whose identity
is in neither the users group nor the admin group is refused with **403** and a page naming the
group to ask for, rendering no run, course or setting; `GET /healthz` is answered as now. The admin
group alone suffices. Unset, nothing changes (any proxied identity is admitted, as item 44 built
it), and startup in sign-in mode logs one line saying so. Local mode ignores it.

*Readings taken here, stated so they can be reversed.* (a) **One place**: the check sits with the
sign-in middleware's identity, not in each view, so no route can forget it. (b) **Not required**
in sign-in mode: requiring it would break the reference deployment's default for no gain where the
provider already gates; the pilot sets it. (c) **Removal keeps data**: a person taken out of the
group keeps their runs in the store, an admin still sees them, and they cannot sign in to see
them.

*Traps.* Match the group name exactly, never by substring (`sightline-users` must not admit
`not-sightline-users`). The refusal is a page, not an empty body: the person needs to know which
group to request. CSRF and the proxy-secret refusal keep their order: a request that did not come
through the proxy is refused before group membership is looked at.

*Acceptance.* In the users group: admitted. In the admin group only: admitted as admin. In
neither: 403 on `/`, `/runs`, a run, a review and a form post, naming the group; `/healthz` still
200. Unset: today's tests pass unchanged. A substring group is refused. README, `.env.example` and
SIGN-IN.md (Authentik: bind the application to both groups; the oauth2-proxy example: its
allowed-groups setting) say so. The refusal page checked at 1400 and 390 px. SPEC §09 gains *As
built (item 51)*. Suite, ruff and black green, each exit code read separately.

**52 · FILED 2026-11-04 (operator, interactive). NEEDS MEASUREMENT. Does a larger model on the
existing model host settle the disagreement set better than the three runs?** Item 18's adapter
is parked for want of ChatGPT Edu API access; its entry notes that Ollama serves the same
OpenAI-compatible API, so the escalation endpoint could be a larger model on the host Sightline
already uses.

*The measurement, when it can run.* It needs the corpus courses acquired, so it waits on the pilot's
corpus runs (item 50's checklist), as 12b does. Then: which larger models fit on the model host
beside the extraction model (memory, and whether Ollama must unload one to load the other); and,
re-running only each corpus course's disagreement set on the best that fits, whether its verified
quotes are stable across two runs where the three runs were not, how many fewer rows stay routed,
and the wall-clock cost per course. The metric is written into the harness before any result is
read. The comparison is with the three-run router and the corpus's human ratings as targets; it
never yields an accuracy or confidence figure for Sightline, and its write-up says so.

*Outcomes.* (a) It settles materially more rows at an acceptable cost: item 18 is re-specified
against the Ollama endpoint and relabelled. (b) It does not: 18 stays parked, and the numbers are
recorded so this is not re-asked. Harness and aggregates under `measurements/52-escalation/`;
nothing that names a course, passage, person or the institution.

*Traps.* The model host's concurrency is one: the measurement must not run while a pilot run is
active (item 46's queue is the gate). A model that does not fit is a result, not a reason to
shrink the extraction model.

**41 · FILED 2026-10-29 from `~/docker` TODO I267 (operator, interactive). DONE 2026-11-09 — PR #55. **A cancelled
`image` job leaves its sample-report container running on the runner's shared DinD daemon.**

*Built (PR #55).* The step now names its container `sightline-ci-sample-${GITHUB_SHA}`, runs `docker rm -f` on
that name first, and runs it with `--memory 512m --memory-swap 512m`. The `always()` cleanup step
removes it and the health-check container before the images. **Measured peak:** 172, 180 and
191 MiB (`/sys/fs/cgroup/memory.peak` read at the end of three runs of the step's command in a
locally built dev image under a 4 GiB swap-off bound; probe self-test: `true` read 5 MiB, a 300 MB
allocation read 304 MiB). **Chosen limit: 512m**, about 2.6 times the highest peak. The step passes
at 512m, and at 96m it is OOM-killed (exit 137), so the bound is enforced. Measured on the host
daemon, not inside DinD.

*The cancel acceptance could not be run from a session (2026-11-05).* No session can issue a
cancel: Gitea 1.27.3 has no cancel endpoint (its swagger lists none, and
`POST /repos/bitmap/sightline/actions/runs/{id}/cancel` answers 404), and the API token does not
authenticate web routes (`/user/settings` answers 303 to the login page). A push to the PR while
the step ran does not cancel the earlier run either: `bb099de` was pushed, and when DinD listed
`sightline-ci-sample-bb099de…` the `6fd965a` push went out. Runs 3256 and 3257 both ran to the end.
That is consistent with *nothing cancels a run automatically* above. What was seen on DinD
(`docker ps -a`, polled every 3 s): each run's named sample container lasted only for its step,
then the health-check container lasted for its own step, and after each step nothing
`sightline-*` was left. **Indirect evidence that the cleanup step runs on a cancel on this
runner:** caltidy job 11041 (cancelled 2026-11-03) ran its `always()` step "Remove the hermetic
container" (`docker rm -f` of its named container, conclusion success), and its log reads
"Job cancelled" after that step. Its next step, which has no `always()`, was skipped. *Still to
do (operator):* cancel PR #55's `image` job from the web UI during the sample-report step (it
starts about 1 min into the job, after both builds, and runs about 25 s). Then check
`docker exec act_runner_dind docker ps` for `sightline-ci-sample-*` once cleanup has run, re-run
the job, merge PR #55, and mark this item DONE.

*Decided 2026-11-09 (operator): merge on the indirect evidence.* The caltidy cancel on this runner
shows an `always()` cleanup step runs on a cancel, which is what the fix relies on; the live cancel
check was not run. If a leaked `sightline-ci-sample-*` container is ever seen on DinD, reopen this
item.

*Evidence.* The `image` job (`.gitea/workflows/ci.yml`, label `cserv`) runs
`docker run --rm "sightline:ci-dev-${GITHUB_SHA}" pytest -q -rs tests/test_sample_report.py`
against `act_runner_dind`. Cancelling a job kills the job container and with it the `docker run`
*client*, not the container that client started: `--rm` only fires when the container exits on
its own, and the container has no name, so nothing finds it afterwards. On 2026-10-29 that
pattern in caltidy's PR gate, with re-pushes cancelling runs, took a DinD daemon with no memory
limit to 28.5 GiB, and the host OOM-killed processes across every service (I267). The daemon now
has a 16 GiB ceiling shared by every repo's jobs.

*Exposure here is small.* `ci.yml` has no `concurrency` block, so nothing cancels a run
automatically: only a manual cancel during that step leaks, and the step runs one test file. The
health-check container in the next step already does this right (named, `docker rm -f` first and
after). It is Tier 0 because a leak on the shared daemon lands on other projects' jobs, not on
this one's.

*Fix.* Give the sample-report step the health check's shape: a fixed name
(`sightline-ci-sample-${GITHUB_SHA}`), `docker rm -f "$name" || true` before the run, the name
added to the `always()` cleanup step, and `--memory` set from a measured peak with swap off
(`--memory-swap` equal). If a `concurrency` block with `cancel-in-progress` is ever added, the name
must be per ref rather than per SHA, so a new run finds the old one's container (caltidy PR #108's
shape).

*Acceptance.* Cancel the `image` job during the sample-report step. Afterwards
`docker exec act_runner_dind docker ps` lists no `sightline-ci-sample-*` container once the
cleanup step has run, and a re-run starts with none. All CI jobs green.

*Shares the cause:* caltidy (fixed, PR #108), accesslens (its item 165), syllabuslock (its B5).

**43 · DONE 2026-10-30 — PR #48.** Filed 2026-10-29 by item 36's session (PR #43). **The
application's restart recovery takes over a run another process is executing.**

*Evidence.* `RunStore.recover_interrupted()` marks **every** run whose status is `running` as
`interrupted`; it cannot tell whose it is. Three places call it:
- `BackgroundRunner.recover()` at app startup, after which `resume_all()` submits every
  interrupted run;
- `BackgroundRunner.shutdown()` at app shutdown;
- `python -m sightline.batch resume`, which calls it before executing.

A run started by `python -m sightline.batch run` executes in its own process and is `running` only
in the store. So starting or stopping the app while a CLI run is going marks that run interrupted,
and an app start then **executes the same run a second time, concurrently**. That means two
processes writing one run's courses and events, competing for one model host, and with the
fresh-export setting on, a second content-export POST to each course. Observed in item 36's
screenshot QA: a run marked `running` in the store, as a CLI run leaves it, was flipped by the app's
shutdown (`runs_interrupted` logged with its id). The double execution was not reproduced; it
follows from `resume_all()` reading `resumable_runs()` after `recover()`.

*Why it needs a decision.* The store has no notion of which process owns a run. The options trade
differently:
- (a) an owner record on the run (pid and host, or a heartbeat timestamp), which recovery checks
  before taking a run over;
- (b) one process at a time: the CLI refuses to run while the app is up, or the reverse;
- (c) recovery only touches runs this process started, and a run orphaned by a dead CLI process
  stays `running` until somebody resumes it by hand.

Item 36's start check already treats a store-`running` run as busy, so (a) or (c) would also stop
a stale `running` row from blocking Start forever after a CLI crash.

*Shares the cause:* none. It is a defect in sightline's own run ownership, not a process gap.

*Decided 2026-10-30 (operator, interactive): (a), an owner record. READY.* A run that is executing
records its owner — host name and process id — and a heartbeat time the owner refreshes while it
works. Recovery, at app start, at app shutdown and in `batch resume`, takes over only a run whose
owner is gone: on the same host, a process id that is not alive; on any host, a heartbeat older
than the stale limit. The app's shutdown marks interrupted only the runs it owns. Item 36's start
check counts a `running` run as busy only while its owner is live, so a command-line crash no
longer blocks Start forever. A `running` row with no owner was written before this item and is
treated as orphaned, as today.

*Trap.* The app container and a command-line run in another container can share the data volume
but not a process namespace, and the host name is the container's. A process id means something
only when the host name matches; across hosts the heartbeat is the whole test.

*As built (PR #48).* `runs` gains `owner_host`, `owner_pid` and `owner_heartbeat_at` through
`ADDED_COLUMNS`. `sightline.ownership` holds the rule and its two constants: `HEARTBEAT_INTERVAL`
is 30 seconds and `STALE_AFTER` is ten intervals, five minutes. The heartbeat is a thread, not an
asyncio task, so a stage that awaits the model host or holds the event loop in a long synchronous
parse cannot delay it. `RunHold` claims a run with a compare-and-set on the owner record, so of two
processes reaching for one orphaned run exactly one wins. It beats while the run executes and
clears the record on the way out. A run still `running` at that point is marked interrupted
instead of being left for the next recovery. The background runner claims before it marks a run
`running`. `python -m sightline.batch run|resume` execute under a hold, and `resume` of a run with
a live owner exits 2 and names `status`. App shutdown interrupts only this process's runs
(`RunStore.interrupt_owned`). Start counts a store-`running` run as busy only while its owner is
live. One case the decision did not name, decided here: a record that carries **this** process's
own pid on this host is live only while this process holds the run, because a restarted container
gives its app the same small pid under the same host name. Two limits remain:
- Reuse of a pid by an unrelated process on the same host is invisible to a pid check. The
  heartbeat ends it within `STALE_AFTER`.
- An owner taken over after five silent minutes (a suspended machine, say) stops beating when it
  notices, but it does not stop executing.

Tests: `tests/test_ownership.py`, and the Start tests in `tests/test_run_screens.py`. They use real
child processes, live or reaped, and a host name that is not this one. With the liveness rule
disabled, 9 of them fail.

**42 · DONE 2026-10-29 — PR #44.** Filed 2026-10-29 by item 36's session (PR #43). **A run that
completed with failures records no finish time.**

*Evidence.* `RunStore.set_run_status` sets `finished_at` only for `succeeded`, `failed` and
`cancelled`. `partial` is terminal too (`TERMINAL_STATUSES` in `sightline.models`), and the batch
runner ends a run with some courses reviewed and some failed in exactly that status. Seen in item
36's screenshot QA: a partial run's page read *Finished: Not yet*. The page now says *Not recorded*
for a finished run with no time; `GET /api/runs/{id}` and `python -m sightline.batch status` still
carry `finished_at: null`. This is wrong output with no error.

*Fix.* Set `finished_at` for every status in `TERMINAL_STATUSES` (leaving `interrupted`, which is
resumable, unset), and test each terminal status. Then the run page's *Not recorded* branch is
reached only by runs recorded before the fix.

*As built (PR #44).* `set_run_status` stamps `finished_at` for every status in `TERMINAL_STATUSES`;
`running` and `interrupted` leave it unset. Runs already in a store are not backfilled, so the run
page keeps its *Not recorded* branch, tested with a terminal run built directly in the store.
Local: full suite 1935 passed, 3 skipped; `ruff check` exit 0, `black --check` exit 0.

*Shares the cause:* none. It is a defect in this store's write, not a process gap.

**40 · FILED 2026-10-29 (operator, interactive). NEEDS DISCUSSION. Sign-in through the
institution's single sign-on, so one Sightline instance can be offered to several users.**

*The ask, verbatim in substance:* run Sightline behind SSO and offer it to multiple users with a
login, and take the reviewer name an override records from the signed-in identity (item 16 Q1).

*Why it is a discussion and not a build.* It reverses a premise the code and SPEC rest on.
`sightline.views` and §09 describe a single-user local tool: no login, no CSRF token, one set of
preferences, and "no production deployment" (*Deployment*, above). Several users on one host
change each of those. Questions to settle before it is READY:
1. **Identity provider and protocol.** OIDC against which provider. A self-hosted identity
   provider fronting the institution's SSO is one route; registering with the institution's
   provider directly is another. Which claim is the reviewer name (display name, email, or
   subject id with a display name beside it)?
2. **Where it runs.** A shared host is a deployment. The roadmap has none, and AGENTS.md forbids
   deploying from a session. Who operates it, and does the one-process-per-container rule hold
   (an auth proxy in front is a second container, not a second process in this one)?
3. **In the app, or in front of it.** A forward-auth proxy passing a verified identity header is
   the smallest change to the app. Native OIDC in FastAPI is self-contained. Either way the app
   must refuse a request that did not come through it.
4. **Canvas credentials.** Today one token in Settings. Per user, or one service token? A shared
   token means every user acts as its owner in Canvas, and content export POSTs write remote
   state as that owner.
5. **Whose data.** Runs, reviews, overrides and exports are one store today. Does every user see
   every run, or only their own? Who may open a review, which is what satisfies the export gate?
6. **Settings scope.** The model host, model and Canvas URL are instance settings; the reviewer
   name becomes the identity. Who may change instance settings (a role)?
7. **What changes with a login.** CSRF protection on every form post, session expiry, and the
   model host's concurrency of 1: two users' runs would queue on one model host (item 36
   already refuses a second active run).

*Depends on:* item 16's reviewer lookup (Q1), which this item replaces. *Blocks:* nothing queued.

*Decided 2026-10-30 (operator, interactive). Split into items 44–47; nothing is built under 40.*
1. **Identity provider and protocol:** a self-hosted identity provider federates the
   institution's SSO over OIDC, and an auth proxy in front of the app passes a verified identity.
   **Reviewer name:** the stable subject id is the identity; the display name is shown beside it,
   so a renamed person keeps their history.
2. **Where it runs:** undecided. Build host-agnostic, with a reference compose file (item 47). A
   person deploys; a session never does. One process per container holds: the identity
   provider, the proxy and the app are three containers.
3. **In the app or in front:** in front. The app trusts the identity headers only from the proxy
   and refuses any request that did not come through it.
4. **Canvas credentials:** each user's own token, encrypted at rest with the existing
   `sightline.credentials` mechanism. Reads and content-export POSTs happen as the person who
   started the run. The Canvas base URL stays an instance setting.
5. **Whose data:** users see, review and export their own runs; an admin sees every run.
   Opening a review — what satisfies the export gate — needs access to that run.
6. **Settings scope:** an admin role, granted by membership in an identity-provider group, may
   change instance settings (model host, model, Canvas base URL). Everyone else has per-user
   settings only.
7. **With a login:** a Start while another run is active is queued first-in-first-out, shows its
   position, and its owner (or an admin) can cancel it while it waits. Sessions last 8 hours and
   end when the browser closes; the proxy holds the session, so this is the proxy's
   configuration (item 47). Every form post carries a CSRF token (item 44).

*A reading taken here, stated so it can be reversed:* signing in is a mode, off by default. With
no proxy configured the app is today's single-user local tool, unchanged, and the Reviewer
setting still names the reviewer.

**44 · DONE 2026-10-30 — PR #50.** Filed 2026-10-30 (split from 40). **Signed-in identity behind a trusted proxy.**
A sign-in mode, off by default. When on, every request must carry the proxy's identity headers
(subject, display name, groups; names configurable) and a shared secret the proxy adds, or it is
refused with 401 before any route runs — a request that did not come through the proxy is not
served. `current_reviewer` returns the signed-in identity, and an override records the subject id
beside the display name (a new column; old records keep their name and no id). Every form post
carries and checks a CSRF token, in both modes. The Settings screen's Reviewer field is hidden in
sign-in mode. Session lifetime is the proxy's (item 47), not the app's. Header names are
configuration, with defaults that match Authentik's proxy outpost, and nothing else is
provider-specific: oauth2-proxy in front of Entra ID must work by changing configuration alone. *Does not* scope data by
user, add roles or touch Canvas tokens: that is 45.

*As built (PR #50).* `sightline.signin` and `sightline.csrf`, two middlewares ahead of every
route; SPEC §09 *As built (item 44)* has the detail and three readings taken. What 45 and 47 start
from: the identity is `request.state.identity` (`sightline.signin.Identity`: subject, name,
groups), read through `sightline.review.identity.current_reviewer`; groups are parsed with
`SIGHTLINE_SIGNIN_GROUPS_SEPARATOR` and nothing reads them yet; the secret header defaults to
`X-Sightline-Proxy-Secret`, which 47's runbook tells the proxy to add; `GET /healthz` is the one
unauthenticated path. The rubric screens' acceptance history still records the display name only
— if 45 wants the subject there too, it is a small change in `sightline.rubric.accepted`.

**45 · DONE 2026-10-30 — PR #51.** Filed 2026-10-30 (split from 40). **Runs per user, an admin
role, and per-user Canvas tokens.** A run records the subject who started it. The run list, run pages,
reviews and exports show a user only their own runs, and anything else answers 404, not 403.
Admin is membership in a configured identity-provider group, read from 44's groups header; an
admin sees every run and alone may change instance settings. Each user stores their own Canvas
token, encrypted with `sightline.credentials`; a run uses its starter's token, including when it
resumes after a restart, and a run whose starter has no token fails with that remedy. In
local mode there is one implicit user who is admin, so nothing changes.

*As built (PR #51).* `sightline.access` (`viewer`, `visible_run`, `visible_course`) is the one
lookup; SPEC §09 *As built (item 45)* has the detail and four readings taken. What 46 starts from:
a run's starter is `Run.starter_subject` (`None` for command-line and older runs), the test for
"its owner (or an admin)" is `viewer(request).can_see(run)`, and Start's refusal for somebody
else's active run already names it as another person's run without its id. *Open, for the
operator:* proposing, accepting and reverting rubric bindings is not admin-only. The decision
names the model host, the model and the Canvas base URL as instance settings, and this item adds
the export preference. Accepted bindings apply to every later run, so whether they are an instance
setting too is a decision, not a reading.

**46 · DONE 2026-10-30 — PR #52.** Filed 2026-10-30 (split from 40). **Queue a
run behind the active one.** Start while a run is active accepts the run as queued instead of refusing it. Queued runs
execute one at a time in the order they were started; the run page reads *queued, N ahead*; the
starter or an admin can cancel a queued run. A command-line run with a live owner (43) counts as
the active run. No priority, no reordering, no estimate of when it starts. *The dependency on 43
is met (DONE 2026-10-30, PR #48): `sightline.ownership.owner_is_live` is the test for "a live
owner", and `sightline.new_run.active_runs` already applies it. The dependency on 45 is met too (DONE
2026-10-30, PR #51): a run's starter is `Run.starter_subject`, and
`viewer(request).can_see(run)` (`sightline.access`) is "its starter or an admin", the test for
who may cancel a queued run.*

*As built (PR #52).* SPEC §04 *Runtime* and §09 *As built (item 46)* are the description. A new
status `queued`; `BackgroundRunner` holds the one queue task (`ahead_of_queue`, `must_queue`,
`queue_positions`, `start_queue`); `RunStore.queued_runs`, `take_queued` and `cancel_queued` are the
store's side, the last two compare-and-sets on the status. `POST /runs/{id}/cancel` in
`sightline.run_screens`. `runs` gains `cancelled_by_subject` and `cancelled_by_name` through
`ADDED_COLUMNS`. Three readings taken, in §09: who the page names as the canceller; `batch resume`
refuses a queued run; proposing is refused while runs are queued. Tests: `tests/test_run_queue.py`
(order, one at a time, positions, cancel by starter / by admin / refused for anybody else with the
404 of an unknown run, a restart keeping the queue, waiting behind a live command-line run on this
host and another, waiting while proposing), and item 36's three refusal tests in
`tests/test_run_screens.py` rewritten as queue tests. Each of five deliberate breakages of the queue
(ignore a live command-line run, start while busy, last-in-first-out, ignore the resume backlog,
cancel without the access check) fails at least one of them. Screenshot QA at 1400 and 390 px: a
queued run, the run list, a cancelled run and the Start form's notice, `scrollWidth == innerWidth`
on all eight.

**47 · DONE 2026-10-30 — PR #53.** Filed 2026-10-30 (split from 40). READY once 44 landed and the
products were decided. **Reference deployment: identity provider, proxy and app.** A reference compose file — identity provider, auth proxy, app; three containers — and a
runbook: federating the institution's SSO, the admin group, the 8-hour browser-session cookie,
the shared secret 44 checks, and keeping the app unreachable except through the proxy. Host-
agnostic, with `canvas.example.edu` and fake values only; no session deploys it. The one open
question is the products (for example Authentik with its own outpost, or Keycloak with
oauth2-proxy). Depends on 44.

*Decided 2026-10-30 (operator): Authentik, and nothing Authentik-only in the app.* The reference
deployment uses Authentik and its proxy outpost; the operator already runs an Authentik instance,
so the compose file attaches to an existing one rather than requiring a new one, and says how to run
one where none exists. The app must stay compatible with other providers, Microsoft Entra ID
(Active Directory) named: the runbook carries a second worked example, oauth2-proxy in front of
Entra ID, and item 44's header names and the admin group are configuration, never Authentik
constants. *Entra's trap:* its group claim carries group object ids, not names, so the admin group
is configured as whatever string the proxy forwards, and the runbook says so.

*As built (PR #53).* SPEC §09 *As built (item 47)* is the description, with three readings taken.
`docker-compose.signin.yml` is two containers, the app and an Authentik proxy outpost, because the
decision attaches to an existing Authentik; the runbook links to Authentik's own installation for
where none exists. The app publishes no port, shares only an `internal` network with the outpost,
and keeps the pinned subnet on its egress network. Secrets come from `.env` (the app) and
`.env.outpost` (the outpost), never from the file. `docs/SIGN-IN.md` covers federation, the admin
group, the session, the scope mapping that adds the shared secret, the provider and outpost, and the
checks to run after deploying; its second example is oauth2-proxy v7.13.0 in front of Entra ID, its
configuration started offline (no identity provider contacted). `tests/test_signin_compose.py`
checks the file in CI, with every check fired against a broken copy; its `docker compose config`
half skips where there is no compose CLI, which is CI's test job. *Open, for whoever deploys it:*
oauth2-proxy can bound the session at 8 hours or end it at browser close, not both, and whether
Authentik's outpost cookie ends at browser close was not determined without a live instance.

**39 · FILED 2026-09-29 by item 37's session (PR #34). READY, queued 2026-10-29: latent, nothing
matches today. Every other bare pattern in `.dockerignore` excludes at the context root only.**

*Evidence.* Item 37 measured that Docker matches a bare `.dockerignore` pattern against the
context root only (177 host `.pyc` files reached the dev image through `__pycache__/`). The same
holds for the rest of the file: `.env`, `.env.*`, `*.imscc`, `*.pem`, `*.key`, `*.token`,
`config.local.*`, `*.sqlite`, `*.sqlite3`, `*.db`, `secrets/`, `private/`, `instance/` and the
cache directories. `.gitignore` means the same lines at any depth, so a `.env` or an `.imscc`
dropped under `examples/`, `src/` or `tests/` is kept out of git and still copied into the image.
A walk of the working tree on 2026-09-29 found **0** such nested files, so nothing has shipped.

*Fix.* Prefix each secret- and data-shaped pattern with `**/`, keep `.dockerignore` mirroring
`.gitignore`'s intent, and extend `tests/test_dockerignore.py` to assert the set. `data/` is a
judgement: it is the data root only at the top level, and `**/data/` would also drop any package
directory named `data` — check `src/` for one before widening it.

*DONE — PR #41.* Every secret-, data-, cache- and editor-shaped pattern in `.dockerignore` carries
`**/`, and `!.env.example` became `!**/.env.example`. `.git`, `.gitignore`, the root-only `docs/`
with its two exceptions, the Dockerfile and `.gitignore` are unchanged. **`data/` was widened to
`**/data/`.** `.gitignore`'s `data/` already ignores a directory named `data` at any depth
(`git check-ignore` matches `src/sightline/data/x.json`), so no tracked path can live under one,
and there is no `data` directory under `src/`, `tests/`, `examples/`, `rubrics/` or `assets/`.
`tests/test_dockerignore.py` now carries a Docker pattern matcher. It is self-tested both ways
(bare is root-only, `**/` is any depth, the last match decides). The test plants one nested file of
each of 19 shapes and asserts each is excluded, keeps `.env.example` at any depth, and checks that
every tracked file the Dockerfile copies stays in the context. Against main's `.dockerignore`,
19 of these tests fail.

*Measured* (item 37's method). Two `git archive` extracts of the branch, each with the same 19
nested files planted holding a marker string: one built with main's `.dockerignore`, one with the
branch's. Both stages of each were built, and planted files under `/app` were counted by content
(controls: an impossible marker reads 0, `OSCQR` reads non-zero). Dev image **19 → 0**, runtime
**15 → 0** (runtime copies no `tests/`). Files outside `/app/.venv`: dev 275 → 256, runtime
165 → 150. The main-minus-branch file list is exactly the planted set, and the branch image holds
no file the main image lacks, so the change drops nothing the app ships. The suite in the branch's
dev image (sample-report comparison required): 1848 passed / 25 skipped.

**37 · FILED 2026-09-29 by item 14's session (PR #31). READY. `.dockerignore` keeps host
bytecode out of the build context only at the top level, so a locally built image carries the
developer's `__pycache__` — and the home directory each `.pyc` was compiled under.**

*Evidence.* `.dockerignore` lists `__pycache__/` and `*.py[cod]`. Docker matches those against the
context root, so `src/sightline/**/__pycache__/` and `tests/__pycache__/` are copied by `COPY src`
and `COPY tests`. Measured on images built from a working tree that had run the suite: 106 of the
106 files in the dev image's `/app/tests/__pycache__/` contain the string `/home/<user>/dev/sightline`,
and 93 files under the runtime image's `/app/src` do; a pytest failure inside the dev image prints
the host path as the test's file name. A CI checkout has no bytecode, so CI's images are clean and
nothing has been published; it is a local-build leak of a username and a path, not of a secret.

*Fix.* `**/__pycache__` and `**/*.py[cod]` in `.dockerignore` (Docker's `**` matches any depth),
and a test that reads `.dockerignore` and asserts both patterns are there. Check it by building the
dev image from a tree with bytecode in it and counting the files under `/app` that contain the host
path (0 expected). Count by content, not by `.pyc` name: whether the image's own `uv sync` compiles
anything under `/app/src` was not checked.

*DONE — PR #34.* `**/__pycache__` and `**/*.py[cod]`, and `tests/test_dockerignore.py`. Measured
on a `git archive` extract of `058411b` after the suite had run in it on the host (177 `.pyc` under
`src/` and `tests/`), building each stage before and after, counting files under `/app` whose
content holds the extract's path (`grep -rlaF`; controls: a marker string that cannot occur reads
0, `OSCQR` reads non-zero): dev image **177 → 0**, runtime image **94 → 0**. The open question is
answered: the image's own `uv sync` compiles nothing under `/app/src` — no `.pyc` outside
`/app/.venv` in either image after the fix. In the dev image the suite read 1844 passed / 2 skipped
before and 1844 / 4 after (the new test skips where there is no build context; CI's checkout runs
it), and before the fix pytest named every test file by the host path. The test fails against the
old `.dockerignore` and passes against the new one.

**36 · DONE 2026-10-29 — PR #43.** Filed 2026-09-29 (PR #30) under operator decision D2
(2026-09-25; quoted in item 16's entry); READY once item 16 landed (PR #42). The run-progress
screen and the New run screen. SPEC §09 lists both, and until D2 no item built either.

*As built.* SPEC §09 *As built (item 36)* is the description; in short:
- **New run** is `/courses` extended. The courses Canvas resolved come back with a Start form,
  each ticked where its content can be read, and a rubric picker over `shipped_packs()` with
  `uccs-oscqr-3-1-3` selected. `POST /runs` re-checks, calls `create_batch_run` and
  `BackgroundRunner.submit`, and redirects to the run's page. The picker's options are
  `sightline.new_run.RubricChoice` values, which is where item 22 part 2 attaches.
- **Refusals,** each naming Settings or the run in the way: no Canvas credential, no model host,
  no model chosen, and a run that is running, meaning one of `active_run_ids` or one the store
  records as `running` (`RunStore.running_runs`). It also refuses a non-id, an unknown rubric, no
  course chosen, and the cap (`BatchTooLargeError`'s own message).
- **Run progress** is `sightline.run_screens`: `/runs` and `/runs/{id}`, per course and per stage
  with each stage's examined count in its own unit and its statement. It shows a failed stage's
  summary and remedy, the run's own failures from its log, and the run log. Each course with a
  result links to its review; each course nobody has opened shows a closed export with the gate's
  reason. An interrupted run names the resume command and has no button.
- **The live view** is an optional script that polls the API and reloads on change.
- **Calls made:** the stored stage name `score` is shown by its title, never as the word. The
  Canvas credential is a start blocker as well as the model host, because acquisition aborts
  without it exactly as extract does.
- **Not built:** item 22 part 2, anything of item 40, a resume button, a comparison view, and
  export-wait progress inside a run (a batch passes no export-progress callback).
- **Found and filed:** items 42 and 43.
- **Evidence:** 22 tests in `tests/test_run_screens.py`. One starts a run from the screen through
  `live_pipeline_factory` against the recorded `course-acquisition` Canvas fixture and the recorded
  model host. Screenshot QA at 1400 and 390 px read `scrollWidth == innerWidth` on all 18
  measurements.

*Why it was blocked:* the run screen's reason to exist is taking a designer from a finished course
to its review. That target is item 16's, which was NEEDS DISCUSSION until 2026-10-29. Nothing else
was open. The entry below is the contract it was built to, unchanged.

*What exists to build on (at `a76181c`):*
- **Execution:** `sightline.runner.BackgroundRunner`, wired in `sightline.app`'s lifespan to
  `BatchRunner.handle`. It runs one asyncio task per run in the app process, and a restart recovers
  and resumes. `submit(run_id)` has no HTTP caller yet.
- **Starting a run:** `sightline.batch.create_batch_run(store, references, rubric_pack=, cap=)`,
  which enforces the 16-course cap (`BatchTooLargeError`).
- **Progress:** `sightline.batch.progress_of(store, run_id)`, already served as
  `GET /api/runs/{run_id}`, and the same data `python -m sightline.batch status` prints — including
  each course's opened / not-opened export state.
- **Course resolution:** `GET/POST /courses` (paste or CSV, looked up in Canvas; item 02).
- **Rubric choice:** `sightline.rubric.shipped.shipped_packs()`.
- **Preferences:** model host and model, `PreferenceStore`.

*Build:*
1. **New run.** Extend the `/courses` flow rather than add a parallel one. Accepted courses, plus
   a rubric picker defaulting to `uccs-oscqr-3-1-3`, go to Start, which calls
   `create_batch_run` → `BackgroundRunner.submit`.
   - Before starting, show whether a model host and model are set. The extract stage aborts a run
     without them, so refuse to start and name the Settings screen.
   - **Refuse to start while `BackgroundRunner.active_run_ids()` is non-empty**, and name the
     active run. Two batches would compete for one model host; `runner.py` gives that reason for
     resuming serially. A run started from the CLI is another process, and shows only as `running`
     in the store — show it the same way.
   - Bundles stay on the CLI. SPEC §09's New run takes course URLs, ids or a CSV.
2. **Run progress.**
   - A list of recent runs (`RunStore.list_runs`), and a page per run.
   - Per course and per stage: what each stage examined and its statement, never a percentage. Every
     failure and its remedy are shown. (Item 70 adds a running course's step as counts, with an
     estimate and one bar; see the trap below.)
   - The live log is the page re-read on reload, as the model-install progress already is. An
     optional script polls `GET /api/runs/{run_id}`.
   - Each reviewed course links to item 16's review.
   - A closed export control, with the gate's reason, sits beside each course nobody has opened.
   - An interrupted run is shown as interrupted, with `python -m sightline.batch resume <id>` as the
     remedy. No resume button: the app already resumes what it was running when it restarts.
3. **Correct the docstring** of `GET /api/runs/{run_id}` in `sightline/views.py`, which still says
   the screen is part of item 16.

*Traps:*
- no progress bar or completion percentage — a count of courses reviewed is a count. *Amended by item 70
  (operator, 2026-12-14):* a bar is allowed on a running course's run progress only, labelled an
  estimate and always beside the counts it is drawn from; never on a review, a report, a finished run
  in the run list, or anything that describes the course;
- `partial` must read as "Completed with failures" (`STATUS_LABELS`);
- nothing logs a course reference (item 17);
- starting a run from the screen requests a Canvas content export (item 23) — in tests and QA, use
  the recorded-fixture transport only, and never a real course;
- item 22's binding-confirmation screen attaches to the rubric picker later; it is not built here.

*Acceptance:*
- A run is started from the screen against recorded fixtures, and its progress renders per course
  and per stage.
- A second start is refused while one is active.
- Start is refused without a model host.
- A failed stage renders its remedy.
- Every reviewed course links to its review, and every unopened one shows the closed export with its
  reason.
- Screenshot QA is done at 1400 px and 390 px, with `scrollWidth == innerWidth` measured.
- The full suite is green, ruff and black exit codes are read separately, and all CI jobs are green.

**24 · DONE 2026-10-29 (PR #29, then PR #45). How often two reviewers choose the same rating, and
the near-boundary marker, on every surface a human meets.**

*Part 2, 2026-10-29 (PR #45), the re-run the operator decision below asked for.* Its gate held:
12a (PR #20), 14 (PR #31) and 16 (PR #42) were DONE on `main`. Part 1 (below) was all on `main`
and none of it was redone; this run rendered it.
- **The PDF.** The *what this document is* block carries `brief()`, then — only in a report where
  some row carries a marker — `near_boundary_legend()`, the marker's one explanation. Both sit
  before the reviewer's-rating paragraph (item 16, Q2), so neither reads as describing a rating
  somebody recorded. A marked row carries 12a's persisted marker: a *Near a band threshold* field
  after the proposal's *Estimated effort* in a row in full, and a `Near a band threshold: …` fact
  after the proposed reading in a compact line, before any reviewer's-rating fact.
- **The review screen.** The marker is a field after *Estimated effort*. Every row closes with
  `brief()`, collapsed under *How often two human reviewers choose the same rating*. It sits after
  the decision block, outside it: near the rating controls, but not a banner and not under the
  *Reviewer's rating* heading. On a marked row the collapsed statement also carries the legend.
  There is no new grouping, filter or sort.
- **The marker is rendered, never recomputed.** Tests tamper a persisted marker and see the tampered
  distance on both surfaces. It reads as hours, a distance, a threshold and a margin. It has no
  percentage, star, colour or hedge word.
- **The guard, on the surfaces.** The PDF's register reading now runs sentence by sentence, because
  `self_assessment` is a per-sentence rule. Read as one blob, the human figures sat "beside" every
  mention of Sightline in the document. The reading also plants "Sightline agrees with reviewers
  91% of the time" and fires. The screen test plants the four forbidden constructions.
- **Tests replaced:** items 14's and 16's "item 24 is not rendered yet" absence tests became
  presence and placement tests. Item 16's field-prefix check now stops at *Proposed rating*.
- **The sample report** was regenerated by `scripts/make-sample-report.sh`.
- **Screenshot QA**, 1400 px and 390 px: the index, ACD, MOB and ENIN, plus the expanded statements
  on ACD 1 and MOB 8. `scrollWidth == innerWidth` on all 12.
- **Two bank entries:** `near_boundary_fact` and `agreement_heading`.
- *Noted, not changed:* `near_boundary_legend()` says the lowest margin is wider. That holds for the
  shipped table (0.25 h against 0.1 h), but an effort override file could set the lowest margin
  equal to or below the others, and the sentence would then be false. It needs a guard if
  overrides with other margins are ever used.

*Part 1, 2026-09-29 (PR #29), queue entry `99g-`: one data file, the guard, the README. The PDF and
review-screen halves waited for those surfaces.*

*Why only part of it.* The item annotates the PDF (item 14) and the review screen (item 16), and
when it ran neither was on `main` (both still staged). **Operator decision, 2026-09-25 (bitmap,
interactive): re-run item 24 after item 16 lands, gated on 14 and 16 being on `main`, finishing
whatever this run left undone.** So this run built everything that does not need those surfaces,
and built it so the re-run only has to call it.

*What shipped.*
- `src/sightline/voice/agreement.yaml` — the pairwise human-agreement figures, **the only place
  they live**, with the corpus size, scope, provenance and the three limits (small sample; too few
  Major Revision ratings to say anything about that boundary; the pairs are different pairings,
  one of them the same role twice on a later instrument revision). The loader refuses a file that
  drops a limit, a key nobody decided to publish (a rating distribution is refused by name in the
  tests), and inconsistent counts.
- `sightline.voice.agreement` — templated sentences from that data and `phrases.yaml`, no model:
  `brief()` (the two-sentence form **for the PDF's *what this document is* block and the review
  screen**), `full()` / `markdown()` (the long form; the README block must equal `markdown()`), and
  `near_boundary_legend()` (the marker's one explanation, margins in hours, never a percentage).
  A template that the data stops supporting ("every disagreement was one band") raises rather than
  renders.
- The register lint's **`self_assessment` rule**, every tier: accuracy / confidence / reliability /
  "unsure" vocabulary in Sightline's own words, and **any percentage in a sentence that names
  Sightline or its output** — read across spans, because every figure is inserted as a span.
  `tests/test_agreement.py` plants the forbidden constructions in every register and proves it
  fires, with correctly worded controls that must pass.
- A test that no figure from the data is typed anywhere in `src/`, `docs/SPEC.md`,
  `docs/RUBRIC-PACKS.md`, `examples/` or the README outside its rendered block. The prose in
  `effort.py` and `costs.yaml` that hand-typed them now points at the data file.
- `workbook.py` says why the workbook carries no agreement statement. The per-row near-boundary
  marker is already in its own column (item 13).

*What the re-run does.* Render `brief()` in item 14's *what this document is* block and near
item 16's rating controls; render 12a's persisted `near_boundary` on the affected criterion in both
(no percentage, star, colour ramp or hedge word), explained once by `near_boundary_legend()`; lint
it; screenshot-QA the review screen at 1400 px and 390 px; keep 14's byte-identical PDF test green.
None of that needs new wording or new data.

**13 · DONE 2026-09-29 (PR #28). The workbook: `sightline.workbook`, every row of the pack, and
every cell text.**

*What shipped.* `build_workbook(projection, pack, base_url=, created=, report=, extractions=)`
returns a table model; `to_xlsx(model)` returns bytes; `export_workbook(gate, course_id, data)`
writes them through the new `ExportGate.save`. Never a path handed to a library: openpyxl's
`Workbook.save(path)` is not a call `tests/test_paths.py` can see. Two sheets. `Criteria`: one row
per rendered criterion in the pack's own order — Category, Code, Criterion, Priority,
Determinacy, Coverage, Proposed rating, Estimated effort, Near a band threshold, Evidence, Action
plan. `Action Plan`: regenerated, one line per located observation, quote or question with its
Canvas link, in `Projection.action_plan_order()`; a row with nothing located gets one line (its own
first sentence), so no criterion is dropped, including the null-priority rows.

*Decisions this session took, each small and each stated so it can be reversed.*
- **Every cell is text.** Text is what round-trips through CSV exactly, and a numeric column is the
  one somebody `=AVERAGE()`s. The effort figure reads "0.1 h, an estimate from the uncalibrated
  placeholder cost table". Cells are pinned to the string type, so course text starting with `=`
  is never a formula.
- **Two visible normalisations.** CR → LF (XML parsing turns `\r\n` into `\n` on read, so a CR
  cannot survive an `.xlsx`), and XML-illegal control characters → U+FFFD. Both happen in the model,
  where the round-trip test sees them; nothing is lost silently inside the zip.
- **Headers, sheet names and categorical values are bank `labels`** (29 entries in `phrases.yaml`,
  contract `bank.LABELS`, linted at load), plus four new `formats` (the effort and near-boundary
  cells, the overflow pointer). No second phrase bank; the register lint is unchanged.
- **Evidence vs Action plan.** Evidence = every rendered sentence except the per-finding lines;
  Action plan = the finding, quote and question lines. A Criteria cell that would pass Excel's
  32,767-character limit keeps whole lines and says how many more are on the Action Plan sheet,
  which carries all of them.
- **Document properties are rewritten after openpyxl saves** (it stamps `modified` with the clock
  and names itself as the application): no creator, no application, `created` = `modified` = a
  timestamp the caller passes (tz-aware, stored UTC). Zip entry times are pinned to 1980-01-01.
  The bar stays cell-by-cell, as the item asked; bytes happen to be stable too but are not tested.

*Checked.* The CSV round-trip runs on the sample course with one Tier A detector's findings
rewritten into hostile text (line breaks, commas, quotes, non-ASCII, emoji, a leading `=`, CRLF,
a vertical tab), and a self-test fails if the fixture ever stops carrying them. Both guards were
fired by mutation: disabling the CR normalisation failed the round-trip, and un-pinning the string
type failed the formula test.

*Not done here.* No sample workbook in `examples/sample-report/` (the 2026-09-25 decision puts it
behind a `scripts/` generator through the gate; item 14's re-spec owns it — item 14 shipped it).
No caller wired `export_workbook` into a screen or CLI; item 14's `python -m sightline.report
export` now does, after the human action that opens the gate. The action-plan column holds located items rather than remediation advice; that
gap against SPEC §08 is item 35.

**35 · FILED 2026-09-29 by item 13's session. NEEDS DISCUSSION. SPEC §08 says the workbook's
action-plan column is "filled with remediation steps"; nothing in the product can write one without
breaking §01.**

*Evidence.* No field anywhere carries remediation wording: `Finding` has `observed` and `evidence`
(values, by design no sentence), `Undetermined.remedy` is about unreadable files, and the phrase
bank has no remediation shapes. The instrument's own `Action Plan` column (`Instructional
Designer!X`) is a free-text field the reviewer writes. §01 allows a machine-authored line to be a
count, a verbatim quote with a location, or a statement that nothing was found — "add alt text to
the image on page X" is none of those.

*What item 13 shipped instead.* The Action plan column and sheet carry the located items — each
observation, quote or question, with where it is and a link. That is what to act on, in the voice
layer's words, and nothing more.

*The decision.* Either (a) SPEC §08 is corrected to say the column holds the located items and the
reviewer writes the plan, or (b) the bank gains a remediation shape per finding code (about 90
codes), each a fixed instruction reviewed like the rest of the voice, and §01 is amended to allow
it. (b) is a content-authoring job and a change to the governing rule; not something a build
session decides.

*Decided 2026-10-29 (operator, interactive): **(a).** SPEC §08 now says the action-plan column
holds the located items and the reviewer writes the plan. Nothing in the code changes; item 13
already built it that way. DONE in the PR that recorded the decision.*

**33 · MEASURED 2026-09-28 (PR #26). Outcome (d): nothing changes. Every way of making fewer calls
lost evidence the current behaviour finds, and on this host the calls were not the cost anyway.**

*Setup.* `scripts/measure_row_extraction.py` (committed; `selftest` and every report check the
comparator in both directions first). Target host, Ollama 0.34.2, **`qwen3-coder:30b` digest
`06c1097efce0`** for every arm, thinking not sent (the model has no `thinking` capability),
`num_ctx` 8192. Synthetic sample course only: 15 passages, 967 words. **Recall** is per row against
a baseline run: a baseline quote is recalled when the arm returned, for the same row, a verified
quote in the same passage whose source span overlaps it. The baseline is `answer_requests` as
shipped, **run twice**, and each arm is scored against both runs. Several rows per call and
passage-major order were run; the two narrowing arms were **simulated from the baseline runs**,
which is exact here because each baseline call sees one row and one passage, so skipping a passage
removes that call and changes no other.

*RSI pack, 12 routed rows × 15 passages.* Missed = baseline quotes not recalled, against run 1
(89 quotes) / run 2 (97 quotes). Extra = the arm's quotes that overlap nothing in run 1.

| Arm | Calls | Wall s | Quotes | Missed | Rows losing | Rows emptied | Extra |
|---|---|---|---|---|---|---|---|
| baseline run 1 | 180 | 220 | 89 | — / 0 | 0 | 0 | — |
| baseline run 2 | 180 | 202 | 97 | 0 / — | 0 | 0 | 0 |
| passage-major (same prompts) | 180 | 213 | 101 | 0 / 0 | 0 | 0 | 11 |
| 2 rows per call | 90 | 260 | 111 | 33 / 33 | 4 | 0 | 60 |
| 4 rows per call | 45 | 201 | 66 | 58 / 66 | 4 | 0 | 44 |
| 6 rows per call | 30 | 170 | 56 | 57 / 65 | 6 | 0 | 34 |
| 12 rows per call | 15 | 123 | 28 | 62 / 70 | 6 | 0 | 8 |
| lexical ≥ 1 shared term (sim.) | 49 | 65 | — | 54 / 54 | 4 | 2 | — |
| lexical ≥ 2 shared terms (sim.) | 11 | 31 | — | 61 / 61 | 7 | 4 | — |
| embedding top 3 of 15 (sim.) | 36 | 61 | — | 46 / 54 | 6 | 2 | — |
| embedding top 5 of 15 (sim.) | 60 | 99 | — | 23 / 23 | 6 | 1 | — |
| embedding top 8 of 15 (sim.) | 96 | 144 | — | 15 / 15 | 5 | 1 | — |
| embedding top 10 of 15 (sim.) | 120 | 168 | — | 10 / 10 | 3 | 0 | — |

A simulated arm's wall-clock is the sum of the kept calls' measured latencies in run 1. Embedding
top 12 of 15 (80 % of calls) still loses 7, all on rows 4 and 15; lexical ≥ 1 loses **every** one
of row 15's 40 quotes and all 7 of row 16's.

*Reference pack, 47 routed rows × 15 passages.* Against run 1 (280 quotes) / run 2 (271).

| Arm | Calls | Wall s | Quotes | Missed | Rows losing | Rows emptied | Extra |
|---|---|---|---|---|---|---|---|
| baseline run 1 | 705 | 720 | 280 | — / 1 | — / 1 | 0 | — |
| baseline run 2 | 705 | 685 | 271 | 11 / — | 3 / — | 0 | 1 |
| passage-major (same prompts) | 705 | 717 | 292 | 11 / 5 | 5 / 4 | 1 | 21 |
| 2 rows per call | 360 | 958 | 348 | 138 / 129 | 15 | 0 | 247 |
| lexical ≥ 1 (sim.) | 207 | 250 | — | 145 / 144 | 17 | 8 | — |
| lexical ≥ 2 (sim.) | 45 | 90 | — | 193 / 184 | 27 | 18 | — |
| embedding top 3 of 15 (sim.) | 141 | 214 | — | 132 / 131 | 23 | 10 | — |
| embedding top 5 of 15 (sim.) | 235 | 336 | — | 58 / 58 | 20 | 5 | — |
| embedding top 8 of 15 (sim.) | 376 | 459 | — | 35 / 37 | 17 | 5 | — |
| embedding top 10 of 15 (sim.) | 470 | 538 | — | 26 / 28 | 13 | 3 | — |

**The noise floor.** On the RSI pack two identical runs recalled each other completely (0 misses
at overlap; 4 and 12 at exact span — they split the same passages differently). On the reference
pack they did not: 11 misses on 3 rows (ASFE 3, ENIN 5, GSOV 6) one way, 1 the other, and
passage-major — the baseline's own prompts in another order — reached 11 misses on 5 rows and
emptied one row. So the floor is **up to about 11 misses on up to 5 rows, and it can empty a row**.
Every call-cutting arm is well above it; the closest, embedding top 10, loses 26–28 on 13 rows and
empties 3.

**Why fewer calls did not mean less time.** A least-squares fit over the RSI baseline calls
(first call excluded; it is a 9.7 s cold load): about **0.2–0.3 s fixed, 0.2–0.6 ms per prompt
token, and 25 ms per generated token**, the last stable across all six runs. An empty answer costs
0.60–0.65 s; the baseline's 5.3 k generated tokens are about 135 s of its ~210. Several rows per
call generates more (8.6 k tokens at two rows per call: quotes repeated under two codes, plus
misattributed ones), which is why it was slower. **Passage-major order** is the one lever that
cannot lose evidence, and it bought nothing measurable on these passages (213 s against 202–220 s).
At the full 900-word budget, on five synthetic passages cut from the sample's text, it saved 11 s of
174 s (prompt evaluation 26.1 s → 24.2 s): the host reuses an identical prefix (control: 1.68 s of
prompt evaluation, then 0.03 s) and already appears to hold several passages' prefixes at once, so
row-major order was mostly cached too. **Not determined:** whether that holds when a course has
more passages than the host keeps cached. A 15-passage run did not finish — one call exceeded the
probe's 300 s timeout and was not investigated. The saving is bounded by prompt evaluation's share
of a call, 15 % in the five-passage run. Deferred, not queued: it would not change this item's
answer, only whether a recall-neutral reordering is worth building.

**What a real course costs is arithmetic, not a measurement.** The routed rows cost 47 × P calls
against the reference pack. An empty answer on a full 900-word passage paid 0.41–1.68 s of fresh
prompt evaluation in the probe's controls, plus the ~0.6 s fixed cost. So a 100-passage course is
roughly 4 700 calls at 1–2.3 s, **about 1.3–3 hours before any quote is generated**. No real course
was read, and the passage count is the unknown that matters most.

**Taken: (d).** Keep the full corpus and one row per call, and keep printing the price. The printed
estimate matched the calls made on all four baseline runs and both passage-major runs (the
instrument refuses to write a run where it does not). The lever is the reviewer's: fewer routed
rows (a pack with bindings routes fewer, item 22) or fewer courses per batch. SPEC §06 carries the
design consequence. **Other models were not measured.** Items 10/11/17 measured `llama3.1:8b`,
which is no longer installed. Its 7.5 s a call against this model's 1.0–1.2 s means the wall-clock
figures above describe this model only.

**30 · DONE 2026-09-28 (PR #24). One parse per body per run, shared through the Survey.**
Measured before it was built, with `scripts/measure_parse_cost.py` (committed; it self-tests in
both directions before it reports). On a synthetic course of 281 bodies of 8.6 KB — the sample's
bodies concatenated and repeated with distinct ids — the detector stage made 3,696 `scan()` calls
(13.2 per body) and spent 6.4 s of its 7.2 s inside them. The parse was nine tenths of the stage,
so the saving was worth the framework change. It now makes 281 calls, one per body, and takes 1.2 s.
Findings over the sample course are byte-identical before and after.

**What later items inherit.** `run_detectors` makes one `Parses` per run and hands it to every
`Survey`. A detector reaches a tree with `survey.parse(body)` or `survey.parse(artifact)`, which
**refuses any artifact that survey did not hand out**, so the shared parses are never a route to
uncounted markup. Each detector keeps its own `Survey` and its own examined count. The cache is
keyed on id *and* markup, and lives exactly as long as the run: there is no module-level cache,
so course text does not outlive the review. A new HTML detector reads `self.pages(survey)` or
`survey.parse(...)`, never `scan(artifact.body_html)` directly; a direct call still works, but it
re-parses. `Element.attrs` is now a read-only mapping, because a shared tree must not be editable by
the detector holding it. `extract/passages.py` still parses for itself (a different stage, not
measured here). `structure.has_heading()` has no caller, and it was left alone.

**12a · DONE 2026-09-25 (PR #20). The effort model: detector-keyed costs, a near-boundary marker,
and the override record.**

**The cost key is the detector id, not the severity.** Item 04 keyed its throwaway table on
severity to avoid a parameter per finding code. Severity describes the learner's experience; cost
describes the work, and the two diverge by an order of magnitude inside one severity (an alt
attribute versus a caption file). The registry is enumerable before a course is read, so an
unpriced detector can be reported on the pack; finding codes are not declared anywhere. Thirty-seven
entries, two round values (0.05 h, 0.1 h), every line marked uncalibrated, in
`src/sightline/rubric/costs.yaml`. `SIGHTLINE_EFFORT_COSTS` overrides entry by entry. **12b may
find a detector is too coarse** — D01 prices "no syllabus" and "syllabus without headings" alike —
and the answer then is a per-code entry, not a per-row policy.

**What later items inherit.**

- **`RowResult.near_boundary`** is persisted in the review file's row dictionary: `below`,
  `above`, `threshold_hours`, `hours`, `distance_hours`, `margin_hours`, `lowest`. Items 13, 14, 16
  render it or ignore it; **item 24 surfaces it**. It is a distance, never a confidence, and
  Sufficiently Present rows carry none. Margins: 0.25 h at the lowest boundary, 0.1 h between bands.
- **`rating_overrides`** is a new table (from `create_all`, no `ADDED_COLUMNS` entry needed) and
  `sightline.rubric.overrides.record_override` is the write path item 16 calls.
  `MachineProposal.from_review(review["projection"], code)` builds the machine side from the
  persisted review file. Append-only: the store has no update or delete for it.
- **The rollup no longer carries `hours`.** Item 17 shipped a course-level total of hours in the
  score stage; it was the aggregate §11 forbids with a clock face on it, and 12a removed it.
  `rows_with_hours` (a count of rows) remains. `tests/test_rubric_effort.py` reads the effort path's
  code for the arithmetic that would bring it back.
- **`Band` refuses a rating outside minor/moderate/major**, so no banding arithmetic can produce
  Sufficiently Present — by construction, not only by the schema.
- **`_rate`'s zero-cost branch is now unreachable** (a zero cost is refused at load) and was left
  in place for item 28, which owns `_rate` next.
- **The Major-is-hard property** holds the shipped table to "no row of the reference pack reaches
  Major on fewer than twenty findings from its costliest detector". 12b's fitted table must pass it
  or argue it down with the corpus in hand.

**17 · DONE 2026-09-17 (PR #18). The batch runner, and the export gate that landed with it.**

Five stages a run performs unattended — acquire, detect, project, extract, score — with the *loop*
and the *work* in separate modules. `sightline.batch.runner` owns ordering, per-course isolation,
resume, the events every progress surface reads and the file a reviewer opens;
`sightline.batch.pipeline` owns the stages. What that buys is a suite: isolation and resume are
proved against a scripted pipeline, and the real pipeline is proved against a course bundle and
item 09's recorded host, so neither test needs Canvas or a GPU.

**Project runs before extract, and SPEC §04's table is corrected rather than quietly contradicted.**
The routing contract decides which rows a model is asked about from each row's coverage, which does
not exist until the detection report has been projected onto the pack. A test fires the dependency:
extracting before projecting has nothing to ask about.

**What later items inherit.**

- **`partial` is a run status.** Some courses reviewed, others failed. It exists because the other
  two readings both lie — `succeeded` over a batch with a failure reads as done at a glance, and
  `failed` discards two finished reviews. `STATUS_LABELS` in `sightline.models` is what a screen
  renders, so "Completed with failures" has one home.
- **A course failing is isolated; the batch's shared dependency failing is not.** An unreachable
  model host, a missing credential, a pack that is not on disk: every remaining course would fail
  identically one timeout at a time, so the batch stops, the run is left `interrupted` — resumable,
  nothing known to be wrong with the courses — and the summary names what never ran. This is the
  same split item 10 made inside one course, applied to a run.
- **Resume is per course and it is never silent.** A finished course is reported as carried over; a
  course that was mid-flight restarts at its first stage with the log recording which stage the
  earlier attempt stopped in; a course that failed stays failed until the run is started afresh.
- **Zero examined fails the stage**, enforced in the loop rather than by each stage remembering to.
  Item 06's invariant at stage scale.
- **The export gate is `sightline.batch.gate`, and it is item 17's, not item 14's.** The roadmap
  expected the PDF report to build it; the batch runner is the thing that could export unattended,
  so it landed here and items 13/14/16 write *through* it. `RunCourse.review_opened_at` is the
  gate, only a human action sets it, and `tests/test_export_gate.py` scans the package's syntax
  tree: no module but `paths.py` and `gate.py` may name `reports`. A completed run leaves that
  directory empty and a test asserts it.
- **The store's one migration mechanism is `ADDED_COLUMNS`**, applied when the store is opened.
  `create_all` never alters a table it did not make, so a column a later item adds is simply absent
  from a data root somebody already has, and the symptom is `no such column` at runtime in front of
  them. Additive columns only — a rename or a backfill is deliberately not expressible there.
- **Nothing here logs a course reference.** A Canvas course URL carries the host, which SPEC §11
  treats as a secret; log calls key on the course id and the ordinal, stored events are scrubbed,
  and a test fails the build if a reference reaches a log line.
- **Document bytes reach the detectors (item 26, PR #21).** The live factory passes
  `data_paths=paths` and the detect stage builds each course's source from the export its own
  document names; the `files=None` this bullet used to describe is gone.

**33 · FILED 2026-09-17 by item 17's session. A routed row costs one call per passage of the
course, and nothing bounds the product.** Measured over the shipped sample course — 43 artifacts,
15 passages — the routed rows cost about **180** model calls against the RSI pack and about **705**
against the reference instrument, plus the ten topic extractors that answer a course once. At a few
seconds a call that is roughly an hour for one course, so the cap of sixteen is a ceiling on a
day-long wait. Item 04 stated the price plainly, so this is not a surprise; it is the point at which
the number has been measured against a real pack and has to be decided about. **Nothing is wrong
today — the output is correct and slow**, and every way of making it faster trades calls for the
risk of not asking about the passage that held the evidence, which is the silent under-detection
§11 exists to prevent. So the item is **NEEDS MEASUREMENT** with four candidates and none
pre-selected (many rows per call, a deterministic pre-filter, embeddings, or nothing), recall
measured against current behaviour as ground truth, and a hard condition on any of them: a row
whose corpus was narrowed must say how much of the course it read. Sorts after every pending item —
it is slow, not wrong, and the project stage now prints the estimate before anything is spent.

**11 · DONE 2026-09-17 (PR #17). Three runs, compared on the spans, and the cost measured twice
rather than once.**

- **What `--runs 3` costs, from two independent three-run passes** over the synthetic sample course
  on `llama3.1:8b`, target host, 2026-09-17: **381 calls in 2 859 s** (19:21Z) and **381 calls in
  2 865 s** (21:56Z), against **127 calls in 953 s** for a single pass. 7.50 s a call in every one
  of them. Concurrency is 1 by design, so nothing amortizes and three runs cost 3.0× — the
  arithmetic is the whole story, which is why the default is one run and the router is asked for.
- **The two passes returned the same evidence, span for span.** 226 quotes over ten extractors,
  the same per-extractor distribution, and an identical 160 998 total tokens. **Neither pass
  flagged anything**: `0 subject(s) flagged for attention over 3 run(s)`, both times. A separate
  single pass 48 minutes after the first returned the same 226 quotes again.
- **That is a measurement of one model on one synthetic course, not a general claim** — and it is
  the honest number to weigh `--runs 3` against. Three times the calls bought no disagreement here.
  Zero variance is exactly what SPEC §01 predicts of an agreeable model on prompts it finds easy,
  which is why agreement is recorded nowhere in the output: the router reports difference, and the
  absence of difference is not evidence of correctness.
- **The figures were re-measured before the merge rather than carried over from the session that
  wrote them.** The first pass belonged to an attempt that ran out of session before it could
  publish; every number above was recomputed from the second run's own JSON.
- **The re-measurement found a defect nothing in the suite could: `--save-disagreements` checked
  its destination only after the run.** The confirming pass spent all 381 calls and 48 minutes and
  then died with an uncaught `PermissionError` about `mkdir`, because it had been pointed at a data
  root that exists inside the container and not on the host. The result survived by luck — the JSON
  had already gone to stdout. Fixed in **PR #19**: `DataPaths.ensure_writable()` proves the root by
  creating and removing a file *before* the first call is made, and the write at the end is now
  handled rather than raised, because a root that was writable an hour ago can be full by now. The
  proof is a real file and not `os.access`, since the configurations worth catching — a read-only
  mount, an unmounted container path — are exactly where the permission bits and the outcome
  disagree.

**10 · DONE 2026-09-17 (PR #15). The extraction layer: ten extractors, one schema, and the
string match that stands between a model and a fabricated quote.**

- **The accepted quote is the SOURCE's text, not the model's string.** Matching happens in
  normalized space — entities, typography, whitespace and case, each a fold of the same characters
  — and what is sliced out and rendered is the document's own bytes at the match. That is what
  makes those folds safe to have at all: a model that straightened a curly apostrophe does not get
  its version shown, and a reviewer can search the page for what they are handed. Nothing
  approximate is rescued, and an **ellipsis is a splice** — two real halves joined by one can
  assert what neither says, so it is discarded like any other non-matching quote.
- **The location is computed, not believed.** The schema requires the model to say where it looked
  and that string is never rendered: three models on the target host answered the same question
  about the same page with `"Course policies (page)"`, `"page"` and `"Week 2 overview"`. The
  artifact comes from the harness — **one artifact per call**, so a page can never be invented —
  the line from the block the verified quote landed in, and the heading from above it.
- **Verification catches invention, not irrelevance, and the README says so.** Measured on
  `llama3.1:8b` over the sample course: E09 verified **16** quotes and discarded **1**, and only
  about four of the sixteen stated a policy about grades or late work — the rest were real
  sentences about something else. A verified quote is a quote that *exists*, not a quote that
  bears on the question, which is exactly why a reviewer is handed the quote and its location
  rather than a rating. That discard also means the fabrication guard has now fired on live output
  and not only on a fixture.
- **Four outcomes are kept apart in the data and in the sentence**: *no evidence found* (sent,
  answered, verified, nothing bears on it), *nothing was examined*, *none carried any text*, and
  *could not be read*. The last is never worded as the first. A schema violation fired on the live
  host without being planted — a model returned an empty `quote` — and was recorded as a failure
  rather than coerced into an absence.
- **Split, never truncate.** A body over the word budget becomes several passages with a call each.
  The block rendering checks itself against the scanner's word count and rebuilds from the whole
  body rather than lose a word it cannot place — a passage nobody sent is a criterion nobody could
  answer, with no error anywhere.
- **The thinking pin goes ON where the model has the capability**, from item 09's measurement: with
  it off, a thinking model's reasoning arrives inside `message.content`, which is what this parses.
  **Ollama's top-level `format` takes the response schema** and constrains generation to it,
  verified end to end against the live host; `OllamaClient.chat` gained `response_format` for it.
  It is top-level and not one of `options` — in `options` the host accepts the request and ignores
  it. The response is validated regardless, because a constraint the host promises is not one this
  code checked.
- **Nothing retries.** A second sample at the same temperature is a second answer to the same
  question. Item 11 is a router over three runs and reports the disagreement; it is not a
  validator (§01).
- **E01 is the worked example and the pattern for the rest.** The model extracts the sentence, the
  verb table takes the task verb from the **verified** quote in code, the distribution is
  arithmetic. A verb the table does not carry is reported as *no table verb*. Tier C extractors
  draft a question and never answer it, asserted by a lint over every shipped string; a second
  guard reads SPEC §05's own table out of `docs/SPEC.md` and checks the registered tiers against
  it, so the inventory and the spec cannot drift apart silently.
- **Both models were run end to end against the live host, and they fail in opposite directions.**
  `gemma4:e4b` on E01 over the sample course: 15 of 15 passages answered, **5 quotes verified, 0
  discarded, 0 failures**, 316 s and 5 603 tokens — 21 s a call over fifteen short pages, and every
  quote genuinely a statement of what a learner must do. `llama3.1:8b` on E09 over ten of the same
  course's artifacts: 16 verified and 1 discarded at **7.5 s a call** — a third of the time for
  three times as many quotes, and only about four of the sixteen on topic. Precision is a property
  of the model, not of the harness; **the harness's job is to make every quote checkable**, and
  item 11's router is where the disagreement between two of them becomes information.
- **The host is not deterministic at `temperature: 0`, measured here.** Two identical E09 runs on
  `llama3.1:8b` over the same course returned 18 verified with 1 schema failure, then 16 verified
  with 1 discard. **Item 11 must expect run-to-run variance from the host itself**, not only
  disagreement between models — and nothing may read a difference between two runs as a difference
  between two prompts.
- **Four of E01's five verified sentences carried no verb the Bloom table knows** — *Read*,
  *Watch*, *Post*, *reply* — and were reported as *no table verb* rather than forced into a level.
  That is the designed behaviour and it is visible in the output, but it is also a measurement
  worth carrying: on this course the table classified one statement in five. Whether the table
  needs activity verbs beside cognitive ones is a question for item 12's calibration, and it is not
  answered by adding *read* to a level it does not belong to.
- **`answer_request()` implements the routing contract** and is the only thing in the layer that
  knows a criterion exists — because the row hands over its own text. It costs one call per passage
  per row, which is the honest price of an instrument Sightline ships no mapping for, and it is why
  the ten topic extractors exist beside it: they answer a course once, it answers a row.
- **Two defects outside the item, both fixed in its PR.** The integrity guard's register lint
  searched for `pass` as a *substring* of a statement that names the test modules it observed, so a
  file called `test_extract_passages.py` read as a verdict; it matches whole words now. And the
  coverage ledger was **calling async test functions**, which builds a coroutine, observes nothing
  and warns — an observation that looks like it happened. Both were found by running the suite
  rather than by reading it.

**07 · DONE 2026-09-17 (PR #11). The Canvas structure cluster D01–D20, and five things it
established that were not known before it ran.**

- **A structure detector's interesting answer is an absence, and an absence needs a location.**
  "This course has no syllabus" cannot be located on an artifact that does not exist. So
  `CourseDocument.course_artifact` was added: resolvable through `by_id`, **not** yielded by
  `artifacts()`. The asymmetry is load-bearing rather than tidy — the integrity guard's empty
  document must hold *zero* artifacts, and a course that contained itself would hold one.
  `Survey.course_location()` builds that location and hands out no artifact, so it counts nothing
  and a course-level detector cannot use it to fake an examined count.
- **D11 needed an endpoint nobody had acquired.** `outcome_group_links` was added to
  `INDEX_ENDPOINTS` (one call answers both which outcomes exist and which group each sits in), with
  the model type, the scope row and the sample-course outcomes to go with it. `SCHEMA_VERSION` was
  **not** bumped: the field is additive with a default, and the cache signature already moves
  because the collection set changed, so a stale document cannot survive the change.
- **SPEC §05 is optimistic about D11 and the gap is Canvas's, not the spec's.** §05 says "outcomes
  defined at course **and module** level". Canvas records no link between an outcome and a module —
  outcomes live in a tree of outcome *groups*, and alignments are to rubrics and assignments. D11
  establishes the course-level half and says in its own capability description that it does not
  infer the other. Closing the remaining half needs the alignment endpoints; it is not filed as an
  item because nothing depends on it yet.
- **Canvas exposes no content behind Collaborations, Chat, Attendance or Conferences.** D06 reports
  those menu entries as *unevidenced* — in those words — rather than as unused. Reporting them as
  unused would be a guess dressed as a count, and these four are default-on in Canvas, so it would
  be a guess made on nearly every course reviewed.
- **A graded discussion's due date is on the assignment behind it, never on the topic.** Reading
  `due_at` off the topic returns `None` for every graded discussion there has ever been, so D10 fed
  by that would report each one as undated. `Discussion.due_at` now normalizes from
  `assignment.due_at`.

**Link checking is off by default and that is a decision, not caution.** D13 is the only detector
that touches the network. `SIGHTLINE_RESOLVE_LINKS` defaults false and `--resolve-links` must be
typed; with it off, D13 reports which policy links are *present* and claims nothing about where
they go. Switched on it works inside a per-run budget, a short timeout, a minimum interval and a
cache that holds failures as well as successes. **Only a 404 or a 410 is reported as gone.** A 403
is a login wall, a 429 is a rate limit and a DNS timeout is a network, and all three are recorded
as *could not be read*. A working campus policy page reported broken because a lookup timed out is
the finding a faculty member remembers.

**29 · FILED 2026-09-17 by item 07's session. `Scan.text` fuses two words at every block seam, and
it is silent.** `sightline.detect.html_scan.scan()` builds `Scan.text` as `"".join(text_parts)`, so
`<h2>Course schedule</h2><p>Week 1</p>` reads back as `Course scheduleWeek 1`. Any word-boundary
regex over it fails at the seam and any word count over it is short by the number of seams.
**Found by it happening**: D04 reported a course with a schedule written into its syllabus as
having no schedule at all — wrong output, no error, and it took a failing fixture to see. Item 07
worked around it with a local `plain_text()` that puts a space where each tag was, so D01–D20 are
correct today. What is *not* fixed is `Scan.text` itself, which D26 and D29 read (and item 08's D35
will), and `Element.text`/`Element.own_text`, which have the same join. Queued at `07a-` because it
is silent wrongness in shipped code. Whoever takes it should expect word counts to move.

**DONE 2026-09-17 — PR #13.** The rule is `html_scan.INLINE_TAGS`, stated once: a separator goes
where the rendered page breaks one run of text from the next and nowhere else. So the block seam
separates and `<em>un</em>likely` stays one word — and the span soup a word processor pastes into
Canvas, `<span>Sch</span><span>edule</span>`, now reads `Schedule`, which a space-at-every-tag rule
would have split. An unknown tag separates on purpose: fusing invents a word that matches nothing,
separating leaves both halves findable.

**No word count moved anywhere the project can currently see, and that is the finding.** 1171 tests
passed before the change, and the 37 shipped detectors produce a byte-identical 64 findings over
`examples/sample-course` after it — because every fixture and every sample body is pretty-printed,
so whitespace already sits at every seam. The defect only appears in markup written the way an
editor writes it. **A sample course that is easier to read than real course HTML cannot catch this
class of bug**, which is worth knowing the next time a detector is proved on it. The numbers were
therefore demonstrated on markup that has the shape, against the pre-change scanner run over the
same fixtures: D26 read `...marked in redDue this week` across two table cells and `\bred\b` failed,
so a page telling a learner to look for a colour reported nothing — it now fires; D29 counted 59
words where a reader counts 60 and fired "more picture than prose" at two images, and now does not.
`WORDS_PER_IMAGE = 30` was **not** re-fitted; it always meant what it says and was being applied to
a short count, and a companion assertion pins 59 on the other side of the boundary.

Item 07's `plain_text()` was not retired. It now imports the same `INLINE_TAGS` instead of putting a
space at every tag, so the two helpers are one rule with two implementations, asserted over one
shared list of cases from both test files. What keeps it is the parse it avoids — which is item 30's
measurement, not this item's to pre-empt. The two places it still reads a tag worse than a parser
does are item 31.

**32 · FILED 2026-09-17 by item 10's session, which hit it. The test suite reads the
developer's `.env`, and the autouse fixture that promises it does not only clears environment
variables.** `Settings.model_config` sets `env_file=".env"`, so `Settings()` reads the repository's
own file whenever the working directory is the repository root — which is where the suite runs.
`tests/conftest.py`'s `_isolated_environment` clears every settings variable and states the
guarantee in as many words: *"Tests never read the developer's `.env` — a suite that picks up a
real Canvas URL is a suite that can leak one into an assertion message."* Clearing the environment
does not cover the file, so any test reaching `get_settings()` reads the real `CANVAS_BASE_URL` (a
secret by this project's own rule), the real token and the real `OLLAMA_BASE_URL`. Item 10's CLI
test for *"no model host is configured"* found the host that way and started calling the live LAN
model host, which is how it was found. **It is silent because it fails only where it matters:** CI
has no `.env` (`.dockerignore` keeps it out of the build context), so the guarantee holds exactly
where nobody needs it and fails exactly where the secret exists. Queued at `09a-`, ahead of the
rest, for that reason. Item 10 pinned its own module with a monkeypatched `get_settings` and the
item removes that workaround.

**DONE 2026-09-17 (PR #16). The sweep found a second hole, and the fix is one line in the
fixture that already promised the guarantee.** `_isolated_environment` now also neutralises
`env_file` on the settings class — `monkeypatch.setattr(Settings, "model_config", {...,
"env_file": None})` — so `Settings()` ignores the file wherever it is constructed, including by
the app factory and by every `python -m` entry point. Nothing in `sightline.config` changed:
reading `.env` is what it is for, and the defect was only ever the harness's claim about what it
isolates. Changing the working directory was rejected for the reason the item gave — the suite
resolves `examples/sample-course` and `docs/` from the repository root.

**The guard was shown failing before it was shown passing**, the item 21 discipline:
`tests/test_env_isolation.py` writes a `.env` carrying a reserved-TLD hostname into a directory it
then chdirs to, and against the unfixed fixture **4 of its 5 original tests failed**. The one that
passed is the one that should: the environment still reaches settings, which a fix that switched
off *both* sources would have broken silently. Proven at the suite level too, by the difference
between the two run paths: on the developer machine (a `.env` at the root) **1437 passed, 1
skipped**; in the container by `./scripts/dev.sh pytest -q` (no `.env` at all) **1436 passed, 2
skipped**. Same 1438 tests, and the single moved result is the one test *defined* to skip without
a `.env`. A file that changes no test result is what the item asked for.

**The sweep's finding: `SIGHTLINE_RUBRIC_PACKS_DIR` was never cleared either.**
`sightline.rubric.shipped` reads it with `os.environ.get` rather than through `Settings`, so the
hand-maintained `SETTING_ENV_VARS` list could not know about it — a developer with it exported
fails **43 tests** in `test_rubric_packs.py` alone, measured by exporting it. Loud rather than
silent, so a much smaller problem than the `.env` leak, but the same defect and the same fixture,
so it was fixed here rather than filed. What closes the *class*: a test now reads the validation
aliases off `Settings` and fails if one is missing from the cleared list, so the next setting
added cannot quietly escape isolation. Nothing else in the sweep: the only two working-directory
reads in the package (`assets.candidate_paths`, `shipped.candidate_paths`) each fall back to the
same file resolved from `__file__`, and `scripts/scan-secrets.sh` cds to the repository root
before it does anything.

**Worth recording, because it is what made this invisible for nine items.**
`test_canvas_exports.py::test_a_fixture_needs_a_token_or_it_skips` has asserted
`os.environ.get("CANVAS_API_TOKEN") is None` since item 02 — a guard aimed at exactly this, which
passed the whole time because it checked the *environment* and the leak was through a *file*. And
a test that checks for a leak must not print it: `assert settings.canvas_base_url is None` puts
the institution's hostname in the pytest output on failure, so every check that touches the real
values reduces to a bool first.

**31 · FILED 2026-09-17 by item 29's session. `plain_text()` reads a tag with a regular
expression, and two shapes of real course HTML defeat it — silently.** Found while checking item
29's claim that the string helper and the scanner now agree, case by case, rather than asserting it:
they agree on every seam, and they disagree in two places that have nothing to do with seams.
`_ANY_TAG` is `</?([a-zA-Z][^\s/>]*)?[^>]*>`, so **a `>` inside a quoted attribute value ends the
tag** — `<p class='a>b'>x</p>` reads as `b'>x` where the scanner reads `x`, putting markup into the
prose that D01–D20 match vocabulary against. And **an unclosed `<script>` leaves its code in the
prose**: `_SCRIPTISH` needs a closing tag to strip a block, so the scanner drops the code as CDATA
and this helper hands it to a detector as words. Both are wrong text with no error. The natural fix
is the one item 30 is already measuring — scan each body once and let the structure detectors read
`Scan.text` — so this is queued at `99c1-`, immediately after it, and should be taken with it rather
than before it. If item 30 lands the shared parse, this item is closed by it and says so; if item 30
measures the parse as too expensive to share, this one narrows the regex instead.
**UPDATE 2026-09-28, item 30's session: the shared parse landed (PR #24), but this item is NOT
closed by it.** Item 30 is a performance change and did not move a single detector off
`plain_text()`, so both regex defects are still live. What changed is the cost: a structure
detector can now read `survey.parse(artifact).text` without adding a parse. After item 30, the
regex is 12% of what is left of the detector stage on the 281-body synthetic course (142 ms of
1.2 s).
**DONE 2026-09-28 (PR #25): the regex helper is retired, not narrowed.** Both defects were
re-measured on `main` at `cded1c0` before anything changed: `<p class='a>b'>x</p>` read `b'>x` and
`<p>a</p><script>var x = 1;` read `a var x = 1;`, the scanner reading `x` and `a`. With item 30's
parse shared, every structure detector (D01, D04, D05, D09, D12, D15–D20) and D45's
`_ask_about_prose` now read `survey.parse(artifact).text`; `plain_text`, `body_text`, `_ANY_TAG`
and `_SCRIPTISH` are deleted, so the seam rule has one implementation and `SEAM_CASES` is asserted
against it. **No finding moved:** `run_detectors` over `examples/sample-course` gave 64 findings, 9
undetermined, 0 crashed, and its `to_dict()` is byte-identical before and after — the sample holds
neither shape. A test per shape fails on `cded1c0` and passes after, each through a detector
(D15 matched `minutes` in the tail of an `alt`; D09 took an unclosed script for a description; D45
quoted a script comment as a sentence). One knock-on: `body_text(None-body)` returned `""` without
parsing, and `survey.parse` would have run `scan("")` for an artifact with no markup, breaking item
30's one-parse-per-body test; `Parses` now hands every markup-less artifact one shared empty scan.
`scripts/measure_parse_cost.py` no longer times `plain_text`; on the 281 × 8.6 KB shape the shared
run is 281 parses, 1113 ms (was 281 parses + 1206 regex calls, 1171 ms; median of 3 each, same
host — a difference inside run-to-run noise, so read it as "no parse added", not as a speed-up).

**28 · FILED 2026-09-17 by item 05's session.** **A pack's `bindings` list carries two different
claims and the rating code can only read one of them.** Authoring the two shipped packs against
SPEC §05 made the ambiguity concrete: `syllabus_presence` is *relevant* to GSOV 7 — a course with
no syllabus is a finding against it — but it is not *sufficient*, because GSOV 7 asks what the
syllabus states. `project._rate` does not distinguish: any row with `DETERMINISTIC` coverage whose
detectors ran and found nothing reads **Sufficiently Present**, which is the one rating that means
clean. So a partial capability bound to a row it does not settle can close that row on a course
nobody examined for it — SPEC §11's silent under-detection, arriving through the pack rather than
through a detector.

**UPDATE 2026-09-17, item 07's session: this is no longer latent.** Item 07 landed the 20
structure detectors and the armed guard fired exactly as item 05 predicted it would. **27 Tier B
rows now have deterministic coverage** — 20 in the reference pack and 7 in the RSI pack — and each
of them reads *Sufficiently Present* once its detectors run clean, on a criterion no detector
settles. The read item 05 asked for was done and it confirmed the problem rather than dissolving
it; the two shapes of fix below are unchanged and neither was taken, because taking one is a design
decision this item owns and item 07 was not the place for it. What item 07 did instead is make the
debt **exact and closed**:
`tests/test_rubric_packs.py::TIER_B_ROWS_A_DETECTOR_NOW_ANSWERS` lists all 27 by pack and code, one
test fails if a *new* row joins the list, and a second test fails if an entry on it ever stops
being true. The guard therefore survived being fired instead of being widened into uselessness.

**What was true when this was filed, and why it was filed rather than fixed then.** Of the 46
capability tags, the 10 this build implements all land on Tier A rows in both packs —
`tests/test_rubric_packs.py::test_every_row_with_deterministic_coverage_today_is_tier_a` asserts
exactly that and is written to **fail the day item 07 or 08 lands**, which is the moment to decide.
Item 05 mitigated it as far as a pack can: the tier of every row was set by asking *if every
capability bound here ran clean, would this criterion be answered?*, so the 35 reference rows where
the answer is no are Tier B and gather located evidence as well. That is a mitigation, not a fix —
a Tier B row can still read Sufficiently Present.

Two shapes of answer, both cheap, neither chosen here: a second list (`supporting:` beside
`bindings:`) whose findings reach the row but cannot rate it, or a rule in `_rate` that only Tier A
reaches `SUFFICIENTLY_PRESENT` and Tier B proposes a band with its evidence and otherwise stays at
`No Response`. The second matches SPEC §02's own wording — *"A: rating pre-selected"* against
*"B: rating proposed, worded as evidence"* — which the code currently treats as identical. Filed
sorting **after** every pending item: it is not wrong output today, but it becomes wrong output
somewhere inside item 07.

**Item 05 — the two packs, and what is now true about them.**

- **Adding a rubric really does cost a mapping file.** Two structurally unalike instruments — ten
  sheets against one, a category column against section headings in the index column, a composite
  code and a priority flag against neither — produced two packs with **no new reader, no branch on
  the instrument and no `if` on a filename**. What was added is a format (`rubric/mapping.py`) that
  both use identically. Honest caveat: item 04 wrote the importer with both files already in its
  tests, so the reader was proven there; what item 05 proves is that *binding, tiering and shipping*
  them needed no per-instrument code either.
- **`rubrics/maps/` is the authored input, `rubrics/packs/` is the generated output.** Both are
  committed; `./scripts/build-packs.sh` regenerates and is **byte-identical** because the import
  date lives in the mapping file. `git diff rubrics/packs` after a run is the check.
- **A mapping naming a row the import did not produce raises.** That is §11's rubric drift caught
  at the only moment it is cheap. A row the mapping says nothing about is *reported*, not fatal.
- **The join key is column F and it is declared, not guessed.** Category-plus-index is the
  plausible wrong answer: that column mixes `float` and `int` inside one sheet and differently
  between sheets, so a join between two sheets of the same workbook matches **7 rows of 69** where
  column F matches **69 of 69**. Both numbers are reproduced from the file in the suite. The pack's
  row *codes* are still `COAL 1` — display and join are different jobs.
- **Coverage today: 10 / 39 / 18 / 1 on the reference pack and 5 / 9 / 4 / 0 on the RSI one**
  (deterministic, awaiting a detector, evidence-only, not determinable). The middle number is what
  items 07 and 08 move. The three are never summed, in the pack, the report or the tests.
- **SPEC §02's tier coverage table does not reconcile with §05.** §02 says 29 A / 21 B / 14 C /
  2 D and 2 unmapped. §05's per-detector inventory yields 41 / 16 / 9 / 1 read one way and
  34 / 23 / 9 / 1 read another, and neither is §02's. The packs ship at **23 / 35 / 9 / 1**, by the
  rule written at the top of `rubrics/maps/uccs-oscqr-3-1-3.yaml`; it is the conservative direction,
  since demoting a row adds evidence and never manufactures a clean reading. §02 has been annotated
  rather than rewritten — reconciling it is a judgement call for a human. §05 also maps neither a
  detector nor an extractor to **GSOV 3**, the one row of the 68 with neither.
- **No crosswalk exists in either direction and tests assert it.** The RSI pack contains no 3.1.3
  criterion identifier and neither mapping file names the other instrument. RSI criterion 8 and
  ACD 5 both bind `link_text` because both rows are about link text.
- **The mapping file refuses a key written twice.** YAML keeps the last of a duplicated pair and
  says nothing, so a second `ACD 5:` in a 68-row hand-edited file would drop the first block — its
  tier, its bindings, its note — and the pack would import, validate and ship with a row nobody
  meant to change, with correct counts and no signal anywhere downstream.
- **SPEC §07's bands are now read off both workbooks by a test** rather than asserted in three
  docstrings: the reference sheet's `T4:V4` and the RSI sheet's `D7:F7` both print `1/2 hour or
  less`, `1/2-2 hours`, `2+ hours`. The rating *names* differ — RSI prints them plural and prints
  `Not applicable` — and that difference is asserted too, so it reads as a known fact about the
  instrument rather than a bug in the pack.

**27 · FILED 2026-09-17 by item 21's session.** `run_detectors` catches `NothingExamined` and
nothing else, so a detector that raises anything unexpected — a `ValueError` out of a parser handed
markup it did not anticipate — **aborts the entire review**. Measured, not theorised: a probe
detector raising `ValueError` over a one-page course took the other ten down with it and
`run_detectors` produced no report at all. The module's own docstring says a detector that could
not run must never become "a detector quietly missing from the list"; an unexpected exception makes
*every* detector missing from the list. The vocabulary to report it already exists —
`ResultState.NOT_EXAMINED` with a `not_examined_because`, which `DetectorResult.clean` already
treats as not-a-pass and which the CLI already exits 1 over — so the fix keeps the failure loud
while the rest of the review survives. Filed sorting **after** every pending item: it is a crash
rather than silent wrongness, and nothing queued is blocked on it, though item 17's batch runner
would lose a whole course to one odd page.

**28 · DONE 2026-09-28 (PR #23). Only a Tier A row, with every binding examined, reads clean.**

- **The rule-in-`_rate` shape, not `supporting:`.** SPEC §02 reads "A: rating pre-selected" against
  "B: rating proposed", and the mapping file already tiers every row by the question a `supporting:`
  list would ask, so a second list would restate the tier per binding. A Tier B row whose detectors
  found nothing stays at **No Response** with a note naming what was examined; one whose detectors
  found something is proposed a band as before, noted as covering only what they can see.
- **The Tier A half is the same defect and was fixed with it.** A Tier A row's bindings settle it
  *together*: ACD 1 binds `external_tool_inventory` and `tool_accessibility_statement`, the second
  has no detector, and ACD 1 read clean off the inventory alone (OREP 5 and ACD 4 likewise). A
  binding with no detector, unknown to the build, or absent from the run now keeps a clean Tier A
  row at No Response and is named on it.
- **Measured on `examples/sample-course` (real registry, both packs):** rows reading clean went
  **5 → 1** on the reference pack (GSOV 7, 8, 10 and ENIN 3 reopened; GSOV 2, Tier A, remains) and
  **1 → 0** on RSI (row 13). No band moved. None of the five was a row its detector settles. On a
  synthetic all-clean run: reference 40 → 17, RSI 13 → 6.
- **`TIER_B_ROWS_A_DETECTOR_NOW_ANSWERS` (27) became `ROWS_READING_CLEAN_BELOW_TIER_A`, empty.**
  Its two guards now project a clean run and police the *rating*, which is the failure, rather
  than the coverage, which was only its precondition. Both fail on the pre-fix `_rate` listing
  exactly the 27.
- `_rate`'s zero-cost branch (left for this item by 12a) is still unreachable and was left alone.

**27 · DONE 2026-09-28 (PR #22). One detector's crash no longer takes the whole review with it.**

- **Measured before and after.** A probe detector that raises `ValueError` ran beside all 37 shipped
  detectors over a one-page synthetic course. On main, `run_detectors` raised and produced 0 of 38
  results. After the fix it produces 38 of 38, and the other 37 results are identical to a run
  without the probe.
- **The runner contains it; `Detector.run` still raises.** A crash becomes `NOT_EXAMINED`, never
  clean, with `DetectorResult.crashed` naming the exception type. `BaseException` (Ctrl-C) is not
  contained. Detector tests and the integrity guard call `run` directly and still see the traceback.
- **The report carries the type and the code location, never the message.** The message can quote
  course content, so it goes to the log together with the traceback, both scrubbed at the call
  site. The detect CLI now logs to stderr, so `--json` stays parseable, and it still exits 1.
- **The summary names a crash apart from an empty collection**: `N crashed and could not run (…)`
  comes before `M could not run (…)`.

**26 · DONE 2026-09-28 (PR #21). Document bytes reach the detectors from the export an acquired
course names.**

- **The document names its export.** `CourseDocument.export_files` (provenance key
  `content_export_files`) is the unpacked export's `files/` directory, relative to the data root,
  recorded for all three export origins. `sightline.detect.sources.export_file_source(document,
  paths)` builds the source from the document alone, so a cached document reaches the same bytes
  as a cold one.
- **`local_path` is export-relative, and the docstring now says so.** The code was right; the
  model docstring ("relative to the data root") was wrong and is corrected. A test asserts both
  directions.
- **A cache hit whose export is gone is a miss.** A document with file paths whose recorded
  directory is no longer a complete extraction — swept by hand, or cached before item 26 — is
  acquired again as on a first run (the fresh path therefore asks Canvas for a new export). A
  course with no file paths is served from the cache as before.
- **Reads go through `DataPaths.resolve`.** `ExportFileSource(paths, *root)` lost its own
  containment check; `python -m sightline.detect --export DIR` roots the gate at the named
  directory.
- **Measured:** on a synthetic course acquired from an export, byte-related Undetermined (D02 +
  D28 + D30) went 6 → 1 (the one left is a file the export does not carry); D30 went from 0
  findings to located `pdf_without_a_tag_tree` / `document_without_heading_styles` findings.
  `examples/sample-course` is unchanged (D30 5, D28 2, D02 1) because a bundle records no export.

**34 · FILED 2026-09-28 by item 26's session. Acquisition drops every outcome when it records an
export note.** `acquire/service.py::_with_examination` rebuilds the `CourseDocument` from a
hand-written field list that omits `outcomes`, and it runs whenever an export note exists — which is
every Canvas acquisition with `include_export` on (fresh: OK or REFUSED; existing: OK, ABSENT,
SKIPPED or REFUSED). Probed through the real acquisition with one outcome group link: 1 of 1
outcome with `include_export=False` (no note, the positive control), **0** with the note present,
both OK and ABSENT. D11 then sees an `outcomes` examination of `ok, examined=1` and zero outcomes,
and reports itself as *could not run* (`NothingExamined`) on every course that records outcomes. Not
silent — it surfaces as a detector fault — so filed sorting after every pending item. The fix is
small (`dataclasses.replace(document, examinations=...)` or an equivalent that cannot forget a
field) plus a test that fails when a `CourseDocument` field is added and not carried.

**DONE 2026-09-29, PR #33.** `_with_examination` is now `dataclasses.replace(document,
examinations=...)`. Tests in `tests/test_export_bytes.py`, through the real acquisition with one
outcome group link: 1 outcome without a note (control), 1 with an OK note, 1 with an ABSENT note —
the latter two failed on main (0). A fourth test builds a `CourseDocument` with a sentinel in every
field and asserts each comes back by identity, so a field added later and not carried fails it.
D11 and the cache signature are unchanged. Suite 1840 → 1844 passed, 2 skipped.

**26 · FILED 2026-09-17 by item 06's session.** `ExportFileSource` exists and the detectors that
read document bytes take one, but **nothing can build one**: `CourseAcquisition.acquire` returns
`AcquisitionResult(document, signature, from_cache, entry)` and the `UnpackedExport` is a local
inside the method, so the unpacked export's directory is unreachable from outside. Two consequences
and the second is the quiet one. D30 and D28's document half can never fire on a real course — they
report "the bytes were not acquired" for every attachment even when an export was downloaded
successfully. And `CourseFile.local_path`'s docstring says it is *relative to the data root*, while
`acquire/normalize.py` sets it to the export-relative href (`web_resources/…`); the two disagree
and whoever wires this first will resolve against the wrong root. Filed sorting **after** every
pending item rather than jumping ahead: nothing calls stage 3 in a pipeline yet, so nothing is
producing wrong output today, and item 21 is sequenced immediately after item 06 on purpose.

**Item 06 — what later items inherit.**

- **`sightline.detect` is the detector contract.** A detector declares `id`, a plain-language
  `title`, a `tier` and the acquisition `collections` it reads, and implements one method:
  `examine(survey)`. `Detector.run` is **final** — a subclass that overrides it raises `TypeError`
  at class-definition time, because the examined count is taken there. Defining a subclass
  registers it; `registry()` is the list and there is no second list to forget.
- **A detector never touches the document.** Everything it can reach comes from the `Survey` it is
  handed, and the survey counts every artifact it gives out. That is what makes the under-detection
  invariant structural rather than a rule each new detector has to remember.
- **Zero examined resolves three ways and none of them is a pass.** A collection acquisition could
  not read is reported with its remedy; every declared collection recorded `empty` is a course that
  genuinely has none; a collection recorded `ok` paired with a detector that opened none of it
  explains nothing and raises `NothingExamined`. `DetectorResult.clean` is true only when a
  detector ran, found nothing, and had nothing left it could not read. **Item 21 fires this
  deliberately** — `registry_snapshot()` exists so a test can define a sabotaged detector without
  leaving it in the registry, and `tests/test_detector_integrity.py` does exactly that.
- **`Undetermined` is a first-class record beside the findings.** A PDF whose bytes were never
  downloaded is not an accessible PDF and is not an inaccessible one. Reporting it as either is a
  fabrication and reporting it as silence is the failure in SPEC §11.
- **Detectors do not name criteria, per the item 04 decision.** The item 06 prompt listed a
  criterion mapping as a finding field; the later decision recorded in this file's corrections log
  supersedes it, and SPEC §04 agrees — rubric packs project findings onto rows. `Finding` carries
  `detector`, `code`, `severity`, `tier`, `location`, `observed`, `evidence`, `examined` and a
  free-form `context`, and `tests/test_detect_base.py` fails the build if a detector's title ever
  names a category code. **Item 04 backfilled `capability_tag`** (PR #9), which was deliberately left
  to it rather than invented here.
- **`evidence` is verbatim and `observed` is not.** `html_scan.verbatim()` truncates only;
  `excerpt()` collapses whitespace and is for measured values. A quote that was silently tidied up
  cannot be found by searching the page, and the whole design rests on a finding being falsifiable
  in seconds.
- **PDF, DOCX and PPTX are read with the standard library** — `zipfile` plus `defusedxml`, and a
  structural probe over a PDF's decompressed streams. No new dependency. The reason that decided it
  is licensing: this repository is MIT and the PDF library these tools reach for first is AGPL.
  The probe answers two questions (is there a tag tree, is there a text layer) and reports
  *unreadable* for an encrypted file or a filter it does not implement, never *untagged*.
- **D26 and D29 are tier B and are computed by a parser.** The tier governs how a finding is worded
  and whether a rating may be pre-selected, not who computed it; a parser that quotes cannot invent
  the quote, which is a stricter form of the same contract. Item 10 may add model corroboration
  without changing the tier.
- **`examples/sample-course/defects.json` is now a live contract**, not only a marker check.
  `tests/test_detect_sample_course.py` asserts every `defect` row fires, every `clean` row stays
  quiet, and every `not_covered` row comes back with an `Undetermined` record rather than clean.
- **`python -m sightline.detect --bundle examples/sample-course` exits 1** when any detector could
  not run. A gap in the review is not a clean course, and a script reading the exit code has to be
  told so.

**Item 04 — what later items inherit. Every item that adds a detector or renders a row is subject
to this.**

- **A detector declares a `capability_tag` and a `capability_description`, and never a criterion.**
  The tag comes from the closed vocabulary in `src/sightline/capabilities.yaml`. An unknown tag
  raises `UnknownCapabilityTag` at class-definition time, and the integrity guard's fourth check
  fails the build by name for a missing tag or a missing description. **Items 07 and 08 must
  declare one per detector**; the vocabulary already carries a concept for every entry in SPEC §05's
  `D` inventory, so neither has to invent one.
- **Validation is asymmetric and that is the design.** A *detector* with an unknown tag fails hard;
  a *pack* with one is a reported `BindingWarning` and that row degrades to
  `NO_DETERMINISTIC_COVERAGE`. Packs are third-party and an uploaded rubric must never be able to
  hard-fail Sightline. Do not make the pack side strict.
- **THE THREE STATES LIVE IN `sightline.rubric.states` AND ARE DEFINED ONCE.** `DETERMINISTIC`,
  `NOT_YET_IMPLEMENTED`, `NO_DETERMINISTIC_COVERAGE`, plus `Rating.SUFFICIENTLY_PRESENT` — **the
  only value meaning clean**. `coverage_of()` is the single place the decision is made. Every output
  surface items 13, 14, 15, 16 and 24 build is a fresh chance to collapse two of them at the last
  moment before a human reads the result; `RowResult.clean` is true only for
  `SUFFICIENTLY_PRESENT`, and the row dictionary carries `coverage` alongside `rating` so no
  renderer has to re-derive it.
- **A pack with zero bindings loads, runs and produces a usable review.** Its rows route to the
  extraction layer. This is the ordinary steady state for a third-party instrument and **no surface
  may word it as degraded, incomplete, unsupported or missing.** `tests/test_rubric_coverage.py`
  asserts that vocabulary is absent from the coverage report; later items should keep doing the
  same for theirs.
- **Projection is many-to-many in both directions, and effort SUMS then bands.** One global rule
  for every row — not worst-of, not a per-row policy, so item 12b calibrates one model. Band
  thresholds are pack data (`RatingScale.bands`, from the ranges printed on the instrument);
  per-defect costs are global config and are currently a labelled placeholder in
  `sightline.rubric.effort` with `calibrated=False`. **Item 12a replaced `EffortModel.cost_of` and
  left the bands and the roll-up as they were** (PR #20).
- **Tiers override the arithmetic, checked before the bands.** A Tier C row stays at `No Response`
  however many findings its bindings produced — the findings ride along as context. A Tier D row
  defaults to `Not Applicable` with a note and is **never routed to extraction**.
- **`sightline.rubric.routing` is the contract item 10 implements against.** `routes_to_extraction`
  is the whole rule; `ExtractionRequest` has no field for a rating, a band or a score, and
  `EXPECTATIONS` says so in the words that reach a prompt. Item 10 implements extraction; it does
  not re-decide which rows get one.
- **Every lookup keys on the row code.** `RubricPack.criterion(code)` is the only accessor and
  there is no positional one. The reference instrument's assessment block runs 1, 2, 3, 4, 5, **7**.
- **`priority` is nullable.** `Projection.priority_rank` sorts null after every labelled priority.
  Nothing fills it in.
- **`sections[].optional` is the field that clears item 08's stop.** A section declaring it may set
  `enabled: false`; one that does not, cannot, and the loader refuses the combination. Switched-off
  rows are *reported* as omitted rather than vanishing.
- **`pack_coverage()` is a checkable artifact about the pack, computed with no course.** Four
  exhaustive buckets with an arithmetic self-check (`ok`). Item 22 shows the delta on it when a
  human accepts a proposed binding.
- **Packs are validated against `src/sightline/rubric/pack.schema.json`** and a failure names the
  offending path. The format is documented in `docs/RUBRIC-PACKS.md`; **item 05 authors the two
  real packs and should not need to touch the schema.**
- **The importer runs against both committed workbooks and the counts agree with SPEC §03.** 68
  rows on the reference instrument (COAL 7, GSOV 12, OREP 11, ACD 11, ENIN 12, ASFE 6, MOB 9) and
  18 on the RSI one, read from the files and asserted in `tests/test_rubric_importer.py` — so there
  is no disagreement to report this time. Verified alongside: `ASFE` keys 1, 2, 3, 4, 5, 7; the
  nine mobile rows carry a null priority; the index column mixes float and int inside one sheet; the
  RSI file raises `TypeError` in openpyxl's default mode and loads read-only; the RSI CSV export has
  already lost its curly quotes to U+FFFD and the reference one has not.
- **The `dev` image stage now copies `rubrics/`.** It did not, so the importer's tests could not see
  the instruments they are written against. Added in PR #9 with the reason in the Dockerfile.
- **There is no `--out` on `python -m sightline.rubric import`, and there must not be.** Item 01's
  structural guard — `sightline.paths` is the only module allowed to create a writable path — caught
  an earlier draft of that flag. Shell redirection does the job. Later CLI items should expect the
  same refusal.

**Item 21 — what later items inherit. Every item that adds a detector is subject to this.**

- **A detector with no fixture test fails the build, by name.** `tests/test_detector_integrity.py`
  is the guard and CI runs it as a step of its own. Adding a detector without a test is not a
  warning and not a review comment; it is a red build naming the id.
- **Coverage is observed, never read off the source.** `tests/detector_ledger.py` calls the suite's
  detector tests with `Detector.run` instrumented and records the ids that came through it. A
  detector a test *imports* and never runs does not count.
- **A registry sweep is credited to nobody, and this rule is the item's finding.** The first version
  of the guard counted every observed run. A drill — a detector added to the shipping registry with
  no test, on purpose — came back **covered**, because `test_detect_base.py` iterates the registry
  and runs everything in it, so every detector added after it was born with a test nobody wrote.
  The guard passed on precisely the thing it exists to catch and only the drill said so. A test that
  ran *every* registered detector is now credited to none of them. **Do not add a second
  registry-sweeping test that asserts per-detector behaviour** — write it against named detectors,
  or it silently stops counting.
- **The harness calls fixture-free test functions.** A test that asks for a pytest fixture cannot be
  called outside pytest and is skipped by the ledger, so a detector whose only test takes a fixture
  reads as **uncovered** and fails the build. Give every detector at least one test that takes no
  fixture. The direction is deliberate: the measurement fails loudly rather than assuming.
- **The invariant is checked across the whole registry, not spot-checked.**
  `sightline.detect.integrity.invariant()` runs every registered detector against an empty course
  and distinguishes three outcomes: refused (the only pass), *returned a result* (a fabricated
  count), and crashed. Both failing outcomes were demonstrated by sabotaging the real
  `Survey.examined` in `src/`, not only in a fixture.
- **The guard reports counts, like everything else here.** `./scripts/dev.sh pytest
  tests/test_detector_integrity.py -q -s` prints how many detectors are registered, how many are
  covered and by how many tests. `-s` is load-bearing: a guard whose whole output is a pass count is
  the opaque green this item was written after.

**Item 03 — what later items inherit.**

- **`sightline.model` is the contract.** `CourseDocument` holds pages, files, assignments, quizzes,
  discussions, announcements, modules, module items, embeds and the syllabus. Detectors read that
  and never a Canvas payload. `SCHEMA_VERSION` is part of the cache key, so bumping it invalidates
  every cached document rather than deserializing an old one into a new class.
- **A deep link is a path, not a URL.** `artifact.canvas_path` is `/courses/4410/pages/x`;
  `document.deep_link(artifact)` joins it to the base URL. That is what keeps the institution
  hostname out of a cached document and out of `examples/sample-course/`. Item-level, never an
  editor. `link_exact=False` marks the weaker search link a file known only from an export gets.
- **Every collection carries an `Examination`.** `ok` / `empty` / `refused` / `absent` / `skipped`,
  with the endpoint, what came back and a remedy. A detector reporting "nothing found" over a
  collection that was never readable is the silent under-detection item 21 exists to catch, and
  this record is what makes that checkable rather than a matter of care.
- **`sightline.paths` gained the write primitives**, and they are called `save_bytes` / `save_text`
  / `staged_write` rather than `write_bytes` / `write_text`. The structural guard matches on the
  called name, so a method here spelled like `pathlib`'s would have blunted it at every call site.
  It caught exactly that during item 03; the rename is the fix and the guard stays unweakened.
- **`examples/sample-course/` is the fixture for everything downstream.** Load it with
  `sightline.acquire.load_bundle`, or run `python -m sightline.acquire --bundle
  examples/sample-course`. `defects.json` names, per detector, what is planted and where — and
  `tests/test_sample_course.py` fails the build when a body drifts away from a marker the registry
  claims is in it. Adding a detector to SPEC §05 without adding a case to the sample also fails.
- **Two recorded fixtures, and the second is the important one.** `course-acquisition.json` is a
  whole course; `course-partial.json` is the same course read by a token that may not see all of
  it. Reporting a refused collection as an empty one is the bug those exist to catch.
- **A Canvas quirk worth not rediscovering:** requesting modules with `include[]=items` returns a
  *capped* item list and gives no signal that it capped it. `CourseReader` compares against
  `items_count` and re-reads the module's own endpoint. Trusting the include silently loses the
  eleventh item of every long module, which is the module worth reviewing.
- **A Python quirk worth not rediscovering:** `html.parser.HTMLParser` treats `iframe` as a CDATA
  element, so an *unclosed* `<iframe>` swallows the rest of the page and every later embed on it
  disappears with no error. `_EmbedParser` overrides `CDATA_CONTENT_ELEMENTS` to `script` and
  `style` only.

**Item 02 — what later items inherit.**

- `sightline.canvas` is the connector: `client.py` (the API client and the connection test),
  `refs.py` (URL / bare id / CSV resolution), `errors.py` (every failure carries a `remedy`),
  `scopes.py` (the declared least-privilege scope set), `sanitize.py` (the fixture scrubber).
- **The scope list is a single source.** `REQUIRED_SCOPES` is what the README table is checked
  against by `tests/test_canvas_scopes.py`. Item 03 adds the acquisition endpoints to that tuple
  and to the README table together, or the build fails — which is the point.
- **Credentials are entered in the UI and encrypted at rest.** Ciphertext in the run store's
  `app_secrets` table, key in `<data root>/secrets/credentials.key` (0600) or in
  `SIGHTLINE_SECRET_KEY`. `sightline.paths.read_or_create_key` is the only writer, because
  `tests/test_paths.py` still forbids every other module from creating a file.
- **Fixtures, not a live instance.** `tests/fixtures/canvas/*.json` replay through
  `tests/canvas_recordings.py`, which refuses an unrecorded request rather than answering it.
  `tests/test_canvas_fixtures.py` is the mechanical proof the fixtures are synthetic.
- **The one deliberate exception to "no `Bearer` in a fixture"** is the literal
  `Bearer realm="canvas-lms"` in `invalid-token.json`. It is the `WWW-Authenticate` challenge
  Canvas sends with a rejected token, it is what the client keys off to tell a bad token from a
  missing permission, and it carries no credential. The check is narrowed to "Bearer followed by
  something credential-shaped" rather than dropped.

## Corrections log

**2026-12-24 — item 109 built (PR #132); 113, 114 and 115 filed.** SPEC §05 and §07 amended: a check can state a fact beside
being satisfied, which is neither an observation nor a question and is never priced.

**2026-12-24 — item 107 built (PR #131); 111 and 112 filed.** SPEC §06 said a prompt set's reference is two runs; it is three, and
the third is reported as a control. The entry's (a) took a third run to give the rule's failure rate; on a quiet host it cannot,
because the host repeats itself, and the report says so. (b) stays closed until the gold set (88).

**2026-12-24 — item 85 measured and closed (PR #130); 110 filed.** By the entry's outcome rule: seeded runs do not agree where
unseeded ones differ. The entry's *thinking on is not repeatable* is the host's prompt-cache state, not sampling. Items 82 and 84
read that state as the number of prompt tokens reused; the number is not all of it, and entry 107 says so now.

**2026-12-24 — item 84 measured and closed (PR #129).** By the entry's outcome rule: the order saves about 1 % of a pass
and the large course's pass was not faster. The newline pass was dropped for the large course and put back once a plain
repeat there was seen to come back identical, after that course's loss was known and before the newline pass was read; the README says
so. Entries 85 and 107 gain a sentence each on it.

**2026-12-23 — item 106 built (PR #127).** SPEC §05, §06 and §07 amended: a check can ask the reviewer a question, which
is neither an observation nor priced, and which keeps its row from reading clean.

**2026-12-24 — item 82 measured and closed (PR #128).** By the entry's outcome rule: no `k` loses as little as two
one-passage runs differ by. The reference runs first agreed exactly, which the host's prompt cache explains, so the rule
was moved to runs that can differ, before those runs were read and after the packs' first run was; the README says so.
Entries 84, 85 and 107 gain a sentence each on it.

**2026-12-23 — item 104 built (PR #126); 108 and 109 filed.** SPEC §05 said D11 stays bound to GSOV 9; no row binds it
now. SPEC §07's item 94 note keeps its *bound only* wording for the rows it was written for, and an *As built (item
104)* note after it gives the wider rule.

**2026-12-23 — item 103 measured and closed (PR #125); 107 filed.** The entry's condition decides it: rows lose more
than the reference runs disagree. The control (a third per-row run under the same rule) was added after the two
reference runs were seen to differ, and is said to be so in the README. Items 82 and 84 are untouched.

**2026-12-21 — item 105 built (PR #123).** Item 105's diagnosis read the `number` refusals recorded as `4,` as the
figure pattern keeping a trailing comma; the comparison already dropped it, and those refusals were the number in a
name (*CLO 4*), fixed by the name rule. The `86` refusal's cause, open in the entry, was the RSI code `1` masked inside
`186`. SPEC §08's item 97 note gains an *As built (item 105)* note.

**2026-12-21 — `v0.3.0` (PR for this bump); release and deploy authorized by the operator (interactive).** A minor
version: since v0.2.0 the objectives detector (94), row passes reading PDF and Word files (95), the course colour (96),
checked evidence summaries and a summarize stage (97), revision suggestions (98), the short faculty course report beside
the evidence report (99), and fewer model calls through row scopes, stops and templated pages (100, 101, 102). The
operator cancelled the 11-course RSI batch running on v0.2.0 (run `775eeb38`, one course reviewed) to rerun it on this
release, so no batch was running at the deploy.

**2026-12-18 — item 99 built (PR #119).** SPEC §08's *Two artifacts* note said the section is rewritten when 99 is
built; it is, and the 97 and 98 *As built* notes' "until 99 builds the course report" sentences now say what each PDF
prints. The README's *The PDF course report* is *The two PDF reports*, and its cross-references follow. The export
file `report.pdf` is now `evidence-report.pdf`, beside the new `course-report.pdf`.

**2026-12-18 — item 98 built (PR #118).** SPEC §01's *Decided* note said the section is rewritten when 97 and 98
are built; as with 97, each carries an *As built* note instead, and the note now points to them. The README's review
screen list gains the suggestions.

**2026-12-18 — item 102 built (PR #115).** The entry's "a quote that does not verify verbatim in a place is not
located there" is read both ways (a quote verifying only at the later place also sends it to be asked), recorded in
SPEC §06. The run page's step line, which said *holding the same text as another*, now says *reading the same as
another*, because it counts both kinds of sharing.

**2026-12-17 — item 95 built (PR #112).** The operator waived the review of the drafted keyword terms and approved
them in advance. The pilot measurement switched RSI 2, 13, 15 and 18 (and COAL 5, ENIN 3, ENIN 7, ASFE 4) to
`filter: false` by the entry's own rule. README's sample-course cost table (12/180 and 47/705) was stale since item 63
moved RSI 5 to Tier A and is corrected to 11/165 and 46/690.

**2026-12-17 — item 94 built (PR #111).** The detector item 94 names D46 is D48: SPEC §05 already reserved D46 and
D47. SPEC §07's *Decided* note for item 94 is now *As built*; item 96's note stands.

**2026-12-17 — 96's stoplight and Not Applicable rule; AGENTS.md exception (operator, interactive).** The
colour is shown as a stoplight; Not Applicable is excluded from it only where the reviewer recorded it, with a
warning wherever it appears. AGENTS.md's "no grades" rule gains its one exception, this colour. 94's model-only
reading and 99's four-page budget confirmed.

**2026-12-17 — items 100–103 filed (operator, interactive); 95 narrowed.** About 1,529 model calls per course
was judged excessive. Scoping rows to where their evidence lives (100), stopping presence rows at five places (101)
and asking templated pages once (102) are READY. Asking every row in one call is measured first (103). Counting
interaction and rubric facts from Canvas settings instead of text was offered and not chosen. 95's keyword filter
now chooses files only.

**2026-12-17 — items 94–99 filed and decided (operator, interactive), from the first reviewed RSI course.** The
operator judged the reports and the review screen far too long (that course's PDF: 56 pages, about 22,400 words) and
found that RSI 1 read as "no objectives" when the course states them throughout. Three standing rules are overridden
by the operator, each for one named output only: SPEC §01's "the model writes no prose" (97's evidence summary and
98's approved suggestions), §01 and item 35's "the reviewer writes the plan" (98: the model drafts, the reviewer
approves), and §07 and §11's "no course-level figure" (96's colour, from the reviewer's ratings only). Item 28's
"only Tier A reads Sufficiently Present" is overridden for RSI 1, COAL 1 and COAL 2 when D46 locates stated
objectives (94). The four determinacy tiers stand, and no rating or colour is drawn from a model's proposal. SPEC
carries a *Decided 2026-12-17* note at each overridden rule until the build items amend the text.

**2026-12-17 — `v0.2.0` (PR for this bump); 86, 87 and 91 approved and merged (operator, interactive).** The operator
approved the drafted text of 91 (PR #106), the RSI checklists of 86 (PR #107) and the guidance drafts, measurement
and switches of 87 (PR #108) as written. #107 and #108 overlapped; the merge keeps both, with the checklist's
questions before the guidance in the row pass's ask (SPEC §06). A minor version: since v0.1.5 the RSI rows' prompts
changed (86, 87), kept answers (80), shared-text reuse (81), retries (83), the prompt and gold sets (88, 89) and the
PDF's plan by item, how-tos and *what the course already does* (90, 91, 92). The operator authorized the tag and the
deploy in the same session; no batch was running.

**2026-12-16 — item 86 drafted (PR #107, HOLD: the operator approves the drafted checklists).** SPEC §02 gains
*As built (item 86)* (a pack row's checklist), and §08's workbook paragraph an *Amended by item 86* line for the
`Checklist` column; `docs/RUBRIC-PACKS.md` documents the key. Item 86 stays open until the PR is approved and
merged.

**2026-12-16 — item 91 built (PR #106), awaiting the operator's approval of the text.** SPEC §08 said the
workbook's action-plan column carries no remediation steps because "no source for remediation wording exists";
item 91's decision supplies one (person-written, operator-approved, cited). §08 is amended under the workbook,
under *As built (item 14)* and under *Canvas links* (the cited sources are the only non-Canvas links); §01's
rule on machine-authored lines is unchanged. README's "renders no remediation wording" corrected likewise.

**2026-12-16 — item 92 built (PR #105).** SPEC §08's *Two artifacts* gains the *what the course already does*
section in the PDF's order and an *Amended by item 92* paragraph; README's report order likewise. Item 92 is
DONE.

**2026-12-16 — item 90 built (PR #104).** SPEC §08's *As built (item 14)* said the PDF's action plan lists one
entry per criterion, and *Canvas links* said item-level, never the editor. Both are amended: the PDF's plan lists
Canvas items, and offers each item's edit screen where Canvas has one; every other link stays item-level. The
workbook is unchanged. README's line that a pack whose codes are not `ACD` or `ENIN` prints every criterion as one
line predated item 78 and is corrected. Item 90 is DONE.

**2026-12-16 — item 89 built (PR #102).** SPEC §06 gains *The frozen prompt test sets*, and `docs/DEVELOPMENT.md`
gains *Judging a prompt, model or setting change*. Item 89 is DONE.

**2026-12-16 — item 81 built (PR #101).** SPEC §06's *Kept answers* named identical text under different
headers as not built. It now points to the new *The same text, asked once per routed row*, and *What a routed
row costs* notes the exception. The entry's *about 590 of its 3,372 calls* assumed 12 routed rows. With RSI 5
now Tier A (63), the figure is 539 of 3,091. Item 81 is DONE.

**2026-12-16 — item 80 built (PR #100).** SPEC §04 *Runtime* says what makes a per-course resume cheap,
§06 gains *Kept answers*, and §09's *As built (item 70)* says a reused answer is counted apart from calls
made. Item 80 is DONE.

**2026-12-16 — `v0.1.5` released (PR #97, item 78); deploy held until the pilot's RSI test run finishes. 79 closed; 80, 81 and 82 filed (operator, interactive).** 79: an RSI review uses the RSI
wording, which is already as built; SPEC §03's correction no longer points at an open question. 80 and 81
READY (answer reuse: the same request, and identical passage text), 82 NEEDS MEASUREMENT (several short passages
in one call). 83–92 filed and decided (see their note); 12b's costs come from the gold set (88).

**2026-12-16 — item 78 built (PR #96).** SPEC §08's *As built (item 14)* named ACD and ENIN as the
sections in full, and item 73's amendment said an RSI PDF prints every criterion as one line. Both are
amended: which sections print in full is now each pack's `full` flag. 3.1.3 sets it on `ACD` and `ENIN`,
so its PDF does not move. RSI sets it on `4` and `5`, so its PDF now prints those two sections in full.
`docs/RUBRIC-PACKS.md` documents the key. Item 78 is DONE.

**2026-12-16 — decisions recorded (operator, interactive).** 78 decided: a per-pack *full* flag on
sections, RSI `4` and `5`; READY. SPEC §03's *The RSI rubric is the same instrument at lower resolution* is
corrected in place: RSI carries OSCQR 4.0's regular-and-substantive-interaction indicators, which 3.1.3
predates, so an RSI reading through 3.1.3 is a crosswalk estimate. 79 filed, NEEDS DISCUSSION. 77 was already
DONE (PR #93) and needs no queue entry.

**2026-12-15 — item 70 built (PR #87).** SPEC §09's run-progress sentence and item 36's trap are amended
by the operator's decision: a bar on a running course's run progress only, labelled an estimate and beside
its counts; never on a review, a report, a finished run in the list, or anything that describes the course.
SPEC §09 gains *As built (item 70)*. `templates/run.html`'s comment says the same. Item 70 is DONE.

**2026-12-15 — item 69 built (PR #86).** SPEC §04 *Runtime* and §09 gain a run that has started being
cancellable; §09's *As built (item 46)* said only a queued run can be cancelled, and now says that is item 46's half
and points at *As built (item 69)*. Item 69 is DONE.

**2026-12-15 — item 73 built (PR #85).** SPEC §08's *As built (item 14)* gains the item 73 amendment:
a criterion in full prints its quotes as passage groups, five at most, with a count line and a pointer.
The 73–76 note's "RSI 12–16, the RSI pack's only section in full" is corrected in place: the RSI pack
prints no criterion in full (78). Items 77 and 78 filed. Item 73 is DONE.

**2026-11-10 — `v0.1.0` published.** Tag run 3575 pushed `0.1.0`, `0.1` and `latest` with one
digest and created the Gitea release with the job token. Item 49's entry records the digest.

**2026-11-10 — item 49 built (PR #63).** `.gitea/workflows/release.yml` publishes a pushed
`vX.Y.Z` tag from casper; `docs/RELEASING.md` is the runbook; the health check is
`scripts/image-healthcheck.sh`, shared with ci.yml. The retention rule keeps Sightline's release
names and was not changed. Item 49 is DONE.

**2026-11-05 — item 48 built (PR #56).** SPEC §09 gains *As built (item 48)*, replacing the
decided-not-built sentence under *As built (item 45)*, and *As built (item 22, part 2)* notes the
starter and `--bindings`. `docs/RUBRIC-PACKS.md` says bindings are per person and the command line
reads the shipped pack by default. Item 48 is DONE.

**2026-11-04 — blocked and parked items revisited (operator, interactive).** 12b relabelled NEEDS
MEASUREMENT on the pilot's corpus runs (its BLOCKED reason was spent); 18 stays parked and its Ollama
route is filed as 52; 19 and 20 unchanged (20's condition for return is still 12b); 25 stays blocked
and the pilot keeps what comes back. 51 filed: the app admits only a users group or the admin
group, on top of the identity provider's binding. Item 50's checklist amended to match.

**2026-11-02 — decisions recorded (operator).** *Deployment* names the pilot's host (the operator's,
behind its SWAG and Authentik) and says releases are cut by a pushed tag. SPEC §09's open question
on bindings is answered: per user, item 48. Items 48–50 filed.

**2026-10-30 — item 46 built (PR #52).** SPEC §04 *Runtime* says one run executes at a time and the
rest queue; §09's *As built (item 36)* no longer says a start is refused while another run is
running, and §09 gains *As built (item 46)*. The README's New run passage says a start is queued,
not refused. Item 46 is DONE.

**2026-10-30 — item 45 built (PR #51).** SPEC §09 gains *As built (item 45)*. The README's
*Sign-in behind a proxy* no longer says runs are not scoped by user, and it describes the admin
group and per-user tokens. `.env.example` and the README variable table carry
`SIGHTLINE_SIGNIN_ADMIN_GROUP`. Item 45 is DONE and item 46 is READY.

**2026-10-30 — item 44 built (PR #50).** SPEC §09 gains *As built (item 44)*; the README gains
*Sign-in behind a proxy* and the sign-in variables; `.env.example` carries them. Item 44 is DONE
and item 45 is READY. The `sightline.views` and review-route docstrings no longer say there is no
CSRF token.

**2026-10-30 — item 22 part 2 built (PR #49).** SPEC §09 gains *As built (item 22, part 2)*;
`docs/RUBRIC-PACKS.md` describes the Rubrics screen beside the command line. Item 22 is DONE.

**2026-10-30 — item 43 built (PR #48).** SPEC §04 *Runtime* and §09 *As built (item 36)* now
say that a run records its owner. They also say that recovery, shutdown and Start's check act on
whether that owner is live, not on the `running` status alone.

**2026-10-30 — decisions recorded (operator, interactive).** Item 43: (a), an owner record;
READY. Item 22 part 2 specified; READY. Item 40 decided and split into 44 (READY), 45 and 46
(BLOCKED on their predecessors) and 47 (Authentik, compatible with others including Entra ID;
BLOCKED on 44). SPEC §09's open question is replaced by the decisions.

**2026-10-29 — process docs describe the Claude runner.** `AGENTS.md` and `docs/DEVELOPMENT.md`
dropped the retired Codex queue engine: HEADs begin `<!-- model: opus[1m] -->`, attribution
follows the session's Claude Code lines, and the queue section describes the `work` lane and its
clean-`main` gate.

**2026-10-29 — decisions recorded (operator, interactive).** Item 16: Q1 (a), Q2 (b); READY.
Item 35: (a), SPEC §08 corrected. Item 18: parked. Item 40 (sign-in, multiple users) filed,
NEEDS DISCUSSION. SPEC §09's open questions are replaced by the two decisions and item 40.

**2026-09-08 — detector-to-criterion mappings revised against full criterion text.** The first pass
mapped against criterion text truncated at ~110 characters by a CSV display. Reading the full text
from the `Instructional Designer` sheet found:

- **D32 (OER signals) was mapped to OREP 7. Correct target is OREP 8.** OREP 7 is "HTML (Pages) is
  used as the primary delivery method for text content"; OREP 8 is the OER criterion. D34 correctly
  holds OREP 7.
- **Eight criteria had no detector at all:** COAL 7, OREP 1, OREP 2, ENIN 7, ENIN 8, ENIN 10,
  ASFE 1, ASFE 3. Six now have coverage (D46, D47, E11, E12, E13, E14); COAL 7 remains human-only
  alongside MOB 5.
- **The "51 detectors covering all 68 criteria" claim in Rev A was false.** Rev B is 47 `D` + 14 `E`
  = 61 detectors, 66 criteria covered, 2 human-only.
- **MOB criteria carry no Essential/Important flag.** Action-plan ordering must tolerate a null
  priority.

**2026-09-08 — item 04 resolved, then re-scoped after a challenge to its premise.** The item was
NEEDS DISCUSSION over how much uploaded-rubric mapping could be automatic. Reading both workbooks
reframed it, and a second round corrected the reframing.

Findings from the files:

- **Importing rows and binding detectors are different problems.** Criterion rows are mechanical to
  import. **Neither workbook has a column naming a detector**, so no import can produce bindings.
- **The 3.1.3 crosswalk is a UCCS↔OPEN SUNY mapping between OSCQR variants**, not a binding source.
  **The RSI workbook has no crosswalk columns at all** — seven columns, index and text.
- **The projection is many-to-many in both directions.** D01 fans out to GSOV 7–10 while GSOV 5
  receives from both D04 and D10.

The first-round answer — import to a skeleton, hand-author every binding — **was rejected as
encoding a single use case.** It made "upload Quality Matters" mean "write forty YAML bindings
first", which is a roadblock an open-source tool cannot justify, and the reasoning that rejected an
extraction fallback was wrong: Tier B already exists precisely to keep model-sourced evidence
distinct from Tier A arithmetic, so an extraction-only row breaks no rule in §01. The licensing
reality sharpens it — Sightline can never *ship* a QM pack, so third-party rubric support is the
only way those users exist.

**Decisions as settled.** **(1)** Bindings live in the pack and bind to **capability tags**, not
detector IDs — a detector declares a tag plus a description and never names a criterion, so a pack
is an artifact about course-quality concepts, portable across detector refactors and free of
Sightline's numbering. **(2)** **An unbound row is normal, not an error**: binding is an
optimization, and a rubric with zero bindings must load, run, and produce a usable review with its
rows routed to extraction. **(3)** A criterion fed by several detectors sums their effort and bands
the total — one global rule, so item 12b calibrates one model rather than 68. Band thresholds are
pack data; per-defect costs are global config.

**Sightline reviews the course; the rubric is only the lens.** No design step may require a rubric
to be an OSCQR derivative or be crosswalked to 3.1.3.

**Three states, and conflating them is the failure item 04 exists to prevent:**
`NOT_YET_IMPLEMENTED` (tag exists, no detector yet — transient, a development-phase artifact),
`NO_DETERMINISTIC_COVERAGE` (no binding — permanent, normal, routes to extraction; a fresh QM
import is entirely this and that is a success case), and `SUFFICIENTLY_PRESENT` (a detector ran and
found nothing — **the only one meaning clean**). Packs also report their own coverage, so a gap is
visible information rather than silent degradation.

**2026-09-08 — items 14, 15 and 16 resolved as one cluster.** Taken together rather than
separately: all three answer the same question — how much evidence to show and in what register —
and three separate sessions would have produced three inconsistent answers to it.

The decisions are recorded in *Not queued, and why* above. Two are worth restating as corrections
to how the spec reads on its own:

- **§08's "the closing narrative is honest and short" is not licence for generated prose.** The
  narrative is assembled from computed facts through the same phrase bank as every other sentence.
  §08 already prescribed a phrase bank with rotation for finding-level text; the narrative was never
  meant to be the exception, and reading it as one would have put the least checkable paragraph in
  the most quoted position.
- **§09's open question "category or severity" had a false symmetry.** The two groupings serve
  different tasks, and the product already has a home for the severity task — the prioritized
  action plan. The review screen only ever had one defensible answer.

**Ordering consequence for the queue.** Item 15 must precede items 13, 14 and 16, because all three
render text and a voice contract written after them is a rewrite. Batch 3 is numbered to leave
`13-` free for the XLSX writer.

**2026-09-08 — item 23, Canvas-requested content export.** Item 03 left this open as an explicit
product question and it is now decided: Sightline requests the export. The decision is written up
in *Not queued, and why* above.

It **reverses a claim the code currently makes in three places** — `scopes.py`'s module docstring,
the README's "every one is a `GET`" paragraph, and `test_the_scopes_are_all_read_only`. That those
three had to be found and changed together is the guard working as designed rather than an
oversight, and the test inverts rather than disappearing: exactly one non-`GET` scope, and it must
be the content-export `POST`.

The claim itself is narrowed rather than dropped. "Nothing in Sightline writes to Canvas" becomes
"Sightline does not modify course content; it asks Canvas to package a copy of the course it is
reviewing." Nothing a learner or instructor sees changes; an artifact appears in the export list.

---

**2026-09-08 — the spec is wrong about `timeToFix`, and item 12 splits.** §07 said `CONFIG`'s
`timeToFix` "holds an effort table worth checking first", meaning per-defect remediation costs. It
was checked. `timeToFix` is `CONFIG!$H$15:$K$19` and it holds **rating → hours** — Major 2.0/3.0,
Moderate 1.25/2.0, Minor 0.25/0.5, Sufficiently Present and N/A 0.0 — which is the **inverse** of
what Sightline computes. Nothing in either workbook prices a defect. Same class of error as the
Rev A → Rev B correction: the spec asserted something about the files that reading the files
disproves.

**The band thresholds, by contrast, were never a guess.** They are printed on the instrument.
`Instructional Designer` row 3 holds the rating names and row 4 the ranges beneath them — `T4`
"1/2 hour or less", `U4` "1/2-2 hours", `V4` "2+ hours" — and the RSI instrument prints the same
three on its rows 6–7. §07's table stands as published.

**A trap inside the same range.** `timeToFix`'s `VALUE` column encodes Major 1, Moderate 2, Minor 3,
Sufficiently Present 4 — an inverted numeric scale that exists to be averaged, which is precisely
the aggregate quality score §11 forbids. It is not an effort figure and must not be imported as one.

**2026-09-08 — importer findings, measured against the source workbooks.** These belong to items 04,
05 and 13, and every one has a plausible wrong answer:

- **Criterion text is column R and there are exactly 68 rows of it**, at rows 7–85. `max_row` is
  531; the ~460 rows below are template filler carrying a counter in column Q and nothing in R. An
  importer keying on "column Q has a value" imports 468 rows.
- **The composite code is assembled from two columns** — P is the category, Q the within-category
  index — and **column Q mixes float and int inside the same sheet** (62 float, 6 int on
  `Instructional Designer` alone), so `COAL 1.0` and `COAL 1` both occur. **Column F is the stable
  join key** (`1a`, `2b`, … `M-A`). Column G is the OPEN SUNY number and holds a different scheme
  again.
- **Category counts sum to 68**: COAL 7, GSOV 12, OREP 11, ACD 11, ENIN 12, ASFE 6, MOB 9.
- **The MOB block is numbered differently and carries no priority flag.** Rows 77–85 run `M-A`
  through `M-I` with `M` as the Number and `INT` rather than `UCCS` as the origin flag in column O,
  and column H is empty for all nine. §07's "ordering must tolerate a null" is about exactly these
  rows; an importer requiring a priority drops the whole mobile section.
- **Columns AB/AC default every row to `NR` / `No Response`** — abstention is native to the
  instrument, not something Sightline imposes.

**2026-09-08 — the RSI workbook does not open the obvious way.**
`openpyxl.load_workbook("rubrics/source/UCCS OSCQR RSI Review.xlsm", data_only=True)` raises
`TypeError: expected <class 'int'>` from `openpyxl/worksheet/merge.py`. The file is not corrupt: it
carries 19 merged-cell records, five of them **whole-row references with no column letters** —
`ref="8:8"`, `"13:13"`, `"18:18"`, `"22:22"`, `"31:31"`. Excel accepts those; openpyxl's `CellRange`
demands integer columns. **`read_only=True` loads it cleanly**, because read-only mode never binds
merged cells. It is also a concrete illustration of §08's requirement that Sightline's own workbook
survive a CSV round-trip "which the current instrument does not".

The RSI file is structurally unlike the 3.1.3 file, which is why item 05 ships both: one sheet
(`Course Review`), 18 criteria numbered 1–18 on rows 10–42 with the text in column B, **categories
as section rows rather than a column**, interleaved instruction rows that are long text but not
criteria, no composite code, no priority flag, no origin flag — and `max_row` reporting 1048561.
§03's claim that its criterion 8 is ACD 5 verbatim is confirmed.

**2026-09-08 — item 20 declined, item 25 filed in its place.** A multi-course comparison view was
labelled NEEDS DISCUSSION. It is not being built: it offers a designer no verification and no
knowledge the individual reports do not already carry, and ranking courses against one another is
the nearest thing to the aggregate quality score §11 forbids. The condition for revisiting it is
that the *app* learn something from the comparison, which is item 12b's territory rather than a
screen's. Recorded so it is not rediscovered as a feature idea.

What the discussion did surface is a signal the roadmap had no item for: **the changes made to a
review after it is handed to the user**. In-app overrides (item 16, §09) capture only what a
designer changes before the artifact leaves. Item 25 covers what comes back.

**2026-09-08 — item 24 filed.** The calibration corpus produced a number worth shipping rather than
filing: independent human passes over the same course agree 72–91% of the time, every disagreement
observed was exactly one band, and 29 of 34 were Sufficiently Present versus Minor Revision. That
is a fact about the difficulty of the task, and stating it supports §01 more directly than any
amount of hedging. It also sets the design constraint item 12a carries: **be least assertive at the
Sufficiently Present / Minor boundary** — the boundary with the smallest computed effort, where a
naive implementation is most confident and where humans are least consistent.
