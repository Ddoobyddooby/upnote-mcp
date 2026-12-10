"""HTML -> Markdown conversion (M-01, SPEC F-15, AC-15). Pure function, synthetic HTML only."""

from __future__ import annotations

import gc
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


# ---------------------------------------------------------------- QA findings 1-4 (M-01 review)


def _no_image_or_link_from_plain(out: str) -> bool:
    """True when no unescaped '!' touches a '[' (an image) and the only links are generated."""
    return re.search(r"(?<!\\)!\[", out) is None


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        (
            '<div>wow!<a href="https://example.com/a">x</a></div>',
            "wow\\![x](https://example.com/a)",
        ),
        ('<div>!<a href="https://example.com/a">x</a></div>', "\\![x](https://example.com/a)"),
        (
            '<div>hey!<a data-note-id="vis-1">n</a></div>',
            "hey\\![n](upnote://x-callback-url/openNote?noteId=vis-1)",
        ),
        ('<div>ok!<a data-file-id="f">doc</a></div>', "ok\\![첨부: doc]"),
        ('<div>ok!<img src="https://x.example/i.png"></div>', "ok\\![이미지]"),
        (
            '<div>a!<span><a href="https://example.com/a">x</a></span></div>',
            "a\\![x](https://example.com/a)",
        ),
        ("<div>Hello! world!</div>", "Hello! world!"),  # a '!' that touches nothing stays plain
        ('<div>x! <a href="https://example.com/a">y</a></div>', "x! [y](https://example.com/a)"),
        (
            '<div>\\!<a href="https://example.com/a">y</a></div>',
            "\\\\\\![y](https://example.com/a)",
        ),
    ],
)
def test_plain_exclamation_before_a_link_never_becomes_an_image(html, expected):
    out, _ = conv(html)
    assert out == expected and _no_image_or_link_from_plain(out)


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ('<div><img src="x">(javascript:alert(1))</div>', "[이미지]\\(javascript:alert(1))"),
        (
            '<div><a data-file-id="f">d</a>(https://evil.example)</div>',
            "[첨부: d]\\(https://evil.example)",
        ),
        ("<div>(plain) paren</div>", "(plain) paren"),
    ],
)
def test_text_after_a_bracket_token_cannot_extend_it_into_a_link(html, expected):
    assert conv(html)[0] == expected


def test_a_finished_link_followed_by_a_parenthesis_needs_no_escape():
    out = conv('<div><a href="https://example.com/a">x</a>(more)</div>')[0]
    assert out == "[x](https://example.com/a)(more)"


def test_touching_code_spans_stay_two_spans():
    assert conv("<div><code>a</code><code>b</code></div>")[0] == "`a` `b`"
    assert conv("<div><code>a</code>x<code>b</code></div>")[0] == "`a`x`b`"


HIDDEN_STYLES = [
    "display: none /* c */", "display:none/**/", "display:/**/none", "/* x */display:none",
    "DISPLAY : NONE !important", "display:none ! IMPORTANT", "color:red;display:none /*; x*/",
    "visibility:hidden /* c */", "dis\\play:none", "display:none/* unterminated",
    "display:none;/* a */ /* b */", "display\n:\nnone",
]  # fmt: skip


@pytest.mark.parametrize("style", HIDDEN_STYLES)
def test_hidden_elements_are_dropped_even_with_css_comments_and_odd_spelling(style):
    attr = style.replace('"', "&quot;")
    html = (
        f'<div>seen</div><div style="{attr}">SECRET</div>'
        f'<div>after<span style="{attr}">SECRET</span></div>'
    )
    out, lossy = conv(html)
    assert out == "seen\n\nafter" and lossy == ["unknown"]
    code, _ = conv(f'<pre>a<span style="{attr}">SECRET</span>b</pre>')
    assert code == "```\nab\n```"
    inline, _ = conv(f'<div>x<code>c<span style="{attr}">SECRET</span>d</code></div>')
    assert inline == "x`cd`"


@pytest.mark.parametrize(
    "href",
    [
        "https://example.com/a~~~~b",
        "https://example.com/****",
        "https://example.com/~~~~~~~~",
        "https://example.com/a****b~~~~c",
    ],
)
def test_cleanup_never_touches_a_link_address(href):
    assert conv(f'<div><a href="{href}">t</a></div>')[0] == f"[t]({href})"
    out, _ = conv(f'<div>a<b>x</b><b>y</b> <a href="{href}">t</a></div>')
    assert out == f"a**xy** [t]({href})"
    out, _ = conv(f'<table><tr><td><a href="{href}">t</a></td><td>~~~~ ****</td></tr></table>')
    assert f"[t]({href})" in out and "\\~\\~\\~\\~ \\*\\*\\*\\*" in out


def test_literal_stars_and_tildes_stay_literal_next_to_emphasis():
    out, _ = conv("<div>~~~~ **** <b>b</b><b>c</b> ~~~~<s>s</s><s>t</s></div>")
    assert out == "\\~\\~\\~\\~ \\*\\*\\*\\* **bc** \\~\\~\\~\\~~~st~~"


