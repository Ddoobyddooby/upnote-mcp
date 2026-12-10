"""get_note(format="markdown") at the service and tool layer (M-01, AC-15). In-memory source."""

from __future__ import annotations

import json

import pytest
from mcp.client.client import Client

from tests.fakes import FakeSource, note
from upnote_mcp import markdown as md
from upnote_mcp.server import create_server
from upnote_mcp.service import MAX_RESPONSE_BYTES, NoteService, ServiceError

HTML = "<h2>Title</h2><div>Body <b>bold</b></div><ul><li>a</li></ul>"
MARKDOWN = "## Title\n\nBody **bold**\n\n- a"
PLAIN_KEYS = [
    "id", "title", "content", "contentFormat", "offset", "length", "totalLength", "hasMore",
    "nextOffset", "forcedSplit", "version", "notebookIds", "tags", "createdAt", "updatedAt",
]  # fmt: skip


def make(html: str | None = HTML, text: str = "Title\nBody bold\na", hidden=None):
    src = FakeSource([note("n1", "Title", text=text)], hidden)
    if html is not None:
        src.html["n1"] = html
    return NoteService(src), src


def err(fn, *a, **kw) -> ServiceError:
    with pytest.raises(ServiceError) as ei:
        fn(*a, **kw)
    return ei.value


def read_all(svc: NoteService, limit: int, **kw) -> list:
    first = svc.get_note("n1", 0, limit, None, **kw)
    out, nxt = [first], first.nextOffset
    while nxt is not None:
        out.append(svc.get_note("n1", nxt, limit, first.version, **kw))
        nxt = out[-1].nextOffset
    return out


# ------------------------------------------------------------------ plain stays as it was


def test_plain_is_the_default_and_its_response_has_no_new_field():
    svc, src = make()
    default = svc.get_note("n1")
    explicit = svc.get_note("n1", format="plain")
    assert default == explicit
    assert list(default.model_dump()) == PLAIN_KEYS
    assert default.contentFormat == "plain" and default.content == "Title\nBody bold\na"
    assert default.version.startswith("v1.") and not default.version.startswith("v1m")
    assert default.model_dump_json() == explicit.model_dump_json()


def test_plain_never_reads_the_html_column():
    svc, src = make()
    svc.get_note("n1")
    svc.get_note("n1", format="plain")
    assert not [c for c in src.calls if c[0] == "html"]


# ------------------------------------------------------------------ markdown response


def test_markdown_response_shape_content_and_version():
    svc, src = make()
    d = svc.get_note("n1", format="markdown")
    assert list(d.model_dump()) == [*PLAIN_KEYS, "lossy"]
    assert d.contentFormat == "markdown" and d.content == MARKDOWN and d.lossy == []
    assert d.length == d.totalLength == len(MARKDOWN) and not d.hasMore and d.nextOffset is None
    assert d.version.startswith("v1m.")
    assert d.version != svc.get_note("n1").version
    assert [c for c in src.calls if c[0] == "html"] == [("html", "n1")]  # read once


def test_markdown_reports_lossy_formatting():
    svc, _ = make('<div style="text-align:center"><span class="shine-text-red">x</span></div>')
    assert svc.get_note("n1", format="markdown").lossy == ["align", "color"]


def test_markdown_is_deterministic_and_token_is_stable_across_calls():
    svc, _ = make()
    a, b = svc.get_note("n1", format="markdown"), svc.get_note("n1", format="markdown")
    assert a == b


@pytest.mark.parametrize(
    "bad", ["Markdown", "MARKDOWN", "html", "md", "", " markdown", None, 1, True]
)
def test_other_format_values_are_invalid_argument_and_read_nothing(bad):
    svc, src = make()
    e = err(svc.get_note, "n1", format=bad)
    assert e.code == "invalid_argument"
    assert not src.calls


# ------------------------------------------------------------------ hidden notes


def test_hidden_note_is_not_found_in_both_formats_and_html_is_not_read():
    svc, src = make(hidden=[note("prot", "Locked", text="Locked")])
    src.html["prot"] = "<div>SECRET-BODY</div>"
    for fmt in ("plain", "markdown"):
        hidden = err(svc.get_note, "prot", format=fmt)
        missing = err(svc.get_note, "nope", format=fmt)
        assert (hidden.code, hidden.message) == (missing.code, missing.message)
        assert hidden.code == "not_found" and "SECRET" not in hidden.message
    assert not [c for c in src.calls if c[0] == "html"]


