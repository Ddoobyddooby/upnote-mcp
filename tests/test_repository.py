"""UpNoteSource against the synthetic DB: exact ids, ordering, paging, no protected leakage."""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tests.fixtures.synthetic_db import (
    ALLOWED_ALL_NAMES,
    ALLOWED_CONDITIONS,
    ALLOWED_NONE,
    ALLOWED_OPEN,
    CASES,
    DATES_ALL_VISIBLE,
    DATES_APIA_SKIPPED_DAY,
    DATES_LORD_HOWE_OCT31,
    DATES_PROTECTED_ID,
    DATES_ST_JOHNS_NOV1,
    DATES_ST_JOHNS_OCT31,
    DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED,
    DEFAULT_EXPECTED_ORDER_TIE,
    DEFAULT_EXPECTED_TAG_COUNTS,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    ERROR_CASES,
    SOURCE_ERROR,
    TIME_ALL_VISIBLE,
    TIME_END_MS,
    TIME_EXPECTED_BOTH,
    TIME_EXPECTED_CREATED,
    TIME_EXPECTED_UPDATED,
    TIME_IN_NOTEBOOK,
    TIME_KEYWORD,
    TIME_NOTEBOOK_ID,
    TIME_ORDER_ALL,
    TIME_PROTECTED_ID,
    TIME_START_MS,
    build_error_db,
    dates_protected_markers,
    default_protected_markers,
    time_protected_markers,
)
from upnote_mcp.config import Settings
from upnote_mcp.records import (
    LocalDates,
    NoteFilter,
    NoteRecord,
    NoteSource,
    Snapshot,
    SourceError,
    TimeRange,
)
from upnote_mcp.repository import UpNoteSource

ALL = 10_000


def _source(path: Path, allowed: tuple[str, ...] = ALLOWED_NONE) -> UpNoteSource:
    return UpNoteSource(Settings(path, frozenset(allowed)))


def _ids(items: tuple[NoteRecord, ...]) -> list[str]:
    return [n.id for n in items]


def test_implements_the_protocol(synthetic_db: Path) -> None:
    source: NoteSource = _source(synthetic_db)
    with source.snapshot() as snap:
        assert snap.source_status().schema_ok


@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_list_notes_is_exact_unique_and_ordered(
    synthetic_db: Path, allowed: tuple[str, ...]
) -> None:
    with _source(synthetic_db, allowed).snapshot() as snap:
        page = snap.list_notes(notebook_id=None, limit=ALL, offset=0)
    ids = _ids(page.items)
    assert set(ids) == DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[allowed]
    assert len(ids) == len(set(ids)) == page.total and not page.has_more
    keyed = [(-(n.updated_at_ms or 0), n.id) for n in page.items]
    assert keyed == sorted(keyed)  # updatedAt DESC, id ASC
    tie = [i for i in ids if i in DEFAULT_EXPECTED_ORDER_TIE]
    assert tie == list(DEFAULT_EXPECTED_ORDER_TIE)
    assert CASES["tie_protected"] not in ids


@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_notebook_filter_matches_expected_per_notebook(
    synthetic_db: Path, allowed: tuple[str, ...]
) -> None:
    expected = DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED[allowed]
    with _source(synthetic_db, allowed).snapshot() as snap:
        for nb, notes in expected.items():
            page = snap.list_notes(notebook_id=nb, limit=ALL, offset=0)
            assert set(_ids(page.items)) == notes and page.total == len(notes), nb
        for hidden in ("nb-locked", "nb-locked-child", "nb-deleted", "nb-ws-dup", "nb-missing"):
            page = snap.list_notes(notebook_id=hidden, limit=10, offset=0)
            assert page.items == () and page.total == 0 and not page.has_more
        search = snap.search_notes("메모", notebook_id="nb-locked", limit=10, offset=0)
        assert search.items == () and search.total == 0


