"""The words in a Word or PDF file, as lines a parser can read (roadmap item 94).

:mod:`sightline.detect.documents` reads a document's *structure*: a tag tree, heading styles, slide
titles. This module reads its *text*, for the one detector and the one row pass that need it: D48
looks for stated objectives in a syllabus that is a Word file, and the objectives rows' row pass
reads the same lines as passages. The same two constraints hold here as there, and for the same
reasons: the standard library and :mod:`defusedxml` only (a course file is untrusted bytes, and the
PDF library within reach is AGPL), and **what cannot be read is said**, never returned as an empty
document.

**Word** is read paragraph by paragraph from ``word/document.xml``, in document order, tables
included. A paragraph in a built-in heading style is a heading; one carrying list numbering, or a
list style, is a list item. That is the structure Word itself records, so nothing is guessed.

**PDF is read from its content streams, and only as far as they can be read without a renderer.**
Text shown by ``Tj``, ``TJ``, ``'`` and ``"`` is collected, and a new line starts where the text
position moves to a new line. A string is decoded through its font's ``ToUnicode`` map where the
font has one, and as Windows-1252 where a simple font has none. A font that encodes glyph numbers
and carries no map cannot be decoded at all: the codes are counted as not decoded, and a file
with no decodable text is reported unreadable with that reason. Text drawn inside form objects,
and a PDF of scanned pages, are not read. The second is D30's ``pdf_without_a_text_layer``; where
D30 sees no such thing and no text was read, D30 asks the reviewer (roadmap item 106). A PDF
carries no headings or lists in its content streams, so every PDF line is plain text, and the
parser that reads them finds a heading by its words.
"""

from __future__ import annotations

import re
import zlib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any

from .documents import (
    MAX_INFLATED_BYTES,
    OfficeReport,
    _local,
    _open_office,
    _parse_xml,
)

#: The file extensions this module reads text from.
TEXT_EXTENSIONS = (".docx", ".pdf")

HEADING = "heading"
ITEM = "item"
TEXT = "text"


@dataclass(frozen=True, slots=True)
class TextLine:
    """One line of a document: a Word paragraph, or a PDF text line."""

    text: str
    #: :data:`HEADING`, :data:`ITEM` (a list paragraph) or :data:`TEXT`.
    kind: str
    #: 1-based paragraph number (Word) or line number (PDF), counted over non-empty lines.
    number: int


@dataclass(frozen=True, slots=True)
class DocumentText:
    """The lines read out of one file, or why none could be."""

    readable: bool
    reason: str | None = None
    lines: tuple[TextLine, ...] = ()
    #: PDF: text-showing codes no font map could decode. Counted, never guessed at.
    undecoded: int = 0

    @property
    def words(self) -> int:
        return sum(len(line.text.split()) for line in self.lines)


def document_text(data: bytes | None, extension: str) -> DocumentText:
    """The lines of a ``.docx`` or ``.pdf`` file. Any other extension is refused, saying so."""
    if data is None:
        return DocumentText(readable=False, reason="the file's bytes were not acquired")
    kind = extension.lower()
    if kind == ".docx":
        return docx_text(data)
    if kind == ".pdf":
        return pdf_text(data)
    return DocumentText(readable=False, reason=f"Sightline does not read text from {kind} files")


# ---------------------------------------------------------------------------------------------
# Word
# ---------------------------------------------------------------------------------------------


def docx_text(data: bytes) -> DocumentText:
    """Every non-empty paragraph of a Word document, in order, with its kind."""
    archive = _open_office(data, marker="word/document.xml", kind="Word document")
    if isinstance(archive, OfficeReport):
        return DocumentText(readable=False, reason=archive.reason)
    body = archive.read("word/document.xml")
    if body is None:
        return DocumentText(readable=False, reason="word/document.xml could not be read")
    try:
        root = _parse_xml(body)
    except ValueError as exc:
        return DocumentText(readable=False, reason=str(exc))

    lines: list[TextLine] = []
    for kind, text in _paragraphs(root):
        text = " ".join(text.split())
        if text:
            lines.append(TextLine(text=text, kind=kind, number=len(lines) + 1))
    return DocumentText(readable=True, lines=tuple(lines))


