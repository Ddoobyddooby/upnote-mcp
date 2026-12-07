from __future__ import annotations

import sys
from pathlib import Path

import pytest

from upnote_mcp.config import ENV_DB_PATH, ENV_SPACES, default_db_path, load_settings, parse_spaces


def test_defaults_without_env() -> None:
    s = load_settings({})
    assert s.db_path == default_db_path(env={})  # same mapping, not the process APPDATA
    assert s.db_path.is_absolute()
    assert s.db_path.name == "upnote.sqlite3"
    assert s.allowed_spaces == frozenset()


def test_default_path_has_no_hardcoded_user() -> None:
    assert default_db_path("darwin") == Path.home() / (
        "Library/Containers/com.getupnote.desktop/Data/Library/Application Support/UpNote/"
        "upnote.sqlite3"
    )


def test_windows_default_follows_the_current_users_appdata(tmp_path: Path) -> None:
    appdata = tmp_path / "someone" / "AppData" / "Roaming"
    expected = appdata / "UpNote" / "upnote.sqlite3"
    assert default_db_path("win32", {"APPDATA": str(appdata)}) == expected
    settings = load_settings({"APPDATA": str(appdata)})
    if sys.platform == "win32":
        assert settings.db_path == expected  # the injected APPDATA is really used
    else:
        assert settings.db_path == default_db_path("darwin")  # APPDATA ignored off Windows


def test_process_appdata_is_used_when_no_mapping_is_given(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path / "redirected"))
    expected = tmp_path / "redirected" / "UpNote" / "upnote.sqlite3"
    assert default_db_path("win32") == expected


def test_windows_default_without_appdata_uses_home() -> None:
    expected = Path.home() / "AppData" / "Roaming" / "UpNote" / "upnote.sqlite3"
    assert default_db_path("win32", {}) == expected
    assert default_db_path("win32", {"APPDATA": "  "}) == expected


def test_windows_env_override_wins(tmp_path: Path) -> None:
    custom = tmp_path / "x.sqlite3"
    env = {"APPDATA": str(tmp_path / "ignored"), ENV_DB_PATH: str(custom)}
    assert load_settings(env).db_path == custom


def test_db_path_from_env_and_blank_means_default() -> None:
    assert load_settings({ENV_DB_PATH: "/x/y.sqlite3"}).db_path == Path("/x/y.sqlite3")
    assert load_settings({ENV_DB_PATH: "   "}).db_path == default_db_path(env={})
    assert load_settings({ENV_DB_PATH: "~/n.db"}).db_path == Path.home() / "n.db"


def test_spaces_are_trimmed_exact_and_blank_entries_dropped() -> None:
    raw = " Work , ,Reading list,,work,Work "
    assert parse_spaces(raw) == frozenset({"Work", "Reading list", "work"})  # case-sensitive
    assert load_settings({ENV_SPACES: raw}).allowed_spaces == parse_spaces(raw)


def test_spaces_unset_or_empty() -> None:
    assert parse_spaces(None) == frozenset()
    assert parse_spaces("") == frozenset()
    assert parse_spaces(" , ,") == frozenset()


def test_settings_is_immutable() -> None:
    s = load_settings({})
    try:
        s.db_path = Path("/other")  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("Settings must be frozen")


def test_documented_env_name_selects_the_path() -> None:
    # review #6: the name in PLAN/README and in code must agree
    assert ENV_DB_PATH == "UPNOTE_MCP_DB_PATH"
    assert load_settings({"UPNOTE_MCP_DB_PATH": "/synthetic/doc/x.sqlite3"}).db_path == Path(
        "/synthetic/doc/x.sqlite3"
    )
