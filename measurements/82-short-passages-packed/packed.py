"""Several short passages for one routed row in one call, against one passage a call (item 82).

Run inside an image built from this branch (it carries no ``measurements/``: mount this file). The
app's data volume is mounted read-only; nothing is ever written to it. ``/out`` holds the cache:

    docker run --rm ... sightline-item82:dev python /h/packed.py selftest
    docker run --rm ... sightline-item82:dev python /h/packed.py plan
    docker run -d ... sightline-item82:dev python /h/packed.py run --model <model> --minutes 150
    docker run --rm ... sightline-item82:dev python /h/packed.py report --model <model> \
        --digest <the model's digest, in full>

WHAT IS ASKED. Every RSI row the pack routes, over the passages of its shipped scope (item 100) on
each cached pilot course, Word and PDF files as its terms send them (item 95), identical text once
(item 81). A row's stop (item 101) is not applied: where it falls depends on the answers. A *short*
passage has at most 200 words.

THE SAMPLE. A *block* is up to 8 consecutive short passages of one course, row and artifact kind, in
course order; a block of one is left out, being the shipped call whatever is built. Each (row, kind)
gives blocks in the order of a hash of identifiers until it has 24 passages (announcements 64), and
the blocks are asked one per (row, kind) in turn, so any prefix of the run is spread over rows.

THE ARMS, on every block, back to back, so all arms see the same passages and the same host:

* ``one`` is the reference: the shipped request, one passage a call. Three runs.
* ``k2``, ``k4``, ``k8``: the block in calls of at most 2, 4 or 8 passages, each passage marked off
  under its own header, the answer an object with one list of findings per passage.

WHERE A QUOTE IS PLACED. The harness looks for every returned quote in the text of every passage of
its call. *Placed*: under the passage the model named if it is there, else in the first passage of
the call that holds it, counted ``misattributed``. In no passage: discarded, as shipped. ``strict``
scores drop misattributed quotes; ``everywhere`` scores place a quote in every passage holding it.

THE RULE, written before any answer was read. A quote of a reference run is *kept* when the other
run has an overlapping quote in the same passage (item 33). A run's *loss* is the quotes it lost of
the reference runs' quotes (for a reference run, of the other two's), as a share. A ``k`` *holds*
when its loss is no more than the largest loss of the three reference runs, each judged the same
way. The build is the largest ``k`` that holds over all rows together in two runs; the second run is
made only for a ``k`` that held in the first. Rows and kinds are reported under the same rule, with
how often a reference run fails it; a row or kind that holds where the whole does not is no outcome.
The run ends by the clock, never by what the answers say.

ADDED DURING THE RUN, from its progress lines: inside a block the three reference runs repeat each
other almost exactly, while item 107 found the same prompts answered differently a week apart. So a
fourth ``one`` run is made over the answered blocks after the others are done, and judged as a
``k`` is (``one_4``): what one passage a call itself loses when it is asked again later. It keeps
the order of the calls, so each still follows the same call. A fifth (``one_5``) sends the same
requests in reverse order, blocks and calls, so each follows a different one: whether the answers
repeat because the model is steady or only because the host was in the same state.

THE RULE AGAIN, on runs that differ (``apart``). Written when ``one_4`` had lost 6 % where the runs
inside a block lose 1 %, and before any answer of ``one_5`` was read. The three reference runs are
``one_1``, ``one_4`` and ``one_5``; the rule is word for word the one above. This is the fairer
floor, and it decides: a ``k`` that holds here and not above gets its second run.

THE RULE THAT DECIDES (``nudged``). ``one_4`` and ``one_5`` turned out to be the same run, and to
differ from ``one_1`` only on the blocks asked before 00:54, when the host's log shows it began to
reuse 17 leading tokens of its cached prompt and not 5: answers repeat exactly while the host splits
a prompt at the same place, and change when it does not. No request sets that. So one more run of
every arm (``one`` 6, ``k2`` ``k4`` ``k8`` 2) sends the same words with one newline after the system
message, which makes the host evaluate every prompt afresh and tells the model nothing. Written
before any of its answers was read: the two reference runs are ``one_1`` and ``one_6``, which is the
entry's own yardstick, two one-passage runs that can differ on every block. A ``k`` holds when its
loss over both is no more than the larger loss of the two against each other, in both its runs. The
build is the largest ``k`` that holds; none, and the item closes.

WHAT IS KEPT. ``/out/calls-<digest>.jsonl``, a line per call, resumed by a hash of the exact
request: spans, counts, times, row codes, course ordinals. Never a quote, a title or an id. The
report is checked for counts only before it is printed.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import hashlib
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from sightline.config import get_settings
from sightline.detect.sources import export_file_source
from sightline.extract.base import Corpus, prompt_for
from sightline.extract.runner import RowExtractor, answer_request, thinking_for
from sightline.extract.schema import SchemaViolation, load_json, parse_response, response_schema
from sightline.llm.client import ChatResult, OllamaClient
from sightline.llm.errors import ModelHostTimeoutError, ModelResponseError
from sightline.llm.selection import ModelCard
from sightline.logging import configure_logging
from sightline.model import CourseDocument
from sightline.promptset import synthetic
from sightline.promptset.core import PACKS, Span, compare, routed_requests, score_self_test
from sightline.promptset.pilot import course_files
from sightline.rubric.shipped import shipped_pack

FORMAT = "sightline-82/1"
SHORT = 200
BLOCK = 8
CAP = 24
CAPS = {"announcement": 64}
SIZES = {"one": 1, "k2": 2, "k4": 4, "k8": 8}
#: The order within a block: the reference runs are apart, so none repeats the call before it.
FIRST = (("one", 1), ("k2", 1), ("k4", 1), ("one", 2), ("k8", 1), ("one", 3))
REFERENCE = (("one", 1), ("one", 2), ("one", 3))
#: One passage a call again, hours after the block's other calls, judged as a ``k`` is.
APART = ("one", 4)
#: The same requests with every block's calls, and the blocks, in reverse order.
REVERSED = ("one", 5)
#: The runs whose requests carry one newline more. See THE RULE THAT DECIDES.
NUDGED = (("k2", 2), ("one", 6), ("k4", 2), ("k8", 2))
OUT = Path("/out")


# -- the sample ---------------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Block:
    """Consecutive short passages of one course, row and kind. ``name`` carries no identifier."""

    name: str
    row: str
    kind: str
    extractor: RowExtractor
    passages: tuple

    def label(self, index: int) -> str:
        return f"{self.name}:{index}"

    def calls(self, arm: str) -> list[tuple[int, ...]]:
        size = SIZES[arm]
        every = range(len(self.passages))
        return [tuple(every[at : at + size]) for at in range(0, len(self.passages), size)]


def requests() -> dict:
    scope = {item.code: item.scope for item in shipped_pack(PACKS[0]).rendered_criteria()}
    return {
        r.criterion: dataclasses.replace(r, scope=scope[r.criterion])
        for r in routed_requests((PACKS[0],)).values()
    }


def read_course(file: str) -> dict[str, list]:
    """Each row's distinct passages in one cached course, in course order."""
    paths = get_settings().paths
    document = CourseDocument.from_json(paths.resolve(file).read_text(encoding="utf-8"))
    source = export_file_source(document, paths)
    read: dict[str, list] = {}
    for row, request in requests().items():
        distinct: dict[str, object] = {}
        for passage in Corpus(document, RowExtractor(request), files=source).passages():
            distinct.setdefault(passage.text, passage)
        read[row] = list(distinct.values())
    return read


