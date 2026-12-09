"""stdio protocol checks: handshake, tool listing, clean stdout, sanitized stderr."""

from __future__ import annotations

import os
import sys

import pytest
from mcp.client.client import Client
from mcp.client.stdio import StdioServerParameters

from tests.integration.conftest import StdioSession

pytestmark = pytest.mark.anyio


async def test_stdio_lists_tools_and_validates_before_touching_any_source():
    params = StdioServerParameters(command=sys.executable, args=["-m", "upnote_mcp.server"])
    async with Client(params) as c:
        names = {t.name for t in (await c.list_tools()).tools}
        assert names == {
            "search_notes", "get_note", "list_notes",
            "list_notebooks", "list_tags", "get_source_status", "open_note", "open_notebook",
        }  # fmt: skip
        r = await c.call_tool("search_notes", {"query": ""})  # rejected before any DB access
        assert r.is_error and "invalid_argument" in r.content[0].text


def test_stdio_invalid_input_not_echoed_in_result_or_stderr():
    # stdin stays open until both tool replies arrived: closing it right after writing lets the
    # server see EOF and exit before it answers (intermittent CI failure, Q-02)
    mark = "SYNTH-STDIO-ECHO-5555"
    s = StdioSession(dict(os.environ))
    try:
        s.rpc(
            "tools/call",
            {"name": "search_notes", "arguments": {"query": mark, "limit": {"x": mark}}},
        )
        s.rpc("tools/call", {"name": "get_note", "arguments": {"note_id": [mark]}})
    finally:
        stderr = s.close()
    assert s.wire.count("invalid_argument") == 2  # both replies are errors, one per call
    assert mark not in s.wire and mark not in stderr
    assert "input_value" not in s.wire


def test_stdio_create_note_carries_the_require_approval_mark_on_the_wire():
    # Claude Code prompts on every call of a tool whose tools/list entry has this exact mark
    s = StdioSession({**os.environ, "UPNOTE_MCP_ENABLE_CREATE": "1"})
    try:
        tools = {t["name"]: t for t in s.rpc("tools/list")["result"]["tools"]}
    finally:
        s.close()
    assert tools["create_note"]["_meta"] == {"anthropic/requiresUserInteraction": True}
    assert all("_meta" not in t for name, t in tools.items() if name != "create_note")
