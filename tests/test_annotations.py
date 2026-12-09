"""Tool title and behaviour hints on the wire (D-07, plugin directory policy 5E)."""

from __future__ import annotations

import os

import pytest

from tests.integration.conftest import StdioSession

READ = {
    "get_source_status", "search_notes", "list_notes", "get_note", "list_notebooks", "list_tags",
}  # fmt: skip
OPEN = {"open_note", "open_notebook"}
READ_HINTS = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}
OPEN_HINTS = {**READ_HINTS, "readOnlyHint": False}  # launches the app, changes no data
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


def _expected(name: str) -> dict[str, bool]:
    if name == "create_note":
        return CREATE_HINTS
    return OPEN_HINTS if name in OPEN else READ_HINTS


def _check(tools: dict[str, dict]) -> None:
    for name, tool in tools.items():
        title = tool.get("title")
        assert isinstance(title, str) and title.strip(), name
        ann = dict(tool["annotations"])  # copy: the wire dict stays untouched
        assert ann.pop("title") == title, name
        assert ann == _expected(name), name


@pytest.mark.parametrize(
    ("env", "names"),
    [
        ({}, READ | OPEN),
        ({"UPNOTE_MCP_ENABLE_CREATE": "1"}, READ | OPEN | {"create_note"}),
        ({"UPNOTE_MCP_ENABLE_OPEN": "0"}, READ),
        (
            {"UPNOTE_MCP_ENABLE_CREATE": "1", "UPNOTE_MCP_ENABLE_OPEN": "0"},
            READ | {"create_note"},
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


def test_groups_differ_only_where_agreed_and_none_is_destructive():
    tools = _tools({"UPNOTE_MCP_ENABLE_CREATE": "1"})
    not_read_only = {n for n, t in tools.items() if not t["annotations"]["readOnlyHint"]}
    assert not_read_only == OPEN | {"create_note"}  # open launches the app (decision A)
    not_idempotent = {n for n, t in tools.items() if not t["annotations"]["idempotentHint"]}
    assert not_idempotent == {"create_note"}
    assert not any(t["annotations"]["destructiveHint"] for t in tools.values())


def test_existing_meta_is_unchanged():
    tools = _tools({"UPNOTE_MCP_ENABLE_CREATE": "1"})
    assert tools["create_note"]["_meta"] == {"anthropic/requiresUserInteraction": True}
    assert all("_meta" not in t for n, t in tools.items() if n != "create_note")
