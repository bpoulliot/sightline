"""Item 59's throwaway export-only reader, and a writer for synthetic Canvas-style exports.

**Standard library only.** The survey half runs in a bare ``python:3.12-slim`` container with the
private sample mounted read-only and no network, so nothing here may import ``sightline`` or a
third-party package. The analysis half (``analysis.py``) imports this module next to ``sightline``.

This is a measuring instrument, not the ``--export`` build. It reads a Common Cartridge archive
the way Canvas writes one and turns it into the *API-shaped* payloads that
:func:`sightline.acquire.normalize` consumes, so that the normalizer, the detectors and the
extractors can run on export-only input unchanged. Every field the normalizer reads is listed in
:data:`FIELD_MAP` with where the export carries it, or that it does not. Nothing here writes
anything except :func:`build_export`, which writes one synthetic archive where it is told to.

Identity is the CC identifier (``g`` + 32 hex) wherever the API would hand over a Canvas id. The
export never states a Canvas id for anything except the course itself (``context.xml``); see
``README.md`` for how far the identifier can be searched back to one.
"""

from __future__ import annotations

import html
import json
import mimetypes
import posixpath
import re
import zipfile
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from hashlib import md5
from pathlib import Path
from typing import Any
from urllib.parse import unquote
from xml.etree import ElementTree as ET  # noqa: N817 -- stdlib only, see the module docstring

# ---------------------------------------------------------------------------------------------
# What the normalizer reads, and where an export carries it
# ---------------------------------------------------------------------------------------------

#: How an export field relates to the API field the normalizer reads.
DIRECT = "direct"  # same value, same meaning, a different file
MAPPED = "mapped"  # carried, but in another shape; the mapping is named
ABSENT = "absent"  # the export format does not carry it at all

#: ``collection -> {api field the normalizer reads: (relation, where the export carries it)}``.
#: Read off ``sightline/acquire/normalize.py``; ``analysis.py`` checks this table against that
#: file's source so that a field the normalizer starts reading cannot be missing here unnoticed.
FIELD_MAP: dict[str, dict[str, tuple[str, str]]] = {
    "course": {
        "id": (DIRECT, "course_settings/context.xml <course_id> (the Canvas course id)"),
        "name": (DIRECT, "course_settings/course_settings.xml <title>"),
        "course_code": (DIRECT, "course_settings.xml <course_code>"),
        "workflow_state": (ABSENT, "not in the export"),
        "start_at": (DIRECT, "course_settings.xml <start_at>"),
        "end_at": (MAPPED, "course_settings.xml <conclude_at>"),
        "default_view": (DIRECT, "course_settings.xml <default_view>"),
        "is_public": (DIRECT, "course_settings.xml <is_public>"),
        "time_zone": (ABSENT, "not in the export"),
    },
    "syllabus": {
        "syllabus_body": (MAPPED, "course_settings/syllabus.html, a whole HTML document: <body>"),
    },
    "tabs": {
        "id": (MAPPED, "course_settings.xml <tab_configuration> JSON: numeric Canvas tab constant"),
        "label": (MAPPED, "derived from the tab constant; no label for an external tool"),
        "position": (MAPPED, "the order of <tab_configuration>"),
        "hidden": (DIRECT, "<tab_configuration> 'hidden'"),
        "visibility": (ABSENT, "not in the export"),
        "type": (MAPPED, "'external' when the id is context_external_tool_*"),
    },
    "assignment_groups": {
        "id": (MAPPED, "CC identifier, not a Canvas id"),
        "name": (MAPPED, "assignment_groups.xml <title>"),
        "position": (DIRECT, "assignment_groups.xml <position>"),
        "group_weight": (DIRECT, "assignment_groups.xml <group_weight>"),
    },
    "rubrics": {
        "id": (MAPPED, "CC identifier, not a Canvas id"),
        "title": (DIRECT, "rubrics.xml <title>"),
        "data": (MAPPED, "rubrics.xml <criteria>/<criterion> (counted)"),
        "points_possible": (DIRECT, "rubrics.xml <points_possible>"),
        "free_form_criterion_comments": (DIRECT, "rubrics.xml <free_form_criterion_comments>"),
    },
    "modules": {
        "id": (MAPPED, "module_meta.xml <module identifier>: CC identifier"),
        "name": (MAPPED, "module_meta.xml <title>"),
        "position": (DIRECT, "module_meta.xml <position>"),
        "published": (MAPPED, "module_meta.xml <workflow_state> active/unpublished"),
        "unlock_at": (DIRECT, "module_meta.xml <unlock_at>"),
        "prerequisite_module_ids": (MAPPED, "<prerequisites>/<identifierref>: CC identifiers"),
        "items.id": (MAPPED, "<item identifier>: CC identifier"),
        "items.title": (DIRECT, "<item><title>"),
        "items.type": (MAPPED, "<content_type>: Canvas class name (WikiPage, Attachment, ...)"),
        "items.position": (DIRECT, "<item><position>"),
        "items.indent": (DIRECT, "<item><indent>"),
        "items.published": (MAPPED, "<item><workflow_state>"),
        "items.page_url": (MAPPED, "<identifierref> -> manifest href wiki_content/<slug>.html"),
        "items.content_id": (MAPPED, "<identifierref>: CC identifier of the target"),
        "items.external_url": (MAPPED, "<item><url>"),
        "items.completion_requirement": (MAPPED, "<completionRequirements> keyed by item"),
    },
    "pages": {
        "url": (MAPPED, "wiki_content/<slug>.html file name"),
        "page_id": (ABSENT, "not in the export (the normalizer prefers url)"),
        "title": (MAPPED, "the page document's <title>"),
        "published": (MAPPED, "<meta name=workflow_state> active/unpublished"),
        "updated_at": (ABSENT, "not in the export"),
        "front_page": (MAPPED, "<meta name=front_page>"),
        "body": (MAPPED, "the page document's <body>"),
    },
    "assignments": {
        "id": (MAPPED, "<assignment identifier>: CC identifier"),
        "name": (MAPPED, "assignment_settings.xml <title>"),
        "published": (MAPPED, "<workflow_state> published/unpublished"),
        "description": (MAPPED, "the sibling <slug>.html document's <body>"),
        "updated_at": (ABSENT, "not in the export"),
        "due_at": (DIRECT, "<due_at>"),
        "unlock_at": (DIRECT, "<unlock_at>"),
        "lock_at": (DIRECT, "<lock_at>"),
        "points_possible": (DIRECT, "<points_possible>"),
        "grading_type": (DIRECT, "<grading_type>"),
        "submission_types": (MAPPED, "<submission_types>, comma-separated"),
        "assignment_group_id": (MAPPED, "<assignment_group_identifierref>: CC identifier"),
        "rubric": (MAPPED, "<rubric_identifierref> present"),
        "rubric_settings.title": (MAPPED, "rubrics.xml title via <rubric_identifierref>"),
        "omit_from_final_grade": (DIRECT, "<omit_from_final_grade>"),
    },
    "quizzes": {
        "id": (MAPPED, "<quiz identifier>: CC identifier"),
        "title": (DIRECT, "assessment_meta.xml <title>"),
        "published": (MAPPED, "<workflow_state>"),
        "description": (DIRECT, "assessment_meta.xml <description>"),
        "updated_at": (ABSENT, "not in the export"),
        "quiz_type": (DIRECT, "<quiz_type>"),
        "time_limit": (DIRECT, "<time_limit>, written only when set"),
        "due_at": (DIRECT, "<due_at>"),
        "points_possible": (DIRECT, "<points_possible>"),
        "allowed_attempts": (DIRECT, "<allowed_attempts>"),
        "question_count": (MAPPED, "QTI <item> count (a bank draw is not expanded)"),
    },
    "discussions": {
        "id": (MAPPED, "topic resource identifier: CC identifier"),
        "title": (DIRECT, "topic <title>"),
        "published": (MAPPED, "topicMeta <workflow_state>"),
        "message": (MAPPED, "topic <text>, escaped HTML"),
        "updated_at": (ABSENT, "not in the export"),
        "is_announcement": (MAPPED, "topicMeta <type> announcement/topic"),
        "assignment_id": (MAPPED, "topicMeta <assignment> present"),
        "assignment.due_at": (DIRECT, "topicMeta <assignment><due_at>"),
        "posted_at": (ABSENT, "not in the export"),
        "delayed_post_at": (DIRECT, "topicMeta <delayed_post_at>"),
        "require_initial_post": (DIRECT, "topicMeta <require_initial_post>"),
        "discussion_type": (DIRECT, "topicMeta <discussion_type>"),
        "discussion_subentry_count": (ABSENT, "replies are not exported"),
    },
    "files": {
        "id": (MAPPED, "files_meta.xml <file identifier>: CC identifier"),
        "display_name": (MAPPED, "files_meta.xml <display_name>, else the file name"),
        "filename": (MAPPED, "web_resources/ member name"),
        "published": (MAPPED, "files_meta.xml <hidden>/<locked>"),
        "updated_at": (ABSENT, "not in the export"),
        "content-type": (MAPPED, "guessed from the extension"),
        "size": (MAPPED, "the zip member's size"),
        "folder_path": (MAPPED, "web_resources/ member directory"),
        "bytes": (DIRECT, "web_resources/ member"),
    },
    "outcomes": {
        "outcome.id": (MAPPED, "learning_outcomes.xml identifier: CC identifier"),
        "outcome.title": (DIRECT, "learning_outcomes.xml <title>"),
        "outcome.description": (DIRECT, "learning_outcomes.xml <description>"),
        "outcome.display_name": (DIRECT, "learning_outcomes.xml <display_name>"),
        "outcome_group.title": (MAPPED, "the enclosing <learningOutcomeGroup><title>"),
    },
}

