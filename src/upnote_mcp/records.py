"""Interface contract between the data layer (T-03) and the service/tools layer (T-04).

Owned by claude-main. T-03 (claude-1) implements ``NoteSource`` in repository.py; T-04
(claude-2) consumes it in service.py/tools.py. Change this file only through claude-main.

Contract rules (see docs/PLAN.md section 3):
- Every record returned here is already filtered by the access policy (F-07) within one
  read snapshot. Callers never see protected or unknown-membership data, and a protected
  id is indistinguishable from a missing id (``get_note`` returns ``None`` for both).
- Times are UpNote milliseconds since the Unix epoch (float).
- ``text`` is ``notes.text`` as stored (plain text, first line normally equals the title).
  HTML is never exposed through this interface.
- Corrupt or unsupported sources raise ``SourceError``; nothing is partially returned.
- Ids (notes, notebooks) are 1-128 characters with no control characters (C0/C1, DEL).
  The data layer hides records whose id violates this, so every returned id is accepted
  unchanged as input by the service layer (list -> get round trip). Real UpNote ids
  observed in T-03 are 36-character UUIDs.
"""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime, tzinfo
from typing import Literal, Protocol

SourceErrorCode = Literal[
    "source_missing",  # DB file not found
    "permission_denied",  # OS/TCC denied read access
    "schema_unsupported",  # required tables/columns missing or wrong type
    "source_corrupt",  # membership/protection data cannot be parsed (fail-closed, whole source)
    "busy",  # still locked after bounded retries
]


class SourceError(Exception):
    """Sanitized source failure. ``str(err)`` must never contain paths, ids or note content."""

    def __init__(self, code: SourceErrorCode, message: str) -> None:
        super().__init__(message)
        self.code: SourceErrorCode = code


@dataclass(frozen=True, slots=True)
class NoteRecord:
    id: str
    title: str  # "" when empty/NULL
    text: str  # "" when empty/NULL; never HTML
    created_at_ms: float | None
    updated_at_ms: float | None
    revision: int | None
    notebook_ids: tuple[str, ...]  # visible notebooks only, sorted, de-duplicated
    tag_titles: tuple[str, ...]  # visible tags only, without leading '#', sorted


@dataclass(frozen=True, slots=True)
class NotebookRecord:
    id: str
    title: str
    parent_id: str | None  # None for roots or when the parent is not visible
    note_count: int  # visible notes only
    # C-02: titles from the top level down that UpNote's URL ``notebook`` value resolves to
    # exactly this notebook; None when the app could pick or create another one (never shown)
    url_path: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class NotebookState:
    """Server-internal facts behind the ``create_note`` notebook safeguards (C-02). Never shown.

    ``other_spaces``: a space besides the default one exists, so the app's current space (not
    stored anywhere) may differ. ``app_db``: this source is the UpNote app's own default
    database file. ``ids``: every notebook row id, hidden and deleted ones included.
    """

    other_spaces: bool
    app_db: bool
    ids: frozenset[str]


@dataclass(frozen=True, slots=True)
class TagRecord:
    title: str  # without leading '#'
    note_count: int  # visible notes only


@dataclass(frozen=True, slots=True)
class TimeRange:
    """Half-open interval ``start_ms <= t < end_ms`` in UpNote milliseconds (I-01).

    ``None`` leaves that side unbounded. The service layer converts user dates/timezones
    into this form; the data layer only compares numbers.
    """

    start_ms: float | None = None
    end_ms: float | None = None


@dataclass(frozen=True, slots=True)
class LocalDates:
    """Inclusive local calendar dates ``first <= local_date(t) <= last`` (I-01 re-review 1).

    A day is not always one contiguous UTC interval (e.g. a DST change that turns the clock
    back across midnight, or a skipped date), so date-only conditions are matched by the
    note's own local calendar date, the same date its local-offset timestamp shows.
    ``tz=None`` means the system local timezone. ``None`` leaves that side unbounded.
    """

    first: date | None = None
    last: date | None = None
    tz: tzinfo | None = None

    def contains(self, ms: float) -> bool:
        """``ms`` must already be a finite number; out-of-range values never match."""
        try:
            seconds = ms / 1000
            day = (
                datetime.fromtimestamp(seconds)
                if self.tz is None
                else datetime.fromtimestamp(seconds, self.tz)
            ).date()
        except (OverflowError, OSError, ValueError):
            return False
        if self.first is not None and day < self.first:
            return False
        return self.last is None or day <= self.last


@dataclass(frozen=True, slots=True)
class NoteFilter:
    """Optional time conditions for ``search_notes``/``list_notes`` (I-01). AND-combined.

    ``created``/``updated`` are instant ranges; ``created_dates``/``updated_dates`` are
    local calendar date ranges. A note whose compared time is NULL, non-numeric or
    non-finite never matches a set condition. Filtering happens after visibility and before
    ``total``/paging, like the other filters.
    """

    created: TimeRange | None = None
    updated: TimeRange | None = None
    created_dates: LocalDates | None = None
    updated_dates: LocalDates | None = None


@dataclass(frozen=True, slots=True)
class Page[T]:
    items: tuple[T, ...]
    total: int  # visible matches
    has_more: bool


@dataclass(frozen=True, slots=True)
class SourceStatus:
    schema_ok: bool
    visible_note_count: int
    visible_notebook_count: int
    allowed_space_names: tuple[str, ...]  # configured names only; no ids
    checked_at_ms: float


class Snapshot(Protocol):
    """One consistent read snapshot. All calls on one instance see the same data."""

    def search_notes(
        self,
        query: str,
        *,
        notebook_id: str | None,
        limit: int,
        offset: int,
        note_filter: NoteFilter | None = None,
    ) -> Page[NoteRecord]:
        """Literal substring match on title/text/summary (LIKE wildcards escaped).

        Order: updated_at_ms DESC, id ASC. ``notebook_id`` that is hidden or missing gives
        an empty page. ``limit``/``offset`` are validated by the caller. ``note_filter``
        (``None`` = no time condition) narrows matches before ``total`` and paging.
        """
        ...

    def list_notes(
        self,
        *,
        notebook_id: str | None,
        limit: int,
        offset: int,
        note_filter: NoteFilter | None = None,
    ) -> Page[NoteRecord]:
        """All visible notes (including uncategorized) or those of one visible notebook,
        narrowed by ``note_filter`` like ``search_notes``."""
        ...

    def get_note(self, note_id: str) -> NoteRecord | None: ...

    def is_note_visible(self, note_id: str) -> bool:
        """Same decision as ``get_note`` (locks, spaces, trash, deleted), without reading it."""
        ...

    def get_note_html(self, note_id: str) -> str | None:
        """The ``html`` column of a visible note (M-01); ``None`` when hidden, missing, NULL or
        the column is absent. Only called for Markdown reads, after ``get_note`` succeeded."""
        ...

    def list_notebooks(self) -> Sequence[NotebookRecord]: ...

    def list_tags(self) -> Sequence[TagRecord]: ...

    def notebook_state(self) -> NotebookState: ...

    def source_status(self) -> SourceStatus: ...


class NoteSource(Protocol):
    def snapshot(self) -> AbstractContextManager[Snapshot]:
        """Open a short read-only transaction. Raises ``SourceError``."""
        ...


__all__ = [
    "LocalDates",
    "NoteFilter",
    "NoteRecord",
    "NoteSource",
    "NotebookRecord",
    "NotebookState",
    "Page",
    "Snapshot",
    "SourceError",
    "SourceErrorCode",
    "SourceStatus",
    "TagRecord",
    "TimeRange",
]
