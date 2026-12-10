"""In-memory NoteSource for service/tool tests (no SQLite). Mimics the records contract."""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager

from upnote_mcp.records import (
    NotebookRecord,
    NotebookState,
    NoteFilter,
    NoteRecord,
    Page,
    SourceError,
    SourceStatus,
    TagRecord,
)


def note(nid: str, title: str = "T", text: str | None = None, **kw) -> NoteRecord:
    return NoteRecord(
        id=nid,
        title=title,
        text=f"{title}\nbody of {nid}" if text is None else text,
        created_at_ms=kw.get("created", 1_700_000_000_000.0),
        updated_at_ms=kw.get("updated", 1_700_000_123_456.0),
        revision=kw.get("revision", 1),
        notebook_ids=tuple(kw.get("notebooks", ())),
        tag_titles=tuple(kw.get("tags", ())),
    )


def _in_range(value: float | None, rng) -> bool:
    if rng is None:
        return True
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return False
    return (rng.start_ms is None or value >= rng.start_ms) and (
        rng.end_ms is None or value < rng.end_ms
    )


def _on_dates(value: float | None, dates) -> bool:
    if dates is None:
        return True
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return False
    return dates.contains(value)


def _matches(n: NoteRecord, flt: NoteFilter | None) -> bool:
    return flt is None or (
        _in_range(n.created_at_ms, flt.created)
        and _in_range(n.updated_at_ms, flt.updated)
        and _on_dates(n.created_at_ms, flt.created_dates)
        and _on_dates(n.updated_at_ms, flt.updated_dates)
    )


class FakeSource:
    """``visible`` notes are returned; ``hidden`` ones behave exactly like missing ids."""

    def __init__(self, visible: list[NoteRecord], hidden: list[NoteRecord] | None = None) -> None:
        self.visible = list(visible)
        self.hidden = list(hidden or [])
        self.notebooks: list[NotebookRecord] | None = None  # None: one default notebook
        self.other_spaces = False  # C-02 safeguards: a non-default space exists
        self.app_db = True  # the source is the app's own database
        self.extra_notebook_ids: set[str] = set()  # rows hidden from list_notebooks
        self.state_error: Exception | None = None
        self.enter_error: SourceError | Exception | None = None
        self.calls: list[tuple] = []
        self.html: dict[str, str | None] = {}  # M-01: html column per note id (default NULL)

    @contextmanager
    def snapshot(self) -> Iterator[FakeSnapshot]:
        if self.enter_error is not None:
            raise self.enter_error
        yield FakeSnapshot(self)


class FakeSnapshot:
    def __init__(self, src: FakeSource) -> None:
        self.src = src

    def _page(self, notes: list[NoteRecord], limit: int, offset: int) -> Page[NoteRecord]:
        notes = sorted(notes, key=lambda n: (-(n.updated_at_ms or 0), n.id))
        chunk = notes[offset : offset + limit]
        return Page(tuple(chunk), len(notes), offset + len(chunk) < len(notes))

    def search_notes(self, query, *, notebook_id, limit, offset, note_filter=None):
        self.src.calls.append(("search", query, notebook_id, limit, offset, note_filter))
        q = query.lower()
        hits = [
            n
            for n in self.src.visible
            if q in n.title.lower() or q in n.text.lower()
            if notebook_id is None or notebook_id in n.notebook_ids
            if _matches(n, note_filter)
        ]
        return self._page(hits, limit, offset)

    def list_notes(self, *, notebook_id, limit, offset, note_filter=None):
        self.src.calls.append(("list", notebook_id, limit, offset, note_filter))
        items = [
            n
            for n in self.src.visible
            if (notebook_id is None or notebook_id in n.notebook_ids) and _matches(n, note_filter)
        ]
        return self._page(items, limit, offset)

    def get_note(self, note_id):
        return next((n for n in self.src.visible if n.id == note_id), None)

    def is_note_visible(self, note_id):
        return any(n.id == note_id for n in self.src.visible)

    def get_note_html(self, note_id):
        self.src.calls.append(("html", note_id))
        if not self.is_note_visible(note_id):
            return None
        return self.src.html.get(note_id)

    def list_notebooks(self):
        if self.src.notebooks is not None:
            return list(self.src.notebooks)
        return [NotebookRecord("nb1", "Notebook", None, 1)]

    def notebook_state(self):
        if self.src.state_error is not None:
            raise self.src.state_error
        ids = {n.id for n in self.list_notebooks()} | self.src.extra_notebook_ids
        return NotebookState(self.src.other_spaces, self.src.app_db, frozenset(ids))

    def list_tags(self):
        return [TagRecord("tag", 1)]

    def source_status(self):
        return SourceStatus(True, len(self.src.visible), 1, ("Space",), 1_700_000_000_000.0)