#: Every collection the normalizer builds, in the order the tables print.
COLLECTIONS: tuple[str, ...] = (
    "course",
    "syllabus",
    "front_page",
    "tabs",
    "modules",
    "pages",
    "assignments",
    "quizzes",
    "discussions",
    "announcements",
    "files",
    "assignment_groups",
    "rubrics",
    "outcomes",
)

#: The file whose presence is what "the export carries this collection" means.
CARRIER: dict[str, str] = {
    "course": "course_settings/course_settings.xml + context.xml",
    "syllabus": "course_settings/syllabus.html",
    "front_page": "<meta name=front_page> on a wiki page",
    "tabs": "course_settings.xml <tab_configuration>",
    "modules": "course_settings/module_meta.xml",
    "pages": "wiki_content/*.html",
    "assignments": "<id>/assignment_settings.xml (+ quiz and topic <assignment>)",
    "quizzes": "<id>/assessment_meta.xml",
    "discussions": "<id>.xml topicMeta, type topic",
    "announcements": "<id>.xml topicMeta, type announcement",
    "files": "web_resources/* (+ files_meta.xml)",
    "assignment_groups": "course_settings/assignment_groups.xml",
    "rubrics": "course_settings/rubrics.xml",
    "outcomes": "course_settings/learning_outcomes.xml",
}

#: Canvas course tab constants (``Course::TAB_*``), as the API names them.
TAB_IDS: dict[int, tuple[str, str]] = {
    0: ("home", "Home"),
    1: ("syllabus", "Syllabus"),
    2: ("pages", "Pages"),
    3: ("assignments", "Assignments"),
    4: ("quizzes", "Quizzes"),
    5: ("grades", "Grades"),
    6: ("people", "People"),
    7: ("groups", "Groups"),
    8: ("discussions", "Discussions"),
    10: ("modules", "Modules"),
    11: ("files", "Files"),
    12: ("conferences", "Conferences"),
    13: ("settings", "Settings"),
    14: ("announcements", "Announcements"),
    15: ("outcomes", "Outcomes"),
    16: ("collaborations", "Collaborations"),
    18: ("rubrics", "Rubrics"),
}
TAB_NUMBERS: dict[str, int] = {name: number for number, (name, _) in TAB_IDS.items()}

#: Module item ``content_type`` (a Canvas class name) -> the API's item ``type``.
ITEM_TYPES: dict[str, str] = {
    "WikiPage": "Page",
    "Attachment": "File",
    "ContextModuleSubHeader": "SubHeader",
    "Assignment": "Assignment",
    "Quizzes::Quiz": "Quiz",
    "DiscussionTopic": "Discussion",
    "ExternalUrl": "ExternalUrl",
    "ContextExternalTool": "ExternalTool",
}
ITEM_CONTENT_TYPES: dict[str, str] = {api: canvas for canvas, api in ITEM_TYPES.items()}

#: The tokens Canvas substitutes for course-relative links when it writes an export.
TOKENS = {
    "file": "$IMS-CC-FILEBASE$",
    "wiki": "$WIKI_REFERENCE$",
    "object": "$CANVAS_OBJECT_REFERENCE$",
    "course": "$CANVAS_COURSE_REFERENCE$",
}

CC_NS = "http://www.imsglobal.org/xsd/imsccv1p1/imscp_v1p1"
#: A real export puts Canvas's own extension namespace here. The reader matches local names only,
#: so the synthetic writer uses a neutral one and this repository names no Canvas host at all.
CANVAS_NS = "urn:example:canvas-cc-extensions"
TOPIC_NS = "http://www.imsglobal.org/xsd/imsccv1p1/imsdt_v1p1"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child(element: ET.Element | None, name: str) -> ET.Element | None:
    if element is None:
        return None
    for child in element:
        if _local(child.tag) == name:
            return child
    return None


