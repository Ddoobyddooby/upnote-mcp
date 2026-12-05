"""Service layer: input validation, DTO mapping, chunking and size limits (F-01..F-06).

Design decisions (T-04):
- Lengths are Unicode code points. A cut never lands inside a grapheme cluster (combining
  marks, ZWJ sequences, variation selectors, skin tones, regional-indicator pairs, Hangul
  jamo, CRLF). Rule for ``get_note``: the cut is the closest boundary at or below the limit.
  If one grapheme is longer than the limit, that whole grapheme is returned as one chunk
  (``length`` may then exceed ``limit``). If that chunk would not fit the response cap, the
  chunk is split by force and ``forcedSplit`` is true: this is the only case where a chunk
  may end inside a grapheme. Titles, tags and previews are hard-capped (never exceed their
  limit): the cut goes backwards only, or is a plain cut if one grapheme exceeds the cap.
  This approximates UAX #29 without a dependency; the boundary samples in
  tests/fixtures/html_samples.py pin the behaviour.
- ``get_note.content`` is ``notes.text`` verbatim, including the first line that
  duplicates the title: stripping it would shift offsets away from the stored text and
  make "continue reading" depend on a heuristic. ``preview`` drops the duplicate line.
- ``preview`` is built from ``text`` (never ``summary``: it is not a text prefix).
- Serialized DTOs never exceed ``MAX_RESPONSE_BYTES`` (UTF-8 JSON). The MCP SDK sends the
  same payload as text and as structuredContent, so the wire size is about twice that.
  When a page is too big, items are dropped from the end and ``hasMore`` is set; the first
  item shrinks its tag/notebook lists before giving up with ``response_too_large``.
- ``get_note`` with ``offset > 0`` requires the ``version`` token of the first call.
- Protected and missing ids give the same ``not_found`` error.
- ``SourceError`` messages are never echoed; a fixed message per code is used instead.
"""

from __future__ import annotations

import hashlib
import logging
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Literal

from upnote_mcp.models import (
    NotebookItem,
    NotebookList,
    NoteDetail,
    NoteItem,
    NotePage,
    SourceStatusOut,
    TagItem,
    TagList,
)
from upnote_mcp.records import NoteRecord, NoteSource, Snapshot, SourceError

log = logging.getLogger("upnote_mcp")

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
MAX_OFFSET = 1_000_000
MAX_QUERY_LEN = 200
MAX_ID_LEN = 128
PREVIEW_LEN = 300
DEFAULT_CHUNK = 10_000
MAX_CHUNK = 10_000
MAX_TITLE_LEN = 500
MAX_TAG_LEN = 100
MAX_LIST_FIELD_ITEMS = 50
MAX_RESPONSE_BYTES = 64 * 1024
MAX_CLUSTER_SCAN = 2 * MAX_CHUNK


ErrorCode = Literal[
    "invalid_argument",
    "response_too_large",
    "not_found",
    "note_changed",
    "internal",
    "source_missing",
    "permission_denied",
    "schema_unsupported",
    "source_corrupt",
    "busy",
]

_SOURCE_MESSAGES: dict[str, str] = {
    "source_missing": "The UpNote data source was not found.",
    "permission_denied": "Permission to read the UpNote data source was denied.",
    "schema_unsupported": "The UpNote data source has an unsupported structure.",
    "source_corrupt": "The UpNote data source could not be read safely.",
    "busy": "The UpNote data source is busy. Try again shortly.",
}
NOT_FOUND_MESSAGE = "Note not found."


class ServiceError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code: ErrorCode = code
        self.message = message


# --------------------------------------------------------------------------- text helpers


def _is_extender(ch: str) -> bool:
    cp = ord(ch)
    if ch == "‍" or 0x1F3FB <= cp <= 0x1F3FF or 0xE0020 <= cp <= 0xE007F:
        return True
    if 0x1160 <= cp <= 0x11FF or 0xD7B0 <= cp <= 0xD7FF:  # Hangul V/T jamo
        return True
    return unicodedata.category(ch).startswith("M")


def _is_regional(ch: str) -> bool:
    return 0x1F1E6 <= ord(ch) <= 0x1F1FF