def _paragraphs(root: Any) -> Iterator[tuple[str, str]]:
    """``(kind, text)`` for each paragraph, in document order, nested paragraphs on their own."""
    for node in root:
        if _local(node.tag) == "p":
            yield from _paragraph(node)
        else:
            yield from _paragraphs(node)


def _paragraph(node: Any) -> Iterator[tuple[str, str]]:
    parts: list[str] = []
    nested: list[Any] = []
    _paragraph_text(node, parts, nested)
    yield _paragraph_kind(node), "".join(parts)
    for inner in nested:
        yield from _paragraph(inner)


def _paragraph_text(node: Any, parts: list[str], nested: list[Any]) -> None:
    for child in node:
        name = _local(child.tag)
        if name == "p":
            # A paragraph inside a paragraph (a text box): read on its own, after this one.
            nested.append(child)
            continue
        if name == "t":
            parts.append(child.text or "")
        elif name in {"tab", "br", "cr"}:
            parts.append(" ")
        _paragraph_text(child, parts, nested)


def _paragraph_kind(paragraph: Any) -> str:
    properties = next((node for node in paragraph if _local(node.tag) == "pPr"), None)
    if properties is None:
        return TEXT
    style = ""
    numbered = False
    for node in properties:
        name = _local(node.tag)
        if name == "pStyle":
            style = next(
                (str(value) for key, value in node.attrib.items() if _local(key) == "val"), ""
            )
        elif name == "numPr":
            numbered = True
    lowered = style.lower().replace(" ", "")
    if lowered.startswith("heading") or lowered in {"title", "subtitle"}:
        return HEADING
    if numbered or lowered.startswith("list"):
        return ITEM
    return TEXT


# ---------------------------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------------------------

