"""sanitize_template (H-01, SPEC F-16, AC-16): allow-list rules and security negatives.

The output is re-parsed and checked against the PLAN 3절 16 allow-list, so the tests do not depend
on attribute order or quoting. All inputs are synthetic (tests/fixtures/template_samples.py).
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest

from tests.fixtures.template_samples import (
    HIDDEN_NOTE,
    LATER_H2,
    SAMPLES,
    VISIBLE_NOTE,
    deep_nesting,
    is_note_visible,
)
from upnote_mcp.markdown import MAX_HTML_CHARS
from upnote_mcp.template import TemplateError, sanitize_template

ALLOWED_TAGS = {
    *("h2", "h3", "h4", "h5", "div", "br", "hr", "b", "i", "s", "u", "code", "pre"),
    *("blockquote", "ul", "ol", "li", "span", "table", "colgroup", "col", "tbody"),
    *("tr", "th", "td", "a"),
}
GLOBAL_ATTRS = {"class", "style", "data-checked", "data-code-language"}
PLACEHOLDER = re.compile(r"data-upnote-placeholder[a-z0-9-]*")
ALIGN = re.compile(r"text-align:\s*(left|center|right|justify)")
COL_WIDTH = re.compile(r"width:\s*\d+(?:\.\d+)?px")
OPEN_NOTE = "upnote://x-callback-url/openNote?noteId="


class _Collect(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.text: list[str] = []
        self.other: list[str] = []  # comments, declarations, processing instructions

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_startendtag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)

    def handle_comment(self, data):
        self.other.append(data)

    def handle_decl(self, decl):
        self.other.append(decl)

    def handle_pi(self, data):
        self.other.append(data)


def _parse(out: str) -> _Collect:
    p = _Collect()
    p.feed(out)
    p.close()
    return p


def assert_allow_listed(out: str) -> None:
    """Every tag and attribute of ``out`` is one the allow-list permits."""
    p = _parse(out)
    assert p.other == []
    for tag, attrs in p.tags:
        assert tag in ALLOWED_TAGS, tag
        for name, value in attrs.items():
            assert value is not None, (tag, name)
            if name == "class":
                assert value and all(c.startswith("shine-") for c in value.split()), value
            elif name == "style":
                decls = [d.strip() for d in value.split(";") if d.strip()]
                assert decls, value
                for d in decls:
                    ok = ALIGN.fullmatch(d) or (tag == "col" and COL_WIDTH.fullmatch(d))
                    assert ok, (tag, d)
            elif name in GLOBAL_ATTRS or PLACEHOLDER.fullmatch(name):
                pass
            elif tag == "col" and name == "width":
                assert value.isdigit(), value
            elif tag == "a" and name == "href":
                scheme = value.split(":", 1)[0].lower()
                if value.startswith(OPEN_NOTE):
                    assert attrs.get("data-note-id") == value[len(OPEN_NOTE) :]
                    assert is_note_visible(attrs["data-note-id"])
                else:
                    assert scheme in ("http", "https", "mailto"), value
            elif tag == "a" and name in ("data-note-id", "data-non-editable"):
                pass  # checked below: a kept note id must be a visible note behind an openNote href
            else:
                pytest.fail(f"attribute {name!r} kept on <{tag}>")
        if tag == "a" and "data-note-id" in attrs:
            assert is_note_visible(attrs["data-note-id"])
            assert attrs.get("href") == OPEN_NOTE + attrs["data-note-id"]


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_sample_keeps_text_drops_unsafe_and_stays_allow_listed(name: str) -> None:
    sample = SAMPLES[name]
    out = sanitize_template(sample["html"], is_note_visible)
    assert_allow_listed(out)
    for marker in sample["keep"]:
        assert marker in out, marker
    for marker in sample["drop"]:
        assert marker not in out, marker
    lowered = out.lower()
    for bad in ("<script", "<style", "<img", "<iframe", "<svg", "<object", "<embed", "<!--"):
        assert bad not in lowered, bad
    assert not re.search(r"\son\w+\s*=", lowered)
    assert not re.search(r"(javascript|data|file|vbscript):", lowered)


def test_reading_template_keeps_the_formatting_markdown_loses() -> None:
    p = _parse(sanitize_template(SAMPLES["reading_note"]["html"], is_note_visible))
    classes = {c for _, a in p.tags for c in (a.get("class") or "").split()}
    assert {
        "shine-collapsible-section",
        "shine-section-content-inner",
        "shine-placeholder",
    } <= classes
    assert {"shine-text-red", "shine-highlight-yellow"} <= classes
    styles = [a.get("style") for _, a in p.tags if a.get("style")]
    assert any("center" in s for s in styles) and any("right" in s for s in styles)
    tags = [t for t, _ in p.tags]
    assert "hr" in tags and "h3" in tags
    placeholder = next(a for _, a in p.tags if "data-upnote-placeholder" in a)
    assert placeholder["data-upnote-placeholder-key"] == "SYNTH-PLACEHOLDER-KEY-0001"
    assert any(a.get("data-checked") == "false" for _, a in p.tags)


def test_empty_list_item_survives() -> None:
    out = sanitize_template(SAMPLES["reading_note"]["html"], is_note_visible)
    assert "<li></li>" in out


def test_first_h2_title_is_removed_but_a_later_h2_stays() -> None:
    out = sanitize_template(SAMPLES["reading_note"]["html"], is_note_visible)
    assert "<h2" not in out and "Synthetic Reading Template" not in out
    later = sanitize_template(LATER_H2, is_note_visible)
    assert "SYNTH-FIRST-BLOCK" in later and "SYNTH-LATER-H2" in later
    assert any(t == "h2" for t, _ in _parse(later).tags)


def test_col_widths_are_kept_in_pixels_only() -> None:
    p = _parse(sanitize_template(SAMPLES["table_with_widths"]["html"], is_note_visible))
    widths = [a.get("style") for t, a in p.tags if t == "col"]
    assert widths == ["width: 200px;", "width: 120px;"]
    bad = sanitize_template(
        '<table><colgroup><col style="width: 50%"><col style="width: calc(1px)">'
        '<col width="40"><col width="4e1"></colgroup></table>',
        is_note_visible,
    )
    cols = [a for t, a in _parse(bad).tags if t == "col"]
    assert cols == [{}, {}, {"width": "40"}, {}]
    # width is only for col: on other tags the declaration goes
    assert "width" not in sanitize_template('<div style="width: 10px">x</div>', is_note_visible)


def test_links_keep_only_safe_addresses_and_visible_notes() -> None:
    p = _parse(sanitize_template(SAMPLES["links"]["html"], is_note_visible))
    links = [a for t, a in p.tags if t == "a"]
    assert [a["href"] for a in links] == [
        "https://example.invalid/SYNTH-WEB",
        "mailto:someone@example.invalid",
        OPEN_NOTE + VISIBLE_NOTE,
    ]
    assert links[2]["data-note-id"] == VISIBLE_NOTE


def test_hidden_note_link_is_never_asked_about_more_than_needed_and_leaks_nothing() -> None:
    asked: list[str] = []

    def visible(note_id: str) -> bool:
        asked.append(note_id)
        return False

    out = sanitize_template(SAMPLES["links"]["html"], visible)
    assert set(asked) <= {VISIBLE_NOTE, HIDDEN_NOTE}
    assert HIDDEN_NOTE not in out and VISIBLE_NOTE not in out
    assert "upnote://" not in out


def test_entities_in_text_stay_escaped() -> None:
    out = sanitize_template(SAMPLES["active_content"]["html"], is_note_visible)
    assert "&lt;script&gt;SYNTH-ESCAPED-TEXT&lt;/script&gt; &amp; more" in out


@pytest.mark.parametrize(
    "attack",
    [
        '<div class="shine-a&quot; onclick=&quot;x()">t</div>',
        '<div style="text-align: center&quot;&gt;&lt;script&gt;x()&lt;/script&gt;">t</div>',
        '<div data-checked="&quot;&gt;&lt;img src=x onerror=x()&gt;">t</div>',
        '<a href="https://e.invalid/&quot;&gt;&lt;script&gt;x()&lt;/script&gt;">t</a>',
        '<div data-upnote-placeholder="&lt;/div&gt;&lt;script&gt;x()&lt;/script&gt;">t</div>',
    ],
)
def test_attribute_values_cannot_break_out(attack: str) -> None:
    out = sanitize_template(attack, is_note_visible)
    assert_allow_listed(out)
    # handler text may survive inside an escaped value; only a real attribute would matter
    assert "<script" not in out.lower() and "<img" not in out.lower()
    assert all(not n.startswith("on") for _, a in _parse(out).tags for n in a)


def test_hidden_elements_vanish_with_their_text() -> None:
    out = sanitize_template(
        '<div hidden>SYNTH-HIDDEN-ATTR</div><div style="display: none">SYNTH-DISPLAY-NONE</div>'
        "<div>SYNTH-SHOWN</div>",
        is_note_visible,
    )
    assert "SYNTH-SHOWN" in out
    assert "SYNTH-HIDDEN-ATTR" not in out and "SYNTH-DISPLAY-NONE" not in out


def test_deep_nesting_is_handled_without_recursion() -> None:
    out = sanitize_template(deep_nesting(300), is_note_visible)
    assert "SYNTH-DEEP-TEXT" in out and out.count("<div>") == 300


def test_failures_are_one_fixed_error_without_content() -> None:
    with pytest.raises(TemplateError) as too_deep:
        sanitize_template(deep_nesting(600), is_note_visible)
    assert str(too_deep.value) == "template could not be cleaned"
    big = "<div>SYNTH-BIG</div>" * (MAX_HTML_CHARS // 20 + 1)
    with pytest.raises(TemplateError) as too_big:
        sanitize_template(big, is_note_visible)
    assert str(too_big.value) == "template too large"
    assert "SYNTH" not in str(too_deep.value) + str(too_big.value)


def test_a_title_only_template_cleans_to_nothing() -> None:
    assert sanitize_template("<h2>Only A Title</h2>", is_note_visible) == ""