def _is_boundary(text: str, i: int) -> bool:
    """True when a cut between ``text[i-1]`` and ``text[i]`` stays outside a cluster."""
    if i <= 0 or i >= len(text):
        return True
    prev, cur = text[i - 1], text[i]
    if _is_extender(cur) or prev == "\u200d" or (prev == "\r" and cur == "\n"):
        return False
    if 0x1100 <= ord(prev) <= 0x115F and 0x1100 <= ord(cur) <= 0x115F:  # L + L jamo
        return False
    if _is_regional(cur) and _is_regional(prev):
        n = 0
        j = i - 1
        while j >= 0 and _is_regional(text[j]):
            n += 1
            j -= 1
        return n % 2 == 0
    return True


def cut_back(text: str, start: int, want_end: int) -> int | None:
    """Closest grapheme boundary in ``(start, want_end]``, or None if one grapheme fills it."""
    end = min(want_end, len(text))
    while end > start and not _is_boundary(text, end):
        end -= 1
    return end if end > start else None


def cluster_end(text: str, start: int, want_end: int) -> int | None:
    """First boundary at or after ``want_end`` within a bounded scan, else None."""
    end = min(want_end, len(text))
    limit = min(len(text), start + MAX_CLUSTER_SCAN)
    while end < limit and not _is_boundary(text, end):
        end += 1
    return end if _is_boundary(text, end) else None


def safe_cut(text: str, start: int, want_end: int) -> int:
    """End for ``text[start:want_end]``: back to a boundary, else the whole oversized grapheme."""
    back = cut_back(text, start, want_end)
    if back is not None:
        return back
    fwd = cluster_end(text, start, want_end)
    return fwd if fwd is not None else min(want_end, len(text))


def _clip(text: str, n: int) -> str:
    """Hard cap: at most ``n`` code points, on a boundary when possible."""
    if len(text) <= n:
        return text
    end = cut_back(text, 0, n)
    return text[: end if end is not None else n]


def iso_utc(ms: float | None) -> str | None:
    if ms is None:
        return None
    try:
        value = int(round(ms))
        dt = datetime.fromtimestamp(value // 1000, tz=UTC)
    except (OverflowError, OSError, ValueError):
        return None
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value % 1000:03d}Z"


def make_preview(title: str, text: str) -> str:
    first, sep, rest = text.partition("\n")
    body = rest if sep and first.strip() == title.strip() else text
    return _clip(body.lstrip(), PREVIEW_LEN)


def version_token(rec: NoteRecord) -> str:
    """Opaque change token: updatedAt + revision + a hash of the text (hash only here)."""
    digest = hashlib.sha256(rec.text.encode("utf-8", "surrogatepass")).hexdigest()[:16]
    upd = "n" if rec.updated_at_ms is None else str(int(round(rec.updated_at_ms)))
    rev = "n" if rec.revision is None else str(rec.revision)
    return f"v1.{upd}.{rev}.{digest}"


# ---------------------------------------------------------------------- validation


def _int(name: str, value: object, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ServiceError("invalid_argument", f"{name} must be an integer from {lo} to {hi}.")
    return value


def _check_id(name: str, value: object) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= MAX_ID_LEN
        or any(unicodedata.category(ch) == "Cc" for ch in value)
    ):
        raise ServiceError(
            "invalid_argument",
            f"{name} must be 1-{MAX_ID_LEN} characters without control characters.",
        )
    return value


def _opt_id(name: str, value: object) -> str | None:
    return None if value is None else _check_id(name, value)


def _query(value: object) -> str:
    if not isinstance(value, str) or "\x00" in value:
        raise ServiceError("invalid_argument", "query must be text.")
    q = value.strip()
    if not q:
        raise ServiceError("invalid_argument", "query must not be empty or whitespace only.")
    if len(q) > MAX_QUERY_LEN:
        raise ServiceError("invalid_argument", f"query must be at most {MAX_QUERY_LEN} characters.")
    return q


# ---------------------------------------------------------------------------- service


