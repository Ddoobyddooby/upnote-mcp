"""``UpNoteSource``: the ``records.NoteSource`` implementation over the read-only DB.

Every snapshot computes the access decision first (policy.py) and then reads inside the SAME
read transaction. Visibility filtering happens before paging and aggregation. SQL is fixed;
values are always bound parameters.
"""

from __future__ import annotations

import math
import os
import sqlite3
import time
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from upnote_mcp.config import Settings, default_db_path, load_settings
from upnote_mcp.db import DEFAULT_BUSY_TIMEOUT_MS, DEFAULT_RETRIES, read_snapshot
from upnote_mcp.policy import Access, compute_access
from upnote_mcp.records import (
    LocalDates,
    NotebookRecord,
    NotebookState,
    NoteFilter,
    NoteRecord,
    NoteSource,
    Page,
    Snapshot,
    SourceStatus,
    TagRecord,
    TimeRange,
)

_SQL_ORDER = "ORDER BY updatedAt DESC, id ASC"
_SQL_ALL_IDS = (
    f"SELECT id, createdAt, updatedAt FROM notes WHERE deleted = 0 AND trashed = 0 {_SQL_ORDER}"  # noqa: S608
)
_SQL_SEARCH_IDS = (
    "SELECT id, createdAt, updatedAt FROM notes WHERE deleted = 0 AND trashed = 0 AND ("  # noqa: S608
    "title LIKE ?1 ESCAPE '\\' OR text LIKE ?1 ESCAPE '\\' OR summary LIKE ?1 ESCAPE '\\') "
    f"{_SQL_ORDER}"
)
_SQL_NOTE_HTML = "SELECT html FROM notes WHERE id = ? AND deleted = 0 AND trashed = 0"
_SQL_NOTE = (
    "SELECT id, title, text, createdAt, updatedAt, revision FROM notes "
    "WHERE id = ? AND deleted = 0 AND trashed = 0"
)


def _like_literal(query: str) -> str:
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _num(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) else None


def _in_range(value: object, bounds: TimeRange) -> bool:
    """``start <= value < end``; NULL, text and non-finite values never match a set range."""
    if bounds.start_ms is None and bounds.end_ms is None:
        return True
    number = _num(value)
    if number is None or not math.isfinite(number):
        return False
    if bounds.start_ms is not None and number < bounds.start_ms:
        return False
    return bounds.end_ms is None or number < bounds.end_ms


def _in_dates(value: object, dates: LocalDates) -> bool:
    """Local calendar date match; NULL, text and non-finite values never match."""
    number = _num(value)
    return number is not None and math.isfinite(number) and dates.contains(number)


def _time_match(created: object, updated: object, note_filter: NoteFilter | None) -> bool:
    if note_filter is None:
        return True
    f = note_filter
    return (
        (f.created is None or _in_range(created, f.created))
        and (f.updated is None or _in_range(updated, f.updated))
        and (f.created_dates is None or _in_dates(created, f.created_dates))
        and (f.updated_dates is None or _in_dates(updated, f.updated_dates))
    )


def _same_file(a: Path, b: Path) -> bool:
    """Same location after resolving links; Windows ignores case."""
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except (OSError, ValueError):
        return False


