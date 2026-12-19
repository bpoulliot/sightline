"""The two report models as HTML, and the HTML as PDF bytes (roadmap items 14 and 99).

An export writes two PDFs: the **evidence report** (:class:`~sightline.report.model.ReportModel`,
``report.html`` and ``print.css``), for the designer, and the **course report**
(:class:`~sightline.report.course.CourseReport`, ``course.html`` and ``course.css``), for the
faculty member. Both are printed the same way, below.

HTML, then WeasyPrint: one process in one container, no headless browser (SPEC §04). US Letter,
the light palette pinned, the vendored fonts and nothing the host happens to have installed.

**Bytes, never a path.** :meth:`weasyprint.HTML.write_pdf` given a target writes a file, and a
library call is a write the structural guard in ``tests/test_paths.py`` cannot see by its name
alone — so that guard now refuses ``write_pdf`` called with a target, and this module calls it with
none and hands the bytes to :meth:`sightline.batch.gate.ExportGate.save`, the only way to
``reports/``.

**The same input gives the same bytes.** Checked against WeasyPrint 70.0, there are two clocks:

1. *The document's own dates.* WeasyPrint writes a creation or modification date only from
   ``dcterms.created`` / ``dcterms.modified`` metadata in the document, and a file identifier only
   when asked for one; it does not read ``SOURCE_DATE_EPOCH`` itself. So both dates are pinned in
   the template to the moment a person opened the review, which the caller passes in, and no
   identifier is written.
2. *The embedded font subsets.* Where ``libharfbuzz-subset`` is not installed, WeasyPrint subsets
   fonts with fontTools, which stamps each subset's ``head.modified`` with the clock — unless
   ``SOURCE_DATE_EPOCH`` is set, which fontTools honours. (HarfBuzz's subsetter, used when the
   library is present, as in the image, copies the stamp from the font file.) So the render runs
   with ``SOURCE_DATE_EPOCH`` set to the same opened-at moment, under a lock, and the variable is
   put back afterwards. Either subsetter then gives the same bytes on every run.

What the bytes still depend on is the native text stack — pango, harfbuzz, fontconfig — and
``uv.lock``; see the README on regenerating the sample report.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING

from jinja2 import Environment, PackageLoader, StrictUndefined

from ..assets import resolve_fonts_dir, resolve_tokens_css
from .course import CourseReport
from .model import ReportModel

if TYPE_CHECKING:
    from ..batch.gate import ExportGate

#: The evidence report's name inside the course's export directory (roadmap item 99: the PDF that
#: was ``report.pdf`` before the course report was split from it).
EVIDENCE_FILENAME = "evidence-report.pdf"

#: The course report's name inside the course's export directory (roadmap item 99).
COURSE_REPORT_FILENAME = "course-report.pdf"

# WeasyPrint reports every layout step at INFO, one line per page. An export's log should say what
# was exported, not how many pages the layout engine walked.
logging.getLogger("weasyprint.progress").setLevel(logging.WARNING)

#: The faces the report is set in: family, file, weight, style. Static weights only; each file sits
#: beside its licence in ``assets/fonts/``.
FONT_FACES: tuple[tuple[str, str, int, str], ...] = (
    ("Instrument Serif", "InstrumentSerif-Regular.ttf", 400, "normal"),
    ("IBM Plex Sans", "IBMPlexSans-Regular.ttf", 400, "normal"),
    ("IBM Plex Sans", "IBMPlexSans-Italic.ttf", 400, "italic"),
    ("IBM Plex Sans", "IBMPlexSans-SemiBold.ttf", 600, "normal"),
    ("IBM Plex Mono", "IBMPlexMono-Regular.ttf", 400, "normal"),
    ("IBM Plex Mono", "IBMPlexMono-SemiBold.ttf", 600, "normal"),
)

_ENV = Environment(
    loader=PackageLoader("sightline.report", "templates"),
    autoescape=True,
    undefined=StrictUndefined,
    keep_trailing_newline=True,
)


def to_html(model: ReportModel) -> str:
    """The evidence report as one HTML document. Deterministic: the same model, the same string."""
    return _ENV.get_template("report.html").render(
        model=model, created=model.created.strftime("%Y-%m-%dT%H:%M:%SZ")
    )


def course_html(model: CourseReport) -> str:
    """The course report as one HTML document. Deterministic: the same model, the same string."""
    return _ENV.get_template("course.html").render(
        model=model, created=model.created.strftime("%Y-%m-%dT%H:%M:%SZ")
    )


def font_faces(fonts: Path, faces: Sequence[tuple[str, str, int, str]] = FONT_FACES) -> str:
    """``@font-face`` rules for the vendored fonts under ``fonts``. Raises if one is absent."""
    rules = []
    for family, filename, weight, style in faces:
        if not (fonts / filename).is_file():
            raise FileNotFoundError(f"the report font {filename} is not in {fonts}")
        rules.append(
            f'@font-face {{ font-family: "{family}"; src: url("{filename}"); '
            f"font-weight: {weight}; font-style: {style}; }}"
        )
    return "\n".join(rules)


def to_pdf(
    model: ReportModel,
    *,
    fonts: Path | None = None,
    tokens: Path | None = None,
) -> bytes:
    """The evidence report as PDF bytes. Never a path: the export gate does the writing."""
    return _render(to_html(model), "print.css", model.created, fonts=fonts, tokens=tokens)


def to_course_pdf(
    model: CourseReport,
    *,
    fonts: Path | None = None,
    tokens: Path | None = None,
) -> bytes:
    """The course report as PDF bytes (roadmap item 99). Never a path, as above."""
    return _render(course_html(model), "course.css", model.created, fonts=fonts, tokens=tokens)


def _render(
    html: str,
    stylesheet: str,
    created: datetime,
    *,
    fonts: Path | None,
    tokens: Path | None,
) -> bytes:
    from weasyprint import CSS, HTML
    from weasyprint.text.fonts import FontConfiguration

    fonts_dir = fonts or resolve_fonts_dir()
    tokens_css = tokens or resolve_tokens_css()
    config = FontConfiguration()
    stylesheets = [
        CSS(
            string=font_faces(fonts_dir),
            base_url=fonts_dir.as_uri() + "/",
            font_config=config,
        ),
        CSS(string=tokens_css.read_text(encoding="utf-8"), font_config=config),
        CSS(
            string=resources.files("sightline.report").joinpath(stylesheet).read_text("utf-8"),
            font_config=config,
        ),
    ]
    document = HTML(string=html)
    with source_date(int(created.timestamp())):
        return document.write_pdf(stylesheets=stylesheets, font_config=config, pdf_tags=True)


#: Held while ``SOURCE_DATE_EPOCH`` is pinned, so two renders cannot interleave their settings.
_SOURCE_DATE = threading.Lock()


@contextmanager
def source_date(epoch: int) -> Iterator[None]:
    """Run with ``SOURCE_DATE_EPOCH`` set to ``epoch``, then restore whatever was there."""
    with _SOURCE_DATE:
        before = os.environ.get("SOURCE_DATE_EPOCH")
        os.environ["SOURCE_DATE_EPOCH"] = str(epoch)
        try:
            yield
        finally:
            if before is None:
                del os.environ["SOURCE_DATE_EPOCH"]
            else:
                os.environ["SOURCE_DATE_EPOCH"] = before


#: The Python packages whose versions decide the bytes, beside the native libraries below.
_PACKAGES: tuple[str, ...] = (
    "weasyprint",
    "pydyf",
    "fonttools",
    "tinycss2",
    "tinyhtml5",
    "cssselect2",
    "pyphen",
)


def render_environment() -> dict[str, str]:
    """The versions a rendered PDF's bytes depend on, by name.

    The committed sample report records this beside itself, so a byte comparison that fails can
    say which library moved rather than leaving a reader to diff two PDFs. Native versions are read
    from the loaded libraries themselves, not from a package manager, because the loaded library
    is what rendered the page.
    """
    import ctypes
    import ctypes.util
    from importlib import metadata

    from weasyprint.text.ffi import pango

    found = {name: metadata.version(name) for name in _PACKAGES}
    pango_version = pango.pango_version()
    found["pango"] = f"{pango_version // 10000}.{pango_version // 100 % 100}.{pango_version % 100}"

    def library(name: str) -> ctypes.CDLL | None:
        path = ctypes.util.find_library(name)
        return ctypes.CDLL(path) if path else None

    harfbuzz = library("harfbuzz")
    if harfbuzz is not None:
        harfbuzz.hb_version_string.restype = ctypes.c_char_p
        found["harfbuzz"] = harfbuzz.hb_version_string().decode()
    found["harfbuzz-subset"] = "yes" if library("harfbuzz-subset") else "no"
    fontconfig = library("fontconfig")
    if fontconfig is not None:
        version = fontconfig.FcGetVersion()
        found["fontconfig"] = f"{version // 10000}.{version // 100 % 100}.{version % 100}"
    freetype = library("freetype")
    if freetype is not None:
        handle = ctypes.c_void_p()
        if freetype.FT_Init_FreeType(ctypes.byref(handle)) == 0:
            parts = [ctypes.c_int(), ctypes.c_int(), ctypes.c_int()]
            freetype.FT_Library_Version(handle, *(ctypes.byref(part) for part in parts))
            found["freetype"] = ".".join(str(part.value) for part in parts)
            freetype.FT_Done_FreeType(handle)
    return dict(sorted(found.items()))


def export_report(
    gate: ExportGate, course_id: str, data: bytes, filename: str = EVIDENCE_FILENAME
) -> Path:
    """Write one PDF for one course through the export gate (SPEC §09).

    ``filename`` is :data:`EVIDENCE_FILENAME` or :data:`COURSE_REPORT_FILENAME`. Refused, by the
    gate, for a course whose review nobody has opened.
    """
    if filename not in (EVIDENCE_FILENAME, COURSE_REPORT_FILENAME):
        raise ValueError(f"an export writes no PDF named {filename!r}")
    return gate.save(course_id, filename, data)


__all__ = [
    "COURSE_REPORT_FILENAME",
    "EVIDENCE_FILENAME",
    "FONT_FACES",
    "course_html",
    "export_report",
    "font_faces",
    "render_environment",
    "to_course_pdf",
    "to_html",
    "to_pdf",
]