def _text(element: ET.Element | None, name: str) -> str | None:
    child = _child(element, name)
    if child is None or child.text is None:
        return None
    value = child.text.strip()
    return value or None


def _flag(value: str | None) -> bool | None:
    if value is None:
        return None
    return value.strip().lower() == "true"


def _number(value: str | None) -> float | None:
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


def _integer(value: str | None) -> int | None:
    try:
        return int(float(value)) if value is not None else None
    except ValueError:
        return None


_BODY = re.compile(r"<body[^>]*>(.*)</body>", re.S | re.I)
_TITLE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
_META = re.compile(r"""<meta\s+name=["']([^"']+)["']\s+content=["']([^"']*)["']""", re.I)


def html_body(document: str) -> str:
    """The inside of ``<body>``, or the whole text when there is no body element."""
    match = _BODY.search(document)
    return (match.group(1) if match else document).strip()


def html_meta(document: str) -> dict[str, str]:
    head = document.split("</head>", 1)[0]
    return {name: html.unescape(value) for name, value in _META.findall(head)}


def html_title(document: str) -> str | None:
    match = _TITLE.search(document.split("</head>", 1)[0])
    return html.unescape(match.group(1)).strip() if match else None


# ---------------------------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------------------------


@dataclass
class Collected:
    """One collection as the export gives it."""

    name: str
    #: Whether the file that carries this collection is in the archive at all.
    carrier: bool
    items: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class ExportRead:
    """A whole archive, read into API-shaped payloads."""

    course: dict[str, Any]
    collections: dict[str, Collected]
    #: ``slug -> body html`` for every wiki page.
    page_bodies: dict[str, str]
    #: ``web_resources/... -> size`` for every file member.
    documents: dict[str, int]
    #: Aggregate counts that are not a collection: link tokens in bodies, other carriers.
    extras: Counter[str] = field(default_factory=Counter)

    def state(self, name: str) -> str:
        """``present`` (carrier holds at least one item), ``empty`` or ``absent``."""
        collected = self.collections[name]
        if not collected.carrier:
            return "absent"
        return "present" if collected.items else "empty"


class Archive:
    """A Common Cartridge zip, read-only. Members are read on demand and never written out."""

    def __init__(self, source: Path | zipfile.ZipFile) -> None:
        self.zip = source if isinstance(source, zipfile.ZipFile) else zipfile.ZipFile(source)
        self.infos = {
            info.filename.replace("\\", "/"): info
            for info in self.zip.infolist()
            if not info.is_dir()
        }

    def has(self, name: str) -> bool:
        return name in self.infos

    def text(self, name: str) -> str:
        return self.zip.read(self.infos[name]).decode("utf-8", errors="replace")

    def xml(self, name: str) -> ET.Element | None:
        if name not in self.infos:
            return None
        try:
            return ET.fromstring(self.zip.read(self.infos[name]))
        except ET.ParseError:
            return None


def read_export(source: Path | zipfile.ZipFile, *, embedded_assignments: bool = True) -> ExportRead:
    """Read an export into the payloads :func:`sightline.acquire.normalize` takes.

    ``embedded_assignments`` adds the assignment a graded quiz or topic carries inside its own
    metadata, which is what the API's assignment listing returns. Off, the assignments are only
    the ``assignment_settings.xml`` ones, which is what ``examples/sample-course`` declares.
    """
    archive = Archive(source)
    resources = _resources(archive)
    extras: Counter[str] = Counter()

    course, tabs = _course(archive)
    collections: dict[str, Collected] = {
        "course": Collected("course", carrier=bool(course), items=[course] if course else []),
        "tabs": tabs,
    }

    syllabus_name = "course_settings/syllabus.html"
    syllabus = Collected("syllabus", carrier=archive.has(syllabus_name))
    if syllabus.carrier:
        body = html_body(archive.text(syllabus_name))
        course["syllabus_body"] = body
        if body.strip():
            syllabus.items.append({"syllabus_body": body})
    collections["syllabus"] = syllabus

    pages, page_bodies = _pages(archive)
    collections["pages"] = pages
    collections["front_page"] = Collected(
        "front_page",
        carrier=bool(pages.items),
        items=[page for page in pages.items if page.get("front_page")],
    )

    groups = _assignment_groups(archive)
    collections["assignment_groups"] = groups
    rubrics = _rubrics(archive)
    collections["rubrics"] = rubrics
    rubric_titles = {rubric["id"]: rubric["title"] for rubric in rubrics.items}

    assignments = _assignments(archive, rubric_titles)
    quizzes, quiz_assignments = _quizzes(archive, resources)
    discussions, announcements, topic_assignments = _topics(archive)
    extras["embedded_assignments"] += len(quiz_assignments) + len(topic_assignments)
    if embedded_assignments:
        assignments.items.extend(quiz_assignments)
        assignments.items.extend(topic_assignments)
        assignments.carrier = assignments.carrier or bool(quiz_assignments or topic_assignments)
    collections.update(
        assignments=assignments,
        quizzes=quizzes,
        discussions=discussions,
        announcements=announcements,
    )

    files, documents = _files(archive, resources)
    collections["files"] = files
    collections["modules"] = _modules(archive, resources)
    collections["outcomes"] = _outcomes(archive)

    for body in _bodies(page_bodies, collections):
        for kind, token in TOKENS.items():
            if token in body:
                extras[f"bodies_with_token:{kind}"] += 1
        if re.search(r"""(?:href|src)=["'](?:https?://[^/"']+)?/courses/\d+/""", body):
            extras["bodies_with_course_link"] += 1
        extras["bodies"] += 1
    for name, info in archive.infos.items():
        if name.startswith("course_settings/") and name.endswith(".xml"):
            extras[f"settings_file:{posixpath.basename(name)}"] += 1
        if name.startswith("lti_resource_links/"):
            extras["lti_resource_links"] += 1
        del info

    return ExportRead(
        course=course,
        collections=collections,
        page_bodies=page_bodies,
        documents=documents,
        extras=extras,
    )


def _bodies(page_bodies: Mapping[str, str], collections: Mapping[str, Collected]) -> list[str]:
    found = list(page_bodies.values())
    for name, key in (
        ("assignments", "description"),
        ("quizzes", "description"),
        ("discussions", "message"),
        ("announcements", "message"),
    ):
        found.extend(item.get(key) or "" for item in collections[name].items)
    found.extend(item["syllabus_body"] for item in collections["syllabus"].items)
    return [body for body in found if body]


@dataclass(frozen=True)
class Resource:
    identifier: str
    type: str
    href: str | None
    files: tuple[str, ...]


