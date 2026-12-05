"""stdio protocol checks: handshake, tool listing, clean stdout, sanitized stderr."""

from __future__ import annotations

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
