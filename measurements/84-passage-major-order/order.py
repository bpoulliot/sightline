"""Every routed row about one passage in a row, against one row across every passage (item 84).

Run inside an image built from this branch (it carries no ``measurements/``: mount this directory).
The app's data volume is mounted read-only; nothing is ever written to it. ``/out`` holds the cache:

    docker run --rm ... sightline-item84:dev python /h/order.py selftest
    docker run --rm ... sightline-item84:dev python /h/order.py plan
    docker run -d ... sightline-item84:dev python /h/order.py run --model <model> --minutes 300
    docker run --rm ... sightline-item84:dev python /h/order.py report --model <model> \
        --digest <the model's digest, in full> [--hostlog /out/hostlog.jsonl]

WHAT IS ASKED. Every RSI row the pack routes, over the passages of its shipped scope (item 100),
Word and PDF files as its terms send them (item 95), identical text once a row (item 81), on two
cached pilot courses. A row's stop (item 101) and template sharing (item 102) are not applied: where
they fall depends on the answers, and both orders must send the same requests.

THE ORDERS. ``row`` is today's: each row in pack order, its passages in the order it reads them.
``passage`` sends the same requests, to the byte: each passage in turn, every row that reads it in
pack order. Each pass is one course in one order, uninterrupted, so what the host keeps from the
call before is what a real run would leave it. ``nudged`` is ``row`` with one newline after the
system message (item 82): the host then evaluates every prompt from another split, and the model is
told nothing.

THE RULE, written before any answer was read. The build is the order if both hold on both courses:

* *Time.* Prompt evaluation plus generation, which leaves out waiting for other clients, is lower in
  every ``passage`` pass than in every ``row`` pass. Prompt evaluation alone is reported beside it:
  it is all that an order can save.
* *Quotes.* A quote is *kept* when the other run has an overlapping quote in the same passage (item
  33). The *noise* is the largest share of quotes one ``row`` pass loses of another's, over all
  pairs of ``row`` 1, ``row`` 2 and ``nudged``. Every ``passage`` pass loses no larger a share of
  ``row`` 1's quotes than that. The noise of ``row`` 1 against ``row`` 2 alone is reported too: item
  82 found such a pair can agree exactly and still understate how much an answer varies.

CHANGED FOR TIME, before any quote was looked at: calls took about 20 s, twice what was planned for.
The passes that decide come first (``PLAN``), and a pass the clock cut short is used for the rows it
finished: every loss is over the rows whole in all the passes it compares. ``warm`` passes are added
for the time alone: the requests of ``row`` and ``passage`` with the answer cut at one token, which
repeats what the order does to prompt evaluation without the hours of generation.

THE LARGE COURSE'S NOISE is ``row`` 1 against ``nudged``, and it has no ``row`` 2. A second ``row``
pass there was started and given up: the host reused the same 48 tokens of every prompt as in the
first, and its calls came back the same, so it could only have shown a noise of nothing (on the
small course the number had moved between the two). This was settled after the ``passage`` pass's
loss on that course had been seen and before any answer of ``nudged`` was; the rule is
the one above.

WHAT IS KEPT. ``/out/calls-<digest>.jsonl``, a line per call, resumed by a hash of the exact
request and its pass: spans, counts, times, row codes, ordinals. Never a quote, a title or an id.
The report is checked for counts only before it is printed.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import hashlib
import json
import re
import sys
import time
from collections import Counter
from itertools import permutations
from pathlib import Path

from sightline.config import get_settings
from sightline.detect.sources import export_file_source
from sightline.extract.base import Corpus, prompt_for
from sightline.extract.runner import RowExtractor, answer_request, thinking_for
from sightline.extract.schema import SchemaViolation, parse_response, response_schema
from sightline.llm.client import ChatResult, OllamaClient
from sightline.llm.errors import ModelHostTimeoutError, ModelResponseError
from sightline.llm.selection import ModelCard
from sightline.logging import configure_logging
from sightline.model import CourseDocument
from sightline.promptset import synthetic
from sightline.promptset.core import PACKS, Span, compare, routed_requests, score_self_test
from sightline.promptset.pilot import course_files
from sightline.rubric.pack import Stop
from sightline.rubric.shipped import shipped_pack

FORMAT = "sightline-84/1"
#: The courses, by ordinal in ``measurements/103-one-call-per-passage/courses.json``. ``large`` has
#: the most questions of the twelve on bodies alone; ``small`` the fewest of those with more
#: passages than the eight prompts the host was seen to keep.
COURSES = {"small": 3, "large": 4}
#: Every pass, in the order they are made: course, order, run.
PLAN = (
    *(("small", *one) for one in (("row", 1), ("passage", 1), ("nudged", 1), ("row", 2))),
    *(("large", *one) for one in (("warm_row", 1), ("warm_passage", 1), ("row", 1))),
    *(("large", *one) for one in (("passage", 1), ("nudged", 1))),
)
OUT = Path("/out")


# -- the questions ------------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Question:
    """One row asked of one passage. ``place`` is the passage's ordinal in the course."""

    row: str
    place: int
    extractor: RowExtractor
    passage: object