def _resources(archive: Archive) -> dict[str, Resource]:
    root = archive.xml("imsmanifest.xml")
    found: dict[str, Resource] = {}
    if root is None:
        return found
    for element in root.iter():
        if _local(element.tag) != "resource":
            continue
        identifier = element.get("identifier") or ""
        files = tuple(child.get("href") or "" for child in element if _local(child.tag) == "file")
        found[identifier] = Resource(
            identifier=identifier,
            type=element.get("type") or "",
            href=element.get("href"),
            files=files,
        )
    return found


def _course(archive: Archive) -> tuple[dict[str, Any], Collected]:
    settings = archive.xml("course_settings/course_settings.xml")
    context = archive.xml("course_settings/context.xml")
    tabs = Collected("tabs", carrier=False)
    if settings is None:
        return {}, tabs
    course: dict[str, Any] = {
        "id": _text(context, "course_id") if context is not None else None,
        "name": _text(settings, "title"),
        "course_code": _text(settings, "course_code"),
        "start_at": _text(settings, "start_at"),
        "end_at": _text(settings, "conclude_at"),
        "default_view": _text(settings, "default_view"),
        "is_public": _flag(_text(settings, "is_public")),
    }
    raw = _text(settings, "tab_configuration")
    if raw:
        tabs.carrier = True
        try:
            entries = json.loads(raw)
        except ValueError:
            entries = []
        for position, entry in enumerate(entries, start=1):
            if not isinstance(entry, Mapping):
                continue
            number = entry.get("id")
            if isinstance(number, str) and number.startswith("context_external_tool"):
                identifier, label, kind = number, None, "external"
            elif str(number).isdigit():
                identifier, label = TAB_IDS.get(int(number), (f"tab_{number}", None))
                kind = "internal"
            else:
                identifier, label, kind = str(number), None, "internal"
            tabs.items.append(
                {
                    "id": identifier,
                    "label": label,
                    "position": position,
                    "hidden": bool(entry.get("hidden", False)),
                    "type": kind,
                }
            )
    return course, tabs


def _pages(archive: Archive) -> tuple[Collected, dict[str, str]]:
    names = sorted(
        name
        for name in archive.infos
        if name.startswith("wiki_content/") and name.endswith(".html")
    )
    pages = Collected("pages", carrier=bool(names))
    bodies: dict[str, str] = {}
    for name in names:
        document = archive.text(name)
        slug = posixpath.splitext(posixpath.basename(name))[0]
        meta = html_meta(document)
        bodies[slug] = html_body(document)
        pages.items.append(
            {
                "url": slug,
                "title": html_title(document),
                "published": meta.get("workflow_state") == "active",
                "front_page": meta.get("front_page") == "true",
            }
        )
    return pages, bodies


def _assignment_groups(archive: Archive) -> Collected:
    root = archive.xml("course_settings/assignment_groups.xml")
    groups = Collected("assignment_groups", carrier=root is not None)
    for element in root.iter() if root is not None else ():
        if _local(element.tag) != "assignmentGroup":
            continue
        groups.items.append(
            {
                "id": element.get("identifier"),
                "name": _text(element, "title"),
                "position": _integer(_text(element, "position")),
                "group_weight": _number(_text(element, "group_weight")),
            }
        )
    return groups


def _rubrics(archive: Archive) -> Collected:
    root = archive.xml("course_settings/rubrics.xml")
    rubrics = Collected("rubrics", carrier=root is not None)
    for element in root if root is not None else ():
        if _local(element.tag) != "rubric":
            continue
        criteria = _child(element, "criteria")
        rubrics.items.append(
            {
                "id": element.get("identifier"),
                "title": _text(element, "title"),
                "data": [
                    {} for child in (criteria if criteria is not None else ()) if child is not None
                ],
                "points_possible": _number(_text(element, "points_possible")),
                "free_form_criterion_comments": _flag(
                    _text(element, "free_form_criterion_comments")
                ),
            }
        )
    return rubrics


def _assignment_payload(
    element: ET.Element,
    identifier: str | None,
    description: str | None,
    rubric_titles: Mapping[str, str],
) -> dict[str, Any]:
    rubric_ref = _text(element, "rubric_identifierref")
    submission = _text(element, "submission_types")
    return {
        "id": identifier,
        "name": _text(element, "title"),
        "published": _text(element, "workflow_state") == "published",
        "description": description,
        "due_at": _text(element, "due_at"),
        "unlock_at": _text(element, "unlock_at"),
        "lock_at": _text(element, "lock_at"),
        "points_possible": _number(_text(element, "points_possible")),
        "grading_type": _text(element, "grading_type"),
        "submission_types": [value for value in (submission or "").split(",") if value],
        "assignment_group_id": _text(element, "assignment_group_identifierref"),
        "rubric": [{}] if rubric_ref else None,
        "rubric_settings": {"title": rubric_titles.get(rubric_ref)} if rubric_ref else None,
        "omit_from_final_grade": _flag(_text(element, "omit_from_final_grade")),
    }


def _assignments(archive: Archive, rubric_titles: Mapping[str, str]) -> Collected:
    names = sorted(name for name in archive.infos if name.endswith("/assignment_settings.xml"))
    assignments = Collected("assignments", carrier=bool(names))
    for name in names:
        root = archive.xml(name)
        if root is None:
            continue
        folder = posixpath.dirname(name)
        siblings = [
            other
            for other in archive.infos
            if posixpath.dirname(other) == folder and other.endswith(".html")
        ]
        description = html_body(archive.text(siblings[0])) if siblings else None
        assignments.items.append(
            _assignment_payload(root, root.get("identifier"), description, rubric_titles)
        )
    return assignments


def _qti_items(archive: Archive, names: Iterable[str]) -> int | None:
    for name in names:
        root = archive.xml(name)
        if root is not None:
            return sum(1 for element in root.iter() if _local(element.tag) == "item")
    return None


def _quizzes(
    archive: Archive, resources: Mapping[str, Resource]
) -> tuple[Collected, list[dict[str, Any]]]:
    names = sorted(name for name in archive.infos if name.endswith("/assessment_meta.xml"))
    quizzes = Collected("quizzes", carrier=bool(names))
    embedded: list[dict[str, Any]] = []
    for name in names:
        root = archive.xml(name)
        if root is None:
            continue
        identifier = root.get("identifier") or posixpath.dirname(name)
        qti = [
            f"non_cc_assessments/{identifier}.xml.qti",
            f"{posixpath.dirname(name)}/assessment_qti.xml",
        ]
        quizzes.items.append(
            {
                "id": identifier,
                "title": _text(root, "title"),
                "published": _text(root, "workflow_state") == "published",
                "description": _text(root, "description"),
                "quiz_type": _text(root, "quiz_type"),
                "time_limit": _integer(_text(root, "time_limit")),
                "due_at": _text(root, "due_at"),
                "points_possible": _number(_text(root, "points_possible")),
                "allowed_attempts": _integer(_text(root, "allowed_attempts")),
                "question_count": _qti_items(archive, qti),
            }
        )
        attached = _child(root, "assignment")
        if attached is not None:
            payload = _assignment_payload(attached, attached.get("identifier"), None, {})
            payload["name"] = payload["name"] or _text(root, "title")
            embedded.append(payload)
    del resources
    return quizzes, embedded


