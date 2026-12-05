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


@dataclass(frozen=True, slots=True)
class TagRecord:
    title: str  # without leading '#'
    note_count: int  # visible notes only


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
        self, query: str, *, notebook_id: str | None, limit: int, offset: int
    ) -> Page[NoteRecord]:
        """Literal substring match on title/text/summary (LIKE wildcards escaped).

        Order: updated_at_ms DESC, id ASC. ``notebook_id`` that is hidden or missing gives
        an empty page. ``limit``/``offset`` are validated by the caller.
        """
        ...

    def list_notes(self, *, notebook_id: str | None, limit: int, offset: int) -> Page[NoteRecord]:
        """All visible notes (including uncategorized) or those of one visible notebook."""
        ...

    def get_note(self, note_id: str) -> NoteRecord | None: ...

    def list_notebooks(self) -> Sequence[NotebookRecord]: ...

    def list_tags(self) -> Sequence[TagRecord]: ...

    def source_status(self) -> SourceStatus: ...


class NoteSource(Protocol):
    def snapshot(self) -> AbstractContextManager[Snapshot]:
        """Open a short read-only transaction. Raises ``SourceError``."""
        ...


__all__ = [
    "NoteRecord",
    "NoteSource",
    "NotebookRecord",
    "Page",
    "Snapshot",
    "SourceError",
    "SourceErrorCode",
    "SourceStatus",
    "TagRecord",
]