def requests() -> list:
    """The routed RSI rows in pack order, with their shipped scopes and no stops."""
    scope = {item.code: item.scope for item in shipped_pack(PACKS[0]).rendered_criteria()}
    return [
        dataclasses.replace(r, scope=scope[r.criterion], stop=None)
        for r in routed_requests((PACKS[0],)).values()
    ]


def row_major(document: CourseDocument, wanted: list, files) -> list[Question]:
    """Every question of a course as the shipped pass asks them: row by row."""
    places: dict[tuple, int] = {}
    asked = []
    for request in wanted:
        extractor = RowExtractor(request)
        distinct: dict[str, object] = {}
        for passage in Corpus(document, extractor, files=files).passages():
            distinct.setdefault(passage.text, passage)
        for passage in distinct.values():
            place = places.setdefault((passage.artifact.id, passage.part), len(places))
            asked.append(Question(request.criterion, place, extractor, passage))
    return asked


def in_order(asked: list[Question], order: str) -> list[Question]:
    """The same questions; for ``passage``, passage by passage, the rows in pack order in each."""
    return sorted(asked, key=lambda q: q.place) if "passage" in order else list(asked)


def request_of(question: Question, order: str) -> tuple[list[dict], dict]:
    extractor = question.extractor
    messages = prompt_for(extractor, question.passage, ask=extractor.ask)
    if order == "nudged":
        messages = [messages[0] | {"content": messages[0]["content"] + "\n"}, *messages[1:]]
    return messages, response_schema(extractor.checks)


def open_course(name: str) -> tuple[CourseDocument, object]:
    paths = get_settings().paths
    file = course_files(paths)[COURSES[name] - 1]
    document = CourseDocument.from_json(paths.resolve(file).read_text(encoding="utf-8"))
    return document, export_file_source(document, paths)


def read_course(name: str) -> list[Question]:
    document, files = open_course(name)
    return row_major(document, requests(), files)


def shipped_stops() -> dict:
    """Each routed row's stop, read from the pack: ``routed_requests`` carries none."""
    stops = shipped_pack(PACKS[0]).stops()
    return {request.criterion: stops.get(request.criterion) for request in requests()}


def asked_with_stops(document, files, asked: list[Question], stops: dict, quoted: set) -> set:
    """The questions left when each row stops (item 101) on the answers of one pass.

    ``quoted`` holds the ``(row, place)`` that pass quoted from. A stop reads its passages in one
    likely-first order, the same for every row, so an order by passage could keep it.
    """
    left = set()
    for row in dict.fromkeys(q.row for q in asked):
        mine = {q.passage.text: q for q in asked if q.row == row}
        first = next(iter(mine.values())).extractor.request
        extractor, stop = RowExtractor(dataclasses.replace(first, stop=stops[row])), stops[row]
        corpus = Corpus(document, extractor, files=files)
        placed: dict = {}

        def group(artifact, stop=stop, corpus=corpus):
            return corpus.placement.module.get(artifact.id) if stop.per_module else ""

        def skip(artifact, stop=stop, placed=placed, group=group) -> bool:
            where = group(artifact)
            return where is not None and len(placed.get(where, ())) >= stop.places

        for passage in corpus.passages(skip=skip if stop is not None else None):
            question = mine[passage.text]
            left.add((row, question.place))
            if stop is not None and (row, question.place) in quoted:
                placed.setdefault(group(passage.artifact), set()).add(passage.artifact.id)
    return left


# -- the calls ----------------------------------------------------------------------------------


