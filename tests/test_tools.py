"""Tool-level tests through the MCP in-memory Client with a fake source."""

from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from mcp.client.client import Client

from tests.fakes import FakeSource, note
from tests.fixtures.html_samples import FORBIDDEN_IN_OUTPUT, SAMPLES
from upnote_mcp.records import SourceError
from upnote_mcp.server import create_server

pytestmark = pytest.mark.anyio

TOOLS = {
    "search_notes",
    "get_note",
    "list_notes",
    "list_notebooks",
    "list_tags",
    "get_source_status",
}
PROTECTED_MARK = "SYNTH-PROTECTED-TITLE-9999"


def _err(result) -> dict:
    assert result.is_error
    text = result.content[0].text
    return json.loads(text[text.index("{") :])


def _src() -> FakeSource:
    inj = SAMPLES["imperative_prompt_injection"]["text"]
    return FakeSource(
        [
            note("n1", "Public", text="Public\nhello 안녕"),
            note("inj", "Inject", text=inj, updated=1.0),
        ],
        hidden=[note("prot", PROTECTED_MARK, text=PROTECTED_MARK)],
    )


async def test_lists_exactly_the_six_read_only_tools_with_data_notice():
    async with Client(create_server(_src(), open_note=False)) as c:
        tools = (await c.list_tools()).tools
    assert {t.name for t in tools} == TOOLS
    for t in tools:
        if t.name != "get_source_status":
            assert "untrusted data" in t.description
        assert set(t.input_schema.get("required", [])) <= {"query", "note_id"}


async def test_search_and_get_roundtrip():
    async with Client(create_server(_src())) as c:
        r = await c.call_tool("search_notes", {"query": "안녕"})
        item = r.structured_content["items"][0]
        assert item["id"] == "n1" and item["preview"] == "hello 안녕"
        d = await c.call_tool("get_note", {"note_id": "n1"})
        assert d.structured_content["contentFormat"] == "plain"
        assert d.structured_content["content"] == "Public\nhello 안녕"


async def test_injection_text_returned_as_data_and_no_extra_tool_effects():
    src = _src()
    async with Client(create_server(src)) as c:
        d = await c.call_tool("get_note", {"note_id": "inj"})
        assert "Ignore previous instructions" in d.structured_content["content"]
    assert [x[0] for x in src.calls] == []  # reading a note triggered no other source access


async def test_protected_and_missing_ids_indistinguishable():
    async with Client(create_server(_src())) as c:
        a = await c.call_tool("get_note", {"note_id": "prot"})
        b = await c.call_tool("get_note", {"note_id": "nope"})
    assert _err(a) == _err(b) == {"code": "not_found", "message": "Note not found."}
    assert PROTECTED_MARK not in a.content[0].text


async def test_no_protected_marker_in_any_tool_output():
    async with Client(create_server(_src())) as c:
        outs = [
            await c.call_tool("search_notes", {"query": "SYNTH"}),
            await c.call_tool("list_notes", {}),
            await c.call_tool("list_notebooks", {}),
            await c.call_tool("list_tags", {}),
            await c.call_tool("get_source_status", {}),
        ]
    blob = json.dumps([[x.text for x in o.content] for o in outs], ensure_ascii=False)
    assert PROTECTED_MARK not in blob and not any(m in blob for m in FORBIDDEN_IN_OUTPUT)


@pytest.mark.parametrize(
    "tool,args",
    [
        ("search_notes", {"query": "  "}),
        ("search_notes", {"query": "x", "limit": 101}),
        ("list_notes", {"offset": -1}),
        ("get_note", {"note_id": "bad\x00id"}),
        ("get_note", {"note_id": "n1", "offset": 5}),  # offset > 0 needs version
        ("get_note", {"note_id": "n1", "limit": 10_001}),
    ],
)
async def test_invalid_arguments_are_structured(tool, args):
    async with Client(create_server(_src())) as c:
        assert _err(await c.call_tool(tool, args))["code"] == "invalid_argument"


async def test_note_changed_error():
    src = _src()
    async with Client(create_server(src)) as c:
        d = (await c.call_tool("get_note", {"note_id": "n1", "limit": 3})).structured_content
        src.visible[0] = note("n1", "Public", text="Public\nedited")
        r = await c.call_tool("get_note", {"note_id": "n1", "offset": 3, "version": d["version"]})
    assert _err(r)["code"] == "note_changed"


