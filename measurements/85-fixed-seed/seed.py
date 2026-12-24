"""Does a fixed ``seed`` make qwen4 with thinking on repeat its answers? (roadmap item 85)

    uv run python measurements/85-fixed-seed/seed.py selftest
    uv run python measurements/85-fixed-seed/seed.py plan [--recorded <item 68's calls.jsonl>]
    uv run python measurements/85-fixed-seed/seed.py before <item 68's calls.jsonl>
    uv run python measurements/85-fixed-seed/seed.py run --endpoint <host> --out DIR/calls.jsonl \
        [--minutes N] [--stop-file PATH]              # repeat until it prints "complete"
    uv run python measurements/85-fixed-seed/seed.py report DIR/calls.jsonl \
        --json measurements/85-fixed-seed/counts.json

WHAT IS ASKED. Item 68's 240 thinking-on requests, built by its own ``plan`` over the SYNTHETIC
sample course: 16 rows, 15 passages each. ``plan --recorded`` checks them, by hash, against the
requests item 68 sent. Nothing reaches Canvas, and nothing is written but ``--out`` and ``--json``.

THE TWO STATES. Items 82 and 84 found that a request with no seed already repeats exactly while the
host resumes from the same number of cached prompt tokens, and stops repeating when that number
changes. Back-to-back repeats alone would therefore say nothing about a seed. So each condition is
run in both states: ``cold``, after other prompts, where the host resumes from a few leading
tokens; and ``warm``, straight after the same prompt, where it resumes from the prompt's end. Each
answer reports the number (``prompt_eval_cached_count``), and the report goes by that number and
not by the state that was intended.

THE RUNS, by two rows (30 questions) at a time, so that a prompt's cold run finds it gone from the
host's cache:

* unseeded 1 (cold) and 2 (warm), question by question; seeded 1 (cold) and 2 (warm) likewise;
  unseeded 3 (cold); seeded 3 (cold). The seeded runs send ``options.seed`` = ``SEEDS[0]``.
* ``other`` (warm): ``SEEDS[1]`` on every fifth question, straight after its seeded 3. It is read
  beside seeded 2, the same state with the first seed.
* ``hot`` runs, on every tenth question, at temperature 1 instead of the shipped 0: the first seed
  three times (cold, warm, warm), then the second seed (warm). They show whether the host honours
  a seed at all where it samples, which temperature 0 may not let it.

THE RULE, written before any call was made. Pinning the seed is a READY build item if all hold:

1. *It repeats.* Of the questions whose three unseeded answers are not identical (``content``, byte
   for byte), at least 95 % have three identical seeded answers.
2. *It loses nothing.* No seeded run verifies fewer quotes than the lowest unseeded run.

Otherwise the item is closed. Whether the seed is honoured is reported beside it, and explains the
outcome; it does not decide it.

WHAT IS COMPARED. ``content`` byte for byte; ``content`` and ``thinking`` byte for byte; and the
verified quotes, as (passage, span) through the shipped parser and quote check. A quote is *lost*
when the other run has no overlapping quote in the same passage (items 33 and 68).

The per-call cache (``--out``) holds the answers and stays out of the repository. The report holds
counts and row codes.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import hashlib
import importlib.util
import json
import sys
import time
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Any

from sightline.acquire.bundle import load_bundle
from sightline.extract.base import Corpus
from sightline.extract.runner import RowExtractor, prompt_for, thinking_for
from sightline.extract.schema import SchemaViolation, parse_response, response_schema
from sightline.llm.client import OllamaClient
from sightline.logging import configure_logging
from sightline.promptset.core import Span, compare, score_self_test

MODEL = "qwen4:35b-a3b-q4_K_M"
NUM_CTX = 32768
SEEDS = (85, 1_000_003)
ROWS = 16
GROUP = 30
CACHED = "prompt_eval_cached_count"
UNSEEDED, SEEDED = (("unseeded", 1), ("unseeded", 2), ("unseeded", 3)), (
    ("seeded", 1),
    ("seeded", 2),
    ("seeded", 3),
)


def item_68() -> Any:
    path = Path(__file__).resolve().parents[1] / "68-thinking-off" / "measure.py"
    spec = importlib.util.spec_from_file_location("measure_68", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["measure_68"] = module
    spec.loader.exec_module(module)
    return module


# -- the questions and the runs -----------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Question:
    number: int
    row: str
    extractor: RowExtractor
    passage: Any


@dataclasses.dataclass(frozen=True)
class Ask:
    """One call: a question under one condition. ``seed`` ``None`` sends no seed."""

    question: Question
    condition: str
    run: int
    seed: int | None
    temperature: float = 0.0

    @property
    def options(self) -> dict[str, int] | None:
        return None if self.seed is None else {"seed": self.seed}


def questions() -> list[Question]:
    m68 = item_68()
    document = load_bundle(m68.BUNDLE)
    asked = []
    for row in m68.plan(document)[0][:ROWS]:
        extractor = RowExtractor(row.request)
        for passage in Corpus(document, extractor).passages():
            asked.append(Question(len(asked), row.key, extractor, passage))
    return asked


def schedule(asked: list[Question]) -> list[Ask]:
    """Every call in the order it is made. See THE RUNS."""
    one, two = SEEDS
    calls: list[Ask] = []
    for start in range(0, len(asked), GROUP):
        group = asked[start : start + GROUP]
        for q in group:
            calls += [Ask(q, "unseeded", 1, None), Ask(q, "unseeded", 2, None)]
        for q in group:
            calls += [Ask(q, "seeded", 1, one), Ask(q, "seeded", 2, one)]
        for q in group:
            calls.append(Ask(q, "unseeded", 3, None))
        for q in group:
            calls.append(Ask(q, "seeded", 3, one))
            if q.number % 5 == 0:
                calls.append(Ask(q, "other", 1, two))
        for q in group:
            if q.number % 10 == 5:
                calls += [Ask(q, "hot", run, one, 1.0) for run in (1, 2, 3)]
                calls.append(Ask(q, "hot-other", 1, two, 1.0))
    return calls


def key_of(ask: Ask, digest: str) -> str:
    q = ask.question
    messages = prompt_for(q.extractor, q.passage, ask=q.extractor.ask)
    sent = [ask.condition, ask.run, ask.seed, ask.temperature, q.number, q.row, digest, messages]
    return hashlib.sha256(json.dumps(sent, sort_keys=True).encode()).hexdigest()


def payload_68(q: Question) -> str:
    """The hash item 68 kept of this question's thinking-on request."""
    payload = {
        "model": MODEL,
        "messages": [dict(m) for m in prompt_for(q.extractor, q.passage, ask=q.extractor.ask)],
        "stream": False,
        "options": {"temperature": 0.0, "num_ctx": NUM_CTX},
        "think": True,
        "format": response_schema(q.extractor.checks),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def recorded_68(path: Path) -> dict[str, set[str]]:
    held: dict[str, set[str]] = {}
    for line in path.read_text().splitlines():
        row, pin, _run, digest = json.loads(line)["key"].rsplit(":", 3)
        if pin == "on":
            held.setdefault(row, set()).add(digest)
    return held


# -- the calls ----------------------------------------------------------------------------------


class Host(OllamaClient):
    """The shipped client, keeping the last request's options and the last answer's figures."""

    sent: dict = {}
    figures: dict = {}

    async def _request(self, method, path, **kw):
        if path == "/api/chat":
            self.sent = dict(kw["payload"]["options"])
        body = await super()._request(method, path, **kw)
        if path == "/api/chat" and isinstance(body, dict):
            self.figures = {
                k: v for k, v in body.items() if isinstance(v, int) and not isinstance(v, bool)
            }
        return body


def read(q: Question, content: str) -> dict:
    try:
        findings = parse_response(content, checks=q.extractor.checks)
    except SchemaViolation:
        return {"spans": [], "discarded": 0, "failed": 1}
    found = [q.extractor.accept(finding, q.passage) for finding in findings]
    spans = sorted([m.start, m.end] for m in found if m is not None)
    return {"spans": spans, "discarded": len(found) - len(spans), "failed": 0}


def load(path: Path) -> dict[str, dict]:
    if not path.is_file():
        return {}
    return {r["key"]: r for r in map(json.loads, path.read_text().splitlines())}


async def run(args) -> int:
    calls = schedule(questions())
    out, stop = Path(args.out), Path(args.stop_file) if args.stop_file else None
    done = load(out)
    end = time.monotonic() + args.minutes * 60
    new = 0
    async with Host(args.endpoint, concurrency=1, context_tokens=NUM_CTX, timeout=900.0) as client:
        card = await client.card(MODEL)
        digest = await client.digest(MODEL) or "none"
        with out.open("a", encoding="utf-8") as handle:
            for place, ask in enumerate(calls):
                key = key_of(ask, digest)
                if key in done:
                    continue
                if time.monotonic() > end or (stop is not None and stop.exists()):
                    print(f"stopped between calls at {place} of {len(calls)}, {new} new")
                    return 3
                q = ask.question
                started = time.perf_counter()
                answer = await client.chat(
                    card,
                    prompt_for(q.extractor, q.passage, ask=q.extractor.ask),
                    thinking=thinking_for(card),
                    operation="measure.85",
                    temperature=ask.temperature,
                    options=ask.options,
                    response_format=response_schema(q.extractor.checks),
                )
                wall = round((time.perf_counter() - started) * 1000)
                want = {"temperature": ask.temperature, "num_ctx": NUM_CTX, **(ask.options or {})}
                if client.sent != want:
                    raise SystemExit(f"sent {client.sent}, meant {want}")
                record = {
                    "key": key,
                    "digest": digest,
                    "condition": ask.condition,
                    "run": ask.run,
                    "question": q.number,
                    "row": q.row,
                    "content": answer.content,
                    "thinking": answer.thinking or "",
                    "done": answer.done_reason,
                    "wall_ms": wall,
                    "host": client.figures,
                    "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    **read(q, answer.content),
                }
                done[key] = record
                handle.write(json.dumps(record) + "\n")
                handle.flush()
                new += 1
    print(f"complete, {new} new")
    return 0


# -- the report ---------------------------------------------------------------------------------


def spans_of(records: list[dict]) -> list[Span]:
    return [Span(str(r["question"]), *span) for r in records for span in r["spans"]]


def cost(records: list[dict]) -> dict:
    def total(name: str) -> int:
        return sum(r["host"].get(name, 0) for r in records)

    return {
        "calls": len(records),
        "quotes": sum(len(r["spans"]) for r in records),
        "discarded": sum(r["discarded"] for r in records),
        "failed": sum(r["failed"] for r in records),
        "not_finished": sum(r["done"] != "stop" for r in records),
        "completion_tokens": total("eval_count"),
        "host_seconds": round((total("prompt_eval_duration") + total("eval_duration")) / 1e9),
        "cached_tokens": dict(
            sorted(Counter(str(r["host"].get(CACHED)) for r in records).most_common(4))
        ),
    }


def same(records: list[dict]) -> dict[str, bool]:
    """Whether every one of these answers to one question is the same, three ways."""
    return {
        "content": len({r["content"] for r in records}) == 1,
        "content_and_thinking": len({(r["content"], r["thinking"]) for r in records}) == 1,
        "quotes": len({json.dumps(r["spans"]) for r in records}) == 1,
    }


def agreement(groups: list[list[dict]]) -> dict[str, int]:
    entry = {"questions": len(groups), "content": 0, "content_and_thinking": 0, "quotes": 0}
    for group in groups:
        for name, held in same(group).items():
            entry[name] += held
    return entry


def pair(one: dict[int, dict], two: dict[int, dict]) -> dict:
    """Two runs over the questions both have: agreement, apart by whether the host resumed from
    the same number of prompt tokens in both, and the quotes each loses of the other's."""
    both = sorted(one.keys() & two.keys())
    pairs = [[one[n], two[n]] for n in both]
    entry: dict = {}
    for name, wanted in (("same_cached", True), ("other_cached", False)):
        some = [p for p in pairs if (p[0]["host"][CACHED] == p[1]["host"][CACHED]) is wanted]
        entry[name] = agreement(some)
    a, b = spans_of([p[0] for p in pairs]), spans_of([p[1] for p in pairs])
    entry["lost_by_second"] = [compare(a, b)["lost"], len(a)]
    entry["lost_by_first"] = [compare(b, a)["lost"], len(b)]
    return entry


def judge(runs: dict[tuple[str, int], dict[int, dict]]) -> dict:
    """THE RULE, over the questions all six runs answered."""
    six = [runs.get(name, {}) for name in (*UNSEEDED, *SEEDED)]
    whole = sorted(set.intersection(*(set(r) for r in six)))
    plain = {n: [runs[name][n] for name in UNSEEDED] for n in whole}
    fixed = {n: [runs[name][n] for name in SEEDED] for n in whole}
    differ = [n for n in whole if not same(plain[n])["content"]]
    repaired = sum(same(fixed[n])["content"] for n in differ)
    quotes = {
        name: [sum(len(runs[key][n]["spans"]) for n in whole) for key in keys]
        for name, keys in (("unseeded", UNSEEDED), ("seeded", SEEDED))
    }
    repeats = bool(differ) and repaired >= 0.95 * len(differ)
    keeps = bool(whole) and min(quotes["seeded"]) >= min(quotes["unseeded"])
    return {
        "questions": len(whole),
        "three_identical": {
            "unseeded": agreement(list(plain.values())),
            "seeded": agreement(list(fixed.values())),
        },
        "unseeded_differ": len(differ),
        "of_those_seeded_identical": repaired,
        "quotes": quotes,
        "repeats": repeats,
        "loses_nothing": keeps,
        "build": repeats and keeps,
    }


def assess(records: list[dict]) -> dict:
    runs: dict[tuple[str, int], dict[int, dict]] = {}
    for r in records:
        runs.setdefault((r["condition"], r["run"]), {})[r["question"]] = r

    def beside(a: tuple[str, int], b: tuple[str, int]) -> dict:
        return pair(runs.get(a, {}), runs.get(b, {}))

    entry = {
        "runs": {f"{c}_{n}": cost(list(some.values())) for (c, n), some in sorted(runs.items())},
        "rule": judge(runs),
        "within": {
            f"{a[0]}_{a[1]}_and_{b[1]}": beside(a, b)
            for three in (UNSEEDED, SEEDED)
            for a, b in combinations(three, 2)
        },
        "seeded_against_unseeded": {
            f"run_{n}": beside(("unseeded", n), ("seeded", n)) for n in (1, 2, 3)
        },
        "temperature_0": {
            "another_seed_same_state": beside(("seeded", 2), ("other", 1)),
        },
        "temperature_1": {
            "same_seed_same_state": beside(("hot", 2), ("hot", 3)),
            "another_seed_same_state": beside(("hot", 3), ("hot-other", 1)),
            "same_seed_other_state": beside(("hot", 1), ("hot", 2)),
        },
    }
    rows = {}
    for row in dict.fromkeys(r["row"] for r in sorted(records, key=lambda r: r["question"])):
        mine = {k: {n: r for n, r in v.items() if r["row"] == row} for k, v in runs.items()}
        verdict = judge(mine)
        rows[row] = {k: verdict[k] for k in ("questions", "three_identical", "quotes")}
    return {**entry, "rows": rows}


def report(args) -> int:
    records = list(load(Path(args.calls)).values())
    digests = {r["digest"] for r in records}
    if len(digests) != 1:
        raise SystemExit(f"{len(digests)} model digests in one cache")
    entry = {
        "item": 85,
        "model": MODEL,
        "digest": digests.pop(),
        "num_ctx": NUM_CTX,
        "seeds": list(SEEDS),
        "first": min(r["at"] for r in records),
        "last": max(r["at"] for r in records),
        **assess(records),
    }
    text = json.dumps(entry, indent=1) + "\n"
    if args.json:
        Path(args.json).write_text(text)
    print(text)
    return 0


def before(args) -> int:
    """Item 68's own repeats, from its call cache: its two runs of each request it holds twice,
    apart by whether the host resumed from the same number of prompt tokens."""
    held: dict[tuple[str, str, str], list[dict]] = {}
    for line in Path(args.recorded).read_text().splitlines():
        entry = json.loads(line)
        row, pin, _run, digest = entry["key"].rsplit(":", 3)
        held.setdefault((pin, row, digest), []).append(entry["body"])
    counts: Counter = Counter()
    for (pin, _row, _digest), bodies in held.items():
        if len(bodies) != 2:
            continue
        (a, b), told = bodies, "same" if bodies[0][CACHED] == bodies[1][CACHED] else "other"
        name = f"{pin}, {told} cached tokens"
        counts[f"{name}: requests"] += 1
        alike = a["message"]["content"] == b["message"]["content"]
        counts[f"{name}: same content"] += alike
        thought = a["message"].get("thinking") == b["message"].get("thinking")
        counts[f"{name}: same content and thinking"] += alike and thought
    print(json.dumps(counts, indent=1))
    return 0


# -- the self-test ------------------------------------------------------------------------------


def made(condition: str, run: int, question: int, answer: str, cached: int, quotes: int) -> dict:
    return {
        "condition": condition,
        "run": run,
        "question": question,
        "row": "r",
        "content": answer,
        "thinking": answer,
        "spans": [[i * 10, i * 10 + 5] for i in range(quotes)],
        "discarded": 0,
        "failed": 0,
        "done": "stop",
        "host": {CACHED: cached},
    }


def self_test() -> None:
    failed = [f"score: {name}" for name in score_self_test()]

    def check(name: str, held: bool) -> None:
        if not held:
            failed.append(name)

    def world(unseeded, seeded, quotes=(2, 2)) -> dict:
        """Three runs a condition over 20 questions; each answer is ``f(run, question)``."""
        return assess(
            [
                made(condition, r, q, f(r, q), 9 if r != 2 else 400, count)
                for condition, f, count in (
                    ("unseeded", unseeded, quotes[0]),
                    ("seeded", seeded, quotes[1]),
                )
                for r in (1, 2, 3)
                for q in range(20)
            ]
        )

    def steady(r, q):
        return f"answer {q}"

    def by_state(r, q):
        return f"answer {q} {r == 2}"

    works = world(by_state, steady)["rule"]
    check("a seed that repairs every question is built", works["build"])
    check("and is counted", works["unseeded_differ"] == works["of_those_seeded_identical"] == 20)
    inert = world(by_state, by_state)
    check("a seed that changes nothing is not built", not inert["rule"]["build"])
    check("nothing to repair is not built", not world(steady, steady)["rule"]["build"])
    check(
        "a seed that loses quotes is not built",
        not world(by_state, steady, (2, 1))["rule"]["build"],
    )
    partly = world(by_state, lambda r, q: steady(r, q) if q < 18 else by_state(r, q))["rule"]
    check("18 of 20 repaired is not enough", not partly["build"])
    within = inert["within"]["unseeded_1_and_2"]
    check("the states are told apart", within["other_cached"]["questions"] == 20)
    check("and differ there", within["other_cached"]["content"] == 0)
    again = inert["within"]["unseeded_1_and_3"]
    check("the same state agrees", again["same_cached"]["content"] == 20)
    one, two = made("a", 1, 0, "x", 9, 1), made("a", 2, 0, "x", 9, 1)
    check("the same answer is the same", all(same([one, two]).values()))
    thought = same([one, two | {"thinking": "y"}])
    check("thinking alone", thought["content"] and not thought["content_and_thinking"])
    check("quotes alone", not same([one, two | {"spans": []}])["quotes"])

    asked = [Question(n, "r", None, None) for n in range(240)]
    calls = schedule(asked)
    count = Counter((a.condition, a.run) for a in calls)
    check("six whole runs", all(count[name] == 240 for name in (*UNSEEDED, *SEEDED)))
    check("48 with another seed", count["other", 1] == 48)
    check("24 questions hot", count["hot", 1] == count["hot-other", 1] == 24)
    check(
        "unseeded sends none", all((a.seed is None) == (a.condition == "unseeded") for a in calls)
    )
    for before, now in zip(calls, calls[1:], strict=False):
        warm = (now.condition, now.run) in {
            ("unseeded", 2),
            ("seeded", 2),
            ("other", 1),
            ("hot", 2),
            ("hot", 3),
            ("hot-other", 1),
        }
        if warm != (before.question == now.question):
            failed.append(f"state of {now.condition} {now.run}")
            break
    if failed:
        raise SystemExit(f"self-test failed: {failed}")


def plan(args) -> int:
    asked = questions()
    print(
        f"{len(asked)} questions, {len({q.row for q in asked})} rows, {len(schedule(asked))} calls"
    )
    if args.recorded:
        held = recorded_68(Path(args.recorded))
        there = [q for q in asked if q.row in held]
        match = sum(payload_68(q) in held[q.row] for q in there)
        print(f"{match} of {len(there)} are requests item 68 recorded; {len(asked) - len(there)}")
        print("more are on rows its cache does not hold")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("selftest")
    commands.add_parser("plan").add_argument("--recorded")
    commands.add_parser("before").add_argument("recorded")
    command = commands.add_parser("run")
    command.add_argument("--endpoint", required=True)
    command.add_argument("--out", required=True)
    command.add_argument("--minutes", type=float, default=8.0)
    command.add_argument("--stop-file", help="stop between calls once this file exists")
    command = commands.add_parser("report")
    command.add_argument("calls")
    command.add_argument("--json")
    args = parser.parse_args()
    configure_logging(level="ERROR", fmt="json", stream=sys.stderr)
    self_test()
    if args.command == "selftest":
        print("self-test passed")
        return 0
    if args.command == "plan":
        return plan(args)
    if args.command == "before":
        return before(args)
    return asyncio.run(run(args)) if args.command == "run" else report(args)


if __name__ == "__main__":
    raise SystemExit(main())
