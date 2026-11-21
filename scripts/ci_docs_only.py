#!/usr/bin/env python3
"""Decide whether a pull request changes documentation only (roadmap item 53, ``~/docker`` I295).

CI's ``changes`` job runs this on ``pull_request`` events. When it prints ``docs_only=true`` the
other jobs still run and still report under their required names, but their heavy steps (install,
suite, image build) step aside. Anything else -- ``false``, an error, a skipped job -- means the
full run. A push to ``main`` never runs the detector at all, so it is always the full run.

A pull request is docs-only when EVERY path it touches is a Markdown file that nothing in CI reads
as input. Some Markdown is input:

* ``README.md`` -- the package metadata names it (``pyproject.toml`` ``readme``), both images copy
  it, ``tests/test_canvas_scopes.py`` checks its scope table against the client and
  ``tests/test_agreement.py`` checks its agreement block against the data;
* ``docs/SPEC.md`` -- the dev image copies it, ``tests/test_sample_course.py`` and
  ``tests/test_extract_extractors.py`` read the detector and extractor tables out of it, and
  ``tests/test_agreement.py`` scans it;
* anything under ``examples/`` -- the sample course is a test fixture and ships in both images,
  and ``tests/test_sample_course.py`` reads ``examples/sample-course/README.md``;
* anything under ``assets/`` -- both images copy the directory (``assets/fonts/README.md`` sits
  beside the font licences).

``docs/ROADMAP.md`` is not on that list on purpose: its one reader,
``scripts/check_roadmap_numbers.py``, runs in both lanes. ``tests/test_ci_docs_only.py`` checks
the list against the Dockerfile's COPY lines and checks that every test that names a Markdown file
is in :data:`MARKDOWN_TESTS`, which the docs lane runs as well.

Standard library only, and Python 3.11-safe: the job runs on the runner image's own ``python3``
so that deciding to skip the install does not itself need the install.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterable, Sequence

#: Markdown files something in CI reads as input. A change to one is a code change.
CODE_MARKDOWN_FILES = frozenset({"README.md", "docs/SPEC.md"})

#: Directories whose Markdown is input too: the images copy them whole.
CODE_MARKDOWN_DIRS = ("examples/", "assets/")

#: The test files that read a Markdown file. The docs lane runs them, so a docs-only pull request
#: cannot merge green and then break the push run on ``main`` (the gap I295 names).
MARKDOWN_TESTS = (
    "tests/test_agreement.py",
    "tests/test_canvas_scopes.py",
    "tests/test_ci_docs_only.py",
    "tests/test_dockerignore.py",
    "tests/test_extract_extractors.py",
    "tests/test_roadmap_numbers.py",
    "tests/test_sample_course.py",
)


def is_code_markdown(path: str) -> bool:
    """True for a Markdown file that code, a test or an image build reads."""
    return path in CODE_MARKDOWN_FILES or path.startswith(CODE_MARKDOWN_DIRS)


def is_docs_only(paths: Iterable[str]) -> bool:
    """True only for a non-empty set of paths that are all Markdown nobody reads as input.

    An empty set is ``False``: a diff that came back empty is more likely a detector that saw
    nothing than a pull request that changed nothing, and the full run is the safe answer.
    """
    seen = False
    for path in paths:
        seen = True
        if not path.endswith(".md") or is_code_markdown(path):
            return False
    return seen


def changed_files(base: str, head: str) -> list[str]:
    """Every path the pull request touches: the diff from the merge base to ``head``.

    ``--no-renames`` so a rename lists both names; otherwise ``tool.py`` renamed to ``tool.md``
    would list only the ``.md``. Raises on any git failure; :func:`decide` turns that into the
    full run.
    """
    merge_base = subprocess.run(
        ["git", "merge-base", base, head], capture_output=True, text=True, check=True
    ).stdout.strip()
    out = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", "-z", merge_base, head],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return [p for p in out.split("\0") if p]


def decide(base: str, head: str) -> tuple[bool, list[str]]:
    """The answer and the paths it was made from. Any failure is ``False``: fail open."""
    if not base or not head:
        return False, []
    try:
        paths = changed_files(base, head)
    except (OSError, subprocess.CalledProcessError):
        return False, []
    return is_docs_only(paths), paths


def main(argv: Sequence[str]) -> int:
    if list(argv) == ["--markdown-tests"]:
        print(" ".join(MARKDOWN_TESTS))
        return 0
    if len(argv) != 2:
        print("usage: ci_docs_only.py BASE_SHA HEAD | --markdown-tests", file=sys.stderr)
        answer, paths = False, []
    else:
        answer, paths = decide(argv[0], argv[1])
    line = f"docs_only={'true' if answer else 'false'}"
    print(f"{len(paths)} changed path(s):")
    for path in paths:
        kind = "markdown" if path.endswith(".md") and not is_code_markdown(path) else "code"
        print(f"  {kind:8} {path}")
    print(line)
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    # Always 0. A non-zero exit would fail the `changes` job, which fails open anyway, but a red
    # job on every pull request that cannot reach git is noise that teaches people to ignore red.
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
