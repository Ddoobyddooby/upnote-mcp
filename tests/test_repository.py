"""UpNoteSource against the synthetic DB: exact ids, ordering, paging, no protected leakage."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from tests.fixtures.synthetic_db import (
    ALLOWED_ALL_NAMES,
    ALLOWED_CONDITIONS,
    ALLOWED_NONE,
    ALLOWED_OPEN,
    CASES,
    DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED,
    DEFAULT_EXPECTED_ORDER_TIE,
    DEFAULT_EXPECTED_TAG_COUNTS,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    ERROR_CASES,
    SOURCE_ERROR,
    build_error_db,
    default_protected_markers,
)
from upnote_mcp.config import Settings
from upnote_mcp.records import NoteRecord, NoteSource, Snapshot, SourceError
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