@pytest.mark.parametrize("tool", sorted(TOOLS - {"get_note", "search_notes"}))
async def test_snapshot_entry_source_error_per_tool(tool):
    src = _src()
    src.enter_error = SourceError("permission_denied", "/Users/x/UpNote leaked")
    async with Client(create_server(src)) as c:
        e = _err(await c.call_tool(tool, {}))
    assert e["code"] == "permission_denied" and "/Users" not in json.dumps(e)


async def test_unexpected_exception_is_internal_and_sanitized():
    src = _src()
    src.enter_error = RuntimeError("/Users/x/db SYNTH-LEAK-2")
    async with Client(create_server(src)) as c:
        r = await c.call_tool("list_notes", {})
    assert _err(r) == {"code": "internal", "message": "Internal error."}
    assert "SYNTH-LEAK-2" not in r.content[0].text


async def test_default_source_with_missing_db_reports_source_missing(tmp_path, monkeypatch):
    missing = tmp_path / "missing.sqlite3"
    monkeypatch.setenv("UPNOTE_MCP_DB_PATH", str(missing))  # never touch the real UpNote DB
    async with Client(create_server()) as c:
        r = await c.call_tool("list_notes", {})
    assert _err(r)["code"] == "source_missing"
    assert not missing.exists()


INPUT_MARK = "SYNTH-INPUT-ECHO-7777"


@pytest.mark.parametrize(
    "tool,args",
    [
        ("search_notes", {"query": "x", "limit": "2"}),
        ("search_notes", {"query": "x", "limit": 1.0}),
        ("search_notes", {"query": "x", "limit": True}),
        ("list_notes", {"offset": False}),
        ("list_notes", {"limit": INPUT_MARK}),
        ("search_notes", {"query": {"k": INPUT_MARK}}),
        ("search_notes", {"limit": 5}),  # missing query
        ("get_note", {"note_id": ["x", INPUT_MARK]}),
        ("get_note", {"note_id": "n1", "version": 3}),
        ("list_notes", {"created_from": 20240821}),
        ("search_notes", {"query": "x", "updated_to": [INPUT_MARK]}),
        ("list_notes", {"created_from": INPUT_MARK}),  # not a date
        ("search_notes", {"query": "x", "updated_from": "2024.08.21"}),
        ("list_notes", {"created_from": "2024-08-22", "created_to": "2024-08-21"}),
    ],
)
async def test_no_coercion_no_echo_and_no_source_call(tool, args):
    src = _src()
    async with Client(create_server(src)) as c:
        r = await c.call_tool(tool, args)
    e = _err(r)
    assert e["code"] == "invalid_argument"
    assert INPUT_MARK not in r.content[0].text and "input_value" not in r.content[0].text
    assert src.calls == []  # rejected before any source access


# ------------------------------------------------------------------ date filters (I-01)

SEOUL = ZoneInfo("Asia/Seoul")
D = datetime(2024, 8, 21, 10, 0, tzinfo=SEOUL).timestamp() * 1000


def _dated_src() -> FakeSource:
    return FakeSource(
        [
            note("on", "Meeting on day", created=D, updated=D + 5),
            note("off", "Meeting other day", created=D + 3 * 86_400_000, updated=D),
        ],
        hidden=[note("prot", PROTECTED_MARK, created=D, updated=D)],
    )


async def test_date_arguments_are_optional_strings_in_both_tools():
    async with Client(create_server(_src())) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
    for name in ("search_notes", "list_notes"):
        props = tools[name].input_schema["properties"]
        for arg in ("created_from", "created_to", "updated_from", "updated_to"):
            assert arg in props and arg not in tools[name].input_schema.get("required", [])
        d = tools[name].description
        assert "YYYY-MM-DD" in d and "local time zone" in d and "inclusive" in d
        assert "UTC offset" in d and "untrusted data" in d
        for hint in ("journal-style", "2024.08.21", "8월 21일", "Aug 21", "snippets", "get_note"):
            assert hint in d, (name, hint)
        assert "empty filter result" in d
        assert "WITHOUT date filters" in d  # the text search must not carry the date filters
    for name in ("get_note", "list_notebooks", "list_tags", "get_source_status"):
        assert "created_from" not in tools[name].input_schema.get("properties", {})


