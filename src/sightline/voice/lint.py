"""The register lint: the check that Sightline's sentences say what their tier allows and no more.

**This is item 15's real deliverable.** The phrase bank can be edited by anyone, and the renderer
can be extended by any later item; neither is safe unless something reads every sentence and
refuses the ones that drift. The word lists are data, in ``register.yaml`` beside this module, so
the voice can be tightened without touching this file or the test that runs it.

The rules, per SPEC §08 and §11:

``hedge``
    A computed count is not hedged. Tier A states a count and Tier D states a limit; "appears" or
    "may" in either is inaccuracy, not politeness.
``verdict``
    A Tier C sentence poses a question. "Insufficient" or "should be" in one has answered it.
``handoff``
    A Tier C *sentence* must hand the call to the reviewer in so many words.
``grading``
    No grading vocabulary anywhere, in any tier.
``aggregate``
    No whole-course judgement anywhere, however phrased — including a count of rows over a total,
    which is a compliance percentage with the division left undone.
``self_assessment``
    Sightline never states how right it is (SPEC §01): no accuracy, confidence or reliability
    vocabulary, and no percentage in a sentence that names Sightline or its output. The second half
    reads the figure in the *whole* sentence, spans included, because a figure is always inserted as
    a span — it is what keeps a human-agreement figure (roadmap item 24) from ever being worded as
    a claim about Sightline.
``clean_wording``
    The shapes that describe a row nothing computed may never be worded like a clean result. This
    is where silent under-detection would re-enter the product at the last step before a person
    reads it (roadmap item 04).
``required``
    Wording a shape must carry in every variant.
``praise``
    The entries named in it carry no praise word. They are the words of the PDF's *what the
    course already does* section (roadmap item 92), which lists what a reviewer rated and quotes
    the course; Sightline adds no adjective of its own about what it lists. Scoped to entries
    rather than registers, as ``clean_wording`` is, because the closing narrative's own heading
    is older and SPEC §08 names it.
``colour``
    The course colour's words (roadmap item 96) are read **everywhere except** the entries named
    in it, which are the colour block's own. A colour word anywhere else in the bank would be a
    second, unexplained course-level figure.
``course_report``
    The course report's vocabulary (roadmap item 99): read in the entries named in it, which are
    every entry the faculty member's course report prints. No tier, coverage, near-boundary or
    effort-hours word, no quote and no method: the course report says what the reviewer decided,
    and the evidence report says how the pass read the course.
``summary``
    Read only in a summary the model drafted of one criterion's evidence (roadmap item 97), by
    :meth:`Register.lint_summary`, beside register B's lists and the colour words. Its words
    describe a criterion rather than its evidence: a verdict, praise, a recommendation. A summary
    says what was located and where, and the reviewer decides the rest.
``suggestion``
    Read only in a revision suggestion the model drafted when a reviewer saved a rating (roadmap
    item 98), by :meth:`Register.lint_suggestion`, beside the ``aggregate`` and
    ``self_assessment`` lists. A suggestion recommends, so the summary list and register B's
    grading list do not apply, and it may name a colour ("the red text in Module 2"), so the
    colour words do not either; it may not judge the criterion, the course or the person who built
    it, or praise.

**What is read, and what is not.** Only the words Sightline wrote. Course text quoted verbatim, an
artifact's title, a value a detector measured and the instrument's own labels are *spans* the
renderer records by position as it inserts them, and exactly those positions are masked. Nothing is
masked by pattern: a curly-quoted phrase typed into the bank is Sightline's own wording and is
linted like the rest, and a masked span never hides the same word written elsewhere in the sentence.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

#: The shipped word lists, beside this module.
REGISTER_FILENAME = "register.yaml"

#: The registers a sentence can carry: the four tiers' own.
REGISTERS: tuple[str, ...] = ("A", "B", "C", "D")

#: What a masked span is replaced with. A word-break on both sides, so masking never fuses two words
#: into a token that is on a list.
MASK = " … "

#: The shape a model-drafted summary is linted as (roadmap item 97). No bank entry has this name,
#: so every shape-scoped list reads it as an entry outside its own: the colour words apply.
SUMMARY_SHAPE = "summary"


#: A placeholder in a bank variant. Replaced with :data:`MASK` when a variant is linted raw.
_PLACEHOLDER = re.compile(r"\{[a-z_]+\}")


class RegisterConfigError(ValueError):
    """``register.yaml`` is malformed. Raised at load time."""


@dataclass(frozen=True, kw_only=True, slots=True)
class Violation:
    """One sentence breaking one rule. Says which rule, which word, and where."""

    rule: str
    token: str
    where: str
    text: str

    def line(self) -> str:
        return f"{self.where}: {self.rule} rule — {self.token!r} in {self.text!r}"


@dataclass(frozen=True, kw_only=True, slots=True)
class _Rule:
    applies_to: frozenset[str]
    patterns: tuple[tuple[str, re.Pattern[str]], ...]


@dataclass(frozen=True, kw_only=True, slots=True)
class Register:
    """The loaded word lists. Built once from ``register.yaml``; a test may build its own."""

    hedge: _Rule
    verdict: _Rule
    handoff: _Rule
    grading: _Rule
    aggregate: _Rule
    self_assessment: _Rule
    #: What names Sightline or its output, read in Sightline's own words.
    self_named: tuple[tuple[str, re.Pattern[str]], ...]
    #: A figure, read in the whole sentence including its spans.
    self_figure: re.Pattern[str]
    clean_forbidden_in: frozenset[str]
    clean: tuple[tuple[str, re.Pattern[str]], ...]
    #: The entries the praise list is read in (``formats.<name>``, ``labels.<name>``), and the list.
    praise_forbidden_in: frozenset[str] = frozenset()
    praise: tuple[tuple[str, re.Pattern[str]], ...] = ()
    #: The only entries a colour word may stand in (roadmap item 96), and the colour words.
    colour_allowed_in: frozenset[str] = frozenset()
    colour: tuple[tuple[str, re.Pattern[str]], ...] = ()
    #: The entries the course report prints (roadmap item 99), and the words none may carry.
    course_report_forbidden_in: frozenset[str] = frozenset()
    course_report: tuple[tuple[str, re.Pattern[str]], ...] = ()
    #: The words a model-drafted summary may not carry (roadmap item 97).
    summary: tuple[tuple[str, re.Pattern[str]], ...] = ()
    #: The words a model-drafted revision suggestion may not carry (roadmap item 98).
    suggestion: tuple[tuple[str, re.Pattern[str]], ...] = ()
    required: Mapping[str, tuple[tuple[str, re.Pattern[str]], ...]] = field(default_factory=dict)

    def lint(
        self,
        text: str,
        register: str,
        *,
        where: str,
        shape: str | None = None,
        sentence: bool = True,
        spans: Sequence[tuple[int, int]] = (),
    ) -> list[Violation]:
        """Every rule ``text`` breaks, read in ``register``.

        ``spans`` are ``(start, end)`` positions of verbatim text — quotes, titles, measured values,
        instrument labels — and are masked before any rule is applied. ``sentence`` is False for a
        fixed fragment (a list separator, a place format), which is exempt only from ``handoff``:
        a fragment is not where a call is handed over. ``shape`` is the bank shape the text came
        from, for the rules that are scoped to shapes rather than to registers.
        """
        if register not in REGISTERS:
            raise ValueError(f"unknown register {register!r}; expected one of {REGISTERS}")
        read = mask(text, spans)
        found: list[Violation] = []

        def hits(rule_name: str, patterns: Iterable[tuple[str, re.Pattern[str]]]) -> None:
            for token, pattern in patterns:
                if pattern.search(read):
                    found.append(Violation(rule=rule_name, token=token, where=where, text=text))

        for name in ("hedge", "verdict", "grading", "aggregate", "self_assessment"):
            rule: _Rule = getattr(self, name)
            if register in rule.applies_to:
                hits(name, rule.patterns)
        if register in self.self_assessment.applies_to and self.self_figure.search(text):
            for token, pattern in self.self_named:
                if pattern.search(read):
                    found.append(
                        Violation(
                            rule="self_assessment",
                            token=f"a figure beside {token}",
                            where=where,
                            text=text,
                        )
                    )
        handed_over = any(pattern.search(read) for _, pattern in self.handoff.patterns)
        if sentence and register in self.handoff.applies_to and not handed_over:
            found.append(
                Violation(
                    rule="handoff", token="(none of the handoff phrases)", where=where, text=text
                )
            )
        if shape is not None and shape in self.clean_forbidden_in:
            hits("clean_wording", self.clean)
        if shape is not None and shape in self.praise_forbidden_in:
            hits("praise", self.praise)
        if shape is not None and shape not in self.colour_allowed_in:
            hits("colour", self.colour)
        if shape is not None and shape in self.course_report_forbidden_in:
            hits("course_report", self.course_report)
        if shape is not None and shape in self.required:
            wanted = self.required[shape]
            if not any(pattern.search(read) for _, pattern in wanted):
                found.append(
                    Violation(
                        rule="required",
                        token=" | ".join(token for token, _ in wanted),
                        where=where,
                        text=text,
                    )
                )
        return found

    def lint_summary(
        self, text: str, *, spans: Sequence[tuple[int, int]] = (), where: str = "summary"
    ) -> list[Violation]:
        """Every rule a model-drafted summary sentence breaks (roadmap item 97).

        Read in register B, the register of located evidence, with the colour words, and against
        the ``summary`` list. ``spans`` are the course words in the sentence (verbatim quotes and
        titles), masked as everywhere else.
        """
        found = self.lint(text, "B", where=where, shape=SUMMARY_SHAPE, sentence=True, spans=spans)
        read = mask(text, spans)
        for token, pattern in self.summary:
            if pattern.search(read):
                found.append(Violation(rule="summary", token=token, where=where, text=text))
        return found

    def lint_suggestion(
        self, text: str, *, spans: Sequence[tuple[int, int]] = (), where: str = "suggestion"
    ) -> list[Violation]:
        """Every rule a model-drafted revision suggestion breaks (roadmap item 98).

        The ``aggregate`` and ``self_assessment`` lists (no judgement of the whole course, no claim
        about how right Sightline is) and the ``suggestion`` list. ``spans`` are
        the course words in it (titles, quoted passages), masked as everywhere else.
        """
        read = mask(text, spans)
        found: list[Violation] = []
        lists = (
            ("aggregate", self.aggregate.patterns),
            ("self_assessment", self.self_assessment.patterns),
            ("suggestion", self.suggestion),
        )
        for rule, patterns in lists:
            for token, pattern in patterns:
                if pattern.search(read):
                    found.append(Violation(rule=rule, token=token, where=where, text=text))
        return found

    def lint_template(
        self, template: str, register: str, *, where: str, shape: str | None, sentence: bool
    ) -> list[Violation]:
        """Lint a bank variant as written: every ``{placeholder}`` is masked, the words are not."""
        spans = [match.span() for match in _PLACEHOLDER.finditer(template)]
        return self.lint(
            template, register, where=where, shape=shape, sentence=sentence, spans=spans
        )


def mask(text: str, spans: Sequence[tuple[int, int]]) -> str:
    """``text`` with exactly the given positions replaced by :data:`MASK`."""
    if not spans:
        return text
    out: list[str] = []
    cursor = 0
    for start, end in sorted(spans):
        if start < cursor or end < start or end > len(text):
            raise ValueError(
                f"span {(start, end)} is out of order or outside a {len(text)}-char text"
            )
        out.append(text[cursor:start])
        out.append(MASK)
        cursor = end
    out.append(text[cursor:])
    return "".join(out)


def _word_pattern(token: str) -> re.Pattern[str]:
    words = token.split()
    if not words:
        raise RegisterConfigError("an empty token")
    body = r"\s+".join(re.escape(word) for word in words)
    return re.compile(rf"(?<![\w]){body}(?![\w])", re.IGNORECASE)


def _tokens(entry: Mapping[str, Any], name: str) -> tuple[tuple[str, re.Pattern[str]], ...]:
    tokens = entry.get("tokens")
    if not isinstance(tokens, list) or not tokens or not all(isinstance(t, str) for t in tokens):
        raise RegisterConfigError(f"{name}.tokens must be a non-empty list of strings")
    return tuple((token, _word_pattern(token)) for token in tokens)


def _applies_to(entry: Mapping[str, Any], name: str) -> frozenset[str]:
    applies = entry.get("applies_to")
    if not isinstance(applies, list) or not applies or not set(applies) <= set(REGISTERS):
        raise RegisterConfigError(
            f"{name}.applies_to must be a non-empty list drawn from {REGISTERS}"
        )
    return frozenset(applies)


def parse_register(payload: Any, *, origin: str = REGISTER_FILENAME) -> Register:
    """Build a :class:`Register` from the parsed YAML, refusing anything malformed by name."""
    if not isinstance(payload, Mapping):
        raise RegisterConfigError(f"{origin}: the top level must be a mapping")
    try:
        rules: dict[str, _Rule] = {}
        for name in ("hedge", "verdict", "handoff", "grading"):
            entry = payload[name]
            rules[name] = _Rule(applies_to=_applies_to(entry, name), patterns=_tokens(entry, name))
        aggregate = payload["aggregate"]
        patterns = aggregate.get("patterns")
        if not isinstance(patterns, list) or not patterns:
            raise RegisterConfigError("aggregate.patterns must be a non-empty list")
        rules["aggregate"] = _Rule(
            applies_to=_applies_to(aggregate, "aggregate"),
            patterns=tuple((p, re.compile(p, re.IGNORECASE)) for p in patterns),
        )
        own = payload["self_assessment"]
        rules["self_assessment"] = _Rule(
            applies_to=_applies_to(own, "self_assessment"),
            patterns=_tokens(own, "self_assessment"),
        )
        named = own.get("named")
        figure = own.get("figure")
        if not isinstance(named, list) or not named or not all(isinstance(n, str) for n in named):
            raise RegisterConfigError("self_assessment.named must be a non-empty list of patterns")
        if not isinstance(figure, str) or not figure:
            raise RegisterConfigError("self_assessment.figure must be a pattern")
        self_named = tuple((n, re.compile(n, re.IGNORECASE)) for n in named)
        self_figure = re.compile(figure)
        clean = payload["clean_wording"]
        forbidden_in = clean.get("forbidden_in")
        if not isinstance(forbidden_in, list) or not forbidden_in:
            raise RegisterConfigError("clean_wording.forbidden_in must be a non-empty list")
        praise = payload["praise"]
        praise_in = praise.get("forbidden_in")
        if not isinstance(praise_in, list) or not praise_in:
            raise RegisterConfigError("praise.forbidden_in must be a non-empty list")
        colour = payload["colour"]
        colour_in = colour.get("allowed_in")
        if not isinstance(colour_in, list) or not colour_in:
            raise RegisterConfigError("colour.allowed_in must be a non-empty list")
        course_report = payload.get("course_report")
        course_report_in: list[str] = []
        if course_report is not None:
            course_report_in = course_report.get("forbidden_in")
            if not isinstance(course_report_in, list) or not course_report_in:
                raise RegisterConfigError("course_report.forbidden_in must be a non-empty list")
        summary = payload["summary"]
        suggestion = payload.get("suggestion")
        required_raw = payload.get("required") or {}
        if not isinstance(required_raw, Mapping):
            raise RegisterConfigError("required must map a shape to a list of phrases")
        required = {
            shape: tuple((token, _word_pattern(token)) for token in tokens)
            for shape, tokens in required_raw.items()
        }
    except KeyError as exc:
        raise RegisterConfigError(f"{origin}: missing section {exc.args[0]!r}") from exc
    except RegisterConfigError as exc:
        raise RegisterConfigError(f"{origin}: {exc}") from exc
    except re.error as exc:
        raise RegisterConfigError(f"{origin}: a pattern does not compile: {exc}") from exc
    return Register(
        hedge=rules["hedge"],
        verdict=rules["verdict"],
        handoff=rules["handoff"],
        grading=rules["grading"],
        aggregate=rules["aggregate"],
        self_assessment=rules["self_assessment"],
        self_named=self_named,
        self_figure=self_figure,
        clean_forbidden_in=frozenset(forbidden_in),
        clean=_tokens(clean, "clean_wording"),
        praise_forbidden_in=frozenset(praise_in),
        praise=_tokens(praise, "praise"),
        colour_allowed_in=frozenset(colour_in),
        colour=_tokens(colour, "colour"),
        course_report_forbidden_in=frozenset(course_report_in),
        course_report=(
            _tokens(course_report, "course_report") if course_report is not None else ()
        ),
        summary=_tokens(summary, "summary"),
        suggestion=_tokens(suggestion, "suggestion") if suggestion is not None else (),
        required=required,
    )


def load_register(path: Path | str | None = None) -> Register:
    """The word lists from ``path``, or the shipped ``register.yaml``."""
    if path is None:
        return default_register()
    source = Path(path)
    return parse_register(yaml.safe_load(source.read_text(encoding="utf-8")), origin=str(source))


@cache
def default_register() -> Register:
    """The shipped word lists. Read once."""
    shipped = resources.files(__package__).joinpath(REGISTER_FILENAME)
    return parse_register(yaml.safe_load(shipped.read_text(encoding="utf-8")))


__all__ = [
    "MASK",
    "REGISTERS",
    "SUMMARY_SHAPE",
    "Register",
    "RegisterConfigError",
    "Violation",
    "default_register",
    "load_register",
    "mask",
    "parse_register",
]