def _topics(archive: Archive) -> tuple[Collected, Collected, list[dict[str, Any]]]:
    metas: list[ET.Element] = []
    topics: dict[str, ET.Element] = {}
    for name in sorted(archive.infos):
        if "/" in name or not name.endswith(".xml") or name == "imsmanifest.xml":
            continue
        root = archive.xml(name)
        if root is None:
            continue
        stem = posixpath.splitext(name)[0]
        if _local(root.tag) == "topicMeta":
            metas.append(root)
        elif _local(root.tag) == "topic":
            topics[stem] = root
    discussions = Collected("discussions", carrier=False)
    announcements = Collected("announcements", carrier=False)
    embedded: list[dict[str, Any]] = []
    for meta in metas:
        topic_id = _text(meta, "topic_id") or ""
        topic = topics.get(topic_id)
        announcement = _text(meta, "type") == "announcement"
        attached = _child(meta, "assignment")
        target = announcements if announcement else discussions
        target.carrier = True
        state = _text(meta, "workflow_state")
        payload = {
            "id": topic_id,
            "title": _text(topic, "title") or _text(meta, "title"),
            "published": None if state is None else state != "unpublished",
            "message": _text(topic, "text"),
            "is_announcement": announcement,
            "assignment_id": attached.get("identifier") if attached is not None else None,
            "assignment": ({"due_at": _text(attached, "due_at")} if attached is not None else None),
            "delayed_post_at": _text(meta, "delayed_post_at"),
            "require_initial_post": _flag(_text(meta, "require_initial_post")),
            "discussion_type": _text(meta, "discussion_type"),
        }
        target.items.append(payload)
        if attached is not None:
            graded = _assignment_payload(attached, attached.get("identifier"), None, {})
            graded["name"] = graded["name"] or payload["title"]
            embedded.append(graded)
    return discussions, announcements, embedded


def _files(archive: Archive, resources: Mapping[str, Resource]) -> tuple[Collected, dict[str, int]]:
    documents = {
        name: info.file_size
        for name, info in sorted(archive.infos.items())
        if name.startswith("web_resources/")
    }
    files = Collected("files", carrier=bool(documents))
    meta: dict[str, ET.Element] = {}
    root = archive.xml("course_settings/files_meta.xml")
    for element in root.iter() if root is not None else ():
        if _local(element.tag) == "file" and element.get("identifier"):
            meta[element.get("identifier") or ""] = element
    by_href = {
        resource.href: resource.identifier
        for resource in resources.values()
        if resource.href and resource.href.startswith("web_resources/")
    }
    for href, size in documents.items():
        identifier = by_href.get(href)
        entry = meta.get(identifier or "")
        hidden = _flag(_text(entry, "hidden")) if entry is not None else None
        locked = _flag(_text(entry, "locked")) if entry is not None else None
        filename = posixpath.basename(href)
        files.items.append(
            {
                "id": identifier or f"export:{href}",
                "display_name": (_text(entry, "display_name") if entry is not None else None)
                or filename,
                "filename": filename,
                "published": not (hidden or locked),
                "content-type": mimetypes.guess_type(filename)[0],
                "size": size,
                "folder_path": posixpath.dirname(href[len("web_resources/") :]) or None,
                "local_path": href,
            }
        )
    return files, documents


def _modules(archive: Archive, resources: Mapping[str, Resource]) -> Collected:
    root = archive.xml("course_settings/module_meta.xml")
    modules = Collected("modules", carrier=root is not None)
    for element in root if root is not None else ():
        if _local(element.tag) != "module":
            continue
        requirements: dict[str, str] = {}
        block = _child(element, "completionRequirements")
        for requirement in block if block is not None else ():
            ref = _text(requirement, "identifierref")
            if ref:
                requirements[ref] = requirement.get("type") or ""
        prerequisites = _child(element, "prerequisites")
        items = []
        listed = _child(element, "items")
        for item in listed if listed is not None else ():
            if _local(item.tag) != "item":
                continue
            content_type = _text(item, "content_type") or ""
            ref = _text(item, "identifierref")
            item_type = ITEM_TYPES.get(content_type, content_type)
            resource = resources.get(ref or "")
            page_url = None
            if item_type == "Page" and resource is not None and resource.href:
                page_url = posixpath.splitext(posixpath.basename(resource.href))[0]
            items.append(
                {
                    "id": item.get("identifier"),
                    "title": _text(item, "title"),
                    "type": item_type,
                    "position": _integer(_text(item, "position")),
                    "indent": _integer(_text(item, "indent")),
                    "published": _text(item, "workflow_state") == "active",
                    "page_url": page_url,
                    "content_id": ref if item_type not in {"Page", "SubHeader"} else None,
                    "external_url": _text(item, "url"),
                    "completion_requirement": (
                        {"type": requirements[item.get("identifier") or ""]}
                        if (item.get("identifier") or "") in requirements
                        else None
                    ),
                }
            )
        modules.items.append(
            {
                "id": element.get("identifier"),
                "name": _text(element, "title"),
                "position": _integer(_text(element, "position")),
                "published": _text(element, "workflow_state") == "active",
                "unlock_at": _text(element, "unlock_at"),
                "prerequisite_module_ids": [
                    _text(entry, "identifierref")
                    for entry in (prerequisites if prerequisites is not None else ())
                    if _text(entry, "identifierref")
                ],
                "items": items,
                "items_count": len(items),
            }
        )
    return modules


def _outcomes(archive: Archive) -> Collected:
    root = archive.xml("course_settings/learning_outcomes.xml")
    outcomes = Collected("outcomes", carrier=root is not None)

    def walk(element: ET.Element, group: str) -> None:
        for child in element:
            name = _local(child.tag)
            if name == "learningOutcomeGroup":
                walk(child, _text(child, "title") or group)
            elif name == "learningOutcomes":
                walk(child, group)
            elif name == "learningOutcome":
                outcomes.items.append(
                    {
                        "outcome": {
                            "id": child.get("identifier"),
                            "title": _text(child, "title"),
                            "description": _text(child, "description"),
                            "display_name": _text(child, "display_name"),
                        },
                        "outcome_group": {"title": group},
                    }
                )

    if root is not None:
        walk(root, "")
    return outcomes


# ---------------------------------------------------------------------------------------------
# Link tokens back to course-relative paths
# ---------------------------------------------------------------------------------------------

