"""``python -m sightline.goldset`` — compare the gold set's reviews with the machine proposals.

    python -m sightline.goldset COURSE_ID [COURSE_ID ...] [--json]

Each ``COURSE_ID`` is a **run-store** course id: the last part of the course's review address
(``/review/<id>``), or what ``python -m sightline.batch status`` prints. Run it where the reviews
are, inside the app's container on the pilot host::

    docker compose exec sightline python -m sightline.goldset <id> <id> <id>

It reads the run store and each course's review file and writes nothing. It prints counts and row
codes only — courses are ``course 1``, ``course 2``… in the order given — and refuses (exit 2) a
course with no recorded ratings, a course the store does not know, and a data root with no run
store. ``--json`` prints the same counts as JSON. Logs go to stderr.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from ..config import get_settings
from ..logging import configure_logging
from ..paths import DataPathError
from ..store import RunStore
from .compare import GoldSetError, compare, read_course, render


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m sightline.goldset",
        description=(
            "Compare reviewed courses' machine proposals with the reviewer's ratings (roadmap "
            "item 88). Counts and row codes only."
        ),
    )
    parser.add_argument("courses", nargs="+", metavar="COURSE_ID", help="Run-store course ids.")
    parser.add_argument("--json", action="store_true", help="Print the counts as JSON.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    configure_logging(level=settings.log_level, fmt=settings.log_format, stream=sys.stderr)
    try:
        if len(set(args.courses)) != len(args.courses):
            raise GoldSetError("A course is named twice; each reviewed course counts once.")
        paths = settings.paths
        if not paths.database.is_file():
            raise GoldSetError("This data root has no run store, so there are no reviews in it.")
        store = RunStore.open(paths)
        try:
            courses = [
                read_course(store, paths, course_id, label=f"course {position}")
                for position, course_id in enumerate(args.courses, start=1)
            ]
        finally:
            store.dispose()
        payload = compare(courses)
    except (GoldSetError, DataPathError) as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(render(payload), end="")
    return 0


if __name__ == "__main__":  # pragma: no cover - the module entry point
    raise SystemExit(main())