def test_hidden_open_space_notebook_without_allow_list(synthetic_db: Path) -> None:
    with _source(synthetic_db, ALLOWED_NONE).snapshot() as snap:
        assert snap.list_notes(notebook_id="nb-ws-open", limit=10, offset=0).total == 0
    with _source(synthetic_db, ALLOWED_OPEN).snapshot() as snap:
        assert _ids(snap.list_notes(notebook_id="nb-ws-open", limit=10, offset=0).items) == [
            "n-ws-open"
        ]


def test_paging_is_computed_after_visibility(synthetic_db: Path) -> None:
    with _source(synthetic_db).snapshot() as snap:
        full = _ids(snap.list_notes(notebook_id=None, limit=ALL, offset=0).items)
        seen: list[str] = []
        offset = 0
        while True:
            page = snap.list_notes(notebook_id=None, limit=5, offset=offset)
            assert page.total == len(full)
            seen += _ids(page.items)
            if not page.has_more:
                break
            assert len(page.items) == 5
            offset += 5
        assert seen == full  # no duplicates, no gaps, protected rows never consume a slot
        assert snap.list_notes(notebook_id=None, limit=5, offset=len(full)).items == ()
        last = snap.list_notes(notebook_id=None, limit=len(full) - 1, offset=0)
        assert last.has_more and len(last.items) == len(full) - 1


def test_get_note_hidden_equals_missing(synthetic_db: Path) -> None:
    with _source(synthetic_db).snapshot() as snap:
        assert snap.get_note("n-both-open") is not None
        for hidden in ("n-org-locked", "n-trashed", "n-deleted", "n-ws-open", "n-nope"):
            assert snap.get_note(hidden) is None
        n = snap.get_note("n-dup-open")
    assert n is not None
    assert n.notebook_ids == ("nb-open-a", "nb-open-b")
    assert n.title == "중복 소속" and n.text == "공개 노트북 두 곳에 소속"
    assert n.created_at_ms is not None and n.revision == 1


def test_empty_text_is_empty_string(synthetic_db: Path) -> None:
    with _source(synthetic_db).snapshot() as snap:
        n = snap.get_note("n-empty-text")
    assert n is not None and n.text == ""


def _search(snap: Snapshot, q: str, **kw: object) -> list[str]:
    page = snap.search_notes(q, notebook_id=None, limit=ALL, offset=0, **kw)  # type: ignore[arg-type]
    return _ids(page.items)


def test_search_korean_and_literal_like_wildcards(synthetic_db: Path) -> None:
    with _source(synthetic_db).snapshot() as snap:
        assert "n-both-open" in _search(snap, "키워드 검색")
        assert _search(snap, "100%") == ["n-special"]  # % is literal
        assert _search(snap, "완료_보고") == ["n-special"]  # _ is literal
        assert _search(snap, "100_") == []  # '_' must not match '%'
        assert _search(snap, "\\") == ["n-special"]  # backslash is literal
        assert _search(snap, "%") == ["n-special"]
        assert _search(snap, "'") == ["n-special"]
        assert _search(snap, "존재하지않는검색어") == []


def test_search_never_matches_protected_text_or_titles(synthetic_db: Path) -> None:
    markers = default_protected_markers()
    with _source(synthetic_db, ALLOWED_ALL_NAMES).snapshot() as snap:
        for marker in markers.values():
            assert _search(snap, marker) == [], marker
        assert _search(snap, "SYNMARK-") == []
        # the same text is findable when the note is visible
        assert "n-ws-open" in _search(snap, "허용된 비기본 스페이스")


def test_search_paging_and_total(synthetic_db: Path) -> None:
    with _source(synthetic_db).snapshot() as snap:
        page = snap.search_notes("공개", notebook_id=None, limit=2, offset=0)
        everything = snap.search_notes("공개", notebook_id=None, limit=ALL, offset=0)
    assert page.total == everything.total == len(everything.items)
    assert _ids(page.items) == _ids(everything.items)[:2]
    assert page.has_more == (everything.total > 2)


