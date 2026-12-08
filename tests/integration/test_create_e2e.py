"""create_note over a REAL stdio subprocess (C-01). Never reaches the app-opening step.

The child server gets a ``sitecustomize.py`` (via PYTHONPATH, no test hook in product code) that
replaces ``os.startfile`` and ``subprocess.run(["open", ...])``: any attempt to open an app is
logged and refused. The failure paths below must leave that log empty.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.integration.conftest import StdioSession

LOG_ENV = "UPNOTE_TEST_OPEN_LOG"
GUARD = r"""
import os, subprocess

def _deny(what):
    with open(os.environ["UPNOTE_TEST_OPEN_LOG"], "a", encoding="utf-8") as f:
        f.write(what + "\n")
    raise PermissionError("app launch blocked by the test guard")

def _startfile(*_a, **_k):
    _deny("startfile")

def _wrap(real):
    def run(args, *a, **k):
        first = args[0] if isinstance(args, (list, tuple)) and args else args
        if first == "open":
            _deny("open")
        return real(args, *a, **k)
    return run

os.startfile = _startfile
subprocess.run = _wrap(subprocess.run)  # Popen stays a class: libraries subclass it
"""


class Guard:
    def __init__(self, tmp_path: Path) -> None:
        self.dir = tmp_path / "guard"
        self.dir.mkdir()
        (self.dir / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
        self.log = tmp_path / "open.log"

    def env(self, tmp_path: Path, *, enable: bool) -> dict[str, str]:
        env = {k: v for k, v in os.environ.items() if not k.startswith("UPNOTE_MCP_")}
        env["UPNOTE_MCP_DB_PATH"] = str(tmp_path / "no-such-dir" / "upnote.sqlite3")
        if enable:
            env["UPNOTE_MCP_ENABLE_CREATE"] = "1"
        env["PYTHONPATH"] = os.pathsep.join([str(self.dir), env.get("PYTHONPATH", "")])
        env[LOG_ENV] = str(self.log)
        return env

    @property
    def launches(self) -> list[str]:
        return self.log.read_text(encoding="utf-8").split() if self.log.exists() else []


@pytest.fixture
def guard(tmp_path: Path) -> Guard:
    return Guard(tmp_path)


def test_the_guard_blocks_and_logs_app_launches(tmp_path: Path, guard: Guard):
    code = "\n".join(
        [
            "import os, subprocess",
            "for f in (lambda: os.startfile('upnote://x'),",
            "          lambda: subprocess.run(['open', '-g', 'upnote://x'])):",
            "    try: f()",
            "    except PermissionError: pass",
        ]
    )
    subprocess.run([sys.executable, "-c", code], env=guard.env(tmp_path, enable=True), check=True)
    assert guard.launches == ["startfile", "open"]


def _names(s: StdioSession) -> set[str]:
    return {t["name"] for t in s.rpc("tools/list")["result"]["tools"]}


@pytest.fixture
def enabled(tmp_path: Path, guard: Guard) -> Iterator[StdioSession]:
    s = StdioSession(guard.env(tmp_path, enable=True))
    try:
        yield s
    finally:
        s.close()


def test_create_note_is_hidden_unless_enabled(tmp_path: Path, guard: Guard):
    s = StdioSession(guard.env(tmp_path, enable=False))
    try:
        assert "create_note" not in _names(s)
        reply = s.rpc("tools/call", {"name": "create_note", "arguments": {"title": "T"}})
        assert "error" in reply or reply["result"]["isError"]
    finally:
        s.close()
    assert guard.launches == []


def test_create_note_is_listed_when_enabled(enabled: StdioSession):
    assert "create_note" in _names(enabled)


def test_enabled_without_database_fails_before_opening_the_app(enabled: StdioSession, guard: Guard):
    is_error, body, _ = enabled.call("create_note", {"title": "e2e-never-created"})
    assert is_error and body["code"] == "source_missing"
    enabled.close()
    assert guard.launches == []


@pytest.mark.parametrize("extra", ["notebook_name", "space", "titel"])
def test_unknown_argument_is_rejected_before_anything_else(
    enabled: StdioSession, guard: Guard, extra: str
):
    # a valid title plus an unsupported key: refused (not source_missing, not an app launch)
    is_error, body, text = enabled.call("create_note", {"title": "T", extra: "Secret value"})
    assert is_error and body["code"] == "invalid_argument"
    assert "Secret" not in text
    enabled.close()
    assert guard.launches == []


@pytest.mark.parametrize("arg", ["notebook_id", "notebook"])
def test_notebook_arguments_are_accepted_but_nothing_starts_without_a_database(
    enabled: StdioSession, guard: Guard, arg: str
):
    # allowed by the argument list (not invalid_argument); resolving the notebook needs the
    # source, which is missing here, so the app is never launched
    is_error, body, text = enabled.call("create_note", {"title": "T", arg: "Secret notebook"})
    assert is_error and body["code"] == "source_missing"
    assert "Secret" not in text
    enabled.close()
    assert guard.launches == []


def test_both_notebook_arguments_are_refused_over_stdio(enabled: StdioSession, guard: Guard):
    args = {"title": "T", "notebook_id": "a", "notebook": "b"}
    is_error, body, _ = enabled.call("create_note", args)
    assert is_error and body["code"] == "invalid_argument"
    enabled.close()
    assert guard.launches == []


@pytest.mark.parametrize("title", ["", "   ", "two\nlines", "one two"])
def test_invalid_title_is_rejected(enabled: StdioSession, guard: Guard, title: str):
    is_error, body, text = enabled.call("create_note", {"title": title})
    assert is_error and body["code"] == "invalid_argument"
    assert "upnote://" not in text
    enabled.close()
    assert guard.launches == []


def test_other_space_refuses_a_notebook_request_over_stdio(tmp_path: Path, guard: Guard):
    from tests.fixtures.synthetic_db import _Db

    d = _Db()
    d.notebook("n1", "Project")
    d.workspace("w", "Secret space name", locked=0)
    db = d.write(tmp_path / "s.sqlite3")
    env = guard.env(tmp_path, enable=True)
    env["UPNOTE_MCP_DB_PATH"] = str(db)
    s = StdioSession(env)
    try:
        is_error, body, text = s.call("create_note", {"title": "T", "notebook_id": "n1"})
        assert is_error and body["code"] == "space_uncertain"
        assert "Secret" not in text and "Project" not in text
    finally:
        s.close()
    assert guard.launches == []