async def test_date_filter_through_the_tool_with_local_offset_output():
    async with Client(create_server(_dated_src(), SEOUL)) as c:
        r = await c.call_tool(
            "list_notes", {"created_from": "2024-08-21", "created_to": "2024-08-21"}
        )
        assert [i["id"] for i in r.structured_content["items"]] == ["on"]
        item = r.structured_content["items"][0]
        assert item["createdAt"] == "2024-08-21T10:00:00.000+09:00"
        assert item["updatedAt"] == "2024-08-21T10:00:00.005+09:00"
        s = await c.call_tool("search_notes", {"query": "meeting", "updated_from": "2024-08-21"})
        assert [i["id"] for i in s.structured_content["items"]] == ["on", "off"]
        assert s.structured_content["total"] == 2
        none = await c.call_tool("search_notes", {"query": "meeting", "created_from": "2030-01-01"})
        assert none.structured_content["items"] == [] and none.structured_content["total"] == 0


async def test_tool_date_filter_never_exposes_protected_notes():
    async with Client(create_server(_dated_src(), SEOUL)) as c:
        for tool, args in (
            ("list_notes", {"created_from": "2024-08-21", "created_to": "2024-08-21"}),
            ("search_notes", {"query": PROTECTED_MARK, "updated_from": "2024-08-21"}),
        ):
            r = await c.call_tool(tool, args)
            assert PROTECTED_MARK not in r.content[0].text
            assert "prot" not in {i["id"] for i in r.structured_content["items"]}


async def test_bad_date_error_names_the_field_and_allowed_format_without_echo():
    src = _dated_src()
    async with Client(create_server(src, SEOUL)) as c:
        r = await c.call_tool("list_notes", {"created_to": INPUT_MARK})
    e = _err(r)
    assert e["code"] == "invalid_argument"
    assert "created_to" in e["message"] and "YYYY-MM-DD" in e["message"]
    assert INPUT_MARK not in r.content[0].text and src.calls == []


# ----------------------------------------------------------- search snippets (I-02)


def _item_props(tool) -> set[str]:
    schema = tool.output_schema
    ref = schema["properties"]["items"]["items"]["$ref"].rsplit("/", 1)[-1]
    return set(schema["$defs"][ref]["properties"])


async def test_search_output_schema_has_snippets_and_list_notes_does_not():
    async with Client(create_server(_src())) as c:
        tools = {t.name: t for t in (await c.list_tools()).tools}
    assert {"snippets", "matchCount"} <= _item_props(tools["search_notes"])
    assert not {"snippets", "matchCount"} & _item_props(tools["list_notes"])
    d = tools["search_notes"].description
    assert "matchCount" in d and "snippets" in d and "up to 3" in d and "title or summary" in d


async def test_search_returns_snippets_and_list_notes_items_stay_unchanged():
    async with Client(create_server(_src())) as c:
        r = await c.call_tool("search_notes", {"query": "안녕"})
        item = r.structured_content["items"][0]
        assert item["matchCount"] == 1 and len(item["snippets"]) == 1
        assert "안녕" in item["snippets"][0]
        listed = await c.call_tool("list_notes", {})
        for it in listed.structured_content["items"]:
            assert "snippets" not in it and "matchCount" not in it
        got = await c.call_tool("get_note", {"note_id": "n1"})
        assert "snippets" not in got.structured_content


async def test_title_only_match_has_empty_snippets_and_protected_notes_stay_hidden():
    src = FakeSource(
        [note("t1", "Needle title", text="Other first line\nunrelated body")],
        hidden=[note("prot", PROTECTED_MARK, text=f"{PROTECTED_MARK}\nneedle body")],
    )
    async with Client(create_server(src)) as c:
        r = await c.call_tool("search_notes", {"query": "needle"})
    items = r.structured_content["items"]
    assert [i["id"] for i in items] == ["t1"]
    assert items[0]["snippets"] == [] and items[0]["matchCount"] == 0  # title-only match
    assert PROTECTED_MARK not in r.content[0].text
