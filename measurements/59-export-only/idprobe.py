"""Item 59: can a Canvas id be recovered from an export's CC identifier?

    python -I idprobe.py --exports <dir> [--limit 100000000] [--workers 16]

Canvas names every object in an export ``g`` + MD5 of its *global* asset string, e.g.
``course_<shard * 10**13 + local id>``. The course's own local id is in ``context.xml``, so the
shard is found by search; every other object's id is then a search over local ids. This measures
how many identifiers of each kind that search recovers below ``--limit``. It prints **counts
only**: no identifier, no id, no shard number, no course.

**Standard library only**, and run in the same throwaway container as ``survey.py``. It refuses to
report unless its self-test passes both ways: identifiers made from known ids must all be recovered
to the right id, and random identifiers must recover none.
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import secrets
import zipfile
from collections import Counter
from hashlib import md5
from pathlib import Path
from xml.etree import ElementTree as ET  # noqa: N817

SHARD_SPACE = 10**13
MAX_SHARD = 100_000

#: Asset-string prefix -> how to find that kind's identifiers in an export.
KINDS = (
    "wiki_page",
    "assignment",
    "quizzes:quiz",
    "discussion_topic",
    "context_module",
    "content_tag",
    "attachment",
    "assignment_group",
    "rubric",
)


def key(prefix: str, global_id: int) -> str:
    return "g" + md5(f"{prefix}_{global_id}".encode()).hexdigest()  # noqa: S324


def find_shard(course_id: int, identifier: str) -> int | None:
    for shard in range(MAX_SHARD):
        if key("course", shard * SHARD_SPACE + course_id) == identifier:
            return shard
    return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def identifiers(archive: zipfile.ZipFile) -> tuple[int, str, dict[str, set[str]]]:
    """``(course id, course identifier, kind -> identifiers)`` from one export."""

    def xml(name: str) -> ET.Element | None:
        try:
            return ET.fromstring(archive.read(name))
        except (KeyError, ET.ParseError):
            return None

    context = xml("course_settings/context.xml")
    settings = xml("course_settings/course_settings.xml")
    course_id = int(next(el.text for el in context.iter() if _local(el.tag) == "course_id"))
    found: dict[str, set[str]] = {kind: set() for kind in KINDS}
    for name in archive.namelist():
        if name.startswith("wiki_content/") and name.endswith(".html"):
            head = archive.read(name)[:4000].decode("utf-8", "replace")
            marker = 'name="identifier" content="'
            if marker in head:
                found["wiki_page"].add(head.split(marker, 1)[1].split('"', 1)[0])
        elif name.endswith("/assignment_settings.xml"):
            root = xml(name)
            if root is not None and root.get("identifier"):
                found["assignment"].add(root.get("identifier"))
        elif name.endswith("/assessment_meta.xml"):
            root = xml(name)
            if root is not None and root.get("identifier"):
                found["quizzes:quiz"].add(root.get("identifier"))
        elif "/" not in name and name.endswith(".xml") and name != "imsmanifest.xml":
            root = xml(name)
            if root is not None and _local(root.tag) == "topicMeta":
                for el in root:
                    if _local(el.tag) == "topic_id" and el.text:
                        found["discussion_topic"].add(el.text.strip())
    modules = xml("course_settings/module_meta.xml")
    for el in modules.iter() if modules is not None else ():
        if _local(el.tag) == "module" and el.get("identifier"):
            found["context_module"].add(el.get("identifier"))
        elif _local(el.tag) == "item" and el.get("identifier"):
            found["content_tag"].add(el.get("identifier"))
    files = xml("course_settings/files_meta.xml")
    for el in files.iter() if files is not None else ():
        if _local(el.tag) == "file" and el.get("identifier"):
            found["attachment"].add(el.get("identifier"))
    manifest = xml("imsmanifest.xml")
    for el in manifest.iter() if manifest is not None else ():
        if _local(el.tag) == "resource" and (el.get("href") or "").startswith("web_resources/"):
            found["attachment"].add(el.get("identifier") or "")
    found["attachment"].discard("")
    groups = xml("course_settings/assignment_groups.xml")
    for el in groups.iter() if groups is not None else ():
        if _local(el.tag) == "assignmentGroup" and el.get("identifier"):
            found["assignment_group"].add(el.get("identifier"))
    rubrics = xml("course_settings/rubrics.xml")
    for el in rubrics if rubrics is not None else ():
        if _local(el.tag) == "rubric" and el.get("identifier"):
            found["rubric"].add(el.get("identifier"))
    return course_id, settings.get("identifier") or "", found


_TARGETS: dict[str, frozenset[str]] = {}
_BASE = 0


def _init(targets: dict[str, frozenset[str]], base: int) -> None:
    global _TARGETS, _BASE
    _TARGETS, _BASE = targets, base


def _scan(bounds: tuple[int, int]) -> list[tuple[str, str, int]]:
    low, high = bounds
    hits = []
    prefixes = [(kind, f"{kind}_".encode(), wanted) for kind, wanted in _TARGETS.items() if wanted]
    for local in range(low, high):
        tail = str(_BASE + local).encode()
        for kind, prefix, wanted in prefixes:
            identifier = "g" + md5(prefix + tail).hexdigest()  # noqa: S324
            if identifier in wanted:
                hits.append((kind, identifier, local))
    return hits


def search(
    targets: dict[str, set[str]], *, shard: int, limit: int, workers: int
) -> dict[str, dict[str, int]]:
    """``kind -> identifier -> local id`` for every identifier found below ``limit``."""
    chunk = max(1, limit // (workers * 8))
    bounds = [(low, min(low + chunk, limit)) for low in range(1, limit, chunk)]
    frozen = {kind: frozenset(values) for kind, values in targets.items()}
    found: dict[str, dict[str, int]] = {kind: {} for kind in targets}
    with multiprocessing.Pool(
        workers, initializer=_init, initargs=(frozen, shard * SHARD_SPACE)
    ) as pool:
        for hits in pool.imap_unordered(_scan, bounds):
            for kind, identifier, local in hits:
                found[kind][identifier] = local
    return found


def self_test(workers: int) -> str:
    """Known ids come back exactly; random identifiers come back as nothing."""
    shard, known = 7, {"assignment": [12, 3456, 99_999], "content_tag": [5, 77_777]}
    targets = {
        kind: {key(kind, shard * SHARD_SPACE + n) for n in ids} for kind, ids in known.items()
    }
    decoys = {"g" + secrets.token_hex(16) for _ in range(50)}
    targets["assignment"] |= decoys
    found = search(targets, shard=shard, limit=100_000, workers=workers)
    for kind, ids in known.items():
        if sorted(found[kind].values()) != sorted(ids):
            raise SystemExit(f"SELF-TEST FAILED, refusing to report: {kind} recovered wrongly")
    if decoys & set(found["assignment"]):
        raise SystemExit("SELF-TEST FAILED, refusing to report: a random identifier was recovered")
    if find_shard(42, key("course", shard * SHARD_SPACE + 42)) != shard:
        raise SystemExit("SELF-TEST FAILED, refusing to report: the shard search missed")
    return "known ids recovered exactly, 50 random identifiers recovered none, shard found"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--exports", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=100_000_000)
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    args = parser.parse_args(argv)
    print(f"self-test ok: {self_test(args.workers)}", flush=True)

    shards: Counter[int] = Counter()
    targets: dict[str, set[str]] = {kind: set() for kind in KINDS}
    courses_with_shard = 0
    archives = sorted(p for p in args.exports.iterdir() if p.suffix in {".zip", ".imscc"})
    for path in archives:
        with zipfile.ZipFile(path) as archive:
            course_id, course_identifier, found = identifiers(archive)
        shard = find_shard(course_id, course_identifier)
        if shard is not None:
            courses_with_shard += 1
            shards[shard] += 1
        for kind, values in found.items():
            targets[kind] |= values
    print(
        f"courses {len(archives)}; course identifier = md5(course_<global id>) in "
        f"{courses_with_shard}; distinct shards {len(shards)}",
        flush=True,
    )
    if len(shards) != 1:
        print("more than one shard; this probe searches one and stops here")
        return 1
    shard = next(iter(shards))
    found = search(targets, shard=shard, limit=args.limit, workers=args.workers)
    print(f"searched local ids 1..{args.limit:,} for {len(KINDS)} kinds")
    for kind in KINDS:
        total = len(targets[kind])
        recovered = len(found[kind])
        digits = max((len(str(n)) for n in found[kind].values()), default=0)
        print(
            f"{kind:18s} identifiers {total:5d} recovered {recovered:5d} widest id {digits} digits"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
