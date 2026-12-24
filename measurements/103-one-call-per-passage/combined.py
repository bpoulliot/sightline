"""Every row's question about one passage in one call, against one call per row (item 103).

Run inside an image built from this branch (the image carries no ``measurements/``, so this file is
read on stdin). ``run`` needs ``OLLAMA_BASE_URL`` and a writable ``/out``; the app's data volume is
mounted read-only, and nothing is ever written to it:

    docker run --rm -i ... sightline-item103:dev python - selftest < combined.py
    docker run --rm -i ... sightline-item103:dev python - plan --set pilot < combined.py
    docker run --rm -i ... sightline-item103:dev python - run --set pilot --arm rows --run 1 \
        --model <model> --minutes 45 < combined.py
    docker run --rm -i ... sightline-item103:dev python - report --model <model> < combined.py

WHAT IS COMPARED. A *pair* is one routed row and one passage of a frozen prompt set (item 89).

* ``rows`` is the reference, run twice: the shipped prompt for each pair, one call each. The
  self-test captures what the shipped row pass sends and requires this file's request to equal it.
* ``scoped`` is the candidate a build would send: one call per passage and pack, holding the
  question of every row whose scope (item 100) holds the passage.
* ``pack`` is the same call holding every routed row of the RSI pack, scope or no scope. The pilot
  set's passages fall in few RSI scopes, so this arm is where most RSI rows are measured at all.

THE PAIRS. *Pilot:* a passage's scope is worked out in its whole cached course, as the batch does.
*Synthetic:* the set's courses have no modules, so an invented page is taken to sit at every scope
position, the widest call a build would send; a row the set expects a quote from is always in it.
Only pairs the set defines are scored; what a combined call quotes for any other row on a synthetic
passage has no reference and is counted apart. Identical text within a document is asked once (item
81). A call that would hold one row is the shipped call already: it is not made, and is counted
from reference run 1.

THE RULE, fixed before any answer was read (item 87's). Per row, over the pairs a combined call
held: it holds when the combined call loses no more of reference run 1's quotes than run 2 loses of
run 1's, **and** no more of run 2's than run 1 loses of run 2's. A row whose reference runs hold no
quote is *not measurable*. THE CONTROL, added after the two reference runs were found to differ: a
third per-row run judged by the same rule in the combined call's place (``*_control``). The rows it
fails are the rows the rule fails when nothing changed. Kept, lost and gained are
``sightline.promptset.core.compare``.

SELF-TEST, BOTH DIRECTIONS, before any call and before any report (:func:`self_test`): a combined
answer equal to the per-row answers loses nothing and every row holds; dropping, misplacing or
inventing one row's quotes, or leaving its key out, fails that row and no other.

WHAT IS KEPT. ``/out/calls-<model digest>.jsonl``, one line per call, resumed by a hash of the exact
request: spans, counts, times. Never a quote, a title or an artifact id. The report is checked for
counts only before it is printed.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

from sightline.config import get_settings
from sightline.extract.base import prompt_for
from sightline.extract.runner import GUIDANCE_LABEL, RowExtractor, answer_request, thinking_for
from sightline.extract.schema import SchemaViolation, load_json, parse_response, response_schema
from sightline.extract.scope import Placement
from sightline.llm.client import ChatResult, OllamaClient
from sightline.llm.errors import ModelHostTimeoutError, ModelResponseError
from sightline.llm.selection import ModelCard
from sightline.logging import configure_logging
from sightline.promptset import pilot, synthetic
from sightline.promptset.core import (
    PACKS,
    Span,
    ask_of,
    compare,
    routed_requests,
    row_key,
    score_self_test,
)
from sightline.rubric.shipped import shipped_pack

FORMAT = "sightline-103/1"
RSI = PACKS[0]
SETS = ("synthetic", "pilot")
ARMS = ("rows", "scoped", "pack")
OUT = Path("/out")


# -- the pairs ----------------------------------------------------------------------------------


def scopes() -> dict:
    return {
        row_key(pack, item.code): item.scope
        for pack in PACKS
        for item in shipped_pack(pack).rendered_criteria()
    }


def holds_synthetic(scope, kind: str) -> bool:
    return scope is None or kind in scope.kinds or (kind == "page" and bool(scope.positions))


class Plan:
    """One set's passages and which rows each combined call holds.

    ``label`` names a passage by its place in the set (``p01``), so nothing kept carries an id.
    ``scored`` is every (row, label) pair with a reference; ``calls[arm]`` lists
    ``(label, pack, rows)``.
    """

    def __init__(self, name: str) -> None:
        self.name = name
        self.requests = routed_requests()
        self.extractors = {row: RowExtractor(request) for row, request in self.requests.items()}
        scope = scopes()
        rows = list(self.requests)
        self.passages: dict[str, object] = {}
        self.scored: set[tuple[str, str]] = set()
        self.expected: dict[str, list[Span]] | None = None
        within: dict[str, dict[str, set[str]]] = {arm: defaultdict(set) for arm in ARMS[1:]}
        if name == "synthetic":
            found = synthetic.load()
            label_of = {key: f"p{n:02d}" for n, key in enumerate(found.passages, start=1)}
            self.passages = {label_of[key]: item for key, item in found.passages.items()}
            for group in found.groups:
                for index in group.documents:
                    for (document, _), keys in found.placed.items():
                        if document == index:
                            self.scored |= {(r, label_of[k]) for r in group.rows for k in keys}
            self.expected = {
                row: [Span(label_of[s.passage], s.start, s.end) for s in spans]
                for row, spans in (found.expected or {}).items()
            }
            quoted = {(row, s.passage) for row, spans in self.expected.items() for s in spans}
            for label, passage in self.passages.items():
                packs = {row.split(":")[0] for row, at in self.scored if at == label}
                kind = passage.artifact.kind.value
                within["scoped"][label] = {
                    row
                    for row in rows
                    if row.split(":")[0] in packs
                    and ((row, label) in quoted or holds_synthetic(scope[row], kind))
                }
        else:
            paths = get_settings().paths
            found = pilot.load(paths)
            payload = json.loads(paths.resolve(*pilot.SET_PARTS).read_text(encoding="utf-8"))
            for index, course in enumerate(payload["courses"]):
                whole = pilot._document(paths, course["file"])
                placement = Placement(whole)
                artifacts = {item.id: item for item in whole.artifacts()}
                texts: set[str] = set()
                for entry in course["artifacts"]:
                    item = artifacts[entry["id"]]
                    held = {
                        row
                        for row in rows
                        if scope[row] is None or placement.part(item, scope[row]) is not None
                    }
                    for key in found.placed[(index, item.id)]:
                        passage = found.passages[key]
                        if passage.text in texts:
                            continue
                        texts.add(passage.text)
                        label = f"p{len(self.passages) + 1:02d}"
                        self.passages[label] = passage
                        within["scoped"][label] = held
                        within["pack"][label] = {r for r in rows if r.startswith(f"{RSI}:")}
                        self.scored |= {(r, label) for r in held | within["pack"][label]}
        self.digest = found.digest
        self.calls = {
            arm: [
                (label, pack, tuple(r for r in rows if r in held and r.startswith(f"{pack}:")))
                for label, held in within[arm].items()
                for pack in PACKS
                if any(r.startswith(f"{pack}:") for r in held)
            ]
            for arm in ARMS[1:]
        }
        # Row by row across the passages, the shipped order; one call for rows sending one prompt.
        asks: dict[str, list[str]] = {}
        for row in rows:
            asks.setdefault(ask_of(self.requests[row]), []).append(row)
        self.reference = [
            (label, tuple(r for r in same if (r, label) in self.scored))
            for same in asks.values()
            for label in self.passages
            if any((r, label) in self.scored for r in same)
        ]

    def held(self, arm: str) -> set[tuple[str, str]]:
        """The scored pairs a combined call of ``arm`` with more than one row holds."""
        return {
            (row, label)
            for label, _, rows in self.calls[arm]
            if len(rows) > 1
            for row in rows
            if (row, label) in self.scored
        }


# -- the two requests ---------------------------------------------------------------------------


def one_row(extractor: RowExtractor, passage) -> tuple[list[dict], dict]:
    return prompt_for(extractor, passage, ask=extractor.ask), response_schema(extractor.checks)


def _code(row: str) -> str:
    return row.split(":", 1)[1]


def many_rows(plan: Plan, rows: tuple[str, ...], passage) -> tuple[list[dict], dict]:
    """The combined request: the shipped prompt with every row's own words, answers keyed by row.

    Nothing a row's own prompt says is left out: its text, its expectations (each distinct wording
    once, with the criteria it is for), its question checks and its switched-on guidance.
    """
    blocks, expects = [], {}
    for row in rows:
        request = plan.requests[row]
        code = _code(row)
        expects.setdefault(request.expects, []).append(code)
        block = f"Criterion {code}:\n    “{request.text}”"
        if request.checks:
            listed = "\n".join(f"    {key}: {question}" for key, question in request.checks)
            block += (
                f"\nThese narrower questions belong to criterion {code}:\n{listed}\n"
                "A passage that answers one of them bears on the criterion. For each quote under "
                f'criterion {code}, list in "checks" the letter of every one of these questions '
                "the quoted passage itself answers, and an empty list if it answers none of them."
            )
        if request.guidance:
            block += f"\n{GUIDANCE_LABEL}\n" + "\n".join(f"- {line}" for line in request.guidance)
        blocks.append(block)
    ask = (
        f"This course is being read against {len(rows)} criteria:\n\n"
        + "\n\n".join(blocks)
        + "\n\nTake each criterion in turn, as if it were the only one asked. For each, find every "
        "passage in the document above that bears on that criterion — a passage a reviewer would "
        "point at when deciding it. Quote the passage itself. A passage that bears on several "
        "criteria is quoted under each of them.\n\n"
        + "\n\n".join(
            f"For criteria {', '.join(codes)}: {words}" for words, codes in expects.items()
        )
        + "\n\nAnswer with one JSON object holding one key per criterion, exactly these: "
        + ", ".join(f'"{_code(row)}"' for row in rows)
        + '. Under each key put {"findings": [...]} for that criterion alone.'
    )
    messages = prompt_for(plan.extractors[rows[0]], passage, ask=ask)
    before = 'If this one contains none, return {"findings": []}.'
    after = 'Where this one contains none for a criterion, give that criterion {"findings": []}.'
    if messages[1]["content"].count(before) != 1:
        raise SystemExit("the shipped rules changed; the combined prompt no longer fits them")
    messages[1]["content"] = messages[1]["content"].replace(before, after)
    schema = {
        "type": "object",
        "properties": {_code(r): response_schema(plan.extractors[r].checks) for r in rows},
        "required": [_code(r) for r in rows],
        "additionalProperties": False,
    }
    return messages, schema


# -- one call -----------------------------------------------------------------------------------


def _located(extractor: RowExtractor, content: str, passage, label: str) -> dict:
    """One row's answer, parsed and verified as the row pass does it. Spans, never text."""
    try:
        returned = parse_response(content, checks=extractor.checks)
    except SchemaViolation:
        return {"spans": [], "discarded": 0, "failed": 1}
    matches = [extractor.accept(finding, passage) for finding in returned]
    return {
        "spans": [[label, m.start, m.end] for m in matches if m is not None],
        "discarded": sum(m is None for m in matches),
        "failed": 0,
    }


