"""Tool title and behaviour hints on the wire (D-07, plugin directory policy 5E)."""

from __future__ import annotations

import os

import pytest

from tests.integration.conftest import StdioSession

READ = {
    "get_source_status", "search_notes", "list_notes", "get_note", "list_notebooks", "list_tags",
    "open_note", "open_notebook",
}  # fmt: skip
READ_HINTS = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}
CREATE_HINTS = {
    "readOnlyHint": False,
    "destructiveHint": False,
    "idempotentHint": False,
    "openWorldHint": False,
}


def _tools(extra: dict[str, str]) -> dict[str, dict]:
    s = StdioSession({**os.environ, **extra})
    try:
        return {t["name"]: t for t in s.rpc("tools/list")["result"]["tools"]}
    finally:
        s.close()


def _check(tools: dict[str, dict]) -> None:
    for name, tool in tools.items():
        title = tool.get("title")
        assert isinstance(title, str) and title.strip(), name
        ann = tool["annotations"]
        assert ann.pop("title") == title, name
        assert ann == (CREATE_HINTS if name == "create_note" else READ_HINTS), name


@pytest.mark.parametrize(
    ("env", "names"),
    [
        ({}, READ),
        ({"UPNOTE_MCP_ENABLE_CREATE": "1"}, READ | {"create_note"}),
        ({"UPNOTE_MCP_ENABLE_OPEN": "0"}, READ - {"open_note", "open_notebook"}),
        (
            {"UPNOTE_MCP_ENABLE_CREATE": "1", "UPNOTE_MCP_ENABLE_OPEN": "0"},
            (READ - {"open_note", "open_notebook"}) | {"create_note"},
        ),
    ],
)
def test_every_tool_carries_title_and_the_agreed_hints(env, names):
    tools = _tools(env)
    assert set(tools) == names
    _check(tools)


def test_titles_are_unique_and_short():
    titles = [t["title"] for t in _tools({"UPNOTE_MCP_ENABLE_CREATE": "1"}).values()]
    assert len(set(titles)) == len(titles)
    assert all(len(t) <= 40 for t in titles)


def test_only_create_note_is_not_read_only_and_none_is_destructive():
    tools = _tools({"UPNOTE_MCP_ENABLE_CREATE": "1"})
    assert [n for n, t in tools.items() if not t["annotations"]["readOnlyHint"]] == ["create_note"]
    assert not any(t["annotations"]["destructiveHint"] for t in tools.values())


def test_existing_meta_is_unchanged():
    tools = _tools({"UPNOTE_MCP_ENABLE_CREATE": "1"})
    assert tools["create_note"]["_meta"] == {"anthropic/requiresUserInteraction": True}
    assert all("_meta" not in t for n, t in tools.items() if n != "create_note")
