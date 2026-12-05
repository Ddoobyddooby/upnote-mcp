"""Server settings. Configuration only: Tools can never change the DB path or the spaces.

Environment variables
---------------------
``UPNOTE_MCP_DB_PATH``
    Optional. Path to the UpNote SQLite file (``~`` is expanded). Empty or unset means the
    default macOS location of the UpNote desktop app under the current user's home directory.
``UPNOTE_MCP_SPACES``
    Optional. Comma-separated space (workspace) names that may be exposed in addition to the
    default space, e.g. ``Work,Reading list``. Each name is trimmed of surrounding whitespace,
    empty entries are ignored, and matching is exact (case-sensitive). Unset or empty means
    only the default space is exposed. A name shared by several spaces, or naming a locked or
    deleted space, never exposes anything.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ENV_DB_PATH = "UPNOTE_MCP_DB_PATH"
ENV_SPACES = "UPNOTE_MCP_SPACES"

_DEFAULT_RELATIVE = Path(
    "Library/Containers/com.getupnote.desktop/Data/Library/Application Support/UpNote/"
    "upnote.sqlite3"
)


@dataclass(frozen=True, slots=True)
class Settings:
    db_path: Path
    allowed_spaces: frozenset[str]


def default_db_path() -> Path:
    return Path.home() / _DEFAULT_RELATIVE


def parse_spaces(raw: str | None) -> frozenset[str]:
    if not raw:
        return frozenset()
    return frozenset(name for part in raw.split(",") if (name := part.strip()))


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    source = os.environ if env is None else env
    raw_path = source.get(ENV_DB_PATH, "").strip()
    db_path = Path(raw_path).expanduser() if raw_path else default_db_path()
    return Settings(db_path=db_path, allowed_spaces=parse_spaces(source.get(ENV_SPACES)))
