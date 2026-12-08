"""T-01 bootstrap checks: package, MCP SDK wiring, stdio cleanliness, synthetic fixture."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest
from mcp.client.client import Client
from mcp.client.stdio import StdioServerParameters

import upnote_mcp
from upnote_mcp.server import SERVER_NAME, create_server

pytestmark = pytest.mark.anyio


def test_version() -> None:
    assert upnote_mcp.__version__ == "0.5.0"


async def test_in_memory_initialize_and_list_tools() -> None:
    async with Client(create_server()) as client:
        assert client.server_info is not None
        assert client.server_info.name == SERVER_NAME
        tools = await client.list_tools()
        assert (
            len(tools.tools) == 7
        )  # 6 read tools + open_note (default on)  # tool contracts are covered in test_tools.py


async def test_stdio_handshake_keeps_stdout_protocol_only() -> None:
    params = StdioServerParameters(command=sys.executable, args=["-m", "upnote_mcp.server"])
    async with Client(params) as client:
        assert client.server_info.name == SERVER_NAME
        await client.list_tools()


def test_synthetic_db_is_wal_and_has_expected_tables(synthetic_db: Path) -> None:
    con = sqlite3.connect(f"{synthetic_db.as_uri()}?mode=ro", uri=True)
    try:
        assert con.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {"notes", "notebooks", "tags", "organizers", "workspaces"} <= tables
        uncategorized = con.execute(
            "SELECT count(*) FROM notes n WHERE NOT EXISTS "
            "(SELECT 1 FROM organizers o WHERE o.noteId = n.id)"
        ).fetchone()[0]
        assert uncategorized > 0  # fixture must cover notes without a notebook
    finally:
        con.close()


def test_read_only_uri_rejects_writes(synthetic_db: Path) -> None:
    con = sqlite3.connect(f"{synthetic_db.as_uri()}?mode=ro", uri=True)
    try:
        with pytest.raises(sqlite3.OperationalError):
            con.execute("UPDATE notes SET title = 'x'")
    finally:
        con.close()
