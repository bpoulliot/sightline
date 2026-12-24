"""D48: stated objectives, located in the course's own words (roadmap item 94).

**Why this exists.** RSI 1, COAL 1 and COAL 2 ask whether a course's objectives are articulated.
D11 counts the learning outcomes the course *records in Canvas*, and a course that states its
objectives in its syllabus and module overviews, and never opens the Outcomes tool, read as "no
objectives" and was proposed a revision band for it. The first reviewed RSI course did exactly
that: its syllabus is a Word file, its objectives are in fourteen module overviews, and its Outcomes
tool is empty. This detector reads where objectives are written instead.

**What it reads.** The syllabus body, every page, every assignment and quiz body, and the text of
every Word and PDF file whose bytes were acquired (:mod:`sightline.detect.doctext`). A file whose
text cannot be read is recorded as such, never as a file with no objectives in it.

**What counts as a stated objective, as a rule a reviewer can check:**

* a **list under an objectives heading**: a heading, or a short label line, naming objectives,
  learning outcomes, CLOs, SLOs or competencies, and the numbered or bulleted items under it;
* a **labelled objective** anywhere: a line opening ``CLO 3:``, ``SLO #2.``, ``Objective 1:``;
* an **opener**: a sentence with *students will be able to*, *by the end of this module*, *upon
  completion of this course* and the like, or the list it introduces.

Each item has to **open with a task verb** from the table in :mod:`sightline.extract.bloom` (after
the label, and after a *students will (be able to)* or one adverb). That is what keeps a topic list
out: "Rhetorical situations" under an objectives heading states no objective and is not counted.
Whether the wording describes a single, discrete, measurable behaviour is **not** decided here. It
is the reviewer's reading, and every surface showing these says so.

**What it reports.** Each located objective is recorded with its place, its text exactly as written,
how it was found and its level: **course** where the place is the syllabus or is named as the
syllabus, or the label names the course (*Course objectives*, *CLO*); **module** otherwise. These
are located evidence, never observations: nothing is priced for them. When the course holds none,
one observation says so and names what was searched. That observation stands on a rubric row only
where the row pass finds none either (:func:`sightline.rubric.project.settle`): a parser's empty
search is not, by itself, an absence.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from ..extract.bloom import classify
from ..model import Artifact, ArtifactKind, CourseFile
from .base import Detector, Finding, Location, Severity, Survey, Tier
from .doctext import HEADING, ITEM, TEXT, TEXT_EXTENSIONS, DocumentText, TextLine, document_text
from .html_scan import HEADING_TAGS, INLINE_TAGS, Scan, verbatim
from .structure import matches

# ---------------------------------------------------------------------------------------------
# The vocabulary
# ---------------------------------------------------------------------------------------------

#: A heading or label naming objectives. "Outcomes" needs a qualifier: "expected outcomes of the
#: project" is not a statement of what a learner will learn, and "learning outcomes" is.
OBJECTIVES_HEADING = re.compile(
    r"\bobjectives?\b"
    r"|\b(?:learning|course|student|module|unit|week|lesson|program|programme)\s+outcomes?\b"
    r"|\bCLOs?\b|\bSLOs?\b|\bcompetenc(?:y|ies)\b",
    re.IGNORECASE,
)

#: A line opening with an objective's own label: ``CLO #3:``, ``SLO 2.``, ``Objective 1 -``.
LABELLED = re.compile(
    r"^\W*(?P<label>(?:course\s+|module\s+|learning\s+|student\s+)*"
    r"(?:CLO|SLO|LO|objective|outcome)\s*#?\s*\d{1,2}[a-z]?)\s*[:.)\-–—]\s*(?P<rest>\S.*)$",
    re.IGNORECASE,
)

#: A sentence introducing what a learner will be able to do.
OPENER = re.compile(
    r"\b(?:students|learners|you|participants)\s+(?:will|should)\s+be\s+able\s+to\b"
    r"|\bby\s+the\s+end\s+of\s+(?:this|the)\s+(?:course|class|module|unit|week|lesson|semester|term)\b"
    r"|\bupon\s+(?:successful\s+)?completion\s+of\s+(?:this|the)\s+"
    r"(?:course|class|module|unit|week|lesson)\b"
    r"|\b(?:after|on)\s+(?:successfully\s+)?completing\s+(?:this|the)\s+"
    r"(?:course|class|module|unit|week|lesson)\b",
    re.IGNORECASE,
)

#: Where the objective itself starts, after an opener: "...will be able to", "...students will".
_AFTER_OPENER = re.compile(
    r"\b(?:will|should|can)\s+(?:be\s+able\s+to\b\s*)?|\bable\s+to\b\s*",
    re.IGNORECASE,
)

#: A list marker written as text: ``1.``, ``(a)``, ``•``, ``-``.
_ENUMERATOR = re.compile(r"^\s*(?:\(?\d{1,2}[.)]|\(?[a-zA-Z][.)]|[•▪◦●○■□‣⁃∙·*\-–—])\s+")

#: What may come before the verb: "Students will be able to", "You will", "Learners can".
_SUBJECT = re.compile(
    r"^(?:(?:students|learners|you|participants)\s+(?:will|should|can|are\s+expected\s+to)\s+"
    r"(?:be\s+able\s+to\s+)?|(?:be\s+)?able\s+to\s+)",
    re.IGNORECASE,
)

#: Words naming the course rather than a module, in a heading, label or opener.
_COURSE_WORDS = re.compile(r"\bcourse\b|\bCLOs?\b|\bprogram(?:me)?\b|\bclass\b", re.IGNORECASE)

#: A place standing in for the syllabus (the same words D01 reads).
_SYLLABUS_NAME = re.compile(r"\bsyllabus\b|\bcourse\s+information\b", re.IGNORECASE)

#: A label line is short. Past this, a line naming objectives is a sentence about them.
_LABEL_WORDS = 10
#: How many lines under a heading may come before the first item: one introduction, perhaps two.
_LEAD_IN = 2
#: Items read under one heading. A list this long is no longer the objectives list.
_MAX_ITEMS = 40

COURSE = "course"
MODULE = "module"

#: How an objective was found, as the review names it.
UNDER_HEADING = "under a heading"
LABEL = "labelled"
BY_OPENER = "after an opener"


# ---------------------------------------------------------------------------------------------
# The parser — a pure function over lines, so it can be tested without a course
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Line:
    """One line of a body or a document, in a form the parser reads."""

    text: str
    #: :data:`~sightline.detect.doctext.HEADING`, ``ITEM`` or ``TEXT``.
    kind: str
    #: Source line of the markup (a body) or paragraph or line number (a document).
    number: int | None = None


@dataclass(frozen=True, slots=True)
class Located:
    """One stated objective, as written, and how and under what it was found."""

    text: str
    how: str
    #: The heading or label it sat under, or the opener sentence, as written.
    under: str | None
    #: Whether the heading, label or opener named the course (``True``), a module (``False``), or
    #: neither (``None``).
    names_course: bool | None
    number: int | None


def locate(lines: Sequence[Line]) -> tuple[Located, ...]:
    """Every stated objective in ``lines``, in order, none twice."""
    found: list[Located] = []
    taken: set[int] = set()
    index = 0
    while index < len(lines):
        line = lines[index]
        if _is_label(line):
            items, end = _items_after(lines, index + 1)
            for position in items:
                taken.add(position)
                found.append(_located(lines[position], UNDER_HEADING, line.text))
            index = max(end, index + 1)
            continue
        opener = OPENER.search(line.text)
        if opener is not None and index not in taken:
            rest = _after_opener(line.text, opener.end())
            if rest is None or not rest.strip(" :"):
                items, end = _items_after(lines, index + 1)
                for position in items:
                    taken.add(position)
                    found.append(_located(lines[position], BY_OPENER, line.text))
                if items:
                    index = end
                    continue
            elif _opens_with_verb(rest):
                taken.add(index)
                found.append(
                    Located(
                        text=line.text,
                        how=BY_OPENER,
                        under=None,
                        names_course=_names(line.text),
                        number=line.number,
                    )
                )
                index += 1
                continue
        labelled = LABELLED.match(line.text)
        if labelled is not None and index not in taken and _opens_with_verb(labelled["rest"]):
            taken.add(index)
            found.append(
                Located(
                    text=line.text,
                    how=LABEL,
                    under=None,
                    names_course=_names(labelled["label"]),
                    number=line.number,
                )
            )
        index += 1
    return tuple(found)


def _is_label(line: Line) -> bool:
    """A heading naming objectives, or a short line that is only such a name."""
    text = line.text.strip()
    if not OBJECTIVES_HEADING.search(text) or LABELLED.match(text):
        return False
    if line.kind == HEADING:
        return len(text.split()) <= _LABEL_WORDS * 2
    if len(text.split()) > _LABEL_WORDS or text.endswith((".", "?", "!")):
        return False
    # The name has to lead: "Week 3 learning objectives" is a label, "Review the objectives" is not.
    head = " ".join(text.split()[:5])
    return bool(OBJECTIVES_HEADING.search(head)) and not _opens_with_verb(text)


def _items_after(lines: Sequence[Line], start: int) -> tuple[list[int], int]:
    """The objective items following a label or an opener, and where reading stopped."""
    items: list[int] = []
    lead = 0
    index = start
    while index < len(lines) and len(items) < _MAX_ITEMS:
        line = lines[index]
        if line.kind == HEADING or _is_label(line):
            break
        listed = line.kind == ITEM or _ENUMERATOR.match(line.text) or LABELLED.match(line.text)
        if not listed:
            if items:
                break
            lead += 1
            if lead > _LEAD_IN:
                break
            index += 1
            continue
        if _opens_with_verb(_body(line.text)):
            items.append(index)
        index += 1
    return items, index


def _located(line: Line, how: str, under: str) -> Located:
    labelled = LABELLED.match(line.text)
    named = _names(labelled["label"]) if labelled is not None else None
    return Located(
        text=line.text,
        how=how,
        under=under,
        names_course=named if named is not None else _names(under),
        number=line.number,
    )


def _body(text: str) -> str:
    """An item with its list marker or objective label taken off."""
    labelled = LABELLED.match(text)
    if labelled is not None:
        return labelled["rest"]
    return _ENUMERATOR.sub("", text, count=1)


def _after_opener(text: str, end: int) -> str | None:
    """What follows the opener's "will (be able to)", or ``None`` when nothing does."""
    match = _AFTER_OPENER.search(text, end) or _AFTER_OPENER.search(text)
    if match is None:
        return None
    return text[match.end() :]