class Host(OllamaClient):
    """The shipped client, keeping the figures of the last answer that it does not carry."""

    figures: dict = {}

    async def _request(self, method, path, **kw):
        body = await super()._request(method, path, **kw)
        if path == "/api/chat" and isinstance(body, dict):
            self.figures = {
                k: v for k, v in body.items() if isinstance(v, int) and not isinstance(v, bool)
            }
        return body


def key_of(course: str, order: str, run: int, question: Question, digest: str) -> str:
    sent = [course, order, run, question.row, question.place, digest, request_of(question, order)]
    return hashlib.sha256(json.dumps(sent, sort_keys=True).encode()).hexdigest()


def cache(digest: str) -> Path:
    return OUT / f"calls-{digest[:12]}.jsonl"


def load_calls(digest: str) -> dict[str, dict]:
    if not cache(digest).is_file():
        return {}
    lines = cache(digest).read_text(encoding="utf-8").splitlines()
    return {record["key"]: record for record in map(json.loads, lines)}


def read(question: Question, content: str) -> dict:
    """The spans of the quotes the shipped check verifies, how many it discards, or a failure."""
    try:
        findings = parse_response(content, checks=question.extractor.checks)
    except SchemaViolation:
        return {"spans": [], "discarded": 0, "failed": 1}
    found = [question.extractor.accept(finding, question.passage) for finding in findings]
    spans = [[m.start, m.end] for m in found if m is not None]
    return {"spans": spans, "discarded": len(found) - len(spans), "failed": 0}


async def ask(client: Host, card, question: Question, order: str) -> dict:
    messages, schema = request_of(question, order)
    warm = order.startswith("warm")
    client.figures = {}
    started = time.perf_counter()
    try:
        done = await client.chat(
            card,
            messages,
            thinking=thinking_for(card),
            operation="measure.84",
            response_format=schema,
            options={"num_predict": 1} if warm else None,
        )
    except (ModelHostTimeoutError, ModelResponseError) as exc:
        # A call that never finishes is a result of its pass. Anything else ends the run.
        answer, ended = {"spans": [], "discarded": 0, "failed": 1}, type(exc).__name__
    else:
        answer = {} if warm else read(question, done.content)
        ended = done.done_reason or "none"
    wall = round((time.perf_counter() - started) * 1000)
    return {**answer, "host": client.figures, "wall_ms": wall, "done": ended}


