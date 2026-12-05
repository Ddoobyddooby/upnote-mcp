"""Read-only SQLite access: one short read transaction per snapshot.

Safety rules (docs/PLAN.md section 3): existing file only, ``mode=ro`` URI with the path
percent-encoded, ``PRAGMA query_only=ON``, never ``immutable=1``, never create, never write,
never touch WAL/SHM files ourselves. Errors are sanitized: no path, id or content.
"""

from __future__ import annotations

import errno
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

# Columns the policy and repository read, with the declared types of the real UpNote DDL.
# Every table's ``id`` must be the PRIMARY KEY: the policy keys decisions by id and the detail
# queries assume one row per id. Anything else -> schema_unsupported before any read.
REQUIRED_COLUMNS: dict[str, dict[str, str]] = {
    "notes": {
        "id": "TEXT",
        "title": "TEXT",
        "text": "TEXT",
        "summary": "TEXT",
        "deleted": "INTEGER",
        "trashed": "INTEGER",
        "space": "TEXT",
        "updatedAt": "DOUBLE",
        "createdAt": "DOUBLE",
        "revision": "INTEGER",
        "tagLinks": "TEXT",
    },
    "notebooks": {
        "id": "TEXT",
        "title": "TEXT",
        "deleted": "INTEGER",
        "inactive": "INTEGER",
        "locked": "INTEGER",
        "notes": "TEXT",
        "childNotebooks": "TEXT",
        "parent": "TEXT",
        "space": "TEXT",
    },
    "organizers": {"id": "TEXT", "noteId": "TEXT", "notebookId": "TEXT", "deleted": "INTEGER"},
    "lists": {"id": "TEXT", "deleted": "INTEGER", "content": "TEXT", "space": "TEXT"},
    "workspaces": {"id": "TEXT", "name": "TEXT", "deleted": "INTEGER", "locked": "INTEGER"},
    "tags": {
        "id": "TEXT",
        "title": "TEXT",
        "deleted": "INTEGER",
        "inactive": "INTEGER",
        "space": "TEXT",
    },
}


_MISSING = SourceError("source_missing", "UpNote database not found")
_DENIED = SourceError("permission_denied", "Permission denied reading UpNote data")


def _from_os_error(exc: BaseException) -> SourceError:
    """Classify a path-level failure without exposing the OS message or the path."""
    if isinstance(exc, PermissionError) or getattr(exc, "errno", None) in (
        errno.EACCES,
        errno.EPERM,
    ):
        return SourceError(_DENIED.code, str(_DENIED))
    return SourceError(_MISSING.code, str(_MISSING))  # ENOENT/ENOTDIR/ELOOP/ENAMETOOLONG/...


def _readonly_uri(path: Path) -> str:
    # as_uri() percent-encodes '?', '#', '%' and non-ASCII, so a path can't inject URI options
    return f"{path.resolve(strict=True).as_uri()}?mode=ro"


def _check_file(path: Path) -> None:
    try:
        os.stat(path)  # noqa: PTH116 - need the raw errno mapping
        if not path.is_file():
            raise SourceError(_MISSING.code, str(_MISSING))
        if not os.access(path, os.R_OK):
            raise SourceError(_DENIED.code, str(_DENIED))
    except (OSError, ValueError, RuntimeError) as exc:  # ELOOP, ENAMETOOLONG, NUL byte, ...
        raise _from_os_error(exc) from None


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
        info = {  # name -> (declared type, primary-key position)
            row[1]: (str(row[2]).strip().upper(), row[5])
            for row in con.execute(f"PRAGMA table_info({table})")  # noqa: S608 - fixed names
        }
        ok = all(name in info and info[name][0] == typ for name, typ in columns.items())
        # the primary key must be exactly (id): a composite key would allow duplicate ids
        only_id = ok and info["id"][1] == 1 and all(v[1] == 0 for k, v in info.items() if k != "id")
        if not only_id:
            raise SourceError("schema_unsupported", "UpNote database schema is not supported")


def _open_once(path: Path, busy_timeout_ms: int) -> sqlite3.Connection:
    _check_file(path)
    try:
        uri = _readonly_uri(path)
    except (OSError, ValueError, RuntimeError) as exc:
        raise _from_os_error(exc) from None
    con = sqlite3.connect(
        uri,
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
