# Development workflow

This workflow applies to AccessLens, Sightline and SyllabusLock only.

## Discuss and record

Work from the canonical roadmap, with bugs before features. Discuss one item, record the
facts and decisions, and label its readiness. READY items can be implemented. NEEDS
DISCUSSION / NEEDS DECISION items require the outstanding human decision. NEEDS MEASUREMENT
items require evidence: run a bounded experiment, commit its reusable harness under
`measurements/<item>-<slug>/`, record results and update readiness. A measurement session
does not implement the proposed feature. Recheck external blockers before spending work.

## Prepare and release work

Write one complete HEAD per item in the project's `staged/` directory. Include evidence,
settled decisions, scope, known traps and acceptance criteria. Begin with:

```html
<!-- model: opus[1m] -->
<!-- effort: medium -->
```

The queue runs the Claude runner, and Opus is the selected queue model. Medium is the default; use high or xhigh where
complexity warrants it. Xhigh is the ceiling. Preserve explicit effort when migrating an
existing HEAD. Review old staged items against today's roadmap before releasing them.

Move a finished HEAD atomically into `queue/` only when its work is authorized. Never write
part of an item into an active queue. Do not concatenate standing rules into HEAD files.
The runner reads the current shared rules and project tail for every fresh session.
Queues may run at any time; “overnight” is only the historical path and service name.
No daily planning ceremony or fixed nightly schedule is introduced.

## Execute, validate and merge

One fresh session works one item, on a feature branch from current origin/main. Read
AGENTS.md and the roadmap first. Keep commits focused and use Conventional Commits.
Run relevant tests and each required lint/format command, checking their exit codes
separately. Record results and remaining work in the roadmap in the same PR.

Open the PR on Gitea. End each commit message with the `Co-Authored-By:` trailer and the PR
description with the `Generated with [Claude Code]` line that the session's own attribution
instructions give, and nothing else; do not invent an assistant identity the session was not
given. Poll required CI checks
within the same session. Missing or pending checks are not successful checks.
Immediately before the merge (merge style `merge`, not squash), re-read the PR's full head SHA, main base and all
required statuses at that exact SHA. Confirm main moved after merging. Do not bypass
branch protection, force-push, merge HOLD work or merge unrelated PRs.

An unresolved decision, unavailable required capability or persistent failed check is
a STOP: report the exact condition and leave durable work reviewable. Never claim a
successful test or merge without evidence. A runner crash, timeout or missing completion
event must retain the queue item and its side-effect ledger for a fresh session.

Merging does not authorize deployment, release publication or restarting production.
Sightline publishes a release only from an operator-pushed tag ([Releasing](RELEASING.md)).
Use synthetic test data; do not contact live Canvas or expose institution identifiers,
course exports or credentials. Changes to other projects' processes are out of scope.

## Judging a prompt, model or setting change

A change to the row pass's prompt, the model or a host setting is judged on the frozen prompt
test sets (roadmap item 89, `python -m sightline.promptset`), never on whichever course is to
hand. The host is not deterministic at temperature 0, so a difference is read beside the
disagreement of reference runs 1 and 2, and a difference no larger than that is not evidence.
Reference run 3 is the control: the same prompt, judged as the candidate is.

- **The synthetic set** is committed at `src/sightline/promptset/synthetic.yaml`: invented
  passages for every row the shipped packs route, the quotes each must yield, and readings every
  row must yield nothing on. Its reference is those quotes. CI runs it with a fake model. A pack
  change that routes a new row fails the suite until the set covers that row. Editing the set
  changes its digest, and the reference recorded for the old set is then refused.
- **The pilot set** lives only in the data volume (`runs/prompt-set/pilot/`). It is a fixed
  sample of the cached pilot courses' passages, chosen by the committed rule in
  `sightline.promptset.pilot` and recorded by identifier and hash, never text. Its reference is
  the first of the current prompt's three recorded runs. Never copy anything from
  `runs/prompt-set/` into the repository except a counts file.

The commands. `check` needs no model host. `reference` and `run` refuse while a Sightline run is
active or waiting, and print the call count before they make any calls.

```sh
python -m sightline.promptset check
python -m sightline.promptset select                       # pilot only, once
python -m sightline.promptset reference --set pilot --model <model>
python -m sightline.promptset run --set pilot --model <model> --json > <file>.json
python -m sightline.promptset run --set pilot --model <model> --guidance drafts --json
```

`--guidance` (on `reference` and `run`) chooses the rows' search guidance (roadmap item 87):
`shipped`, the default, asks each row as the batch does, with what its pack switches on; `none`
asks without any; `drafts` asks with every drafted line, switched on or not. A draft is measured
with `run --guidance drafts` against a reference recorded with `--guidance none`. Each answer
file and report names the rows that were asked with guidance (`guided`, `reference_guided`).

Run the pilot set where the pilot courses are, inside the app container
(`docker exec sightline python -m sightline.promptset ...`). A candidate that changes code is
not in that image. Build its branch (`docker build --target dev -t sightline:candidate .`), then
run that image with the app's data volume mounted at `/data`, `SIGHTLINE_DATA_DIR=/data` and
`OLLAMA_BASE_URL` set. Answers keep spans and never quote text. `run` prints, per row, the
quotes kept, gained and lost against the reference, with the reference runs' own disagreement
and the control's figures beside them, plus the candidate's discards and unreadable passages. `--json` prints the same
figures as JSON (logs and progress go to stderr) for the item to commit under
`measurements/<item>-<slug>/`. The same file is kept under `runs/prompt-set/<set>/`, and it is
checked for counts only before it is printed or kept. Running either set against the host is the operator's
call, made when the shared host is quiet; a build session does not do it unasked.

Under the table, `run` names the rows where the candidate, and then the control, lose more than
reference runs 1 and 2 lose of each other. Read the candidate's list against the control's. Then
read the line after them: how many of the control's calls the host resumed from another number of
cached prompt tokens. With none, the control could hardly have differed, and its empty list is not
evidence that the rule never picks out an unchanged prompt. Three runs made back to back on a quiet
host come out that way (roadmap items 85 and 111). A reference recorded before item 107 holds two runs and is
refused; record it again with `--replace`.

## How the queue runs

Queued items run under the Claude runner, one fresh session per item. Sightline's queue is
part of the `work` lane, which it shares with the other work projects; the lane runs one
project's queue at a time, never two items at once. Before each item the lane gate checks the
shared checkout: it must be on `main` with no tracked changes, or the lane holds and runs
nothing until someone looks. Sessions therefore work in a worktree of their own and never
switch, stash or commit in the shared checkout. Interactive work follows the same repository
instructions and Gitea gate. Staged work remains staged until explicitly released.