def _opens_with_verb(text: str) -> bool:
    """Whether ``text`` opens with a task verb, after a subject phrase and at most one adverb."""
    rest = _SUBJECT.sub("", text.strip().lstrip("•-–—*·:;,. "), count=1)
    words = rest.split(maxsplit=1)
    if len(words) > 1 and words[0].lower().endswith("ly") and classify(words[0]) is None:
        # One adverb: "Critically evaluate". Not "apply", which ends the same way and is a verb.
        rest = words[1]
    match = classify(rest)
    return match is not None and match.offset == 0


def _names(text: str | None) -> bool | None:
    if not text:
        return None
    if _COURSE_WORDS.search(text):
        return True
    if re.search(r"\b(?:module|unit|week|lesson)\b", text, re.IGNORECASE):
        return False
    return None


# ---------------------------------------------------------------------------------------------
# Reading a body into lines
# ---------------------------------------------------------------------------------------------


def body_lines(page: Scan) -> tuple[Line, ...]:
    """The leaf blocks of a parsed body, as lines: headings, list items and the rest.

    A *leaf* block holds no block with text inside it, so a list item's nested list is read as its
    own items rather than run into its parent's text.
    """
    holds_a_block: set[int] = set()
    for element in page.elements:
        if element.tag in INLINE_TAGS or not element.text:
            continue
        holds_a_block.update(element.ancestors)
    lines: list[Line] = []
    for element in page.elements:
        if element.tag in INLINE_TAGS or not element.text:
            continue
        text = element.text if element.ordinal not in holds_a_block else element.own_text
        if not text.strip():
            continue
        if element.tag in HEADING_TAGS:
            kind = HEADING
        elif element.tag == "li" or element.descends_from("li"):
            kind = ITEM
        else:
            kind = TEXT
        lines.append(Line(text=text, kind=kind, number=element.line))
    return tuple(lines)


