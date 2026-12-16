"""Item 74: do embeddings group paraphrased passages correctly, and how fast?

A measurement harness, not a feature. Nothing here is imported by the application.

WHAT IT DOES
------------
For each review file it is given, for each routed row, it takes the row's verified quotes
(``extraction.rows[].result.evidence``), applies item 73's grouping
(:func:`sightline.extract.groups.group_passages`), and embeds each group's shown text (the verbatim
quote at its first place) with each model in :data:`MODELS`. It then clusters the row's groups at
every cut-off in :data:`CUTOFFS` by cosine similarity, two ways:

* **leader** — the way a build would print a cluster (*one member verbatim, and N similar
  passages*). Groups are taken in 73's order (most places first, then course order). Each joins the
  existing cluster whose leader it is most similar to, when that similarity is at least the cut-off
  (ties: the earlier cluster); otherwise it leads a new cluster. Every member is therefore at least
  the cut-off from the one member a reader would see.
* **single** — connected components of the graph "similarity at least the cut-off". Reported only
  to show how far chaining would carry a merge: ``worst`` is the lowest similarity between any two
  members of one single-linkage cluster.

And one comparison that needs no model, **containment**: leader clustering where two groups are
"similar" when one's :func:`passage_key` is a whole-word run inside the other's (*email me* inside
*email me or use Teams chat*), which is the near-repeat item 73 named and left out.

WHAT IT REPORTS (``aggregate``), per model and cut-off
-----------------------------------------------------
* groups → clusters for every row, and the share merged, ``(groups - clusters) / groups``;
* merged pairs (leader, member) by similarity band, which is the population the hand-check sample
  is drawn from;
* seconds per embedding call (wall, client side, and the host's ``total_duration``), seconds per
  text, and seconds per course (the sum of a course's calls for that model).

Counts only. ``aggregate`` refuses to write an aggregates file that contains any quote text.

THE HAND-CHECK SAMPLE (``aggregate --sheet-dir``)
------------------------------------------------
Merged leader pairs, stratified by similarity band (:data:`BANDS`), up to :data:`PER_BAND` per
model and band, drawn with a fixed seed, de-duplicated across models (``key.csv`` names the
model each pair was drawn for, and ``score`` uses only those). ``sheet.csv`` carries only the
two texts and an empty ``mark`` column, in shuffled order, so the marks are blind to the model and
the similarity. ``key.csv`` joins each pair id to its file, row, both models' similarities and the
cut-offs at which each model merges it. Both hold quotes: they go to a run directory outside the
repository and are never committed. ``score`` reads a marked sheet with its key and the aggregates
and reports, per model and cut-off, the marked pairs and an estimate of the share of merges marked
*same*, weighting each band by its share of that cut-off's merges.

RUNNING IT
----------
On this repository's files, from the repository root::

    uv run python measurements/74-embedding-groups/measure.py run \
        --file sample=examples/sample-report/review.json > RUN/sample.json

On review files inside the application container, read in place (the container's image may predate
item 73, so ``bundle`` writes one script with 73's ``groups.py`` inlined, byte for byte)::

    uv run python measurements/74-embedding-groups/measure.py bundle \
        | docker exec -i sightline python - run --find /data/runs > RUN/pilot.json

Then ``aggregate RUN/sample.json RUN/pilot.json --out aggregates.json --sheet-dir RUN``. ``run``
opens review files read-only and writes only to stdout. The model host is ``OLLAMA_BASE_URL`` (or
``--endpoint``). Calls are made one at a time.

SELF-TEST
---------
``run`` refuses to report unless :func:`selftest` passes: the fast cosine against a naive one, both
clusterings against brute-force references and their degenerate cut-offs, 73's grouping on a planted
pair, and for each model that an identical text embeds identically and that a paraphrase is closer
than an unrelated sentence (a model that returns noise, or one vector for everything, fails).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import statistics
import sys
import time
import types
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Any

MODELS = ("bge-m3:567m", "nomic-embed-text:latest")
#: nomic-embed-text is trained with task prefixes; ``clustering:`` is the one for this task.
PREFIX = {"nomic-embed-text:latest": "clustering: "}
CUTOFFS = (0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.96, 0.97)
#: Band edges for the hand-check sample: [0.80, 0.85), ... [0.97, 1.0].
BANDS = (*CUTOFFS, 1.0)
PER_BAND = 10
SEED = 74
BATCH = 32
NUM_CTX = 8192
TIMEOUT = 900
#: nomic is not otherwise kept loaded on the shared host; let it go after the run.
KEEP_ALIVE = {"nomic-embed-text:latest": "5m"}

#: Relative to this file, read only by ``bundle`` (in the container ``__file__`` is ``<stdin>``).
GROUPS_RELATIVE = ("src", "sightline", "extract", "groups.py")


# --------------------------------------------------------------------------------------------
# 73's grouping: imported, or installed from the source text ``bundle`` inlined.


def _groups_module() -> tuple[Any, str]:
    inlined = globals().get("_GROUPS_SOURCE")
    if inlined is None:
        from sightline.extract import groups

        source = Path(groups.__file__).read_text(encoding="utf-8")
        return groups, hashlib.sha256(source.encode()).hexdigest()
    import sightline.extract  # noqa: F401  (the package the inlined module's imports resolve in)

    module = types.ModuleType("sightline.extract.groups")
    module.__package__ = "sightline.extract"
    module.__file__ = "<item-74 inline of src/sightline/extract/groups.py>"
    sys.modules[module.__name__] = module
    exec(compile(inlined, "groups.py", "exec"), module.__dict__)  # noqa: S102
    return module, hashlib.sha256(inlined.encode()).hexdigest()


# --------------------------------------------------------------------------------------------
# Arithmetic.


def unit(vector: Sequence[float]) -> list[float]:
    norm = math.sqrt(math.sumprod(vector, vector))
    return [x / norm for x in vector] if norm else list(vector)


def naive_cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb)


def similarity_matrix(units: Sequence[Sequence[float]]) -> list[list[float]]:
    n = len(units)
    sims = [[1.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            s = math.sumprod(units[i], units[j])
            sims[i][j] = sims[j][i] = s
    return sims


def leader_clusters(sims: Sequence[Sequence[float]], cut: float) -> list[list[int]]:
    """Clusters as index lists, leader first, in creation order. See the module docstring."""
    clusters: list[list[int]] = []
    for g in range(len(sims)):
        best, best_sim = None, None
        for c, members in enumerate(clusters):
            s = sims[members[0]][g]
            if s >= cut and (best_sim is None or s > best_sim):
                best, best_sim = c, s
        if best is None:
            clusters.append([g])
        else:
            clusters[best].append(g)
    return clusters


def single_clusters(sims: Sequence[Sequence[float]], cut: float) -> list[list[int]]:
    parent = list(range(len(sims)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i in range(len(sims)):
        for j in range(i + 1, len(sims)):
            if sims[i][j] >= cut:
                parent[find(i)] = find(j)
    out: dict[int, list[int]] = {}
    for i in range(len(sims)):
        out.setdefault(find(i), []).append(i)
    return sorted(out.values())


def bfs_components(sims: Sequence[Sequence[float]], cut: float) -> list[list[int]]:
    """A naive reference for :func:`single_clusters`."""
    seen: set[int] = set()
    out = []
    for start in range(len(sims)):
        if start in seen:
            continue
        stack, comp = [start], []
        seen.add(start)
        while stack:
            x = stack.pop()
            comp.append(x)
            for y in range(len(sims)):
                if y not in seen and sims[x][y] >= cut:
                    seen.add(y)
                    stack.append(y)
        out.append(sorted(comp))
    return sorted(out)


def contained(a: str, b: str) -> bool:
    """Whether one passage key is a whole-word run inside the other (and they differ)."""
    if a == b:
        return False
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    return f" {short} " in f" {long} "


def band_of(s: float) -> int | None:
    for k in range(len(BANDS) - 1):
        top = BANDS[k + 1]
        if BANDS[k] <= s < top or (k == len(BANDS) - 2 and s >= BANDS[k]):
            return k
    return None


# --------------------------------------------------------------------------------------------
# The model host.


def embed(endpoint: str, model: str, texts: Sequence[str]) -> tuple[list[list[float]], dict]:
    body: dict[str, Any] = {
        "model": model,
        "input": [PREFIX.get(model, "") + t for t in texts],
        "options": {"num_ctx": NUM_CTX},
    }
    if model in KEEP_ALIVE:
        body["keep_alive"] = KEEP_ALIVE[model]
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/api/embed",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    start = time.monotonic()
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310
        payload = json.load(response)
    wall = time.monotonic() - start
    vectors = payload["embeddings"]
    if len(vectors) != len(texts):
        raise RuntimeError(f"{model}: {len(texts)} texts in, {len(vectors)} vectors out")
    return vectors, {
        "texts": len(texts),
        "wall_s": round(wall, 4),
        "host_s": round(payload.get("total_duration", 0) / 1e9, 4),
        "load_s": round(payload.get("load_duration", 0) / 1e9, 4),
        "prompt_tokens": payload.get("prompt_eval_count"),
    }


def host_facts(endpoint: str) -> dict:
    def get(path: str) -> Any:
        with urllib.request.urlopen(endpoint.rstrip("/") + path, timeout=30) as r:  # noqa: S310
            return json.load(r)

    tags = {m["name"]: m["digest"][:12] for m in get("/api/tags")["models"]}
    return {"version": get("/api/version")["version"], "digests": {m: tags.get(m) for m in MODELS}}


# --------------------------------------------------------------------------------------------
# Self-test: refuses to report when it fails.


def selftest(endpoint: str, groups_mod: Any) -> dict:
    failures = []
    rng = random.Random(SEED)
    vecs = [[rng.uniform(-1, 1) for _ in range(16)] for _ in range(12)]
    units = [unit(v) for v in vecs]
    sims = similarity_matrix(units)
    worst = max(
        abs(sims[i][j] - naive_cosine(vecs[i], vecs[j])) for i in range(12) for j in range(12)
    )
    if worst > 1e-9:
        failures.append(f"fast cosine differs from naive by {worst}")
    for cut in (-1.01, -0.2, 0.0, 0.2, 0.5, 1.01):
        if single_clusters(sims, cut) != bfs_components(sims, cut):
            failures.append(f"single linkage differs from BFS at {cut}")
        lead = leader_clusters(sims, cut)
        if sorted(i for c in lead for i in c) != list(range(12)):
            failures.append(f"leader clustering lost or duplicated a group at {cut}")
        if any(sims[c[0]][m] < cut for c in lead for m in c[1:]):
            failures.append(f"a leader member below the cut-off at {cut}")
    if len(leader_clusters(sims, 1.01)) != 12 or len(single_clusters(sims, 1.01)) != 12:
        failures.append("a cut-off above 1 merged something")
    if len(leader_clusters(sims, -1.01)) != 1 or len(single_clusters(sims, -1.01)) != 1:
        failures.append("a cut-off below -1 left more than one cluster")
    if not contained("email me", "email me or use teams chat") or contained("mail me", "email me"):
        failures.append("containment is not whole-word")

    from sightline.detect.base import Location  # noqa: F401  (73's module depends on it)
    from sightline.extract.base import Evidence

    planted = [
        Evidence.from_dict(
            {
                "extractor": "t",
                "tier": "B",
                "quote": q,
                "location": {
                    "artifact_id": f"page:{i}",
                    "artifact_kind": "page",
                    "title": "Synthetic",
                    "canvas_path": f"/courses/1/pages/p{i}",
                    "link_exact": True,
                },
                "occurrences": 1,
                "model_stated_location_unverified": "",
            }
        )
        for i, q in enumerate(("Week 3: reply by Friday.", "week 12 -- Reply by friday", "Other."))
    ]
    planted_groups = groups_mod.group_passages(planted)
    if [len(g.members) for g in planted_groups] != [2, 1]:
        failures.append("73's grouping did not join the planted pair")

    a = "Email me or use Teams chat if you have questions about the assignment."
    para = "If you have questions about the assignment, send me an email or a Teams message."
    other = "The final exam is worth thirty percent of the course grade."
    models = {}
    for model in MODELS:
        vectors, _ = embed(endpoint, model, [a, a, para, other])
        u = [unit(v) for v in vectors]
        same = math.sumprod(u[0], u[1])
        close = math.sumprod(u[0], u[2])
        far = math.sumprod(u[0], u[3])
        models[model] = {
            "identical": round(same, 6),
            "paraphrase": round(close, 4),
            "unrelated": round(far, 4),
        }
        if same < 0.999:
            failures.append(f"{model}: one text embedded twice gives cosine {same}")
        if not close > far + 0.05:
            failures.append(f"{model}: paraphrase {close} is not closer than unrelated {far}")
    if failures:
        raise SystemExit("self-test failed, nothing reported:\n  " + "\n  ".join(failures))
    return {"passed": True, "models": models}


# --------------------------------------------------------------------------------------------
# run


def load_rows(path: Path) -> tuple[str, list[tuple[str, str, list[Any]]]]:
    from sightline.extract.base import Evidence

    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    rows = []
    for row in payload["extraction"]["rows"]:
        evidence = [Evidence.from_dict(e) for e in row["result"].get("evidence") or ()]
        rows.append((str(row["criterion"]), str(row["tier"]), evidence))
    return str(payload["pack"]["id"]), rows


def measure_file(endpoint: str, label: str, path: Path, groups_mod: Any) -> tuple[dict, list[dict]]:
    pack, rows = load_rows(path)
    grouped = []
    for code, tier, evidence in rows:
        if evidence:
            grouped.append((code, tier, len(evidence), groups_mod.group_passages(evidence)))
    texts = {code: [g.shown.quote for g in groups] for code, _, _, groups in grouped}
    keys = {code: [g.key for g in groups] for code, _, _, groups in grouped}
    result: dict[str, Any] = {
        "label": label,
        "pack": pack,
        "rows_routed": len(rows),
        "rows_quoted": len(grouped),
        "quotes": sum(n for _, _, n, _ in grouped),
        "groups": sum(len(g) for _, _, _, g in grouped),
        "rows": {
            code: {"tier": tier, "quotes": n, "groups": len(g)} for code, tier, n, g in grouped
        },
        "models": {},
    }

    # Containment, no model.
    cont: dict[str, int] = {}
    cont_sims: dict[str, list[list[float]]] = {}
    for code, kk in keys.items():
        sims = [
            [1.0 if i == j or contained(kk[i], kk[j]) else 0.0 for j in range(len(kk))]
            for i in range(len(kk))
        ]
        cont_sims[code] = sims
        cont[code] = len(leader_clusters(sims, 0.5))
    result["containment"] = {"clusters": cont, "total": sum(cont.values())}

    all_sims: dict[str, dict[str, list[list[float]]]] = {}
    for model in MODELS:
        calls = []
        sims_by_row = {}
        for code, row_texts in texts.items():
            vectors: list[list[float]] = []
            for start in range(0, len(row_texts), BATCH):
                got, call = embed(endpoint, model, row_texts[start : start + BATCH])
                vectors.extend(got)
                calls.append(call)
            sims_by_row[code] = similarity_matrix([unit(v) for v in vectors])
        all_sims[model] = sims_by_row
        per_cut = {}
        for cut in CUTOFFS:
            leader = {code: leader_clusters(s, cut) for code, s in sims_by_row.items()}
            single = {code: single_clusters(s, cut) for code, s in sims_by_row.items()}
            worst = []
            for code, clusters in single.items():
                s = sims_by_row[code]
                for c in clusters:
                    if len(c) > 1:
                        worst.append(min(s[i][j] for i in c for j in c if i < j))
            bands = [0] * (len(BANDS) - 1)
            contained_pairs = 0
            for code, clusters in leader.items():
                for c in clusters:
                    for m in c[1:]:
                        bands[band_of(sims_by_row[code][c[0]][m])] += 1
                        contained_pairs += cont_sims[code][c[0]][m] > 0
            per_cut[f"{cut:.2f}"] = {
                "leader": {code: len(c) for code, c in leader.items()},
                "leader_total": sum(len(c) for c in leader.values()),
                "largest_leader_cluster": max(
                    (len(x) for c in leader.values() for x in c), default=0
                ),
                "single_total": sum(len(c) for c in single.values()),
                "single_worst_pair": round(min(worst), 4) if worst else None,
                "merged_pairs_by_band": bands,
                "merged_pairs_contained": contained_pairs,
            }
        result["models"][model] = {"calls": calls, "cutoffs": per_cut}

    # Every leader pair either model merges at any cut-off, with both models' similarities.
    pairs: dict[tuple[str, int, int], dict] = {}
    for model in MODELS:
        for cut in CUTOFFS:
            for code, s in all_sims[model].items():
                for c in leader_clusters(s, cut):
                    for m in c[1:]:
                        key = (code, c[0], m)
                        entry = pairs.setdefault(
                            key,
                            {
                                "file": label,
                                "row": code,
                                "a": texts[code][c[0]],
                                "b": texts[code][m],
                                "sims": {x: round(all_sims[x][code][c[0]][m], 4) for x in MODELS},
                                "contained": bool(cont_sims[code][c[0]][m]),
                                "merged": {x: [] for x in MODELS},
                            },
                        )
                        entry["merged"][model].append(f"{cut:.2f}")
    return result, list(pairs.values())


def command_run(args: argparse.Namespace) -> None:
    endpoint = args.endpoint or os.environ.get("OLLAMA_BASE_URL")
    if not endpoint:
        raise SystemExit("Name the model host with --endpoint or OLLAMA_BASE_URL.")
    groups_mod, groups_sha = _groups_module()
    files: list[tuple[str, Path]] = []
    for spec in args.file or ():
        label, _, path = spec.partition("=")
        files.append((label, Path(path)))
    if args.find:
        found = sorted(
            Path(args.find).glob("*/courses/*/review.json"), key=lambda p: p.stat().st_mtime
        )
        files.extend((f"pilot-{i}", p) for i, p in enumerate(found, 1))
    if not files:
        raise SystemExit("Name review files with --file LABEL=PATH or --find DIR.")
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    meta = {
        "started": started,
        "host": host_facts(endpoint),
        "groups_source_sha256": groups_sha,
        "cutoffs": list(CUTOFFS),
        "bands": list(BANDS),
        "batch": BATCH,
        "num_ctx": NUM_CTX,
        "prefix": PREFIX,
    }
    meta["selftest"] = selftest(endpoint, groups_mod)
    out_files, out_pairs = [], []
    for label, path in files:
        measured, pairs = measure_file(endpoint, label, path, groups_mod)
        out_files.append(measured)
        out_pairs.extend(pairs)
        print(
            f"{label}: {measured['quotes']} quotes, {measured['groups']} groups",
            file=sys.stderr,
            flush=True,
        )
    meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    json.dump({"meta": meta, "files": out_files, "pairs": out_pairs}, sys.stdout)


# --------------------------------------------------------------------------------------------
# aggregate, score


def _call_stats(calls: Sequence[dict]) -> dict:
    warm = [c for c in calls if c["load_s"] < 0.1] or list(calls)
    texts = sum(c["texts"] for c in calls)
    wall = sum(c["wall_s"] for c in calls)
    return {
        "calls": len(calls),
        "texts": texts,
        "cold_calls": len(calls) - len(warm) if len(warm) != len(calls) else 0,
        "median_wall_s_per_call": round(statistics.median(c["wall_s"] for c in warm), 3),
        "max_wall_s_per_call": round(max(c["wall_s"] for c in calls), 3),
        "median_host_s_per_call": round(statistics.median(c["host_s"] for c in warm), 3),
        "wall_s_per_text": round(wall / texts, 4) if texts else None,
        "wall_s_course": round(wall, 2),
        "prompt_tokens": sum(c["prompt_tokens"] or 0 for c in calls),
    }


def command_aggregate(args: argparse.Namespace) -> None:
    runs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.raw]
    files, pairs, metas = [], [], []
    for run in runs:
        metas.append(run["meta"])
        pairs.extend(run["pairs"])
        for f in run["files"]:
            f = dict(f)
            f["models"] = {
                m: {"timing": _call_stats(v["calls"]), "cutoffs": v["cutoffs"]}
                for m, v in f["models"].items()
            }
            for v in f["models"].values():
                for c in v["cutoffs"].values():
                    c["share_merged"] = (
                        round((f["groups"] - c["leader_total"]) / f["groups"], 4)
                        if f["groups"]
                        else None
                    )
            f["containment"]["share_merged"] = (
                round((f["groups"] - f["containment"]["total"]) / f["groups"], 4)
                if f["groups"]
                else None
            )
            files.append(f)
    population: dict[str, dict[str, list[int]]] = {
        m: {f"{c:.2f}": [0] * (len(BANDS) - 1) for c in CUTOFFS} for m in MODELS
    }
    for f in files:
        if not f["label"].startswith("pilot"):
            continue
        for m in MODELS:
            for c, v in f["models"][m]["cutoffs"].items():
                population[m][c] = [
                    x + y for x, y in zip(population[m][c], v["merged_pairs_by_band"], strict=True)
                ]
    aggregates = {
        "meta": metas,
        "files": files,
        "pilot_merged_pairs_by_band": population,
    }
    text = json.dumps(aggregates, indent=1, sort_keys=True)
    quoted = [p for p in pairs if p["a"] in text or p["b"] in text]
    if quoted:
        raise SystemExit(f"refusing: {len(quoted)} quote texts appear in the aggregates")
    Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(f"wrote {args.out}: {len(files)} files, {len(pairs)} merged pairs seen", file=sys.stderr)
    if args.sheet_dir:
        write_sheet(pairs, Path(args.sheet_dir))


def write_sheet(pairs: Sequence[dict], out: Path) -> None:
    rng = random.Random(SEED)
    pilot = [p for p in pairs if p["file"].startswith("pilot")]
    chosen: dict[int, dict] = {}
    drawn: dict[int, list[str]] = {}
    for model in MODELS:
        for k in range(len(BANDS) - 1):
            pool = [
                i
                for i, p in enumerate(pilot)
                if p["merged"][model] and band_of(p["sims"][model]) == k
            ]
            for i in rng.sample(pool, min(PER_BAND, len(pool))):
                chosen[i] = pilot[i]
                drawn.setdefault(i, []).append(model)
    order = list(chosen)
    rng.shuffle(order)
    out.mkdir(parents=True, exist_ok=True)
    with (
        (out / "sheet.csv").open("w", newline="", encoding="utf-8") as sheet,
        (out / "key.csv").open("w", newline="", encoding="utf-8") as key,
    ):
        s = csv.writer(sheet)
        s.writerow(["pair", "row", "passage_a", "passage_b", "mark (same / not)"])
        k = csv.writer(key)
        k.writerow(
            ["pair", "file", "row", "contained"]
            + [f"sim {m}" for m in MODELS]
            + [f"merged at {m}" for m in MODELS]
            + ["drawn for"]
        )
        for n, i in enumerate(order, 1):
            p = chosen[i]
            s.writerow([n, p["row"], p["a"], p["b"], ""])
            k.writerow(
                [n, p["file"], p["row"], int(p["contained"])]
                + [p["sims"][m] for m in MODELS]
                + [" ".join(p["merged"][m]) for m in MODELS]
                + [" ".join(drawn[i])]
            )
    print(f"wrote {len(order)} pairs to {out}/sheet.csv and key.csv", file=sys.stderr)


def command_score(args: argparse.Namespace) -> None:
    marks = {}
    with Path(args.sheet).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            mark = row["mark (same / not)"].strip().lower()
            marks[row["pair"]] = (
                "same" if mark.startswith("s") else "not" if mark.startswith("n") else None
            )
    with Path(args.key).open(newline="", encoding="utf-8") as handle:
        keys = list(csv.DictReader(handle))
    population = json.loads(Path(args.aggregates).read_text(encoding="utf-8"))[
        "pilot_merged_pairs_by_band"
    ]
    report = {}
    for model in MODELS:
        per_band = [[0, 0] for _ in range(len(BANDS) - 1)]  # same, not
        for k in keys:
            # Only the pairs drawn from this model's bands: the other model's draw is not a
            # uniform sample of them.
            if model not in k["drawn for"].split() or marks.get(k["pair"]) is None:
                continue
            band = band_of(float(k[f"sim {model}"]))
            per_band[band][0 if marks[k["pair"]] == "same" else 1] += 1
        rows = {}
        for cut in CUTOFFS:
            c = f"{cut:.2f}"
            weights = population[model][c]
            marked = [(w, b) for w, b in zip(weights, per_band, strict=True) if w and sum(b)]
            covered = sum(w for w, _ in marked)
            estimate = sum(w * b[0] / sum(b) for w, b in marked) / covered if covered else None
            rows[c] = {
                "merges": sum(weights),
                "merges_in_marked_bands": covered,
                "marked_same": sum(b[0] for w, b in zip(weights, per_band, strict=True) if w),
                "marked_not": sum(b[1] for w, b in zip(weights, per_band, strict=True) if w),
                "estimated_share_same": round(estimate, 3) if estimate is not None else None,
            }
        report[model] = rows
    print(json.dumps(report, indent=1))


def command_bundle(_args: argparse.Namespace) -> None:
    source = (
        Path(__file__).resolve().parents[2].joinpath(*GROUPS_RELATIVE).read_text(encoding="utf-8")
    )
    future = "from __future__ import annotations\n"
    own = Path(__file__).read_text(encoding="utf-8")
    assert own.count(future) == 1
    sys.stdout.write(own.replace(future, f"{future}\n_GROUPS_SOURCE = {source!r}\n"))


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="embed and cluster review files; raw JSON to stdout")
    run.add_argument("--file", action="append", help="LABEL=PATH of a review file")
    run.add_argument("--find", help="a runs directory: every */courses/*/review.json, by mtime")
    run.add_argument("--endpoint")
    run.set_defaults(func=command_run)
    agg = sub.add_parser("aggregate", help="counts only; optionally write the hand-check sheet")
    agg.add_argument("raw", nargs="+")
    agg.add_argument("--out", required=True)
    agg.add_argument("--sheet-dir")
    agg.set_defaults(func=command_aggregate)
    score = sub.add_parser("score", help="read the operator's marks")
    score.add_argument("--sheet", required=True)
    score.add_argument("--key", required=True)
    score.add_argument("--aggregates", required=True)
    score.set_defaults(func=command_score)
    sub.add_parser("bundle", help="this script with 73's groups.py inlined").set_defaults(
        func=command_bundle
    )
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
