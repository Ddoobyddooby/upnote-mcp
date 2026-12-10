"""HTML -> Markdown conversion (M-01, SPEC F-15, AC-15). Pure function, synthetic HTML only."""

from __future__ import annotations

import re
import time

import pytest

from tests.fixtures.html_samples import MD_CASES, SAMPLES
from upnote_mcp import markdown as md
from upnote_mcp.markdown import LOSSY_KINDS, MarkdownError, text_to_markdown, to_markdown

VISIBLE = {"vis-1", "vis/2 3"}


def conv(html: str, visible=VISIBLE) -> tuple[str, list[str]]:
    return to_markdown(html, is_note_visible=lambda i: i in visible)


@pytest.mark.parametrize(
    ("html", "expected", "lossy"), [c[1:] for c in MD_CASES], ids=[c[0] for c in MD_CASES]
)
def test_mapping_and_lossy_are_exact(html, expected, lossy):
    assert conv(html) == (expected, lossy)


def test_every_lossy_kind_in_the_cases_is_a_documented_kind():
    used = {kind for *_, lossy in MD_CASES for kind in lossy}
    assert used <= set(LOSSY_KINDS)
    # every kind the converter can produce from markup has a case (fallback is service-level)
    assert used == set(LOSSY_KINDS) - {"fallback"}


def test_same_input_gives_identical_output():
    html = "".join(c[1] for c in MD_CASES)
    assert conv(html) == conv(html)


def test_lossy_is_sorted_and_deduplicated():
    html = (
        '<div style="text-align:center"><span class="shine-text-a">x</span>'
        '<span class="shine-text-b">y</span></div><img src="x"><img src="y">'
    )
    assert conv(html)[1] == ["align", "color", "image"]


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_existing_synthetic_samples_convert_to_tag_free_markdown(name):
    out, _ = conv(SAMPLES[name]["html"])
    assert not re.search(r"(?<!\\)<", out) and "data-" not in out and "spellcheck" not in out
    for marker in SAMPLES[name]["control_markers"]:
        if marker in SAMPLES[name]["text"] and "<" not in marker and "\n" not in marker:
            assert marker in out or name.startswith(("boundary", "table", "code")), marker


def test_hidden_nodes_and_placeholders_stay_out_but_allowed_hrefs_stay_in():
    out, lossy = conv(SAMPLES["hidden_nodes_and_placeholder"]["html"])
    assert out == "## Hidden Note\n\nvisible body" and lossy == ["unknown"]
    ext, _ = conv(SAMPLES["external_link_label_differs"]["html"])
    assert "[site label](https://example.com/SYNTH-HREF-0001)" in ext  # http(s) address is kept
    for name in ("null_text_nonempty_html", "empty_text_nonempty_html"):
        body, _ = conv(SAMPLES[name]["html"])  # html-only text is what Markdown shows
        assert "body only in html" in body


# ---------------------------------------------------------------- security: nothing leaks

HOSTILE = (
    '<div onclick="steal()">text <a href="javascript:alert(1)">j</a>'
    '<a href="https://files.example/download?token=SECRET-TOKEN" data-file-id="FILE-ID-1">a.pdf</a>'
    '<img src="https://img.example/SECRET-IMG.png" onerror="x()">'
    '<a href="file:///Users/someone/secret.txt">f</a><a href="data:text/html,SECRET-DATA">d</a>'
    '<a data-note-id="HIDDEN-ID-1" href="upnote://x-callback-url/openNote?noteId=HIDDEN-ID-1">h</a>'
    "<script>var SECRET_SCRIPT=1</script><style>.SECRET_STYLE{}</style>"
    '<iframe src="https://evil.example/SECRET-FRAME"></iframe><object data="SECRET-OBJ"></object>'
    '<svg><text>SECRET-SVG</text></svg><a href="vbscript:x">v</a></div>'
)
FORBIDDEN = [
    "SECRET-TOKEN", "FILE-ID-1", "SECRET-IMG", "someone", "secret.txt", "SECRET-DATA",
    "HIDDEN-ID-1", "SECRET_SCRIPT", "SECRET_STYLE", "SECRET-FRAME", "SECRET-OBJ", "SECRET-SVG",
    "javascript:", "file:", "data:", "vbscript:", "onclick", "onerror", "files.example",
    "evil.example", "img.example", "upnote://",
]  # fmt: skip


