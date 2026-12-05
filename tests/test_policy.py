"""Access policy against the fixture's hand-written expectations (never computed from code)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.fixtures.synthetic_db import (
    ALLOWED_CONDITIONS,
    CASES,
    DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED,
    DEFAULT_EXPECTED_HIDDEN_NOTEBOOKS_BY_ALLOWED,
    DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED,
    DEFAULT_EXPECTED_TAG_COUNTS,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    ERROR_CASES,
    SOURCE_ERROR,
    build_error_db,
    default_protected_markers,
)
from upnote_mcp.db import read_snapshot
from upnote_mcp.policy import Access, compute_access
from upnote_mcp.records import SourceError


def _access(path: Path, allowed: tuple[str, ...]) -> Access:
    with read_snapshot(path) as con:
        return compute_access(con, frozenset(allowed))


@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_default_visible_set_is_exact(synthetic_db: Path, allowed: tuple[str, ...]) -> None:
    a = _access(synthetic_db, allowed)
    assert a.visible_notes == DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[allowed]
    assert a.visible_notes.isdisjoint(DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[allowed])


@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_default_notebooks_are_exact(synthetic_db: Path, allowed: tuple[str, ...]) -> None:
    a = _access(synthetic_db, allowed)
    assert a.notebook_notes == DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED[allowed]
    assert set(a.notebooks).isdisjoint(DEFAULT_EXPECTED_HIDDEN_NOTEBOOKS_BY_ALLOWED[allowed])


@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_default_tags_are_exact(synthetic_db: Path, allowed: tuple[str, ...]) -> None:
    a = _access(synthetic_db, allowed)
    assert a.tag_counts == {t.removeprefix("#"): c for t, c in DEFAULT_EXPECTED_TAG_COUNTS.items()}


def test_note_notebooks_are_visible_only_deduplicated_and_sorted(synthetic_db: Path) -> None:
    a = _access(synthetic_db, ALLOWED_CONDITIONS[1])
    assert a.note_notebooks[CASES["duplicate_open_membership"]] == ("nb-open-a", "nb-open-b")
    assert a.note_notebooks[CASES["both_open_mismatch"]] == ("nb-open-a", "nb-open-b")
    assert a.note_notebooks[CASES["true_uncategorized"]] == ()
    assert a.note_notebooks[CASES["lists_nonprefix_row_only"]] == ()
    for ids in a.note_notebooks.values():
        assert list(ids) == sorted(set(ids))
        assert set(ids) <= set(a.notebooks)


def test_deleted_tag_is_hidden_but_its_visible_note_stays(synthetic_db: Path) -> None:
    a = _access(synthetic_db, ())
    n = CASES["tag_deleted_link_visible"]
    assert n in a.visible_notes and a.note_tags[n] == ()
    assert CASES["tag_shared_visible"] in a.visible_notes
    assert a.note_tags[CASES["tag_shared_visible"]] == ("공유",)


def test_parent_id_only_when_parent_visible(synthetic_db: Path) -> None:
    a = _access(synthetic_db, ())
    assert a.notebooks["nb-open-child"].parent_id == "nb-open-a"
    assert a.notebooks["nb-open-a"].parent_id is None
    assert a.notebooks["nb-open-b"].parent_id is None  # '' root
    assert "nb-locked-child" not in a.notebooks


@pytest.mark.parametrize("case", sorted(ERROR_CASES))
@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_error_cases(
    tmp_path: Path, case: str, allowed: tuple[str, ...], request: pytest.FixtureRequest
) -> None:
    spec = ERROR_CASES[case]
    path = build_error_db(tmp_path / f"{case}.sqlite3", case)
    if spec.outcome == SOURCE_ERROR:
        with pytest.raises(SourceError) as err:
            _access(path, allowed)
        assert err.value.code == "source_corrupt"
        for text in (str(err.value), repr(err.value)):
            assert "nb-" not in text and "n-" not in text and str(tmp_path) not in text
        return
    a = _access(path, allowed)
    assert a.visible_notes == spec.expected_visible(allowed), spec.notes
    assert a.visible_notes.isdisjoint(spec.hidden)


def test_markers_never_reach_the_access_result(synthetic_db: Path) -> None:
    markers = default_protected_markers()
    for allowed in ALLOWED_CONDITIONS:
        blob = repr(_access(synthetic_db, allowed))
        assert not [m for m in markers.values() if m in blob]


Mutate = Callable[[str], str]


@pytest.mark.parametrize(
    ("sql", "hidden", "visible"),
    [
        # lists row hidden-by-lock combined only through lists -> still hidden
        ("UPDATE notebooks SET locked = 1 WHERE id = 'nb-open-b'", "n-lst-only-open", None),
        # a lock set on the PARENT hides notes in children through the parent chain only
        ("UPDATE notebooks SET locked = 1 WHERE id = 'nb-open-a'", "n-long", None),
        # trashing hides regardless of memberships
        ("UPDATE notes SET trashed = 1 WHERE id = 'n-both-open'", "n-both-open", "n-uncat"),
        # unlocking the root unhides the whole chain (nothing cached)
        ("UPDATE notebooks SET locked = 0 WHERE id = 'nb-locked'", None, "n-org-locked"),
    ],
)
def test_state_changes_are_reflected_on_the_next_computation(
    synthetic_db: Path, sql: str, hidden: str | None, visible: str | None
) -> None:
    import sqlite3

    con = sqlite3.connect(synthetic_db)
    con.execute(sql)
    con.commit()
    con.close()
    a = _access(synthetic_db, ())
    if hidden:
        assert hidden not in a.visible_notes
    if visible:
        assert visible in a.visible_notes
