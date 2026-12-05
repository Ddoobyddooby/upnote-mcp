"""In-memory NoteSource for service/tool tests (no SQLite). Mimics the records contract."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from upnote_mcp.records import (
    NotebookRecord,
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


class FakeSource:
    """``visible`` notes are returned; ``hidden`` ones behave exactly like missing ids."""

    def __init__(self, visible: list[NoteRecord], hidden: list[NoteRecord] | None = None) -> None:
        self.visible = list(visible)
        self.hidden = list(hidden or [])
        self.enter_error: SourceError | Exception | None = None
        self.calls: list[tuple] = []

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

    def search_notes(self, query, *, notebook_id, limit, offset):
        self.src.calls.append(("search", query, notebook_id, limit, offset))
        q = query.lower()
        hits = [
            n
            for n in self.src.visible
            if q in n.title.lower() or q in n.text.lower()
            if notebook_id is None or notebook_id in n.notebook_ids
        ]
        return self._page(hits, limit, offset)

    def list_notes(self, *, notebook_id, limit, offset):
        self.src.calls.append(("list", notebook_id, limit, offset))
        items = [
            n for n in self.src.visible if notebook_id is None or notebook_id in n.notebook_ids
        ]
        return self._page(items, limit, offset)

    def get_note(self, note_id):
        return next((n for n in self.src.visible if n.id == note_id), None)

    def list_notebooks(self):
        return [NotebookRecord("nb1", "Notebook", None, 1)]

    def list_tags(self):
        return [TagRecord("tag", 1)]

    def source_status(self):
        return SourceStatus(True, len(self.src.visible), 1, ("Space",), 1_700_000_000_000.0)