def survey() -> tuple[list[Block], dict]:
    """Every block of the cached courses, and the counts of what the rows read."""
    blocks, read, short = [], Counter(), Counter()
    extractors = {row: RowExtractor(request) for row, request in requests().items()}
    files = course_files(get_settings().paths)
    with ProcessPoolExecutor(max_workers=4) as pool:
        courses = list(pool.map(read_course, files))
    for course, by_row in enumerate(courses, start=1):
        for row, passages in by_row.items():
            kinds: dict[str, list] = defaultdict(list)
            for passage in passages:
                kind = passage.artifact.kind.value
                read[(row, kind)] += 1
                if passage.words <= SHORT:
                    short[(row, kind)] += 1
                    kinds[kind].append(passage)
            for kind, some in kinds.items():
                for at in range(0, len(some), BLOCK):
                    held = tuple(some[at : at + BLOCK])
                    if len(held) > 1:
                        name = f"c{course:02d}-r{row}-{kind}-{at // BLOCK}"
                        blocks.append(Block(name, row, kind, extractors[row], held))
    counts = {
        "courses": len(files),
        "questions": sum(read.values()),
        "short": sum(short.values()),
        "in_blocks": sum(len(b.passages) for b in blocks),
        "short_by_kind": {
            kind: sum(n for (_, k), n in short.items() if k == kind)
            for kind in sorted({k for _, k in short})
        },
    }
    return blocks, counts