def test_notebook_and_tag_records(synthetic_db: Path) -> None:
    with _source(synthetic_db, ALLOWED_OPEN).snapshot() as snap:
        notebooks = snap.list_notebooks()
        tags = snap.list_tags()
        status = snap.source_status()
    by_id = {n.id: n for n in notebooks}
    expected = DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED[ALLOWED_OPEN]
    assert set(by_id) == set(expected)
    assert {i: n.note_count for i, n in by_id.items()} == {k: len(v) for k, v in expected.items()}
    assert by_id["nb-open-deep"].parent_id == "nb-open-child"
    assert by_id["nb-open-a"].parent_id is None
    assert {t.title: t.note_count for t in tags} == {
        k.removeprefix("#"): v for k, v in DEFAULT_EXPECTED_TAG_COUNTS.items()
    }
    assert [t.title for t in tags] == sorted(t.title for t in tags)
    assert status.schema_ok
    assert status.visible_note_count == len(DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_OPEN])
    assert status.visible_notebook_count == len(expected)
    assert status.allowed_space_names == ("열린 스페이스",)
    assert status.checked_at_ms > 0


@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_no_protected_marker_in_any_return_value(
    synthetic_db: Path, allowed: tuple[str, ...]
) -> None:
    markers = list(default_protected_markers().values())
    with _source(synthetic_db, allowed).snapshot() as snap:
        parts = [
            repr(snap.list_notes(notebook_id=None, limit=ALL, offset=0)),
            repr(snap.search_notes("", notebook_id=None, limit=ALL, offset=0)),
            repr(snap.list_notebooks()),
            repr(snap.list_tags()),
            repr(snap.source_status()),
        ]
        for nb in ("nb-locked", "nb-deleted", "nb-ws-dup"):
            parts.append(repr(snap.list_notes(notebook_id=nb, limit=ALL, offset=0)))
        parts += [repr(snap.get_note(n)) for n in ("n-org-locked", "n-ws-locked", "n-trashed")]
    blob = " ".join(parts)
    assert not [m for m in markers if m in blob]


@pytest.mark.parametrize("case", sorted(ERROR_CASES))
def test_error_dbs_through_the_repository(tmp_path: Path, case: str) -> None:
    spec = ERROR_CASES[case]
    path = build_error_db(tmp_path / "e.sqlite3", case)
    source = _source(path, ALLOWED_OPEN)
    if spec.outcome == SOURCE_ERROR:
        with pytest.raises(SourceError) as err, source.snapshot():
            pass
        assert err.value.code == "source_corrupt"
        assert "e.sqlite3" not in str(err.value)
        return
    with source.snapshot() as snap:
        ids = set(_ids(snap.list_notes(notebook_id=None, limit=ALL, offset=0).items))
    assert ids == spec.expected_visible(ALLOWED_OPEN)


def test_repository_snapshot_is_consistent_while_a_writer_commits(synthetic_db: Path) -> None:
    writer = sqlite3.connect(synthetic_db, isolation_level=None)
    with _source(synthetic_db).snapshot() as snap:
        before = _ids(snap.list_notes(notebook_id=None, limit=ALL, offset=0).items)
        writer.execute("UPDATE notebooks SET locked = 1 WHERE id = 'nb-open-b'")  # commits
        writer.execute("UPDATE notes SET trashed = 1 WHERE id = 'n-uncat'")  # commits
        again = _ids(snap.list_notes(notebook_id=None, limit=ALL, offset=0).items)
        assert again == before  # fetches within one snapshot stay consistent
        assert snap.get_note("n-uncat") is not None
        assert snap.get_note("n-org-only-open") is not None
    with _source(synthetic_db).snapshot() as snap:  # next request re-decides from scratch
        after = set(_ids(snap.list_notes(notebook_id=None, limit=ALL, offset=0).items))
        assert "n-uncat" not in after
        assert "n-org-only-open" not in after  # notebooks.locked flipped by the writer
    writer.close()


