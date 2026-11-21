"""scripts/ci_docs_only.py: which pull requests may skip the heavy CI steps (roadmap item 53).

The detector can only ever err one way safely. Calling a code change docs-only would merge it
untested; calling a docs change code costs one full run. So every doubtful case here -- an empty
diff, a git failure, a Markdown file a test reads -- has to come out ``false``.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "ci_docs_only.py"

_spec = importlib.util.spec_from_file_location("sightline_ci_docs_only", SCRIPT)
assert _spec is not None and _spec.loader is not None
docs_only = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = docs_only
_spec.loader.exec_module(docs_only)


# -- the decision ---------------------------------------------------------------------------------


def test_markdown_only_is_docs_only() -> None:
    assert docs_only.is_docs_only(["docs/ROADMAP.md", "docs/PILOT.md", "AGENTS.md"]) is True


def test_markdown_plus_python_is_not() -> None:
    assert docs_only.is_docs_only(["docs/ROADMAP.md", "scripts/ci_docs_only.py"]) is False


@pytest.mark.parametrize(
    "path",
    [
        "README.md",
        "docs/SPEC.md",
        "examples/README.md",
        "examples/sample-course/README.md",
        "assets/fonts/README.md",
    ],
)
def test_markdown_that_tests_or_images_read_is_code(path: str) -> None:
    assert docs_only.is_docs_only(["docs/ROADMAP.md", path]) is False


def test_an_empty_diff_is_not_docs_only() -> None:
    """Fail open: nothing seen is not evidence that only docs changed."""
    assert docs_only.is_docs_only([]) is False


def test_a_markdown_suffix_must_be_the_suffix() -> None:
    assert docs_only.is_docs_only(["docs/notes.md.py"]) is False
    assert docs_only.is_docs_only(["docs/notes.mdx"]) is False


# -- reading the diff from git ----------------------------------------------------------------------


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    root = tmp_path / "repo"
    root.mkdir()

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    git("init", "-q", "-b", "main")
    git("config", "user.email", "ci@example.invalid")
    git("config", "user.name", "CI")
    git("config", "commit.gpgsign", "false")
    (root / "tool.py").write_text("x = 1\n", encoding="utf-8")
    (root / "notes.md").write_text("# Notes\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "base")
    git("branch", "base")
    return root


def _commit(root: Path, message: str) -> str:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(root), "commit", "-q", "-m", message], check=True, capture_output=True
    )
    return subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()


def _decide(root: Path, base: str, head: str, monkeypatch: pytest.MonkeyPatch) -> bool:
    monkeypatch.chdir(root)
    return docs_only.decide(base, head)[0]


def test_a_markdown_commit_is_docs_only(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (repo / "notes.md").write_text("# Notes\n\nMore.\n", encoding="utf-8")
    head = _commit(repo, "docs")
    assert _decide(repo, "base", head, monkeypatch) is True


def test_a_python_change_is_not(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (repo / "notes.md").write_text("# Notes\n\nMore.\n", encoding="utf-8")
    (repo / "tool.py").write_text("x = 2\n", encoding="utf-8")
    head = _commit(repo, "both")
    assert _decide(repo, "base", head, monkeypatch) is False


def test_a_rename_to_markdown_lists_the_old_name(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (repo / "tool.py").rename(repo / "tool.md")
    head = _commit(repo, "rename")
    assert _decide(repo, "base", head, monkeypatch) is False


def test_the_diff_starts_at_the_merge_base(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Code that landed on the base branch after the fork point is not this pull request's."""
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "-b", "pr"], check=True)
    (repo / "notes.md").write_text("# Notes\n\nMore.\n", encoding="utf-8")
    head = _commit(repo, "docs")
    subprocess.run(["git", "-C", str(repo), "checkout", "-q", "base"], check=True)
    (repo / "tool.py").write_text("x = 3\n", encoding="utf-8")
    base = _commit(repo, "code on the base branch")
    assert _decide(repo, base, head, monkeypatch) is True


def test_an_empty_diff_fails_open(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _decide(repo, "base", "base", monkeypatch) is False


def test_a_git_failure_fails_open(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _decide(repo, "no-such-ref", "HEAD", monkeypatch) is False
    assert _decide(repo, "", "HEAD", monkeypatch) is False


def test_main_writes_the_output_and_exits_zero(
    repo: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    output = tmp_path / "github_output"
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.chdir(repo)
    assert docs_only.main(["no-such-ref", "HEAD"]) == 0
    assert docs_only.main([]) == 0
    assert output.read_text(encoding="utf-8") == "docs_only=false\ndocs_only=false\n"


# -- the classification is kept true ----------------------------------------------------------------

#: A string literal naming a Markdown file, or the ``.md`` suffix itself.
_MARKDOWN_LITERAL = re.compile(r"""["'][^"'\n]*\.md["']""")


def test_every_test_that_names_a_markdown_file_runs_in_the_docs_lane() -> None:
    """A test reading Markdown that the docs lane skips can break ``main`` after a green PR."""
    naming = sorted(
        f"tests/{path.name}"
        for path in (REPO_ROOT / "tests").glob("test_*.py")
        if _MARKDOWN_LITERAL.search(path.read_text(encoding="utf-8"))
    )
    # The positive control: the scan finds the readers it was written against.
    assert "tests/test_canvas_scopes.py" in naming and "tests/test_sample_course.py" in naming
    assert sorted(set(naming) - set(docs_only.MARKDOWN_TESTS)) == []


def test_every_docs_lane_test_exists() -> None:
    missing = [p for p in docs_only.MARKDOWN_TESTS if not (REPO_ROOT / p).is_file()]
    assert missing == []


def _copy_sources(dockerfile: str) -> list[str]:
    """Every build-context path a ``COPY`` line copies (not ``--from`` another stage)."""
    sources: list[str] = []
    for line in dockerfile.splitlines():
        words = line.split()
        if not words or words[0] != "COPY" or any(w.startswith("--from") for w in words):
            continue
        args = [w for w in words[1:] if not w.startswith("--")]
        sources.extend(a.removeprefix("./").rstrip("/") for a in args[:-1])
    return sources


def test_every_markdown_file_an_image_copies_is_code() -> None:
    dockerfile = REPO_ROOT / "Dockerfile"
    if not dockerfile.is_file():
        pytest.skip("not a build context (the dev image carries no Dockerfile)")
    sources = _copy_sources(dockerfile.read_text(encoding="utf-8"))
    assert "README.md" in sources and "examples" in sources  # the parser reads this Dockerfile
    copied: list[str] = []
    for source in sources:
        path = REPO_ROOT / source
        if path.is_file() and path.suffix == ".md":
            copied.append(source)
        elif path.is_dir():
            copied.extend(p.relative_to(REPO_ROOT).as_posix() for p in path.rglob("*.md"))
    assert copied  # there is Markdown in the images, so this is not vacuous
    assert [p for p in copied if not docs_only.is_code_markdown(p)] == []


def test_the_package_readme_is_code() -> None:
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    readme = re.search(r'^readme\s*=\s*"([^"]+)"', pyproject, re.MULTILINE)
    assert readme is not None
    assert docs_only.is_code_markdown(readme.group(1))