_PDF_HEADER = re.compile(rb"^%PDF-\d\.\d")
_ENCRYPT = re.compile(rb"/Encrypt\b")
_OBJECT = re.compile(rb"(\d+)\s+(\d+)\s+obj\b(.*?)\bendobj", re.DOTALL)
_STREAM = re.compile(rb"\bstream\r?\n(.*?)(?:\r?\n)?endstream", re.DOTALL)
_PAGE = re.compile(rb"/Type\s*/Page(?![sR\w])")
_FONT_ENTRY = re.compile(rb"/([^\s/<>\[\]()]+)\s+(\d+)\s+\d+\s+R\b")
_BFCHAR = re.compile(rb"beginbfchar(.*?)endbfchar", re.DOTALL)
_BFRANGE = re.compile(rb"beginbfrange(.*?)endbfrange", re.DOTALL)
_CODESPACE = re.compile(rb"begincodespacerange\s*<([0-9A-Fa-f]+)>", re.DOTALL)
_HEX = re.compile(rb"<([0-9A-Fa-f\s]*)>")
_RANGE_ARRAY = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[(.*?)\]", re.DOTALL)
_RANGE_SINGLE = re.compile(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>")

#: How far below the last line's baseline a text position has to move to start a new line, in
#: text-space units. Small, so a superscript stays on its line and a new line does not.
_LINE_STEP = 0.5
#: A ``TJ`` kerning adjustment past this many thousandths of an em is a gap between words.
_WORD_GAP = 200.0


@dataclass(frozen=True, slots=True)
class _Object:
    head: bytes
    stream: bytes | None


@dataclass(frozen=True, slots=True)
class _Font:
    #: Bytes per character code.
    width: int
    #: Code -> text, from the font's ``ToUnicode`` map. ``None`` when it has none.
    unicode: Mapping[int, str] | None


def pdf_text(data: bytes) -> DocumentText:
    """The text lines of a PDF, page by page. See the module docstring for what is not read."""
    if not data:
        return DocumentText(readable=False, reason="the file is empty")
    if not _PDF_HEADER.match(data[:16]):
        return DocumentText(
            readable=False, reason="the file does not begin with a PDF header, so it is not a PDF"
        )
    if _ENCRYPT.search(data):
        return DocumentText(
            readable=False,
            reason="the PDF is encrypted, so its text cannot be read without its password",
        )
    objects = _objects(data)
    pages = [number for number, entry in objects.items() if _PAGE.search(entry.head)]
    if not pages:
        return DocumentText(
            readable=False,
            reason=(
                "no page object could be read, so this PDF uses a structure Sightline does not "
                "read"
            ),
        )

    texts: list[str] = []
    undecoded = 0
    for number in sorted(pages):
        page = objects[number]
        fonts = _page_fonts(objects, page)
        content = b"\n".join(_content_streams(objects, page))
        lines, missing = _show_text(content, fonts)
        texts.extend(lines)
        undecoded += missing

    lines_out: list[TextLine] = []
    for text in texts:
        text = " ".join(text.split())
        if text:
            lines_out.append(TextLine(text=text, kind=TEXT, number=len(lines_out) + 1))
    if not lines_out:
        reason = (
            "no text could be decoded: its fonts encode glyph numbers with no map back to "
            "characters"
            if undecoded
            else "no text was found on its pages; it may be scanned images, or text drawn in a "
            "form Sightline does not read"
        )
        return DocumentText(readable=False, reason=reason, undecoded=undecoded)
    return DocumentText(readable=True, lines=tuple(lines_out), undecoded=undecoded)


def _objects(data: bytes) -> dict[int, _Object]:
    """Every indirect object, top-level and inside object streams, with streams inflated."""
    budget = [MAX_INFLATED_BYTES]
    found: dict[int, _Object] = {}
    for match in _OBJECT.finditer(data):
        number = int(match.group(1))
        body = match.group(3)
        stream_match = _STREAM.search(body)
        if stream_match is None:
            found[number] = _Object(head=body, stream=None)
            continue
        head = body[: stream_match.start()]
        found[number] = _Object(
            head=head, stream=_decode_stream(head, stream_match.group(1), budget)
        )
    for entry in list(found.values()):
        if entry.stream is not None and re.search(rb"/Type\s*/ObjStm", entry.head):
            for number, head in _object_stream(entry):
                found.setdefault(number, _Object(head=head, stream=None))
    return found


def _decode_stream(head: bytes, raw: bytes, budget: list[int]) -> bytes | None:
    if budget[0] <= 0:
        return None
    if b"/Filter" not in head:
        return raw
    if re.search(rb"/Filter\s*(?:\[\s*)?/FlateDecode\s*\]?", head) is None:
        return None
    try:
        out = zlib.decompressobj().decompress(raw, budget[0])
    except zlib.error:
        return None
    budget[0] -= len(out)
    return out


def _object_stream(entry: _Object) -> Iterator[tuple[int, bytes]]:
    count = _integer(entry.head, b"N")
    first = _integer(entry.head, b"First")
    stream = entry.stream or b""
    if count is None or first is None:
        return
    header = stream[:first].split()
    pairs = [
        (int(header[i]), int(header[i + 1])) for i in range(0, min(len(header), 2 * count) - 1, 2)
    ]
    for index, (number, offset) in enumerate(pairs):
        end = pairs[index + 1][1] if index + 1 < len(pairs) else len(stream) - first
        yield number, stream[first + offset : first + end]


def _integer(head: bytes, key: bytes) -> int | None:
    match = re.search(rb"/" + key + rb"\s+(\d+)", head)
    return int(match.group(1)) if match else None


def _value(head: bytes, key: bytes) -> bytes | None:
    """The raw value of ``/key`` in a dictionary: a reference, a dictionary, an array or a token."""
    match = re.search(rb"/" + key + rb"(?=[\s/<\[(])\s*", head)
    if match is None:
        return None
    position = match.end()
    rest = head[position:]
    reference = re.match(rb"(\d+)\s+(\d+)\s+R\b", rest)
    if reference:
        return reference.group(0)
    if rest.startswith(b"<<"):
        return _balanced(rest, b"<<", b">>")
    if rest.startswith(b"["):
        return _balanced(rest, b"[", b"]")
    token = re.match(rb"[^\s/<>\[\]]+|/[^\s/<>\[\]()]+", rest)
    return token.group(0) if token else None


def _balanced(text: bytes, opening: bytes, closing: bytes) -> bytes:
    depth = 0
    index = 0
    while index < len(text):
        if text.startswith(opening, index):
            depth += 1
            index += len(opening)
            continue
        if text.startswith(closing, index):
            depth -= 1
            index += len(closing)
            if depth == 0:
                return text[:index]
            continue
        index += 1
    return text


def _resolve(objects: Mapping[int, _Object], value: bytes | None) -> bytes | None:
    """A dictionary's text, following one indirect reference where the value is one."""
    if value is None:
        return None
    reference = re.fullmatch(rb"(\d+)\s+\d+\s+R", value.strip())
    if reference is None:
        return value
    entry = objects.get(int(reference.group(1)))
    return entry.head if entry is not None else None


def _references(value: bytes | None) -> list[int]:
    return [int(number) for number in re.findall(rb"(\d+)\s+\d+\s+R\b", value or b"")]


def _page_fonts(objects: Mapping[int, _Object], page: _Object) -> dict[str, _Font]:
    resources = _resolve(objects, _value(page.head, b"Resources"))
    seen = 0
    head = page.head
    while resources is None and seen < 32:
        parent = _references(_value(head, b"Parent"))
        if not parent or parent[0] not in objects:
            break
        head = objects[parent[0]].head
        resources = _resolve(objects, _value(head, b"Resources"))
        seen += 1
    fonts_value = _resolve(objects, _value(resources or b"", b"Font"))
    fonts: dict[str, _Font] = {}
    for name, number in _FONT_ENTRY.findall(fonts_value or b""):
        entry = objects.get(int(number))
        if entry is None:
            continue
        fonts[name.decode("latin-1")] = _font(objects, entry)
    return fonts


def _font(objects: Mapping[int, _Object], entry: _Object) -> _Font:
    composite = re.search(rb"/Subtype\s*/Type0", entry.head) is not None
    width = 2 if composite else 1
    unicode: dict[int, str] | None = None
    references = _references(_value(entry.head, b"ToUnicode"))
    cmap = objects.get(references[0]) if references else None
    if cmap is not None and cmap.stream is not None:
        width, unicode = _cmap(cmap.stream, width)
    return _Font(width=width, unicode=unicode)


def _cmap(stream: bytes, width: int) -> tuple[int, dict[int, str]]:
    space = _CODESPACE.search(stream)
    if space is not None:
        width = max(1, len(space.group(1)) // 2)
    mapping: dict[int, str] = {}
    for block in _BFCHAR.findall(stream):
        values = _HEX.findall(block)
        for source, target in zip(values[0::2], values[1::2], strict=False):
            mapping[int(_hex(source) or b"\0".hex(), 16)] = _utf16(target)
    for block in _BFRANGE.findall(stream):
        for low, high, targets in _RANGE_ARRAY.findall(block):
            start, end = int(_hex(low), 16), int(_hex(high), 16)
            for offset, target in enumerate(_HEX.findall(targets)):
                if start + offset <= end:
                    mapping[start + offset] = _utf16(target)
        for low, high, target in _RANGE_SINGLE.findall(block):
            start, end = int(_hex(low), 16), int(_hex(high), 16)
            base = _hex(target)
            if not base or end - start > 0xFFFF:
                continue
            first = int(base, 16)
            size = len(base) // 2
            for offset in range(end - start + 1):
                mapping.setdefault(start + offset, _utf16_int(first + offset, size))
    return width, mapping


def _hex(value: bytes) -> str:
    return re.sub(rb"\s", b"", value).decode("ascii")


def _utf16(value: bytes) -> str:
    digits = _hex(value)
    if len(digits) % 2:
        digits += "0"
    try:
        return bytes.fromhex(digits).decode("utf-16-be", errors="replace")
    except ValueError:
        return ""


def _utf16_int(value: int, size: int) -> str:
    try:
        return value.to_bytes(max(size, 2), "big").decode("utf-16-be", errors="replace")
    except OverflowError:
        return ""


def _content_streams(objects: Mapping[int, _Object], page: _Object) -> Iterator[bytes]:
    for number in _references(_value(page.head, b"Contents")):
        entry = objects.get(number)
        if entry is None:
            continue
        if entry.stream is not None:
            yield entry.stream
        elif entry.head.lstrip().startswith(b"["):
            # An indirect array of content streams.
            for inner in _references(entry.head):
                stream = objects.get(inner)
                if stream is not None and stream.stream is not None:
                    yield stream.stream


_DELIMITERS = b"()<>[]{}/%"
_WHITESPACE = b" \t\r\n\f\0"


def _tokens(content: bytes) -> Iterator[tuple[str, Any]]:
    """The content stream as ``(kind, value)``: str, hex, num, name, op, ``[`` and ``]``."""
    index = 0
    length = len(content)
    while index < length:
        char = content[index : index + 1]
        if char in (b" ", b"\t", b"\r", b"\n", b"\f", b"\0"):
            index += 1
        elif char == b"%":
            end = content.find(b"\n", index)
            index = length if end < 0 else end + 1
        elif char == b"(":
            value, index = _literal(content, index + 1)
            yield "str", value
        elif content.startswith(b"<<", index) or content.startswith(b">>", index):
            index += 2
        elif char == b"<":
            end = content.find(b">", index)
            end = length if end < 0 else end
            yield "hex", _hex_bytes(content[index + 1 : end])
            index = end + 1
        elif char in (b"[", b"]"):
            yield char.decode(), None
            index += 1
        elif char == b"/":
            end = index + 1
            while end < length and content[end] not in _WHITESPACE + _DELIMITERS:
                end += 1
            yield "name", content[index + 1 : end].decode("latin-1")
            index = end
        else:
            end = index
            while end < length and content[end] not in _WHITESPACE + _DELIMITERS:
                end += 1
            if end == index:
                index += 1
                continue
            word = content[index:end]
            index = end
            try:
                yield "num", float(word)
                continue
            except ValueError:
                pass
            operator = word.decode("latin-1")
            if operator == "ID":
                # Inline image data: binary, until EI. Never text.
                stop = content.find(b"EI", index)
                index = length if stop < 0 else stop + 2
                continue
            yield "op", operator


def _literal(content: bytes, index: int) -> tuple[bytes, int]:
    out = bytearray()
    depth = 1
    length = len(content)
    while index < length:
        byte = content[index]
        if byte == 0x5C:  # backslash
            index += 1
            if index >= length:
                break
            escaped = content[index]
            simple = {0x6E: 0x0A, 0x72: 0x0D, 0x74: 0x09, 0x62: 0x08, 0x66: 0x0C}
            if escaped in simple:
                out.append(simple[escaped])
                index += 1
            elif 0x30 <= escaped <= 0x37:
                digits = content[index : index + 3]
                count = 0
                while count < len(digits) and 0x30 <= digits[count] <= 0x37:
                    count += 1
                out.append(int(digits[:count], 8) & 0xFF)
                index += count
            elif escaped in (0x0D, 0x0A):
                index += 1
                if escaped == 0x0D and index < length and content[index] == 0x0A:
                    index += 1
            else:
                out.append(escaped)
                index += 1
            continue
        if byte == 0x28:
            depth += 1
        elif byte == 0x29:
            depth -= 1
            if depth == 0:
                return bytes(out), index + 1
        out.append(byte)
        index += 1
    return bytes(out), index


def _hex_bytes(value: bytes) -> bytes:
    digits = re.sub(rb"[^0-9A-Fa-f]", b"", value)
    if len(digits) % 2:
        digits += b"0"
    return bytes.fromhex(digits.decode("ascii"))


def _show_text(content: bytes, fonts: Mapping[str, _Font]) -> tuple[list[str], int]:
    """The lines a content stream shows, and how many codes could not be decoded.

    The vertical text position is followed through ``BT``, ``Tm``, ``Td`` and ``TD``, and text shown
    at a new height starts a new line; ``T*``, ``'`` and ``"`` always do. Horizontal moves within
    a line become a space, so two runs of one line are not run together.
    """
    lines: list[str] = []
    current: list[str] = []
    operands: list[Any] = []
    array: list[Any] | None = None
    font: _Font | None = None
    y = 0.0
    line_y: float | None = None
    undecoded = 0

    def newline() -> None:
        nonlocal line_y
        if current:
            lines.append("".join(current))
            current.clear()
        line_y = None

    def show(value: Any) -> None:
        nonlocal undecoded, line_y
        if not isinstance(value, tuple) or value[0] not in ("str", "hex"):
            return
        if current and line_y is not None and abs(y - line_y) > _LINE_STEP:
            newline()
        if line_y is None:
            line_y = y
        text, missing = _decode(value, font)
        current.append(text)
        undecoded += missing

    def space() -> None:
        if current and not current[-1].endswith(" "):
            current.append(" ")

    for kind, value in _tokens(content):
        if kind == "[":
            array = []
            continue
        if kind == "]":
            operands.append(("array", array or []))
            array = None
            continue
        if array is not None:
            array.append((kind, value))
            continue
        if kind != "op":
            operands.append((kind, value))
            continue
        operator = value
        numbers = [entry[1] for entry in operands if entry[0] == "num"]
        if operator == "BT":
            y = 0.0
        elif operator == "Tf" and len(operands) >= 2 and operands[-2][0] == "name":
            font = fonts.get(operands[-2][1])
        elif operator == "Tj" and operands:
            show(operands[-1])
        elif operator in ("'", '"') and operands:
            newline()
            show(operands[-1])
        elif operator == "TJ" and operands and operands[-1][0] == "array":
            for entry in operands[-1][1]:
                if entry[0] == "num":
                    if entry[1] < -_WORD_GAP:
                        space()
                else:
                    show(entry)
        elif operator in ("Td", "TD") and len(numbers) >= 2:
            y += numbers[-1]
            if numbers[-2] > 0:
                space()
        elif operator == "T*":
            newline()
        elif operator == "Tm" and len(numbers) >= 6:
            y = numbers[-1]
            space()
        operands.clear()
    newline()
    return lines, undecoded


def _decode(value: tuple[str, bytes], font: _Font | None) -> tuple[str, int]:
    _, raw = value
    if font is not None and font.unicode is not None:
        out: list[str] = []
        missing = 0
        width = font.width
        for start in range(0, len(raw) - width + 1, width):
            code = int.from_bytes(raw[start : start + width], "big")
            text = font.unicode.get(code)
            if text is None:
                missing += 1
            else:
                out.append(text)
        return "".join(out), missing
    if font is not None and font.width > 1:
        # Glyph numbers with no map back to characters.
        return "", len(raw) // font.width
    return raw.decode("cp1252", errors="replace"), 0


__all__ = [
    "HEADING",
    "ITEM",
    "TEXT",
    "TEXT_EXTENSIONS",
    "DocumentText",
    "TextLine",
    "docx_text",
    "document_text",
    "pdf_text",
]
