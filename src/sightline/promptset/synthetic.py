"""The synthetic prompt test set: invented passages, committed, with the quotes each must yield.

``synthetic.yaml`` beside this module is the set; its header says how it is written. This module
turns it into a :class:`~sightline.promptset.core.PromptSet` and refuses a set that is wrong in any
way a reviewer could not see at a glance:

* every row the shipped packs route is in it, and no other row (a pack change that routes a new
  row fails here until the set covers it);
* a ``same_as`` row names a row with its own cases whose prompt is the same, word for word;
* every passage is one passage (one call) and is read by some row, and no two hold the same text;
* every expected quote is found in its passage by the shipped quote check, and no two of one
  row's overlap;
* every row reads at least one passage it must quote and at least one it must yield nothing on.

Each group of rows is asked over its own small course document, built here: its cases' passages
and every passage in ``every_row_reads``, as the artifacts a Canvas course would hold.
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

from ..extract.passages import passages_for
from ..extract.verify import verify
from ..model import (
    Artifact,
    ArtifactKind,
    Assignment,
    CourseDocument,
    CourseInfo,
    Discussion,
    Page,
    Quiz,
    Syllabus,
)
from .core import (
    Group,
    PromptSet,
    PromptSetError,
    Span,
    ask_of,
    routed_requests,
    set_digest,
    text_hash,
)

SET_FILE = Path(__file__).resolve().with_name("synthetic.yaml")
NAME = "synthetic"
KINDS = ("page", "syllabus", "assignment", "quiz", "discussion", "announcement")
BASE_URL = "https://canvas.example.edu"


def load(path: Path = SET_FILE, *, guidance: str = "shipped") -> PromptSet:
    """The synthetic set, checked. Raises :class:`PromptSetError` naming the first fault."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, Mapping) or raw.get("version") != 1:
        raise PromptSetError(f"{path.name} is not a version 1 prompt set.")
    passages, texts = _passages(raw.get("passages") or [])
    pool = list(raw.get("every_row_reads") or [])
    for key in pool:
        if key not in passages:
            raise PromptSetError(f"every_row_reads names {key!r}, which is not a passage.")
    if not pool:
        raise PromptSetError(
            "every_row_reads is empty, so no row reads a passage it must not quote."
        )
    cases = _cases(raw.get("rows") or {}, passages, pool)

    requests = routed_requests(guidance=guidance)
    missing = [row for row in requests if row not in cases]
    extra = [row for row in cases if row not in requests]
    if missing or extra:
        raise PromptSetError(
            "The synthetic set must hold every routed row of the shipped packs and no other. "
            f"Missing: {missing or 'none'}. Not routed: {extra or 'none'}."
        )

    expected: dict[str, tuple[Span, ...]] = {}
    grouped: dict[tuple[str, tuple[str, ...]], list[str]] = {}
    for row, request in requests.items():
        entry = cases[row]
        target = entry.get("same_as")
        if target is not None:
            if ask_of(requests[target]) != ask_of(request):
                raise PromptSetError(
                    f"{row} says same_as {target}, but the two send different prompts; give it "
                    "cases of its own."
                )
            entry = cases[target]
        keys = tuple(dict.fromkeys([*(case["passage"] for case in entry["cases"]), *pool]))
        expected[row] = _expected(row, entry["cases"], passages)
        grouped.setdefault((ask_of(request), keys), []).append(row)

    used = {key for _ask, keys in grouped for key in keys}
    unused = sorted(set(passages) - used)
    if unused:
        raise PromptSetError(f"Passages no row reads: {unused}.")

    documents: list[CourseDocument] = []
    groups: list[Group] = []
    placed: dict[tuple[int, str], tuple[str, ...]] = {}
    built: dict[str, Any] = {}
    for (_ask, keys), rows in grouped.items():
        index = len(documents)
        documents.append(_document(index, [passages[key] for key in keys]))
        for key in keys:
            placed[(index, key)] = (key,)
            built[key] = passages_for(passages[key])[0]
        groups.append(Group(rows=tuple(rows), request=requests[rows[0]], documents=(index,)))

    digest = set_digest(
        NAME,
        [
            sorted(
                (key, artifact.kind.value, artifact.title, text_hash(texts[key]))
                for key, artifact in passages.items()
            ),
            pool,
            {row: [span.to_list() for span in spans] for row, spans in sorted(expected.items())},
        ],
    )
    return PromptSet(
        name=NAME,
        digest=digest,
        documents=tuple(documents),
        groups=tuple(groups),
        passages=built,
        placed=placed,
        expected=expected,
    )


# ---------------------------------------------------------------------------------------------


def body_html(text: str) -> str:
    """Paragraphs separated by blank lines, a ``# `` line a heading. Escaped, so text is text."""
    parts = []
    for block in (part.strip() for part in text.strip().split("\n\n")):
        if not block:
            continue
        if block.startswith("# "):
            parts.append(f"<h2>{html.escape(block[2:].strip())}</h2>")
        else:
            parts.append(f"<p>{html.escape(' '.join(block.split()))}</p>")
    return "\n".join(parts)