def sample(blocks: list[Block]) -> list[Block]:
    """Each (row, kind)'s blocks in hash order up to its cap, then one from each in turn."""
    strata: dict[tuple[str, str], list[Block]] = defaultdict(list)
    for block in sorted(blocks, key=lambda b: hashlib.sha256(b.name.encode()).hexdigest()):
        chosen = strata[(block.row, block.kind)]
        if sum(len(b.passages) for b in chosen) < CAPS.get(block.kind, CAP):
            chosen.append(block)
    turns = max(map(len, strata.values()), default=0)
    return [mine[turn] for turn in range(turns) for mine in strata.values() if turn < len(mine)]


# -- the two requests ---------------------------------------------------------------------------


def one_passage(extractor: RowExtractor, passage) -> tuple[list[dict], dict]:
    return prompt_for(extractor, passage, ask=extractor.ask), response_schema(extractor.checks)


def _swap(text: str, before: str, after: str) -> str:
    if text.count(before) != 1:
        raise SystemExit("the shipped prompt changed; the packed prompt no longer fits it")
    return text.replace(before, after)


def packed(extractor: RowExtractor, passages: list) -> tuple[list[dict], dict]:
    """The shipped prompt over several passages: the same ask and rules, said of each document."""
    keys = [f"D{n}" for n in range(1, len(passages) + 1)]
    shown, rest = [], ""
    for key, passage in zip(keys, passages, strict=True):
        messages = prompt_for(extractor, passage, ask=extractor.ask)
        body = f"\n\n---\n{passage.text}\n---\n\n"
        header, _, rest = messages[1]["content"].partition(body)
        if not rest or not header.startswith("Document: "):
            raise SystemExit("the shipped prompt changed; the packed prompt no longer fits it")
        shown.append(f"Document {key}: {header.removeprefix('Document: ')}{body}")
    rest = _swap(rest, "in the document above that", "in each document above that")
    rest = _swap(
        rest,
        "\n\nRules:\n",
        f"\n\nThere are {len(keys)} separate documents above. Take each in turn, as if it were the "
        "only one given. Answer with one JSON object holding one key per document, exactly these: "
        + ", ".join(f'"{key}"' for key in keys)
        + '. Under each key put {"findings": [...]} for that document alone.\n\nRules:\n',
    )
    rest = _swap(
        rest,
        "- Only quote text that appears in the document above.",
        "- Under a document's key, only quote text that appears in that document.",
    )
    rest = _swap(rest, "where in this document you found it", "where in that document you found it")
    rest = _swap(
        rest,
        'If this one contains none, return {"findings": []}.',
        'Where one contains none, give that document {"findings": []}.',
    )
    system = _swap(messages[0]["content"], "inside one document.", "inside documents.")
    schema = {
        "type": "object",
        "properties": {key: response_schema(extractor.checks) for key in keys},
        "required": keys,
        "additionalProperties": False,
    }
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": "".join(shown) + rest},
    ], schema


def request_of(block: Block, call: tuple[int, ...], nudged: bool) -> tuple[list[dict], dict]:
    """A call holding one passage is the shipped call, in every arm."""
    if len(call) == 1:
        messages, schema = one_passage(block.extractor, block.passages[call[0]])
    else:
        messages, schema = packed(block.extractor, [block.passages[i] for i in call])
    if nudged:
        system = messages[0] | {"content": messages[0]["content"] + "\n"}
        messages = [system, *messages[1:]]
    return messages, schema


# -- reading an answer --------------------------------------------------------------------------


def read(block: Block, call: tuple[int, ...], content: str) -> dict:
    """``quotes``: per returned quote, the passage named and ``[passage, start, end]`` wherever the
    shipped check finds it in this call. ``failed``: passages whose part could not be read."""
    if len(call) == 1:
        parts = {call[0]: content}
    else:
        keys = {f"D{n}": index for n, index in enumerate(call, start=1)}
        try:
            payload = load_json(content)
        except SchemaViolation:
            return {"quotes": [], "failed": list(call)}
        if not isinstance(payload, dict) or set(payload) - set(keys):
            return {"quotes": [], "failed": list(call)}
        parts = {keys[key]: json.dumps(part) for key, part in payload.items()}
    quotes, failed = [], [index for index in call if index not in parts]
    for index, part in parts.items():
        try:
            findings = parse_response(part, checks=block.extractor.checks)
        except SchemaViolation:
            failed.append(index)
            continue
        for finding in findings:
            found = [(i, block.extractor.accept(finding, block.passages[i])) for i in call]
            at = [[i, m.start, m.end] for i, m in found if m is not None]
            quotes.append({"named": index, "at": at})
    return {"quotes": quotes, "failed": failed}