_TOKEN_LINK = re.compile(
    r"""(?P<attr>(?:href|src)=["'])(?P<token>\$(?:IMS-CC-FILEBASE|WIKI_REFERENCE|"""
    r"""CANVAS_OBJECT_REFERENCE|CANVAS_COURSE_REFERENCE)\$)(?P<rest>[^"']*)"""
)


def rewrite_links(body: str | None, course_id: str) -> str | None:
    """Turn Canvas's export tokens back into course-relative paths, the way a build would.

    The object reference keeps its CC identifier: no Canvas id is recoverable from an export (see
    ``README.md``), so ``/courses/<id>/assignments/g…`` is as close as the export gets.
    """
    if not body:
        return body

    def one(match: re.Match[str]) -> str:
        token, rest = match.group("token"), match.group("rest")
        if token == TOKENS["file"]:
            path = unquote(rest.split("?", 1)[0]).lstrip("/")
            return f"{match.group('attr')}/courses/{course_id}/files/{path}"
        return f"{match.group('attr')}/courses/{course_id}{rest}"

    return _TOKEN_LINK.sub(one, body)


# ---------------------------------------------------------------------------------------------
# Writing a synthetic export from a bundle
# ---------------------------------------------------------------------------------------------


def cc_id(kind: str, canvas_id: str) -> str:
    """A CC identifier in Canvas's own form: ``g`` + MD5 of the asset string.

    The sample bundle has local ids only, so this hashes ``<kind>_<id>``; Canvas hashes the
    *global* asset string. The shape is the same and nothing in a reader can tell the difference.
    """
    return "g" + md5(f"{kind}_{canvas_id}".encode()).hexdigest()  # noqa: S324 -- an identifier


def _xml(tag: str, children: Mapping[str, Any], *, identifier: str | None = None) -> str:
    attrs = f' identifier="{identifier}"' if identifier else ""
    inner = []
    for name, value in children.items():
        if value is None:
            continue
        if isinstance(value, bool):
            value = "true" if value else "false"
        inner.append(f"<{name}>{html.escape(str(value), quote=False)}</{name}>")
    return f'<{tag} xmlns="{CANVAS_NS}"{attrs}>' + "".join(inner) + f"</{tag}>"


def _document(title: str, body: str, meta: Mapping[str, str] | None = None) -> str:
    metas = "".join(
        f'<meta name="{name}" content="{html.escape(value)}"/>'
        for name, value in (meta or {}).items()
    )
    return (
        '<html>\n<head>\n<meta http-equiv="Content-Type" content="text/html; charset=utf-8">\n'
        f"<title>{html.escape(title)}</title>\n{metas}\n</head>\n<body>\n{body}\n</body>\n</html>\n"
    )


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "item"