def artifact(key: str, kind: str, title: str, text: str) -> Artifact:
    """One invented passage as the artifact a Canvas course would carry it as."""
    body = body_html(text)
    common: dict[str, Any] = {"id": key, "title": title, "body_html": body}
    if kind == "page":
        return Page(**common, canvas_path=f"/courses/0/pages/{key}", slug=key)
    if kind == "syllabus":
        return Syllabus(**common, canvas_path="/courses/0/assignments/syllabus")
    if kind == "assignment":
        return Assignment(**common, canvas_path=f"/courses/0/assignments/{key}", canvas_id=key)
    if kind == "quiz":
        return Quiz(**common, canvas_path=f"/courses/0/quizzes/{key}", canvas_id=key)
    if kind in ("discussion", "announcement"):
        return Discussion(
            **common,
            kind=ArtifactKind.ANNOUNCEMENT if kind == "announcement" else ArtifactKind.DISCUSSION,
            canvas_path=f"/courses/0/discussion_topics/{key}",
            canvas_id=key,
        )
    raise PromptSetError(f"Passage {key!r} has kind {kind!r}; the kinds are {', '.join(KINDS)}.")


def _passages(entries: Sequence[Any]) -> tuple[dict[str, Artifact], dict[str, str]]:
    artifacts: dict[str, Artifact] = {}
    texts: dict[str, str] = {}
    seen_text: dict[str, str] = {}
    for entry in entries:
        key = str(entry["id"])
        if key in artifacts:
            raise PromptSetError(f"Passage id {key!r} is used twice.")
        made = artifact(key, str(entry["kind"]), str(entry["title"]), str(entry["text"]))
        parts = passages_for(made)
        if len(parts) != 1:
            raise PromptSetError(f"Passage {key!r} makes {len(parts)} passages; it must make one.")
        if parts[0].text in seen_text:
            raise PromptSetError(f"Passages {seen_text[parts[0].text]!r} and {key!r} are the same.")
        seen_text[parts[0].text] = key
        artifacts[key] = made
        texts[key] = parts[0].text
    return artifacts, texts


def _cases(
    rows: Mapping[str, Any], passages: Mapping[str, Artifact], pool: Sequence[str]
) -> dict[str, dict[str, Any]]:
    cases: dict[str, dict[str, Any]] = {}
    for row, entry in rows.items():
        if not isinstance(entry, Mapping):
            raise PromptSetError(f"{row} is not a mapping.")
        if "same_as" in entry:
            if set(entry) != {"same_as"}:
                raise PromptSetError(f"{row} says same_as and something else; say one.")
            cases[str(row)] = {"same_as": str(entry["same_as"])}
            continue
        listed = list(entry.get("cases") or [])
        quoting = [case for case in listed if case.get("quotes")]
        if not quoting:
            raise PromptSetError(f"{row} has no case that must yield a quote.")
        for case in listed:
            if case.get("passage") not in passages:
                raise PromptSetError(f"{row} reads {case.get('passage')!r}, not a passage.")
            if case["passage"] in pool:
                raise PromptSetError(
                    f"{row} lists {case['passage']!r}, which every row reads and must not quote."
                )
        cases[str(row)] = {"cases": listed}
    for row, entry in cases.items():
        target = entry.get("same_as")
        if target is None:
            continue
        if target not in cases or "same_as" in cases[target]:
            raise PromptSetError(f"{row} says same_as {target!r}, which is not a row with cases.")
    return cases


def _expected(
    row: str, cases: Sequence[Mapping[str, Any]], passages: Mapping[str, Artifact]
) -> tuple[Span, ...]:
    spans: list[Span] = []
    for case in cases:
        passage = passages_for(passages[case["passage"]])[0]
        for quote in case.get("quotes") or []:
            match = verify(str(quote), passage.text, normalized_source=passage.normalized)
            if match is None:
                raise PromptSetError(
                    f"{row}: the quote {quote!r} is not in passage {case['passage']!r} as written."
                )
            span = Span(case["passage"], match.start, match.end)
            if any(span.overlaps(other) for other in spans):
                raise PromptSetError(f"{row}: two expected quotes overlap in {case['passage']!r}.")
            spans.append(span)
    return tuple(spans)


def _document(index: int, artifacts: Sequence[Artifact]) -> CourseDocument:
    """One group's course: its passages as the collections a course holds them in."""
    syllabi = [item for item in artifacts if isinstance(item, Syllabus)]
    if len(syllabi) > 1:
        raise PromptSetError("A row reads two syllabus passages; a course holds one syllabus.")
    announcements = tuple(item for item in artifacts if item.kind is ArtifactKind.ANNOUNCEMENT)
    return CourseDocument(
        base_url=BASE_URL,
        course=CourseInfo(id=f"synthetic-{index}", name="ENVS 1010 (synthetic prompt test set)"),
        syllabus=syllabi[0] if syllabi else None,
        pages=tuple(item for item in artifacts if isinstance(item, Page)),
        assignments=tuple(item for item in artifacts if isinstance(item, Assignment)),
        quizzes=tuple(item for item in artifacts if isinstance(item, Quiz)),
        discussions=tuple(
            item
            for item in artifacts
            if isinstance(item, Discussion) and item.kind is ArtifactKind.DISCUSSION
        ),
        announcements=announcements,
    )


__all__ = ["BASE_URL", "NAME", "SET_FILE", "artifact", "body_html", "load"]
