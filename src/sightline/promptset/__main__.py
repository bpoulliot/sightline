"""``python -m sightline.promptset`` — run a frozen prompt test set and report counts.

    python -m sightline.promptset check
    python -m sightline.promptset select [--per-course N] [--replace]
    python -m sightline.promptset reference --set {synthetic,pilot} --model M [--rows R ...] \
        [--guidance {shipped,none,drafts}]
    python -m sightline.promptset run --set {synthetic,pilot} --model M [--rows R ...] \
        [--guidance {shipped,none,drafts}] [--json]

``check`` needs no model host: it loads the synthetic set (every check in
:mod:`sightline.promptset.synthetic`), runs the scoring self-test, and, when a pilot set is
recorded, loads it and checks its hashes.

``select`` chooses the pilot set by the committed rule (:mod:`sightline.promptset.pilot`) from the
courses cached in the data root and records it there. Run it where the pilot courses are: inside
the app container, ``docker compose exec sightline python -m sightline.promptset select``.

``reference`` records the current prompt's answers three times, in the data root. ``run`` asks the
set once with whatever the code, ``--model`` and ``--num-ctx`` now are, and prints per row the
quotes kept, gained and lost against the reference (the synthetic set's expected quotes, or the
pilot set's reference run 1), beside the first two reference runs' disagreement. Both refuse while
a Sightline run is active, since the set would share the model host with it, and both print how
many calls they will make before making any. ``--json`` prints the report as JSON for a later item
to commit (the same file is kept under the data root); it holds counts only and is checked so
first.

Reference run 3 is the control (roadmap item 107). It is judged as the candidate is, so the rows
the rule picks out when nothing changed are printed beside the candidate's. The report also counts
the control's calls that the host resumed from another number of cached prompt tokens than in the
other two runs: with none, the control could hardly have differed, and its agreement says little.

The model host is ``OLLAMA_BASE_URL`` (or ``--endpoint``). The data root is ``SIGHTLINE_DATA_DIR``;
answers are written under ``runs/prompt-set/<set>/`` and never hold a quote's text.

``--guidance`` chooses the rows' search guidance (roadmap item 87): ``shipped`` (the default) asks
each row as the batch does, with what its pack switches on; ``none`` asks without any; ``drafts``
asks with every drafted line, switched on or not, which is how a draft is measured before it is
switched on. Each answer file and report names the rows that were asked with guidance.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from collections.abc import Sequence

from sqlalchemy import select as sql_select

from ..config import get_settings
from ..llm.client import OllamaClient
from ..llm.errors import ModelHostError
from ..logging import configure_logging
from ..models import Run, RunStatus
from ..ownership import owner_is_live
from ..paths import DataPathError, DataPaths
from ..store import RunStore
from . import pilot, synthetic
from .core import (
    GUIDANCE_MODES,
    REFERENCE_FORMAT,
    REFERENCE_RUNS,
    Answers,
    PromptSet,
    PromptSetError,
    ask_set,
    render,
    report,
    score_self_test,
)

SETS = ("synthetic", "pilot")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m sightline.promptset",
        description="Run a frozen prompt test set (roadmap item 89) and report counts.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Check the sets and the scoring; no model host.")
    choose = commands.add_parser("select", help="Choose the pilot set from the cached courses.")
    choose.add_argument("--per-course", type=int, default=pilot.PER_COURSE)
    choose.add_argument("--replace", action="store_true", help="Replace a recorded pilot set.")
    for name, text in (
        ("reference", "Record the current prompt's answers three times."),
        ("run", "Ask the set once and compare with the reference."),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("--set", dest="set_name", choices=SETS, required=True)
        command.add_argument("--model", required=True)
        command.add_argument("--endpoint", help="Model host; defaults to OLLAMA_BASE_URL.")
        command.add_argument("--num-ctx", type=int, help="Context window; OLLAMA_NUM_CTX else.")
        command.add_argument("--rows", nargs="+", metavar="PACK:CODE", help="Only these rows.")
        command.add_argument(
            "--guidance",
            choices=GUIDANCE_MODES,
            default="shipped",
            help="Search guidance: as the packs switch it on, none, or every draft (item 87).",
        )
        if name == "reference":
            command.add_argument(
                "--replace", action="store_true", help="Replace a reference made otherwise."
            )
        else:
            command.add_argument(
                "--json", action="store_true", help="Print the counts as JSON, not as a table."
            )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    # Logs to stderr, as the extract command's do: stdout is the report, and ``--json`` is a file.
    configure_logging(level=settings.log_level, fmt=settings.log_format, stream=sys.stderr)
    try:
        if args.command == "check":
            return _check()
        paths = get_settings().paths
        if args.command == "select":
            payload = pilot.select(paths, per_course=args.per_course)
            pilot.write(paths.ensure_writable(), payload, replace=args.replace)
            print(pilot.summary(payload))
            return 0
        return asyncio.run(_host_command(args, paths))
    except (PromptSetError, DataPathError) as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 2
    except ModelHostError as exc:
        print(f"The model host could not answer: {exc.summary}", file=sys.stderr)
        return 1


def _check() -> int:
    failed = score_self_test()
    if failed:
        raise PromptSetError(f"The scoring self-test failed: {failed}.")
    found = synthetic.load()
    print(
        f"synthetic: {len(found.rows)} rows in {len(found.groups)} prompt groups, "
        f"{len(found.passages)} passages, "
        f"{sum(len(spans) for spans in (found.expected or {}).values())} expected quotes, "
        f"{found.calls()} calls a run at most."
    )
    paths = get_settings().paths
    if paths.resolve(*pilot.SET_PARTS).is_file():
        recorded = pilot.load(paths)
        print(f"pilot: {len(recorded.passages)} passages, hashes match, {recorded.calls()} calls.")
    else:
        print("pilot: no set recorded in this data root.")
    return 0


def load_set(name: str, paths: DataPaths, *, guidance: str = "shipped") -> PromptSet:
    if name == "synthetic":
        return synthetic.load(guidance=guidance)
    return pilot.load(paths, guidance=guidance)


def active_runs(paths: DataPaths) -> int:
    """Runs the run store records as going or about to go. Zero when there is no store at all.

    A ``running`` run counts while its owner is live (item 43: a run whose process is gone is
    nobody's work); ``pending`` and ``queued`` runs count because the app starts them on its own.
    """
    if not paths.database.is_file():
        return 0
    store = RunStore.open(paths)
    try:
        with store.session() as session:
            waiting = session.scalars(
                sql_select(Run).where(Run.status.in_([RunStatus.PENDING, RunStatus.QUEUED]))
            ).all()
        going = [run for run in store.running_runs() if owner_is_live(run)]
        return len(waiting) + len(going)
    finally:
        store.engine.dispose()


def _answers_parts(name: str, file: str) -> tuple[str, ...]:
    return ("runs", "prompt-set", name, file)


def _reference_file(paths: DataPaths, prompt_set: PromptSet) -> bool:
    return paths.resolve(*_answers_parts(prompt_set.name, "reference.json")).is_file()


def read_reference(paths: DataPaths, prompt_set: PromptSet) -> tuple[Answers, Answers, Answers]:
    target = paths.resolve(*_answers_parts(prompt_set.name, "reference.json"))
    if not target.is_file():
        raise PromptSetError(
            f"No reference is recorded for the {prompt_set.name} set. Record it first: "
            f"python -m sightline.promptset reference --set {prompt_set.name} --model <model>"
        )
    payload = json.loads(target.read_text(encoding="utf-8"))
    held = payload.get("runs") or []
    if payload.get("format") != REFERENCE_FORMAT or len(held) != REFERENCE_RUNS:
        raise PromptSetError(
            f"The {prompt_set.name} reference file does not hold three reference runs. One made "
            "before roadmap item 107 holds two and no control. Record it again: python -m "
            f"sightline.promptset reference --set {prompt_set.name} --model <model> --replace"
        )
    first, second, third = (Answers.from_dict(run) for run in held)
    return first, second, third


async def _host_command(args: argparse.Namespace, paths: DataPaths) -> int:
    settings = get_settings()
    endpoint = args.endpoint or settings.ollama_base_url
    if not endpoint:
        raise PromptSetError("Name the model host with --endpoint or OLLAMA_BASE_URL.")
    prompt_set = load_set(args.set_name, paths, guidance=args.guidance)
    rows = args.rows
    prompt_set.chosen(rows)  # an unknown row is refused before anything else
    reference = read_reference(paths, prompt_set) if args.command == "run" else None
    if args.command == "reference" and not args.replace and _reference_file(paths, prompt_set):
        read_reference(paths, prompt_set)  # one this could not merge into is refused before a call
    paths.ensure_writable()
    busy = active_runs(paths)
    if busy:
        raise PromptSetError(
            f"{busy} Sightline run(s) are active or waiting. The set is not run beside them: it "
            "would share the model host, and both would be measured slower than they are."
        )
    runs = REFERENCE_RUNS if args.command == "reference" else 1
    print(
        f"{prompt_set.name} set: {prompt_set.calls(rows)} calls a run at most, {runs} run(s).",
        file=sys.stderr,
        flush=True,
    )
    async with OllamaClient(
        endpoint,
        concurrency=1,
        context_tokens=args.num_ctx or settings.ollama_context_tokens,
        timeout=settings.ollama_timeout_seconds,
    ) as client:
        card = await client.card(args.model)
        digest = await client.digest(args.model)
        answered = []
        for number in range(1, runs + 1):

            def progress(done: int, total: int, calls: int, number: int = number) -> None:
                print(
                    f"{time.strftime('%H:%M:%S')} run {number}: group {done + 1} of {total} "
                    f"({calls} calls at most)",
                    file=sys.stderr,
                    flush=True,
                )

            answered.append(
                await ask_set(
                    prompt_set, client, card, model_digest=digest, rows=rows, progress=progress
                )
            )

    if args.command == "reference":
        _write_reference(paths, prompt_set, answered, replace=args.replace)
        print(f"Reference recorded: {len(answered[0].rows)} row(s), three runs.")
        return 0

    assert reference is not None
    candidate = answered[0]
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    payload = report(prompt_set, reference_runs=reference, candidate=candidate)
    text = json.dumps(payload, indent=2) + "\n"
    paths.save_text(
        *_answers_parts(prompt_set.name, f"candidate-{stamp}.json"),
        text=json.dumps(candidate.to_dict(), indent=2) + "\n",
    )
    paths.save_text(*_answers_parts(prompt_set.name, f"counts-{stamp}.json"), text=text)
    print(text if args.json else render(payload), end="" if args.json else "\n")
    return 0


def _write_reference(
    paths: DataPaths, prompt_set: PromptSet, runs: Sequence[Answers], *, replace: bool
) -> None:
    """Record three runs. A partial (``--rows``) reference merges into one made the same way.

    ``replace`` never reads the recorded file, so one in an older format can be replaced.
    """
    parts = _answers_parts(prompt_set.name, "reference.json")
    if not replace and _reference_file(paths, prompt_set):
        recorded = read_reference(paths, prompt_set)
        same = all(
            (old.set_digest, old.model, old.model_digest, old.context_tokens)
            == (new.set_digest, new.model, new.model_digest, new.context_tokens)
            for old, new in zip(recorded, runs, strict=True)
        )
        if same:
            for old, new in zip(recorded, runs, strict=True):
                # A row recorded again takes the new run's guidance with its answer (item 87).
                kept = [row for row in old.guided if row not in new.rows]
                old.rows.update(new.rows)
                old.guided = tuple(row for row in old.rows if row in {*kept, *new.guided})
            runs = recorded
        else:
            raise PromptSetError(
                "A reference made with another set, model, digest or context window is "
                "recorded. Pass --replace to record this one in its place."
            )
    payload = {"format": REFERENCE_FORMAT, "runs": [run.to_dict() for run in runs]}
    paths.save_text(*parts, text=json.dumps(payload, indent=2) + "\n")


if __name__ == "__main__":  # pragma: no cover - module entry point
    raise SystemExit(main())
