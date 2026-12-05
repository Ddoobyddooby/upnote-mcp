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


@pytest.mark.parametrize(
    ("value", "ok"),
    [
        ("a", True),
        ("x" * 128, True),
        ("x" * 129, False),
        ("", False),
        ("a\x00b", False),
        ("a\nb", False),
        ("a\x7fb", False),
        ("a\x85b", False),
        ("a\x9fb", False),
        ("a\xa0b", True),  # NBSP is not a control character
        ("한글-id", True),
    ],
)
def test_valid_id_contract(value: str, ok: bool) -> None:
    from upnote_mcp.policy import valid_id

    assert valid_id(value) is ok


def _mutate(path: Path, *statements: tuple[str, tuple[str, ...]]) -> None:
    import sqlite3

    con = sqlite3.connect(path)
    for sql, params in statements:
        con.execute(sql, params)
    con.commit()
    con.close()


def test_note_with_invalid_id_is_hidden(synthetic_db: Path) -> None:
    bad = "n-uncat\n"  # control character
    _mutate(synthetic_db, ("UPDATE notes SET id = ? WHERE id = 'n-uncat'", (bad,)))
    a = _access(synthetic_db, ())
    assert bad not in a.visible_notes and "n-uncat" not in a.visible_notes
    assert "n-both-open" in a.visible_notes


def test_note_with_overlong_id_is_hidden(synthetic_db: Path) -> None:
    _mutate(synthetic_db, ("UPDATE notes SET id = ? WHERE id = 'n-uncat'", ("n" * 129,)))
    assert "n" * 129 not in _access(synthetic_db, ()).visible_notes


def test_invalid_notebook_id_hides_only_its_exclusive_members(synthetic_db: Path) -> None:
    bad = "nb-open-b\x01"
    _mutate(
        synthetic_db,
        ("UPDATE notebooks SET id = ? WHERE id = 'nb-open-b'", (bad,)),
        ("UPDATE organizers SET notebookId = ? WHERE notebookId = 'nb-open-b'", (bad,)),
        ("UPDATE lists SET id = ? WHERE id = 'notebooks_nb-open-b'", (f"notebooks_{bad}",)),
        ("UPDATE notebooks SET notes = replace(notes, 'nb-open-b', ?)", (bad,)),
    )
    a = _access(synthetic_db, ())
    assert bad not in a.notebooks
    assert "n-org-only-open" not in a.visible_notes  # exclusive member: membership unknown
    assert "n-lst-only-open" not in a.visible_notes
    assert "n-dup-open" in a.visible_notes  # also in a valid public notebook
    assert a.note_notebooks["n-dup-open"] == ("nb-open-a",)


# --- T-03 review regressions (#1, #2, #4) ---------------------------------------------------

_OPEN = ("열린 스페이스",)


@pytest.mark.parametrize(
    "stmts",
    [
        # review #1: workspace id '' + note space '' (allowed name), no notebook link
        [
            ("UPDATE workspaces SET id = '' WHERE id = 'ws-open'", ()),
            ("UPDATE notes SET space = '' WHERE id = 'n-ws-open-uncat'", ()),
        ],
        # empty note space alone, workspace '' absent
        [("UPDATE notes SET space = '' WHERE id = 'n-ws-open-uncat'", ())],
    ],
)
def test_empty_string_space_is_never_exposed(synthetic_db: Path, stmts: list) -> None:
    _mutate(synthetic_db, *stmts)
    a = _access(synthetic_db, _OPEN)
    assert "n-ws-open-uncat" not in a.visible_notes
    assert "n-uncat" in a.visible_notes  # NULL default-space control stays visible