async def run(args) -> int:
    settings = get_settings()
    stop_at = time.monotonic() + args.minutes * 60
    async with Host(
        settings.ollama_base_url, concurrency=1, context_tokens=args.num_ctx, timeout=900.0
    ) as client:
        card = await client.card(args.model)
        digest = await client.digest(args.model) or "none"
        print(f"digest {digest}", flush=True)
        done = load_calls(digest)
        with cache(digest).open("a", encoding="utf-8") as out:
            for course, order, repeat in PLAN:
                if args.only and f"{course}:{order}:{repeat}" not in args.only:
                    continue
                asked = in_order(read_course(course), order)
                wall, new = 0, 0
                for question in asked:
                    key = key_of(course, order, repeat, question, digest)
                    if key not in done:
                        if time.monotonic() > stop_at:
                            print(f"time is up in {course} {order} {repeat}", flush=True)
                            return 3
                        record = await ask(client, card, question, order)
                        record |= {"key": key, "course": course, "order": order, "run": repeat}
                        record |= {"row": question.row, "place": question.place}
                        record["at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                        done[key] = record
                        out.write(json.dumps(record) + "\n")
                        out.flush()
                        new += 1
                    wall += done[key]["wall_ms"]
                stamp = time.strftime("%H:%M:%S")
                print(
                    f"{stamp} {course} {order} {repeat}: {len(asked)} calls, {new} new, "
                    f"{wall / 1000:.0f} s",
                    flush=True,
                )
    print("complete", flush=True)
    return 0


# -- the report ---------------------------------------------------------------------------------


def ms(nanoseconds: int) -> int:
    return round(nanoseconds / 1e6)


def cost(records: list[dict]) -> dict:
    """What one pass took. ``waited``: the host's total less loading, prompt and generation."""

    def total(name: str) -> int:
        return sum(r["host"].get(name, 0) for r in records)

    prompt, generated = total("prompt_eval_duration"), total("eval_duration")
    waited = total("total_duration") - total("load_duration") - prompt - generated
    entry = {
        "calls": len(records),
        # A ``warm`` pass reads no answer, so its records hold neither.
        "failed": sum(r.get("failed", 0) for r in records),
        "discarded": sum(r.get("discarded", 0) for r in records),
        "not_finished": sum(r["done"] != "stop" for r in records),
        "prompt_tokens": total("prompt_eval_count"),
        "prompt_ms": ms(prompt),
        "completion_tokens": total("eval_count"),
        "generation_ms": ms(generated),
        "work_ms": ms(prompt + generated),
        "load_ms": ms(total("load_duration")),
        "waited_ms": ms(waited),
        "wall_ms": sum(r["wall_ms"] for r in records),
    }
    # The host's own count of prompt tokens it took from its cache, under whatever name it has.
    for name in sorted({k for r in records for k in r["host"] if "cache" in k}):
        entry[name] = total(name)
    return entry


def spans_of(records: list[dict]) -> list[Span]:
    return [Span(f"{r['row']}:{r['place']}", *span) for r in records for span in r["spans"]]


def loss(reference: list[Span], candidate: list[Span]) -> dict:
    made = compare(reference, candidate)
    here, there = {s.passage for s in candidate}, {s.passage for s in reference}
    return {
        "reference": made["reference"],
        "quotes": made["candidate"],
        "lost": made["lost"],
        "gained": made["gained"],
        "places": len(there),
        "places_emptied": len(there - here),
    }


def share(entry: dict) -> float:
    return entry["lost"] / entry["reference"] if entry["reference"] else 0.0


def judge(got: dict[tuple[str, int], list[dict]]) -> dict:
    """THE RULE over one course. ``got`` holds each pass's records, over the same questions."""
    spans = {name: spans_of(records) for name, records in got.items()}
    rows = [name for name in got if name[0] != "passage"]
    passages = [name for name in got if name[0] == "passage"]
    title = "{0[0]}_{0[1]}_against_{1[0]}_{1[1]}".format
    pairs = {(a, b): loss(spans[b], spans[a]) for a, b in permutations(rows, 2)}
    against = {(p, ("row", 1)): loss(spans["row", 1], spans[p]) for p in passages}
    same_order = [share(e) for (a, b), e in pairs.items() if a[0] == b[0] == "row"]
    costs = {name: cost(records) for name, records in got.items()}
    work = {name: entry["work_ms"] for name, entry in costs.items()}
    plain = [name for name in rows if name[0] == "row"]
    noise = max(map(share, pairs.values()), default=0.0)
    repeats = {title(p, q): loss(spans[q], spans[p]) for p, q in permutations(passages, 2)}
    return {
        "cost": {f"{o}_{r}": entry for (o, r), entry in costs.items()},
        "noise": {title(a, b): entry for (a, b), entry in pairs.items()},
        "passage_against_row": {title(a, b): entry for (a, b), entry in against.items()},
        "passage_against_passage": repeats,
        "passage_against_row_by_reuse": {
            f"{'same' if same else 'other'}_reuse": loss(
                *(spans_of(some) for some in by_reuse(got["row", 1], got["passage", 1], same))
            )
            for same in (True, False)
        },
        "saves_time": max(work[p] for p in passages) < min(work[r] for r in plain),
        "quotes_hold": all(share(e) <= noise for e in against.values()),
        "quotes_hold_on_repeats_alone": all(
            share(e) <= max(same_order, default=0.0) for e in against.values()
        ),
        "repeats": {
            title(a, b): repeats_by_reuse(got[a], got[b])
            for a in got
            for b in got
            if list(got).index(a) < list(got).index(b) and "nudged" not in (a[0], b[0])
        },
    }


def common_rows(asked: list[Question], got: dict[tuple[str, int], list[dict]]) -> set[str]:
    """The rows every pass finished. A pass the clock cut short counts for no row it left open."""
    wanted = Counter(q.row for q in asked)
    rows = set(wanted)
    for records in got.values():
        held = Counter(r["row"] for r in records)
        rows &= {row for row, number in wanted.items() if held[row] == number}
    return rows


def assess(asked: list[Question], every: dict[tuple[str, int], list[dict]]) -> dict:
    """One course: what each whole pass took, and THE RULE over the rows all passes finished."""
    whole = {name: some for name, some in every.items() if len(some) == len(asked)}
    entry: dict = {"whole_passes": {f"{o}_{r}": cost(some) for (o, r), some in whole.items()}}
    read_passes = {
        name: some
        for name, some in every.items()
        if not name[0].startswith("warm") and common_rows(asked, {name: some})
    }
    if ("row", 1) in read_passes and ("passage", 1) in read_passes:
        rows = common_rows(asked, read_passes)
        entry["rows_compared"] = len(rows)
        entry["questions_compared"] = sum(q.row in rows for q in asked)
        if rows:
            entry |= judge({n: [r for r in s if r["row"] in rows] for n, s in read_passes.items()})
    return entry


def by_reuse(some: list[dict], other: list[dict], same: bool) -> tuple[list[dict], list[dict]]:
    """Two passes' records of the requests where the host reused the same number of prompt tokens
    in both, or did not."""
    name = "prompt_eval_cached_count"
    pairs = zip(by_question(some), by_question(other), strict=True)
    kept = [(a, b) for a, b in pairs if (a["host"].get(name) == b["host"].get(name)) is same]
    return [a for a, _ in kept], [b for _, b in kept]


def repeats_by_reuse(some: list[dict], other: list[dict]) -> dict:
    """The same requests in two passes: how many generated the same number of tokens, apart for
    those where the host reused the same number of prompt tokens both times (item 82's reading)."""
    entry: Counter = Counter()
    for same, where in ((True, "same_reuse"), (False, "other_reuse")):
        for one, two in zip(*by_reuse(some, other, same), strict=True):
            entry[where] += 1
            entry[f"{where}_same_answer_length"] += one["host"].get("eval_count") == two[
                "host"
            ].get("eval_count")
            entry[f"{where}_same_quotes"] += one["spans"] == two["spans"]
    return dict(entry)


def with_stops(got: dict, left: set) -> dict:
    """What the order would save on the questions a pass with stops still asks, from whole passes.

    A question keeps the prompt time it had in the ``passage`` pass where an earlier row still asks
    about its passage, and has its time in the ``row`` pass where none does.
    """
    plain = {(r["row"], r["place"]): r["host"] for r in got["row", 1]}
    seen, prompt = set(), 0
    for record in got["passage", 1]:  # in the order asked
        name = record["row"], record["place"]
        if name in left:
            again = record["place"] in seen
            prompt += (record["host"] if again else plain[name]).get("prompt_eval_duration", 0)
            seen.add(record["place"])
    before = sum(plain[name].get("prompt_eval_duration", 0) for name in left)
    generated = sum(plain[name].get("eval_duration", 0) for name in left)
    return {
        "questions": len(left),
        "passages": len(seen),
        "work_ms": ms(before + generated),
        "prompt_ms_row_order": ms(before),
        "prompt_ms_passage_order": ms(prompt),
    }


def by_question(records: list[dict]) -> list[dict]:
    return sorted(records, key=lambda r: (r["row"], r["place"]))


def host_view(records: list[dict], lines: list[dict]) -> dict:
    """The host's own log of these calls (``hostlog.py``): what it could reuse and what it did.

    A call is matched to the one line with its generated and prompt token counts that ended within
    three seconds of it; a call with none, or with several, is counted and left out.
    """
    entry: Counter = Counter({"matched": 0, "unmatched": 0})
    for record in records:
        ended = seconds(record["at"])
        near = [
            line
            for line in lines
            if abs(seconds(line["at"]) - ended) <= 3
            and line["generated"] == record["host"].get("eval_count")
            and line["prompt"] == record["host"].get("prompt_eval_count")
        ]
        if len(near) != 1:
            entry["unmatched"] += 1
            continue
        entry["matched"] += 1
        for name in ("prompt", "shared", "reused", "evaluated"):
            entry[f"{name}_tokens"] += near[0][name]
        entry["calls_reusing_over_100"] += near[0]["reused"] > 100
        entry["calls_sharing_over_100"] += near[0]["shared"] > 100
        entry["calls_with_prompt_over_1024"] += near[0]["prompt"] > 1024
    return dict(entry)


def seconds(stamp: str) -> float:
    return time.mktime(time.strptime(stamp, "%Y-%m-%dT%H:%M:%S"))


_NAME = re.compile(r"\A[A-Za-z0-9_.:/@+-]{1,80}\Z")


def counts_only(value, key: str = "") -> None:
    """Refuse anything but counts, yes or no, pass and course names and the model's identity."""
    if isinstance(value, dict):
        for name, item in value.items():
            if not _NAME.match(name):
                raise SystemExit(f"counts-only: key {name!r}")
            counts_only(item, name)
    elif isinstance(value, str):
        if key not in {"model", "model_digest", "format"} or not _NAME.match(value):
            raise SystemExit(f"counts-only: a string under {key!r}")
    elif not isinstance(value, int):
        raise SystemExit(f"counts-only: {type(value).__name__} under {key!r}")


def words_of(asked: list[Question]) -> dict:
    places = {q.place: q.passage.words for q in asked}
    rows = Counter(q.place for q in asked)
    return {
        "questions": len(asked),
        "passages": len(places),
        "passages_over_600_words": sum(n > 600 for n in places.values()),
        "questions_over_600_words": sum(rows[p] for p, n in places.items() if n > 600),
        "questions_after_the_first": len(asked) - len(places),
        "rows": len({q.row for q in asked}),
    }


def report(args) -> int:
    calls = load_calls(args.digest)
    lines = []
    if args.hostlog:
        lines = [json.loads(line) for line in Path(args.hostlog).read_text().splitlines()]
    payload: dict = {
        "format": FORMAT,
        "model": args.model,
        "model_digest": args.digest[:12],
        "context_tokens": args.num_ctx,
        "courses": {},
    }
    for course in COURSES:
        asked = read_course(course)
        got = {}
        for where, order, number in PLAN:
            if where != course:
                continue
            keys = [key_of(course, order, number, q, args.digest) for q in in_order(asked, order)]
            if some := [calls[key] for key in keys if key in calls]:
                got[order, number] = some
        entry = {"asked": words_of(asked), **assess(asked, got)}
        if all(len(got.get((order, 1), ())) == len(asked) for order in ("row", "passage")):
            quoted = {(r["row"], r["place"]) for r in got["row", 1] if r["spans"]}
            left = asked_with_stops(*open_course(course), asked, shipped_stops(), quoted)
            entry["with_row_stops"] = with_stops(got, left)
        if lines:
            entry["host_log"] = {f"{o}_{r}": host_view(rec, lines) for (o, r), rec in got.items()}
        payload["courses"][course] = entry
    counts_only(payload)
    print(json.dumps(payload, indent=1))
    return 0


# -- self-test ----------------------------------------------------------------------------------


class Fake:
    """A stand-in model host: keeps every request, quotes nothing."""

    context_tokens = 32768

    def __init__(self) -> None:
        self.sent: list = []

    async def chat(self, card, messages, **kw):
        self.sent.append((messages, kw["response_format"]))
        return ChatResult(model=card.name, content='{"findings": []}', done_reason="stop")


def self_test() -> None:
    """Fails hard on any miss, in both directions. The synthetic set, no model host."""

    def check(name: str, ok: bool) -> None:
        if not ok:
            raise SystemExit(f"self-test failed: {name}")

    check("scoring", not score_self_test())

    # 1. Row-major is the shipped pass, request for request and in its order. Rows with no scope:
    # the synthetic documents have no modules. Template sharing (item 102) would answer some
    # passages from others, so a document where it does is not used.
    found = synthetic.load()
    wanted = [dataclasses.replace(r, scope=None) for r in requests()]
    card = ModelCard(name="fake", capabilities=("completion", "tools", "thinking"))
    compared = 0
    for document in found.documents:
        host = Fake()
        for request in wanted:
            asyncio.run(answer_request(request, document, host, card, require_usable=False))
        asked = row_major(document, wanted, None)
        if len(host.sent) == len(asked):
            compared += 1
            sent = [request_of(q, "row") for q in in_order(asked, "row")]
            check("row-major sends the shipped requests in order", sent == host.sent)
    check("some document was compared", compared > 0)

    # 2. Passage-major sends the same requests in another order, one passage at a time.
    document = max(found.documents, key=lambda d: len(row_major(d, wanted, None)))
    asked = row_major(document, wanted, None)
    turned = in_order(asked, "passage")
    dumps = {
        o: [json.dumps(request_of(q, "row")) for q in in_order(asked, o)]
        for o in ("row", "passage")
    }
    check(
        "several passages and rows", len({q.place for q in asked}) > 1 < len({q.row for q in asked})
    )
    check("the same requests", sorted(dumps["row"]) == sorted(dumps["passage"]))
    check("in another order", dumps["row"] != dumps["passage"])

    def changes(some: list[Question], name: str) -> int:
        return sum(
            getattr(a, name) != getattr(b, name) for a, b in zip(some, some[1:], strict=False)
        )

    check(
        "a passage is never returned to",
        changes(turned, "place") == len({q.place for q in asked}) - 1,
    )
    check("a row is never returned to", changes(asked, "row") == len({q.row for q in asked}) - 1)
    first = turned[0]
    rows = [q.row for q in turned if q.place == first.place]
    check("rows keep pack order", rows == [r.criterion for r in wanted if r.criterion in rows])
    plain, nudged = request_of(first, "row"), request_of(first, "nudged")
    check("one newline more", plain[0][0]["content"] + "\n" == nudged[0][0]["content"])
    check("and nothing else", plain[0][1:] == nudged[0][1:] and plain[1] == nudged[1])

    # 3. Answers read back through the real parser and quote check, and judged both ways.
    def finding(quote: str) -> dict:
        made = {"quote": quote, "location": "here"}
        return made | ({"checks": []} if first.extractor.checks else {})

    quote = first.passage.text[:60].rsplit(" ", 1)[0]
    good = read(first, json.dumps({"findings": [finding(quote)]}))
    check("a verbatim quote is located", good["spans"] == [[0, len(quote)]] and not good["failed"])
    invented = read(
        first, json.dumps({"findings": [finding("Words no passage here holds at all.")]})
    )
    check("an invented one is discarded", invented["spans"] == [] and invented["discarded"] == 1)
    check("a broken answer fails", read(first, '{"findings": [')["failed"] == 1)

    def made(order: str, run: int, prompt: int, drop: int = 0) -> list[dict]:
        figures = {"prompt_eval_duration": prompt * 10**6, "eval_duration": 5 * 10**6}
        figures |= {"total_duration": (prompt + 7) * 10**6, "load_duration": 10**6, "eval_count": 3}
        return [
            {
                "row": q.row,
                "place": q.place,
                "spans": [] if n < drop else [[0, 9]],
                "discarded": 0,
                "failed": 0,
                "done": "stop",
                "wall_ms": prompt + 8,
                "host": figures,
                "at": "2026-12-24T00:00:00",
            }
            for n, q in enumerate(by_place(asked))
        ]

    def by_place(some: list[Question]) -> list[Question]:
        return sorted(some, key=lambda q: (q.row, q.place))

    def tried(passage_ms: int, dropped: int, noise: int) -> dict:
        return judge(
            {
                ("row", 1): made("row", 1, 10),
                ("passage", 1): made("passage", 1, passage_ms, dropped),
                ("nudged", 1): made("nudged", 1, 10, noise),
                ("row", 2): made("row", 2, 10),
            }
        )

    calm = tried(2, 0, 0)
    check("faster and equal passes", calm["saves_time"] and calm["quotes_hold"])
    check("the wait is what is left", calm["cost"]["row_1"]["waited_ms"] == len(asked))
    check("the work leaves it out", calm["cost"]["row_1"]["work_ms"] == 15 * len(asked))
    check("no slower order is built", not tried(10, 0, 0)["saves_time"])
    check("nor one that loses quotes", not tried(2, 2, 1)["quotes_hold"])
    lost = tried(2, 2, 1)["passage_against_row"]["passage_1_against_row_1"]
    check("the loss is counted", (lost["lost"], lost["places_emptied"]) == (2, 2))
    within = tried(2, 2, 2)
    check("a loss within the noise holds", within["quotes_hold"])
    check("and is told apart from repeats", not within["quotes_hold_on_repeats_alone"])

    one, two = made("row", 1, 10), made("row", 2, 10)
    one[0]["host"] = one[0]["host"] | {"prompt_eval_cached_count": 5, "eval_count": 9}
    one[0]["spans"] = []
    made_of = {"other_reuse": 1, "other_reuse_same_answer_length": 0, "other_reuse_same_quotes": 0}
    rest = ("same_reuse", "same_reuse_same_answer_length", "same_reuse_same_quotes")
    made_of |= dict.fromkeys(rest, len(asked) - 1)
    check("repeats are told apart by reuse", repeats_by_reuse(one, two) == made_of)

    # A pass cut short counts for the rows it finished, and only those.
    whole = {(o, 1): made(o, 1, 10) for o in ("row", "passage")}
    unread = ("spans", "discarded", "failed")
    whole["warm_row", 1] = [
        {k: v for k, v in r.items() if k not in unread} for r in made("warm_row", 1, 10)
    ]
    entire = assess(asked, whole)
    check("whole passes compare every row", entire["questions_compared"] == len(asked))
    check("a warm pass is timed, not read", "warm_row_1" in entire["whole_passes"])
    check("and never compared", "warm_row_1" not in entire["cost"])
    last = whole["row", 1][-1]["row"]
    cut = assess(asked, whole | {("nudged", 1): made("nudged", 1, 10)[:-1]})
    left = sum(q.row != last for q in asked)
    check("a row left open is not compared", cut["questions_compared"] == left)
    check("in any pass", cut["cost"]["row_1"]["calls"] == cut["cost"]["nudged_1"]["calls"] == left)
    check("nor is its pass whole", "nudged_1" not in cut["whole_passes"])

    check("some shipped rows stop, and not all", 0 < sum(map(bool, shipped_stops().values())) < 11)

    # Row stops: none asks everything; one place asks until the first quote, in one place.
    every = {(q.row, q.place) for q in asked}
    none = dict.fromkeys((q.row for q in asked), None)
    one = dict.fromkeys(none, Stop(places=1))
    check("no stop asks all", asked_with_stops(document, None, asked, none, every) == every)
    short = asked_with_stops(document, None, asked, one, every)
    check("one place is asked a row", len({p for _, p in short}) < len({p for _, p in every}))
    check("of every row", {row for row, _ in short} == set(none))
    check("no quote, no stop", asked_with_stops(document, None, asked, one, set()) == every)
    pair = {("row", 1): made("row", 1, 10), ("passage", 1): made("passage", 1, 2)}
    saved = with_stops(pair, every)
    places = len({q.place for q in asked})
    want = 10 * places + 2 * (len(asked) - places)
    check("a passage's first row pays in full", saved["prompt_ms_passage_order"] == want)
    check("and row order pays each time", saved["prompt_ms_row_order"] == 10 * len(asked))

    # 4. The host's log is matched to calls, and only where there is one candidate.
    line = {"at": "2026-12-24T00:00:02", "generated": 3, "prompt": 1500}
    line |= {"shared": 900, "reused": 476, "evaluated": 1024}
    record = made("row", 1, 10)[:1]
    record[0]["host"] = record[0]["host"] | {"prompt_eval_count": 1500}
    view = host_view(record, [line])
    check("a call is matched", (view["matched"], view["reused_tokens"]) == (1, 476))
    check("two candidates are none", host_view(record, [line, line])["unmatched"] == 1)
    late = line | {"at": "2026-12-24T00:00:09"}
    check("nor one too late", host_view(record, [late])["unmatched"] == 1)

    # 5. The gate on what leaves.
    counts_only(calm)
    for bad in ({"a": "a sentence"}, {"model": "x\ny"}, {"a “title”": 1}, {"n": 1.5}):
        try:
            counts_only(bad)
        except SystemExit:
            continue
        raise SystemExit("self-test failed: the counts gate let text through")


# -- commands -----------------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("selftest")
    commands.add_parser("plan")
    for name in ("run", "report"):
        command = commands.add_parser(name)
        command.add_argument("--model", required=True)
        command.add_argument("--num-ctx", type=int, default=32768)
    commands.choices["run"].add_argument("--minutes", type=float, required=True)
    commands.choices["run"].add_argument("--only", action="append", help="course:order:run")
    commands.choices["report"].add_argument("--digest", required=True)
    commands.choices["report"].add_argument("--hostlog")
    args = parser.parse_args()
    configure_logging(level="ERROR", fmt="json", stream=sys.stderr)
    self_test()
    if args.command == "selftest":
        print("self-test passed")
        return 0
    if args.command == "plan":
        for course in COURSES:
            print(course, json.dumps(words_of(read_course(course))))
        return 0
    return asyncio.run(run(args)) if args.command == "run" else report(args)


if __name__ == "__main__":
    raise SystemExit(main())
