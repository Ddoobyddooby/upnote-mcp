"""Service layer: input validation, DTO mapping, chunking and size limits (F-01..F-06).

Design decisions (T-04):
- Lengths are Unicode code points. A cut never lands inside a grapheme cluster (combining
  marks, ZWJ sequences, variation selectors, skin tones, regional-indicator pairs, Hangul
  jamo, CRLF) except in one case. Chunk rule for ``get_note``: a chunk NEVER exceeds
  ``limit`` code points; it ends at the last grapheme boundary inside the window. If the
  window holds no boundary at all (one grapheme longer than ``limit``), it is cut exactly at
  ``limit`` and ``forcedSplit`` is true. Titles, tags and previews follow the same hard
  cap. This approximates UAX #29 without a dependency; the boundary samples in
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
- Date filters (I-01): input is parsed and converted to a half-open ``TimeRange`` in
  ``upnote_mcp/timefilter.py`` (formats, 40-character cap, years 1970-2100, DST rule are
  documented there). Response times carry the local UTC offset of the injected ``tz`` (or the
  system zone); non-finite/out-of-range times stay null. ``version`` tokens are zone-independent.
- ``SourceError`` messages are never echoed; a fixed message per code is used instead.
- ``create_note`` (C-01) never writes the database: it opens UpNote's URL scheme, then looks
  for the new note read-only. Not found in time means ``unconfirmed``, never a retry, so a
  slow app cannot cause duplicates. Without a notebook the note is uncategorized. With
  ``notebook_id``/``notebook`` (C-02) the server sends the notebook's top-down title path, but
  only when the app would reach exactly that notebook (it creates every unknown step), and it
  checks the new note's notebook afterwards: ``misplaced`` when it landed elsewhere.
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta, tzinfo
from itertools import islice
from typing import Literal

from upnote_mcp.create import (
    MAX_URL_LEN,
    OpenError,
    body_key,
    note_url,
    open_note_url,
    open_notebook_url,
    open_url,
    open_url_foreground,
    stored_body_key,
)
from upnote_mcp.markdown import MarkdownError, text_to_markdown, to_markdown
from upnote_mcp.models import (
    CreateNoteOut,
    NotebookItem,
    NotebookList,
    NoteDetail,
    NoteItem,
    NotePage,
    OpenNotebookOut,
    OpenNoteOut,
    SearchItem,
    SearchPage,
    SourceStatusOut,
    TagItem,
    TagList,
)
from upnote_mcp.records import (
    LocalDates,
    NotebookRecord,
    NotebookState,
    NoteFilter,
    NoteRecord,
    NoteSource,
    Snapshot,
    SourceError,
    TimeRange,
)
from upnote_mcp.template import Signature, TemplateError, format_signature, sanitize_template
from upnote_mcp.timefilter import BadTime, format_time, parse_bound, system_zone, time_ms

log = logging.getLogger("upnote_mcp")
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
MAX_OFFSET = 1_000_000
MAX_QUERY_LEN = 200
MAX_ID_LEN = 128
PREVIEW_LEN = 300
MAX_MATCH_COUNT = 999
MAX_SNIPPETS = 3
SNIPPET_BEFORE = 40  # code points of context before a match
SNIPPET_AFTER = 160  # code points of context after a match
MAX_SKIPPED_MATCHES = 8  # distinct unexcerptable regions tried before giving up
MAX_SNIPPET_LEN = 600  # per excerpt, ellipses included
_LONE_SURROGATE = re.compile("[\ud800-\udfff]")
DEFAULT_CHUNK = 10_000
MAX_CHUNK = 10_000
MAX_TITLE_LEN = 500
MAX_TAG_LEN = 100
MAX_LIST_FIELD_ITEMS = 50
MAX_RESPONSE_BYTES = 64 * 1024
CREATE_WAIT_S = 10.0
CREATE_POLL_S = 0.5
CREATE_WINDOW_MS = 60_000  # notes created this long before the call count as "existing"
CREATE_SKEW_MS = 2_000  # clock slack: a new note was created at most this long before the call
MAX_CANDIDATES = 20  # ambiguous_notebook lists at most this many notebooks
MAX_PATH_DEPTH = 50  # a shown path stops here (visible notebooks cannot loop)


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
    "app_unavailable",
    "notebook_not_found",
    "ambiguous_notebook",
    "notebook_unaddressable",
    "space_uncertain",
]

_SOURCE_MESSAGES: dict[str, str] = {
    "source_missing": "The UpNote data source was not found.",
    "permission_denied": (
        "Permission to read the UpNote data source was denied. On macOS, privacy protection (TCC) "
        "may have blocked it: the Python that runs upnote-mcp may need Full Disk Access. "
        "Run `upnote-mcp --diagnose` in a terminal for the steps."
    ),
    "schema_unsupported": "The UpNote data source has an unsupported structure.",
    "source_corrupt": "The UpNote data source could not be read safely.",
    "busy": "The UpNote data source is busy. Try again shortly.",
}
NOT_FOUND_MESSAGE = "Note not found."
NOTEBOOK_NOT_FOUND_MESSAGE = "Notebook not found."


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


def _is_lead_jamo(ch: str) -> bool:
    cp = ord(ch)
    return 0x1100 <= cp <= 0x115F or 0xA960 <= cp <= 0xA97C


def _is_boundary(text: str, i: int) -> bool:
    """True when a cut between ``text[i-1]`` and ``text[i]`` stays outside a cluster."""
    if i <= 0 or i >= len(text):
        return True
    prev, cur = text[i - 1], text[i]
    if _is_extender(cur) or prev == "\u200d" or (prev == "\r" and cur == "\n"):
        return False
    if _is_lead_jamo(prev) and _is_lead_jamo(cur):  # L + L jamo (incl. extended-A)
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


def safe_cut(text: str, start: int, want_end: int) -> int:
    """End for ``text[start:want_end]``: last boundary in the window, else a forced cut."""
    back = cut_back(text, start, want_end)
    return back if back is not None else min(want_end, len(text))


def _clip(text: str, n: int) -> str:
    """Hard cap: at most ``n`` code points, on a boundary when possible."""
    if len(text) <= n:
        return text
    end = cut_back(text, 0, n)
    return text[: end if end is not None else n]


# ------------------------------------------------------------------- search excerpts


def find_matches(text: str, query: str) -> tuple[int, list[tuple[int, int]]]:
    """Non-overlapping literal matches from the left, ASCII-case-insensitive (like LIKE).

    ``re.ASCII | re.IGNORECASE`` folds only A-Z/a-z, so non-ASCII letters stay
    case-sensitive and positions are code-point offsets into ``text``.
    Returns ``(count capped at MAX_MATCH_COUNT, spans of the counted matches)``.
    """
    pattern = re.compile(re.escape(query), re.ASCII | re.IGNORECASE)
    spans = [m.span() for m in islice(pattern.finditer(text), MAX_MATCH_COUNT)]
    return len(spans), spans


def _down(text: str, i: int, limit: int) -> int | None:
    """Nearest cluster boundary at or before ``i`` within ``limit`` steps, else ``None``."""
    i = max(0, min(i, len(text)))
    low = max(0, i - limit)
    while i >= low:
        if _is_boundary(text, i):
            return i
        i -= 1
    return None


def _up(text: str, i: int, limit: int) -> int | None:
    """Nearest cluster boundary at or after ``i`` within ``limit`` steps, else ``None``."""
    i = max(0, min(i, len(text)))
    high = min(len(text), i + limit)
    while i <= high:
        if _is_boundary(text, i):
            return i
        i += 1
    return None


def _span_size(start: int, end: int, n: int) -> int:
    return (1 if start > 0 else 0) + (end - start) + (1 if end < n else 0)


def _window(text: str, s: int, e: int) -> tuple[int, int] | None:
    """Snapped excerpt window ``(start, end)`` for the match ``[s, e)`` within the cap.

    The match's own clusters get their budget first; context on either side that does not
    fit (or whose cluster is too large) is dropped. ``None`` when the match's clusters alone
    exceed ``MAX_SNIPPET_LEN`` (the match cannot be excerpted without cutting a cluster).
    """
    n = len(text)
    a = _down(text, s, MAX_SNIPPET_LEN)
    b = _up(text, e, MAX_SNIPPET_LEN)
    if a is None or b is None or _span_size(a, b, n) > MAX_SNIPPET_LEN:
        return None
    start = _down(text, max(0, s - SNIPPET_BEFORE), MAX_SNIPPET_LEN)
    end = _up(text, e + SNIPPET_AFTER, MAX_SNIPPET_LEN)
    start = a if start is None else start
    end = b if end is None else end
    for left in (start, a):  # keep the left context if the match still fits with it
        end2 = _fit_end(text, left, b, end)
        if _span_size(left, end2, n) <= MAX_SNIPPET_LEN:
            return left, end2
    return a, b


def _dead_zone(text: str, s: int, e: int) -> int:
    """After ``_window`` failed for ``[s, e)``: matches starting before the returned offset
    sit in the same unbroken region and would fail too, so they can be skipped unseen."""
    if _down(text, s, MAX_SNIPPET_LEN) is None:  # oversized cluster around the match start
        end = _up(text, s, MAX_SNIPPET_LEN)
        return end if end is not None else s + MAX_SNIPPET_LEN + 1
    if _up(text, e, MAX_SNIPPET_LEN) is None:  # no boundary for 600 code points after it
        return e + MAX_SNIPPET_LEN + 1
    return s + 1  # the match itself is too long: only this one is known to fail


def _fit_end(text: str, start: int, anchor_end: int, end: int) -> int:
    """``end`` itself if the excerpt fits, else the last boundary that fits (>= anchor_end)."""
    n = len(text)
    if _span_size(start, end, n) <= MAX_SNIPPET_LEN:
        return end
    room = start + MAX_SNIPPET_LEN - (1 if start > 0 else 0) - 1  # one slot for the "…"
    cut = _down(text, room, MAX_SNIPPET_LEN) if room >= anchor_end else None
    return cut if cut is not None and cut >= anchor_end else anchor_end


def _render(text: str, start: int, end: int) -> str:
    out = ("…" if start > 0 else "") + text[start:end] + ("…" if end < len(text) else "")
    return _LONE_SURROGATE.sub("\ufffd", out)


def make_snippets(text: str, spans: list[tuple[int, int]]) -> list[str]:
    """Up to ``MAX_SNIPPETS`` excerpts, each holding at least one whole match.

    Walk the matches left to right: snap each one's window (a match that cannot be excerpted
    is skipped), merge it into the previous window when they overlap or touch and the union
    still fits the cap, otherwise keep it as its own window starting no earlier than the
    previous one ends. Stops once ``MAX_SNIPPETS`` windows are final.
    """
    n = len(text)
    windows: list[tuple[int, int]] = []
    skipped = 0  # distinct unexcerptable regions seen so far
    blocked_until = 0  # matches starting before this offset lie in a known dead region
    for s, e in spans:
        if s < blocked_until:
            continue
        if len(windows) == MAX_SNIPPETS and s - SNIPPET_BEFORE - MAX_SNIPPET_LEN > windows[-1][1]:
            break  # cannot reach back into the last window any more
        win = _window(text, s, e)
        if win is None:
            skipped += 1
            blocked_until = _dead_zone(text, s, e)
            if skipped > MAX_SKIPPED_MATCHES:
                break  # pathological text: stop paying for hopeless matches
            continue
        start, end = win
        if windows and start <= windows[-1][1]:
            last_start, last_end = windows[-1]
            if _span_size(last_start, max(end, last_end), n) <= MAX_SNIPPET_LEN:
                windows[-1] = (last_start, max(end, last_end))
                continue
            if last_end > _down(text, s, MAX_SNIPPET_LEN) or last_end >= end:
                continue  # the match overlaps the previous excerpt: already (partly) shown
            start = last_end  # separate window, never overlapping the previous one
        if len(windows) == MAX_SNIPPETS:
            continue  # only merging into the last window is still possible
        windows.append((start, end))
    return [_render(text, a, b) for a, b in windows]


def make_preview(title: str, text: str) -> str:
    first, sep, rest = text.partition("\n")
    body = rest if sep and first.strip() == title.strip() else text
    return _clip(body.lstrip(), PREVIEW_LEN)


def version_token(rec: NoteRecord, markdown: str | None = None) -> str:
    """Opaque change token: updatedAt + revision + a hash of the text (hash only here).

    For a Markdown read the hash covers the converted string and the prefix differs ("v1m"), so
    chunks of the two formats never mix: the other format's token gives ``note_changed``.
    """
    body = rec.text if markdown is None else markdown
    digest = hashlib.sha256(body.encode("utf-8", "surrogatepass")).hexdigest()[:16]
    if rec.updated_at_ms is None:
        upd = "n"
    else:  # non-finite/out-of-range times get a fixed marker; the text hash still detects edits
        value = time_ms(rec.updated_at_ms)
        upd = "na" if value is None else str(value)
    rev = "n" if rec.revision is None else str(rec.revision)
    return f"v1.{upd}.{rev}.{digest}" if markdown is None else f"v1m.{upd}.{rev}.{digest}"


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


_DATE_HELP = (
    "must be YYYY-MM-DD or an ISO 8601 time YYYY-MM-DDTHH:MM[:SS[.fff]] with an optional "
    "Z or ±HH:MM suffix (years 1970-2100, at most 40 characters)."
)


def _conditions(
    prefix: str, start: object, end: object, tz: tzinfo | None
) -> tuple[TimeRange | None, LocalDates | None]:
    """Split one from/to pair into an instant range and a local-date range (both AND-ed)."""
    bounds: list[date | int | None] = []
    for name, value, is_to in ((f"{prefix}_from", start, False), (f"{prefix}_to", end, True)):
        if value is None:
            bounds.append(None)
            continue
        try:
            bounds.append(parse_bound(value, is_to=is_to, tz=tz))
        except BadTime:
            raise ServiceError("invalid_argument", f"{name} {_DATE_HELP}") from None
    lo, hi = bounds
    first = lo if isinstance(lo, date) else None
    last = hi if isinstance(hi, date) else None
    t_lo = lo if isinstance(lo, int) else None
    t_hi = hi if isinstance(hi, int) else None
    if first is not None and last is not None and first > last:
        raise ServiceError("invalid_argument", f"{prefix}_from must not be after {prefix}_to.")
    if t_lo is not None and t_hi is not None and t_lo >= t_hi:
        raise ServiceError("invalid_argument", f"{prefix}_from must not be after {prefix}_to.")
    # Mixed pair: reject only when no instant can satisfy both sides, judged leniently
    # (midnight read with fold=0 and fold=1; the more generous reading wins).
    if first is not None and t_hi is not None:
        start = _midnight_ms(first, tz, earliest=True)
        if start is not None and start > t_hi - 1:
            raise ServiceError("invalid_argument", f"{prefix}_from must not be after {prefix}_to.")
    if last is not None and t_lo is not None:
        end = _midnight_ms(last + timedelta(days=1), tz, earliest=False)
        if end is not None and end <= t_lo:
            raise ServiceError("invalid_argument", f"{prefix}_from must not be after {prefix}_to.")
    rng = None if t_lo is None and t_hi is None else TimeRange(_f(t_lo), _f(t_hi))
    dates = None if first is None and last is None else LocalDates(first, last, tz)
    return rng, dates


def _midnight_ms(day: date, tz: tzinfo | None, *, earliest: bool) -> int | None:
    """Epoch ms of local 00:00 of ``day``: the earlier/later of its fold=0 and fold=1 readings.

    ``None`` when the platform cannot convert it (the caller then does not reject)."""
    stamps = []
    for fold in (0, 1):
        naive = datetime.combine(day, datetime.min.time()).replace(fold=fold)
        try:
            if tz is None:
                stamps.append(int(naive.timestamp()) * 1000)
            else:
                stamps.append(((naive.replace(tzinfo=tz) - _EPOCH) // timedelta(seconds=1)) * 1000)
        except (OverflowError, OSError, ValueError):
            return None
    return min(stamps) if earliest else max(stamps)


def _f(value: int | None) -> float | None:
    return None if value is None else float(value)


def _note_filter(
    tz: tzinfo | None,
    created_from: object,
    created_to: object,
    updated_from: object,
    updated_to: object,
) -> NoteFilter | None:
    created, created_dates = _conditions("created", created_from, created_to, tz)
    updated, updated_dates = _conditions("updated", updated_from, updated_to, tz)
    if not (created or updated or created_dates or updated_dates):
        return None
    return NoteFilter(created, updated, created_dates, updated_dates)


def _filter_kw(flt: NoteFilter | None) -> dict[str, NoteFilter]:
    """Pass ``note_filter`` only when set, so a filter-less call is identical to before I-01."""
    return {} if flt is None else {"note_filter": flt}


# ---------------------------------------------------------------------------- service


class NoteService:
    def __init__(
        self,
        source: NoteSource,
        tz: tzinfo | None = None,
        opener: Callable[[str], None] = open_url,
        wait_s: float = CREATE_WAIT_S,
        poll_s: float = CREATE_POLL_S,
        launcher: Callable[[str], None] = open_url_foreground,
    ) -> None:
        """``tz``: zone for date filters and response times; None = the computer's local zone.

        ``opener``/``wait_s``/``poll_s``: how ``create_note`` opens the URL and how long it
        looks for the result; ``launcher``: how ``open_note`` opens its URL in the foreground
        (tests inject them so no real app is opened).
        """
        self._source = source
        self._tz = tz if tz is not None else system_zone()
        self._opener = opener
        self._wait_s = wait_s
        self._poll_s = poll_s
        self._launcher = launcher

    def _t(self, ms: float | None) -> str | None:
        return format_time(ms, self._tz)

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
        created_from: str | None = None,
        created_to: str | None = None,
        updated_from: str | None = None,
        updated_to: str | None = None,
    ) -> SearchPage:
        q = _query(query)
        nb = _opt_id("notebook_id", notebook_id)
        lim = _int("limit", limit, 1, MAX_LIMIT)
        off = _int("offset", offset, 0, MAX_OFFSET)
        flt = _note_filter(self._tz, created_from, created_to, updated_from, updated_to)
        with self._snap() as snap:
            page = snap.search_notes(q, notebook_id=nb, limit=lim, offset=off, **_filter_kw(flt))
        return self._search_page(q, page.items, page.total, page.has_more, off)

    def list_notes(
        self,
        notebook_id: str | None = None,
        limit: int = DEFAULT_LIMIT,
        offset: int = 0,
        created_from: str | None = None,
        created_to: str | None = None,
        updated_from: str | None = None,
        updated_to: str | None = None,
    ) -> NotePage:
        nb = _opt_id("notebook_id", notebook_id)
        lim = _int("limit", limit, 1, MAX_LIMIT)
        off = _int("offset", offset, 0, MAX_OFFSET)
        flt = _note_filter(self._tz, created_from, created_to, updated_from, updated_to)
        with self._snap() as snap:
            page = snap.list_notes(notebook_id=nb, limit=lim, offset=off, **_filter_kw(flt))
        return self._note_page(page.items, page.total, page.has_more, off)

    def get_note(
        self,
        note_id: str,
        offset: int = 0,
        limit: int = DEFAULT_CHUNK,
        version: str | None = None,
        format: str = "plain",  # noqa: A002 - the tool argument name
    ) -> NoteDetail:
        if format not in ("plain", "markdown"):
            raise ServiceError("invalid_argument", "format must be 'plain' or 'markdown'.")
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
        body, lossy = None, None
        with self._snap() as snap:  # fresh snapshot: visibility is re-checked on every call
            rec = snap.get_note(nid)
            if rec is not None and format == "markdown":
                body, lossy = self._markdown(snap, rec)  # html only of a visible note
        if rec is None:
            raise ServiceError("not_found", NOT_FOUND_MESSAGE)
        token = version_token(rec, body)
        if version is not None and version != token:
            raise ServiceError(
                "note_changed",
                "The note changed since it was first read. Restart reading from offset 0.",
            )
        text = rec.text if body is None else body
        total = len(text)
        if off > total:
            raise ServiceError("invalid_argument", "offset is beyond the end of the note.")
        return self._fit_detail(rec, token, off, lim, total, text, lossy)

    @staticmethod
    def _markdown(snap: Snapshot, rec: NoteRecord) -> tuple[str, list[str]]:
        """Markdown of a visible note. A NULL or blank html column falls back to the escaped
        plain text (reported as ``fallback``). Any failure is one fixed error."""
        try:
            html = snap.get_note_html(rec.id)
            if html is None or not html.strip():
                return text_to_markdown(rec.text), ["fallback"]
            return to_markdown(html, is_note_visible=snap.is_note_visible)
        except MarkdownError:
            raise ServiceError(
                "conversion_failed",
                "The note could not be converted to Markdown. Use format 'plain'.",
            ) from None

    def _detail(
        self,
        rec: NoteRecord,
        token: str,
        off: int,
        end: int,
        total: int,
        forced: bool,
        k: int,
        text: str,
        lossy: list[str] | None,
    ) -> NoteDetail:
        content = text[off:end]
        more = end < total
        return NoteDetail(
            contentFormat="plain" if lossy is None else "markdown",
            lossy=lossy,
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
            createdAt=self._t(rec.created_at_ms),
            updatedAt=self._t(rec.updated_at_ms),
        )

    def _fit_detail(
        self,
        rec: NoteRecord,
        token: str,
        off: int,
        lim: int,
        total: int,
        text: str,
        lossy: list[str] | None,
    ) -> NoteDetail:
        """Chunk of at most ``lim`` code points, shrunk until the DTO fits the response cap."""
        k = MAX_LIST_FIELD_ITEMS
        while True:
            end, forced = off, False
            if off < total:
                back = cut_back(text, off, off + lim)
                end = back if back is not None else min(off + lim, total)
                forced = back is None
            dto = self._detail(rec, token, off, end, total, forced, k, text, lossy)
            if _size(dto) <= MAX_RESPONSE_BYTES:
                return dto
            if lim > 1:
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

    def _search_page(
        self, query: str, items: tuple[NoteRecord, ...], total: int, has_more: bool, off: int
    ) -> SearchPage:
        # SQLite LIKE stops at the first NUL: compute matches and excerpts only before it
        bodies = [r.text.partition("\x00")[0] for r in items]
        found = [find_matches(b, query) for b in bodies]
        shots = [make_snippets(b, sp) for b, (_, sp) in zip(bodies, found, strict=True)]
        k, n = MAX_LIST_FIELD_ITEMS, MAX_SNIPPETS
        while True:
            dtos = [
                self._search_item(r, count, snips[:n], k)
                for r, (count, _), snips in zip(items, found, shots, strict=True)
            ]
            kept, trimmed = _fit_items(
                dtos, lambda xs: _size(_search_page_dto(xs, total, True, off + len(xs)))
            )
            if kept or not dtos:
                break
            if k > 0:
                k //= 2  # first item alone is too big: shrink its tag/notebook lists
            elif n > 0:
                n -= 1  # then drop excerpts
            else:
                raise ServiceError("response_too_large", "The response is too large to return.")
        more = has_more or trimmed
        return _search_page_dto(kept, total, more, off + len(kept) if more else None)

    def _search_item(self, r: NoteRecord, count: int, snippets: list[str], k: int) -> SearchItem:
        base = self._item(r, k)
        return SearchItem(**base.model_dump(), matchCount=count, snippets=snippets)

    def _item(self, r: NoteRecord, k: int = MAX_LIST_FIELD_ITEMS) -> NoteItem:
        return NoteItem(
            id=r.id,
            title=_clip(r.title, MAX_TITLE_LEN),
            preview=make_preview(r.title, r.text),
            createdAt=self._t(r.created_at_ms),
            updatedAt=self._t(r.updated_at_ms),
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
            checkedAt=self._t(st.checked_at_ms),
            note="Reflects the local database at read time; cloud sync is not guaranteed complete.",
        )

    # -- open (O-01) ----------------------------------------------------------------

    def open_note(self, note_id: str) -> OpenNoteOut:
        """Ask the UpNote app to show one note. Same validation and visibility as ``get_note``:
        a note that is missing or not exposed never reaches the app (``not_found``)."""
        nid = _check_id("note_id", note_id)
        with self._snap() as snap:
            rec = snap.get_note(nid)
            other_spaces = False
            if rec is not None:
                try:
                    other_spaces = snap.notebook_state().other_spaces
                except Exception:  # noqa: BLE001 - only decides whether to add a hint
                    other_spaces = False
        if rec is None:
            raise ServiceError("not_found", NOT_FOUND_MESSAGE)
        message = self._launch(open_note_url(rec.id), "note", other_spaces)
        return OpenNoteOut(
            status="requested", id=rec.id, title=_clip(rec.title, MAX_TITLE_LEN), message=message
        )

    def open_notebook(self, notebook_id: str) -> OpenNotebookOut:
        """Ask the UpNote app to list one notebook's notes. Same validation as the
        ``notebook_id`` of ``list_notes`` and the same visibility as ``list_notebooks``: a
        notebook that is missing or not exposed never reaches the app."""
        nid = _check_id("notebook_id", notebook_id)
        with self._snap() as snap:
            rec = next((r for r in snap.list_notebooks() if r.id == nid), None)
            other_spaces = False
            if rec is not None:
                try:
                    other_spaces = snap.notebook_state().other_spaces
                except Exception:  # noqa: BLE001 - only decides whether to add a hint
                    other_spaces = False
        if rec is None:
            raise ServiceError("notebook_not_found", NOTEBOOK_NOT_FOUND_MESSAGE)
        message = self._launch(open_notebook_url(rec.id), "notebook", other_spaces)
        return OpenNotebookOut(
            status="requested", id=rec.id, title=_clip(rec.title, MAX_TITLE_LEN), message=message
        )

    def _launch(self, url: str, noun: str, other_spaces: bool) -> str:
        """Open ``url`` in the foreground; returns the response message."""
        try:
            self._launcher(url)
        except OpenError as err:
            if err.uncertain:
                raise ServiceError(
                    "app_unavailable",
                    f"UpNote did not answer in time; the {noun} may or may not be open.",
                ) from None
            raise ServiceError("app_unavailable", str(err)) from None
        except Exception:  # noqa: BLE001 - never leak launcher internals
            raise ServiceError("app_unavailable", "The UpNote app could not be opened.") from None
        message = f"Asked UpNote to open the {noun}; whether it opened cannot be confirmed."
        if other_spaces:
            message += f" If UpNote is showing another space, the {noun} may not be visible there."
        return message

    # -- create (C-01) --------------------------------------------------------------

    def create_note(
        self,
        title: str,
        text: str = "",
        markdown: bool = True,
        notebook_id: str | None = None,
        notebook: str | None = None,
        template_note_id: str | None = None,
    ) -> CreateNoteOut:
        t = _line("title", title, strip=True)
        if not isinstance(text, str):
            raise ServiceError("invalid_argument", "text must be text.")
        if not isinstance(markdown, bool):
            raise ServiceError("invalid_argument", "markdown must be true or false.")
        if notebook_id is not None and notebook is not None:
            raise ServiceError("invalid_argument", "Give notebook_id or notebook, not both.")
        wanted, name = _notebook_args(notebook_id, notebook)
        template = None
        if template_note_id is not None:
            template = _check_id("template_note_id", template_note_id)
            if text:
                raise ServiceError("invalid_argument", "Give text or template_note_id, not both.")
            markdown = False  # the cleaned template HTML is sent as it is
        else:
            self._url(t, text, markdown, None)  # refuse unsendable text before reading anything
        started = time.time() * 1000
        since = started - CREATE_WINDOW_MS
        # One snapshot for everything decided before the app is opened: notebook, its path, the
        # space safeguards, the known notebook rows and the existing same-title notes.
        with self._snap() as snap:
            state = snap.notebook_state() if wanted is not None or name is not None else None
            target_id, path = self._resolve_notebook(snap, state, wanted, name)
            sig = None
            if template is not None:
                text, key, sig = self._template(snap, template)
            else:
                key = body_key(text, markdown)
            url = self._url(t, text, markdown, path)
            before = {r.id for r in _same_title(snap, t, since)}
            known = state.ids if state is not None else None
        # Once the URL is handed over the note may exist: from here on never fail, only
        # report "unconfirmed", so the caller does not retry into a duplicate.
        sent_uncertain = False
        try:
            self._opener(url)
        except OpenError as err:
            if not err.uncertain:
                raise ServiceError("app_unavailable", str(err)) from None
            sent_uncertain = True
        except Exception:  # noqa: BLE001 - unknown opener failure: delivery is unknown
            sent_uncertain = True
        found = self._wait_new(t, key, started - CREATE_SKEW_MS, since, before, target_id, sig)
        out = _outcome(t, found, target_id, sent_uncertain, self._wait_s)
        if known is not None:
            out = self._note_new_notebooks(out, known)
        return out

    @staticmethod
    def _template(snap: Snapshot, note_id: str) -> tuple[str, str, Signature]:
        """(cleaned HTML body, expected body key, its format signature) of a visible template.

        A hidden, locked or missing template is ``not_found`` like ``get_note`` (its existence is
        never revealed). The key is the template's plain text after its title line: the app keeps
        the words and only changes how many blank lines there are (POC), and the key treats any
        whitespace run as one space.
        """
        rec = snap.get_note(note_id)
        if rec is None:
            raise ServiceError("not_found", NOT_FOUND_MESSAGE)
        html = snap.get_note_html(note_id)
        if html is None or not html.strip():
            raise ServiceError("invalid_argument", "template has no formatted body.")
        try:
            body = sanitize_template(html, snap.is_note_visible)
        except TemplateError:
            raise ServiceError(
                "conversion_failed", "The template could not be prepared; nothing was created."
            ) from None
        if not body.strip():  # only a title, or an unclosed first <h2> that took the whole body
            raise ServiceError("invalid_argument", "template has no formatted body.")
        return body, stored_body_key(rec.text), format_signature(body)

    def _url(self, title: str, text: str, markdown: bool, path: str | None) -> str:
        try:
            url = note_url(title, text, markdown, path)
        except UnicodeEncodeError:  # a lone UTF-16 surrogate (JSON "\ud800") cannot be encoded
            raise ServiceError("invalid_argument", "title and text must be valid text.") from None
        if len(url) > MAX_URL_LEN:
            raise ServiceError(
                "invalid_argument",
                "title and text are too long to send to UpNote at once (encoded limit "
                f"{MAX_URL_LEN} characters; Korean text takes about 9 per character).",
            )
        return url

    def _note_new_notebooks(self, out: CreateNoteOut, known: frozenset[str]) -> CreateNoteOut:
        """Add a notice when notebook rows appeared during the call (the app made them, or
        another device synced). A failed re-read is silent: the app was already asked."""
        try:
            with self._snap() as snap:
                n = len(snap.notebook_state().ids - known)
        except Exception:  # noqa: BLE001 - never turn an answered request into an error
            return out
        if n <= 0:
            return out
        note = (
            f" UpNote created {n} new notebook(s) during this call (maybe another space or "
            "another device); check UpNote and delete them if unwanted."
        )
        return out.model_copy(update={"message": out.message + note})

    def _resolve_notebook(
        self, snap: Snapshot, state: NotebookState | None, wanted: str | None, name: str | None
    ) -> tuple[str | None, str | None]:
        """(notebook id, URL path) for the requested notebook, ``(None, None)`` if none asked.

        Runs inside the snapshot that also takes the ``before`` set, and nothing is opened
        before it succeeds. Refused first, before any lookup: another space may exist (the
        app's current space is unknown) and a database that is not the app's own. A hidden
        notebook looks like a missing one, and no error names a notebook the caller cannot
        already see.
        """
        if state is None:
            return None, None
        if state.other_spaces:
            raise ServiceError(
                "space_uncertain",
                "This UpNote account has more than one space and the app's current space cannot "
                "be known, so a notebook cannot be targeted safely; nothing was created. Create "
                "the note without a notebook and move it in UpNote.",
            )
        if not state.app_db:
            raise ServiceError(
                "notebook_unaddressable",
                "This server reads a database other than the UpNote app's own, so the notebook "
                "cannot be targeted safely; nothing was created. Create the note without a "
                "notebook and move it in UpNote.",
            )
        recs = list(snap.list_notebooks())
        if wanted is not None:
            hits = [r for r in recs if r.id == wanted]
        else:
            hits = [r for r in recs if r.title == name]
        if not hits:
            raise ServiceError("notebook_not_found", "Notebook not found; nothing was created.")
        if len(hits) > 1:
            by_id = {r.id: r for r in recs}

            def shown(r: NotebookRecord) -> str:
                names = [r.title]
                up = by_id.get(r.parent_id or "")
                while up is not None and len(names) < MAX_PATH_DEPTH:
                    names.append(up.title)
                    up = by_id.get(up.parent_id or "")
                return _clip(" / ".join(reversed(names)), MAX_TITLE_LEN)

            lines = [f"- {r.id}: {shown(r)}" for r in hits[:MAX_CANDIDATES]]
            more = "\n..." if len(hits) > MAX_CANDIDATES else ""
            raise ServiceError(
                "ambiguous_notebook",
                f"{len(hits)} notebooks have this name; nothing was created. Ask the user which "
                "one, then call again with notebook_id:\n" + "\n".join(lines) + more,
            )
        rec = hits[0]
        if rec.url_path is None:
            raise ServiceError(
                "notebook_unaddressable",
                "UpNote's URL scheme cannot target this notebook safely (it could create a "
                "new notebook or pick another one); nothing was created. Create the note "
                "without a notebook and move it in UpNote.",
            )
        return rec.id, "/".join(rec.url_path)

    def _wait_new(
        self,
        title: str,
        key: str,
        created_from: float,
        since: float,
        before: set[str],
        notebook_id: str | None = None,
        sig: Signature | None = None,
    ) -> list[NoteRecord]:
        """New notes: not in ``before``, created at or after ``created_from``, body key ``key``.

        Notes with the same title but another body are other people's notes (or another
        request's): they are not candidates, so polling goes on. A single candidate that is
        not (yet) in ``notebook_id`` is awaited until the deadline, since the app may write
        the note before its notebook link; then it is returned as it is. With ``sig`` (a
        template copy) a candidate's stored HTML must also keep the template's formatting.
        """
        deadline = time.monotonic() + self._wait_s
        while True:
            time.sleep(self._poll_s)
            try:
                with self._snap() as snap:
                    new = [
                        r
                        for r in _same_title(snap, title, since)
                        if r.id not in before
                        and (r.created_at_ms or 0) >= created_from
                        and stored_body_key(r.text) == key
                        and (sig is None or _same_format(snap, r.id, sig))
                    ]
            except Exception:  # noqa: BLE001 - busy or unexpected: keep looking, never fail
                new = []
            if new and (len(new) > 1 or notebook_id is None or notebook_id in new[0].notebook_ids):
                return new
            if time.monotonic() >= deadline:
                return new


# ------------------------------------------------------------------------------ utils


def _same_format(snap: Snapshot, note_id: str, sig: Signature) -> bool:
    """Does the stored HTML of a candidate keep the template's formatting? A template copy
    that lost it (or has no HTML) is no proof, so it is not a candidate."""
    html = snap.get_note_html(note_id)
    if html is None or not html.strip():
        return False
    try:
        return format_signature(sanitize_template(html, snap.is_note_visible)) == sig
    except TemplateError:
        return False


def _notebook_args(notebook_id: str | None, notebook: str | None) -> tuple[str | None, str | None]:
    """Argument shapes only (no lookups): at most one of the two, each well formed."""
    if notebook_id is not None and notebook is not None:
        raise ServiceError("invalid_argument", "Give notebook_id or notebook, not both.")
    wanted = _check_id("notebook_id", notebook_id) if notebook_id is not None else None
    name = _line("notebook", notebook, strip=True) if notebook is not None else None
    return wanted, name


def _outcome(
    title: str,
    found: list[NoteRecord],
    target_id: str | None,
    sent_uncertain: bool,
    wait_s: float,
) -> CreateNoteOut:
    if len(found) == 1 and target_id is not None and target_id not in found[0].notebook_ids:
        rec = found[0]
        return CreateNoteOut(
            status="misplaced",
            id=rec.id,
            title=_clip(rec.title, MAX_TITLE_LEN),
            notebookIds=list(rec.notebook_ids),
            message=(
                "The note was created in another notebook than requested (see notebookIds). "
                "Move it in UpNote; do not retry, that would create a duplicate."
            ),
        )
    if len(found) == 1:
        rec = found[0]
        return CreateNoteOut(
            status="created",
            id=rec.id,
            title=_clip(rec.title, MAX_TITLE_LEN),
            notebookIds=list(rec.notebook_ids),
            message="Created in UpNote.",
        )
    if found:
        why = "several new notes with this title and text appeared, so yours cannot be told apart"
    elif sent_uncertain:
        why = "it is not known whether UpNote received the request"
    else:
        why = (
            f"it did not appear among the readable notes within {wait_s:g} seconds (UpNote may "
            "be closed or slow, or the note went to another space)"
        )
    if target_id is not None:
        why += " (a notebook was requested: check it too)"
    return CreateNoteOut(
        status="unconfirmed",
        id=None,
        title=title,
        notebookIds=[],
        message=(
            f"UpNote was asked to create the note, but {why}. Check UpNote before trying "
            "again, to avoid a duplicate."
        ),
    )


_NOT_ONE_LINE = frozenset({"Cc", "Zl", "Zp"})  # controls, U+2028, U+2029


def _line(name: str, value: object, *, strip: bool) -> str:
    """One line of 1..MAX_QUERY_LEN characters without control or line-separator characters."""
    if not isinstance(value, str):
        raise ServiceError("invalid_argument", f"{name} must be text.")
    s = value.strip() if strip else value
    if not s or len(s) > MAX_QUERY_LEN or any(unicodedata.category(c) in _NOT_ONE_LINE for c in s):
        raise ServiceError(
            "invalid_argument",
            f"{name} must be one line of 1 to {MAX_QUERY_LEN} characters.",
        )
    return s


def _same_title(snap: Snapshot, title: str, since: float) -> list[NoteRecord]:
    """All readable notes created after ``since`` whose title is exactly ``title`` (every page)."""
    flt = NoteFilter(created=TimeRange(start_ms=since))
    out: list[NoteRecord] = []
    offset = 0
    while offset <= MAX_OFFSET:
        page = snap.search_notes(
            title, notebook_id=None, limit=MAX_LIMIT, offset=offset, note_filter=flt
        )
        out += [r for r in page.items if r.title == title]
        if not page.has_more or not page.items:
            break
        offset += len(page.items)
    return out


def _size(dto: object) -> int:
    return len(dto.model_dump_json().encode("utf-8"))  # type: ignore[attr-defined]


def _page(items: list[NoteItem], total: int, more: bool, next_offset: int | None) -> NotePage:
    return NotePage(
        items=items, total=total, hasMore=more, nextOffset=next_offset if more else None
    )


def _search_page_dto(
    items: list[SearchItem], total: int, more: bool, next_offset: int | None
) -> SearchPage:
    return SearchPage(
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