def read_many(plan: Plan, rows: tuple[str, ...], content: str, label: str) -> dict:
    """A combined answer by row. A row whose own part does not parse fails alone, as it would in a
    call of its own; an answer that is not an object of exactly the rows' keys fails every row."""
    failed = {row: {"spans": [], "discarded": 0, "failed": 1} for row in rows}
    try:
        payload = load_json(content)
    except SchemaViolation:
        return failed
    codes = {_code(row): row for row in rows}
    if not isinstance(payload, dict) or set(payload) - set(codes):
        return failed
    return failed | {
        codes[code]: _located(
            plan.extractors[codes[code]], json.dumps(part), plan.passages[label], label
        )
        for code, part in payload.items()
    }


async def ask(client, card, plan: Plan, arm: str, label: str, rows: tuple[str, ...]) -> dict:
    passage = plan.passages[label]
    single = arm == "rows"
    messages, schema = (
        one_row(plan.extractors[rows[0]], passage) if single else many_rows(plan, rows, passage)
    )
    record = {"prompt_tokens": 0, "completion_tokens": 0, "host_ms": 0, "done": "timeout"}
    started = time.perf_counter()
    try:
        done = await client.chat(
            card,
            messages,
            thinking=thinking_for(card),
            operation=f"measure.103.{arm}",
            response_format=schema,
        )
    except (ModelHostTimeoutError, ModelResponseError) as exc:
        if single:
            raise
        # A combined call that never finishes is a result of this arm, not of the host.
        record["done"] = type(exc).__name__
        answers = {row: {"spans": [], "discarded": 0, "failed": 1} for row in rows}
    else:
        record = {
            "prompt_tokens": done.prompt_tokens or 0,
            "completion_tokens": done.completion_tokens or 0,
            "host_ms": round(done.total_duration_ms or 0),
            "done": done.done_reason or "none",
        }
        if single:
            found = _located(plan.extractors[rows[0]], done.content, passage, label)
            answers = dict.fromkeys(rows, found)
        else:
            answers = read_many(plan, rows, done.content, label)
    record["wall_ms"] = round((time.perf_counter() - started) * 1000)
    return {**record, "rows": answers}


