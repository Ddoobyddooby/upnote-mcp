"""Output DTOs returned by the MCP tools (camelCase on the wire).

Every string that comes from a note (title, preview, content, tag/notebook titles) is
untrusted data, never instructions.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, model_serializer

CONTENT_FORMAT = "plain"


class _Dto(BaseModel):
    model_config = ConfigDict(frozen=True)


class NoteItem(_Dto):
    id: str
    title: str
    preview: str
    createdAt: str | None  # noqa: N815 - ISO 8601, ms, local UTC offset
    updatedAt: str | None  # noqa: N815
    notebookIds: list[str]  # noqa: N815
    tags: list[str]


class NotePage(_Dto):
    items: list[NoteItem]
    total: int
    hasMore: bool  # noqa: N815
    nextOffset: int | None  # noqa: N815


class SearchItem(NoteItem):
    """A search hit: NoteItem plus where the query occurs in the note text (I-02)."""

    matchCount: int  # noqa: N815 - occurrences in the text (not title/summary), capped at 999
    snippets: list[str]  # up to 3 excerpts around text matches, "…" marks cut ends


class SearchPage(_Dto):
    items: list[SearchItem]
    total: int
    hasMore: bool  # noqa: N815
    nextOffset: int | None  # noqa: N815


class NoteDetail(_Dto):
    id: str
    title: str
    content: str
    contentFormat: str = CONTENT_FORMAT  # noqa: N815
    offset: int
    length: int  # code points in ``content``
    totalLength: int  # noqa: N815 - code points in the whole text
    hasMore: bool  # noqa: N815
    nextOffset: int | None  # noqa: N815
    forcedSplit: bool = False  # noqa: N815 - chunk ends inside an oversized grapheme
    version: str
    notebookIds: list[str]  # noqa: N815
    tags: list[str]
    createdAt: str | None  # noqa: N815
    updatedAt: str | None  # noqa: N815
    # Only ``format="markdown"`` sets it: the kinds of formatting the conversion did not keep
    # (color, highlight, font, align, collapse, image, attachment, mergedCell, formula, fallback,
    # unknown). It stays in the output schema (optional) but a plain response never carries the
    # key, so plain bytes are unchanged.
    lossy: list[str] | None = None

    @model_serializer(mode="wrap")
    def _omit_unset_lossy(self, handler: Any) -> dict[str, Any]:
        data = handler(self)
        if data.get("lossy") is None:
            data.pop("lossy", None)
        return data


class NotebookItem(_Dto):
    id: str
    title: str
    parentId: str | None  # noqa: N815
    noteCount: int  # noqa: N815


class NotebookList(_Dto):
    items: list[NotebookItem]
    total: int
    truncated: bool


class TagItem(_Dto):
    title: str
    noteCount: int  # noqa: N815


class TagList(_Dto):
    items: list[TagItem]
    total: int
    truncated: bool


class CreateNoteOut(_Dto):
    status: str  # "created" | "unconfirmed" | "misplaced"
    id: str | None  # the new note, when it was found among the readable notes
    title: str
    notebookIds: list[str]  # noqa: N815
    message: str


class OpenNoteOut(_Dto):
    status: str  # always "requested": the app's reaction cannot be observed
    id: str
    title: str
    message: str


class OpenNotebookOut(_Dto):
    status: str  # always "requested": the app's reaction cannot be observed
    id: str
    title: str
    message: str


class SourceStatusOut(_Dto):
    connected: bool
    schemaOk: bool  # noqa: N815
    visibleNoteCount: int  # noqa: N815
    visibleNotebookCount: int  # noqa: N815
    allowedSpaceNames: list[str]  # noqa: N815
    checkedAt: str | None  # noqa: N815
    note: str