def build_export(
    bundle: Path,
    destination: Path,
    *,
    drop: Iterable[str] = (),
    file_bytes: bytes = b"synthetic placeholder bytes\n",
) -> Path:
    """Write a Canvas-shaped CC archive holding what a bundle holds, minus ``drop``.

    Writes only what Canvas's exporter writes, so the fields an export does not carry (update
    times, posting times, reply counts, Canvas ids) are lost here exactly as they are for real.
    ``drop`` names collections from :data:`COLLECTIONS` whose carrier is left out entirely, which
    is how the self-test proves the reader reports an absence.
    """
    dropped = set(drop)
    unknown = dropped - set(COLLECTIONS)
    if unknown:
        raise ValueError(f"unknown collection(s) to drop: {sorted(unknown)}")
    course_doc = json.loads((bundle / "course.json").read_text(encoding="utf-8"))
    course = course_doc["course"]
    course_id = str(course["id"])

    def body_of(node: Mapping[str, Any]) -> str:
        reference = node.get("body_file")
        if not reference:
            return node.get("body_html") or ""
        return (bundle / reference).read_text(encoding="utf-8")

    files = course_doc.get("files") or []
    file_paths: dict[str, str] = {}
    for entry in files:
        folder = (entry.get("folder_path") or "").removeprefix("course files").strip("/")
        name = entry["filename"]
        key = str(entry.get("canvas_id") or entry["id"])
        file_paths[key] = posixpath.join(folder, name) if folder else name
    object_kinds = {
        "assignments": "assignment",
        "quizzes": "quiz",
        "discussion_topics": "discussion_topic",
        "modules": "context_module",
    }

    def tokenize(body: str) -> str:
        prefix = rf"(?:https?://[^/\"']+)?/courses/{re.escape(course_id)}"

        def file_ref(match: re.Match[str]) -> str:
            path = file_paths.get(match.group(1))
            if path is None:
                return match.group(0)
            return f"{TOKENS['file']}/{path.replace(' ', '%20')}"

        body = re.sub(prefix + r"/files/(\d+)(?:/(?:download|preview))?", file_ref, body)
        body = re.sub(prefix + r"/pages/", TOKENS["wiki"] + "/pages/", body)

        def object_ref(match: re.Match[str]) -> str:
            kind = match.group(1)
            if match.group(2) == "syllabus":
                return f"{TOKENS['course']}/{kind}/syllabus"
            return f"{TOKENS['object']}/{kind}/{cc_id(object_kinds[kind], match.group(2))}"

        body = re.sub(
            prefix + r"/(assignments|quizzes|discussion_topics|modules)/(\w+)", object_ref, body
        )
        return re.sub(prefix + r"(?=[/\"'])", TOKENS["course"], body)

    members: dict[str, str | bytes] = {}
    resources: list[str] = []

    def resource(identifier: str, kind: str, href: str | None, extra: Iterable[str] = ()) -> None:
        href_attr = f' href="{html.escape(href)}"' if href else ""
        files_xml = "".join(
            f'<file href="{html.escape(name)}"/>' for name in ([href] if href else []) + list(extra)
        )
        resources.append(
            f'<resource identifier="{identifier}" type="{kind}"{href_attr}>{files_xml}</resource>'
        )

    # course settings ------------------------------------------------------------------------
    if "course" not in dropped:
        members["course_settings/context.xml"] = _xml(
            "context_info", {"course_id": course_id, "course_name": course.get("name")}
        )
        tab_config = []
        if "tabs" not in dropped:
            for tab in sorted(course_doc.get("navigation") or [], key=lambda t: t["position"]):
                number = TAB_NUMBERS.get(tab["id"])
                entry: dict[str, Any] = {
                    "id": number if number is not None else tab["id"],
                }
                if tab.get("hidden"):
                    entry["hidden"] = True
                tab_config.append(entry)
        settings = {
            "title": course.get("name"),
            "course_code": course.get("course_code"),
            "start_at": course.get("start_at"),
            "conclude_at": course.get("end_at"),
            "is_public": course.get("is_public"),
            "default_view": course.get("default_view"),
            "tab_configuration": json.dumps(tab_config) if tab_config else None,
        }
        members["course_settings/course_settings.xml"] = _xml(
            "course", settings, identifier=cc_id("course", course_id)
        )
    syllabus = course_doc.get("syllabus")
    if syllabus and "syllabus" not in dropped:
        members["course_settings/syllabus.html"] = _document(
            "Syllabus", tokenize(body_of(syllabus))
        )

    # assignment groups and rubrics ------------------------------------------------------------
    if "assignment_groups" not in dropped:
        members["course_settings/assignment_groups.xml"] = (
            f'<assignmentGroups xmlns="{CANVAS_NS}">'
            + "".join(
                _xml(
                    "assignmentGroup",
                    {
                        "title": group["name"],
                        "position": group.get("position"),
                        "group_weight": group.get("group_weight"),
                    },
                    identifier=cc_id("assignment_group", group["id"]),
                )
                for group in course_doc.get("assignment_groups") or []
            )
            + "</assignmentGroups>"
        )
    rubric_ids: dict[str, str] = {}
    if "rubrics" not in dropped and course_doc.get("rubrics"):
        parts = []
        for rubric in course_doc["rubrics"]:
            identifier = cc_id("rubric", rubric["id"])
            rubric_ids[rubric["title"]] = identifier
            criteria = "".join(
                "<criterion><criterion_id>c</criterion_id></criterion>"
                for _ in range(int(rubric.get("criteria_count") or 0))
            )
            parts.append(
                f'<rubric identifier="{identifier}"><title>{html.escape(rubric["title"])}</title>'
                f"<points_possible>{rubric.get('points_possible') or 0}</points_possible>"
                "<free_form_criterion_comments>"
                f"{'true' if rubric.get('free_form_comments') else 'false'}"
                f"</free_form_criterion_comments><criteria>{criteria}</criteria></rubric>"
            )
        members["course_settings/rubrics.xml"] = (
            f'<rubrics xmlns="{CANVAS_NS}">' + "".join(parts) + "</rubrics>"
        )

    # pages --------------------------------------------------------------------------------------
    page_resources: dict[str, str] = {}
    if "pages" not in dropped:
        for page in course_doc.get("pages") or []:
            identifier = cc_id("wiki_page", page["slug"])
            href = f"wiki_content/{page['slug']}.html"
            meta = {
                "identifier": identifier,
                "editing_roles": "teachers",
                "workflow_state": "active" if page.get("published", True) else "unpublished",
            }
            if page.get("front_page") and "front_page" not in dropped:
                meta["front_page"] = "true"
            members[href] = _document(page["title"], tokenize(body_of(page)), meta)
            page_resources[page["id"]] = identifier
            resource(identifier, "webcontent", href)

    # assignments, quizzes, topics -------------------------------------------------------------
    target_ids: dict[str, str] = dict(page_resources)
    group_ids = {
        str(group["id"]): cc_id("assignment_group", group["id"])
        for group in course_doc.get("assignment_groups") or []
    }

    def assignment_fields(entry: Mapping[str, Any], title: str) -> dict[str, Any]:
        return {
            "title": title,
            "due_at": entry.get("due_at"),
            "lock_at": entry.get("lock_at"),
            "unlock_at": entry.get("unlock_at"),
            "points_possible": entry.get("points_possible"),
            "grading_type": entry.get("grading_type"),
            "submission_types": ",".join(entry.get("submission_types") or ()),
            "assignment_group_identifierref": group_ids.get(
                str(entry.get("assignment_group_id") or "")
            ),
            "rubric_identifierref": (
                rubric_ids.get(entry.get("rubric_title") or "") if entry.get("has_rubric") else None
            ),
            "workflow_state": "published" if entry.get("published", True) else "unpublished",
            "omit_from_final_grade": entry.get("omit_from_final_grade"),
        }

    if "assignments" not in dropped:
        for entry in course_doc.get("assignments") or []:
            identifier = cc_id("assignment", entry["canvas_id"])
            target_ids[entry["id"]] = identifier
            slug = _slugify(entry["title"])
            members[f"{identifier}/{slug}.html"] = _document(
                entry["title"], tokenize(body_of(entry))
            )
            members[f"{identifier}/assignment_settings.xml"] = _xml(
                "assignment",
                assignment_fields(entry, entry["title"]),
                identifier=identifier,
            )
            resource(
                identifier,
                "associatedcontent/imscc_xmlv1p1/learning-application-resource",
                f"{identifier}/{slug}.html",
                [f"{identifier}/assignment_settings.xml"],
            )
    if "quizzes" not in dropped:
        for entry in course_doc.get("quizzes") or []:
            identifier = cc_id("quiz", entry["canvas_id"])
            target_ids[entry["id"]] = identifier
            meta = {
                "title": entry["title"],
                "description": tokenize(body_of(entry)),
                "quiz_type": entry.get("quiz_type"),
                "time_limit": entry.get("time_limit"),
                "due_at": entry.get("due_at"),
                "points_possible": entry.get("points_possible"),
                "allowed_attempts": entry.get("allowed_attempts"),
                "workflow_state": "published" if entry.get("published", True) else "unpublished",
            }
            xml_meta = _xml("quiz", meta, identifier=identifier)
            graded_quiz = entry.get("quiz_type") in {"assignment", "graded_survey"}
            if graded_quiz and "assignments" not in dropped:
                inner = _xml(
                    "assignment",
                    {
                        **assignment_fields(entry, entry["title"]),
                        "submission_types": "online_quiz",
                    },
                    identifier=cc_id("assignment", f"quiz{entry['canvas_id']}"),
                ).replace(f' xmlns="{CANVAS_NS}"', "")
                xml_meta = xml_meta.replace("</quiz>", inner + "</quiz>")
            members[f"{identifier}/assessment_meta.xml"] = xml_meta
            items = "".join(
                f'<item ident="q{n}"><presentation/></item>'
                for n in range(int(entry.get("question_count") or 0))
            )
            members[f"non_cc_assessments/{identifier}.xml.qti"] = (
                '<questestinterop xmlns="http://www.imsglobal.org/xsd/ims_qtiasiv1p2">'
                f'<assessment ident="{identifier}"><section ident="root">{items}</section>'
                "</assessment></questestinterop>"
            )
            resource(
                identifier,
                "associatedcontent/imscc_xmlv1p1/learning-application-resource",
                f"{identifier}/assessment_meta.xml",
                [f"non_cc_assessments/{identifier}.xml.qti"],
            )
    for key, kind in (("discussions", "topic"), ("announcements", "announcement")):
        if key in dropped:
            continue
        for entry in course_doc.get(key) or []:
            identifier = cc_id("discussion_topic", entry["canvas_id"])
            meta_id = cc_id("discussion_topic_meta", entry["canvas_id"])
            target_ids[entry["id"]] = identifier
            members[f"{identifier}.xml"] = (
                f'<topic xmlns="{TOPIC_NS}"><title>{html.escape(entry["title"])}</title>'
                f'<text texttype="text/html">{html.escape(tokenize(body_of(entry)))}</text>'
                "</topic>"
            )
            fields = {
                "topic_id": identifier,
                "title": entry["title"],
                "type": kind,
                "discussion_type": entry.get("discussion_type"),
                "workflow_state": "active" if entry.get("published", True) else "unpublished",
                "delayed_post_at": entry.get("delayed_post_at"),
                "require_initial_post": entry.get("require_initial_post"),
            }
            xml_meta = _xml("topicMeta", fields, identifier=meta_id)
            if entry.get("graded") and "assignments" not in dropped:
                inner = _xml(
                    "assignment",
                    {
                        "title": entry["title"],
                        "due_at": entry.get("due_at"),
                        "submission_types": "discussion_topic",
                        "workflow_state": "published",
                    },
                    identifier=cc_id("assignment", f"topic{entry['canvas_id']}"),
                ).replace(f' xmlns="{CANVAS_NS}"', "")
                xml_meta = xml_meta.replace("</topicMeta>", inner + "</topicMeta>")
            members[f"{meta_id}.xml"] = xml_meta
            resource(identifier, "imsdt_xmlv1p1", None, [f"{identifier}.xml"])
            resource(
                meta_id,
                "associatedcontent/imscc_xmlv1p1/learning-application-resource",
                f"{meta_id}.xml",
            )

    # files ------------------------------------------------------------------------------------
    if "files" not in dropped:
        file_meta = []
        for entry in files:
            key = str(entry.get("canvas_id") or entry["id"])
            identifier = cc_id("attachment", key)
            target_ids[entry["id"]] = identifier
            href = f"web_resources/{file_paths[key]}"
            members[href] = file_bytes
            resource(identifier, "webcontent", href)
            file_meta.append(
                f'<file identifier="{identifier}"><category>uncategorized</category>'
                + ("<hidden>true</hidden>" if entry.get("published") is False else "")
                + "</file>"
            )
        members["course_settings/files_meta.xml"] = (
            f'<fileMeta xmlns="{CANVAS_NS}"><files>' + "".join(file_meta) + "</files></fileMeta>"
        )

    # modules ----------------------------------------------------------------------------------
    organization = []
    if "modules" not in dropped:
        module_xml = []
        for module in course_doc.get("modules") or []:
            identifier = cc_id("context_module", module["canvas_id"])
            items_xml = []
            requirements = []
            org_items = []
            for item in module.get("items") or []:
                item_id = cc_id("content_tag", item["canvas_id"])
                item_type = item.get("item_type") or ""
                ref = target_ids.get(item.get("target_id") or "")
                items_xml.append(
                    _xml(
                        "item",
                        {
                            "content_type": ITEM_CONTENT_TYPES.get(item_type, item_type),
                            "workflow_state": (
                                "active" if item.get("published", True) else "unpublished"
                            ),
                            "title": item.get("title"),
                            "identifierref": ref,
                            "url": item.get("external_url"),
                            "position": item.get("position"),
                            "indent": item.get("indent") or 0,
                        },
                        identifier=item_id,
                    ).replace(f' xmlns="{CANVAS_NS}"', "")
                )
                if item.get("completion_requirement"):
                    requirements.append(
                        f'<completionRequirement type="{item["completion_requirement"]}">'
                        f"<identifierref>{item_id}</identifierref></completionRequirement>"
                    )
                ref_attr = f' identifierref="{ref}"' if ref else ""
                org_items.append(
                    f'<item identifier="{item_id}"{ref_attr}>'
                    f"<title>{html.escape(item.get('title') or '')}</title></item>"
                )
            prerequisites = "".join(
                '<prerequisite type="context_module">'
                f"<identifierref>{cc_id('context_module', str(value).split(':')[-1])}"
                "</identifierref></prerequisite>"
                for value in module.get("prerequisite_module_ids") or ()
            )
            module_xml.append(
                f'<module identifier="{identifier}"><title>{html.escape(module["title"])}</title>'
                f"<workflow_state>{'active' if module.get('published', True) else 'unpublished'}"
                f"</workflow_state><position>{module.get('position') or 0}</position>"
                + (
                    f"<unlock_at>{module['unlock_at']}</unlock_at>"
                    if module.get("unlock_at")
                    else ""
                )
                + f"<prerequisites>{prerequisites}</prerequisites>"
                + (
                    f"<completionRequirements>{''.join(requirements)}</completionRequirements>"
                    if requirements
                    else ""
                )
                + f"<items>{''.join(items_xml)}</items></module>"
            )
            organization.append(
                f'<item identifier="{identifier}"><title>{html.escape(module["title"])}</title>'
                + "".join(org_items)
                + "</item>"
            )
        members["course_settings/module_meta.xml"] = (
            f'<modules xmlns="{CANVAS_NS}">' + "".join(module_xml) + "</modules>"
        )

    # outcomes ---------------------------------------------------------------------------------
    if "outcomes" not in dropped and course_doc.get("outcomes"):
        groups: dict[str, list[str]] = {}
        for outcome in course_doc["outcomes"]:
            groups.setdefault(outcome.get("group") or "", []).append(
                _xml(
                    "learningOutcome",
                    {
                        "title": outcome["title"],
                        "description": outcome.get("description"),
                        "display_name": outcome.get("display_name"),
                    },
                    identifier=cc_id("learning_outcome", outcome["canvas_id"]),
                ).replace(f' xmlns="{CANVAS_NS}"', "")
            )
        members["course_settings/learning_outcomes.xml"] = (
            f'<learningOutcomes xmlns="{CANVAS_NS}">'
            + "".join(
                f'<learningOutcomeGroup identifier="{cc_id("outcome_group", title)}">'
                f"<title>{html.escape(title)}</title><learningOutcomes>{''.join(items)}"
                "</learningOutcomes></learningOutcomeGroup>"
                for title, items in groups.items()
            )
            + "</learningOutcomes>"
        )

    members["imsmanifest.xml"] = (
        f'<manifest identifier="{cc_id("manifest", course_id)}" xmlns="{CC_NS}">'
        '<organizations><organization identifier="org_1" structure="rooted-hierarchy">'
        f'<item identifier="LearningModules">{"".join(organization)}</item>'
        "</organization></organizations>"
        f"<resources>{''.join(resources)}</resources></manifest>"
    )

    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(members):
            content = members[name]
            archive.writestr(name, content if isinstance(content, bytes) else content.encode())
    return destination


__all__ = [
    "ABSENT",
    "CARRIER",
    "COLLECTIONS",
    "DIRECT",
    "FIELD_MAP",
    "MAPPED",
    "Collected",
    "ExportRead",
    "build_export",
    "cc_id",
    "read_export",
    "rewrite_links",
]
