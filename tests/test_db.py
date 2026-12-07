from __future__ import annotations

import os
import sqlite3
import sys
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
    q = "" if sys.platform == "win32" else "?"  # '?' is not allowed in Windows file names
    folder = tmp_path / f"a b{q}x#y%z 한글"
    folder.mkdir()
    path = build_synthetic_db(folder / f"up note{q}.sqlite3")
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


@pytest.mark.skipif(
    sys.platform == "win32" or os.geteuid() == 0,
    reason="chmod cannot deny reads on Windows; root ignores file permissions",
)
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


def _rebuild_without_pk(path: Path, table: str) -> None:
    con = sqlite3.connect(path)
    cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})")]  # noqa: S608
    decl = ", ".join(
        f'"{r[1]}" {r[2]}'
        for r in con.execute(f"PRAGMA table_info({table})")  # noqa: S608
    )
    con.execute(f"ALTER TABLE {table} RENAME TO old_t")  # noqa: S608
    con.execute(f"CREATE TABLE {table} ({decl})")  # no PRIMARY KEY, rowid table
    con.execute(f"INSERT INTO {table} SELECT {','.join(cols)} FROM old_t")  # noqa: S608
    con.execute("DROP TABLE old_t")
    con.commit()
    con.close()


@pytest.mark.parametrize(
    "table", ["notes", "notebooks", "tags", "workspaces", "lists", "organizers"]
)
def test_missing_primary_key_is_schema_unsupported_before_any_read(
    tmp_path: Path, table: str
) -> None:
    path = build_synthetic_db(tmp_path / "pk.sqlite3")
    _rebuild_without_pk(path, table)
    with pytest.raises(SourceError) as err, read_snapshot(path):
        pass
    assert err.value.code == "schema_unsupported"


def test_wrong_declared_type_is_schema_unsupported(tmp_path: Path) -> None:
    path = build_synthetic_db(tmp_path / "t.sqlite3")
    con = sqlite3.connect(path)
    con.execute("ALTER TABLE notes RENAME TO n_old")
    decl = ", ".join(
        f'"{r[1]}" {"TEXT" if r[1] == "deleted" else r[2]}'
        + (" PRIMARY KEY" if r[1] == "id" else "")
        for r in con.execute("PRAGMA table_info(n_old)")
    )
    con.execute(f"CREATE TABLE notes ({decl}) WITHOUT ROWID")  # noqa: S608
    con.execute("DROP TABLE n_old")
    con.commit()
    con.close()
    with pytest.raises(SourceError) as err, read_snapshot(path):
        pass
    assert err.value.code == "schema_unsupported"


def test_circular_symlink_is_a_sanitized_source_error(tmp_path: Path) -> None:
    a, b = tmp_path / "loop-a-name", tmp_path / "loop-b-name"
    try:
        a.symlink_to(b)
    except OSError:  # Windows without admin/developer mode
        pytest.skip("cannot create symlinks here")
    b.symlink_to(a)
    with pytest.raises(SourceError) as err, read_snapshot(a):
        pass
    assert err.value.code in {"source_missing", "permission_denied"}
    text = f"{err.value!s} {err.value!r}"
    assert "loop-" not in text and str(tmp_path) not in text
    assert sorted(p.name for p in tmp_path.iterdir()) == ["loop-a-name", "loop-b-name"]


def test_overlong_path_and_nul_byte_are_sanitized(tmp_path: Path) -> None:
    for bad in (tmp_path / ("x" * 5000), Path(str(tmp_path / "a") + "\x00b")):
        with pytest.raises(SourceError) as err, read_snapshot(bad):
            pass
        assert err.value.code in {"source_missing", "permission_denied"}
        assert str(tmp_path) not in str(err.value)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "table", ["notes", "notebooks", "tags", "workspaces", "lists", "organizers"]
)
@pytest.mark.parametrize("extra_first", [False, True])
def test_composite_primary_key_is_schema_unsupported(
    tmp_path: Path, table: str, extra_first: bool
) -> None:
    path = build_synthetic_db(tmp_path / "cpk.sqlite3")
    con = sqlite3.connect(path)
    info = list(con.execute(f"PRAGMA table_info({table})"))  # noqa: S608
    other = next(r[1] for r in info if r[1] != "id")
    decl = ", ".join(f'"{r[1]}" {r[2]}' for r in info)
    key = f'"{other}", "id"' if extra_first else f'"id", "{other}"'
    cols = ",".join(f'"{r[1]}"' for r in info)
    con.execute(f"ALTER TABLE {table} RENAME TO old_t")  # noqa: S608
    con.execute(f"CREATE TABLE {table} ({decl}, PRIMARY KEY ({key}))")  # noqa: S608
    con.execute(f"INSERT INTO {table} SELECT {cols} FROM old_t")  # noqa: S608
    con.execute("DROP TABLE old_t")
    con.commit()
    con.close()
    with pytest.raises(SourceError) as err, read_snapshot(path):
        pass
    assert err.value.code == "schema_unsupported"
