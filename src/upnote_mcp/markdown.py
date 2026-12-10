"""UpNote note HTML -> Markdown (M-01, SPEC F-15).

A deterministic pure function over the standard library ``html.parser``; no new dependency, no
network, nothing is executed. The HTML is only parsed, never rendered or fetched.

Safety rules (each pinned by tests):

- no recursion: the tree is built and walked with explicit stacks, so deep nesting costs memory,
  not the interpreter stack. Nesting deeper than ``MAX_DEPTH``, HTML longer than
  ``MAX_HTML_CHARS`` or output longer than ``MAX_OUTPUT_CHARS`` raise ``MarkdownError``.
- the output carries no HTML tags of the source, no scripts and no style: ``script``, ``style``,
  ``iframe``, ``object`` and similar elements are dropped with their content.
- link addresses: only ``http``, ``https`` and ``mailto`` keep their address (percent-encoded where
  it could break the Markdown); every other scheme, relative address or empty address leaves the
  link text only. Image sources, file ids and download addresses are never printed (images and
  attachments become a placeholder).
- a link to another note keeps its ``openNote`` address only when ``is_note_visible(id)`` is true;
  otherwise only the text stays, so the existence of a hidden note is not revealed.

Text policy (``tests/test_markdown.py`` fixes every line):

- whitespace runs of ASCII space, tab, newline, carriage return and form feed collapse to one
  space; NBSP (U+00A0), ZWSP (U+200B) and every other character are kept as they are. NBSP at the
  edge of an emphasis span moves outside the markers so the markers still work.
- Markdown specials are escaped with a backslash: ``\\ ` * _ [ ] < ~`` everywhere and ``&`` when it
  starts an entity-like sequence; at the start of a line also ``#`` (heading), ``>``, ``-`` and
  ``+`` (list or rule), ``=`` rules, ``1.`` / ``1)`` (ordered list) and ``|``. In table cells ``|``
  is escaped and line breaks become spaces.
- ``<br>`` is a hard break (two spaces and a newline).
- C0 control characters other than whitespace are removed; a lone surrogate becomes U+FFFD.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from html.parser import HTMLParser
from urllib.parse import quote

MAX_HTML_CHARS = 3_000_000
MAX_DEPTH = 500
MAX_OUTPUT_CHARS = 4_000_000
MAX_URL_CHARS = 2048
MAX_COLS = 100
MAX_ROWSPAN = 1000
MAX_ID_CHARS = 128

OPEN_NOTE_URL = "upnote://x-callback-url/openNote?noteId="
IMAGE_PLACEHOLDER = "[이미지]"
ATTACHMENT_PLACEHOLDER = "[첨부]"
FORMULA_PLACEHOLDER = "[수식]"

LOSSY_KINDS = (
    "align",
    "attachment",
    "collapse",
    "color",
    "fallback",
    "font",
    "formula",
    "highlight",
    "image",
    "mergedCell",
    "unknown",
)


class MarkdownError(Exception):
    """Conversion refused or failed. Carries no note content."""


VOID = frozenset(
    [
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    ]
)
# content is discarded as a whole (reported as ``unknown``)
DROP = frozenset(
    [
        "script",
        "style",
        "iframe",
        "frame",
        "frameset",
        "object",
        "embed",
        "applet",
        "noscript",
        "template",
        "svg",
        "canvas",
        "audio",
        "video",
        "head",
        "title",
        "meta",
        "link",
        "base",
        "param",
        "source",
        "track",
        "map",
        "area",
    ]
)
# elements that vanish without a report (table plumbing)
SILENT_SKIP = frozenset({"colgroup", "col"})
BLOCK = frozenset(
    [
        "html",
        "body",
        "div",
        "p",
        "section",
        "article",
        "header",
        "footer",
        "main",
        "aside",
        "nav",
        "figure",
        "figcaption",
        "caption",
        "address",
    ]
)
TRANSPARENT = frozenset({"span", "thead", "tbody", "tfoot", "font", "mark", "label"})
HEADINGS = {f"h{n}": n for n in range(1, 7)}
BOLD, ITALIC, STRIKE = (
    frozenset({"b", "strong"}),
    frozenset({"i", "em"}),
    frozenset(
        {"s", "del", "strike"},
    ),
)

_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_IMPORTANT = re.compile(r"\s*!\s*important\s*$")
_WS = re.compile(r"[ \t\n\r\f]+")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0e-\x1f\x7f]")
_SURROGATE = re.compile("[\ud800-\udfff]")
_ESC = re.compile(r"[\\`*_\[\]<~]|&(?=#?[A-Za-z0-9]+;)")
_EDGE = " \t\n\r\f \x00"
_LANG = re.compile(r"[A-Za-z0-9_+#.\-]{1,32}")
_SCHEME = re.compile(r"([A-Za-z][A-Za-z0-9+.\-]*):")
_HTTP_HOST = re.compile(r"https?://[^/?#\s]+", re.IGNORECASE)
_URL_STRIP = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_ORDERED = re.compile(r"(\d{1,9})([.)])(?=[ \t]|$)")
_HEADING_LS = re.compile(r"#{1,6}(?=[ \t]|$)")

BR = "\x00"  # sentinel for <br> inside inline text (NUL is removed from the input first)

Item = tuple[str, str, object]  # (kind, text, extra); kinds: i b list li row cell


# ------------------------------------------------------------------ text helpers


def _esc(text: str) -> str:
    return _ESC.sub(lambda m: "\\" + m.group(), _CTRL.sub("", text))


def _line_start(line: str) -> str:
    """Escape what would turn a paragraph line into another block."""
    if not line:
        return line
    head = line[0]
    if head in "#" and _HEADING_LS.match(line):
        return "\\" + line
    if head in ">|":
        return "\\" + line
    if head in "-+" and (len(line) == 1 or line[1] in " \t"):
        return "\\" + line
    if head in "-=" and not line.strip(head):
        return "\\" + line
    m = _ORDERED.match(line)
    if m:
        return line[: m.end(1)] + "\\" + line[m.end(1) :]
    return line


def _paragraph(raw: str) -> str:
    lines = [_WS.sub(" ", seg).strip(" ") for seg in raw.split(BR)]
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    if not lines:
        return ""
    return "  \n".join(_line_start(line) for line in lines)


def text_to_markdown(text: str) -> str:
    """Fallback body when a note has no HTML: every non-empty line becomes an escaped paragraph."""
    lines = (_CTRL.sub("", line).strip(" \t") for line in re.split(r"\r\n|\r|\n", text))
    out = "\n\n".join(_line_start(_esc(line)) for line in lines if line)
    return _finish_text(out)


def _finish_text(text: str) -> str:
    if len(text) > MAX_OUTPUT_CHARS:
        raise MarkdownError("output too large")
    return _SURROGATE.sub("�", text)


def _wrap(text: str, left: str, right: str) -> str:
    core = text.strip(_EDGE)
    if not core:
        return text
    lead = text[: len(text) - len(text.lstrip(_EDGE))]
    trail = text[len(text.rstrip(_EDGE)) :]
    return f"{lead}{left}{core}{right}{trail}"


def _code_span(raw: str) -> str:
    body = _WS.sub(" ", _CTRL.sub("", raw)).strip(" ")
    if not body:
        return ""
    longest = max((len(run) for run in re.findall(r"`+", body)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if body[0] == "`" or body[-1] == "`" else ""
    return f"{fence}{pad}{body}{pad}{fence}"


def _indent(text: str, pad: str) -> str:
    return "\n".join(pad + line if line else line for line in text.split("\n"))


def _indent_rest(text: str, pad: str) -> str:
    first, _, rest = text.partition("\n")
    return first + ("\n" + _indent(rest, pad) if rest else "")


def _safe_url(href: str) -> str | None:
    cleaned = _URL_STRIP.sub("", href).strip()
    if not cleaned or len(cleaned) > MAX_URL_CHARS:
        return None
    m = _SCHEME.match(cleaned)
    if m is None:
        return None
    scheme = m.group(1).lower()
    if scheme in ("http", "https"):
        if not _HTTP_HOST.match(cleaned):
            return None
    elif scheme != "mailto" or len(cleaned) == len("mailto:"):
        return None
    out: list[str] = []
    for ch in cleaned:
        if ch in " ()<>\\`" or unicodedata.category(ch) in ("Zs", "Zl", "Zp", "Cc", "Cf", "Cs"):
            out.append("".join(f"%{b:02X}" for b in ch.encode("utf-8", "replace")))
        else:
            out.append(ch)
    return "".join(out)


# ------------------------------------------------------------------ tree


class _Node:
    __slots__ = ("attrs", "children", "tag")

    def __init__(self, tag: str, attrs: dict[str, str]) -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: list[_Node | str] = []


class _Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("#root", {})
        self.stack: list[_Node] = [self.root]

    def _close_open(self, names: tuple[str, ...], stop: tuple[str, ...]) -> None:
        for idx in range(len(self.stack) - 1, 0, -1):
            tag = self.stack[idx].tag
            if tag in stop:
                return
            if tag in names:
                del self.stack[idx:]
                return

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "li":
            self._close_open(("li",), ("ul", "ol"))
        elif tag in ("td", "th"):
            self._close_open(("td", "th"), ("tr", "table"))
        elif tag == "tr":
            self._close_open(("tr",), ("table",))
        values: dict[str, str] = {}
        for name, value in attrs:
            values.setdefault(name, value or "")
        node = _Node(tag, values)
        self.stack[-1].children.append(node)
        if tag in VOID:
            return
        if len(self.stack) > MAX_DEPTH:
            raise MarkdownError("nesting too deep")
        self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID:
            return
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == tag:
                del self.stack[idx:]
                return

    def handle_data(self, data: str) -> None:
        kids = self.stack[-1].children
        if kids and isinstance(kids[-1], str):
            kids[-1] += data
        else:
            kids.append(data)


def _raw_text(node: _Node, *, br: str) -> str:
    """Text of a subtree in document order (iterative); dropped elements contribute nothing."""
    out: list[str] = []
    stack: list[tuple[_Node, int]] = [(node, 0)]
    while stack:
        cur, idx = stack.pop()
        if idx >= len(cur.children):
            continue
        stack.append((cur, idx + 1))
        child = cur.children[idx]
        if isinstance(child, str):
            out.append(child)
        elif child.tag in DROP or _is_hidden(child.attrs):
            continue  # a hidden <br> adds no line break either
        elif child.tag == "br":
            out.append(br)
        else:
            stack.append((child, 0))
    return "".join(out)


# ------------------------------------------------------------------ rendering


class _Ctx:
    def __init__(self, is_note_visible: Callable[[str], bool]) -> None:
        self.visible = is_note_visible
        self.lossy: set[str] = set()

    def note_attrs(self, tag: str, attrs: dict[str, str]) -> None:
        for name in attrs.get("class", "").split():
            if name.startswith("shine-text-"):
                self.lossy.add("color")
            elif name.startswith("shine-highlight-"):
                self.lossy.add("highlight")
            elif name.startswith("shine-collapsible-section"):
                self.lossy.add("collapse")
        for prop, value in _declarations(_style_readings(attrs.get("style", ""))[0][0]):
            if prop == "text-align":
                if value not in ("", "left", "start", "initial", "inherit", "unset"):
                    self.lossy.add("align")
            elif prop.startswith("font") or prop == "line-height":
                self.lossy.add("font")
            elif prop == "color":
                self.lossy.add("color")
            elif prop.startswith("background"):
                self.lossy.add("highlight")
            elif prop == "text-decoration":
                self.lossy.add("unknown")
        if tag == "font":
            if "color" in attrs:
                self.lossy.add("color")
            if "size" in attrs or "face" in attrs:
                self.lossy.add("font")
        elif tag == "mark":
            self.lossy.add("highlight")
        if "data-upnote-formula" in attrs:
            self.lossy.add("formula")


def _ends_with(text: str, tail: str) -> bool:
    """``text`` ends with ``tail`` and no backslash escapes its first character."""
    if not text.endswith(tail):
        return False
    body = text[: len(text) - len(tail)]
    return (len(body) - len(body.rstrip("\\"))) % 2 == 0


def _join_pieces(prev: list[str], text: str) -> str:
    """The piece to append after ``prev``: where two pieces meet, a Markdown token must not
    change meaning (plain ``!`` + link = image, ``]`` + ``(`` = link, ``` `a``b` ```, ``****``)."""
    last = prev[-1]
    if text.startswith("[") and _ends_with(last, "!"):
        prev[-1] = last[:-1] + "\\!"
    elif text.startswith("(") and _ends_with(last, "]"):
        return "\\" + text
    elif text.startswith("`") and _ends_with(last, "`"):
        return " " + text
    else:
        for mark in ("**", "~~"):  # two touching emphasis spans of one kind become one
            if (
                last.endswith(mark)
                and text.startswith(mark)
                and last[-3:-2] != mark[0]
                and text[2:3] != mark[0]
                and _ends_with(last, mark)
            ):
                prev[-1] = last[:-2]
                return text[2:]
    return text


class _Frame:
    """Children results of one element. Inline text is gathered as a list of pieces and joined
    once, so many small pieces cost time linear in their total size."""

    __slots__ = ("_items", "data", "idx", "kind", "marks", "node", "parts")

    def __init__(self, node: _Node, kind: str, marks: frozenset[str], data: object = None) -> None:
        self.node = node
        self.kind = kind
        self.marks = marks
        self.data = data
        self.idx = 0
        self._items: list[Item] = []
        self.parts: list[str] = []

    def _flush(self) -> None:
        if self.parts:
            text = "".join(self.parts)
            if len(text) > MAX_OUTPUT_CHARS:
                raise MarkdownError("output too large")
            self._items.append(("i", text, None))
            self.parts = []

    @property
    def items(self) -> list[Item]:
        self._flush()
        return self._items

    def add(self, item: Item) -> None:
        if item[0] != "i":
            self._flush()
            self._items.append(item)
            return
        text = item[1]
        if not text:
            return
        if not self.parts and self._items and self._items[-1][0] == "i":
            self.parts = [self._items.pop()[1]]  # continue the run that was adopted whole
        self.parts.append(_join_pieces(self.parts, text) if self.parts else text)

    def extend(self, items: list[Item]) -> None:
        if not items:
            return
        if not self._items and not self.parts:
            self._items = items  # adopt: no per-level copying through transparent nesting
            return
        for item in items:
            self.add(item)


def _blocks(items: list[Item]) -> list[Item]:
    """Inline runs become paragraphs; empty ones vanish."""
    out: list[Item] = []
    for kind, text, extra in items:
        if kind == "i":
            para = _paragraph(text)
            if para:
                out.append(("b", para, None))
        elif text or kind in ("li", "row", "cell"):
            out.append((kind, text, extra))
    return out


def _as_text(item: Item) -> str:
    kind, text, extra = item
    if kind == "li":
        return ("- " + text).rstrip()
    if kind == "row":
        return " ".join(cell[0] for cell in extra)  # type: ignore[attr-defined]
    return text


def _join_blocks(items: list[Item]) -> str:
    return "\n\n".join(t for t in (_as_text(b) for b in _blocks(items)) if t)


def _runs(items: list[Item], fn: Callable[[str], str]) -> list[Item]:
    return [("i", fn(t), None) if k == "i" else (k, t, e) for k, t, e in items]


def _fence(node: _Node, ctx: _Ctx) -> str:
    ctx.note_attrs("pre", node.attrs)
    lang = node.attrs.get("data-code-language", "")
    if not lang:
        for child in node.children:
            if isinstance(child, _Node) and child.tag == "code":
                lang = child.attrs.get("data-code-language", "")
                break
    body = _CTRL.sub("", _raw_text(node, br="\n")).replace("\r\n", "\n").replace("\r", "\n")
    body = body.removeprefix("\n").rstrip("\n")
    longest = max((len(run) for run in re.findall(r"`+", body)), default=0)
    fence = "`" * max(3, longest + 1)
    info = lang if _LANG.fullmatch(lang) else ""
    return f"{fence}{info}\n{body}\n{fence}" if body else f"{fence}{info}\n{fence}"


def _declarations(style: str) -> list[tuple[str, str]]:
    """Lower-cased ``(property, value)`` pairs of an inline style (``!important`` removed)."""
    out = []
    for decl in style.split(";"):
        prop, _, value = decl.partition(":")
        out.append((prop.strip().lower(), _IMPORTANT.sub("", value.strip().lower())))
    return out


_CSS_ESCAPE = re.compile(
    r"\\(?:([0-9A-Fa-f]{1,6})(?:\r\n|[ \t\n\r\f])?|([^\n\r\f0-9A-Fa-f])|([\n\r\f])|\Z)"
)


def _css_decode(text: str) -> tuple[str, bool]:
    """Decode CSS escapes the standard way. A backslash with 1-6 hex digits (and one optional
    white space) is that code point (0, a surrogate or beyond U+10FFFF gives U+FFFD), a backslash
    before any other character is that character, a lone backslash at the end is U+FFFD. A
    backslash before a line break is no escape: it stays and the flag is set (caller fails
    closed)."""
    bad = False

    def one(m: re.Match[str]) -> str:
        nonlocal bad
        if m.group(1):
            code = int(m.group(1), 16)
            if code == 0 or code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
                return "\ufffd"
            return chr(code)
        if m.group(2):
            return m.group(2)
        if m.group(3):
            bad = True
            return m.group(0)
        return "\ufffd"

    return _CSS_ESCAPE.sub(one, text), bad


def _css_unescape(text: str) -> str:
    return _css_decode(text)[0]


def _style_readings(style: str) -> list[tuple[str, bool]]:
    """The inline style read in every plausible way: comments removed (an unterminated one runs
    to the end, or only its opener is dropped), then CSS escapes decoded; each reading comes with
    its "has an invalid escape" flag. Hiding checks use all of them (fail closed); the first one
    is the normal reading."""
    bare = _CSS_COMMENT.sub("", style)
    readings = [bare.split("/*", 1)[0], bare.replace("/*", "")] if "/*" in bare else [bare]
    return [_css_decode(r) for r in readings]


def _is_hidden(attrs: dict[str, str]) -> bool:
    """Elements the app does not show (``hidden`` attribute, ``display:none``): plain text leaves
    them out, so Markdown must not reveal them either. Fail closed: a style that still holds a
    backslash after decoding (not a valid escape) counts as hidden."""
    if "hidden" in attrs:
        return True
    style = attrs.get("style", "")
    if not style:
        return False
    for reading, invalid in _style_readings(style):
        if invalid:
            return True
        for prop, value in _declarations(reading):
            if (prop == "display" and value == "none") or (
                prop == "visibility" and value in ("hidden", "collapse")
            ):
                return True
    return False


def _int_attr(attrs: dict[str, str], name: str, default: int, low: int, high: int) -> int:
    try:
        value = int(attrs.get(name, "").strip())
    except ValueError:
        return default
    return max(low, min(high, value))


def _open(node: _Node, parent: _Frame, ctx: _Ctx) -> _Frame | None:
    """Handle a leaf in place or return the frame to descend into."""
    tag, attrs = node.tag, node.attrs
    if tag in DROP or _is_hidden(attrs):
        ctx.lossy.add("unknown")
        return None
    if tag in SILENT_SKIP:
        return None
    ctx.note_attrs(tag, attrs)
    marks = parent.marks
    if tag == "br":
        parent.add(("i", BR, None))
        return None
    if tag == "hr":
        parent.add(("b", "---", None))
        return None
    if tag == "img":
        ctx.lossy.add("image")
        parent.add(("i", IMAGE_PLACEHOLDER, None))
        return None
    if tag == "pre":
        parent.add(("b", _fence(node, ctx), None))
        return None
    if tag == "code":
        span = _code_span(_raw_text(node, br=" "))
        if span:
            parent.add(("i", span, None))
        return None
    if tag in HEADINGS:
        return _Frame(node, "heading", marks, HEADINGS[tag])
    if tag in ("ul", "ol"):
        start = _int_attr(attrs, "start", 1, 0, 999_999_999) if tag == "ol" else 1
        return _Frame(node, "list", marks, (tag == "ol", start))
    if tag == "li":
        state = attrs.get("data-checked", "").strip().lower()
        check = {"true": True, "false": False}.get(state)
        return _Frame(node, "li", marks, check)
    if tag == "blockquote":
        return _Frame(node, "quote", marks)
    if tag == "table":
        return _Frame(node, "table", marks)
    if tag == "tr":
        return _Frame(node, "tr", marks)
    if tag in ("td", "th"):
        span = (
            _int_attr(attrs, "colspan", 1, 1, MAX_COLS),
            _int_attr(attrs, "rowspan", 1, 1, MAX_ROWSPAN),
        )
        return _Frame(node, "cell", marks, span)
    if tag in BLOCK:
        return _Frame(node, "block", marks)
    for names, mark, left, right in (
        (BOLD, "b", "**", "**"),
        (ITALIC, "i", "*", "*"),
        (STRIKE, "s", "~~", "~~"),
    ):
        if tag in names:
            if mark in marks:
                return _Frame(node, "transparent", marks)
            return _Frame(node, "mark", marks | {mark}, (left, right))
    if tag == "a":
        return _open_link(node, parent, ctx)
    if tag not in TRANSPARENT:
        ctx.lossy.add("unknown")
    return _Frame(node, "transparent", marks)


def _open_link(node: _Node, parent: _Frame, ctx: _Ctx) -> _Frame:
    attrs, marks = node.attrs, parent.marks
    if "a" in marks:
        return _Frame(node, "transparent", marks)
    inner = marks | {"a"}
    note_id = attrs.get("data-note-id")
    if note_id is not None:
        ok = bool(note_id) and len(note_id) <= MAX_ID_CHARS and bool(ctx.visible(note_id))
        if ok:
            return _Frame(node, "link", inner, OPEN_NOTE_URL + quote(note_id, safe=""))
        return _Frame(node, "transparent", marks)
    if "data-file-id" in attrs:
        ctx.lossy.add("attachment")
        return _Frame(node, "attachment", inner)
    if "data-upnote-tag" in attrs:
        return _Frame(node, "transparent", marks)
    url = _safe_url(attrs.get("href", ""))
    if url is None:
        return _Frame(node, "transparent", marks)
    return _Frame(node, "link", inner, url)


# ---- finishers: each returns the items handed to the parent


def _fin_block(fr: _Frame) -> list[Item]:
    blocks = _blocks(fr.items)
    if len(blocks) == 1 and blocks[0][0] == "b":
        return blocks
    text = "\n\n".join(t for t in (_as_text(b) for b in blocks) if t)
    return [("b", text, None)] if text else []


def _fin_heading(fr: _Frame) -> list[Item]:
    parts = [text for _kind, text, _e in fr.items]
    raw = _WS.sub(" ", " ".join(parts).replace(BR, " ")).strip(" ")
    if not raw:
        return []
    if raw.endswith("#"):
        raw = raw[:-1] + "\\#"
    return [("b", "#" * int(fr.data) + " " + raw, None)]  # type: ignore[call-overload]


def _fin_mark(fr: _Frame) -> list[Item]:
    left, right = fr.data  # type: ignore[misc]
    return _runs(fr.items, lambda s: _wrap(s, left, right))


def _fin_link(fr: _Frame) -> list[Item]:
    url = fr.data
    if not fr.items:
        return []
    return _runs(fr.items, lambda s: _wrap(s, "[", f"]({url})"))


def _fin_attachment(fr: _Frame) -> list[Item]:
    items = [it for it in fr.items if it[0] == "i" and it[1].strip(_EDGE)]
    if not items:
        return [("i", ATTACHMENT_PLACEHOLDER, None)]
    return _runs(fr.items, lambda s: _wrap(s, "[첨부: ", "]"))


def _fin_quote(fr: _Frame) -> list[Item]:
    body = _join_blocks(fr.items)
    if not body:
        return []
    out = "\n".join("> " + line if line else ">" for line in body.split("\n"))
    if len(out) > MAX_OUTPUT_CHARS:
        raise MarkdownError("output too large")
    return [("b", out, None)]


def _fin_li(fr: _Frame) -> list[Item]:
    text = ""
    for kind, body, _e in _blocks(fr.items):
        if not text:
            text = body
        else:
            text += ("\n" if kind == "list" else "\n\n") + body
    return [("li", text, fr.data)]


def _fin_list(fr: _Frame) -> list[Item]:
    ordered, start = fr.data  # type: ignore[misc]
    entries: list[list] = []  # [text, check, nested blocks, real]
    for kind, text, extra in _blocks(fr.items):
        if kind == "li":
            entries.append([text, extra, [], True])
        elif kind == "list" and entries:
            entries[-1][2].append(text)
        elif kind == "list":
            entries.append(["", None, [text], False])
        else:
            entries.append([_as_text((kind, text, extra)), None, [], True])
    lines: list[str] = []
    number = start
    for text, check, nested, real in entries:
        if not real:
            lines.append("\n".join(nested))
            continue
        base = f"{number}. " if ordered else "- "
        number += 1
        pad = " " * len(base)
        marker = base + ("" if check is None else "[x] " if check else "[ ] ")
        entry = _indent_rest(marker + text, pad) if text else marker.rstrip()
        for block in nested:
            entry += "\n" + _indent(block, pad)
        lines.append(entry)
    out = "\n".join(lines)
    if len(out) > MAX_OUTPUT_CHARS:
        raise MarkdownError("output too large")
    return [("list", out, None)] if out else []


def _fin_cell(fr: _Frame) -> list[Item]:
    text = _join_blocks(fr.items)
    text = _WS.sub(" ", text.replace("  \n", " ")).strip(" ").replace("|", "\\|")
    return [("cell", text, fr.data)]


def _fin_tr(fr: _Frame) -> list[Item]:
    cells = [(text, *extra) for kind, text, extra in fr.items if kind == "cell"]  # type: ignore[misc]
    return [("row", "", cells)] if cells else []


def _fin_table(fr: _Frame, ctx: _Ctx) -> list[Item]:
    rows = [extra for kind, _t, extra in fr.items if kind == "row"]
    before = [it for it in fr.items if it[0] not in ("row", "cell")]
    out = []
    lead = _join_blocks(before)
    if lead:
        out.append(lead)
    table = _grid(rows, ctx)  # type: ignore[arg-type]
    if table:
        out.append(table)
    return [("b", "\n\n".join(out), None)] if out else []


def _grid(rows: list[list[tuple[str, int, int]]], ctx: _Ctx) -> str:
    cells: dict[tuple[int, int], str] = {}
    taken: set[tuple[int, int]] = set()
    width = 0
    for r, row in enumerate(rows):
        c = 0
        for text, colspan, rowspan in row:
            while (r, c) in taken:
                c += 1
            if c + colspan > MAX_COLS:
                ctx.lossy.add("unknown")
                break
            rowspan = min(rowspan, len(rows) - r)
            if colspan > 1 or rowspan > 1:
                ctx.lossy.add("mergedCell")
            for dr in range(rowspan):
                for dc in range(colspan):
                    taken.add((r + dr, c + dc))
            cells[(r, c)] = text
            c += colspan
            width = max(width, c)
    if not width:
        return ""

    def line(r: int) -> str:
        return "| " + " | ".join(cells.get((r, c), "") for c in range(width)) + " |"

    out = [line(0), "| " + " | ".join(["---"] * width) + " |"]
    out.extend(line(r) for r in range(1, len(rows)))
    return "\n".join(out)


def _finish(fr: _Frame, ctx: _Ctx) -> list[Item]:
    kind = fr.kind
    if kind == "block":
        out = _fin_block(fr)
    elif kind == "transparent":
        out = fr.items
    elif kind == "heading":
        out = _fin_heading(fr)
    elif kind == "mark":
        out = _fin_mark(fr)
    elif kind == "link":
        out = _fin_link(fr)
    elif kind == "attachment":
        out = _fin_attachment(fr)
    elif kind == "quote":
        out = _fin_quote(fr)
    elif kind == "li":
        out = _fin_li(fr)
    elif kind == "list":
        out = _fin_list(fr)
    elif kind == "cell":
        out = _fin_cell(fr)
    elif kind == "tr":
        out = _fin_tr(fr)
    else:
        out = _fin_table(fr, ctx)
    if "data-upnote-formula" in fr.node.attrs and not out:
        return [("i", FORMULA_PLACEHOLDER, None)]
    return out


def _render(root: _Node, ctx: _Ctx) -> str:
    top = _Frame(root, "block", frozenset())
    stack = [top]
    while stack:
        fr = stack[-1]
        if fr.idx < len(fr.node.children):
            child = fr.node.children[fr.idx]
            fr.idx += 1
            if isinstance(child, str):
                fr.add(("i", _esc(child), None))
            else:
                nxt = _open(child, fr, ctx)
                if nxt is not None:
                    stack.append(nxt)
            continue
        stack.pop()
        result = _finish(fr, ctx)
        if not stack:
            return "\n\n".join(t for t in (_as_text(b) for b in result) if t)
        stack[-1].extend(result)
    return ""  # pragma: no cover - the loop returns when the root frame pops


def to_markdown(html: str, *, is_note_visible: Callable[[str], bool]) -> tuple[str, list[str]]:
    """Convert note HTML. Returns ``(markdown, sorted lossy kinds)``; raises ``MarkdownError``."""
    if len(html) > MAX_HTML_CHARS:
        raise MarkdownError("html too large")
    try:
        builder = _Builder()
        builder.feed(html.replace("\x00", ""))
        builder.close()
        ctx = _Ctx(is_note_visible)
        text = _render(builder.root, ctx)
    except MarkdownError:
        raise
    except Exception:
        raise MarkdownError("conversion failed") from None
    return _finish_text(text), sorted(ctx.lossy)
