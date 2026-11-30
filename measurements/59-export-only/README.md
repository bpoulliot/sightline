# Item 59 measurement: what a Canvas export file alone carries for Sightline

**Answer: outcome (a), with named gaps.** An export carries every collection the normalizer
builds except outcomes, which none of the sample carries. It carries every field the 37 detectors
and 10 extractors read except a few, which are listed below. On a synthetic course written as an
export and read back with no API, 35 of 37 detectors give the `--bundle` result exactly. All 10
extractors send identical prompts. The two detectors that differ are D05, which loses posting
dates, and D06, which loses one label's wording. The open question is deep links. Outside the
course, the syllabus and pages, an export names objects only by a hashed identifier. The hash
can be searched back to the Canvas id: 4,348 of 4,362 came back. Whether Sightline may rely on
that is a decision, so the build item, roadmap item 60, is filed as NEEDS DISCUSSION.

Measured 2026-11-30 at `origin/main` `07b2925`. No live Canvas and no model host was contacted.

## The sample

24 real Canvas course exports (Common Cartridge zips, 8.69 GiB uncompressed, 7,166 members),
the sample AccessLens's item 205 drew. They are held outside this repository, and the queue entry
says where. They were mounted read-only into a throwaway `python:3.12-slim` container (`--network
none`, uid 1000, memory-capped). No zip and no member was copied anywhere. Courses are numbered
1 to 24 in sorted filename order, and only aggregate counts leave the run directory. Two of the 24
are empty shells: course settings and nothing else.

## Instrument

| File | What it does | Runs where |
|---|---|---|
| [`cc_export.py`](cc_export.py) | Reads an export into the API-shaped payloads `sightline.acquire.normalize` takes, a throwaway export-only reader. Also writes a synthetic Canvas-shaped export from a course bundle. `FIELD_MAP` names, for every field the normalizer reads, where the export carries it. | stdlib only |
| [`survey.py`](survey.py) | Runs the reader over a directory of exports. Writes one record of counts per course and `aggregate.json`. | stdlib only, in the container |
| [`idprobe.py`](idprobe.py) | Searches CC identifiers back to Canvas ids and prints counts only. | stdlib only, in the container |
| [`analysis.py`](analysis.py) | Takes each detector's and extractor's reads from its code (`ast`). Runs the parity comparison on the synthetic sample course, joins both with the aggregate, and writes `results.json` and `tables.md`. | the project's `uv` environment |

**Every script has a self-test that runs first and must pass in both directions, or the script
refuses to report.**
- `survey.py`: a synthetic export with every collection reads 14 of 14 present. Dropping each
  collection in turn reads that one as not present and the rest as present. An empty archive
  reads nothing present. An absent field (`posted_at`) counts 0, and a carried one (`due_at`)
  counts more than 0.
- `analysis.py`: the reads collector finds `due_at` in D10 and none in D06. The parity
  comparison reports nothing for a document against itself, and a difference on D10 when every
  due date is removed. Extractor prompts are identical against themselves and differ when page
  bodies are blanked.
- `idprobe.py`: identifiers made from known ids come back to exactly those ids, and 50 random
  identifiers come back as nothing.

The first self-test run failed, correctly: dropping `assignments` still read the assignments that
graded quizzes and topics embed. The synthetic writer now drops those too.

**Precision and limits.** The survey measures *presence*, not agreement with the API: there is no
API side for the real sample, so a value the export holds is not checked against what Canvas would
have returned. The reads are static. A field named on a branch that never runs still counts, so
they over-read rather than under-read. Parity covers the synthetic sample course only (37
detectors, 10 extractors, 1 course). It runs without file bytes on either side
(`files=None`), so the byte-reading detectors are compared on metadata. Export bytes already reach
them through item 26.

### Re-running

