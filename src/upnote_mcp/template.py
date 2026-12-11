"""Template note HTML -> HTML safe to hand to the UpNote app (H-01, SPEC F-16, PLAN 3.16).

The server reads a visible template note's ``html`` and keeps only an allow-list of tags and
attributes; the model never sees or supplies the HTML. Pure function over the standard library
``html.parser`` (the tree builder of ``markdown``), explicit stacks only (deep nesting costs
memory, not the interpreter stack); every failure is one fixed ``TemplateError``.

- allowed tags keep their tag; ``script``, ``style``, ``noscript`` and ``template`` vanish with
  their content, ``img`` vanishes, hidden elements (``hidden``, ``display:none``) vanish with
  their content (the app does not show them, so the copy must not either); any other tag is
  dropped and its text kept.
- attributes: ``class`` (``shine-`` classes only), ``style`` (``text-align`` only; ``col`` also
  ``width: <n>px``), ``data-checked``, ``data-code-language``, ``data-upnote-placeholder*`` and
  ``col`` ``width``. Everything else (``on*`` handlers included) is removed.
- ``a`` keeps an address only for ``http``/``https``/``mailto`` or a link to a visible note
  (rebuilt as the ``openNote`` URL); anything else (``javascript:``, ``data:``, ``file:``,
  attachments, hidden notes) leaves the link text only.
- text and attribute values are written with ``html.escape``. A first ``<h2>`` (the template's
  title) is removed: the new note's title takes its place.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from urllib.parse import quote

from upnote_mcp.markdown import (
    MAX_HTML_CHARS,
    MAX_ID_CHARS,
    OPEN_NOTE_URL,
    _Builder,
    _declarations,
    _is_hidden,
    _Node,
    _safe_url,
)

ALLOWED = frozenset(
    [
        "h2",
        "h3",
        "h4",
        "h5",
        "div",
        "br",
        "hr",
        "b",
        "i",
        "s",
        "u",
        "code",
        "pre",
        "blockquote",
        "ul",
        "ol",
        "li",
        "span",
        "table",
        "colgroup",
        "col",
        "tbody",
        "tr",
        "th",
        "td",
        "a",
    ]
)
VOID = frozenset({"br", "hr", "col"})
DROP = frozenset({"script", "style", "noscript", "template", "img"})
ALIGN = frozenset({"left", "center", "right", "justify"})
_PX = re.compile(r"\d{1,5}(?:\.\d{1,3})?px")
_PLAIN_ATTRS = ("data-checked", "data-code-language")
_PLACEHOLDER = re.compile(r"data-upnote-placeholder[a-z0-9-]*")
_SURROGATE = re.compile("[\ud800-\udfff]")


class TemplateError(Exception):
    """The template could not be cleaned. Carries no note content."""


def _style(value: str, tag: str) -> str | None:
    kept = []
    for prop, val in _declarations(value) or []:
        if (prop == "text-align" and val in ALIGN) or (
            tag == "col" and prop == "width" and _PX.fullmatch(val)
        ):
            kept.append(f"{prop}: {val};")
    return " ".join(kept) or None


def _attrs(tag: str, attrs: dict[str, str]) -> list[tuple[str, str]]:
    out = []
    for name, value in attrs.items():
        if name == "class":
            kept = " ".join(c for c in value.split() if c.startswith("shine-"))
        elif name == "style":
            kept = _style(value, tag)
        elif name in _PLAIN_ATTRS or _PLACEHOLDER.fullmatch(name):
            kept = value
        elif name == "width" and tag == "col":
            kept = value if value.strip().isdigit() else None
        else:
            kept = None
        if kept is not None and (kept or name != "class"):
            out.append((name, kept))
    return out


def _link(attrs: dict[str, str], visible: Callable[[str], bool]) -> list[tuple[str, str]] | None:
    """Attributes of a kept link, ``None`` for text only."""
    note_id = attrs.get("data-note-id")
    if note_id is not None:
        if (
            note_id
            and len(note_id) <= MAX_ID_CHARS
            and attrs.get("href", "").strip().lower().startswith("upnote://")
            and visible(note_id)
        ):
            out = [("href", OPEN_NOTE_URL + quote(note_id, safe="")), ("data-note-id", note_id)]
            if "data-non-editable" in attrs:
                out.append(("data-non-editable", attrs["data-non-editable"]))
            return out
        return None
    if "data-file-id" in attrs or "data-upnote-tag" in attrs:
        return None  # attachment download address or tag link: text only
    url = _safe_url(attrs.get("href", ""))
    return None if url is None else [("href", url)]


def _open_tag(tag: str, attrs: list[tuple[str, str]]) -> str:
    parts = "".join(f' {n}="{html.escape(v, quote=True)}"' for n, v in attrs)
    return f"<{tag}{parts}>"


def _render(root: _Node, visible: Callable[[str], bool]) -> str:
    out: list[str] = []
    children = list(root.children)
    first = next((c for c in children if not (isinstance(c, str) and not c.strip())), None)
    if isinstance(first, _Node) and first.tag == "h2":
        children.remove(first)  # the template's title: the new note's title replaces it
    top = _Node("#root", {})
    top.children = children
    # (node, next child index, closing tag or "", inside a kept link)
    stack: list[tuple[_Node, int, str, bool]] = [(top, 0, "", False)]
    while stack:
        node, idx, close, in_link = stack.pop()
        if idx >= len(node.children):
            out.append(close)
            continue
        stack.append((node, idx + 1, close, in_link))
        child = node.children[idx]
        if isinstance(child, str):
            out.append(html.escape(child, quote=False))
            continue
        tag = child.tag
        if tag in DROP or _is_hidden(child.attrs):
            continue
        if tag == "a":
            kept = None if in_link else _link(child.attrs, visible)
            if kept is None:
                stack.append((child, 0, "", in_link))
            else:
                out.append(_open_tag("a", kept))
                stack.append((child, 0, "</a>", True))
        elif tag in ALLOWED:
            out.append(_open_tag(tag, _attrs(tag, child.attrs)))
            if tag not in VOID:
                stack.append((child, 0, f"</{tag}>", in_link))
        else:
            stack.append((child, 0, "", in_link))  # unknown tag: text only
    return _SURROGATE.sub("�", "".join(out))


# what the app adds or drops on its own (body wrapper, column widths, a lone div inside a
# collapsed section, line breaks): such a node without a shine- class or an alignment gives no
# entry, so a faithful copy still matches (POC 2026-12-11). Column widths are never compared:
# the macOS app adds ``width: 200px`` itself, so a lost width cannot be told from the app's.
_UNSIGNED = frozenset({"div", "colgroup", "col", "br"})

Signature = tuple[tuple[str, tuple[str, ...], str], ...]
_TEXT = ("#text", (), "")


def format_signature(clean_html: str) -> Signature:
    """Formatting fingerprint of ``sanitize_template`` output, in document order: one
    ``(tag, sorted shine- classes, text-align or "")`` per element and ``_TEXT`` where text
    sits; ``_UNSIGNED`` elements with neither class nor alignment give none (their children
    still count). Raises ``TemplateError``."""
    try:
        builder = _Builder()
        builder.feed(clean_html)
        builder.close()
    except Exception:  # noqa: BLE001 - one fixed error, like sanitize_template
        raise TemplateError("template could not be cleaned") from None
    out: list[tuple[str, tuple[str, ...], str]] = []
    stack: list[_Node | str] = list(reversed(builder.root.children))
    while stack:  # pre-order, explicit stack
        node = stack.pop()
        if isinstance(node, str):
            # where text sits (not what it says): a class or alignment moved to another run of
            # text changes the order; consecutive runs are one, whitespace-only runs none
            if node.strip() and (not out or out[-1] != _TEXT):
                out.append(_TEXT)
            continue
        classes = tuple(
            sorted(c for c in node.attrs.get("class", "").split() if c.startswith("shine-"))
        )
        align = ""
        for prop, val in _declarations(node.attrs.get("style", "")) or []:
            if prop == "text-align":
                align = val
        if node.tag not in _UNSIGNED or classes or align:
            out.append((node.tag, classes, align))
        stack.extend(reversed(node.children))
    return tuple(out)


def sanitize_template(html_text: str, is_note_visible: Callable[[str], bool]) -> str:
    """Allow-listed copy of a template note's HTML (see the module docstring)."""
    if len(html_text) > MAX_HTML_CHARS:
        raise TemplateError("template too large")
    try:
        builder = _Builder()
        builder.feed(html_text.replace("\x00", ""))
        builder.close()
        return _render(builder.root, is_note_visible)
    except Exception:  # MarkdownError (too deep) or anything unexpected: one fixed error
        raise TemplateError("template could not be cleaned") from None