def test_reading_does_not_change_the_database(synthetic_db: Path) -> None:
    def dump() -> list[str]:
        con = sqlite3.connect(f"{synthetic_db.resolve().as_uri()}?mode=ro", uri=True)
        try:
            return list(con.iterdump())
        finally:
            con.close()

    before = dump()
    with _source(synthetic_db, ALLOWED_OPEN).snapshot() as snap:
        snap.list_notes(notebook_id=None, limit=ALL, offset=0)
        snap.search_notes("%", notebook_id=None, limit=5, offset=0)
        snap.list_tags()
        snap.list_notebooks()
    assert dump() == before


def test_open_default_source_reads_env_lazily(
    synthetic_db: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from upnote_mcp.repository import open_default_source

    monkeypatch.setenv("UPNOTE_MCP_DB_PATH", str(tmp_path / "missing.sqlite3"))
    source = open_default_source()  # no I/O, no error yet
    with pytest.raises(SourceError) as err, source.snapshot():
        pass
    assert err.value.code == "source_missing"
    monkeypatch.setenv("UPNOTE_MCP_DB_PATH", str(synthetic_db))
    with open_default_source().snapshot() as snap:
        assert snap.get_note("n-both-open") is not None
        assert snap.get_note("n-ws-open") is None  # no UPNOTE_MCP_SPACES


def test_default_home_based_path_is_never_opened_in_tests(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from upnote_mcp.repository import open_default_source

    monkeypatch.delenv("UPNOTE_MCP_DB_PATH", raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path / "AppData" / "Roaming"))  # Windows default base
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    with pytest.raises(SourceError) as err, open_default_source().snapshot():
        pass
    assert err.value.code == "source_missing"
    assert not any(tmp_path.iterdir())  # nothing was created under the fake home


def test_autouse_fixture_points_the_env_at_a_missing_path(tmp_path: Path) -> None:
    import os

    path = Path(os.environ["UPNOTE_MCP_DB_PATH"])
    assert path.is_relative_to(tmp_path) and not path.exists()
    assert "UPNOTE_MCP_SPACES" not in os.environ


# -- I-01: date filter ---------------------------------------------------------------------
_RANGE = TimeRange(TIME_START_MS, TIME_END_MS)


def _time_list(
    path: Path, note_filter: NoteFilter | None, *, notebook_id: str | None = None, **kw: int
):
    with _source(path).snapshot() as snap:
        return snap.list_notes(
            notebook_id=notebook_id,
            limit=kw.get("limit", ALL),
            offset=kw.get("offset", 0),
            note_filter=note_filter,
        )


def test_time_fixture_baseline_has_no_filter_effect(time_db: Path) -> None:
    for empty in (None, NoteFilter(), NoteFilter(TimeRange(), TimeRange())):
        page = _time_list(time_db, empty)
        assert tuple(_ids(page.items)) == TIME_ORDER_ALL  # odd-time notes included
        assert page.total == len(TIME_ORDER_ALL)
    assert set(TIME_ORDER_ALL) == TIME_ALL_VISIBLE and TIME_PROTECTED_ID not in TIME_ALL_VISIBLE


@pytest.mark.parametrize(
    ("note_filter", "expected"),
    [
        (NoteFilter(created=_RANGE), TIME_EXPECTED_CREATED),
        (NoteFilter(updated=_RANGE), TIME_EXPECTED_UPDATED),
        (NoteFilter(created=_RANGE, updated=_RANGE), TIME_EXPECTED_BOTH),
    ],
    ids=["created", "updated", "both-and"],
)
def test_time_filter_matches_expected_and_keeps_order(
    time_db: Path, note_filter: NoteFilter, expected: frozenset[str]
) -> None:
    page = _time_list(time_db, note_filter)
    assert set(_ids(page.items)) == expected and page.total == len(expected)
    assert _ids(page.items) == [i for i in TIME_ORDER_ALL if i in expected]


def test_time_filter_boundaries_are_start_inclusive_end_exclusive(time_db: Path) -> None:
    ids = set(_ids(_time_list(time_db, NoteFilter(updated=_RANGE)).items))
    assert {"t-start-edge", "t-end-minus-1ms", "t-fraction-in"} <= ids
    assert not ids & {"t-end-edge", "t-fraction-before", "t-before", "t-after"}
    assert TIME_END_MS - 1 > TIME_START_MS


def test_time_filter_one_sided_ranges(time_db: Path) -> None:
    only_start = _ids(
        _time_list(time_db, NoteFilter(updated=TimeRange(start_ms=TIME_END_MS))).items
    )
    # numeric updatedAt >= end; NULL, text and +/-inf never match a set range
    assert only_start == ["t-huge", "t-created-in-updated-after", "t-after", "t-end-edge"]
    only_end = _ids(_time_list(time_db, NoteFilter(updated=TimeRange(end_ms=TIME_START_MS))).items)
    assert only_end == ["t-fraction-before", "t-before"]


def test_time_filter_non_numeric_and_non_finite_never_match(time_db: Path) -> None:
    wide = TimeRange(-1e308, 1e308)
    for note_filter in (NoteFilter(created=wide), NoteFilter(updated=wide)):
        ids = set(_ids(_time_list(time_db, note_filter).items))
        assert not ids & {"t-null", "t-text-time", "t-inf"}
        assert "t-both-in" in ids
    huge_only = NoteFilter(created=TimeRange(start_ms=1e299))
    assert _ids(_time_list(time_db, huge_only).items) == ["t-huge"]


def test_time_filter_empty_result_and_inverted_range(time_db: Path) -> None:
    for note_filter in (
        NoteFilter(updated=TimeRange(1.0, 2.0)),
        NoteFilter(updated=TimeRange(TIME_END_MS, TIME_START_MS)),  # start > end: nothing
        NoteFilter(updated=TimeRange(TIME_START_MS, TIME_START_MS)),  # empty half-open interval
    ):
        page = _time_list(time_db, note_filter)
        assert (page.items, page.total, page.has_more) == ((), 0, False)


def test_time_filter_with_keyword_search(time_db: Path) -> None:
    with _source(time_db).snapshot() as snap:
        page = snap.search_notes(
            TIME_KEYWORD,
            notebook_id=None,
            limit=ALL,
            offset=0,
            note_filter=NoteFilter(created=_RANGE),
        )
        none = snap.search_notes(
            "없는키워드",
            notebook_id=None,
            limit=ALL,
            offset=0,
            note_filter=NoteFilter(created=_RANGE),
        )
        plain = snap.search_notes(TIME_KEYWORD, notebook_id=None, limit=ALL, offset=0)
    assert set(_ids(page.items)) == TIME_EXPECTED_CREATED and page.total == len(
        TIME_EXPECTED_CREATED
    )
    assert none.total == 0
    assert set(_ids(plain.items)) == TIME_ALL_VISIBLE  # filter=None unchanged; protected hidden


def test_time_filter_with_notebook(time_db: Path) -> None:
    page = _time_list(time_db, NoteFilter(updated=_RANGE), notebook_id=TIME_NOTEBOOK_ID)
    assert set(_ids(page.items)) == TIME_IN_NOTEBOOK & TIME_EXPECTED_UPDATED == {"t-both-in"}
    unfiltered = _time_list(time_db, None, notebook_id=TIME_NOTEBOOK_ID)
    assert set(_ids(unfiltered.items)) == TIME_IN_NOTEBOOK
    hidden = _time_list(time_db, NoteFilter(updated=_RANGE), notebook_id="nb-t-locked")
    assert (hidden.items, hidden.total) == ((), 0)


def test_time_filter_total_has_more_and_offset_are_consistent(time_db: Path) -> None:
    note_filter = NoteFilter(updated=_RANGE)
    expected = [i for i in TIME_ORDER_ALL if i in TIME_EXPECTED_UPDATED]
    seen: list[str] = []
    for offset in range(0, len(expected) + 2, 2):
        page = _time_list(time_db, note_filter, limit=2, offset=offset)
        assert page.total == len(expected)  # total counts filtered matches, not the page
        assert page.has_more == (offset + 2 < len(expected))
        seen += _ids(page.items)
    assert seen == expected
    beyond = _time_list(time_db, note_filter, limit=2, offset=100)
    assert (beyond.items, beyond.total, beyond.has_more) == ((), len(expected), False)


def test_time_filter_never_exposes_protected_notes(time_db: Path) -> None:
    marker = time_protected_markers()[TIME_PROTECTED_ID]
    wide = TimeRange(0.0, 1e308)
    with _source(time_db).snapshot() as snap:
        pages = [
            snap.list_notes(
                notebook_id=None, limit=ALL, offset=0, note_filter=NoteFilter(wide, wide)
            ),
            snap.search_notes(
                "protected", notebook_id=None, limit=ALL, offset=0, note_filter=NoteFilter(wide)
            ),
            snap.search_notes(marker, notebook_id=None, limit=ALL, offset=0, note_filter=None),
        ]
    for page in pages:
        assert TIME_PROTECTED_ID not in _ids(page.items)
        assert marker not in repr(page)
    assert pages[1].total == 0 and pages[2].total == 0


def test_time_filter_reads_do_not_change_the_default_fixture(synthetic_db: Path) -> None:
    with _source(synthetic_db).snapshot() as snap:
        base = snap.list_notes(notebook_id=None, limit=ALL, offset=0)
        same = snap.list_notes(notebook_id=None, limit=ALL, offset=0, note_filter=NoteFilter())
        none = snap.list_notes(
            notebook_id=None, limit=ALL, offset=0, note_filter=NoteFilter(TimeRange(1e308, None))
        )
    assert base == same and none.total == 0


# -- I-01 re-review 1: LocalDates ---------------------------------------------------------
def _day(tz: str, first: str | None, last: str | None = None) -> LocalDates:
    parse = date.fromisoformat
    return LocalDates(parse(first) if first else None, parse(last) if last else None, ZoneInfo(tz))


def _dates_page(path: Path, note_filter: NoteFilter, **kw: int):
    return _time_list(path, note_filter, **kw)


@pytest.mark.parametrize("field", ["created_dates", "updated_dates"])
def test_local_dates_st_johns_dst_fallback_across_midnight(dates_db: Path, field: str) -> None:
    tz = "America/St_Johns"
    nov1 = _dates_page(dates_db, NoteFilter(**{field: _day(tz, "2009-11-01", "2009-11-01")}))
    assert set(_ids(nov1.items)) == DATES_ST_JOHNS_NOV1 and nov1.total == 2
    oct31 = _dates_page(dates_db, NoteFilter(**{field: _day(tz, "2009-10-31", "2009-10-31")}))
    assert set(_ids(oct31.items)) == DATES_ST_JOHNS_OCT31 and oct31.total == 1
    both = _dates_page(dates_db, NoteFilter(**{field: _day(tz, "2009-10-31", "2009-11-01")}))
    assert set(_ids(both.items)) == DATES_ST_JOHNS_NOV1 | DATES_ST_JOHNS_OCT31


def test_local_dates_pages_total_and_has_more(dates_db: Path) -> None:
    note_filter = NoteFilter(updated_dates=_day("America/St_Johns", "2009-11-01", "2009-11-01"))
    first = _dates_page(dates_db, note_filter, limit=1, offset=0)
    second = _dates_page(dates_db, note_filter, limit=1, offset=1)
    assert (first.total, first.has_more, second.total, second.has_more) == (2, True, 2, False)
    assert set(_ids(first.items)) | set(_ids(second.items)) == DATES_ST_JOHNS_NOV1


def test_local_dates_skipped_day_is_an_empty_result_not_an_error(dates_db: Path) -> None:
    skipped = _day("Pacific/Apia", DATES_APIA_SKIPPED_DAY, DATES_APIA_SKIPPED_DAY)
    page = _dates_page(dates_db, NoteFilter(updated_dates=skipped))
    assert (page.items, page.total, page.has_more) == ((), 0, False)
    around = _dates_page(
        dates_db, NoteFilter(updated_dates=_day("Pacific/Apia", "2011-12-29", "2011-12-31"))
    )
    assert set(_ids(around.items)) == {"d-apia-1229", "d-apia-1231"}


def test_local_dates_lord_howe_half_hour_shift(dates_db: Path) -> None:
    page = _dates_page(
        dates_db, NoteFilter(created_dates=_day("Australia/Lord_Howe", "2010-04-04", "2010-04-04"))
    )
    assert set(_ids(page.items)) == DATES_LORD_HOWE_OCT31
    nxt = _dates_page(
        dates_db, NoteFilter(created_dates=_day("Australia/Lord_Howe", "2010-04-05", "2010-04-05"))
    )
    assert "d-lh-next-day" in _ids(nxt.items) and not set(_ids(nxt.items)) & DATES_LORD_HOWE_OCT31


def test_local_dates_one_sided(dates_db: Path) -> None:
    tz = "America/St_Johns"
    after = _dates_page(dates_db, NoteFilter(updated_dates=_day(tz, "2009-11-01")))
    assert set(_ids(after.items)) >= DATES_ST_JOHNS_NOV1
    assert not set(_ids(after.items)) & DATES_ST_JOHNS_OCT31
    before = _dates_page(dates_db, NoteFilter(updated_dates=_day(tz, None, "2009-10-31")))
    assert set(_ids(before.items)) >= DATES_ST_JOHNS_OCT31
    assert not set(_ids(before.items)) & DATES_ST_JOHNS_NOV1


def test_local_dates_ands_with_time_range_and_other_field(dates_db: Path) -> None:
    tz = "America/St_Johns"
    day = _day(tz, "2009-11-01", "2009-11-01")
    cut = TimeRange(start_ms=1_257_044_400_000.0)  # 2009-11-01T03:00:00Z
    page = _dates_page(dates_db, NoteFilter(updated=cut, updated_dates=day))
    assert _ids(page.items) == ["d-sj-0330-30z"]
    mixed = _dates_page(
        dates_db,
        NoteFilter(created_dates=day, updated_dates=_day(tz, "2009-10-31", "2009-10-31")),
    )
    assert mixed.total == 0  # created and updated are the same instant: no note is both


def test_local_dates_never_match_null_text_or_non_finite(dates_db: Path) -> None:
    wide = LocalDates(date(1, 1, 2), date(9999, 12, 30), ZoneInfo("UTC"))
    for note_filter in (NoteFilter(created_dates=wide), NoteFilter(updated_dates=wide)):
        ids = set(_ids(_dates_page(dates_db, note_filter).items))
        assert not ids & {"d-null", "d-text", "d-huge", "d-inf"}
        assert ids  # numeric notes still match
    plain = _dates_page(dates_db, NoteFilter())
    assert set(_ids(plain.items)) == DATES_ALL_VISIBLE  # no condition: odd values included


def test_local_dates_system_timezone_when_tz_is_none(dates_db: Path) -> None:
    page = _dates_page(
        dates_db, NoteFilter(updated_dates=LocalDates(date(2009, 10, 30), date(2009, 11, 2)))
    )
    assert {"d-sj-0230-30z", "d-sj-0300-00z", "d-sj-0330-30z"} <= set(_ids(page.items))


def test_local_dates_never_expose_protected_notes(dates_db: Path) -> None:
    marker = dates_protected_markers()[DATES_PROTECTED_ID]
    day = LocalDates(date(2009, 10, 31), date(2009, 11, 2), ZoneInfo("UTC"))
    with _source(dates_db).snapshot() as snap:
        pages = [
            snap.list_notes(
                notebook_id=None, limit=ALL, offset=0, note_filter=NoteFilter(created_dates=day)
            ),
            snap.search_notes(
                "protected",
                notebook_id=None,
                limit=ALL,
                offset=0,
                note_filter=NoteFilter(updated_dates=day),
            ),
        ]
    for page in pages:
        assert DATES_PROTECTED_ID not in _ids(page.items) and marker not in repr(page)
    assert pages[1].total == 0
