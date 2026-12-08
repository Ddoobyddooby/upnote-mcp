"""End-to-end over a REAL stdio subprocess against a synthetic WAL DB (never a real DB).

Acceptance-criteria map (SPEC AC-02..AC-07, synthetic part only):

| AC    | Proven by |
|-------|-----------|
| AC-02 | test_search_korean_substring, test_search_like_characters_are_literal,
|       | test_search_empty_result, test_invalid_arguments_are_rejected, test_paging_boundaries |
| AC-03 | test_list_notes_all_includes_uncategorized_without_duplicates,
|       | test_list_notes_per_notebook, test_deleted_trashed_inactive_never_listed |
| AC-04 | test_get_note_chunked_continue_reading, test_get_note_empty_text,
|       | test_changed_note_asks_to_restart, test_ordering_is_stable_newest_first |
| AC-05 | test_protected_and_missing_ids_are_indistinguishable,
|       | test_no_protected_marker_on_wire_or_stderr, test_space_allow_list_changes_visibility,
|       | test_status_and_metadata_expose_only_visible_data |
| AC-06 | test_source_failures_are_sanitized (+ tests/test_db.py, test_repository.py for WAL/
|       | permission/schema/busy at unit level) |
| AC-07 | test_database_logical_data_is_unchanged (synthetic part; the UI comparison with the
|       | real app is a manual local step and is NOT claimed here) |
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from tests.fixtures.html_samples import FORBIDDEN_IN_OUTPUT
from tests.fixtures.synthetic_db import (
    ALLOWED_NONE,
    ALLOWED_OPEN,
    CASES,
    DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED,
    DEFAULT_EXPECTED_HIDDEN_NOTEBOOKS_BY_ALLOWED,
    DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED,
    DEFAULT_EXPECTED_ORDER_TIE,
    DEFAULT_EXPECTED_TAG_COUNTS,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    default_protected_markers,
)
from tests.integration.conftest import (
    HTML_FALLBACK_NOTES,
    StdioSession,
    _env,
)

VISIBLE = DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_NONE]
HIDDEN = DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE]
TOOLS = {
    "search_notes",
    "get_note",
    "list_notes",
    "list_notebooks",
    "list_tags",
    "get_source_status",
    "open_note",
    "open_notebook",
}


def _all_ids(s: StdioSession, **args: object) -> list[str]:
    """Walk every page of list_notes through the nextOffset chain."""
    ids: list[str] = []
    offset = 0
    while True:
        err, page, _ = s.call("list_notes", {**args, "limit": 7, "offset": offset})
        assert not err
        ids += [i["id"] for i in page["items"]]
        if not page["hasMore"]:
            assert page["nextOffset"] is None
            return ids
        assert page["nextOffset"] == offset + len(page["items"])
        offset = page["nextOffset"]


def test_server_lists_the_eight_tools(session: StdioSession) -> None:
    tools = session.rpc("tools/list")["result"]["tools"]
    assert {t["name"] for t in tools} == TOOLS


def test_search_korean_substring(session: StdioSession) -> None:
    err, page, _ = session.call("search_notes", {"query": "키워드 검색"})
    assert not err and [i["id"] for i in page["items"]] == ["n-both-open"]
    err, page, _ = session.call("search_notes", {"query": "공개"})
    ids = {i["id"] for i in page["items"]}
    assert ids and ids <= VISIBLE and page["total"] == len(ids)


def test_search_like_characters_are_literal(session: StdioSession) -> None:
    for query in ("100%", "완료_보고", "\\", "%", "'", '"'):
        err, page, _ = session.call("search_notes", {"query": query})
        assert not err and [i["id"] for i in page["items"]] == ["n-special"], query
    err, page, _ = session.call("search_notes", {"query": "100_"})  # '_' must not match '%'
    assert not err and page["items"] == []


def test_search_empty_result(session: StdioSession) -> None:
    err, page, _ = session.call("search_notes", {"query": "존재하지않는검색어"})
    assert not err
    assert page == {"items": [], "total": 0, "hasMore": False, "nextOffset": None}


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("search_notes", {"query": ""}),
        ("search_notes", {"query": "x" * 201}),
        ("search_notes", {"query": "ok", "limit": 0}),
        ("search_notes", {"query": "ok", "limit": 101}),
        ("search_notes", {"query": "ok", "offset": -1}),
        ("list_notes", {"limit": "5"}),
        ("get_note", {"note_id": ""}),
        ("get_note", {"note_id": 5}),
    ],
)
def test_invalid_arguments_are_rejected(
    session: StdioSession, tool: str, args: dict[str, object]
) -> None:
    err, payload, text = session.call(tool, args)
    assert err and payload["code"] == "invalid_argument"
    assert "SYNMARK" not in text


def test_list_notes_all_includes_uncategorized_without_duplicates(session: StdioSession) -> None:
    ids = _all_ids(session)
    assert set(ids) == VISIBLE and len(ids) == len(set(ids))
    assert CASES["true_uncategorized"] in ids  # uncategorized is listed
    assert CASES["duplicate_open_membership"] in ids  # two notebooks, still once


def test_list_notes_per_notebook(session: StdioSession) -> None:
    expected = DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED[ALLOWED_NONE]
    for nb, notes in expected.items():
        ids = _all_ids(session, notebook_id=nb)
        assert set(ids) == notes and len(ids) == len(set(ids)), nb
    dup = CASES["duplicate_open_membership"]
    assert dup in _all_ids(session, notebook_id="nb-open-a")
    assert dup in _all_ids(session, notebook_id="nb-open-b")  # once per notebook
    for hidden in (*DEFAULT_EXPECTED_HIDDEN_NOTEBOOKS_BY_ALLOWED[ALLOWED_NONE], "nb-missing"):
        err, page, _ = session.call("list_notes", {"notebook_id": hidden})
        assert not err and page["items"] == [] and page["total"] == 0, hidden


def test_deleted_trashed_inactive_never_listed(session: StdioSession) -> None:
    ids = set(_all_ids(session))
    for case in ("trashed", "deleted", "in_deleted_notebook", "in_inactive_notebook"):
        assert CASES[case] not in ids


def test_paging_boundaries(session: StdioSession) -> None:
    total = len(VISIBLE)
    err, last, _ = session.call("list_notes", {"limit": total, "offset": 0})
    assert not err and len(last["items"]) == total and not last["hasMore"]
    err, edge, _ = session.call("list_notes", {"limit": total - 1, "offset": 0})
    assert edge["hasMore"] and edge["nextOffset"] == total - 1
    err, tail, _ = session.call("list_notes", {"limit": 5, "offset": total - 1})
    assert len(tail["items"]) == 1 and not tail["hasMore"] and tail["total"] == total
    err, beyond, _ = session.call("list_notes", {"limit": 5, "offset": total})
    assert beyond["items"] == [] and beyond["total"] == total and not beyond["hasMore"]


def test_ordering_is_stable_newest_first(session: StdioSession) -> None:
    _, page, _ = session.call("list_notes", {"limit": 100})
    stamps = [datetime.fromisoformat(i["updatedAt"]) for i in page["items"]]  # absolute instants
    assert stamps == sorted(stamps, reverse=True)
    ids = [i["id"] for i in page["items"]]
    assert [i for i in ids if i in DEFAULT_EXPECTED_ORDER_TIE] == list(DEFAULT_EXPECTED_ORDER_TIE)
    assert ids == _all_ids(session)  # same order whichever page size is used


def test_get_note_chunked_continue_reading(session: StdioSession) -> None:
    n = "n-long"  # 24,000 characters
    text, offset, version = "", 0, None
    while True:
        args: dict[str, object] = {"note_id": n, "limit": 10_000, "offset": offset}
        if version is not None:
            args["version"] = version
        err, part, _ = session.call("get_note", args)
        assert not err and part["contentFormat"] == "plain"
        assert part["length"] <= 10_000 and part["totalLength"] == 24_000
        version = version or part["version"]
        assert part["version"] == version
        text += part["content"]
        if not part["hasMore"]:
            assert part["nextOffset"] is None
            break
        offset = part["nextOffset"]
    assert len(text) == 24_000
    err, bad, _ = session.call("get_note", {"note_id": n, "offset": 10_000})  # no version
    assert err and bad["code"] == "invalid_argument"


def test_get_note_empty_text(session: StdioSession) -> None:
    err, note, _ = session.call("get_note", {"note_id": "n-empty-text"})
    assert not err and note["content"] == "" and note["totalLength"] == 0 and not note["hasMore"]


def test_changed_note_asks_to_restart(e2e_db: Path, session: StdioSession) -> None:
    err, first, _ = session.call("get_note", {"note_id": "n-long", "limit": 100})
    assert not err and first["hasMore"]
    writer = sqlite3.connect(e2e_db)  # the app edits the note between two reads
    writer.execute("UPDATE notes SET revision = revision + 1 WHERE id = 'n-long'")
    writer.commit()
    writer.close()
    err, again, _ = session.call(
        "get_note", {"note_id": "n-long", "offset": 100, "version": first["version"]}
    )
    assert err and again["code"] == "note_changed"


def test_status_and_metadata_expose_only_visible_data(session: StdioSession) -> None:
    err, status, _ = session.call("get_source_status")
    assert not err and status["connected"] and status["schemaOk"]
    assert status["visibleNoteCount"] == len(VISIBLE)
    assert status["allowedSpaceNames"] == []
    err, nbs, _ = session.call("list_notebooks")
    expected = DEFAULT_EXPECTED_NOTEBOOK_NOTES_BY_ALLOWED[ALLOWED_NONE]
    assert {i["id"]: i["noteCount"] for i in nbs["items"]} == {
        k: len(v) for k, v in expected.items()
    }
    err, tags, _ = session.call("list_tags")
    assert {i["title"]: i["noteCount"] for i in tags["items"]} == {
        k.removeprefix("#"): v for k, v in DEFAULT_EXPECTED_TAG_COUNTS.items()
    }


def test_space_allow_list_changes_visibility(open_space_session: StdioSession) -> None:
    ids = set(_all_ids(open_space_session))
    assert ids == DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_OPEN]
    err, status, _ = open_space_session.call("get_source_status")
    assert status["allowedSpaceNames"] == ["열린 스페이스"]
    err, note, _ = open_space_session.call("get_note", {"note_id": "n-ws-open"})
    assert not err and note["id"] == "n-ws-open"
    for locked in ("n-ws-locked", "n-ws-deleted", "n-ws-dup"):  # names allowed or not
        err, payload, _ = open_space_session.call("get_note", {"note_id": locked})
        assert err and payload["code"] == "not_found"


def test_protected_and_missing_ids_are_indistinguishable(session: StdioSession) -> None:
    _, _, missing = session.call("get_note", {"note_id": "n-definitely-missing"})
    for hidden in HIDDEN:
        err, _, text = session.call("get_note", {"note_id": hidden})
        assert err and text == missing, hidden


def test_no_protected_marker_on_wire_or_stderr(session: StdioSession) -> None:
    markers = [*default_protected_markers().values(), *FORBIDDEN_IN_OUTPUT]
    for hidden in HIDDEN:
        session.call("get_note", {"note_id": hidden})
    for marker in markers:
        session.call("search_notes", {"query": marker})
    _all_ids(session)
    for nb in (*DEFAULT_EXPECTED_HIDDEN_NOTEBOOKS_BY_ALLOWED[ALLOWED_OPEN], "nb-ws-open"):
        session.call("list_notes", {"notebook_id": nb})
        session.call("search_notes", {"query": "소속", "notebook_id": nb})
    session.call("list_notebooks")
    session.call("list_tags")
    session.call("get_source_status")
    stderr = session.close()
    leaked = [m for m in markers if m in session.wire or m in stderr]
    assert leaked == []
    assert "Traceback" not in stderr
    session.assert_wire_is_json_rpc()  # every line, including any after the last response


def test_database_logical_data_is_unchanged(e2e_db: Path, session: StdioSession) -> None:
    def dump() -> list[str]:
        con = sqlite3.connect(f"{e2e_db.resolve().as_uri()}?mode=ro", uri=True)
        try:
            return list(con.iterdump())
        finally:
            con.close()

    before = dump()
    _all_ids(session)
    session.call("search_notes", {"query": "%"})
    session.call("get_note", {"note_id": "n-long", "limit": 100})
    session.call("list_notebooks")
    session.call("list_tags")
    session.call("get_source_status")
    session.close()
    assert dump() == before  # logical data and schema; sidecar bytes are SQLite's business


def test_source_failures_are_sanitized(tmp_path: Path) -> None:
    missing = tmp_path / "private-folder" / "nope.sqlite3"
    s = StdioSession(_env(missing, None))
    try:
        for tool, args in (
            ("list_notes", {}),
            ("get_note", {"note_id": "x"}),
            ("get_source_status", {}),
        ):
            reply = s.rpc("tools/call", {"name": tool, "arguments": args})
            text = reply["result"]["content"][0]["text"]
            assert reply["result"]["isError"] and '"code": "source_missing"' in text, tool
            assert "private-folder" not in text and "nope" not in text
    finally:
        stderr = s.close()
    assert "private-folder" not in stderr and "nope.sqlite3" not in stderr
    assert not missing.exists() and not missing.parent.exists()  # nothing was created


def test_html_only_markers_are_in_the_db_but_never_in_any_response(
    e2e_db: Path, session: StdioSession
) -> None:
    assert FORBIDDEN_IN_OUTPUT  # the sample set really defines HTML-only markers
    con = sqlite3.connect(f"{e2e_db.resolve().as_uri()}?mode=ro", uri=True)
    try:
        for marker in FORBIDDEN_IN_OUTPUT:  # positive control: present in the stored html
            hits = {
                r[0]
                for r in con.execute("SELECT id FROM notes WHERE html LIKE ?", (f"%{marker}%",))
            }
            assert {"n-both-open", *HTML_FALLBACK_NOTES} <= hits, marker
            assert (
                con.execute(
                    "SELECT count(*) FROM notes "
                    "WHERE text LIKE ? OR title LIKE ? OR summary LIKE ?",
                    (f"%{marker}%",) * 3,
                ).fetchone()[0]
                == 0
            )
    finally:
        con.close()
    for marker in FORBIDDEN_IN_OUTPUT:
        err, page, text = session.call("search_notes", {"query": marker})
        assert not err and page["items"] == [], marker
    for note_id in ("n-both-open", *HTML_FALLBACK_NOTES):
        err, note, text = session.call("get_note", {"note_id": note_id})
        assert not err, note_id
        assert not [m for m in FORBIDDEN_IN_OUTPUT if m in text], note_id
    _, plain, _ = session.call("get_note", {"note_id": "n-both-open"})
    assert plain["content"] == "한국어 키워드 검색 본문"  # plain-text positive control
    for note_id in HTML_FALLBACK_NOTES:  # NULL / empty text never falls back to html
        _, note, _ = session.call("get_note", {"note_id": note_id})
        assert note["content"] == "" and note["totalLength"] == 0
    _all_ids(session)
    stderr = session.close()
    session.assert_wire_is_json_rpc()
    assert not [m for m in FORBIDDEN_IN_OUTPUT if m in session.wire or m in stderr]