def document_lines(text: DocumentText) -> tuple[Line, ...]:
    return tuple(_from_text_line(line) for line in text.lines)


def _from_text_line(line: TextLine) -> Line:
    return Line(text=line.text, kind=line.kind, number=line.number)


# ---------------------------------------------------------------------------------------------
# The detector
# ---------------------------------------------------------------------------------------------


def in_the_syllabus(location: Location) -> bool:
    """Whether a located objective sits in the syllabus: the Syllabus screen's body, or a page or
    file named as the syllabus. Narrower than the course level, which a label such as *CLO 3:*
    reaches from any page (roadmap item 104)."""
    return location.artifact_kind is ArtifactKind.SYLLABUS or matches(
        _SYLLABUS_NAME, location.title
    )


@dataclass(frozen=True, slots=True)
class _Searched:
    """What D48 read, counted for the sentence naming its scope."""

    syllabus: int = 0
    pages: int = 0
    assignments: int = 0
    quizzes: int = 0
    documents: int = 0


class ObjectivesStated(Detector):
    id = "D48"
    title = "Objectives the course states in its syllabus, pages, assessments and documents"
    tier = Tier.A
    collections = ("syllabus", "pages", "assignments", "quizzes", "files")
    capability_tag = "objectives_stated"
    capability_description = (
        "Objectives stated in the syllabus, pages, assignment and quiz bodies and the text of Word "
        "and PDF files: a list under a heading naming objectives or learning outcomes, a labelled "
        "objective such as 'CLO 3:', or a sentence opening 'students will be able to', each "
        "located with its place and its level, course or module. It locates them; whether each "
        "describes a single measurable behaviour is the reviewer's reading."
    )

    def examine(self, survey: Survey) -> Iterable[Finding]:
        found = 0
        syllabus = survey.syllabus()
        pages = list(survey.pages())
        assignments = list(survey.assignments())
        quizzes = list(survey.quizzes())
        bodies: list[Artifact] = [
            *([syllabus] if syllabus is not None else []),
            *pages,
            *assignments,
            *quizzes,
        ]
        for artifact in bodies:
            if not artifact.body_html:
                continue
            lines = body_lines(survey.parse(artifact))
            found += self._record(survey, artifact, locate(lines))

        documents = 0
        for item in survey.files(*TEXT_EXTENSIONS):
            text = document_text(survey.read(item), item.extension)
            if not text.readable:
                survey.undetermined(
                    survey.location(item),
                    reason=(
                        f"{item.filename} was not searched for stated objectives: {text.reason}"
                    ),
                )
                continue
            documents += 1
            found += self._record(survey, item, locate(document_lines(text)))

        survey.counted(found)
        if found:
            return
        searched = _Searched(
            syllabus=1 if syllabus is not None and syllabus.body_html else 0,
            pages=len(pages),
            assignments=len(assignments),
            quizzes=len(quizzes),
            documents=documents,
        )
        yield survey.finding(
            code="no_stated_objectives_found",
            severity=Severity.FRICTION,
            location=survey.course_location(),
            observed=_searched_sentence(searched),
            syllabus=searched.syllabus,
            pages=searched.pages,
            assignments=searched.assignments,
            quizzes=searched.quizzes,
            documents=searched.documents,
        )

    def _record(self, survey: Survey, artifact: Artifact, located: Sequence[Located]) -> int:
        named_syllabus = artifact.kind is ArtifactKind.SYLLABUS or matches(
            _SYLLABUS_NAME,
            artifact.title,
            artifact.filename if isinstance(artifact, CourseFile) else None,
        )
        for entry in located:
            level = COURSE if named_syllabus or entry.names_course else MODULE
            within = f"under “{verbatim(entry.under, 80)}”" if entry.under else None
            line = entry.number if not isinstance(artifact, CourseFile) else None
            if isinstance(artifact, CourseFile) and entry.number is not None:
                # A Word file is read by paragraph, a PDF by text line (sightline.detect.doctext).
                unit = "paragraph" if artifact.extension == ".docx" else "line"
                within = ", ".join(part for part in (within, f"{unit} {entry.number}") if part)
            survey.located(
                survey.finding(
                    code="objective_stated",
                    severity=Severity.ADVISORY,
                    location=survey.location(artifact, within=within, line=line),
                    observed=f"a {level}-level objective, {entry.how}",
                    evidence=verbatim(entry.text),
                    level=level,
                    how=entry.how,
                )
            )
        return len(located)


def _searched_sentence(searched: _Searched) -> str:
    parts = [
        "the syllabus" if searched.syllabus else "no syllabus body",
        _count(searched.pages, "page"),
        _count(searched.assignments, "assignment"),
        _count(searched.quizzes, "quiz", "quizzes"),
        _count(searched.documents, "Word or PDF document"),
    ]
    return (
        "no stated objectives were found in "
        + ", ".join(parts[:-1])
        + f" and {parts[-1]}; searched for headings naming objectives, learning outcomes, CLOs, "
        "SLOs or competencies, the lists under them, labelled objectives, and openers such as "
        "“students will be able to”"
    )


def _count(number: int, noun: str, plural: str | None = None) -> str:
    return f"{number} {noun if number == 1 else (plural or noun + 's')}"


__all__ = [
    "BY_OPENER",
    "COURSE",
    "LABEL",
    "MODULE",
    "UNDER_HEADING",
    "Line",
    "Located",
    "ObjectivesStated",
    "body_lines",
    "document_lines",
    "in_the_syllabus",
    "locate",
]
