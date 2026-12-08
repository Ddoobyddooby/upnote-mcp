"""open_note over a REAL stdio subprocess (O-01, AC-13). The real app is never opened.

The child server gets a ``sitecustomize.py`` that replaces ``os.startfile`` and
``subprocess.run(["open", ...])``: every attempt is logged as JSON (with its arguments) and either
refused (``block``) or acknowledged (``ok``). Nothing reaches the OS URL handler.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.fixtures.synthetic_db import (
    ALLOWED_NONE,
    DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED,
    DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    build_synthetic_db,
    default_protected_markers,
)
from tests.integration.conftest import StdioSession, _env

LOG_ENV, MODE_ENV = "UPNOTE_TEST_OPEN_LOG", "UPNOTE_TEST_OPEN_MODE"
GUARD = r"""
import json, os, subprocess

def _hit(kind, args):
    with open(os.environ["UPNOTE_TEST_OPEN_LOG"], "a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": kind, "args": args}) + "\n")
    if os.environ.get("UPNOTE_TEST_OPEN_MODE") != "ok":
        raise PermissionError("app launch blocked by the test guard")

def _startfile(url, *_a, **_k):
    _hit("startfile", [url])

def _wrap(real):
    def run(args, *a, **k):
        first = args[0] if isinstance(args, (list, tuple)) and args else args
        if first == "open":
            _hit("open", list(args))
            return subprocess.CompletedProcess(args, 0, b"", b"")
        return real(args, *a, **k)
    return run

