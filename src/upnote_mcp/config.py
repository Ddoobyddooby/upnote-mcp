"""Server settings. Configuration only: Tools can never change the DB path or the spaces.

Environment variables
---------------------
``UPNOTE_MCP_DB_PATH``
    Optional. Path to the UpNote SQLite file (``~`` is expanded). Empty or unset means the
    UpNote desktop app's default location for the current user: ``%APPDATA%/UpNote`` on
    Windows, the app container under the home directory on macOS.
``UPNOTE_MCP_SPACES``
    Optional. Comma-separated space (workspace) names that may be exposed in addition to the
    default space, e.g. ``Work,Reading list``. Each name is trimmed of surrounding whitespace,
    empty entries are ignored, and matching is exact (case-sensitive). Unset or empty means
    only the default space is exposed. A name shared by several spaces, or naming a locked or
    deleted space, never exposes anything.
``UPNOTE_MCP_ENABLE_CREATE``
    Optional. ``1`` (surrounding whitespace is ignored) adds the ``create_note`` Tool, which
    asks the UpNote app to create a note through its URL scheme. Anything else (default)
    keeps the server read-only.
``UPNOTE_MCP_ENABLE_OPEN``
    Optional, on by default. Exactly ``0`` (surrounding whitespace ignored) removes the
    ``open_note`` Tool, which asks the UpNote app to show one readable note. Independent of
    ``UPNOTE_MCP_ENABLE_CREATE``.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ENV_DB_PATH = "UPNOTE_MCP_DB_PATH"
ENV_SPACES = "UPNOTE_MCP_SPACES"
ENV_ENABLE_CREATE = "UPNOTE_MCP_ENABLE_CREATE"
ENV_ENABLE_OPEN = "UPNOTE_MCP_ENABLE_OPEN"

_DEFAULT_RELATIVE = Path(
    "Library/Containers/com.getupnote.desktop/Data/Library/Application Support/UpNote/"
    "upnote.sqlite3"
)
_WINDOWS_RELATIVE = Path("UpNote/upnote.sqlite3")  # under %APPDATA% (Roaming)


@dataclass(frozen=True, slots=True)
class Settings:
    db_path: Path
    allowed_spaces: frozenset[str]
    create_enabled: bool = False
    open_enabled: bool = True


def default_db_path(platform: str | None = None, env: Mapping[str, str] | None = None) -> Path:
    """Default DB path for the current user; never a fixed user name."""
    if (platform or sys.platform) == "win32":
        appdata = (os.environ if env is None else env).get("APPDATA", "").strip()
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / _WINDOWS_RELATIVE
    return Path.home() / _DEFAULT_RELATIVE


def parse_spaces(raw: str | None) -> frozenset[str]:
    if not raw:
        return frozenset()
    return frozenset(name for part in raw.split(",") if (name := part.strip()))


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    source = os.environ if env is None else env
    raw_path = source.get(ENV_DB_PATH, "").strip()
    db_path = Path(raw_path).expanduser() if raw_path else default_db_path(env=source)
    return Settings(
        db_path=db_path,
        allowed_spaces=parse_spaces(source.get(ENV_SPACES)),
        create_enabled=source.get(ENV_ENABLE_CREATE, "").strip() == "1",
        open_enabled=source.get(ENV_ENABLE_OPEN, "").strip() != "0",
    )
