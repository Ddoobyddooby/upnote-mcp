"""get_note(format="markdown") over a REAL stdio subprocess and a synthetic database (M-01).

The synthetic database never holds real data. Visible notes get invented HTML; every id the
policy hides is linked from it, and none may surface in any form.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.fixtures.synthetic_db import (
    ALLOWED_NONE,
    ALLOWED_OPEN,
    DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    OPEN_SPACE_NAME,
    build_synthetic_db,
)
from tests.integration.conftest import StdioSession, _env
from upnote_mcp import markdown as md

RICH_ID, LONG_ID, DEEP_ID = "n-both-open", "n-long", "n-uncat"
SECRETS = ["SECRET-TOKEN-7", "SECRET-IMG-7", "SECRET-SCRIPT-7", "/Users/synthetic/secret.txt"]


def _rich_html(visible_link: str, hidden_ids: list[str]) -> str:
    hidden = "".join(
        f'<li><a data-note-id="{i}" href="upnote://x">link-{i}</a></li>' for i in hidden_ids
    )
    return (
        "<h2>회의록 정리</h2>"
        "<div>한국어 <b>굵게</b> <i>기울임</i> <s>취소</s> <code>code</code></div>"
        f'<div><a data-note-id="{visible_link}">visible link</a> '
        '<a href="https://example.com/p?q=1">web</a> <a href="javascript:alert(1)">js</a> '
        '<a href="file:///Users/synthetic/secret.txt">f</a></div>'
        f"<ul>{hidden}</ul>"
        '<ul><li data-checked="true">done</li><li data-checked="false">open</li></ul>'
        "<blockquote>quote</blockquote>"
        '<pre data-code-language="python">print(1)</pre>'
        '<div><img src="https://img.example/SECRET-IMG-7.png"></div>'
        '<div><a data-file-id="F1" href="https://files.example/SECRET-TOKEN-7">doc.pdf</a></div>'
        "<script>SECRET-SCRIPT-7</script>"
        "<table><tr><th>h</th></tr><tr><td>c</td></tr></table>"
    )


def _inject(path: Path, hidden_ids: list[str], visible_link: str) -> None:
    con = sqlite3.connect(path)
    con.execute(
        "UPDATE notes SET html = ? WHERE id = ?", (_rich_html(visible_link, hidden_ids), RICH_ID)
    )
    long_html = "".join(f"<div>paragraph {i} <b>bold</b> 한국어</div>" for i in range(3000))
    con.execute("UPDATE notes SET html = ? WHERE id = ?", (long_html, LONG_ID))
    con.execute(
        "UPDATE notes SET html = ? WHERE id = ?",
        ("<div>" * 250 + "deep 250" + "</div>" * 250, DEEP_ID),
    )
    for hid in hidden_ids:  # hidden notes carry html with a marker too: it must never be read
        con.execute(
            "UPDATE notes SET html = ? WHERE id = ?", (f"<div>SECRET-HIDDEN-{hid}</div>", hid)
        )
    con.commit()
    con.close()


@pytest.fixture(scope="module")
def dbs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("md")
    base = build_synthetic_db(root / "base.sqlite3")
    mod = root / "mod.sqlite3"
    shutil.copy(base, mod)
    hidden = sorted(DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE])
    _inject(mod, hidden, "n-uncat")
    return {"base": base, "mod": mod}


def _open(db: Path, spaces: str | None = None) -> Iterator[StdioSession]:
    s = StdioSession(_env(db, spaces))
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def session(dbs) -> Iterator[StdioSession]:
    yield from _open(dbs["mod"])


def md_note(s: StdioSession, note_id: str, **extra):
    return s.call("get_note", {"note_id": note_id, "format": "markdown", **extra})


def test_markdown_of_a_rich_note_over_stdio(session: StdioSession):
    err, body, text = md_note(session, RICH_ID)
    assert not err and body["contentFormat"] == "markdown" and body["version"].startswith("v1m.")
    out = body["content"]
    assert out.startswith("## 회의록 정리\n\n한국어 **굵게** *기울임* ~~취소~~ `code`")
    assert "[visible link](upnote://x-callback-url/openNote?noteId=n-uncat)" in out
    assert "[web](https://example.com/p?q=1)" in out and "- [x] done\n- [ ] open" in out
    assert "> quote" in out and "```python\nprint(1)\n```" in out and "| h |\n| --- |\n| c |" in out
    assert "[이미지]" in out and "[첨부: doc.pdf]" in out
    assert body["lossy"] == ["attachment", "image", "unknown"]
    for secret in SECRETS:
        assert secret not in text
    for bad in ("javascript:", "file:", "<script", "<div", "<a ", "data-note-id", 'upnote://x"'):
        assert bad not in out


@pytest.mark.parametrize("spaces", [None, OPEN_SPACE_NAME])
def test_hidden_notes_never_surface_in_links_or_reads(dbs, spaces):
    key = ALLOWED_NONE if spaces is None else ALLOWED_OPEN
    visible = DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[key]
    hidden = sorted(DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[key])
    mod = dbs["mod"].with_name(f"links-{bool(spaces)}.sqlite3")
    shutil.copy(dbs["base"], mod)
    _inject(mod, sorted(DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE]), "n-uncat")
    s = StdioSession(_env(mod, spaces))
    try:
        # the same html links every note id the default policy hides; with the allow-list some
        # of those are visible again, and only those may turn into an openNote address
        _err, body, _text = md_note(s, RICH_ID)
        revealed = {
            i
            for i in DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE]
            if f"noteId={i})" in body["content"]
        }
        assert revealed == (visible & set(DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE]))
        missing = s.call("get_note", {"note_id": "no-such-note", "format": "markdown"})
        for hid in hidden:
            got = s.call("get_note", {"note_id": hid, "format": "markdown"})
            assert got[0] and got[1] == missing[1]  # same code and message as a missing id
            assert f"SECRET-HIDDEN-{hid}" not in s.wire and hid not in got[2]
    finally:
        stderr = s.close()
    for hid in hidden:
        assert f"noteId={hid})" not in s.wire and f"SECRET-HIDDEN-{hid}" not in stderr
    s.assert_wire_is_json_rpc()


def test_plain_is_byte_identical_whatever_the_html_holds(dbs):
    outs = []
    for key in ("base", "mod"):
        s = StdioSession(_env(dbs[key], None))
        try:
            outs.append(
                [s.call("get_note", {"note_id": i})[2] for i in (RICH_ID, LONG_ID, DEEP_ID)]
            )
            outs.append(s.call("get_note", {"note_id": RICH_ID, "format": "plain"})[2])
        finally:
            s.close()
    assert outs[0] == outs[2] and outs[1] == outs[3]
    assert json.loads(outs[0][0])["contentFormat"] == "plain" and "lossy" not in outs[0][0]


def test_long_note_pages_through_the_markdown_with_one_version(session: StdioSession):
    first = md_note(session, LONG_ID)[1]
    assert first["hasMore"] and first["length"] <= 10_000
    pieces, token, nxt = [first["content"]], first["version"], first["nextOffset"]
    while nxt is not None:
        err, page, text = md_note(session, LONG_ID, offset=nxt, version=token)
        assert not err and page["version"] == token and len(text.encode()) <= 64 * 1024
        pieces.append(page["content"])
        nxt = page["nextOffset"]
    full = "".join(pieces)
    assert len(full) == first["totalLength"] and full.count("\n\n") == 2999
    assert full.startswith("paragraph 0 **bold** 한국어\n\nparagraph 1") and full.endswith("한국어")
    plain = session.call("get_note", {"note_id": LONG_ID})[1]
    err, body, _ = session.call("get_note", {"note_id": LONG_ID, "offset": 10, "version": token})
    assert err and body["code"] == "note_changed"  # a markdown version never continues plain
    assert plain["version"] != token


def test_deep_nesting_converts_and_too_deep_is_a_fixed_error(dbs, tmp_path: Path):
    s = StdioSession(_env(dbs["mod"], None))
    try:
        assert md_note(s, DEEP_ID)[1]["content"] == "deep 250"
    finally:
        s.close()
    deeper = tmp_path / "deeper.sqlite3"
    shutil.copy(dbs["mod"], deeper)
    con = sqlite3.connect(deeper)
    con.execute(
        "UPDATE notes SET html = ? WHERE id = ?",
        ("<div>SECRET-BODY</div>" + "<div>" * (md.MAX_DEPTH + 20), DEEP_ID),
    )
    con.commit()
    con.close()
    s = StdioSession(_env(deeper, None))
    try:
        err, body, text = md_note(s, DEEP_ID)
        assert err and body == {
            "code": "conversion_failed",
            "message": "The note could not be converted to Markdown. Use format 'plain'.",
        }
        assert "SECRET" not in text and not s.call("get_note", {"note_id": DEEP_ID})[0]
    finally:
        stderr = s.close()
    assert "SECRET" not in stderr


def test_null_html_falls_back_to_text(dbs, tmp_path: Path):
    db = tmp_path / "null.sqlite3"
    shutil.copy(dbs["base"], db)
    con = sqlite3.connect(db)
    con.execute("UPDATE notes SET html = NULL WHERE id = ?", (RICH_ID,))
    con.commit()
    con.close()
    s = StdioSession(_env(db, None))
    try:
        body = md_note(s, RICH_ID)[1]
    finally:
        s.close()
    assert body["content"] == "한국어 키워드 검색 본문" and body["lossy"] == ["fallback"]


def test_tools_list_documents_format_and_keeps_read_only_annotations(session: StdioSession):
    tools = {t["name"]: t for t in session.rpc("tools/list")["result"]["tools"]}
    props = tools["get_note"]["inputSchema"]["properties"]
    assert (
        props["format"]["enum"] == ["plain", "markdown"] and props["format"]["default"] == "plain"
    )
    assert tools["get_note"]["annotations"]["readOnlyHint"] is True
    for name, tool in tools.items():
        if name != "get_note":
            assert "format" not in tool["inputSchema"].get("properties", {})


def test_invalid_format_is_rejected_without_echo(session: StdioSession):
    for bad in ("Markdown", "html", "", 7, None, ["markdown"]):
        err, body, text = session.call("get_note", {"note_id": RICH_ID, "format": bad})
        assert err and body["code"] == "invalid_argument" and "format" in body["message"]
        assert "Markdown" not in body["message"].replace("'markdown'", "")


def test_tools_list_output_schema_shows_the_optional_lossy_field(session: StdioSession):
    tools = {t["name"]: t for t in session.rpc("tools/list")["result"]["tools"]}
    schema = tools["get_note"]["outputSchema"]
    assert "lossy" in schema["properties"] and "lossy" not in schema.get("required", [])
    plain = session.rpc("tools/call", {"name": "get_note", "arguments": {"note_id": RICH_ID}})
    assert "lossy" not in plain["result"]["structuredContent"]
    marked = session.rpc(
        "tools/call", {"name": "get_note", "arguments": {"note_id": RICH_ID, "format": "markdown"}}
    )
    assert "lossy" in marked["result"]["structuredContent"]