def key_of(plan: Plan, arm: str, run: int, label: str, rows: tuple[str, ...], model: str) -> str:
    passage = plan.passages[label]
    sent = (
        one_row(plan.extractors[rows[0]], passage)
        if arm == "rows"
        else many_rows(plan, rows, passage)
    )
    payload = json.dumps([plan.name, arm, run, label, rows, model, sent], sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()


def todo(plan: Plan, arm: str) -> list[tuple[str, tuple[str, ...]]]:
    if arm == "rows":
        return plan.reference
    return [(label, rows) for label, _, rows in plan.calls[arm] if len(rows) > 1]


# -- the report ---------------------------------------------------------------------------------


def spans_of(plan: Plan, records: list[dict]) -> dict[tuple[str, str], list[Span]]:
    found = {}
    for record in records:
        for row, answer in record["rows"].items():
            found[(row, record["passage"])] = [Span.from_list(s) for s in answer["spans"]]
    return found


def only(spans: dict, row: str, pairs: set) -> list[Span]:
    return [
        s for (r, label), found in spans.items() if r == row and (r, label) in pairs for s in found
    ]


def judge(noise_12: dict, noise_21: dict, against_1: dict, against_2: dict) -> str:
    """The rule in the module docstring."""
    if not against_1["reference"] and not against_2["reference"]:
        return "not measurable"
    holds = against_1["lost"] <= noise_12["lost"] and against_2["lost"] <= noise_21["lost"]
    return "holds" if holds else "loses"


def score(plan: Plan, arm: str, first: list, second: list, candidate: list) -> dict:
    """One combined run against the two reference runs, per row and in total."""
    pairs = plan.held(arm)
    one, two, many = (spans_of(plan, records) for records in (first, second, candidate))
    for name, found in (("run 1", one), ("run 2", two), ("the combined run", many)):
        missing = pairs - set(found)
        if missing:
            raise SystemExit(f"{plan.name} {arm}: {name} has no answer for {len(missing)} pairs")
    marks = {
        (row, r["passage"]): (a["discarded"], a["failed"])
        for r in candidate
        for row, a in r["rows"].items()
    }
    rows = {}
    for row in [r for r in plan.requests if any(r == p[0] for p in pairs)]:
        a, b, c = (only(found, row, pairs) for found in (one, two, many))
        n12, n21, v1, v2 = compare(a, b), compare(b, a), compare(a, c), compare(b, c)
        mine = [marks[p] for p in pairs if p[0] == row]
        rows[row] = {
            "pairs": len(mine),
            "reference_1": len(a),
            "reference_2": len(b),
            "combined": len(c),
            "kept_1": v1["kept"],
            "lost_1": v1["lost"],
            "gained_1": v1["gained"],
            "kept_2": v2["kept"],
            "lost_2": v2["lost"],
            "gained_2": v2["gained"],
            "noise_lost_1": n12["lost"],
            "noise_lost_2": n21["lost"],
            "noise_gained_1": n12["gained"],
            "discarded": sum(m[0] for m in mine),
            "failed": sum(m[1] for m in mine),
            # Pairs run 1 quoted from, and those the combined call (then run 2) quoted nothing in.
            "pairs_quoted_1": len(at := {s.passage for s in a}),
            "pairs_emptied": len(at - {s.passage for s in c}),
            "noise_pairs_emptied": len(at - {s.passage for s in b}),
            "outcome": judge(n12, n21, v1, v2),
        }
        if plan.expected is not None:
            want = [s for s in plan.expected.get(row, []) if (row, s.passage) in pairs]
            rows[row] |= {
                "expected": len(want),
                "expected_lost_1": compare(want, a)["lost"],
                "expected_lost_2": compare(want, b)["lost"],
                "expected_lost_combined": compare(want, c)["lost"],
            }
    figures = [k for k in next(iter(rows.values())) if k != "outcome"]
    totals = {name: sum(entry[name] for entry in rows.values()) for name in figures}
    outcomes = [entry["outcome"] for entry in rows.values()]
    totals |= {
        "rows_hold": outcomes.count("holds"),
        "rows_lose": outcomes.count("loses"),
        "rows_not_measurable": outcomes.count("not measurable"),
        "unscored_quotes": sum(len(s) for p, s in many.items() if p not in pairs),
    }
    sizes = {(row, label): len(asked) for label, _, asked in plan.calls[arm] for row in asked}
    by_size = {}
    for name, low, high in (("2_to_6", 2, 6), ("7_to_13", 7, 13), ("14_to_29", 14, 29)):
        some = {p for p in pairs if low <= sizes[p] <= high}
        held = [compare(only(one, r, some), only(many, r, some)) for r in rows]
        by_size[name] = {"pairs": len(some)} | {
            figure: sum(entry[figure] for entry in held)
            for figure in ("reference", "kept", "lost", "gained")
        }
    if sum(entry["lost"] for entry in by_size.values()) != totals["lost_1"]:
        raise SystemExit("the breakdown by call size does not add up to the total")
    return {"rows": rows, "totals": totals, "by_rows_in_call": by_size}


def cost(records: list[dict]) -> dict:
    return {
        "calls": len(records),
        "wall_s": round(sum(r["wall_ms"] for r in records) / 1000),
        "prompt_tokens": sum(r["prompt_tokens"] for r in records),
        "completion_tokens": sum(r["completion_tokens"] for r in records),
        "longest_s": round(max(r["wall_ms"] for r in records) / 1000) if records else 0,
        "not_finished": sum(r["done"] != "stop" for r in records),
    }


def costs(plan: Plan, arm: str, first: list, second: list, candidate: list) -> dict:
    """Calls and time for the pairs a combined call held, each way, and the largest call.

    A synthetic combined call also asks rows the set has no pair for, so there its cost buys more
    answers than the reference's: ``questions`` says how many each way.
    """
    pairs = plan.held(arm)

    def covering(records: list) -> list:
        return [r for r in records if any((row, r["passage"]) in pairs for row in r["rows"])]

    calls = [rows for _, _, rows in plan.calls[arm] if len(rows) > 1]
    return {
        "per_row_1": cost(covering(first)) | {"questions": len(pairs)},
        "per_row_2": cost(covering(second)) | {"questions": len(pairs)},
        "combined": cost(candidate) | {"questions": sum(len(rows) for rows in calls)},
        "most_rows_in_a_call": max(len(rows) for rows in calls),
        "one_row_calls_left_out": sum(len(rows) == 1 for _, _, rows in plan.calls[arm]),
    }


_NAME = re.compile(r"\A[A-Za-z0-9_.:/@+ -]{1,80}\Z")
_WORDS = {"outcome": {"holds", "loses", "not measurable"}, "format": {FORMAT}}


def counts_only(value, key: str = "") -> None:
    """Refuse anything but counts, row codes, arm names and the run's identity."""
    if isinstance(value, dict):
        for name, item in value.items():
            if not _NAME.match(name):
                raise SystemExit(f"counts-only: key {name!r}")
            counts_only(item, name)
    elif isinstance(value, str):
        named = key in {"model", "model_digest", "set_digest"} and _NAME.match(value)
        if not named and value not in _WORDS.get(key, ()):
            raise SystemExit(f"counts-only: a string under {key!r}")
    elif not isinstance(value, int) or isinstance(value, bool):
        raise SystemExit(f"counts-only: {type(value).__name__} under {key!r}")


# -- self-test ----------------------------------------------------------------------------------


class Host:
    """A stand-in model host: keeps every request and answers from ``reply``."""

    context_tokens = 32768

    def __init__(self, reply) -> None:
        self.reply = reply
        self.sent: list = []

    async def chat(self, card, messages, **kw):
        self.sent.append((messages, kw["response_format"], kw["thinking"]))
        return ChatResult(model=card.name, content=self.reply(kw["operation"]), done_reason="stop")


def self_test(plan: Plan) -> None:
    """Fails hard on any miss. Uses the synthetic set and no model host."""

    def check(name: str, ok: bool) -> None:
        if not ok:
            raise SystemExit(f"self-test failed: {name}")

    check("scoring", not score_self_test())
    card = ModelCard(name="fake", capabilities=("completion", "tools", "thinking"))

    # 1. The reference request is the shipped row pass's, to the byte.
    found = synthetic.load()
    shipped: set[str] = set()
    for group in found.groups:
        host = Host(lambda _: '{"findings": []}')
        for index in group.documents:
            asyncio.run(
                answer_request(
                    group.request, found.documents[index], host, card, require_usable=False
                )
            )
        shipped |= {json.dumps(sent[:2], sort_keys=True) for sent in host.sent}
    mine = {
        json.dumps(one_row(plan.extractors[rows[0]], plan.passages[label]), sort_keys=True)
        for label, rows in plan.reference
    }
    check("the reference sends the shipped requests", mine == shipped and len(mine) > 100)

    # 2. A combined answer read back through the real parser and quote check, scored both ways.
    truth: dict[tuple[str, str], list[str]] = defaultdict(list)
    for row, spans in (plan.expected or {}).items():
        for s in spans:
            truth[(row, s.passage)].append(plan.passages[s.passage].text[s.start : s.end])

    def finding(row: str, quote: str) -> dict:
        made = {"quote": quote, "location": "here"}
        return made | ({"checks": []} if plan.extractors[row].checks else {})

    def answered(rows, label, change) -> list[dict]:
        payload = {
            _code(row): {"findings": [finding(row, q) for q in truth.get((row, label), [])]}
            for row in rows
        }
        change(payload, label)
        return read_many(plan, rows, json.dumps(payload), label)

    def run(change) -> list[dict]:
        return [
            {"passage": label, "rows": answered(rows, label, change)}
            for label, rows in todo(plan, "scoped")
        ]

    singles = []
    for label, rows in plan.reference:
        body = {"findings": [finding(rows[0], q) for q in truth.get((rows[0], label), [])]}
        got = _located(plan.extractors[rows[0]], json.dumps(body), plan.passages[label], label)
        singles.append({"passage": label, "rows": dict.fromkeys(rows, got)})
    victim = f"{RSI}:2"
    code = _code(victim)
    spot = next(label for (row, label) in truth if row == victim)

    def verdicts(change) -> tuple[dict, set[str], int]:
        made = score(plan, "scoped", singles, singles, run(change))
        losing = {row for row, entry in made["rows"].items() if entry["outcome"] == "loses"}
        return made["rows"], losing, made["totals"]["unscored_quotes"]

    rows, losing, _ = verdicts(lambda payload, label: None)
    check("an equal answer empties no pair", not any(r["pairs_emptied"] for r in rows.values()))
    check("an equal answer loses nothing", not losing and all(r["kept_1"] for r in rows.values()))
    check("an equal answer gains nothing", not any(r["gained_1"] for r in rows.values()))

    def drop(payload, label):
        if label == spot and code in payload:
            payload[code]["findings"] = []

    def swap(payload, label):
        if label == spot and code in payload:
            payload["17"]["findings"] += [
                {"quote": f["quote"], "location": "here"} for f in payload[code]["findings"]
            ]
            payload[code]["findings"] = []

    def invent(payload, label):
        if label == spot and code in payload:
            for f in payload[code]["findings"]:
                f["quote"] = "Words this passage does not hold anywhere."

    def omit(payload, label):
        if label == spot:
            payload.pop(code, None)

    for name, change in (("drop", drop), ("swap", swap), ("invent", invent), ("omit", omit)):
        rows, losing, elsewhere = verdicts(change)
        check(f"{name}: only the changed row loses", losing == {victim})
        check(f"{name}: one pair is emptied", rows[victim]["pairs_emptied"] == 1)
        check(f"{name}: discards", bool(rows[victim]["discarded"]) == (name == "invent"))
        check(f"{name}: failures", bool(rows[victim]["failed"]) == (name == "omit"))
        # The set has no pair for the row the quotes moved to, so they are counted apart.
        check(f"{name}: elsewhere", (elsewhere > 0) == (name == "swap"))
    empty = next(at for row, at in sorted(plan.held("scoped")) if not truth.get((row, at)))

    def stray(payload, label):
        if label == empty:
            for part in payload.values():
                part["findings"] = [{"quote": plan.passages[label].text[:40], "location": "here"}]

    rows, losing, _ = verdicts(stray)
    check("a quote where none was is gained", any(r["gained_1"] for r in rows.values()))
    check("and is no loss", not losing)
    label, held = next((at, r) for at, r in todo(plan, "scoped") if at == spot)
    for broken in ('{"2": {"findings": [', '{"zz": {"findings": []}}', "[]"):
        part = read_many(plan, held, broken, label)
        check("a broken answer fails every row", all(a["failed"] for a in part.values()))

    # 3. Noise is allowed for, and only as much as there is.
    lost = {"reference": 5, "lost": 2}
    check("a loss within the noise holds", judge(lost, lost, lost, lost) == "holds")
    more = {"reference": 5, "lost": 3}
    check("a loss above the noise loses", judge(lost, lost, more, lost) == "loses")
    check("and against the other run", judge(lost, lost, lost, more) == "loses")
    none = {"reference": 0, "lost": 0}
    check("no reference quote is no result", judge(none, none, none, none) == "not measurable")

    # 4. The gate on what leaves.
    for bad in ({"a": "a sentence"}, {"model": "x\ny"}, {"rows": {"a “title”": 1}}, {"n": 1.5}):
        try:
            counts_only(bad)
        except SystemExit:
            continue
        raise SystemExit("self-test failed: the counts gate let text through")


# -- commands -----------------------------------------------------------------------------------


def load_calls(digest: str) -> list[dict]:
    path = OUT / f"calls-{digest[:12]}.jsonl"
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


async def run(args) -> int:
    settings = get_settings()
    plan = Plan(args.set)
    stop_at = time.monotonic() + args.minutes * 60
    async with OllamaClient(
        settings.ollama_base_url, concurrency=1, context_tokens=args.num_ctx, timeout=900.0
    ) as client:
        card = await client.card(args.model)
        digest = await client.digest(args.model) or "none"
        done = {record["key"] for record in load_calls(digest)}
        wanted = [
            (label, rows, key)
            for label, rows in todo(plan, args.arm)
            if args.only in (None, label)
            and (key := key_of(plan, args.arm, args.run, label, rows, digest)) not in done
        ]
        print(f"{args.set} {args.arm} run {args.run}: {len(wanted)} calls left", flush=True)
        with (OUT / f"calls-{digest[:12]}.jsonl").open("a", encoding="utf-8") as out:
            for number, (label, rows, key) in enumerate(wanted, start=1):
                if time.monotonic() > stop_at:
                    print(f"chunk over, {len(wanted) - number + 1} calls left", flush=True)
                    return 3
                record = await ask(client, card, plan, args.arm, label, rows)
                record |= {"key": key, "set": args.set, "arm": args.arm, "run": args.run}
                record |= {"passage": label, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
                out.write(json.dumps(record) + "\n")
                out.flush()
                quotes = sum(len(a["spans"]) for a in record["rows"].values())
                print(
                    f"{record['at']} {number}/{len(wanted)} {label} rows={len(rows)} "
                    f"quotes={quotes} {record['wall_ms'] / 1000:.1f}s {record['done']}",
                    flush=True,
                )
    print("complete", flush=True)
    return 0


def report(args) -> int:
    calls = load_calls(args.digest)
    payload = {
        "format": FORMAT,
        "model": args.model,
        "model_digest": args.digest[:12],
        "context_tokens": args.num_ctx,
    }
    for name in SETS:
        plan = Plan(name)

        def got(arm: str, number: int, plan: Plan = plan) -> list[dict]:
            keys = {key_of(plan, arm, number, at, r, args.digest) for at, r in todo(plan, arm)}
            found = [c for c in calls if c["key"] in keys]
            return found if len(found) == len(keys) else []

        first, second, third = got("rows", 1), got("rows", 2), got("rows", 3)
        payload[name] = {
            "set_digest": plan.digest[:12],
            "passages": len(plan.passages),
            "reference_1": cost(first),
            "reference_2": cost(second),
        }
        for arm in ARMS[1:]:
            for number in (1, 2):
                candidate = got(arm, number)
                if first and second and candidate:
                    payload[name][f"{arm}_{number}"] = score(
                        plan, arm, first, second, candidate
                    ) | {"cost": costs(plan, arm, first, second, candidate)}
            if first and second and third and plan.calls[arm]:
                payload[name][f"{arm}_control"] = score(plan, arm, first, second, third)
    counts_only(payload)
    print(json.dumps(payload, indent=1))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("selftest")
    for name in ("plan", "run", "report"):
        command = commands.add_parser(name)
        if name != "report":
            command.add_argument("--set", choices=SETS, required=True)
        if name != "plan":
            command.add_argument("--model", required=True)
            command.add_argument("--num-ctx", type=int, default=32768)
        if name == "run":
            command.add_argument("--arm", choices=ARMS, required=True)
            command.add_argument("--run", type=int, choices=(1, 2, 3), required=True)
            command.add_argument("--only", help="One passage, by its label.")
            command.add_argument("--minutes", type=float, default=45)
        if name == "report":
            command.add_argument("--digest", required=True, help="The model's digest, in full.")
    args = parser.parse_args()
    configure_logging(level="ERROR", fmt="json", stream=sys.stderr)
    self_test(Plan("synthetic"))
    if args.command == "selftest":
        print("self-test passed")
        return 0
    if args.command == "plan":
        plan = Plan(args.set)
        shape = SimpleNamespace(**{arm: todo(plan, arm) for arm in ARMS})
        print(f"{args.set}: {len(plan.passages)} passages, {len(shape.rows)} per-row calls a run")
        for arm in ARMS[1:]:
            sizes = sorted(len(rows) for _, rows in getattr(shape, arm))
            print(f"{arm}: {len(sizes)} calls, rows a call {sizes}, {len(plan.held(arm))} pairs")
        return 0
    return asyncio.run(run(args)) if args.command == "run" else report(args)


if __name__ == "__main__":
    raise SystemExit(main())
