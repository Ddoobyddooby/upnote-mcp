"""create_note over a REAL stdio subprocess (C-01). Never reaches the app-opening step.

The subprocess has no conftest guard, so these tests only use calls that fail before the URL
is opened: a missing database and an invalid title.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.integration.conftest import StdioSession


def _env(tmp_path: Path, *, enable: bool) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("UPNOTE_MCP_")}
    env["UPNOTE_MCP_DB_PATH"] = str(tmp_path / "no-such-dir" / "upnote.sqlite3")
    if enable:
        env["UPNOTE_MCP_ENABLE_CREATE"] = "1"
    return env


def _names(s: StdioSession) -> set[str]:
    return {t["name"] for t in s.rpc("tools/list")["result"]["tools"]}


@pytest.fixture
def enabled(tmp_path: Path) -> Iterator[StdioSession]:
    s = StdioSession(_env(tmp_path, enable=True))
    try:
        yield s
    finally:
        s.close()


def test_create_note_is_hidden_unless_enabled(tmp_path: Path):
    s = StdioSession(_env(tmp_path, enable=False))
    try:
        assert "create_note" not in _names(s)
        reply = s.rpc("tools/call", {"name": "create_note", "arguments": {"title": "T"}})
        assert "error" in reply or reply["result"]["isError"]
    finally:
        s.close()


def test_create_note_is_listed_when_enabled(enabled: StdioSession):
    assert "create_note" in _names(enabled)


def test_enabled_without_database_fails_before_opening_the_app(enabled: StdioSession):
    is_error, body, _ = enabled.call("create_note", {"title": "e2e-never-created"})
    assert is_error and body["code"] == "source_missing"


@pytest.mark.parametrize("title", ["", "   ", "two\nlines"])
def test_invalid_title_is_rejected(enabled: StdioSession, title: str):
    is_error, body, text = enabled.call("create_note", {"title": title})
    assert is_error and body["code"] == "invalid_argument"
    assert "upnote://" not in text