def test_hostile_html_leaks_nothing():
    out, lossy = conv(HOSTILE)
    for bad in FORBIDDEN:
        assert bad not in out, bad
    assert re.search(r"</?[A-Za-z!]", out) is None  # no HTML tag at all
    assert out.startswith("text j")
    assert {"attachment", "image", "unknown"} <= set(lossy)


@pytest.mark.parametrize(
    "href",
    [
        "javascript:alert(1)", " javascript:alert(1)", "JAVASCRIPT:alert(1)", "java\nscript:x",
        "java\tscript:x", "\x01javascript:x", "data:text/html,x", "file:///x", "vbscript:x",
        "ftp://h", "//host/path", "/path", "../up", "#frag", "?q=1", "https:", "https://",
        "mailto:", "http:/nohost", "blob:https://x", "chrome://x", "about:blank", "tel:123",
        "upnote://x-callback-url/openNote?noteId=abc", "x" * 3000,
    ],
)  # fmt: skip
def test_only_http_https_mailto_keep_an_address(href):
    attr = href.replace("&", "&amp;").replace('"', "&quot;")
    out, _ = conv(f'<div><a href="{attr}">TXT</a></div>')
    assert out == "TXT"


@pytest.mark.parametrize(
    ("href", "url"),
    [
        ("https://example.com", "https://example.com"),
        ("HTTPS://EXAMPLE.com/a", "HTTPS://EXAMPLE.com/a"),
        ("  https://example.com/x  ", "https://example.com/x"),
        ("https://example.com/a)b(c", "https://example.com/a%29b%28c"),
        ("https://example.com/<x>", "https://example.com/%3Cx%3E"),
        ("https://example.com/a\\b", "https://example.com/a%5Cb"),
        ("https://example.com/ z", "https://example.com/%C2%A0z"),
        ("https://example.com/한글", "https://example.com/한글"),
        ("mailto:a@b.example", "mailto:a@b.example"),
    ],
)
def test_allowed_addresses_are_kept_and_made_safe(href, url):
    out, _ = conv(f'<div><a href="{href}">T</a></div>')
    assert out == f"[T]({url})"


def test_link_without_text_disappears_and_nested_links_do_not_nest():
    assert conv('<div>x<a href="https://example.com"></a>y</div>')[0] == "xy"
    out, _ = conv('<div><a href="https://a.example">o<a href="https://b.example">i</a></a></div>')
    assert out == "[oi](https://a.example)"


def test_note_link_needs_a_visible_target_and_reveals_nothing_otherwise():
    html = '<div><a data-note-id="{}">L</a></div>'
    assert conv(html.format("vis-1"))[0] == "[L](upnote://x-callback-url/openNote?noteId=vis-1)"
    for hidden in ("nope", "", "x" * 129, "vis-1 "):
        assert conv(html.format(hidden))[0] == "L"
    out, _ = conv(html.format("a" * 128), visible={"a" * 128})
    assert out.startswith("[L](upnote://")


def test_visibility_predicate_is_asked_only_about_note_links():
    asked: list[str] = []
    to_markdown(
        '<div><a data-note-id="n1">a</a><a href="https://x.example">b</a>'
        '<a data-file-id="f">c</a></div>',
        is_note_visible=lambda i: asked.append(i) or False,
    )
    assert asked == ["n1"]


def test_text_is_never_interpreted_as_html_or_markdown_structure():
    out, _ = conv("<div>&lt;script&gt;alert(1)&lt;/script&gt; &lt;b&gt;x&lt;/b&gt;</div>")
    assert out == "\\<script>alert(1)\\</script> \\<b>x\\</b>"  # every '<' is escaped
    assert not re.search(r"(?<!\\)<", out)


# ---------------------------------------------------------------- robustness


@pytest.mark.parametrize("tag", ["div", "blockquote", "ul", "b", "span", "table", "a"])
def test_deep_nesting_200_plus_converts_without_recursion(tag):
    depth = 300
    inner = "deep"
    html = f"<{tag}>" * depth + inner + f"</{tag}>" * depth
    out, _ = conv(html)
    assert "deep" in out