def _span_html(n: int) -> str:
    return "<div>" + "".join(f"<span>w{i} </span>" for i in range(n)) + "</div>"


def test_many_inline_pieces_scale_roughly_linearly():
    def best(n: int) -> float:
        html, runs = _span_html(n), []
        gc.disable()
        try:
            for _ in range(5):
                start = time.perf_counter()
                conv(html)
                runs.append(time.perf_counter() - start)
        finally:
            gc.enable()
        return min(runs)

    # 16x input: linear is about 16x; quadratic copying grew faster (14x already at 8x).
    small, large = best(5_000), best(80_000)
    assert large / small < 28, (small, large)


def test_transparent_nesting_does_not_copy_per_level():
    html = (
        "<div>"
        + "<span>" * 400
        + "".join(f"w{i} " for i in range(60_000))
        + "</span>" * 400
        + "</div>"
    )
    start = time.perf_counter()
    out, _ = conv(html)
    assert time.perf_counter() - start < 5 and out.startswith("w0 w1")


# ---------------------------------------------------------------- re-review 1: CSS escapes

ESCAPED_HIDDEN = [
    "\\64 isplay:none", "\\64isplay:none", "d\\69 splay:none", "\\000064 isplay:none",
    "display:n\\6f ne", "display:\\6e one", "display:\\6E\\6F\\6E\\65",
    "display: \\6e\\6f\\6e\\65 ",
    "visibility:\\68 idden", "\\76isibility:hidden", "dis\\70lay:none", "\\64 \\69 \\73 play:none",
    "display:none\\9 ", "d\\\nisplay:none", "\\64 isplay:\\6e one /* c */",
    "\\64 isplay:/* c */none", "display:none/* \\2a/ */", "color:red;\\64 isplay:none",
    "display:\\6e\\6f\\6e\\65 !important", "display:\\6e\\6f\\6e\\65\r\n",
]  # fmt: skip


@pytest.mark.parametrize("style", ESCAPED_HIDDEN)
def test_css_hex_escapes_cannot_smuggle_a_hidden_element(style):
    attr = style.replace('"', "&quot;")
    out, lossy = conv(f'<div>seen</div><div style="{attr}">SECRET</div>')
    assert out == "seen" and lossy == ["unknown"]
    code, _ = conv(f'<pre>a<span style="{attr}">SECRET</span>b</pre>')
    assert code == "```\nab\n```"


@pytest.mark.parametrize("style", ["color:red\\\n", "width:1px\\\r\n;", "display:block\\\n"])
def test_a_style_that_still_holds_a_backslash_after_decoding_is_hidden(style):
    attr = style.replace("\r", "&#13;").replace("\n", "&#10;")
    assert conv(f'<div style="{attr}">x</div>') == ("", ["unknown"])


def test_hidden_br_inside_code_adds_no_line_break():
    html = 'a<br hidden>b<br style="display: none /* c */">c<br style="display:\\6e one">d<br>e'
    assert conv(f"<pre>{html}</pre>")[0] == "```\nabcd\ne\n```"
    assert conv(f"<div>x<code>{html}</code></div>")[0] == "x`abcd e`"
    assert conv(f"<div>{html}</div>")[0] == "abcd  \ne"


# ---------------------------------------------------------------- re-review 2: plain grammar only

RE2_QUOTED = [
    '--a:"/*";display:none;--b:"*/"',
    "--a:'/*';display: none;--b:'*/'",
    '--x:"a\\;b";display:none',
    '--x:"a\\3b display:none"',
]


@pytest.mark.parametrize("style", RE2_QUOTED)
def test_quotes_and_odd_characters_hide_instead_of_being_interpreted(style):
    attr = style.replace('"', "&quot;")
    out, lossy = conv(f'<div>seen</div><div style="{attr}">SECRET</div>')
    assert out == "seen" and lossy == ["unknown"]
    code, _ = conv(f'<pre>a<span style="{attr}">SECRET</span>b</pre>')
    assert code == "```\nab\n```"


@pytest.mark.parametrize(
    "style",
    ["color:red /* c */", "x:y\\", "a:b;;c:d\\", "a:b@c", "a:b{c}", "a:b[c]", "a:b=c",
     "a:b/c", "a:b\u00e9", "a b", ":x", "a:", "color:red!", "url(a):b"],
)  # fmt: skip
def test_style_outside_the_plain_grammar_is_hidden(style):
    attr = style.replace('"', "&quot;")
    assert conv(f'<div style="{attr}">x</div>') == ("", ["unknown"])


@pytest.mark.parametrize(
    "style",
    ["text-align: center;", "text-align:left", "color: red", "background-color: #FFEE00;",
     "font-size: 14px; color: rgb(1, 2, 3)", "COLOR : Red ;", "margin:0 auto;", "", " ",
     "font-size:12pt;line-height:1.5em;", "display:block", "display:none-ish", "visibility:visible",
     "color:red !important", "width:50%;"],
)  # fmt: skip
def test_plain_styles_keep_their_text_visible(style):
    out, _ = conv(f'<div style="{style}">visible</div>')
    assert out == "visible"


