"""scripts/check_roadmap_numbers.py: no two roadmap items share a number (roadmap item 53)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "check_roadmap_numbers.py"
ROADMAP = REPO_ROOT / "docs" / "ROADMAP.md"

_spec = importlib.util.spec_from_file_location("sightline_check_roadmap_numbers", SCRIPT)
assert _spec is not None and _spec.loader is not None
check = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = check
_spec.loader.exec_module(check)


def _roadmap(*rows: str, notes: str = "") -> str:
    table = "\n".join(f"| {row} | An item | 1 | READY | — |" for row in rows)
    return (
        "# Roadmap\n\nNext free item number: **99**.\n\n"
        "## Status\n\n| # | Item | Tier | Label | Status |\n|---|---|---|---|---|\n"
        f"{table}\n\n---\n\n## Notes carried forward\n\n{notes}\n"
    )


def test_distinct_numbers_pass() -> None:
    assert check.problems(_roadmap("01", "02", "10")) == []


def test_a_duplicate_number_fails_and_names_both_lines() -> None:
    found = check.problems(_roadmap("01", "02", "02"))
    assert len(found) == 1
    assert "item 02" in found[0]
    assert "lines 10, 11" in found[0]


def test_a_sub_letter_pair_is_two_items() -> None:
    assert check.problems(_roadmap("12a", "12b", "12")) == []


def test_a_duplicated_sub_letter_fails() -> None:
    found = check.problems(_roadmap("12a", "12a"))
    assert len(found) == 1 and "item 12a" in found[0]


def test_numbers_outside_the_status_table_are_not_items() -> None:
    """The notes repeat numbers by design, and other tables start rows with digits too."""
    notes = "**14 · FILED.** A note.\n\n**14 · DONE.** Another.\n\n"
    notes += "| 2 | rows per call |\n| 2 | x |\n"
    assert check.problems(_roadmap("14", notes=notes)) == []


def test_a_file_with_no_item_rows_is_refused() -> None:
    """A check that finds nothing to compare must not pass: the format may have changed."""
    assert check.problems("# Roadmap\n\n## Status\n\nNothing here.\n")
    assert check.problems(_roadmap("01").replace("## Status", "## Items"))


def test_main_exit_codes(tmp_path: Path) -> None:
    good, bad = tmp_path / "good.md", tmp_path / "bad.md"
    good.write_text(_roadmap("01", "02"), encoding="utf-8")
    bad.write_text(_roadmap("01", "01"), encoding="utf-8")
    assert check.main([str(good)]) == 0
    assert check.main([str(bad)]) == 1


def test_the_real_roadmap_has_no_duplicate_numbers() -> None:
    if not ROADMAP.is_file():
        if not (REPO_ROOT / "Dockerfile").is_file():
            pytest.skip("not a checkout (the dev image carries no docs/ROADMAP.md)")
        pytest.fail("docs/ROADMAP.md is missing beside the Dockerfile")
    text = ROADMAP.read_text(encoding="utf-8")
    assert check.problems(text) == []
    # The table this reads is the registry: it holds more than a handful of items.
    assert len(check.item_rows(text)) > 40