os.startfile = _startfile
subprocess.run = _wrap(subprocess.run)
"""

VISIBLE = sorted(DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_NONE])
HIDDEN = sorted(DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE])
OPEN_ID = VISIBLE[0]


def _dump(db: Path) -> list[str]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return list(con.iterdump())
    finally:
        con.close()


class Harness:
    def __init__(self, tmp_path: Path) -> None:
        self.guard = tmp_path / "guard"
        self.guard.mkdir()
        (self.guard / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
        self.log = tmp_path / "open.log"
        self.db = build_synthetic_db(tmp_path / "upnote.sqlite3")

    def env(self, *, mode: str = "block", enable_open: str | None = None) -> dict[str, str]:
        env = _env(self.db, None)
        env["PYTHONPATH"] = os.pathsep.join([str(self.guard), env.get("PYTHONPATH", "")])
        env[LOG_ENV], env[MODE_ENV] = str(self.log), mode
        if enable_open is not None:
            env["UPNOTE_MCP_ENABLE_OPEN"] = enable_open
        return env

    @property
    def launches(self) -> list[dict]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]


@pytest.fixture
def h(tmp_path: Path) -> Harness:
    return Harness(tmp_path)


@pytest.fixture
def session(h: Harness) -> Iterator[StdioSession]:
    s = StdioSession(h.env(mode="ok"))
    try:
        yield s
    finally:
        s.close()


def _names(s: StdioSession) -> set[str]:
    return {t["name"] for t in s.rpc("tools/list")["result"]["tools"]}


def _expected_url(note_id: str) -> str:
    from urllib.parse import quote

    return "upnote://x-callback-url/openNote?noteId=" + quote(note_id, safe="")


LAUNCHES_HERE = pytest.mark.skipif(
    sys.platform not in ("darwin", "win32"),
    reason="the server opens UpNote only on macOS and Windows; elsewhere it refuses first",
)


@LAUNCHES_HERE
def test_visible_note_launches_exactly_one_exact_url(session: StdioSession, h: Harness) -> None:
    assert "open_note" in _names(session)  # on by default
    err, body, _ = session.call("open_note", {"note_id": OPEN_ID})
    assert not err and body["status"] == "requested" and body["id"] == OPEN_ID
    assert body["title"] and "cannot be confirmed" in body["message"]
    session.close()
    (launch,) = h.launches
    url = _expected_url(OPEN_ID)
    if launch["kind"] == "open":
        assert launch["args"] == ["open", url]  # foreground: no -g
    else:
        assert launch["kind"] == "startfile" and launch["args"] == [url]


@LAUNCHES_HERE
def test_launch_failure_is_app_unavailable(h: Harness) -> None:
    s = StdioSession(h.env(mode="block"))
    try:
        err, body, text = s.call("open_note", {"note_id": OPEN_ID})
    finally:
        s.close()
    assert err and body["code"] == "app_unavailable"
    assert "upnote://" not in text and len(h.launches) == 1


def test_hidden_and_missing_notes_launch_nothing_and_match_get_note(
    session: StdioSession, h: Harness
) -> None:
    markers = list(default_protected_markers().values())
    for note_id in [*HIDDEN, "no-such-note-id"]:
        err, body, text = session.call("open_note", {"note_id": note_id})
        assert err and body["code"] == "not_found", note_id
        g_err, g_body, _ = session.call("get_note", {"note_id": note_id})
        assert g_err and g_body == body  # the same response as get_note
        assert not any(m in text for m in markers)
    session.close()
    assert h.launches == []


@pytest.mark.parametrize("bad", ["", "x" * 129, "a\nb"])
def test_invalid_ids_are_refused_without_launching(
    session: StdioSession, h: Harness, bad: str
) -> None:
    err, body, _ = session.call("open_note", {"note_id": bad})
    assert err and body["code"] == "invalid_argument"
    session.close()
    assert h.launches == []


@pytest.mark.parametrize("extra", ["notebook_id", "new_window", "space"])
def test_unknown_arguments_are_refused_without_launching(
    session: StdioSession, h: Harness, extra: str
) -> None:
    err, body, _ = session.call("open_note", {"note_id": OPEN_ID, extra: "x"})
    assert err and body["code"] == "invalid_argument"
    session.close()
    assert h.launches == []


def test_setting_zero_removes_the_tool_and_it_cannot_be_called(h: Harness) -> None:
    s = StdioSession(h.env(mode="ok", enable_open="0"))
    try:
        assert not {"open_note", "open_notebook"} & _names(s) and len(_names(s)) == 6
        reply = s.rpc("tools/call", {"name": "open_note", "arguments": {"note_id": OPEN_ID}})
        assert "error" in reply or reply["result"]["isError"]
    finally:
        s.close()
    assert h.launches == []


def test_create_and_open_settings_are_independent_over_stdio(h: Harness) -> None:
    env = h.env(mode="ok")
    env["UPNOTE_MCP_ENABLE_CREATE"] = "1"
    s = StdioSession(env)
    try:
        assert {"open_note", "open_notebook", "create_note"} <= _names(s)
        assert len(_names(s)) == 9
    finally:
        s.close()
    env["UPNOTE_MCP_ENABLE_OPEN"] = "0"
    s = StdioSession(env)
    try:
        names = _names(s)
        assert "create_note" in names and "open_note" not in names
    finally:
        s.close()


def test_opening_never_changes_the_database(h: Harness) -> None:
    before = _dump(h.db)
    s = StdioSession(h.env(mode="ok"))
    try:
        s.call("open_note", {"note_id": OPEN_ID})
        s.call("open_note", {"note_id": HIDDEN[0]})
    finally:
        s.close()
    assert _dump(h.db) == before


# -- open_notebook (O-02, AC-14) -------------------------------------------------------------

VISIBLE_NOTEBOOKS = sorted(DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED[ALLOWED_NONE])


def _hidden_notebooks(db: Path) -> list[str]:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        every = [r[0] for r in con.execute("SELECT id FROM notebooks ORDER BY id")]
    finally:
        con.close()
    return [i for i in every if i not in VISIBLE_NOTEBOOKS]


def _notebook_url(notebook_id: str) -> str:
    from urllib.parse import quote

    return "upnote://x-callback-url/openNotebook?notebookId=" + quote(notebook_id, safe="")


@LAUNCHES_HERE
def test_visible_notebook_launches_exactly_one_exact_url(session: StdioSession, h: Harness) -> None:
    assert {"open_note", "open_notebook"} <= _names(session)
    nb = VISIBLE_NOTEBOOKS[0]
    err, body, _ = session.call("open_notebook", {"notebook_id": nb})
    assert not err and body["status"] == "requested" and body["id"] == nb and body["title"]
    session.close()
    (launch,) = h.launches
    url = _notebook_url(nb)
    if launch["kind"] == "open":
        assert launch["args"] == ["open", url]
    else:
        assert launch["kind"] == "startfile" and launch["args"] == [url]


@LAUNCHES_HERE
def test_every_visible_notebook_opens_once_each(session: StdioSession, h: Harness) -> None:
    for nb in VISIBLE_NOTEBOOKS:
        err, body, _ = session.call("open_notebook", {"notebook_id": nb})
        assert not err and body["id"] == nb
    session.close()
    assert [launch["args"][-1] for launch in h.launches] == [
        _notebook_url(nb) for nb in VISIBLE_NOTEBOOKS
    ]


@LAUNCHES_HERE
def test_notebook_launch_failure_is_app_unavailable(h: Harness) -> None:
    s = StdioSession(h.env(mode="block"))
    try:
        err, body, text = s.call("open_notebook", {"notebook_id": VISIBLE_NOTEBOOKS[0]})
    finally:
        s.close()
    assert err and body["code"] == "app_unavailable" and "upnote://" not in text
    assert len(h.launches) == 1


def test_hidden_and_missing_notebooks_launch_nothing_with_one_identical_error(
    session: StdioSession, h: Harness
) -> None:
    hidden = _hidden_notebooks(h.db)
    assert len(hidden) >= 8  # locked, locked parent chain, deleted, inactive, other spaces, ...
    markers = list(default_protected_markers().values())
    seen = set()
    for nb in [*hidden, "no-such-notebook-id"]:
        err, body, text = session.call("open_notebook", {"notebook_id": nb})
        assert err and body["code"] == "notebook_not_found", nb
        seen.add(json.dumps(body, sort_keys=True))
        assert not any(m in text for m in markers) and nb not in text
    assert len(seen) == 1  # the response never tells a hidden notebook from a missing one
    session.close()
    assert h.launches == []


@pytest.mark.parametrize("bad", ["", "x" * 129, "a\nb"])
def test_invalid_notebook_ids_are_refused_without_launching(
    session: StdioSession, h: Harness, bad: str
) -> None:
    err, body, _ = session.call("open_notebook", {"notebook_id": bad})
    assert err and body["code"] == "invalid_argument"
    session.close()
    assert h.launches == []


@pytest.mark.parametrize("extra", ["note_id", "new_window", "space"])
def test_notebook_unknown_arguments_are_refused_without_launching(
    session: StdioSession, h: Harness, extra: str
) -> None:
    err, body, _ = session.call("open_notebook", {"notebook_id": VISIBLE_NOTEBOOKS[0], extra: "x"})
    assert err and body["code"] == "invalid_argument"
    session.close()
    assert h.launches == []


def test_opening_a_notebook_never_changes_the_database(h: Harness) -> None:
    before = _dump(h.db)
    s = StdioSession(h.env(mode="ok"))
    try:
        s.call("open_notebook", {"notebook_id": VISIBLE_NOTEBOOKS[0]})
        s.call("open_notebook", {"notebook_id": _hidden_notebooks(h.db)[0]})
    finally:
        s.close()
    assert _dump(h.db) == before