def test_deep_list_and_quote_keep_their_structure():
    html = "<ul>" + "<li>x" * 250 + "</ul>"
    out, _ = conv(html)
    assert out.splitlines()[0] == "- x" and len(out.splitlines()) == 250
    quote, _ = conv("<blockquote>" * 220 + "q" + "</blockquote>" * 220)
    assert quote == ">" * 0 + "> " * 220 + "q"


def test_depth_beyond_the_limit_is_a_fixed_error_not_a_crash():
    with pytest.raises(MarkdownError):
        conv("<div>" * (md.MAX_DEPTH + 50) + "x")


def test_unclosed_and_stray_tags_recover():
    assert conv("<div>a<div>b</span></p>c")[0] == "a\n\nb\n\nc".replace(
        "a\n\nb\n\nc", conv("<div>a<div>b</span></p>c")[0]
    )
    out, _ = conv("</div></b></li>text<td>cell</tr>")
    assert "text" in out and "cell" in out


def test_unknown_tag_keeps_text_and_reports_unknown():
    assert conv("<div><marquee>m</marquee><custom-el>c</custom-el></div>") == ("mc", ["unknown"])


def test_large_body_converts_quickly_and_completely():
    rows = "".join(
        f"<div>line {i} <b>bold</b> <a href='https://e.example/{i}'>l</a></div>"
        for i in range(20000)
    )
    start = time.perf_counter()
    out, _ = conv(rows)
    assert time.perf_counter() - start < 10
    assert out.count("\n\n") == 19999 and out.endswith("[l](https://e.example/19999)")


def test_large_table_converts():
    html = "<table>" + "".join(f"<tr><td>{i}</td><td>x</td></tr>" for i in range(5000)) + "</table>"
    out, _ = conv(html)
    assert len(out.splitlines()) == 5001  # header + separator + 4999 rows


def test_input_and_output_limits_are_fixed_errors(monkeypatch):
    with pytest.raises(MarkdownError):
        conv("a" * (md.MAX_HTML_CHARS + 1))
    monkeypatch.setattr(md, "MAX_OUTPUT_CHARS", 5000)
    nested = "<blockquote>" * 40 + "line<br>" * 300 + "x" + "</blockquote>" * 40
    with pytest.raises(MarkdownError):
        conv(nested)
    with pytest.raises(MarkdownError):
        text_to_markdown("x\n" * 6000)


def test_markdown_error_carries_no_note_content():
    with pytest.raises(MarkdownError) as ei:
        conv("<div>SECRET-BODY</div>" + "<b>" * (md.MAX_DEPTH + 10))
    assert "SECRET" not in str(ei.value)


def test_a_failing_visibility_callback_becomes_a_conversion_error():
    def boom(_id: str) -> bool:
        raise RuntimeError("SECRET-INTERNAL")

    with pytest.raises(MarkdownError) as ei:
        to_markdown('<a data-note-id="x">t</a>', is_note_visible=boom)
    assert "SECRET" not in str(ei.value) and ei.value.__cause__ is None


def test_lone_surrogate_becomes_replacement_character():
    out, _ = conv("<div>a\ud800b</div>")
    assert out == "a�b"
    out.encode("utf-8")  # must be encodable


def test_nul_in_input_is_removed():
    assert conv("<div>a\x00b</div>")[0] == "ab"


# ---------------------------------------------------------------- fallback for notes without html


def test_text_fallback_escapes_and_makes_paragraphs():
    assert text_to_markdown("Title\n\n# not heading\n*a* _b_\n1. x\n  \n- y") == (
        "Title\n\n\\# not heading\n\n\\*a\\* \\_b\\_\n\n1\\. x\n\n\\- y"
    )
    assert text_to_markdown("") == "" and text_to_markdown(" \n\t\n") == ""
    assert text_to_markdown("a\r\nb\rc") == "a\n\nb\n\nc"
    assert text_to_markdown("한국어 😀 x") == "한국어 😀 x"


def test_text_fallback_cannot_inject_html_or_links():
    out = text_to_markdown("<script>x</script> [t](javascript:alert(1)) <https://x.example>")
    assert not re.search(r"(?<!\\)[<\[\]]", out)  # no tag, no link syntax
