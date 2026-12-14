"""DC-05: the permission_denied hint and ``upnote-mcp --diagnose``."""

from __future__ import annotations

import errno
import json
import os
import subprocess
import sys

import pytest
from mcp.client.client import Client

from tests.fakes import FakeSource, note
from upnote_mcp import db, server
from upnote_mcp.server import create_server
from upnote_mcp.service import _SOURCE_MESSAGES, NoteService, ServiceError

USER = "alice-private"
PATH = f"/Users/{USER}/Library/Group Containers/x/UpNote.sqlite3"


def _eperm() -> db.SourceError:
    return db._from_os_error(PermissionError(errno.EPERM, "Operation not permitted", PATH))


def _src() -> FakeSource:
    src = FakeSource([note("n1", "Public", text="Public\nhello")])
    src.enter_error = _eperm()
    return src


def _clean(text: str) -> None:
    for bad in (USER, "/Users", "Library", "Operation not permitted", "errno", "EPERM", PATH):
        assert bad not in text
    assert "/" not in text and "\\" not in text


def test_message_has_the_hint_and_the_diagnose_command_without_any_path():
    msg = _SOURCE_MESSAGES["permission_denied"]
    assert "Full Disk Access" in msg and "TCC" in msg and "upnote-mcp --diagnose" in msg
    _clean(msg)
    assert msg.startswith("Permission to read the UpNote data source was denied.")


@pytest.mark.parametrize("call", ["list_notes", "list_notebooks", "list_tags", "get_source_status"])
def test_every_service_call_carries_the_hint_for_an_eperm(call):
    with pytest.raises(ServiceError) as err:
        getattr(NoteService(_src()), call)()
    assert err.value.code == "permission_denied"
    assert "upnote-mcp --diagnose" in err.value.message
    _clean(err.value.message)


def test_search_and_get_carry_the_hint_too():
    svc = NoteService(_src())
    for call in (lambda: svc.search_notes("x"), lambda: svc.get_note("n1")):
        with pytest.raises(ServiceError) as err:
            call()
        assert "upnote-mcp --diagnose" in err.value.message
        _clean(err.value.message)


@pytest.mark.anyio
async def test_every_listed_mcp_tool_reports_the_hint_without_leaks():
    args = {"search_notes": {"query": "x"}, "get_note": {"note_id": "n1"}}
    async with Client(create_server(_src())) as c:
        names = [t.name for t in (await c.list_tools()).tools]
        assert "get_source_status" in names and "list_notes" in names
        for name in names:
            if name in ("create_note", "open_note", "open_notebook"):
                continue  # these reach the source only after their own validation
            result = await c.call_tool(name, args.get(name, {}))
            assert result.is_error, name
            text = result.content[0].text
            payload = json.loads(text[text.index("{") :])
            assert payload["code"] == "permission_denied", name
            assert "upnote-mcp --diagnose" in payload["message"], name
            _clean(payload["message"])
            for bad in (USER, "Library", "Operation not permitted", PATH):
                assert bad not in text


def test_error_code_and_schema_are_unchanged():
    assert set(_SOURCE_MESSAGES) == {
        "source_missing", "permission_denied", "schema_unsupported", "source_corrupt", "busy",
    }  # fmt: skip
    for code, msg in _SOURCE_MESSAGES.items():
        if code != "permission_denied":
            assert "--diagnose" not in msg


# ------------------------------------------------------------------ --diagnose


def test_diagnose_text_has_the_real_interpreter_path_and_the_steps():
    text = server.diagnose_text()
    assert os.path.realpath(sys.executable) in text
    for part in ("Full Disk Access", "Privacy & Security", "Command+Shift+G", "restart"):
        assert part in text


def test_diagnose_prints_and_returns_without_a_server_or_database(monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError("must not be called")

    monkeypatch.setattr(server, "create_server", boom)
    monkeypatch.setattr(server, "load_settings", boom)
    monkeypatch.setattr(db, "read_snapshot", boom)
    monkeypatch.setattr(sys, "argv", ["upnote-mcp", "--diagnose"])
    server.main()
    out = capsys.readouterr()
    assert os.path.realpath(sys.executable) in out.out and out.err == ""


def test_other_arguments_still_start_the_server(monkeypatch):
    started = []

    class Fake:
        def run(self, transport):
            started.append(transport)

    monkeypatch.setattr(server, "create_server", lambda: Fake())
    for argv in (["upnote-mcp"], ["upnote-mcp", "--other"], ["upnote-mcp", "diagnose"]):
        monkeypatch.setattr(sys, "argv", argv)
        server.main()
    assert started == ["stdio"] * 3


def test_diagnose_as_a_real_process_exits_zero_and_touches_no_database(tmp_path):
    missing = tmp_path / "no-such.sqlite3"
    env = {**os.environ, "UPNOTE_MCP_DB_PATH": str(missing), "HOME": str(tmp_path)}
    run = subprocess.run(  # noqa: S603
        [sys.executable, "-c", "from upnote_mcp.server import main; main()", "--diagnose"],
        capture_output=True, text=True, env=env, timeout=60, check=False,
    )  # fmt: skip
    assert run.returncode == 0 and run.stderr == ""
    assert os.path.realpath(sys.executable) in run.stdout
    assert not missing.exists() and list(tmp_path.iterdir()) == []
