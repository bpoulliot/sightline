# Item 105: summary drafts refused three in four on real courses

Two harnesses. Neither has been run on real data or on the model host by item 105's session: the
host's one model slot was taken by the 11-course RSI batch, and both are the operator's to run when
it is quiet. Item 105's session ran (a) on the synthetic sample only, and both self-tests.

## (a) `recheck.py`: the stored drafts, re-checked old and new, no model

Reads every course's `review.json` in one run, rebuilds each criterion's evidence digest from it
as the review screen does, and runs the summary check over the stored drafts twice: **old**, the
installed check with item 105's four changes put back (the figure pattern, the quote match, the
whole-word titles and code, the name rule), and **new**, as installed. Prints **counts only**, per
course ordinal and in all: drafts; refused and notes per refusal code as **recorded** by the run,
**old** and **new**; drafts refused by old that pass new, and the reverse. `assert_counts_only`
refuses a report holding anything but counts under known keys (a string, an unknown key, a title).

`other_place` is decided at run time against every title in the course, which the review file
does not hold: the recorded `other_place` notes are carried into both old and new, so a draft
refused for it stays refused in both.

**Self-test, both directions, before anything is reported** (a failure ends the run unreported):
old must reproduce every note the run recorded, on drafts holding at least one refusal (the batch
ran `v0.3.0`, whose check is origin/main's before item 105: `git diff v0.3.0 9bfe2fa` touches only
`docs/ROADMAP.md`); new must pass a planted quote with a comma inside its closing mark that old
refuses; both must refuse a planted id written in a sentence; neither may refuse a planted sentence
stating only the evidence; and the gate must refuse a report holding text. Mutations checked by
hand: the old emulation made a no-op, a recorded note old does not make, a set with no refusal, and
a text leaf in the report each stop the run.

**On the batch** (the operator's; read-only, nothing copied out). The installed check must be item
105's (on an older build the script stops and says so), so either after the image is bumped:

    docker exec -i sightline python - --run RUN_ID < measurements/105-summary-refusals/recheck.py

or before, in an image of this build with the data volume mounted read-only, no network:

    docker run --rm -i --network none --memory 4g \
        --mount type=volume,src=docker_sightline_data,dst=/data,readonly \
        -e SIGHTLINE_DATA_DIR=/data sightline:candidate \
        python - --run RUN_ID < measurements/105-summary-refusals/recheck.py

**On the synthetic sample** (item 105's session, 2026-12-21): item 97's committed drafts
(`measurements/97-evidence-summary/drafts.json`, 7 drafts) put on the committed sample review in
memory:

    uv run python measurements/105-summary-refusals/recheck.py --sample

| | Drafts | Refused | Notes |
|---|---:|---:|---|
| Recorded (item 97's run) | 7 | 1 | `id_in_text` 3 |
| Old, re-run | 7 | 1 | `id_in_text` 3 |
| New | 7 | 1 | `id_in_text` 3 |

Old reproduces every recorded note (0 differ). No draft moves either way: the sample's drafts hold
none of the misreadings the check fixes, and GSOV 4's ids written into a sentence stay refused, as
they must. This proves the harness, not the fix; the fix's effect is the batch's number.

## (b) `redraft.py`: the frozen summary evidence, drafted with the old prompt and the new

Extends item 97's `draft_sample.py`: the committed synthetic sample review's 55 criteria with
evidence, drafted exactly as the summarize stage drafts (thinking pinned by capability, the summary
schema, no answer store, one call at a time), with **item 97's prompt** (frozen in the script: the
system prompt and the digest's presentation, verbatim from origin/main) **twice** and **item 105's
prompt** once, every draft judged by the same installed check. It reports per run: drafts,
unreadable, refused, refused for `id_in_text`, notes per code; and per criterion each run's state
and `id_in_text` count. A difference between old and new means something only where it is larger
than the two old runs' disagreement with each other (SPEC §06).

**Self-test** (no host; run before any call): the frozen old system prompt and the 55 old user
turns hash to the values taken on origin/main at `9bfe2fa` before item 105, the old and new prompts
differ for every criterion, a clean planted draft passes, the same draft with each title replaced by
its id is counted as `id_in_text` once per sentence, and an unreadable answer is counted as such. A
one-character change to the frozen system prompt or to a rendered line fails it. **Not covered:** no
sample quote shown in a digest is over 320 characters, so the frozen copy's cut line is not
exercised by the hash (it is a verbatim copy of the old code).

    uv run python measurements/105-summary-refusals/redraft.py --self-test
    uv run python measurements/105-summary-refusals/redraft.py \
        --endpoint http://model-host.example.lan:11434 --model MODEL \
        --json measurements/105-summary-refusals/redraft.json \
        --drafts measurements/105-summary-refusals/drafts.json

At item 97's measured 65.9 s a call, all 55 criteria through three runs is 165 calls, about three
hours; `--codes` or `--limit` bound it (item 97's ten: `--codes "COAL 1" "COAL 2" "COAL 4"
"ENIN 7" "GSOV 4" "ASFE 3" "OREP 2" "GSOV 7" "ENIN 8" "GSOV 5"`, 30 calls). The host must be quiet:
no Sightline run active or waiting (the summarize stage and this share the one slot).

**What (b) cannot show:** the sample course is synthetic and small (at most a handful of places a
criterion), and item 97 measured 1 refusal in 10 on it against three in four on a real course, so
the sample may not provoke the ids at the real rate. The real rate after the change is the next
batch's `summary_refused` log and (a) run on it.
