"""Roadmap item 68: does thinking off on qwen4 keep the quotes and cut the time?

    uv run python measurements/68-thinking-off/measure.py selftest
    uv run python measurements/68-thinking-off/measure.py plan
    uv run python measurements/68-thinking-off/measure.py run --model M --out DIR/subjects.jsonl
    uv run python measurements/68-thinking-off/measure.py aggregate DIR/subjects.jsonl \
        --json measurements/68-thinking-off/aggregates.json

Everything runs over the SYNTHETIC sample course (``examples/sample-course``). Nothing here reaches
Canvas, and nothing writes anywhere but ``--out`` (and ``--json``). The model host is
``OLLAMA_BASE_URL`` (or ``--endpoint``); the context window is ``OLLAMA_NUM_CTX`` (or
``--num-ctx``), pinned on every call as the shipped client pins it. Concurrency is 1.

**What one subject is.** A routed row of the RSI or the 3.1.3 pack, as the batch's extract stage
serves it on the sample course, under one thinking pin, once. The call path is the shipped one,
:func:`sightline.extract.runner.run_extractor` over a :class:`RowExtractor` with the row's ask,
except for one argument: ``thinking`` is ``ON`` or ``OFF`` as the subject says, where
:func:`~sightline.extract.runner.answer_request` would take it from ``thinking_for(card)`` (always
``ON`` for a model with the capability). So parsing, the schema check, the quote check, discards and
failures are the shipped code's, and only the pin differs.

**Rows with the same prompts are run once.** Several 3.1.3 rows carry the same criterion text as an
RSI row (RSI is 3.1.3 at lower resolution, SPEC §03), so the row pass sends the same prompts, call
for call. ``plan`` lists them; ``run`` runs the first row of each prompt set and the aggregate
counts the others as that row (it says which). The prompts are compared in full, every passage's.

**The order.** Rows in pack order, RSI first; within a row, on 1, off 1, on 2, off 2. Each
row's four subjects run back to back, so contention on the shared host falls on both pins
alike, and a measurement cut short still holds every pin and run for the rows it reached.

**A deadline, not a cut.** ``--no-new-row-after`` stops the run before a row it has not started,
never inside one, so every row in the file has all four subjects or is listed as incomplete.

**Resumable.** Each finished subject is one line of ``--out``; a re-run skips what is there. A
subject stopped part-way is not written; it runs again through the shipped loop, and the calls it
had answered are replayed from ``<out>.calls.jsonl`` (:class:`RecordingClient`) rather than sent
again. ``--stop-starting-after`` ends a command between calls, never during one.

**What is recorded per call:** the client's wall time for the call (queueing on the shared host
included), the host's own ``total_duration``, ``prompt_eval_duration`` and ``eval_duration``,
prompt and completion tokens, ``done_reason``, whether ``message.thinking`` came back and its
length, and the leak verdict on ``message.content`` (below). ``content`` itself is kept for a call
whose verdict is a leak or whose response failed the schema, so a reader can see it; the thinking
text is never kept (it is long, and it is not what is parsed).

**What a leak is** (:func:`leak_in`, the gemma4 failure of SPEC §06): reasoning text in
``message.content``, where the parser reads. Content is a leak when it carries a reasoning or
channel control token anywhere (``<think>``, ``</think>``, ``<channel|>``, ``<|channel|>``,
``<|im_start|>``), or when, after the one fence the schema unwraps, there is any letter outside the
outermost ``{...}`` (prose before or after the answer), or no ``{`` at all and a letter somewhere.
Content that is JSON alone is not a leak whatever its quotes say — a quote is the course's text,
and "Let me know if you have questions" in a syllabus is not the model thinking aloud. A JSON reply
that fails the schema without prose around it is a schema failure, not a leak.

**What "recalled" means**, as in item 64's harness: a quote is (passage, span), the span
re-located against the passage text by :func:`sightline.extract.verify.verify`; the model's stated
location is never read. Quote *q* is recalled by subject *S* when *S* has a verified quote in the
same passage whose span overlaps *q*'s.

**Self-test, both directions** (``selftest``, and before every ``run`` and ``aggregate``): recorded
replies with reasoning in ``content`` (gemma4's shape: prose then ``<channel|>`` then the JSON; a
``<think>`` block; prose with no JSON; a sentence after the JSON) read as leaks; clean replies (the
JSON, the JSON in a fence, an empty findings list, a quote whose words sound like reasoning) do not;
a quote scored against itself recalls everything, against nothing recalls nothing, in another
passage or touching without overlapping is not recalled. Any failure refuses the run or the report.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import hashlib
import json
import os
import re
import statistics
import sys
import time
import urllib.request
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from sightline.acquire.bundle import load_bundle
from sightline.detect.runner import run_detectors
from sightline.extract.base import Corpus
from sightline.extract.passages import Passage
from sightline.extract.runner import RowExtractor, prompt_for, run_extractor
from sightline.extract.verify import verify
from sightline.llm.client import OllamaClient, Thinking
from sightline.rubric.project import project
from sightline.rubric.routing import ExtractionRequest, manifest
from sightline.rubric.shipped import shipped_pack

REPO = Path(__file__).resolve().parents[2]
BUNDLE = REPO / "examples" / "sample-course"
PACKS = ("uccs-oscqr-rsi", "uccs-oscqr-3-1-3")
PINS = {"on": Thinking.ON, "off": Thinking.OFF}
RUNS = (1, 2)

# ---------------------------------------------------------------------------------------------
# The leak verdict, and its self-test


#: Control tokens that mark reasoning or a channel switch. Any of them in ``content`` is a leak.
MARKERS = ("<think>", "</think>", "<channel|>", "<|channel|>", "<|im_start|>", "<|im_end|>")
_FENCE = re.compile(r"\A\s*```[A-Za-z0-9_+-]*\s*\n(?P<body>.*?)\n?\s*```\s*\Z", re.DOTALL)
_LETTER = re.compile(r"[^\W\d_]")


def leak_in(content: str) -> str | None:
    """Why ``content`` carries reasoning text, or ``None`` when it does not. See the docstring."""
    for marker in MARKERS:
        if marker in content:
            return f"control token {marker}"
    text = content.strip()
    fenced = _FENCE.match(text)
    if fenced:
        text = fenced.group("body").strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        return "prose and no JSON object" if _LETTER.search(text) else None
    if _LETTER.search(text[:start]):
        return "text before the JSON object"
    if _LETTER.search(text[end + 1 :]):
        return "text after the JSON object"
    return None


#: Recorded replies for the self-test. Invented, in the shapes SPEC §06 measured on gemma4 and the
#: shapes a clean reply takes.
LEAKING = {
    "gemma4 shape": (
        "The user wants statements about how to get started. The passage mentions the syllabus, "
        'so I should quote that.<channel|>{"findings": []}'
    ),
    "think block": '<think>\nLooking for the course purpose.\n</think>\n{"findings": []}',
    "prose, no JSON": "There is nothing in this passage about netiquette, so the list is empty.",
    "prose after the answer": '{"findings": []}\nI found no matching sentence in the passage.',
    "prose before a fence": 'Here is the answer:\n```json\n{"findings": []}\n```',
}
CLEAN = {
    "the JSON": '{"findings": [{"quote": "Start here.", "location": "Start Here page"}]}',
    "the JSON in a fence": '```json\n{"findings": []}\n```',
    "empty findings": ' {"findings": []} \n',
    "a quote that sounds like reasoning": (
        '{"findings": [{"quote": "Let me know if you have questions; I think the first week '
        'matters most.", "location": "Syllabus"}]}'
    ),
    "nothing at all": "",
}


def overlaps(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    return a["passage"] == b["passage"] and a["start"] < b["end"] and b["start"] < a["end"]


def recalled(quotes: Sequence[Mapping[str, Any]], by: Sequence[Mapping[str, Any]]) -> int:
    return sum(1 for quote in quotes if any(overlaps(quote, other) for other in by))


def self_test() -> list[str]:
    """Every check, as ``(name, passed)``; the caller refuses on any failure."""
    a = {"passage": "assignment:1#1", "start": 0, "end": 40}
    b = {"passage": "assignment:1#1", "start": 50, "end": 90}
    touching = {"passage": "assignment:1#1", "start": 40, "end": 50}
    checks: dict[str, bool] = {}
    for name, reply in LEAKING.items():
        checks[f"leak read as a leak: {name}"] = leak_in(reply) is not None
    for name, reply in CLEAN.items():
        checks[f"clean read as clean: {name}"] = leak_in(reply) is None
    checks["itself recalls everything"] = recalled([a, b], [a, b]) == 2
    checks["empty recalls nothing"] = recalled([a, b], []) == 0
    checks["another passage is not recalled"] = recalled([a], [{**a, "passage": "quiz:2#1"}]) == 0
    checks["touching spans are not recalled"] = recalled([a, b], [touching]) == 0
    checks["a partial overlap is recalled"] = recalled([a], [{**a, "start": 30, "end": 45}]) == 1
    return [name for name, ok in checks.items() if not ok]


def require_self_test() -> None:
    failed = self_test()
    if failed:
        raise SystemExit(f"Self-test failed, refused: {failed}")


# ---------------------------------------------------------------------------------------------
# The plan: routed rows, grouped by their prompts


@dataclasses.dataclass(frozen=True)
class Row:
    pack: str
    code: str
    tier: str
    request: ExtractionRequest
    prompts: str  # a digest of every passage's prompt, in order

    @property
    def key(self) -> str:
        return f"{self.pack}:{self.code}"


def plan(document: Any) -> tuple[list[Row], dict[str, str]]:
    """The rows to run, and every routed row's key mapped to the key of the row that runs for it."""
    detected = run_detectors(document)
    runs: list[Row] = []
    first: dict[str, str] = {}
    same: dict[str, str] = {}
    for pack in PACKS:
        for request in manifest(project(shipped_pack(pack), detected).rows).requests:
            extractor = RowExtractor(request)
            prompts = [
                prompt_for(extractor, passage, ask=extractor.ask)
                for passage in Corpus(document, extractor).passages()
            ]
            digest = hashlib.sha256(json.dumps(prompts, sort_keys=True).encode()).hexdigest()
            tier = str(getattr(request.tier, "value", request.tier))
            row = Row(pack, request.criterion, tier, request, digest)
            if digest not in first:
                first[digest] = row.key
                runs.append(row)
            same[row.key] = first[digest]
    return runs, same