```sh
# 1. survey (private sample; writes counts only)
docker run --rm --network none --user 1000:1000 --memory 3g --label overnight.item="$OVERNIGHT_ITEM" \
  --mount type=bind,src=<exports dir>,dst=/sample,readonly \
  --mount type=bind,src=<this worktree>,dst=/repo,readonly \
  --mount type=bind,src=<run dir>,dst=/out \
  python:3.12-slim python -I /repo/measurements/59-export-only/survey.py \
  --bundle /repo/examples/sample-course --exports /sample --out /out
# 2. id recovery (same mounts, minus /out)
...  python -I /repo/measurements/59-export-only/idprobe.py --exports /sample --limit 100000000 --workers 16
# 3. reads, parity, tables (no private data)
uv run python measurements/59-export-only/analysis.py --aggregate <run dir>/aggregate.json \
  --out measurements/59-export-only/results.json
```

`results.json` and the generated [`tables.md`](tables.md) are committed. They hold counts, the
synthetic sample course's titles, and Canvas's own vocabulary (tab constants, item types), nothing
else.

## Results

The full per-collection, per-field, per-detector and per-extractor tables are in
[`tables.md`](tables.md). In short:

**Collections** (courses present / empty / absent, of 24):

| Collection | Export carrier | Present / empty / absent | Items |
|---|---|---|---|
| course | `course_settings.xml` + `context.xml` | 24 / 0 / 0 | 24 |
| syllabus | `course_settings/syllabus.html` | 21 / 0 / 3 | 21 |
| front page | `<meta name=front_page>` on a wiki page | 9 / 13 / 2 | 9 |
| navigation tabs | `<tab_configuration>` JSON | 24 / 0 / 0 | 829 |
| modules | `module_meta.xml` | 21 / 0 / 3 | 339 (1,834 items) |
| pages | `wiki_content/*.html` | 22 / 0 / 2 | 1,055 |
| assignments | `assignment_settings.xml` + the `<assignment>` a graded quiz or topic embeds | 22 / 0 / 2 | 642 (451 + 191) |
| quizzes | `assessment_meta.xml` | 14 / 0 / 10 | 127 |
| discussions | topic + `topicMeta`, type topic | 13 / 0 / 11 | 86 |
| announcements | topic + `topicMeta`, type announcement | 20 / 0 / 4 | 252 |
| files | `web_resources/` + `files_meta.xml` | 22 / 0 / 2 | 3,318 |
| assignment groups | `assignment_groups.xml` | 24 / 0 / 0 | 103 |
| rubrics | `rubrics.xml` | 15 / 0 / 9 | 106 |
| outcomes | `learning_outcomes.xml` | **0 / 0 / 24** | 0 |

A collection with no carrier is absent, and for most collections that simply means the course has
none: Canvas writes no `assessment_meta.xml` for a course without quizzes. **Outcomes are the
exception that cannot be told apart.** No export in the sample has `learning_outcomes.xml`, and
without the API there is no way to say whether any of these 24 courses defines outcomes.

**Fields the format does not carry:** the update time of every artifact (`updated_at`). An
announcement's or topic's `posted_at` (only `delayed_post_at`, which 79 of 338 topics have).
Reply counts (`discussion_subentry_count`: no learner data is exported). A tab's `visibility`.
The course's `workflow_state` and `time_zone`, and a page's numeric `page_id`.
**Carried in another shape**, each mapping named in `FIELD_MAP`:
- module item types use Canvas class names (`WikiPage`, `Quizzes::Quiz`, ...);
- tabs are numeric constants with no label, and 490 of 829 tabs have no label from the export:
  484 are external tools and 6 are constants this reader does not know;
- bodies are whole HTML documents, and a topic's text is escaped;
- every object reference is a CC identifier;
- links inside bodies are export tokens. `$IMS-CC-FILEBASE$` appears in 612 of 1,743 bodies (22
  courses), `$CANVAS_OBJECT_REFERENCE$` in 210, `$WIKI_REFERENCE$` in 114 and
  `$CANVAS_COURSE_REFERENCE$` in 107. 21 bodies in 10 courses keep a literal `/courses/<n>/` link.

**Detectors** (reads from code; full list in `tables.md`):
- **Run on export-only input, parity identical: 35 of 37.**
- **D05** reads `posted_at`, falling back to `updated_at`, to discard announcements from an earlier
  offering, and an export carries neither. On the sample course the planted earlier-offering
  announcement is no longer discarded: subjects go from 1 to 2 and the earliest announcement named
  changes. Read naively, that course could also come out *clean* on the strength of an earlier
  offering's welcome. Its export-only state must be `NOT_EXAMINED`. The course `start_at` it
  compares against is set in only 6 of 24 exports.
