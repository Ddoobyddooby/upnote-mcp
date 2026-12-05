"""stdio protocol checks: handshake, tool listing, clean stdout, sanitized stderr."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest
from mcp.client.client import Client
from mcp.client.stdio import StdioServerParameters

pytestmark = pytest.mark.anyio


async def test_stdio_lists_tools_and_validates_before_touching_any_source():
    params = StdioServerParameters(command=sys.executable, args=["-m", "upnote_mcp.server"])
    async with Client(params) as c:
        names = {t.name for t in (await c.list_tools()).tools}
        assert names == {
            "search_notes", "get_note", "list_notes",
            "list_notebooks", "list_tags", "get_source_status",
        }  # fmt: skip
        r = await c.call_tool("search_notes", {"query": ""})  # rejected before any DB access
        assert r.is_error and "invalid_argument" in r.content[0].text


def test_stdio_invalid_input_not_echoed_in_result_or_stderr():
    mark = "SYNTH-STDIO-ECHO-5555"
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "t", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "search_notes", "arguments": {"query": mark, "limit": {"x": mark}}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {
            "name": "get_note", "arguments": {"note_id": [mark]}}},
    ]  # fmt: skip
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "upnote_mcp.server"],
        input="".join(json.dumps(m) + "\n" for m in msgs),
        capture_output=True, text=True, timeout=30, check=False,
    )  # fmt: skip
    assert "invalid_argument" in proc.stdout
    assert mark not in proc.stdout and mark not in proc.stderr
    assert "input_value" not in proc.stdout
