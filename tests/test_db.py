from __future__ import annotations

import os
import sqlite3
import threading
from pathlib import Path

import pytest

from tests.fixtures.synthetic_db import build_synthetic_db
from upnote_mcp.db import read_snapshot
from upnote_mcp.records import SourceError


def _dump(path: Path) -> list[str]:
    con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        return list(con.iterdump())
    finally:
        con.close()


def test_connection_is_read_only_and_query_only(synthetic_db: Path) -> None:
    before = _dump(synthetic_db)
    with read_snapshot(synthetic_db) as con:
        assert con.execute("PRAGMA query_only").fetchone()[0] == 1
        with pytest.raises(sqlite3.OperationalError):
            con.execute("UPDATE notes SET title = 'x'")
        with pytest.raises(sqlite3.OperationalError):
            con.execute("CREATE TABLE t (a)")
        assert con.in_transaction
    assert _dump(synthetic_db) == before  # logical data and schema unchanged


def test_special_characters_in_path(tmp_path: Path) -> None:
    folder = tmp_path / "a b?x#y%z 한글"
    folder.mkdir()
    path = build_synthetic_db(folder / "up note?.sqlite3")
    with read_snapshot(path) as con:
        assert con.execute("SELECT count(*) FROM notes").fetchone()[0] > 0


def test_missing_file_is_source_missing_and_never_created(tmp_path: Path) -> None:
    path = tmp_path / "secret-dir" / "nope.sqlite3"
    with pytest.raises(SourceError) as err, read_snapshot(path):
        pass
    assert err.value.code == "source_missing"
    assert "secret-dir" not in str(err.value) and "nope" not in str(err.value)
    assert not path.exists() and not path.parent.exists()
    sibling = tmp_path / "nope2.sqlite3"
    with pytest.raises(SourceError), read_snapshot(sibling):
        pass
    assert not sibling.exists()
    assert list(tmp_path.iterdir()) == []


def test_directory_is_source_missing(tmp_path: Path) -> None:
    with pytest.raises(SourceError) as err, read_snapshot(tmp_path):
        pass
    assert err.value.code == "source_missing"


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores file permissions")
def test_permission_denied_is_classified_and_sanitized(tmp_path: Path) -> None:
    path = build_synthetic_db(tmp_path / "locked-name.sqlite3")
    path.chmod(0o000)
    try:
        with pytest.raises(SourceError) as err, read_snapshot(path):
            pass
    finally:
        path.chmod(0o600)
    assert err.value.code == "permission_denied"
    assert "locked-name" not in str(err.value) and str(tmp_path) not in str(err.value)


def test_not_a_database_is_source_corrupt_or_schema(tmp_path: Path) -> None:
    path = tmp_path / "junk.sqlite3"
    path.write_bytes(b"this is not sqlite" * 100)
    with pytest.raises(SourceError) as err, read_snapshot(path):
        pass
    assert err.value.code in {"source_corrupt", "schema_unsupported"}
    assert "junk" not in str(err.value)


@pytest.mark.parametrize(
    ("ddl", "label"),
    [
        ("ALTER TABLE lists RENAME TO lists_old", "table renamed"),
        ("DROP TABLE organizers", "table dropped"),
        ("ALTER TABLE notebooks DROP COLUMN parent", "column dropped"),
        ("ALTER TABLE notes RENAME COLUMN trashed TO trash", "column renamed"),
    ],
)
def test_schema_changes_are_schema_unsupported(tmp_path: Path, ddl: str, label: str) -> None:
    path = build_synthetic_db(tmp_path / "s.sqlite3")
    con = sqlite3.connect(path)
    con.execute(ddl)
    con.commit()
    con.close()
    with pytest.raises(SourceError) as err, read_snapshot(path):
        pass
    assert err.value.code == "schema_unsupported", label


def test_busy_after_bounded_retries(tmp_path: Path) -> None:
    src = build_synthetic_db(tmp_path / "w.sqlite3")
    # rollback-journal copy: an EXCLUSIVE writer blocks readers (WAL readers never block)
    path = tmp_path / "j.sqlite3"
    a, b = sqlite3.connect(src), sqlite3.connect(path)
    a.backup(b)
    a.close()
    b.execute("PRAGMA journal_mode=DELETE")
    b.close()
    writer = sqlite3.connect(path, isolation_level=None)
    writer.execute("BEGIN EXCLUSIVE")
    try:
        with pytest.raises(SourceError) as err, read_snapshot(path, busy_timeout_ms=30, retries=1):
            pass
        assert err.value.code == "busy"
    finally:
        writer.execute("ROLLBACK")
        writer.close()
    with read_snapshot(path, busy_timeout_ms=30, retries=1) as con:  # free again
        assert con.execute("SELECT 1").fetchone()[0] == 1


def test_uncommitted_writer_data_is_invisible_and_snapshot_is_stable(synthetic_db: Path) -> None:
    writer = sqlite3.connect(synthetic_db, isolation_level=None)
    writer.execute("BEGIN")
    writer.execute("UPDATE notes SET title = 'UNCOMMITTED'")
    try:
        with read_snapshot(synthetic_db) as con:
            titles = {r[0] for r in con.execute("SELECT title FROM notes")}
            assert "UNCOMMITTED" not in titles
    finally:
        writer.execute("ROLLBACK")
    with read_snapshot(synthetic_db) as con:
        first = con.execute("SELECT count(*) FROM notes WHERE trashed = 0").fetchone()[0]
        writer.execute("UPDATE notes SET trashed = 1 WHERE id = 'n-uncat'")  # commits
        assert con.execute("SELECT count(*) FROM notes WHERE trashed = 0").fetchone()[0] == first
    with read_snapshot(synthetic_db) as con:  # next request sees the committed state
        assert (
            con.execute("SELECT count(*) FROM notes WHERE trashed = 0").fetchone()[0] == first - 1
        )
    writer.close()


def test_concurrent_reader_threads(synthetic_db: Path) -> None:
    results: list[int] = []

    def read() -> None:
        with read_snapshot(synthetic_db) as con:
            results.append(con.execute("SELECT count(*) FROM notes").fetchone()[0])

    threads = [threading.Thread(target=read) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(set(results)) == 1 and len(results) == 4