def place(record: dict, how: str = "placed") -> list[Span]:
    """The spans one call's quotes end at. See WHERE A QUOTE IS PLACED."""
    spans = []
    for quote in record["quotes"]:
        own = [s for s in quote["at"] if s[0] == quote["named"]]
        chosen = {"placed": own or quote["at"][:1], "strict": own, "everywhere": quote["at"]}[how]
        spans += [Span(f"{record['block']}:{i}", start, end) for i, start, end in chosen]
    return spans


# -- the calls ----------------------------------------------------------------------------------


def key_of(block: Block, arm: str, run: int, call: tuple[int, ...], digest: str) -> str:
    sent = [arm, run, block.name, call, digest]
    sent.append(request_of(block, call, (arm, run) in NUDGED))
    return hashlib.sha256(json.dumps(sent, sort_keys=True).encode()).hexdigest()


def cache(digest: str) -> Path:
    return OUT / f"calls-{digest[:12]}.jsonl"


def load_calls(digest: str) -> dict[str, dict]:
    if not cache(digest).is_file():
        return {}
    lines = cache(digest).read_text(encoding="utf-8").splitlines()
    return {record["key"]: record for record in map(json.loads, lines)}


async def ask(client, card, block: Block, call: tuple[int, ...], nudged: bool) -> dict:
    messages, schema = request_of(block, call, nudged)
    figures = {"prompt_tokens": 0, "completion_tokens": 0, "host_ms": 0}
    started = time.perf_counter()
    try:
        done = await client.chat(
            card,
            messages,
            thinking=thinking_for(card),
            operation="measure.82",
            response_format=schema,
        )
    except (ModelHostTimeoutError, ModelResponseError) as exc:
        # A call that never finishes is a result of its arm. Anything else ends the run.
        answer = {"quotes": [], "failed": list(call)}
        ended = type(exc).__name__
    else:
        answer = read(block, call, done.content)
        ended = done.done_reason or "none"
        figures = {
            "prompt_tokens": done.prompt_tokens or 0,
            "completion_tokens": done.completion_tokens or 0,
            "host_ms": round(done.total_duration_ms or 0),
        }
    wall = round((time.perf_counter() - started) * 1000)
    return {**answer, **figures, "wall_ms": wall, "done": ended}


