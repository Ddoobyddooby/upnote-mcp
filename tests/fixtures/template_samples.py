"""Synthetic note templates for ``sanitize_template`` (H-01, SPEC F-16, AC-16, PLAN 3절 16).

Everything here is invented: no real note text, URL, file name or id. Shapes follow UpNote's
markup as seen in the POC (h2 title, centred lines, collapsible sections, placeholders, tables
with ``col`` widths). Each sample is ``{"html", "keep", "drop"}``:

- ``keep``: strings of visible text that must survive (as text) in the sanitized output.
- ``drop``: strings that must not appear anywhere in the sanitized output (attribute values,
  removed element bodies, unsafe URLs, hidden note ids).
"""

from __future__ import annotations

VISIBLE_NOTE = "SYNTH-VISIBLE-NOTE-0001"
HIDDEN_NOTE = "SYNTH-HIDDEN-NOTE-0001"


def is_note_visible(note_id: str) -> bool:
    return note_id == VISIBLE_NOTE


def _section(title: str, body: str) -> str:
    return (
        '<div class="shine-collapsible-section">'
        '<div class="shine-section-title-wrapper"><div class="shine-section-title">'
        f'<div class="shine-section-title-inner">{title}</div></div></div>'
        '<div class="shine-section-content"><div class="shine-section-content-inner">'
        f"{body}</div></div></div>"
    )