class _UpNoteSnapshot:
    def __init__(self, con: sqlite3.Connection, access: Access, settings: Settings) -> None:
        self._con = con
        self._access = access
        self._settings = settings

    # -- helpers ---------------------------------------------------------------------
    def _record(self, row: sqlite3.Row | tuple) -> NoteRecord:
        note_id, title, text, created, updated, revision = row
        return NoteRecord(
            id=note_id,
            title=title if isinstance(title, str) else "",
            text=text if isinstance(text, str) else "",
            created_at_ms=_num(created),
            updated_at_ms=_num(updated),
            revision=revision if isinstance(revision, int) else None,
            notebook_ids=self._access.note_notebooks[note_id],
            tag_titles=self._access.note_tags[note_id],
        )

    def _page(
        self,
        sql: str,
        params: tuple[str, ...],
        notebook_id: str | None,
        limit: int,
        offset: int,
        note_filter: NoteFilter | None,
    ) -> Page[NoteRecord]:
        allowed = self._access.visible_notes
        if notebook_id is not None:
            if notebook_id not in self._access.notebooks:
                return Page(items=(), total=0, has_more=False)  # hidden == missing
            allowed = self._access.notebook_notes[notebook_id]
        # visibility and time conditions first, then count and cut the page
        ids = [
            note_id
            for note_id, created, updated in self._con.execute(sql, params)
            if note_id in allowed and _time_match(created, updated, note_filter)
        ]
        window = ids[offset : offset + limit]
        items = tuple(self._fetch(note_id) for note_id in window)
        return Page(
            items=tuple(i for i in items if i is not None),
            total=len(ids),
            has_more=offset + limit < len(ids),
        )

    def _fetch(self, note_id: str) -> NoteRecord | None:
        row = self._con.execute(_SQL_NOTE, (note_id,)).fetchone()
        return self._record(row) if row is not None else None

    # -- Snapshot --------------------------------------------------------------------
    def search_notes(
        self,
        query: str,
        *,
        notebook_id: str | None,
        limit: int,
        offset: int,
        note_filter: NoteFilter | None = None,
    ) -> Page[NoteRecord]:
        params = (_like_literal(query),)
        return self._page(_SQL_SEARCH_IDS, params, notebook_id, limit, offset, note_filter)

    def list_notes(
        self,
        *,
        notebook_id: str | None,
        limit: int,
        offset: int,
        note_filter: NoteFilter | None = None,
    ) -> Page[NoteRecord]:
        return self._page(_SQL_ALL_IDS, (), notebook_id, limit, offset, note_filter)

    def get_note(self, note_id: str) -> NoteRecord | None:
        if note_id not in self._access.visible_notes:
            return None  # protected == missing
        return self._fetch(note_id)

    def is_note_visible(self, note_id: str) -> bool:
        return note_id in self._access.visible_notes

    def get_note_html(self, note_id: str) -> str | None:
        if note_id not in self._access.visible_notes:
            return None  # protected == missing
        try:
            row = self._con.execute(_SQL_NOTE_HTML, (note_id,)).fetchone()
        except sqlite3.Error:
            return None  # no html column: the caller falls back to the plain text
        return row[0] if row is not None and isinstance(row[0], str) else None

    def list_notebooks(self) -> Sequence[NotebookRecord]:
        a = self._access
        return [
            NotebookRecord(
                id=nb_id,
                title=info.title,
                parent_id=info.parent_id,
                note_count=len(a.notebook_notes[nb_id]),
                url_path=a.notebook_paths[nb_id],
            )
            for nb_id, info in sorted(a.notebooks.items(), key=lambda kv: (kv[1].title, kv[0]))
        ]

    def list_tags(self) -> Sequence[TagRecord]:
        counts = self._access.tag_counts
        return [TagRecord(title=t, note_count=counts[t]) for t in sorted(counts)]

    def notebook_state(self) -> NotebookState:
        a = self._access
        return NotebookState(
            other_spaces=a.other_spaces,
            app_db=_same_file(self._settings.db_path, default_db_path()),
            ids=a.notebook_ids,
        )

    def source_status(self) -> SourceStatus:
        return SourceStatus(
            schema_ok=True,  # an unsupported schema raises before a snapshot exists
            visible_note_count=len(self._access.visible_notes),
            visible_notebook_count=len(self._access.notebooks),
            allowed_space_names=tuple(sorted(self._settings.allowed_spaces)),
            checked_at_ms=time.time() * 1000,
        )


class UpNoteSource:
    def __init__(
        self,
        settings: Settings,
        *,
        busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS,
        retries: int = DEFAULT_RETRIES,
    ) -> None:
        self._settings = settings
        self._busy_timeout_ms = busy_timeout_ms
        self._retries = retries

    @contextmanager
    def snapshot(self) -> Iterator[Snapshot]:
        with read_snapshot(
            self._settings.db_path,
            busy_timeout_ms=self._busy_timeout_ms,
            retries=self._retries,
        ) as con:
            access = compute_access(con, self._settings.allowed_spaces)
            yield _UpNoteSnapshot(con, access, self._settings)


def open_default_source() -> NoteSource:
    """Source from the environment (``UPNOTE_MCP_DB_PATH``/``UPNOTE_MCP_SPACES``).

    Never touches the file here: missing/denied/unsupported files surface as ``SourceError``
    from ``snapshot()``.
    """
    return UpNoteSource(load_settings())