class NoteService:
    def __init__(self, source: NoteSource) -> None:
        self._source = source

    @contextmanager
    def _snap(self) -> Iterator[Snapshot]:
        try:
            with self._source.snapshot() as snap:
                yield snap
        except SourceError as err:
            code = err.code if err.code in _SOURCE_MESSAGES else "internal"
            msg = _SOURCE_MESSAGES.get(code, "Internal error.")
            raise ServiceError(code, msg) from None  # type: ignore[arg-type]

    # -- notes -------------------------------------------------------------------

    def search_notes(
        self,
        query: str,
        notebook_id: str | None = None,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
    ) -> NotePage:
        q = _query(query)
        nb = _opt_id("notebook_id", notebook_id)
        lim = _int("limit", limit, 1, MAX_LIMIT)
        off = _int("offset", offset, 0, MAX_OFFSET)
        with self._snap() as snap:
            page = snap.search_notes(q, notebook_id=nb, limit=lim, offset=off)
        return self._note_page(page.items, page.total, page.has_more, off)

    def list_notes(
        self, notebook_id: str | None = None, limit: int = DEFAULT_LIMIT, offset: int = 0
    ) -> NotePage:
        nb = _opt_id("notebook_id", notebook_id)
        lim = _int("limit", limit, 1, MAX_LIMIT)
        off = _int("offset", offset, 0, MAX_OFFSET)
        with self._snap() as snap:
            page = snap.list_notes(notebook_id=nb, limit=lim, offset=off)
        return self._note_page(page.items, page.total, page.has_more, off)

    def get_note(
        self,
        note_id: str,
        offset: int = 0,
        limit: int = DEFAULT_CHUNK,
        version: str | None = None,
    ) -> NoteDetail:
        nid = _check_id("note_id", note_id)
        off = _int("offset", offset, 0, MAX_OFFSET * 100)
        lim = _int("limit", limit, 1, MAX_CHUNK)
        if version is not None and (not isinstance(version, str) or len(version) > 128):
            raise ServiceError("invalid_argument", "version must be the token from a prior call.")
        if off > 0 and version is None:
            raise ServiceError(
                "invalid_argument",
                "version is required when offset > 0: pass the version returned by the first call.",
            )
        with self._snap() as snap:  # fresh snapshot: visibility is re-checked on every call
            rec = snap.get_note(nid)
        if rec is None:
            raise ServiceError("not_found", NOT_FOUND_MESSAGE)
        token = version_token(rec)
        if version is not None and version != token:
            raise ServiceError(
                "note_changed",
                "The note changed since it was first read. Restart reading from offset 0.",
            )
        total = len(rec.text)
        if off > total:
            raise ServiceError("invalid_argument", "offset is beyond the end of the note.")
        return self._fit_detail(rec, token, off, lim, total)

    @staticmethod
    def _detail(
        rec: NoteRecord, token: str, off: int, end: int, total: int, forced: bool, k: int
    ) -> NoteDetail:
        content = rec.text[off:end]
        more = end < total
        return NoteDetail(
            id=rec.id,
            title=_clip(rec.title, MAX_TITLE_LEN),
            content=content,
            offset=off,
            length=len(content),
            totalLength=total,
            hasMore=more,
            nextOffset=end if more else None,
            forcedSplit=forced,
            version=token,
            notebookIds=list(rec.notebook_ids[:k]),
            tags=[_clip(t, MAX_TAG_LEN) for t in rec.tag_titles[:k]],
            createdAt=iso_utc(rec.created_at_ms),
            updatedAt=iso_utc(rec.updated_at_ms),
        )

    def _fit_detail(
        self, rec: NoteRecord, token: str, off: int, lim: int, total: int
    ) -> NoteDetail:
        """Chunk ending on a grapheme boundary, shrunk until the DTO fits the response cap."""
        allow_forward = True
        k = MAX_LIST_FIELD_ITEMS
        while True:
            forced = False
            back = fwd = None
            if off >= total:
                end = off
            else:
                back = cut_back(rec.text, off, off + lim)
                fwd = (
                    cluster_end(rec.text, off, off + lim)
                    if back is None and allow_forward
                    else None
                )
                end = back if back is not None else fwd
                if end is None:  # one grapheme the cap cannot hold: split it by force
                    end, forced = min(off + lim, total), True
            dto = self._detail(rec, token, off, end, total, forced, k)
            if _size(dto) <= MAX_RESPONSE_BYTES:
                return dto
            if back is None and fwd is not None:
                allow_forward = False  # the oversized grapheme itself does not fit
            elif lim > 1:
                lim = max(1, lim * 3 // 4)
            elif k > 0:
                k //= 2  # content is minimal; shrink the metadata lists instead
            else:
                raise ServiceError("response_too_large", "The response is too large to return.")

    def _note_page(
        self, items: tuple[NoteRecord, ...], total: int, has_more: bool, off: int
    ) -> NotePage:
        k = MAX_LIST_FIELD_ITEMS
        while True:
            dtos = [self._item(r, k) for r in items]
            kept, trimmed = _fit_items(
                dtos, lambda xs: _size(_page(xs, total, True, off + len(xs)))
            )
            if kept or not dtos:
                break
            if k == 0:
                raise ServiceError("response_too_large", "The response is too large to return.")
            k //= 2  # first item alone is too big: shrink its tag/notebook lists
        more = has_more or trimmed
        return _page(kept, total, more, off + len(kept) if more else None)

    @staticmethod
    def _item(r: NoteRecord, k: int = MAX_LIST_FIELD_ITEMS) -> NoteItem:
        return NoteItem(
            id=r.id,
            title=_clip(r.title, MAX_TITLE_LEN),
            preview=make_preview(r.title, r.text),
            updatedAt=iso_utc(r.updated_at_ms),
            notebookIds=list(r.notebook_ids[:k]),
            tags=[_clip(t, MAX_TAG_LEN) for t in r.tag_titles[:k]],
        )

    # -- notebooks / tags / status ------------------------------------------------

    def list_notebooks(self) -> NotebookList:
        with self._snap() as snap:
            recs = list(snap.list_notebooks())
        dtos = [
            NotebookItem(
                id=r.id,
                title=_clip(r.title, MAX_TITLE_LEN),
                parentId=r.parent_id,
                noteCount=r.note_count,
            )
            for r in recs
        ]
        kept, trimmed = _fit_items(
            dtos, lambda xs: _size(NotebookList(items=xs, total=len(dtos), truncated=True))
        )
        _require_some(dtos, kept)
        return NotebookList(items=kept, total=len(dtos), truncated=trimmed)

    def list_tags(self) -> TagList:
        with self._snap() as snap:
            recs = list(snap.list_tags())
        dtos = [TagItem(title=_clip(r.title, MAX_TAG_LEN), noteCount=r.note_count) for r in recs]
        kept, trimmed = _fit_items(
            dtos, lambda xs: _size(TagList(items=xs, total=len(dtos), truncated=True))
        )
        _require_some(dtos, kept)
        return TagList(items=kept, total=len(dtos), truncated=trimmed)

    def get_source_status(self) -> SourceStatusOut:
        with self._snap() as snap:
            st = snap.source_status()
        return SourceStatusOut(
            connected=True,
            schemaOk=st.schema_ok,
            visibleNoteCount=st.visible_note_count,
            visibleNotebookCount=st.visible_notebook_count,
            allowedSpaceNames=[
                _clip(n, MAX_TAG_LEN) for n in st.allowed_space_names[:MAX_LIST_FIELD_ITEMS]
            ],
            checkedAt=iso_utc(st.checked_at_ms),
            note="Reflects the local database at read time; cloud sync is not guaranteed complete.",
        )


# ------------------------------------------------------------------------------ utils


def _size(dto: object) -> int:
    return len(dto.model_dump_json().encode("utf-8"))  # type: ignore[attr-defined]


def _page(items: list[NoteItem], total: int, more: bool, next_offset: int | None) -> NotePage:
    return NotePage(
        items=items, total=total, hasMore=more, nextOffset=next_offset if more else None
    )


def _require_some(all_items: list, kept: list) -> None:
    if all_items and not kept:
        raise ServiceError("response_too_large", "The response is too large to return.")


def _fit_items[T](items: list[T], size_of: Callable[[list[T]], int]) -> tuple[list[T], bool]:
    """Longest prefix whose serialized size fits the cap; empty if even one item does not."""
    if size_of(items) <= MAX_RESPONSE_BYTES:
        return items, False
    lo, hi, best = 1, len(items) - 1, 0
    while lo <= hi:
        mid = (lo + hi) // 2
        if size_of(items[:mid]) <= MAX_RESPONSE_BYTES:
            best, lo = mid, mid + 1
        else:
            hi = mid - 1
    return items[:best], True


def safe_call[R](fn: Callable[[], R]) -> R:
    """Run a service call; unexpected exceptions become a generic ``internal`` error."""
    try:
        return fn()
    except ServiceError:
        raise
    except Exception as exc:
        log.warning("internal error (%s)", type(exc).__name__)  # no message: may hold data
        raise ServiceError("internal", "Internal error.") from None
