"""D33: the kinds of learning material each module carries (roadmap item 63).

**What it computes.** For every module, the kinds of learning material its items are, each kind with
the items that carry it: course pages (text); files by kind (document, slides, spreadsheet, PDF,
audio, video, and any other file by its extension); audio and video embedded in a body by a
recognised player; external links; and interactive items (assignments, quizzes, discussions,
external tools, and H5P embeds). A module whose items are all of one kind is a finding, located at
the module, and the finding names every item and the one kind they share. A module of more than one
kind is not reported, which is what the capability says and all it says: *more than one kind*.
There is no threshold beyond it, and no ranking of one kind above another.

**It reads what the normalizer already carries.** The module item's own type, the file record a
file item points at (its extension, then its content type, then the item's own title when the course
holds no file record), and the embeds acquisition found in the body of the artifact an item points
at. Nothing is acquired here, and a link written inside a page's prose is not counted as a kind of
its own: the page is a page.

**The embed list is a heuristic and the finding says so.** An embed is recognised as audio, video,
a document or an interactive item by its element (``<video>``, ``<audio>``) or by the provider
acquisition named for its source (:data:`sightline.acquire.embeds.PROVIDERS`). An embed nobody
recognised is counted as an *external link*, never as "no video": the finding states how many
embeds were counted that way, so a reviewer who opens the page and finds a lecture recording sees
at once where the count came from. An embed sits inside a page or an activity, so it only ever
adds a kind to its module; where an unrecognised one is the *only* thing making a module read as
mixed, the module is recorded as undetermined, saying so, rather than passed or reported.

**Nothing examined is never clean** (SPEC §11). A course with no modules examines nothing, and the
framework reports it as such. A module with no items — or with sub-headings only, which are labels
rather than material — is recorded as *could not be examined* for that module, which keeps the
result from reading clean while still reporting every other module.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from urllib.parse import urlsplit

from ..model import CourseFile, Embed, Module, ModuleItem
from .base import Detector, Finding, Severity, Survey, Tier
from .structure import module_items

# ---------------------------------------------------------------------------------------------
# The kinds, in the order a finding names them
# ---------------------------------------------------------------------------------------------

PAGE = "course page"
DOCUMENT = "document"
SLIDES = "slides"
SPREADSHEET = "spreadsheet"
PDF = "PDF"
AUDIO = "audio"
VIDEO = "video"
OTHER_FILE = "other file"
EXTERNAL_LINK = "external link"
INTERACTIVE = "interactive item"
OTHER_ITEM = "other item"

#: Every kind this detector can report, in reporting order.
KINDS: tuple[str, ...] = (
    PAGE,
    DOCUMENT,
    SLIDES,
    SPREADSHEET,
    PDF,
    AUDIO,
    VIDEO,
    OTHER_FILE,
    EXTERNAL_LINK,
    INTERACTIVE,
    OTHER_ITEM,
)

#: File extension -> kind. Anything not here is an :data:`OTHER_FILE`, named by its extension.
FILE_KINDS: Mapping[str, str] = {
    **dict.fromkeys((".doc", ".docx", ".odt", ".rtf", ".txt", ".pages"), DOCUMENT),
    **dict.fromkeys((".ppt", ".pptx", ".pps", ".ppsx", ".odp", ".key"), SLIDES),
    **dict.fromkeys((".xls", ".xlsx", ".ods", ".csv", ".numbers"), SPREADSHEET),
    ".pdf": PDF,
    **dict.fromkeys(
        (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".flac", ".wma", ".opus"), AUDIO
    ),
    **dict.fromkeys(
        (".mp4", ".m4v", ".mov", ".webm", ".avi", ".wmv", ".mkv", ".mpg", ".mpeg", ".ogv"), VIDEO
    ),
}

#: Canvas module-item type -> kind. ``File`` is read from the file itself; ``SubHeader`` is a label.
ITEM_KINDS: Mapping[str, str] = {
    "Page": PAGE,
    "ExternalUrl": EXTERNAL_LINK,
    "Assignment": INTERACTIVE,
    "Quiz": INTERACTIVE,
    "Discussion": INTERACTIVE,
    "ExternalTool": INTERACTIVE,
}

#: Provider name (as acquisition records it) -> kind, for an embed in a body.
EMBED_PROVIDER_KINDS: Mapping[str, str] = {
    "youtube": VIDEO,
    "vimeo": VIDEO,
    "kaltura": VIDEO,
    "panopto": VIDEO,
    "echo360": VIDEO,
    "canvas-studio": VIDEO,
    "soundcloud": AUDIO,
    "spotify": AUDIO,
    "h5p": INTERACTIVE,
}

#: A Google Docs embed's kind, by the first path segment of its source.
_GOOGLE_DOCS_KINDS: Mapping[str, str] = {
    "document": DOCUMENT,
    "presentation": SLIDES,
    "spreadsheets": SPREADSHEET,
    "forms": INTERACTIVE,
}


def file_kind(file: CourseFile | None, title: str) -> tuple[str, str]:
    """The kind of a file item, and the extension it was read from (``""`` when none).

    The file record's extension first, then its content type, then the module item's own title —
    which is what Canvas shows a learner and is usually the filename, so a file item whose record
    the course does not hold is still classified by what it says it is.
    """
    extension = file.extension if file is not None else ""
    if not extension:
        _, dot, suffix = title.rpartition(".")
        extension = f".{suffix.lower()}" if dot and suffix and " " not in suffix else ""
    kind = FILE_KINDS.get(extension)
    if kind is None and file is not None and file.content_type:
        content_type = file.content_type.lower()
        if content_type == "application/pdf":
            kind = PDF
        elif content_type.startswith("audio/"):
            kind = AUDIO
        elif content_type.startswith("video/"):
            kind = VIDEO
    return kind or OTHER_FILE, extension


def embed_kind(embed: Embed) -> str | None:
    """The kind an embed is recognised as, or ``None`` when nothing recognised it."""
    if embed.tag == "video":
        return VIDEO
    if embed.tag == "audio":
        return AUDIO
    if embed.provider == "google-docs" and embed.src:
        segments = [segment for segment in urlsplit(embed.src).path.split("/") if segment]
        return _GOOGLE_DOCS_KINDS.get(segments[0]) if segments else None
    return EMBED_PROVIDER_KINDS.get(embed.provider or "")


def _item_label(item: ModuleItem) -> str:
    return repr(item.title)


class MaterialTypeVariety(Detector):
    id = "D33"
    title = "Modules whose items are all one kind of learning material"
    tier = Tier.A
    collections = ("modules",)
    capability_tag = "material_type_variety"
    capability_description = (
        "The kinds of learning material each module carries — course pages, documents, slides, "
        "spreadsheets, PDFs, audio, video, external links and interactive items — with the items "
        "that carry each, and which modules carry only one kind."
    )

    def examine(self, survey: Survey) -> Iterable[Finding]:
        modules = list(survey.modules())
        if not modules:
            return

        # Read only when a module could need them, so that a course with no modules still
        # examines nothing and is reported as such rather than clean.
        files: dict[str, CourseFile] | None = None
        if any(item.item_type == "File" for module in modules for item in module.items):
            files = {file.id: file for file in survey.files()}
        embeds_by_container: dict[str, list[Embed]] = {}
        for embed in survey.embeds():
            embeds_by_container.setdefault(embed.container_id, []).append(embed)

        for module in modules:
            yield from self._module(survey, module, files or {}, embeds_by_container)

    def _module(
        self,
        survey: Survey,
        module: Module,
        files: Mapping[str, CourseFile],
        embeds_by_container: Mapping[str, list[Embed]],
    ) -> Iterable[Finding]:
        items = module_items(module)
        if not items:
            headings = len(module.items)
            survey.undetermined(
                survey.location(module),
                reason=(
                    "the module holds no items"
                    + (f" ({headings} sub-heading(s) only, which are labels)" if headings else "")
                    + ", so there was no material in it to examine for kinds"
                ),
                remedy="Open the module and check whether its content lives somewhere else.",
            )
            return
        survey.counted(len(items))

        kinds: dict[str, list[str]] = {}
        unrecognised = 0
        for item in items:
            for kind in self._item_kinds(item, files):
                kinds.setdefault(kind, []).append(item.title)
            for embed in embeds_by_container.get(item.target_id or "", ()):
                kind = embed_kind(embed)
                if kind is None:
                    unrecognised += 1
                    kind = EXTERNAL_LINK
                    kinds.setdefault(kind, []).append(
                        f"{item.title} ({embed.tag} embed, no recognised player)"
                    )
                    continue
                kinds.setdefault(kind, []).append(f"{item.title} ({embed.tag} embed)")

        if len(kinds) != 1:
            known = {
                kind
                for kind, titles in kinds.items()
                if not all(title.endswith("no recognised player)") for title in titles)
            }
            if len(known) == 1:
                # Only the unrecognised embeds make this module read as mixed. Said, not decided.
                (only,) = known
                survey.undetermined(
                    survey.location(module),
                    reason=(
                        f"the module's {len(items)} item(s) are all of one kind ({only}) apart "
                        f"from {unrecognised} embed(s) inside them that match no recognised "
                        "player; they were counted as external links, so whether the module "
                        "offers more than one kind turns on what those embeds are"
                    ),
                    remedy="Open the embeds and see what each one plays or shows.",
                )
            return

        (only,) = kinds
        observed = f"{len(items)} item(s), all of one kind ({only}): " + ", ".join(
            _item_label(item) for item in items
        )
        if unrecognised:
            observed += (
                f"; {unrecognised} embed(s) in them matched no recognised player and were counted "
                "as external links, not as audio or video"
            )
        yield survey.finding(
            code="module_offers_one_kind_of_material",
            severity=Severity.ADVISORY,
            location=survey.location(module),
            observed=observed,
            items=len(items),
            kinds={kind: sorted(set(titles)) for kind, titles in kinds.items()},
            unrecognised_embeds=unrecognised,
        )

    @staticmethod
    def _item_kinds(item: ModuleItem, files: Mapping[str, CourseFile]) -> tuple[str, ...]:
        """The item's kind. An unlisted file or item type is named, so two of them differ."""
        if item.item_type == "File":
            kind, extension = file_kind(files.get(item.target_id or ""), item.title)
            if kind == OTHER_FILE:
                return (f"{OTHER_FILE} ({extension or 'no extension'})",)
            return (kind,)
        kind = ITEM_KINDS.get(item.item_type or "")
        if kind is None:
            return (f"{OTHER_ITEM} ({item.item_type or 'no type'})",)
        return (kind,)


__all__ = [
    "EMBED_PROVIDER_KINDS",
    "FILE_KINDS",
    "ITEM_KINDS",
    "KINDS",
    "MaterialTypeVariety",
    "embed_kind",
    "file_kind",
]
