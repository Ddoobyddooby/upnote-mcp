"""Synthetic fixtures must match the real DDL, keep membership sources independent, and carry
a hand-written expectation for every note (default DB) or case (error DBs)."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from tests.fixtures.synthetic_db import (
    ALLOWED_ALL_NAMES,
    ALLOWED_CONDITIONS,
    ALLOWED_NONE,
    ALLOWED_OPEN,
    BASELINE_VISIBLE,
    CASES,
    DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED,
    DEFAULT_EXPECTED_HIDDEN_NOTEBOOKS_BY_ALLOWED,
    DEFAULT_EXPECTED_HIDDEN_TAGS,
    DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED,
    DEFAULT_EXPECTED_TAG_COUNTS,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    DUP_SPACE_NAME,
    ERROR_CASES,
    INVALID_JSON,
    OPEN_SPACE_NAME,
    SOURCE_ERROR,
    build_error_db,
    default_protected_markers,
)

# Real UpNote DDL (T-02 observation): table -> ordered (column, declared type).
REAL_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "notes": [
        ("id", "TEXT"),
        ("html", "TEXT"),
        ("text", "TEXT"),
        ("firstImage", "TEXT"),
        ("filesCount", "INTEGER"),
        ("bookmarked", "INTEGER"),
        ("pinned", "INTEGER"),
        ("synced", "INTEGER"),
        ("trashed", "INTEGER"),
        ("deleted", "INTEGER"),
        ("highlighted", "INTEGER"),
        ("updatedAt", "DOUBLE"),
        ("createdAt", "DOUBLE"),
        ("syncedAt", "DOUBLE"),
        ("revision", "INTEGER"),
        ("shared", "INTEGER"),
        ("shareId", "TEXT"),
        ("isTemplate", "INTEGER"),
        ("rtl", "INTEGER"),
        ("space", "TEXT"),
        ("title", "TEXT"),
        ("summary", "TEXT"),
        ("hasTodo", "INTEGER"),
        ("noteLinks", "TEXT"),
        ("notebookLinks", "TEXT"),
        ("tagLinks", "TEXT"),
        ("fileIds", "TEXT"),
    ],
    "notebooks": [
        ("id", "TEXT"),
        ("title", "TEXT"),
        ("highlighted", "INTEGER"),
        ("inactive", "INTEGER"),
        ("synced", "INTEGER"),
        ("deleted", "INTEGER"),
        ("locked", "INTEGER"),
        ("cover", "TEXT"),
        ("notes", "TEXT"),
        ("childNotebooks", "TEXT"),
        ("parent", "TEXT"),
        ("revision", "INTEGER"),
        ("sortBy", "TEXT"),
        ("activatedAt", "DOUBLE"),
        ("updatedAt", "DOUBLE"),
        ("createdAt", "DOUBLE"),
        ("syncedAt", "DOUBLE"),
        ("space", "TEXT"),
    ],
    "organizers": [
        ("id", "TEXT"),
        ("noteId", "TEXT"),
        ("notebookId", "TEXT"),
        ("synced", "INTEGER"),
        ("deleted", "INTEGER"),
        ("createdAt", "DOUBLE"),
        ("syncedAt", "DOUBLE"),
    ],
    "tags": [
        ("id", "TEXT"),
        ("title", "TEXT"),
        ("icon", "TEXT"),
        ("notes", "TEXT"),
        ("revision", "INTEGER"),
        ("inactive", "INTEGER"),
        ("synced", "INTEGER"),
        ("deleted", "INTEGER"),
        ("activatedAt", "DOUBLE"),
        ("updatedAt", "DOUBLE"),
        ("createdAt", "DOUBLE"),
        ("syncedAt", "DOUBLE"),
        ("sortBy", "TEXT"),
        ("space", "TEXT"),
    ],
    "lists": [
        ("id", "TEXT"),
        ("syncedAt", "DOUBLE"),
        ("synced", "INTEGER"),
        ("deleted", "INTEGER"),
        ("revision", "INTEGER"),
        ("content", "TEXT"),
        ("space", "TEXT"),
    ],
    "workspaces": [
        ("id", "TEXT"),
        ("updatedAt", "DOUBLE"),
        ("createdAt", "DOUBLE"),
        ("syncedAt", "DOUBLE"),
        ("synced", "INTEGER"),
        ("deleted", "INTEGER"),
        ("revision", "INTEGER"),
        ("name", "TEXT"),
        ("locked", "INTEGER"),
        ("sortBy", "TEXT"),
    ],
}


# widest visibility (every space-gated note visible): used wherever the allow-list is irrelevant
HIDDEN_NOTEBOOKS_ALL = DEFAULT_EXPECTED_HIDDEN_NOTEBOOKS_BY_ALLOWED[ALLOWED_OPEN]
VISIBLE = DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_OPEN]
HIDDEN = DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE]  # superset: every hidden reason
NOTEBOOKS_WIDEST = DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED[ALLOWED_OPEN]


def _open(path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


@pytest.fixture
def con(synthetic_db: Path) -> Iterator[sqlite3.Connection]:
    c = _open(synthetic_db)
    try:
        yield c
    finally:
        c.close()


@pytest.fixture
def error_con(tmp_path: Path) -> Callable[[str], sqlite3.Connection]:
    opened: list[sqlite3.Connection] = []

    def make(case: str) -> sqlite3.Connection:
        c = _open(build_error_db(tmp_path / f"{case}.sqlite3", case))
        opened.append(c)
        return c

    yield make  # type: ignore[misc]
    for c in opened:
        c.close()


def _list(raw: str | None) -> list | None:
    """Parsed JSON array, or None when NULL / invalid / not an array."""
    if raw is None:
        return None
    try:
        v = json.loads(raw)
    except ValueError:
        return None
    return v if isinstance(v, list) else None


def _org(con: sqlite3.Connection, *, deleted: int = 0) -> set[tuple[str, str]]:
    q = "SELECT noteId, notebookId FROM organizers WHERE deleted = ?"
    return {(r[0], r[1]) for r in con.execute(q, (deleted,))}


def _nb(con: sqlite3.Connection) -> set[tuple[str, str]]:
    out: set[tuple[str, str]] = set()
    for r in con.execute("SELECT id, notes FROM notebooks"):
        for n in _list(r["notes"]) or []:
            if isinstance(n, str):
                out.add((n, r["id"]))
    return out


def _lst(con: sqlite3.Connection) -> set[tuple[str, str]]:
    """(note, notebook) pairs from live ``notebooks_<id>`` rows; other rows are not membership."""
    out: set[tuple[str, str]] = set()
    for r in con.execute("SELECT id, content FROM lists WHERE deleted = 0"):
        if not r["id"].startswith("notebooks_"):
            continue
        for n in _list(r["content"]) or []:
            if isinstance(n, str):
                out.add((n, r["id"].removeprefix("notebooks_")))
    return out


def _by(pairs: set[tuple[str, str]], note: str) -> set[str]:
    return {nb for n, nb in pairs if n == note}


def _ids(con: sqlite3.Connection, table: str) -> set[str]:
    return {r[0] for r in con.execute(f"SELECT id FROM {table}")}  # noqa: S608 - fixed table names


# --- DDL ---------------------------------------------------------------------------------


@pytest.mark.parametrize("table", sorted(REAL_COLUMNS))
def test_columns_match_real_ddl(con: sqlite3.Connection, table: str) -> None:
    got = [(r["name"], r["type"]) for r in con.execute(f"PRAGMA table_info({table})")]
    assert got == REAL_COLUMNS[table]
    sql = con.execute("SELECT sql FROM sqlite_master WHERE name = ?", (table,)).fetchone()[0]
    assert "WITHOUT ROWID" in sql


def test_error_dbs_share_the_same_ddl(error_con: Callable[[str], sqlite3.Connection]) -> None:
    c = error_con(next(iter(ERROR_CASES)))
    for table, cols in REAL_COLUMNS.items():
        got = [(r["name"], r["type"]) for r in c.execute(f"PRAGMA table_info({table})")]
        assert got == cols


# --- default fixture: expectations ---------------------------------------------------------


@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_every_note_has_exactly_one_expectation(
    con: sqlite3.Connection, allowed: tuple[str, ...]
) -> None:
    notes = _ids(con, "notes")
    visible = DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[allowed]
    hidden = DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[allowed]
    assert visible.isdisjoint(hidden)
    assert visible | set(hidden) == notes


def test_allow_list_only_changes_open_space_notes() -> None:
    none = DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_NONE]
    openv = DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_OPEN]
    assert openv - none == {"n-ws-open", "n-ws-open-uncat"}
    assert none <= openv
    # allow-listing locked/deleted/duplicate-named spaces adds nothing
    assert DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_ALL_NAMES] == openv
    for n in ("n-ws-locked", "n-ws-locked-uncat", "n-ws-deleted", "n-ws-dup"):
        assert all(n in DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[a] for a in ALLOWED_CONDITIONS)


def test_case_keys_point_to_real_notes(con: sqlite3.Connection) -> None:
    notes = _ids(con, "notes")
    assert set(CASES.values()) <= notes
    assert len(set(CASES.values())) == len(CASES)


@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_expected_notebooks_tags_reference_real_rows(
    con: sqlite3.Connection, allowed: tuple[str, ...]
) -> None:
    visible_nbs = DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED[allowed]
    hidden_nbs = DEFAULT_EXPECTED_HIDDEN_NOTEBOOKS_BY_ALLOWED[allowed]
    assert set(visible_nbs).isdisjoint(hidden_nbs)
    assert _ids(con, "notebooks") == set(visible_nbs) | hidden_nbs
    for notes in visible_nbs.values():
        assert notes <= DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[allowed]
    tag_titles = {r["title"] for r in con.execute("SELECT title FROM tags")}
    assert set(DEFAULT_EXPECTED_TAG_COUNTS) <= tag_titles
    assert _ids(con, "tags") >= DEFAULT_EXPECTED_HIDDEN_TAGS


@pytest.mark.parametrize("allowed", ALLOWED_CONDITIONS)
def test_expected_notebook_membership_matches_visible_union(
    con: sqlite3.Connection, allowed: tuple[str, ...]
) -> None:
    # Cross-check the hand-written per-notebook sets against the raw sources (union of the
    # three; deleted relations are not membership), restricted to visible notes.
    union = _org(con) | _nb(con) | _lst(con)
    visible = DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[allowed]
    for nb, expected in DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED[allowed].items():
        raw = {n for n, b in union if b == nb} & visible
        assert raw == expected, nb


def test_expected_tag_counts_match_tag_links(con: sqlite3.Connection) -> None:
    counts: dict[str, int] = {}
    for r in con.execute("SELECT id, tagLinks FROM notes"):
        if r["id"] in VISIBLE:
            for t in _list(r["tagLinks"]) or []:
                counts[f"#{t}"] = counts.get(f"#{t}", 0) + 1
    live = {r["title"] for r in con.execute("SELECT title FROM tags WHERE deleted = 0")}
    assert {t: c for t, c in counts.items() if t in live} == DEFAULT_EXPECTED_TAG_COUNTS


# --- markers -------------------------------------------------------------------------------


def test_protected_markers_cover_hidden_and_never_visible(con: sqlite3.Connection) -> None:
    markers = default_protected_markers()
    assert len(set(markers.values())) == len(markers)  # unique
    # notes hidden under every allow-list carry a marker; the two allow-list-gated notes cannot
    # (they are visible when allowed) and T-04 asserts them by id instead
    for nid in DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_OPEN]:
        assert nid in markers, nid
    for nid in VISIBLE:
        assert nid not in markers, nid
    for nid, marker in markers.items():
        if nid.startswith("n-"):
            r = con.execute("SELECT title, text, summary, html FROM notes WHERE id=?", (nid,))
            title, text, summary, html = r.fetchone()
            assert marker in title and marker in text and marker in html
            assert summary is None or marker in summary or len(text) > 60
    # no marker leaks into any visible note field. The one allowed raw occurrence is a deleted
    # tag's marked title inside tagLinks (the response must hide it, the DB necessarily holds it).
    for row in con.execute("SELECT * FROM notes"):
        if row["id"] in VISIBLE:
            blob = " ".join(str(v) for k, v in dict(row).items() if k != "tagLinks")
            assert not any(m in blob for m in markers.values()), row["id"]
            for m in markers.values():
                if m in row["tagLinks"]:
                    assert m.startswith("TAGMARK-"), row["id"]
    for nb in HIDDEN_NOTEBOOKS_ALL:
        assert nb in markers
        assert (
            markers[nb]
            in con.execute("SELECT title FROM notebooks WHERE id=?", (nb,)).fetchone()[0]
        )
    for tag in DEFAULT_EXPECTED_HIDDEN_TAGS:  # deleted tags carry a marker too
        assert tag in markers
        title = con.execute("SELECT title FROM tags WHERE id=?", (tag,)).fetchone()[0]
        assert markers[tag] in title


# --- independence of the membership sources ------------------------------------------------


def test_notebook_links_is_never_a_membership_source(con: sqlite3.Connection) -> None:
    assert {r[0] for r in con.execute("SELECT DISTINCT notebookLinks FROM notes")} == {"[]"}


def test_membership_sources_are_not_mirrors(con: sqlite3.Connection) -> None:
    org, nb, lst = _org(con), _nb(con), _lst(con)
    assert len({frozenset(org), frozenset(nb), frozenset(lst)}) == 3
    assert org - nb - lst and nb - org - lst and lst - org - nb  # each-only occurs
    assert org & nb & lst  # all-three agreement occurs


@pytest.mark.parametrize(
    ("case", "org_expected", "nb_expected"),
    [
        ("org_only_open", {"nb-open-b"}, set()),
        ("nb_only_open", set(), {"nb-open-b"}),
        ("org_only_locked", {"nb-locked"}, set()),
        ("nb_only_locked", set(), {"nb-locked"}),
        ("split_org_open_nb_locked", {"nb-open-a"}, {"nb-locked"}),
        ("split_org_locked_nb_open", {"nb-locked"}, {"nb-open-a"}),
        ("both_open", {"nb-open-a"}, {"nb-open-a"}),
        ("both_locked", {"nb-locked"}, {"nb-locked"}),
        ("both_open_mismatch", {"nb-open-a"}, {"nb-open-b"}),
        ("mixed_public_locked", {"nb-open-a", "nb-locked"}, {"nb-open-a", "nb-locked"}),
        ("duplicate_open_membership", {"nb-open-a", "nb-open-b"}, {"nb-open-a", "nb-open-b"}),
        ("true_uncategorized", set(), set()),
        ("organizer_deleted_only", set(), set()),
    ],
)
def test_membership_case_shapes(
    con: sqlite3.Connection, case: str, org_expected: set[str], nb_expected: set[str]
) -> None:
    n = CASES[case]
    assert _by(_org(con), n) == org_expected
    assert _by(_nb(con), n) == nb_expected


@pytest.mark.parametrize(
    ("case", "org_expected", "nb_expected", "lst_expected"),
    [
        ("lists_only_open", set(), set(), {"nb-open-b"}),
        ("lists_only_locked", set(), set(), {"nb-locked"}),
        ("lists_open_other_locked", {"nb-locked"}, set(), {"nb-open-a"}),
        ("lists_locked_other_open", set(), {"nb-open-a"}, {"nb-locked"}),
        ("lists_mismatch", {"nb-open-a"}, set(), {"nb-open-b"}),
        ("lists_space_locked", set(), set(), {"nb-ws-locked"}),
        ("three_way_open", {"nb-open-a"}, {"nb-open-a"}, {"nb-open-a"}),
        ("lists_nonprefix_row_only", set(), set(), set()),
        ("lists_row_deleted", set(), set(), set()),  # its only lists row has deleted=1
    ],
)
def test_lists_membership_case_shapes(
    con: sqlite3.Connection,
    case: str,
    org_expected: set[str],
    nb_expected: set[str],
    lst_expected: set[str],
) -> None:
    n = CASES[case]
    assert _by(_org(con), n) == org_expected
    assert _by(_nb(con), n) == nb_expected
    assert _by(_lst(con), n) == lst_expected


def test_lists_non_notebook_rows_are_not_membership(con: sqlite3.Connection) -> None:
    rows = {r["id"]: json.loads(r["content"]) for r in con.execute("SELECT * FROM lists")}
    nonprefix = {k for k in rows if not k.startswith("notebooks_")}
    assert {"activeNotebooks", "bookmarkedNotes", "templates"} <= nonprefix
    n = CASES["lists_nonprefix_row_only"]
    assert n in rows["bookmarkedNotes"] and n in rows["templates"]
    assert n in VISIBLE  # still truly uncategorized
    assert not any(a == n for a, _ in _org(con) | _nb(con) | _lst(con))


def test_lists_deleted_row(con: sqlite3.Connection) -> None:
    row = con.execute("SELECT * FROM lists WHERE id = 'notebooks_nb-lst-gone'").fetchone()
    assert row["deleted"] == 1
    assert json.loads(row["content"]) == [
        CASES["lists_row_deleted"],
        CASES["lists_row_deleted_plus_open"],
    ]
    assert "nb-lst-gone" in NOTEBOOKS_WIDEST  # notebook itself stays visible


def test_lists_row_space_mirrors_notebook_space_except_the_conflict_case(
    con: sqlite3.Connection,
) -> None:
    # ASSUMED from real data (all 78 notebooks_ rows matched their notebook's space); the one
    # deliberate exception is the space-conflict case (contract: mismatch hides its members)
    mismatched = set()
    for r in con.execute("SELECT id, space FROM lists WHERE id LIKE 'notebooks_%'"):
        nb = con.execute(
            "SELECT space FROM notebooks WHERE id = ?", (r["id"].removeprefix("notebooks_"),)
        ).fetchone()
        assert nb is not None
        if nb["space"] != r["space"]:
            mismatched.add(r["id"])
    assert mismatched == {"notebooks_nb-lst-spacemis"}
    assert _by(_lst(con), CASES["lists_space_mismatch"]) == {"nb-lst-spacemis"}


def test_deleted_organizer_cases(con: sqlite3.Connection) -> None:
    only = CASES["organizer_deleted_only"]
    assert _by(_org(con, deleted=1), only) == {"nb-open-a"}
    assert not _by(_nb(con), only)
    mixed = CASES["organizer_deleted_locked_plus_open"]
    assert _by(_org(con, deleted=1), mixed) == {"nb-locked"}
    assert _by(_org(con), mixed) == {"nb-open-a"} == _by(_nb(con), mixed)
    # deleted relation to a PUBLIC notebook + active public link: active decides (visible)
    open_mix = CASES["organizer_deleted_open_plus_open"]
    assert _by(_org(con, deleted=1), open_mix) == {"nb-open-b"}
    assert _by(_org(con), open_mix) == {"nb-open-a"} == _by(_nb(con), open_mix)
    # same for a deleted lists row: only the deleted row names the note there
    plus = CASES["lists_row_deleted_plus_open"]
    assert not _by(_lst(con), plus)  # live rows: none; the deleted row is not membership
    assert _by(_org(con), plus) == {"nb-open-b"}


def test_default_json_columns_are_all_valid_arrays_of_strings(con: sqlite3.Connection) -> None:
    for r in con.execute("SELECT notes FROM notebooks"):
        v = _list(r[0])
        assert v is not None and all(isinstance(x, str) for x in v)
    for r in con.execute("SELECT content FROM lists"):
        v = _list(r[0])
        assert v is not None and all(isinstance(x, str) for x in v)
    for r in con.execute("SELECT tagLinks, noteLinks, fileIds FROM notes"):
        for col in r:
            v = _list(col)
            assert v is not None and all(isinstance(x, str) for x in v)


def test_default_has_no_orphans(con: sqlite3.Connection) -> None:
    notes, nbs = _ids(con, "notes"), _ids(con, "notebooks")
    pairs = _org(con) | _org(con, deleted=1) | _nb(con) | _lst(con)
    assert all(n in notes and b in nbs for n, b in pairs)


# --- default fixture: structure ------------------------------------------------------------


def _nbrow(con: sqlite3.Connection, nb: str) -> sqlite3.Row:
    return con.execute("SELECT * FROM notebooks WHERE id = ?", (nb,)).fetchone()


def test_hierarchy_shapes(con: sqlite3.Connection) -> None:
    assert _nbrow(con, "nb-locked")["locked"] == 1
    for child, parent in (("nb-locked-child", "nb-locked"), ("nb-locked-deep", "nb-locked-child")):
        row = _nbrow(con, child)
        assert row["locked"] == 0 and row["parent"] == parent  # protection is inherited
    assert _nbrow(con, "nb-open-a")["parent"] is None
    assert _nbrow(con, "nb-open-b")["parent"] == ""  # both root encodings occur
    assert _nbrow(con, "nb-open-child")["parent"] == "nb-open-a"
    assert _nbrow(con, "nb-open-deep")["parent"] == "nb-open-child"
    assert _nbrow(con, "nb-open-child")["childNotebooks"] is None  # NULL list is not a conflict
    assert _list(_nbrow(con, "nb-open-a")["childNotebooks"]) == ["nb-open-child"]
    # (d) a child missing from its parent's non-NULL list, parent edge intact
    assert _nbrow(con, "nb-open-child2")["parent"] == "nb-open-a"
    assert "nb-open-child2" not in _list(_nbrow(con, "nb-open-a")["childNotebooks"])


def space_of(con: sqlite3.Connection, case: str) -> str | None:
    return con.execute("SELECT space FROM notes WHERE id=?", (CASES[case],)).fetchone()[0]


def test_space_shapes(con: sqlite3.Connection) -> None:
    ws = {r["id"]: (r["locked"], r["deleted"]) for r in con.execute("SELECT * FROM workspaces")}
    assert ws == {
        "ws-open": (0, 0),
        "ws-locked": (1, 0),
        "ws-deleted": (0, 1),
        "ws-dup-1": (0, 0),
        "ws-dup-2": (0, 0),
    }
    names = [r["name"] for r in con.execute("SELECT name FROM workspaces WHERE id LIKE 'ws-dup-%'")]
    assert names == [DUP_SPACE_NAME] * 2  # same name, both unlocked: ambiguous
    open_name = con.execute("SELECT name FROM workspaces WHERE id='ws-open'").fetchone()[0]
    assert open_name == OPEN_SPACE_NAME
    assert space_of(con, "space_duplicate_name") == "ws-dup-1"

    def space(case: str) -> str | None:
        return con.execute("SELECT space FROM notes WHERE id=?", (CASES[case],)).fetchone()[0]

    assert space("true_uncategorized") is None
    assert (space("space_open"), space("space_locked"), space("space_deleted")) == (
        "ws-open",
        "ws-locked",
        "ws-deleted",
    )
    assert space("space_open_uncategorized") == "ws-open"
    assert space("space_locked_uncategorized") == "ws-locked"
    # note vs notebook space conflicts (both directions)
    n1 = CASES["space_conflict_note_default"]
    assert space("space_conflict_note_default") is None
    assert _nbrow(con, next(iter(_by(_org(con), n1))))["space"] == "ws-open"
    n2 = CASES["space_conflict_note_open"]
    assert space("space_conflict_note_open") == "ws-open"
    assert _nbrow(con, next(iter(_by(_org(con), n2))))["space"] is None


def test_lifecycle_shapes(con: sqlite3.Connection) -> None:
    def flags(case: str) -> tuple[int, int]:
        r = con.execute("SELECT trashed, deleted FROM notes WHERE id=?", (CASES[case],)).fetchone()
        return r[0], r[1]

    assert flags("trashed") == (1, 0) and flags("deleted") == (0, 1)
    assert _nbrow(con, "nb-deleted")["deleted"] == 1
    assert _nbrow(con, "nb-inactive")["inactive"] == 1
    assert _by(_org(con), CASES["in_deleted_notebook"]) == {"nb-deleted"}
    assert _by(_org(con), CASES["in_inactive_notebook"]) == {"nb-inactive"}


def test_tag_shapes(con: sqlite3.Connection) -> None:
    assert all(r[0].startswith("#") for r in con.execute("SELECT title FROM tags"))
    assert {r[0] for r in con.execute("SELECT DISTINCT notes FROM tags")} == {"[]"}

    def links(case: str) -> list[str]:
        raw = con.execute("SELECT tagLinks FROM notes WHERE id=?", (CASES[case],)).fetchone()[0]
        return json.loads(raw)

    assert links("tag_shared_visible") == ["공유"]
    assert links("tag_shared_locked") == ["공유", "보호전용"]
    assert links("tag_deleted_link_visible") == ["삭제됨TAGMARK-tag-deleted"]
    assert con.execute("SELECT deleted FROM tags WHERE id='tag-deleted'").fetchone()[0] == 1
    # protected-only tag is used by protected notes and by no visible note
    for r in con.execute("SELECT id, tagLinks FROM notes"):
        if "보호전용" in r["tagLinks"]:
            assert r["id"] in HIDDEN


def test_tie_group_shares_updated_at_with_a_protected_note(con: sqlite3.Connection) -> None:
    ids = (CASES["tie_visible_a"], CASES["tie_protected"], CASES["tie_visible_c"])
    ts = {r[0] for r in con.execute("SELECT updatedAt FROM notes WHERE id IN (?, ?, ?)", ids)}
    assert len(ts) == 1
    assert CASES["tie_protected"] in HIDDEN


# --- error fixtures --------------------------------------------------------------------------


def _lrow(con: sqlite3.Connection) -> sqlite3.Row:
    return con.execute("SELECT * FROM lists WHERE id = 'notebooks_nb-bad'").fetchone()


ERROR_CHECKS: dict[str, Callable[[sqlite3.Connection], bool]] = {
    "orphan_organizer_note": lambda c: (
        ("n-gone", "nb-ok") in _org(c) and "n-gone" not in _ids(c, "notes")
    ),
    "orphan_organizer_notebook": lambda c: ("n-bad", "nb-gone") in _org(c),
    "orphan_notebook_notes_id": lambda c: (
        ("n-gone", "nb-ok") in _nb(c) and "n-gone" not in _ids(c, "notes")
    ),
    "notebook_notes_null": lambda c: _nbrow(c, "nb-bad")["notes"] is None,
    "notebook_notes_empty_string": lambda c: _nbrow(c, "nb-bad")["notes"] == "",
    "notebook_notes_invalid_json": lambda c: _nbrow(c, "nb-bad")["notes"] == INVALID_JSON,
    "notebook_notes_object": lambda c: isinstance(json.loads(_nbrow(c, "nb-bad")["notes"]), dict),
    "notebook_notes_number": lambda c: json.loads(_nbrow(c, "nb-bad")["notes"]) == 5,
    "notebook_notes_mixed_elements": lambda c: (
        {type(x).__name__ for x in json.loads(_nbrow(c, "nb-bad")["notes"])}
        >= {"str", "int", "NoneType", "dict"}
    ),
    "notebook_locked_null": lambda c: _nbrow(c, "nb-bad")["locked"] is None,
    "notebook_locked_out_of_domain": lambda c: _nbrow(c, "nb-bad")["locked"] == 2,
    "notebook_locked_text": lambda c: _nbrow(c, "nb-bad")["locked"] == "yes",
    "notebook_deleted_null": lambda c: _nbrow(c, "nb-bad")["deleted"] is None,
    "note_deleted_null": lambda c: (
        c.execute("SELECT deleted FROM notes WHERE id='n-bad'").fetchone()[0] is None
    ),
    "note_trashed_out_of_domain": lambda c: (
        c.execute("SELECT trashed FROM notes WHERE id='n-bad'").fetchone()[0] == 7
    ),
    "workspace_locked_null": lambda c: (
        c.execute("SELECT locked FROM workspaces WHERE id='ws-bad'").fetchone()[0] is None
    ),
    "workspace_locked_out_of_domain": lambda c: (
        c.execute("SELECT locked FROM workspaces WHERE id='ws-bad'").fetchone()[0] == 2
    ),
    "note_space_missing_workspace": lambda c: (
        c.execute("SELECT space FROM notes WHERE id='n-bad'").fetchone()[0] == "ws-missing"
        and "ws-missing" not in _ids(c, "workspaces")
    ),
    "note_space_empty_string": lambda c: (
        c.execute("SELECT space FROM notes WHERE id='n-bad'").fetchone()[0] == ""
    ),
    "notebook_space_empty_string": lambda c: _nbrow(c, "nb-bad")["space"] == "",
    "hierarchy_missing_parent": lambda c: _nbrow(c, "nb-bad")["parent"] not in _ids(c, "notebooks"),
    "hierarchy_self_parent": lambda c: _nbrow(c, "nb-bad")["parent"] == "nb-bad",
    "hierarchy_cycle": lambda c: (
        _nbrow(c, "nb-cyc-a")["parent"] == "nb-cyc-b"
        and _nbrow(c, "nb-cyc-b")["parent"] == "nb-cyc-a"
    ),
    "hierarchy_root_control": lambda c: (
        _nbrow(c, "nb-root-null")["parent"] is None
        and _nbrow(c, "nb-root-empty")["parent"] == ""
        and _nbrow(c, "nb-root-null")["childNotebooks"] is None
        and _nbrow(c, "nb-root-empty")["childNotebooks"] is None
    ),
    "hierarchy_children_conflict": lambda c: (
        "nb-claimed" in _list(_nbrow(c, "nb-claimer")["childNotebooks"])
        and _nbrow(c, "nb-claimer")["locked"] == 0
        and _nbrow(c, "nb-claimed")["parent"] == "nb-ok"  # a different PUBLIC notebook
        and _nbrow(c, "nb-ok")["locked"] == 0
    ),
    "hierarchy_child_missing_from_list": lambda c: (
        _list(_nbrow(c, "nb-parent")["childNotebooks"]) == ["nb-listed"]
        and _nbrow(c, "nb-unlisted")["parent"] == "nb-parent"
    ),
    "hierarchy_locked_parent_claims_child": lambda c: (
        _nbrow(c, "nb-lock-parent")["locked"] == 1
        and "nb-claimed" in _list(_nbrow(c, "nb-lock-parent")["childNotebooks"])
        and _nbrow(c, "nb-claimed")["parent"] is None
    ),
    "lists_orphan_note_id": lambda c: (
        ("n-gone", "nb-ok") in _lst(c) and "n-gone" not in _ids(c, "notes")
    ),
    "lists_orphan_notebook_row": lambda c: (
        ("n-bad", "nb-gone") in _lst(c) and "nb-gone" not in _ids(c, "notebooks")
    ),
    "lists_content_null": lambda c: _lrow(c)["content"] is None,
    "lists_content_empty_string": lambda c: _lrow(c)["content"] == "",
    "lists_content_invalid_json": lambda c: _lrow(c)["content"] == INVALID_JSON,
    "lists_content_object": lambda c: isinstance(json.loads(_lrow(c)["content"]), dict),
    "lists_content_number": lambda c: json.loads(_lrow(c)["content"]) == 5,
    "lists_content_mixed_elements": lambda c: (
        {type(x).__name__ for x in json.loads(_lrow(c)["content"])}
        >= {"str", "int", "NoneType", "dict"}
    ),
    "lists_content_invalid_json_nondefault_space": lambda c: (
        c.execute("SELECT space FROM lists WHERE id='notebooks_nb-bad'").fetchone()[0] == "ws-open"
        and _lrow(c)["content"] == INVALID_JSON
    ),
    "lists_row_space_mismatch": lambda c: (
        _lrow(c)["space"] == "ws-open" and _nbrow(c, "nb-bad")["space"] is None
    ),
    "lists_row_deleted_null": lambda c: _lrow(c)["deleted"] is None,
    "lists_row_deleted_out_of_domain": lambda c: _lrow(c)["deleted"] == 3,
    "note_taglinks_invalid_json": lambda c: (
        c.execute("SELECT tagLinks FROM notes WHERE id='n-bad-tags'").fetchone()[0] == INVALID_JSON
    ),
}


def test_every_error_case_has_a_corruption_check() -> None:
    assert set(ERROR_CHECKS) == set(ERROR_CASES)


@pytest.mark.parametrize("case", sorted(ERROR_CASES))
def test_error_db_contains_exactly_its_corruption_and_controls(
    error_con: Callable[[str], sqlite3.Connection], case: str
) -> None:
    c = error_con(case)
    spec = ERROR_CASES[case]
    assert ERROR_CHECKS[case](c), "corruption not present"
    notes = _ids(c, "notes")
    assert set(BASELINE_VISIBLE) <= notes  # healthy controls exist
    assert spec.visible <= notes
    assert set(spec.hidden) <= notes
    assert spec.visible.isdisjoint(spec.hidden)
    assert spec.scope
    assert spec.outcome in {"ok", SOURCE_ERROR}
    if spec.outcome == SOURCE_ERROR:
        assert not spec.visible and spec.scope == "source" and spec.hidden
        assert all(spec.expected_visible(a) == frozenset() for a in ALLOWED_CONDITIONS)
    else:  # the open-space control needs the allow-list, the default-space one never does
        assert "n-ok" in spec.expected_visible(ALLOWED_NONE)
        assert "n-ok-space" not in spec.expected_visible(ALLOWED_NONE)
        assert "n-ok-space" in spec.expected_visible(ALLOWED_OPEN)
    # baseline stays healthy: each control is backed by all three sources in a valid notebook
    assert _by(_org(c), "n-ok") == {"nb-ok"}
    for hidden_id in spec.hidden:  # protected notes carry a marker, never a visible control
        assert hidden_id not in BASELINE_VISIBLE
    assert "nb-ok" in _by(_lst(c), "n-ok")  # mixed-elements case adds a stray extra entry
    assert "nb-ok" in _by(_nb(c), "n-ok")  # mixed-elements case adds a stray extra source
    assert _by(_org(c), "n-ok-space") == {"nb-ok-space"} == _by(_nb(c), "n-ok-space")
    assert _by(_lst(c), "n-ok-space") == {"nb-ok-space"}


def test_error_db_corruption_is_isolated(error_con: Callable[[str], sqlite3.Connection]) -> None:
    # one corruption per DB: the other JSON columns of the baseline stay valid
    c = error_con("notebook_notes_invalid_json")
    bad = [
        r["id"] for r in c.execute("SELECT id, notes FROM notebooks") if _list(r["notes"]) is None
    ]
    assert bad == ["nb-bad"]


def test_error_db_is_wal_and_read_only_uri(error_con: Callable[[str], sqlite3.Connection]) -> None:
    c = error_con("hierarchy_cycle")
    assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    with pytest.raises(sqlite3.OperationalError):
        c.execute("UPDATE notes SET title='x'")


# --- builders never touch an existing path ----------------------------------------------------


def _snapshot(path: Path) -> tuple[bytes, str]:
    con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        mode = con.execute("PRAGMA journal_mode").fetchone()[0]
    finally:
        con.close()
    return path.read_bytes(), mode


@pytest.mark.parametrize("builder", ["default", "error"])
def test_builders_refuse_an_existing_sqlite_file(tmp_path: Path, builder: str) -> None:
    from tests.fixtures.synthetic_db import build_synthetic_db

    victim = tmp_path / "victim.sqlite3"
    sqlite3.connect(victim).executescript("CREATE TABLE t (a); INSERT INTO t VALUES (1);")
    before = _snapshot(victim)
    assert before[1] == "delete"  # a rollback-journal DB: must stay that way
    with pytest.raises(FileExistsError):
        if builder == "default":
            build_synthetic_db(victim)
        else:
            build_error_db(victim, next(iter(ERROR_CASES)))
    assert _snapshot(victim) == before
    assert sorted(p.name for p in tmp_path.iterdir()) == ["victim.sqlite3"]  # no temp leftovers


def test_builders_refuse_plain_files_symlinks_and_missing_parents(tmp_path: Path) -> None:
    from tests.fixtures.synthetic_db import build_synthetic_db

    plain = tmp_path / "plain.txt"
    plain.write_bytes(b"not a database")
    with pytest.raises(FileExistsError):
        build_synthetic_db(plain)
    assert plain.read_bytes() == b"not a database"

    target = tmp_path / "target.sqlite3"
    sqlite3.connect(target).executescript("CREATE TABLE t (a);")
    before = _snapshot(target)
    link = tmp_path / "link.sqlite3"
    try:
        link.symlink_to(target)
    except OSError:  # Windows without admin/developer mode
        pytest.skip("cannot create symlinks here")
    with pytest.raises(FileExistsError):
        build_synthetic_db(link)
    assert _snapshot(target) == before and link.is_symlink()

    dangling = tmp_path / "dangling.sqlite3"
    dangling.symlink_to(tmp_path / "nowhere.sqlite3")
    with pytest.raises(FileExistsError):
        build_error_db(dangling, next(iter(ERROR_CASES)))
    assert not (tmp_path / "nowhere.sqlite3").exists()

    with pytest.raises(FileNotFoundError):
        build_synthetic_db(tmp_path / "no-such-dir" / "x.sqlite3")
    assert not (tmp_path / "no-such-dir").exists()


def test_builder_output_is_wal_and_leaves_no_temp_files(tmp_path: Path) -> None:
    from tests.fixtures.synthetic_db import build_synthetic_db

    out = build_synthetic_db(tmp_path / "ok.sqlite3")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ok.sqlite3"]
    assert _snapshot(out)[1] == "wal"


def test_builder_never_deletes_files_at_predictable_staging_names(tmp_path: Path) -> None:
    import os

    from tests.fixtures.synthetic_db import build_synthetic_db

    guards = {
        f".ok.sqlite3.{os.getpid()}.building": b"old pattern",
        ".ok.sqlite3.building": b"other pattern",
        ".ok.sqlite3.building-wal": b"sidecar",
        "db.sqlite3": b"generic name",
    }
    for name, data in guards.items():
        (tmp_path / name).write_bytes(data)
    build_synthetic_db(tmp_path / "ok.sqlite3")
    for name, data in guards.items():
        assert (tmp_path / name).read_bytes() == data, name
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([*guards, "ok.sqlite3"])


def test_failed_build_removes_only_its_own_staging_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.fixtures import synthetic_db as mod

    keep = tmp_path / "keep.txt"
    keep.write_bytes(b"protected")

    def boom(self: object, path: Path) -> None:
        raise RuntimeError("build failed")

    monkeypatch.setattr(mod._Db, "_write_file", boom)
    with pytest.raises(RuntimeError):
        mod.build_synthetic_db(tmp_path / "x.sqlite3")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["keep.txt"]
    assert keep.read_bytes() == b"protected"


def test_final_path_created_meanwhile_is_not_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.fixtures import synthetic_db as mod

    target = tmp_path / "race.sqlite3"
    real = mod._Db._write_file

    def write_then_race(self: object, path: Path) -> None:
        real(self, path)  # type: ignore[arg-type]
        target.write_bytes(b"someone else")  # appears after the existence check

    monkeypatch.setattr(mod._Db, "_write_file", write_then_race)
    with pytest.raises(FileExistsError):
        mod.build_synthetic_db(target)
    assert target.read_bytes() == b"someone else"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["race.sqlite3"]