SAMPLES: dict[str, dict] = {
    # reading-note template: title h2, centred line, two collapsible sections, a placeholder,
    # an empty list item and a rule (the formatting the Markdown route loses)
    "reading_note": {
        "html": (
            "<h2>Synthetic Reading Template</h2>"
            '<div style="text-align: center">SYNTH-CENTERED-LINE</div>'
            '<div><span class="shine-text-red">SYNTH-RED-WORD</span> '
            '<span class="shine-highlight-yellow">SYNTH-MARKED-WORD</span></div>'
            + _section(
                "SYNTH-SECTION-ONE",
                "<ul><li>SYNTH-ITEM-ONE</li><li></li></ul>"
                '<div data-upnote-placeholder="SYNTH-PLACEHOLDER-0001" '
                'data-upnote-placeholder-key="SYNTH-PLACEHOLDER-KEY-0001" '
                'class="shine-placeholder"></div>',
            )
            + "<hr>"
            + _section("SYNTH-SECTION-TWO", '<ul><li data-checked="false">SYNTH-TODO</li></ul>')
            + '<h3 style="text-align: right">SYNTH-SUBHEAD</h3>'
        ),
        "keep": [
            "SYNTH-CENTERED-LINE",
            "SYNTH-RED-WORD",
            "SYNTH-MARKED-WORD",
            "SYNTH-SECTION-ONE",
            "SYNTH-ITEM-ONE",
            "SYNTH-SECTION-TWO",
            "SYNTH-TODO",
            "SYNTH-SUBHEAD",
        ],
        "drop": ["Synthetic Reading Template"],
    },
    "table_with_widths": {
        "html": (
            "<h2>Synthetic Table Template</h2>"
            '<div class="shine-table-wrapper"><table><colgroup>'
            '<col style="width: 200px;"><col style="width: 120px"></colgroup>'
            "<tbody><tr><th>SYNTH-HEAD-A</th><th>SYNTH-HEAD-B</th></tr>"
            "<tr><td>SYNTH-CELL-A</td><td></td></tr></tbody></table></div>"
        ),
        "keep": ["SYNTH-HEAD-A", "SYNTH-HEAD-B", "SYNTH-CELL-A"],
        "drop": ["Synthetic Table Template"],
    },
    "links": {
        "html": (
            "<h2>Synthetic Link Template</h2>"
            '<div><a href="https://example.invalid/SYNTH-WEB">SYNTH-WEB-LABEL</a></div>'
            '<div><a href="mailto:someone@example.invalid">SYNTH-MAIL-LABEL</a></div>'
            f'<div><a href="upnote://x/notes/{VISIBLE_NOTE}" data-note-id="{VISIBLE_NOTE}"'
            ' data-non-editable="true" spellcheck="false">SYNTH-VISIBLE-LABEL</a></div>'
            f'<div><a href="upnote://x/notes/{HIDDEN_NOTE}" data-note-id="{HIDDEN_NOTE}"'
            ' data-non-editable="true">SYNTH-HIDDEN-LABEL</a></div>'
            "<div><a href=\"javascript:alert('SYNTH-JS-1')\">SYNTH-JS-LABEL</a></div>"
            "<div><a href=\"JaVaScRiPt:alert('SYNTH-JS-2')\">SYNTH-JS-CASE</a></div>"
            "<div><a href=\"java&#x09;script:alert('SYNTH-JS-3')\">SYNTH-JS-TAB</a></div>"
            "<div><a href=\"&#106;avascript:alert('SYNTH-JS-4')\">SYNTH-JS-ENTITY</a></div>"
            '<div><a href="data:text/html;base64,U1lOVEgtREFUQQ==">SYNTH-DATA-LABEL</a></div>'
            '<div><a href="file:///C:/SYNTH-FILE-PATH">SYNTH-FILE-LABEL</a></div>'
            '<div><a href="https://files.example.invalid/SYNTH-DOWNLOAD" '
            'data-file-id="SYNTH-FILE-ID-0001" download="SYNTH-DOWNLOAD-NAME">'
            "SYNTH-DOWNLOAD-LABEL</a></div>"
        ),
        "keep": [
            "SYNTH-WEB-LABEL",
            "SYNTH-MAIL-LABEL",
            "SYNTH-VISIBLE-LABEL",
            "SYNTH-HIDDEN-LABEL",
            "SYNTH-JS-LABEL",
            "SYNTH-JS-CASE",
            "SYNTH-JS-TAB",
            "SYNTH-JS-ENTITY",
            "SYNTH-DATA-LABEL",
            "SYNTH-FILE-LABEL",
            "SYNTH-DOWNLOAD-LABEL",
        ],
        "drop": [
            HIDDEN_NOTE,
            "SYNTH-JS-1",
            "SYNTH-JS-2",
            "SYNTH-JS-3",
            "SYNTH-JS-4",
            "U1lOVEgtREFUQQ==",
            "SYNTH-FILE-PATH",
            "SYNTH-FILE-ID-0001",
            "SYNTH-DOWNLOAD-NAME",
            "spellcheck",
        ],
    },
    "image": {
        "html": (
            "<h2>Synthetic Image Template</h2>"
            '<div>SYNTH-BEFORE-IMAGE<img src="https://img.example.invalid/SYNTH-IMG-SRC.png" '
            'alt="SYNTH-IMG-ALT" data-file-id="SYNTH-IMG-FILE-ID">SYNTH-AFTER-IMAGE</div>'
        ),
        "keep": ["SYNTH-BEFORE-IMAGE", "SYNTH-AFTER-IMAGE"],
        "drop": ["SYNTH-IMG-SRC", "SYNTH-IMG-ALT", "SYNTH-IMG-FILE-ID"],
    },
    "active_content": {
        "html": (
            "<h2>Synthetic Script Template</h2>"
            "<script>alert('SYNTH-SCRIPT-BODY')</script>"
            "<SCRIPT type='text/javascript'>SYNTH-SCRIPT-UPPER</SCRIPT>"
            "<style>.x{background:url(SYNTH-STYLE-BODY)}</style>"
            "<noscript>SYNTH-NOSCRIPT-BODY</noscript>"
            "<template><div>SYNTH-TEMPLATE-BODY</div></template>"
            '<div onclick="SYNTH-ONCLICK()" onmouseover="SYNTH-ONHOVER()">SYNTH-HANDLER-TEXT</div>'
            '<div style="background: url(SYNTH-STYLE-URL)">SYNTH-BAD-STYLE</div>'
            '<div style="text-align: center; color: red">SYNTH-MIXED-STYLE</div>'
            '<div class="evil SYNTH-NON-SHINE-CLASS shine-ok">SYNTH-CLASS-TEXT</div>'
            '<iframe src="https://example.invalid/SYNTH-IFRAME" srcdoc="SYNTH-SRCDOC"></iframe>'
            '<svg onload="SYNTH-SVG-ONLOAD()"><text>SYNTH-SVG-TEXT</text></svg>'
            '<object data="SYNTH-OBJECT-DATA"></object><embed src="SYNTH-EMBED-SRC">'
            "<!-- SYNTH-COMMENT --><font color='red'>SYNTH-FONT-TEXT</font>"
            "<div>&lt;script&gt;SYNTH-ESCAPED-TEXT&lt;/script&gt; &amp; more</div>"
        ),
        "keep": [
            "SYNTH-HANDLER-TEXT",
            "SYNTH-BAD-STYLE",
            "SYNTH-MIXED-STYLE",
            "SYNTH-CLASS-TEXT",
            "SYNTH-SVG-TEXT",
            "SYNTH-FONT-TEXT",
            "SYNTH-ESCAPED-TEXT",
        ],
        "drop": [
            "SYNTH-SCRIPT-BODY",
            "SYNTH-SCRIPT-UPPER",
            "SYNTH-STYLE-BODY",
            "SYNTH-NOSCRIPT-BODY",
            "SYNTH-TEMPLATE-BODY",
            "SYNTH-ONCLICK",
            "SYNTH-ONHOVER",
            "SYNTH-STYLE-URL",
            "SYNTH-NON-SHINE-CLASS",
            "SYNTH-IFRAME",
            "SYNTH-SRCDOC",
            "SYNTH-SVG-ONLOAD",
            "SYNTH-OBJECT-DATA",
            "SYNTH-EMBED-SRC",
            "SYNTH-COMMENT",
        ],
    },
    "broken_markup": {
        "html": (
            "<h2>Synthetic Broken Template</h2>"
            "<div><b>SYNTH-UNCLOSED-BOLD<i>SYNTH-UNCLOSED-ITALIC</div></b>"
            "</span></table><li>SYNTH-STRAY-ITEM"
            '<div class="shine-x" style="text-align: center>SYNTH-BAD-QUOTE</div>'
            "<div>SYNTH-AFTER-BROKEN</div><"
        ),
        "keep": ["SYNTH-UNCLOSED-BOLD", "SYNTH-UNCLOSED-ITALIC", "SYNTH-STRAY-ITEM"],
        "drop": [],
    },
}

#: a second ``h2`` (not the first block) is ordinary content and stays
LATER_H2 = '<div>SYNTH-FIRST-BLOCK</div><h2 style="text-align: center">SYNTH-LATER-H2</h2>'


def deep_nesting(depth: int = 300) -> str:
    """``depth`` nested divs around one marker (no recursion limit may be hit)."""
    return (
        "<h2>Synthetic Deep Template</h2>" + "<div>" * depth + "SYNTH-DEEP-TEXT" + "</div>" * depth
    )