async def run(args) -> int:
    settings = get_settings()
    blocks = sample(survey()[0])[: args.first]
    plan = NUDGED if args.nudged else [(args.arm, args.run)] if args.arm else FIRST
    backwards = plan == [REVERSED]
    if backwards:
        blocks.reverse()
    stop_at = time.monotonic() + args.minutes * 60
    async with OllamaClient(
        settings.ollama_base_url, concurrency=1, context_tokens=args.num_ctx, timeout=900.0
    ) as client:
        card = await client.card(args.model)
        digest = await client.digest(args.model) or "none"
        done = load_calls(digest)
        with cache(digest).open("a", encoding="utf-8") as out:
            for number, block in enumerate(blocks, start=1):
                if time.monotonic() > stop_at:
                    print(f"time is up before block {number} of {len(blocks)}", flush=True)
                    return 3
                quotes, seconds = Counter(), Counter()
                for arm, repeat in plan:
                    calls = block.calls(arm)
                    for call in reversed(calls) if backwards else calls:
                        key = key_of(block, arm, repeat, call, digest)
                        if key not in done:
                            record = await ask(client, card, block, call, (arm, repeat) in NUDGED)
                            record |= {"key": key, "block": block.name, "arm": arm, "run": repeat}
                            record |= {"call": call, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
                            done[key] = record
                            out.write(json.dumps(record) + "\n")
                            out.flush()
                        quotes[f"{arm}.{repeat}"] += len(done[key]["quotes"])
                        seconds[f"{arm}.{repeat}"] += done[key]["wall_ms"] / 1000
                shown = " ".join(f"{a}={quotes[a]}q/{seconds[a]:.0f}s" for a in seconds)
                stamp = time.strftime("%H:%M:%S")
                print(f"{stamp} {number}/{len(blocks)} {block.name} {shown}", flush=True)
    print("complete", flush=True)
    return 0


# -- the report ---------------------------------------------------------------------------------


def loss(candidate: list[Span], references: list[list[Span]]) -> dict:
    """What ``candidate`` lost of the reference runs' quotes, and gained on them, summed."""
    made = [compare(reference, candidate) for reference in references]
    entry = {name: sum(one[name] for one in made) for name in ("reference", "lost", "gained")}
    # Passages a reference run quoted from, and those of them the candidate quotes nothing in.
    here = {s.passage for s in candidate}
    quoted = [{s.passage for s in reference} for reference in references]
    entry["places"] = sum(map(len, quoted))
    return entry | {"places_emptied": sum(len(places - here) for places in quoted)}


def share(entry: dict) -> float:
    return entry["lost"] / entry["reference"] if entry["reference"] else 0.0


def judge(candidate: list[Span], references: list[list[Span]]) -> dict:
    """THE RULE. ``references`` are the reference runs' spans over the same passages."""
    own = [
        loss(mine, [r for j, r in enumerate(references) if j != i])
        for i, mine in enumerate(references)
    ]
    entry = loss(candidate, references)
    outcome = "not measurable"
    if entry["reference"]:
        outcome = "holds" if share(entry) <= max(map(share, own)) else "loses"
    return entry | {"quotes": len(candidate), "outcome": outcome}


def waited(record: dict) -> bool:
    """Whether the host spent far longer on a call than its tokens take: queued behind another
    client. The host generates a token in about 25 ms and does not report the wait apart."""
    return record["host_ms"] > 5000 + 60 * record["completion_tokens"]


def cost(records: list[dict]) -> dict:
    return {
        "calls": len(records),
        "waited": sum(map(waited, records)),
        "wall_s": round(sum(r["wall_ms"] for r in records) / 1000),
        "host_s": round(sum(r["host_ms"] for r in records) / 1000),
        "prompt_tokens": sum(r["prompt_tokens"] for r in records),
        "completion_tokens": sum(r["completion_tokens"] for r in records),
        "longest_s": round(max((r["wall_ms"] for r in records), default=0) / 1000),
        "not_finished": sum(r["done"] != "stop" for r in records),
        "failed_passages": sum(len(r["failed"]) for r in records),
        "returned": sum(len(r["quotes"]) for r in records),
        "misattributed": sum(
            bool(q["at"]) and all(s[0] != q["named"] for s in q["at"])
            for r in records
            for q in r["quotes"]
        ),
        "discarded": sum(not q["at"] for r in records for q in r["quotes"]),
    }


def name_of(run: tuple[str, int]) -> str:
    return f"{run[0]}_{run[1]}"


def spans_in(got: dict, run: tuple[str, int], blocks: list[Block], how: str = "placed") -> list:
    return [s for b in blocks for r in got[run][b.name] for s in place(r, how)]


def table(blocks: list[Block], got: dict, references: tuple) -> dict:
    """Each reference run against the others, and every other run judged by them, on ``blocks``."""
    refs = {run: spans_in(got, run, blocks) for run in references}
    made = {"passages": sum(len(b.passages) for b in blocks)}
    for run, mine in refs.items():
        others = [spans for other, spans in refs.items() if other != run]
        made[name_of(run)] = loss(mine, others) | {"quotes": len(mine)}
    for run in got:
        if run not in refs and all(b.name in got[run] for b in blocks):
            made[name_of(run)] = judge(spans_in(got, run, blocks), list(refs.values()))
    return made


def tabulate(blocks: list[Block], got: dict, references: tuple) -> dict:
    """:func:`table` over every block, then by kind and by row, and what each run cost."""
    refs = [spans_in(got, run, blocks) for run in references]
    whole = [run for run in got if all(b.name in got[run] for b in blocks)]
    quiet = [b for b in blocks if not any(waited(r) for run in whole for r in got[run][b.name])]

    def records(run: tuple, some: list[Block]) -> list[dict]:
        return [r for b in some for r in got[run][b.name]]

    kinds = {k: [b for b in blocks if b.kind == k] for k in sorted({b.kind for b in blocks})}
    rows = {r: [b for b in blocks if b.row == r] for r in sorted({b.row for b in blocks}, key=int)}
    return {
        "all": table(blocks, got, references),
        # A quote kept only under the passage the model named, or in every passage that holds it.
        "placing": {
            how: {
                name_of(run): judge(spans_in(got, run, blocks, how), refs)
                for run in whole
                if run[0] != "one"
            }
            for how in ("strict", "everywhere")
        },
        "cost": {name_of(run): cost(records(run, blocks)) for run in whole},
        # Times that compare: the blocks where no call waited, in any run.
        "quiet_blocks": len(quiet),
        "cost_quiet": {name_of(run): cost(records(run, quiet)) for run in whole},
        "cost_by_kind": {
            kind: {name_of(run): cost(records(run, some)) for run in whole}
            for kind, some in kinds.items()
        },
        "by_kind": {kind: table(some, got, references) for kind, some in kinds.items()},
        "by_row": {row: table(some, got, references) for row, some in rows.items()},
    }


def resampled(blocks: list[Block], got: dict, references: tuple, times: int = 1000) -> dict:
    """In how many of ``times`` draws of the blocks, with replacement, each ``k`` holds. A quote
    never crosses a block, so a draw's losses are the sum of its blocks' losses."""
    arms = [run for run in got if run[0] != "one"]

    def losses(block: Block) -> dict:
        spans = {a: [s for r in got[a][block.name] for s in place(r)] for a in [*references, *arms]}
        refs = {a: [spans[b] for b in references if b != a] for a in spans}
        return {a: loss(spans[a], refs[a]) for a in spans}

    each = [losses(block) for block in blocks]
    draw = random.Random(82)
    held: Counter = Counter({name_of(run): 0 for run in arms})
    for _ in range(times):
        some = draw.choices(each, k=len(each))
        total = {
            a: {name: sum(one[a][name] for one in some) for name in ("reference", "lost")}
            for a in [*references, *arms]
        }
        floor = max(share(total[a]) for a in references)
        for arm in arms:
            held[name_of(arm)] += share(total[arm]) <= floor
    return dict(held)


def same_answers(blocks: list[Block], got: dict) -> dict[str, int]:
    """Calls of each pair of one-passage runs that generated the same number of tokens."""
    runs = [name for name in got if name[0] == "one"]
    tokens = {
        name: {
            (b.name, *r["call"]): r["completion_tokens"] for b in blocks for r in got[name][b.name]
        }
        for name in runs
    }
    return {
        f"{a[1]}_and_{b[1]}": sum(tokens[a][c] == tokens[b][c] for c in tokens[a])
        for i, a in enumerate(runs)
        for b in runs[i + 1 :]
    }


_NAME = re.compile(r"\A[A-Za-z0-9_.:/@+-]{1,80}\Z")
_WORDS = {"outcome": {"holds", "loses", "not measurable"}, "format": {FORMAT}}


def counts_only(value, key: str = "") -> None:
    """Refuse anything but counts, row codes, kinds, arm names and the model's identity."""
    if isinstance(value, dict):
        for name, item in value.items():
            if not _NAME.match(name):
                raise SystemExit(f"counts-only: key {name!r}")
            counts_only(item, name)
    elif isinstance(value, str):
        named = key in {"model", "model_digest"} and _NAME.match(value)
        if not named and value not in _WORDS.get(key, ()):
            raise SystemExit(f"counts-only: a string under {key!r}")
    elif not isinstance(value, int) or isinstance(value, bool):
        raise SystemExit(f"counts-only: {type(value).__name__} under {key!r}")


def report(args) -> int:
    every, counts = survey()
    blocks = sample(every)
    calls = load_calls(args.digest)
    got: dict = {}
    for arm, number in [*FIRST, APART, REVERSED, *NUDGED]:
        for block in blocks:
            keys = [key_of(block, arm, number, call, args.digest) for call in block.calls(arm)]
            if all(key in calls for key in keys):
                got.setdefault((arm, number), {})[block.name] = [calls[key] for key in keys]
    answered = [b for b in blocks if all(b.name in got.get(run, {}) for run in FIRST)]
    if not answered:
        raise SystemExit("no block is answered in every arm yet")
    payload = {
        "format": FORMAT,
        "model": args.model,
        "model_digest": args.digest[:12],
        "context_tokens": args.num_ctx,
        "short_words": SHORT,
        "survey": counts,
        "sample": {
            "blocks": len(blocks),
            "passages": sum(len(b.passages) for b in blocks),
            "blocks_answered": len(answered),
            "full_blocks_answered": sum(len(b.passages) == BLOCK for b in answered),
        },
        "in_block": table(answered, got, REFERENCE),
    }

    def complete(*runs: tuple) -> bool:
        return all(b.name in got.get(run, {}) for b in answered for run in runs)

    if complete(APART, REVERSED):
        payload["apart"] = table(answered, got, (REFERENCE[0], APART, REVERSED))
    if complete(*NUDGED):
        decides = (REFERENCE[0], NUDGED[1])
        payload["nudged"] = tabulate(answered, got, decides)
        payload["nudged"]["holds_in_1000_draws"] = resampled(answered, got, decides)
        payload["same_token_count"] = same_answers(answered, got)
    counts_only(payload)
    print(json.dumps(payload, indent=1))
    return 0


# -- self-test ----------------------------------------------------------------------------------


class Host:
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
    found = synthetic.load()

    # 1. The reference request is the shipped row pass's, to the byte.
    group = next(g for g in found.groups if g.request.checks)
    host = Host()
    card = ModelCard(name="fake", capabilities=("completion", "tools", "thinking"))
    index = group.documents[0]
    asyncio.run(
        answer_request(group.request, found.documents[index], host, card, require_usable=False)
    )
    checked = RowExtractor(group.request)
    keys = [k for (at, _), some in found.placed.items() if at == index for k in some]
    mine = [one_passage(checked, found.passages[key]) for key in keys]

    def lines(sent) -> set[str]:
        return {json.dumps(item, sort_keys=True) for item in sent}

    check("the reference sends the shipped requests", lines(mine) == lines(host.sent) != set())

    # 2. The packed prompt shows each passage once under its own header, and the ask once.
    distinct = {p.text: p for p in found.passages.values() if 5 < p.words <= SHORT}
    alone = [p for p in distinct.values() if sum(p.text in other for other in distinct) == 1]
    plain = RowExtractor(next(g.request for g in found.groups if not g.request.checks))
    blocks = [
        Block("c01-r1-page-0", "1", "page", plain, tuple(alone[:8])),
        Block("c01-r2-quiz-0", "2", "quiz", checked, tuple(alone[8:15])),
    ]
    check("two blocks of distinct passages", [len(b.passages) for b in blocks] == [8, 7])
    for block in blocks:
        every = range(len(block.passages))
        for arm in SIZES:
            check("each passage once", [i for c in block.calls(arm) for i in c] == list(every))
        messages, schema = packed(block.extractor, list(block.passages))
        plain_sent, nudged_sent = (request_of(block, tuple(every), n) for n in (False, True))
        check("a plain request", plain_sent == (messages, schema))
        added = plain_sent[0][0]["content"] + "\n" == nudged_sent[0][0]["content"]
        check("one newline more", added and plain_sent[0][1:] == nudged_sent[0][1:])
        user = messages[1]["content"]
        for n, passage in enumerate(block.passages, start=1):
            check("a passage is shown once", user.count(f"\n---\n{passage.text}\n---\n") == 1)
            head = f"Document D{n}: {passage.label} — a course "
            check("under its own header", user.count(head) == 1)
            check("in its order", user.index(head) < user.index(passage.text))
        check("the criterion once", user.count(block.extractor.request.text) == 1)
        check("a key per passage", len(schema["required"]) == len(block.passages))

    # 3. Answers read back through the real parser and quote check, and scored both ways.
    def words(passage) -> str:
        return passage.text[:60].rsplit(" ", 1)[0]

    def finding(block: Block, quote: str) -> dict:
        made = {"quote": quote, "location": "here"}
        return made | ({"checks": []} if block.extractor.checks else {})

    def answered(arm: str, change=None) -> dict[str, list[dict]]:
        made = {}
        for block in blocks:
            made[block.name] = []
            for call in block.calls(arm):
                payload = {
                    f"D{n}": {"findings": [finding(block, words(block.passages[i]))]}
                    for n, i in enumerate(call, start=1)
                }
                if change is not None and block is blocks[0] and call[0] == 0:
                    change(payload)
                content = json.dumps(payload["D1"] if len(call) == 1 else payload)
                figures = {"wall_ms": 1, "host_ms": 1, "prompt_tokens": 1, "completion_tokens": 1}
                record = read(block, call, content) | figures
                made[block.name].append(record | {"done": "stop", "block": block.name})
        return made

    def tried(change=None) -> dict:
        got = {run: answered("one") for run in REFERENCE}
        return tabulate(blocks, got | {("k4", 1): answered("k4", change)}, REFERENCE)

    same = tried()
    check("an equal answer holds", same["all"]["k4_1"]["outcome"] == "holds")
    check(
        "and loses and gains nothing",
        not same["all"]["k4_1"]["lost"] + same["all"]["k4_1"]["gained"],
    )
    check("over every quote", same["all"]["k4_1"]["reference"] == 3 * 15)

    def drop(payload):
        payload["D2"]["findings"] = []

    def swap(payload):
        payload["D1"]["findings"] += payload["D2"]["findings"]
        payload["D2"]["findings"] = []

    def invent(payload):
        payload["D2"]["findings"][0]["quote"] = "Words no passage here holds anywhere at all."

    def omit(payload):
        del payload["D2"]

    def stray(payload):
        payload["D9"] = {"findings": []}

    wanted = {  # lost of the three runs' quotes, strict loss, misattributed, discarded, failed
        drop: (3, 3, 0, 0, 0),
        swap: (0, 3, 1, 0, 0),
        invent: (3, 3, 0, 1, 0),
        omit: (3, 3, 0, 0, 1),
        stray: (12, 12, 0, 0, 4),
    }
    for change, expected in wanted.items():
        made = tried(change)
        entry = made["all"]["k4_1"]
        paid = made["cost"]["k4_1"]
        figures = (entry["lost"], made["placing"]["strict"]["k4_1"]["lost"], paid["misattributed"])
        figures += (paid["discarded"], paid["failed_passages"])
        check(f"{change.__name__}: {figures}", figures == expected)
        check(change.__name__, entry["outcome"] == ("loses" if expected[0] else "holds"))
        want = {swap: 0, stray: 12}.get(change, 3)
        check("the passages left with no quote", entry["places_emptied"] == want)
        check("the other row is untouched", made["by_row"]["2"]["k4_1"]["lost"] == 0)
        check("and the changed one is seen", made["by_kind"]["page"]["k4_1"]["lost"] == expected[0])
    broken = read(blocks[0], (0, 1), '{"D1": {"findings": [')
    check("a broken answer fails every passage", broken["failed"] == [0, 1])

    # 4. Noise is allowed for, and only as much as there is.
    a, b, c, d = (Span("p", n, n + 5) for n in (0, 10, 20, 30))
    noisy = [[a, b, c], [a, b, d], [a, c, d]]
    check("a loss within the noise holds", judge([a, b, c], noisy)["outcome"] == "holds")
    check("a loss above it loses", judge([a], noisy)["outcome"] == "loses")
    check("no reference is no result", judge([a], [[], [], []])["outcome"] == "not measurable")

    # The draws: packs that lose nothing hold in every draw, packs that lose most hold in none.
    lines = {name: answered("one") for name in REFERENCE}
    poor = {b.name: [r | {"quotes": []} for r in answered("k4")[b.name]] for b in blocks}
    drawn = resampled(blocks, lines | {("k4", 1): answered("k4"), ("k4", 2): poor}, REFERENCE, 20)
    check("the draws", drawn == {"k4_1": 20, "k4_2": 0})

    # 5. The gate on what leaves.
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
    commands.choices["run"].add_argument("--arm", choices=list(SIZES), help="One arm alone.")
    commands.choices["run"].add_argument("--run", type=int, choices=(2, 4, 5), default=2)
    commands.choices["run"].add_argument("--nudged", action="store_true")
    commands.choices["run"].add_argument("--first", type=int, help="Only the first N blocks.")
    commands.choices["report"].add_argument("--digest", required=True)
    args = parser.parse_args()
    configure_logging(level="ERROR", fmt="json", stream=sys.stderr)
    self_test()
    if args.command == "selftest":
        print("self-test passed")
        return 0
    if args.command == "plan":
        every, counts = survey()
        chosen = sample(every)
        print(json.dumps(counts))
        print(f"{len(chosen)} blocks, {sum(len(b.passages) for b in chosen)} passages")
        for arm in SIZES:
            print(arm, sum(len(b.calls(arm)) for b in chosen), "calls a run")
        print(Counter((b.row, b.kind) for b in chosen))
        return 0
    return asyncio.run(run(args)) if args.command == "run" else report(args)


if __name__ == "__main__":
    raise SystemExit(main())