def test_note_links_follow_the_same_visibility_as_get_note():
    svc, src = make(
        '<div><a data-note-id="n2">vis</a> <a data-note-id="prot-id">hid</a>'
        ' <a data-note-id="gone">missing</a></div>',
        hidden=[note("prot-id", "P")],
    )
    src.visible.append(note("n2", "Two"))
    out = svc.get_note("n1", format="markdown").content
    assert out == "[vis](upnote://x-callback-url/openNote?noteId=n2) hid missing"
    assert "prot-id" not in out and "gone" not in out


def test_version_changes_when_a_link_target_becomes_hidden():
    html = '<div><a data-note-id="n2">L</a></div>'
    svc, src = make(html)
    n2 = note("n2", "Two")
    src.visible.append(n2)
    before = svc.get_note("n1", format="markdown")
    src.visible.remove(n2)
    src.hidden.append(n2)
    after = svc.get_note("n1", format="markdown")
    assert before.content != after.content and before.version != after.version
    assert err(svc.get_note, "n1", 0, 10_000, before.version, "markdown").code == "note_changed"


# ------------------------------------------------------------------ chunking and version


def test_chunks_reassemble_to_the_markdown_and_count_markdown_characters():
    html = "".join(f"<div>p{i} <b>b{i}</b></div>" for i in range(60))
    svc, _ = make(html)
    full = svc.get_note("n1", format="markdown")
    chunks = read_all(svc, 40, format="markdown")
    assert len(chunks) > 5
    assert "".join(c.content for c in chunks) == full.content
    assert all(c.length <= 40 and c.totalLength == len(full.content) for c in chunks)
    assert [c.offset for c in chunks][1:] == [c.nextOffset for c in chunks][:-1]
    assert {c.version for c in chunks} == {full.version}
    assert all(c.lossy == full.lossy and c.contentFormat == "markdown" for c in chunks)


def test_chunks_do_not_split_a_grapheme():
    family = "\U0001f468\u200d\U0001f469\u200d\U0001f467"  # one cluster, five code points
    svc, _ = make(f"<div>aaaaaa{family}b</div>")
    chunks = read_all(svc, 8, format="markdown")
    assert [c.content for c in chunks] == ["aaaaaa", f"{family}b"]
    assert not any(c.forcedSplit for c in chunks)


def test_offset_is_checked_against_the_markdown_length():
    svc, _ = make("<div>abc</div>", text="a much longer plain text than the markdown is")
    token = svc.get_note("n1", format="markdown").version
    assert svc.get_note("n1", 3, 10, token, "markdown").content == ""
    assert err(svc.get_note, "n1", 4, 10, token, "markdown").code == "invalid_argument"


def test_markdown_offset_needs_a_version_like_plain():
    svc, _ = make()
    assert err(svc.get_note, "n1", 5, 10, None, "markdown").code == "invalid_argument"


def test_mixing_formats_while_continuing_gives_note_changed():
    svc, _ = make("".join(f"<div>line {i}</div>" for i in range(50)), text="x" * 400)
    plain = svc.get_note("n1", 0, 20)
    markdown = svc.get_note("n1", 0, 20, format="markdown")
    assert plain.version != markdown.version
    assert err(svc.get_note, "n1", 20, 20, plain.version, "markdown").code == "note_changed"
    assert err(svc.get_note, "n1", 20, 20, markdown.version, "plain").code == "note_changed"
    assert svc.get_note("n1", 20, 20, markdown.version, "markdown").offset == 20


def test_version_changes_when_only_the_html_changes():
    svc, src = make("<div>one</div>")
    first = svc.get_note("n1", format="markdown")
    src.html["n1"] = "<div>two</div>"
    assert svc.get_note("n1", format="markdown").version != first.version


# ------------------------------------------------------------------ fallback and errors


@pytest.mark.parametrize("html", [None, "", " \n\t "])
def test_null_or_blank_html_falls_back_to_escaped_text(html):
    svc, _ = make(html, text="Title\n# not *heading*\n1. x")
    d = svc.get_note("n1", format="markdown")
    assert d.content == "Title\n\n\\# not \\*heading\\*\n\n1\\. x"
    assert d.lossy == ["fallback"] and d.contentFormat == "markdown"