def passage_key(passage: Passage) -> str:
    return f"{passage.artifact.id}#{passage.part}"


def locate(quote: str, artifact_id: str, passages: Sequence[Passage]) -> dict[str, Any] | None:
    for passage in passages:
        if passage.artifact.id != artifact_id:
            continue
        match = verify(quote, passage.text, normalized_source=passage.normalized)
        if match is not None:
            return {"passage": passage_key(passage), "start": match.start, "end": match.end}
    return None


# ---------------------------------------------------------------------------------------------
# The run


class ChunkOver(BaseException):
    """The chunk's time is used. Raised before a call is sent, never during one.

    A ``BaseException`` so the shipped loop's containment (``except Exception``) does not report it
    as a crashed extractor; it ends the command, and the subject runs again next time from the
    call cache.
    """


class RecordingClient(OllamaClient):
    """The shipped client, keeping each ``/api/chat`` body's measurements as it passes through.

    **Resumable per call.** With a ``cache`` path, each answered call is appended to it, keyed by
    the subject's pin and run and the request payload, and a later command replays it instead of
    calling the host (its recorded measurements with it). So a subject stopped part-way re-runs
    through the shipped loop without asking the host again what it has already answered, and
    ``stop_at`` ends a command *between* calls: a call in flight is never abandoned by this
    harness, because on a shared host that call may be queued behind another client (item 72).
    """

    def __init__(
        self,
        *args: Any,
        cache: Path | None = None,
        stop_at: float | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.records: list[dict[str, Any]] = []
        self.tag = ""
        self.cache = cache
        self.stop_at = stop_at
        self.cached: dict[str, dict[str, Any]] = {}
        if cache is not None and cache.exists():
            for line in cache.read_text().splitlines():
                if line.strip():
                    entry = json.loads(line)
                    self.cached[entry["key"]] = entry
        self.replayed = 0

    async def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        key = ""
        if path == "/api/chat":
            payload = json.dumps(kwargs.get("payload"), sort_keys=True)
            key = f"{self.tag}:{hashlib.sha256(payload.encode()).hexdigest()}"
            if key in self.cached:
                self.replayed += 1
                self.records.append(dict(self.cached[key]["record"]))
                return self.cached[key]["body"]
            if self.stop_at is not None and time.time() >= self.stop_at:
                raise ChunkOver
        started = time.perf_counter()
        try:
            body = await super()._request(method, path, **kwargs)
        except Exception as exc:
            if path == "/api/chat":  # the runner records it as a failed call; keep them aligned
                self.records.append(
                    {"wall_s": round(time.perf_counter() - started, 2), **_EMPTY, "error": str(exc)}
                )
            raise
        if path == "/api/chat" and isinstance(body, Mapping):
            message = body.get("message") if isinstance(body.get("message"), Mapping) else {}
            content = str(message.get("content") or "")
            thinking = str(message.get("thinking") or "")
            leak = leak_in(content)
            record = {
                "wall_s": round(time.perf_counter() - started, 2),
                "total_s": _seconds(body.get("total_duration")),
                "load_s": _seconds(body.get("load_duration")),
                "prompt_eval_s": _seconds(body.get("prompt_eval_duration")),
                "eval_s": _seconds(body.get("eval_duration")),
                "prompt_tokens": body.get("prompt_eval_count"),
                "completion_tokens": body.get("eval_count"),
                "done_reason": body.get("done_reason"),
                "thinking_chars": len(thinking),
                "leak": leak,
                "content_chars": len(content),
                "_content": content,
            }
            self.records.append(record)
            if self.cache is not None and key:
                entry = {"key": key, "record": dict(record), "body": body}
                self.cached[key] = entry
                with self.cache.open("a") as handle:
                    handle.write(json.dumps(entry) + "\n")
        return body


_EMPTY: dict[str, Any] = {
    "total_s": None,
    "load_s": None,
    "prompt_eval_s": None,
    "eval_s": None,
    "prompt_tokens": None,
    "completion_tokens": None,
    "done_reason": None,
    "thinking_chars": 0,
    "leak": None,
    "content_chars": 0,
    "_content": "",
}


def _seconds(ns: Any) -> float | None:
    return round(ns / 1e9, 2) if isinstance(ns, int | float) else None


def done_keys(path: Path) -> set[tuple[str, str, int]]:
    if not path.exists():
        return set()
    keys = set()
    for line in path.read_text().splitlines():
        if line.strip():
            record = json.loads(line)
            keys.add((record["row"], record["pin"], record["run"]))
    return keys


def digest_of(endpoint: str, model: str) -> str | None:
    with urllib.request.urlopen(f"{endpoint.rstrip('/')}/api/tags", timeout=15) as response:
        for entry in json.load(response).get("models", []):
            if entry.get("name") == model or entry.get("model") == model:
                return entry.get("digest")
    return None


async def command_run(args: argparse.Namespace) -> None:
    require_self_test()
    endpoint = args.endpoint or os.environ.get("OLLAMA_BASE_URL")
    if not endpoint:
        raise SystemExit("Name the model host with --endpoint or OLLAMA_BASE_URL.")
    num_ctx = args.num_ctx or int(os.environ.get("OLLAMA_NUM_CTX") or 0)
    if not num_ctx:
        raise SystemExit("Name the context window with --num-ctx or OLLAMA_NUM_CTX.")
    document = load_bundle(BUNDLE)
    rows, _same = plan(document)
    if args.rows:
        rows = [row for row in rows if row.key in set(args.rows)]
    out = Path(args.out)
    done = done_keys(out)
    digest = digest_of(endpoint, args.model)
    stop_at = time.time() + args.stop_starting_after if args.stop_starting_after else None
    cache = out.with_name(out.stem + ".calls.jsonl")
    async with RecordingClient(
        endpoint, context_tokens=num_ctx, cache=cache, stop_at=stop_at
    ) as client:
        card = await client.card(args.model)
        if not card.supports_thinking:
            raise SystemExit(f"{card.name} reports no thinking capability; nothing to compare.")
        for row in rows:
            fresh = not any((row.key, pin, run) in done for pin in PINS for run in RUNS)
            if args.no_new_row_after and fresh and time.time() >= args.no_new_row_after:
                print(f"Deadline passed; not starting {row.key}.", file=sys.stderr, flush=True)
                break
            extractor = RowExtractor(row.request)
            every = list(Corpus(document, extractor).passages())
            for run in RUNS:
                for pin, thinking in PINS.items():
                    if (row.key, pin, run) in done:
                        continue
                    client.records.clear()
                    client.tag = f"{row.key}:{pin}:{run}"
                    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    clock = time.perf_counter()
                    try:
                        result = await run_extractor(
                            extractor, document, client, card, thinking=thinking, ask=extractor.ask
                        )
                    except ChunkOver:
                        print(
                            f"{time.strftime('%H:%M:%S')} chunk time used, between calls, in "
                            f"{client.tag} after {len(client.records)} call(s); it resumes there",
                            file=sys.stderr,
                            flush=True,
                        )
                        return
                    wall = time.perf_counter() - clock
                    if result.crashed:
                        raise SystemExit(f"{row.key} {pin} {run}: crashed, {result.crashed}")
                    calls = []
                    for call, raw in zip(result.calls, client.records, strict=True):
                        keep = raw.pop("_content")
                        calls.append(
                            {
                                "passage": call.passage,
                                "ok": call.ok,
                                "error": call.error,
                                "returned": call.returned,
                                "accepted": call.accepted,
                                "discarded": call.discarded,
                                **raw,
                                **({"content": keep} if raw["leak"] or not call.ok else {}),
                            }
                        )
                    evidence = []
                    for item in result.evidence:
                        span = locate(item.quote, item.location.artifact_id, every)
                        if span is None:
                            raise SystemExit(f"A verified quote did not re-locate: {item.quote!r}")
                        evidence.append({"quote": item.quote, **span})
                    record = {
                        "row": row.key,
                        "tier": row.tier,
                        "pin": pin,
                        "run": run,
                        "model": card.name,
                        "digest": digest,
                        "num_ctx": num_ctx,
                        "started_utc": started,
                        "wall_s": round(wall, 1),
                        "examined": result.examined,
                        "evidence": evidence,
                        "discarded": [item.excerpt for item in result.discarded],
                        "failures": [
                            {"kind": f.kind.value, "passage": f.passage, "reason": f.reason}
                            for f in result.failures
                        ],
                        "calls": calls,
                    }
                    with out.open("a") as handle:
                        handle.write(json.dumps(record) + "\n")
                    print(
                        f"{time.strftime('%H:%M:%S')} {row.key} {pin} {run}: "
                        f"{len(evidence)} verified, {len(record['discarded'])} discarded, "
                        f"{len(record['failures'])} failed, "
                        f"{sum(1 for c in calls if c['leak'])} leaks, {wall:.0f} s",
                        file=sys.stderr,
                        flush=True,
                    )


# ---------------------------------------------------------------------------------------------
# The aggregate


def _median(values: Sequence[float]) -> float | None:
    return round(statistics.median(values), 1) if values else None


def _mean(values: Sequence[float]) -> float | None:
    return round(statistics.fmean(values), 1) if values else None


def summarize(subject: Mapping[str, Any]) -> dict[str, Any]:
    calls = subject["calls"]
    return {
        "verified": len(subject["evidence"]),
        "discarded": len(subject["discarded"]),
        "schema_failures": sum(1 for f in subject["failures"] if f["kind"] == "schema"),
        "other_failures": sum(1 for f in subject["failures"] if f["kind"] != "schema"),
        "leaks": sum(1 for c in calls if c["leak"]),
        "thinking_returned": sum(1 for c in calls if c["thinking_chars"]),
        "calls": len(calls),
        "completion_tokens": sum(c["completion_tokens"] or 0 for c in calls),
        "wall_s": round(sum(c["wall_s"] for c in calls), 1),
        "eval_s": round(sum(c["eval_s"] or 0 for c in calls), 1),
    }


def command_aggregate(args: argparse.Namespace) -> None:
    require_self_test()
    subjects: dict[tuple[str, str, int], dict[str, Any]] = {}
    for line in Path(args.subjects).read_text().splitlines():
        if line.strip():
            record = json.loads(line)
            subjects[(record["row"], record["pin"], record["run"])] = record
    _rows, same = plan(load_bundle(BUNDLE))
    rows = list(dict.fromkeys(row for row, _pin, _run in subjects))
    complete = [r for r in rows if all((r, p, n) in subjects for p in PINS for n in RUNS)]
    models = {(s["model"], s["digest"], s["num_ctx"]) for s in subjects.values()}
    if len(models) != 1:
        raise SystemExit(f"The subjects differ in model, digest or context: {sorted(models)}")

    per_row = []
    for row in complete:
        s = {(p, n): subjects[(row, p, n)] for p in PINS for n in RUNS}
        on1, on2 = s[("on", 1)]["evidence"], s[("on", 2)]["evidence"]
        off1, off2 = s[("off", 1)]["evidence"], s[("off", 2)]["evidence"]
        per_row.append(
            {
                "row": row,
                "also_answers": sorted(k for k, v in same.items() if v == row and k != row),
                "tier": s[("on", 1)]["tier"],
                **{f"{p}{n}": summarize(s[(p, n)]) for p in PINS for n in RUNS},
                "recall": {
                    "on2 of on1": [recalled(on1, on2), len(on1)],
                    "on1 of on2": [recalled(on2, on1), len(on2)],
                    "off2 of off1": [recalled(off1, off2), len(off1)],
                    "off1 of off2": [recalled(off2, off1), len(off2)],
                    "off1 of on1": [recalled(on1, off1), len(on1)],
                    "off2 of on1": [recalled(on1, off2), len(on1)],
                    "off1 of on2": [recalled(on2, off1), len(on2)],
                    "off2 of on2": [recalled(on2, off2), len(on2)],
                    "on1 of off1": [recalled(off1, on1), len(off1)],
                    "on2 of off2": [recalled(off2, on2), len(off2)],
                },
            }
        )

    totals: dict[str, Any] = {}
    for p in PINS:
        for n in RUNS:
            calls = [c for r in complete for c in subjects[(r, p, n)]["calls"]]
            tag = f"{p}{n}"
            totals[tag] = {
                key: sum(row[tag][key] for row in per_row)
                for key in (
                    "verified",
                    "discarded",
                    "schema_failures",
                    "other_failures",
                    "leaks",
                    "thinking_returned",
                    "calls",
                    "completion_tokens",
                )
            }
            totals[tag]["wall_s"] = round(sum(c["wall_s"] for c in calls), 1)
            totals[tag]["eval_s"] = round(sum(c["eval_s"] or 0 for c in calls), 1)
            totals[tag]["per_call"] = {
                "completion_tokens_median": _median([c["completion_tokens"] or 0 for c in calls]),
                "completion_tokens_mean": _mean([c["completion_tokens"] or 0 for c in calls]),
                "wall_s_median": _median([c["wall_s"] for c in calls]),
                "wall_s_mean": _mean([c["wall_s"] for c in calls]),
                "eval_s_median": _median([c["eval_s"] or 0 for c in calls]),
                "eval_s_mean": _mean([c["eval_s"] or 0 for c in calls]),
                "total_s_median": _median([c["total_s"] or 0 for c in calls]),
            }
    recall_totals = {
        name: [sum(r["recall"][name][i] for r in per_row) for i in (0, 1)]
        for name in (per_row[0]["recall"] if per_row else {})
    }
    model, digest, num_ctx = models.pop()
    payload = {
        "item": "68",
        "model": model,
        "digest": digest,
        "num_ctx": num_ctx,
        "rows_run": len(complete),
        "rows_answered": len([k for k, v in same.items() if v in complete]),
        "rows_routed": len(same),
        "incomplete": [r for r in rows if r not in complete],
        "started_utc": min(s["started_utc"] for s in subjects.values()),
        "last_started_utc": max(s["started_utc"] for s in subjects.values()),
        "totals": totals,
        "recall": recall_totals,
        "rows": per_row,
        "leaking_calls": [
            {"row": k[0], "pin": k[1], "run": k[2], "passage": c["passage"], "why": c["leak"]}
            for k, s in subjects.items()
            for c in s["calls"]
            if c["leak"]
        ],
    }
    if args.json:
        Path(args.json).write_text(json.dumps(payload, indent=1) + "\n")
    print_markdown(payload)


def print_markdown(p: Mapping[str, Any]) -> None:
    print(
        f"{p['rows_run']} distinct rows run, answering {p['rows_answered']} of "
        f"{p['rows_routed']} routed rows; incomplete: {p['incomplete'] or 'none'}\n"
    )
    print(
        "| pin, run | calls | verified | discarded | schema failures | host failures | leaks "
        "| thinking returned "
        "| completion tokens | median / mean tokens per call | median / mean s per call (wall) "
        "| median s per call (generation) | wall s |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for tag, t in p["totals"].items():
        c = t["per_call"]
        print(
            f"| {tag} | {t['calls']} | {t['verified']} | {t['discarded']} | "
            f"{t['schema_failures']} | {t['other_failures']} | {t['leaks']} | "
            f"{t['thinking_returned']} | "
            f"{t['completion_tokens']} | {c['completion_tokens_median']} / "
            f"{c['completion_tokens_mean']} | {c['wall_s_median']} / {c['wall_s_mean']} | "
            f"{c['eval_s_median']} | {t['wall_s']} |"
        )
    print("\n| recall | quotes |\n|---|---|")
    for name, (hit, of) in p["recall"].items():
        print(f"| {name} | {hit} / {of} |")
    print(
        "\n| row | tier | verified on1 / on2 / off1 / off2 | discarded | schema failures | leaks "
        "| on1 kept by off1 / off2 | on1 kept by on2 | tokens on1 / off1 | s on1 / off1 |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in p["rows"]:
        tags = ("on1", "on2", "off1", "off2")

        def cell(key: str, r: Mapping[str, Any] = r, tags: tuple[str, ...] = tags) -> str:
            return " / ".join(str(r[t][key]) for t in tags)

        rc = r["recall"]
        also = f" (= {', '.join(r['also_answers'])})" if r["also_answers"] else ""
        print(
            f"| {r['row']}{also} | {r['tier']} | {cell('verified')} | {cell('discarded')} | "
            f"{cell('schema_failures')} | {cell('leaks')} | "
            f"{rc['off1 of on1'][0]} / {rc['off2 of on1'][0]} of {rc['off1 of on1'][1]} | "
            f"{rc['on2 of on1'][0]} of {rc['on2 of on1'][1]} | "
            f"{r['on1']['completion_tokens']} / {r['off1']['completion_tokens']} | "
            f"{r['on1']['wall_s']} / {r['off1']['wall_s']} |"
        )


async def command_probe(args: argparse.Namespace) -> None:
    """Thinking off with no ``format`` constraint, where thinking off with it missed on's quotes.

    A diagnostic, not a subject: it separates "thinking off abstains" from "thinking off under the
    JSON grammar abstains". It calls :meth:`OllamaClient.chat` directly, because the shipped loop
    always sends the schema; the reply then goes through the shipped parser and the shipped quote
    check, and its content through :func:`leak_in`.
    """
    require_self_test()
    from sightline.extract.schema import SchemaViolation, parse_response

    endpoint = args.endpoint or os.environ.get("OLLAMA_BASE_URL")
    num_ctx = args.num_ctx or int(os.environ.get("OLLAMA_NUM_CTX") or 0)
    if not endpoint or not num_ctx:
        raise SystemExit("Name --endpoint and --num-ctx (or OLLAMA_BASE_URL and OLLAMA_NUM_CTX).")
    found: dict[tuple[str, str], list[dict[str, Any]]] = {}
    off: dict[str, list[dict[str, Any]]] = {}
    for line in Path(args.subjects).read_text().splitlines():
        record = json.loads(line) if line.strip() else None
        if record and record["run"] == 1 and record["pin"] == "on":
            for quote in record["evidence"]:
                found.setdefault((record["row"], quote["passage"]), []).append(quote)
        elif record and record["run"] == 1 and record["pin"] == "off":
            off[record["row"]] = record["evidence"]
    # The passages where thinking off (run 1, with the format constraint) missed a quote of
    # thinking on's: the ones the probe can explain.
    targets = [
        key for key, quotes in found.items() if recalled(quotes, off.get(key[0], [])) < len(quotes)
    ][: args.limit]
    document = load_bundle(BUNDLE)
    rows = {row.key: row for row in plan(document)[0]}
    out = Path(args.out)
    async with RecordingClient(endpoint, context_tokens=num_ctx) as client:
        card = await client.card(args.model)
        for row_key, key in targets:
            extractor = RowExtractor(rows[row_key].request)
            every = list(Corpus(document, extractor).passages())
            passage = next(p for p in every if passage_key(p) == key)
            client.records.clear()
            completion = await client.chat(
                card,
                prompt_for(extractor, passage, ask=extractor.ask),
                thinking=Thinking.OFF,
                operation="measure68.probe",
                response_format=None,
            )
            raw = client.records[-1]
            content = raw.pop("_content")
            try:
                returned = parse_response(completion.content)
                error = None
            except SchemaViolation as violation:
                returned, error = (), violation.reason
            verified = []
            for finding in returned:
                match = extractor.accept(finding, passage)
                if match is not None:
                    verified.append({"passage": key, "start": match.start, "end": match.end})
            record = {
                "row": row_key,
                "passage": key,
                "format": None,
                "thinking": "off",
                **raw,
                "schema_error": error,
                "returned": len(returned),
                "verified": len(verified),
                "on1_quotes": len(found[(row_key, key)]),
                "on1_quotes_recalled": recalled(found[(row_key, key)], verified),
                "content": content[:4000],
            }
            with out.open("a") as handle:
                handle.write(json.dumps(record) + "\n")
            print(
                f"{row_key} {key}: leak={raw['leak']} schema_error={error} "
                f"verified={len(verified)} recalled {record['on1_quotes_recalled']}/"
                f"{record['on1_quotes']} tokens={raw['completion_tokens']}",
                file=sys.stderr,
                flush=True,
            )


def command_plan(_args: argparse.Namespace) -> None:
    rows, same = plan(load_bundle(BUNDLE))
    for row in rows:
        others = sorted(k for k, v in same.items() if v == row.key and k != row.key)
        print(f"{row.key} ({row.tier}){' = ' + ', '.join(others) if others else ''}")
    print(f"{len(rows)} distinct rows for {len(same)} routed rows", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("selftest")
    commands.add_parser("plan")
    run = commands.add_parser("run")
    run.add_argument("--model", required=True)
    run.add_argument("--endpoint")
    run.add_argument("--num-ctx", type=int)
    run.add_argument("--out", required=True)
    run.add_argument("--rows", action="append", help="pack:code; repeatable. Default: all.")
    run.add_argument(
        "--stop-starting-after",
        type=float,
        help="Seconds. Send no new call after this long (the call cache resumes the subject).",
    )
    run.add_argument(
        "--no-new-row-after",
        type=lambda value: time.mktime(time.strptime(value, "%Y-%m-%dT%H:%M")),
        help="Local YYYY-MM-DDTHH:MM. A row already started is finished; no new one starts after.",
    )
    probe = commands.add_parser("probe")
    probe.add_argument("subjects")
    probe.add_argument("--model", required=True)
    probe.add_argument("--endpoint")
    probe.add_argument("--num-ctx", type=int)
    probe.add_argument("--limit", type=int, default=12)
    probe.add_argument("--out", required=True)
    aggregate = commands.add_parser("aggregate")
    aggregate.add_argument("subjects")
    aggregate.add_argument("--json")
    args = parser.parse_args(argv)
    if args.command == "selftest":
        failed = self_test()
        if failed:
            raise SystemExit(f"Self-test failed: {failed}")
        print("self-test passed")
    elif args.command == "plan":
        command_plan(args)
    elif args.command == "run":
        asyncio.run(command_run(args))
    elif args.command == "probe":
        asyncio.run(command_probe(args))
    else:
        command_aggregate(args)


if __name__ == "__main__":
    main()