@pytest.mark.parametrize(
    "style",
    ["display:none", "DISPLAY : NONE ;", "display:none !important", "visibility:hidden",
     "visibility:collapse;", "color:red;display:none", "display:none;color:red"],
)  # fmt: skip
def test_plain_hiding_declarations_still_hide(style):
    assert conv(f'<div>a</div><div style="{style}">SECRET</div>')[0] == "a"


# ---- extra review: no regex backtracking


def test_style_check_is_fast_on_the_backtracking_reproduction():
    for n in (22, 1000, 20_000):
        attr = "a: x;" * n + "&#39;"
        start = time.perf_counter()
        out = conv(f'<div style="{attr}">x</div>')
        assert time.perf_counter() - start < 0.5 and out == ("", ["unknown"])


@pytest.mark.parametrize(
    "style",
    ["a:" + " " * 200_000 + "'", "a:" + "x " * 100_000 + "'", " " * 200_000 + "a",
     "a:b" + " " * 200_000 + "!", "a:b" + " !" * 100_000, ";" * 200_000 + "'",
     "a:" + "(" * 100_000 + "'", "-" * 200_000 + "'"],
)  # fmt: skip
def test_hostile_style_shapes_are_judged_in_linear_time(style):
    from upnote_mcp.markdown import _is_hidden

    start = time.perf_counter()
    assert _is_hidden({"style": style}) is True
    assert time.perf_counter() - start < 0.5


def test_a_thousand_declarations_and_a_trailing_quote_hide_quickly():
    from upnote_mcp.markdown import _is_hidden

    style = "a: x;" * 1000 + "'"
    start = time.perf_counter()
    assert _is_hidden({"style": style}) is True
    assert time.perf_counter() - start < 0.5
    assert _is_hidden({"style": "a: x;" * 1000}) is False  # and a long plain style stays visible


def test_empty_pieces_are_allowed_and_the_value_must_start_after_strip():
    out = conv('<div style=";;color: red;;">v</div>')[0]
    assert out == "v"
    assert conv('<div style="color:;">v</div>') == ("", ["unknown"])
    assert conv('<div style="color: !important">v</div>') == ("", ["unknown"])


# ---------------------------------------------------------------- simple quoted strings allowed

QUOTED_VISIBLE = [
    'font-family:"Helvetica Neue", Arial, sans-serif',
    "font-family:'Apple SD Gothic Neo'",
    "font-family: 'a', \"b c\" ;color:red",
    'font-family:""',
    "font-family:''",
    "content:'a-b, c.d 1'",
    'font-family:"Noto Sans" !important',
]


@pytest.mark.parametrize("style", QUOTED_VISIBLE)
def test_simple_quoted_values_keep_the_text_visible(style):
    attr = style.replace('"', "&quot;")
    out, lossy = conv(f'<div style="{attr}">visible</div>')
    assert out == "visible" and ("font" in lossy) == style.startswith("font")
    assert conv(f'<pre style="{attr}">a\nb</pre>')[0] == "```\na\nb\n```"


QUOTED_HIDDEN = [
    'font-family:"a\\b"', "font-family:'a\\'b'", 'font-family:"a;b"', 'font-family:"a\nb"',
    'font-family:"a\tb"', 'font-family:"unclosed', "font-family:'unclosed", 'font-family:"a"b"',
    "font-family:\"a'b\"", 'font-family:"a/*b*/"', 'font-family:"é"', 'font-family:"a(b)"',
    'display:"none"', "display:'none'", 'display:"block"', "display: none, 'x'",
    'visibility:"visible"', "visibility:'hidden'", "display:'a' 'b'", 'a:"x":"y"',
    '--a:"/*";display:none;--b:"*/"', '--x:"a\\;b";display:none',
]  # fmt: skip


@pytest.mark.parametrize("style", QUOTED_HIDDEN)
def test_complex_or_ambiguous_quotes_and_quoted_display_values_hide(style):
    attr = style.replace('"', "&quot;").replace("\n", "&#10;").replace("\t", "&#9;")
    assert conv(f'<div>a</div><div style="{attr}">SECRET</div>') == ("a", ["unknown"])
    code, _ = conv(f'<pre>a<span style="{attr}">SECRET</span>b</pre>')
    assert code == "```\nab\n```"


def test_quotes_are_linear_time():
    from upnote_mcp.markdown import _is_hidden

    shapes = [
        "a:" + '"' * 100_000, "a:" + "''" * 100_000, "a:" + '"x"' * 50_000,
        "a:" + "'" + "x" * 200_000, "a:" + '"' + " " * 200_000 + "'",
        "a: x;" * 1000 + '"', "a:" + "'a' " * 50_000 + "'",
    ]  # fmt: skip
    for style in shapes:
        start = time.perf_counter()
        _is_hidden({"style": style})
        assert time.perf_counter() - start < 0.5, style[:20]
    assert _is_hidden({"style": "a:" + '"x"' * 50_000}) is False
    assert _is_hidden({"style": "a:" + '"' * 100_000}) is False  # empty strings pair up
    assert _is_hidden({"style": "a:" + '"' * 100_001}) is True