def test_empty_markdown_and_empty_note_are_valid():
    svc, _ = make("<div><br></div>", text="")
    d = svc.get_note("n1", format="markdown")
    assert d.content == "" and d.totalLength == 0 and not d.hasMore and d.lossy == []


def test_conversion_failure_is_one_fixed_error_without_content():
    deep = "<div>SECRET-BODY</div>" + "<div>" * (md.MAX_DEPTH + 5)
    svc, _ = make(deep)
    e = err(svc.get_note, "n1", format="markdown")
    assert e.code == "conversion_failed"
    assert e.message == "The note could not be converted to Markdown. Use format 'plain'."
    assert svc.get_note("n1").content  # plain still works for the same note


def test_markdown_response_respects_the_size_cap_even_when_escaping_doubles_it():
    svc, _ = make("<div>" + "\\" * 12_000 + "</div>")
    d = svc.get_note("n1", format="markdown")
    assert d.length <= 10_000 and len(d.model_dump_json().encode()) <= MAX_RESPONSE_BYTES
    assert d.hasMore and d.length > 0


# ------------------------------------------------------------------ through the MCP tool layer


async def _call(src: FakeSource, args: dict):
    async with Client(create_server(src)) as c:
        return await c.call_tool("get_note", args)


@pytest.mark.anyio
async def test_tool_returns_markdown_and_lossy_in_structured_content():
    _, src = make()
    r = await _call(src, {"note_id": "n1", "format": "markdown"})
    assert not r.is_error
    s = r.structured_content
    assert s["contentFormat"] == "markdown" and s["content"] == MARKDOWN and s["lossy"] == []
    assert json.loads(r.content[0].text)["lossy"] == []


@pytest.mark.anyio
async def test_tool_plain_response_is_unchanged():
    _, src = make()
    a = await _call(src, {"note_id": "n1"})
    b = await _call(src, {"note_id": "n1", "format": "plain"})
    assert a.structured_content == b.structured_content
    assert list(a.structured_content) == PLAIN_KEYS and a.content[0].text == b.content[0].text


@pytest.mark.anyio
@pytest.mark.parametrize("bad", ["Markdown", "html", "", 1, None, ["markdown"]])
async def test_tool_rejects_other_formats_without_echoing_them(bad):
    _, src = make()
    r = await _call(src, {"note_id": "n1", "format": bad})
    assert r.is_error
    body = json.loads(r.content[0].text[r.content[0].text.index("{") :])
    assert body["code"] == "invalid_argument" and "format" in body["message"]
    assert not src.calls


@pytest.mark.anyio
async def test_tool_input_schema_lists_the_two_formats_with_plain_default():
    async with Client(create_server(make()[1])) as c:
        tool = next(t for t in (await c.list_tools()).tools if t.name == "get_note")
    fmt = tool.input_schema["properties"]["format"]
    assert fmt["enum"] == ["plain", "markdown"] and fmt["default"] == "plain"
    assert "format" not in tool.input_schema.get("required", [])
    assert "markdown" in tool.description and "lossy" in tool.description


@pytest.mark.anyio
async def test_output_schema_declares_lossy_as_an_optional_field():
    async with Client(create_server(make()[1])) as c:
        tool = next(t for t in (await c.list_tools()).tools if t.name == "get_note")
    schema = tool.output_schema
    assert "lossy" in schema["properties"] and "lossy" not in schema.get("required", [])
    assert "contentFormat" in schema["required"] or "contentFormat" in schema["properties"]
    # the other fields are exactly the ones a plain response carries
    assert [k for k in schema["properties"] if k != "lossy"] == PLAIN_KEYS


def test_plain_serialization_omits_lossy_and_markdown_keeps_it_last():
    svc, _ = make()
    plain, md_ = svc.get_note("n1"), svc.get_note("n1", format="markdown")
    assert plain.lossy is None and "lossy" not in json.loads(plain.model_dump_json())
    assert "lossy" not in plain.model_dump() and "lossy" not in plain.model_dump(mode="json")
    assert list(json.loads(md_.model_dump_json()))[-1] == "lossy"
    assert md_.lossy == []  # an empty list is still reported, only None is omitted