- **D06** gives the same 3 findings and the same counts. Only the label wording of two tabs
  differs, because the sample course declares labels for two non-constant tab ids. A real export
  writes those as `context_external_tool_*`, which D06 skips.
- **D11** reads outcomes. With no `learning_outcomes.xml` in an export, the outcomes collection must
  read *not readable*, never *empty*.

**Extractors: 10 of 10 send identical prompts** (multiset; the order differs because artifacts
sort by id, and the ids are CC identifiers on one side). An extractor reads bodies, titles and
module paths, and the export carries all three.

**Link tokens.** Leaving the tokens as exported or rewriting them to course-relative paths gave
the same detector results and the same prompts on the sample course. Its file links name files without spaces, and
`find_file`'s name match takes the last path segment. A real export percent-encodes a file name
with spaces, so a build must unquote the token path; `rewrite_links` does.

**The assignments the API lists.** Canvas's assignment listing includes the assignment behind
every graded quiz and graded topic. `examples/sample-course` does not declare those, and the
export carries them (191 in the sample). With them added, 9 detectors differ from the bundle,
because the bundle is not what the API returns. D08 gains a quiz without a rubric. D16's "no
low-stakes assessment" finding goes. D09 reports both embedded assignments as activities without a
description, because the reader leaves their `description` empty while the text sits on the quiz
or topic. The API fills an embedded assignment's description from the quiz or topic, so a build
must too. `--export` should match the API, not the bundle.

## Deep links: can a location be stated from the export alone?

| Kind | Path Sightline builds | From the export alone |
|---|---|---|
| course | `/courses/{id}` | **yes**: `context.xml` `<course_id>` in 24 of 24 |
| syllabus | `/courses/{id}/assignments/syllabus` | **yes** |
| page | `/courses/{id}/pages/{slug}` | **yes**: the `wiki_content/` file name is the page's URL slug. That is Canvas's exporter convention, not checked against the API here |
| assignment, quiz, discussion, announcement, module, module item, file | `…/{canvas id}` | **no Canvas id is written**, only a CC identifier |
| outcome | `…#outcome_{id}` | none in the sample |

**The CC identifier is a hash of the Canvas id, and the hash can be searched back.** In 24 of 24
exports the course's identifier is `g` + MD5 of `course_<global id>`, where the global id is
shard × 10¹³ + the local id from `context.xml`. All 24 share one shard. A search over local ids
1 to 10⁸, with 16 workers, recovered:

| Kind | Identifiers | Recovered |
|---|---|---|
| wiki_page | 1,055 | 1,055 |
| assignment | 451 | 451 |
| quizzes:quiz | 127 | 114 |
| discussion_topic | 338 | 338 |
| context_module | 339 | 339 |
| content_tag (module item) | 1,834 | 1,834 |
| attachment | 3,319 | 3,318 |
| assignment_group | 103 | 103 |
| rubric | 106 | 106 |

An earlier run to 2 × 10⁷ took 8 s wall and recovered the same counts for every kind but files,
which it read from `files_meta.xml` alone (1,601 of 1,601). No recovered id is wider than
8 digits. 13 quiz identifiers and one web resource do not match the scheme within 10⁸, and why is
not determined. The scheme is Canvas's, not documented as an interface, and could change (a salt
would end it). If ids are not recovered, those kinds can only link to the collection's index page,
marked `link_exact=False`, which is what an export-only file already gets. The throwaway reader
puts the CC identifier where the Canvas id goes and leaves `link_exact=True`, so every one of
those links is a broken link marked exact: the failure a build must not ship.

## What this did not determine

- Whether any of the 24 courses has outcomes (no export carries them; the API was not consulted).
- Whether a `wiki_content/` file name equals the API's page `url` in every case.
- Why 13 quiz identifiers fall outside the hash scheme.
- Agreement between export values and API values for the real sample: presence only.
- The byte-reading detectors on real export bytes (item 26's path, unchanged here), and how many
  `$IMS-CC-FILEBASE$` references are percent-encoded.
