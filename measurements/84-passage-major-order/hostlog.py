"""The model host's own log of each call's prompt: numbers only (item 84).

    ssh <host> 'docker logs --since 8h ollama 2>&1' | python3 hostlog.py > hostlog.jsonl

A line per finished generation: ``at`` (UTC, as the harness stamps its calls), ``prompt`` tokens,
``shared`` (the longest run of leading tokens the prompt has in common with the prompt before it or
with any the host keeps), ``reused`` (where the host resumed), ``evaluated`` and ``generated``
tokens, and ``saved`` (the prompt positions it kept a state for). ``shared`` less ``reused`` is what
the host had and could not use. The log holds no prompt text, and nothing but these is written.

It checks itself on a made-up log before it reads, in both directions.
"""

from __future__ import annotations

import json
import re
import sys
import time

SHARED = (
    re.compile(r"checking sim = [\d.]+ \((\d+)/\d+\)"),
    re.compile(r"prompt with length\s+\d+, lcp =\s+(\d+)"),
)
TASK = re.compile(r"id\s+\d+ \| task (\d+) \| (.*)")
PROMPT = re.compile(r"new prompt, .*task\.n_tokens = (\d+)")
REUSED = re.compile(r"cached n_tokens = (\d+)")
SAVED = re.compile(r"created context checkpoint .*n_tokens = (\d+)")
EVALUATED = re.compile(r"prompt eval time =\s+[\d.]+ ms /\s+(\d+) tokens")
GENERATED = re.compile(r"^\s*eval time =\s+[\d.]+ ms /\s+(\d+) tokens")
ENDED = re.compile(r'\[GIN\] (\S+) - (\S+) \| 200 \|.*POST\s+"/api/chat"')


def parse(lines) -> list[dict]:
    calls: list[dict] = []
    shared, now, finished = 0, None, None
    for line in lines:
        for pattern in SHARED:
            if match := pattern.search(line):
                shared = max(shared, int(match[1]))
        if match := TASK.search(line):
            body = match[2]
            if found := PROMPT.search(body):
                now = {"prompt": int(found[1]), "shared": shared, "saved": []}
                shared = 0
            elif now is None:
                continue
            elif found := REUSED.search(body):
                now.setdefault("reused", int(found[1]))
            elif found := SAVED.search(body):
                now["saved"].append(int(found[1]))
            elif found := EVALUATED.search(body):
                now["evaluated"] = int(found[1])
            elif found := GENERATED.search(body):
                now["generated"] = int(found[1])
                finished, now = now, None
        if (match := ENDED.search(line)) and finished is not None:
            local = time.strptime(f"{match[1]} {match[2]}", "%Y/%m/%d %H:%M:%S")
            at = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.mktime(local)))
            if {"reused", "evaluated"} <= set(finished):
                calls.append({"at": at, **finished})
            finished = None
    return calls


def self_test() -> None:
    def call(task: int, reused: int, total: int, ended: bool = True) -> list[str]:
        slot = f"slot x: id  0 | task {task} |"
        made = [
            "slot select: id  0 | task -1 |  - checking sim = 0.5 (700/1500) > 0.100",
            "srv find_better:    - prompt with length     939, lcp =     900, f_keep = 0.9",
            f"{slot} new prompt, n_ctx_slot = 32768, n_keep = 4, task.n_tokens = {total}",
            f"{slot} cached n_tokens = {reused}, memory_seq_rm [{reused}, end)",
            f"{slot} created context checkpoint 1 of 32 (pos_min = 1, n_tokens = 476, size = 7)",
            f"{slot} cached n_tokens = 476, memory_seq_rm [476, end)",
            f"{slot} prompt eval time =    1866.12 ms /  {total - reused} tokens (    2.26 ms)",
            f"{slot}        eval time =     374.81 ms /    18 tokens (   22.05 ms per token)",
        ]
        done = '[GIN] 2026/12/24 - 05:10:59 | 200 |  2.25s |  10.0.0.1 | POST     "/api/chat"'
        return [*made, done] if ended else made

    got = parse(call(1, 5, 1500) + call(2, 476, 1500, ended=False) + call(3, 17, 1501))
    want = {"prompt": 1500, "shared": 900, "saved": [476], "reused": 5, "evaluated": 1495}
    if len(got) != 2 or {k: got[0][k] for k in want} != want or got[0]["generated"] != 18:
        raise SystemExit(f"self-test failed: {got}")
    if (got[1]["reused"], got[1]["evaluated"]) != (17, 1484):
        raise SystemExit("self-test failed: a call that did not end was mixed into the next")
    if parse(["nothing here"]):
        raise SystemExit("self-test failed: a call was read from an empty log")


if __name__ == "__main__":
    self_test()
    for made in parse(sys.stdin):
        print(json.dumps(made))
