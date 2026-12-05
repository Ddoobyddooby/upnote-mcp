"""Read-only SQLite access: one short read transaction per snapshot.

Safety rules (docs/PLAN.md section 3): existing file only, ``mode=ro`` URI with the path
percent-encoded, ``PRAGMA query_only=ON``, never ``immutable=1``, never create, never write,
never touch WAL/SHM files ourselves. Errors are sanitized: no path, id or content.
"""

from __future__ import annotations

import os
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from upnote_mcp.records import SourceError

DEFAULT_BUSY_TIMEOUT_MS = 1000
DEFAULT_RETRIES = 2  # extra attempts after the first one, busy errors only
_RETRY_SLEEP_S = 0.05

# Columns the policy and repository read. Missing table/column -> schema_unsupported.
REQUIRED_COLUMNS: dict[str, tuple[str, ...]] = {
    "notes": (
        "id",
        "title",
        "text",
        "summary",
        "deleted",
        "trashed",
        "space",
        "updatedAt",
        "createdAt",
        "revision",
        "tagLinks",
    ),
    "notebooks": (
        "id",
        "title",
        "deleted",
        "inactive",
        "locked",
        "notes",
        "childNotebooks",
        "parent",
        "space",
    ),
    "organizers": ("noteId", "notebookId", "deleted"),
    "lists": ("id", "deleted", "content", "space"),
    "workspaces": ("id", "name", "deleted", "locked"),
    "tags": ("id", "title", "deleted", "inactive", "space"),
}


def _readonly_uri(path: Path) -> str:
    # as_uri() percent-encodes '?', '#', '%' and non-ASCII, so a path can't inject URI options
    return f"{path.resolve().as_uri()}?mode=ro"


def _check_file(path: Path) -> None:
    try:
        st = os.stat(path)  # noqa: PTH116 - need the raw errno mapping
    except FileNotFoundError:
        raise SourceError("source_missing", "UpNote database not found") from None
    except NotADirectoryError:
        raise SourceError("source_missing", "UpNote database not found") from None
    except PermissionError:
        raise SourceError("permission_denied", "Permission denied reading UpNote data") from None
    if not path.is_file():
        raise SourceError("source_missing", "UpNote database not found")
    del st
    if not os.access(path, os.R_OK):
        raise SourceError("permission_denied", "Permission denied reading UpNote data")


def _map_error(exc: sqlite3.Error, path: Path) -> SourceError:
    msg = str(exc).lower()
    if "locked" in msg or "busy" in msg:
        return SourceError("busy", "UpNote database is busy; try again")
    if isinstance(exc, sqlite3.OperationalError) and "unable to open" in msg:
        try:
            _check_file(path)
        except SourceError as err:
            return err
        return SourceError("permission_denied", "Permission denied reading UpNote data")
    if "not a database" in msg or "malformed" in msg or "corrupt" in msg:
        return SourceError("source_corrupt", "UpNote database is unreadable")
    return SourceError("schema_unsupported", "UpNote database could not be read")


def _check_schema(con: sqlite3.Connection) -> None:
    for table, columns in REQUIRED_COLUMNS.items():
        present = {row[1] for row in con.execute(f"PRAGMA table_info({table})")}  # noqa: S608
        if not present or not set(columns) <= present:
            raise SourceError("schema_unsupported", "UpNote database schema is not supported")


def _open_once(path: Path, busy_timeout_ms: int) -> sqlite3.Connection:
    _check_file(path)
    con = sqlite3.connect(
        _readonly_uri(path),
        uri=True,
        timeout=busy_timeout_ms / 1000,
        isolation_level=None,  # we issue BEGIN/ROLLBACK ourselves
    )
    try:
        con.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)}")
        con.execute("PRAGMA query_only=ON")
        con.execute("BEGIN")  # deferred: the snapshot starts at the first read
        _check_schema(con)  # first read: pins the WAL snapshot for everything that follows
    except BaseException:
        con.close()
        raise
    return con


@contextmanager
def read_snapshot(
    path: Path,
    *,
    busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS,
    retries: int = DEFAULT_RETRIES,
) -> Iterator[sqlite3.Connection]:
    """Yield a connection inside one read transaction. Raises ``SourceError`` only."""
    con: sqlite3.Connection | None = None
    for attempt in range(retries + 1):
        try:
            con = _open_once(path, busy_timeout_ms)
            break
        except SourceError as err:
            if err.code != "busy" or attempt == retries:
                raise
        except sqlite3.Error as exc:
            err = _map_error(exc, path)
            if err.code != "busy" or attempt == retries:
                raise err from None
        time.sleep(_RETRY_SLEEP_S * (attempt + 1))
    if con is None:  # unreachable: the last attempt either connects or raises
        raise SourceError("busy", "UpNote database is busy; try again")
    try:
        yield con
    except sqlite3.Error as exc:
        raise _map_error(exc, path) from None
    finally:
        with suppress(sqlite3.Error):
            con.execute("ROLLBACK")
        con.close()