def test_empty_string_notebook_and_list_row_space_hide_members(synthetic_db: Path) -> None:
    _mutate(
        synthetic_db,
        ("UPDATE workspaces SET id = '' WHERE id = 'ws-open'", ()),
        ("UPDATE notebooks SET space = '' WHERE id = 'nb-ws-open'", ()),
        ("UPDATE notes SET space = '' WHERE id = 'n-ws-open'", ()),
        ("UPDATE lists SET space = '' WHERE id = 'notebooks_nb-ws-open'", ()),
    )
    a = _access(synthetic_db, _OPEN)
    assert "n-ws-open" not in a.visible_notes and "nb-ws-open" not in a.notebooks
    _mutate(synthetic_db, ("UPDATE lists SET space = '' WHERE id = 'notebooks_nb-open-b'", ()))
    a = _access(synthetic_db, _OPEN)
    assert "n-lst-only-open" not in a.visible_notes  # row space '' != notebook NULL


def test_notebook_in_other_space_than_its_parent_is_hidden_with_descendants(
    synthetic_db: Path,
) -> None:
    # review #2: allowed non-default notebook whose parent is a default-space public notebook
    _mutate(synthetic_db, ("UPDATE notebooks SET parent = 'nb-open-a' WHERE id = 'nb-ws-open'", ()))
    _mutate(
        synthetic_db,
        (
            "UPDATE notebooks SET parent = 'nb-ws-open', space = 'ws-open' "
            "WHERE id = 'nb-open-deep'",
            (),
        ),
    )
    a = _access(synthetic_db, _OPEN)
    assert "nb-ws-open" not in a.notebooks and "nb-open-deep" not in a.notebooks
    assert "n-ws-open" not in a.visible_notes  # results
    assert "n-in-open-deep" not in a.visible_notes  # descendants
    assert all(i.parent_id != "nb-ws-open" for i in a.notebooks.values())  # hierarchy
    assert "nb-open-a" in a.notebooks and "n-both-open" in a.visible_notes  # control
    assert a.notebook_notes["nb-open-a"] == a.notebook_notes["nb-open-a"] - {"n-ws-open"}


def test_matching_space_hierarchy_stays_visible(synthetic_db: Path) -> None:
    _mutate(
        synthetic_db,
        (
            "INSERT INTO notebooks SELECT 'nb-ws-child', 'c', 0, 0, 1, 0, 0, '', '[]', NULL, "
            "'nb-ws-open', 1, NULL, 0, 0, 0, 0, 'ws-open'",
            (),
        ),
    )
    assert "nb-ws-child" in _access(synthetic_db, _OPEN).notebooks


def test_deleted_lists_row_with_mismatched_space_is_a_protection_signal(
    synthetic_db: Path,
) -> None:
    # review #2: a note with an active public link also sits in a space-mismatched DELETED row
    _mutate(
        synthetic_db,
        ("UPDATE lists SET space = 'ws-open' WHERE id = 'notebooks_nb-lst-gone'", ()),
    )
    a = _access(synthetic_db, _OPEN)
    assert "n-lst-deleted-plus-open" not in a.visible_notes
    assert "n-both-open" in a.visible_notes  # matching control


@pytest.mark.parametrize("column", ["deleted", "inactive"])
def test_tag_with_unknown_state_is_hidden_everywhere_but_the_note_stays(
    synthetic_db: Path, column: str
) -> None:
    # review #4: shared public tag with NULL state
    _mutate(synthetic_db, (f"UPDATE tags SET {column} = NULL WHERE id = 'tag-shared'", ()))  # noqa: S608
    a = _access(synthetic_db, ())
    n = "n-tag-shared-open"
    assert n in a.visible_notes and a.note_tags[n] == ()
    assert "공유" not in a.tag_counts
    assert a.tag_counts["공개전용"] == 2  # other tags unaffected


def test_tag_with_out_of_domain_state_is_hidden(synthetic_db: Path) -> None:
    _mutate(synthetic_db, ("UPDATE tags SET inactive = 2 WHERE id = 'tag-shared'", ()))
    assert "공유" not in _access(synthetic_db, ()).tag_counts
