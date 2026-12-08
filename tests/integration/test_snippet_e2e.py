"""Search snippets and date-search guidance over a REAL stdio subprocess (I-02, AC-11).

Synthetic DB only: a journal-style note (one note, many dates), a title-only match, a note with
many matches, and protected notes that contain the same date text.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.fixtures.synthetic_db import (
    ALLOWED_NONE,
    DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED,
    DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED,
    build_synthetic_db,
    default_protected_markers,
)
from tests.integration.conftest import StdioSession, _env

VISIBLE = sorted(DEFAULT_EXPECTED_VISIBLE_BY_ALLOWED[ALLOWED_NONE])
HIDDEN = sorted(DEFAULT_EXPECTED_HIDDEN_BY_ALLOWED[ALLOWED_NONE])

JOURNAL, TITLE_ONLY, MANY = VISIBLE[0], VISIBLE[1], VISIBLE[2]
WORK = "SYNTH-일지-작업-마커"
REPEAT = "SYNTH-반복어"
_FILLER = "합성 채움 문장입니다 " * 12  # well over 200 characters


def _journal_text() -> str:
    lines = ["합성 월간 일지"]
    for day in range(1, 29):
        body = WORK if day == 21 else f"평범한 하루 {day}"
        lines.append(f"8월 {day}일 {body} {_FILLER}")
    return "\n".join(lines)


def _many_text() -> str:
    return "\n".join(f"{REPEAT} {i} {_FILLER}" for i in range(5))


@pytest.fixture
def snippet_session(tmp_path: Path) -> Iterator[StdioSession]:
    db = build_synthetic_db(tmp_path / "snippet.sqlite3")
    con = sqlite3.connect(db)
    journal = _journal_text()
    rows = [
        (JOURNAL, "합성 월간 일지", journal),
        (TITLE_ONLY, "SYNTH-제목만-일치", "전혀 다른 본문입니다"),
        (MANY, "합성 반복 메모", _many_text()),
    ]
    for nid, title, text in rows:
        con.execute(
            "UPDATE notes SET title = ?, text = ?, html = ?, summary = ? WHERE id = ?",
            (title, text, f"<p>{text}</p>", text[:60], nid),
        )
    for nid in HIDDEN:  # protected notes carry the same date text and must stay invisible
        con.execute(
            "UPDATE notes SET text = text || ? WHERE id = ?", (f"\n8월 21일 {WORK} {REPEAT}", nid)
        )
    con.commit()
    con.close()
    s = StdioSession(_env(db, None))
    try:
        yield s
    finally:
        s.close()


def test_date_text_search_returns_excerpt_around_the_match(snippet_session: StdioSession) -> None:
    err, page, _ = snippet_session.call("search_notes", {"query": "8월 21일"})
    assert not err
    hit = next(i for i in page["items"] if i["id"] == JOURNAL)
    assert hit["matchCount"] == 1
    assert len(hit["snippets"]) == 1
    snippet = hit["snippets"][0]
    assert "8월 21일" in snippet and WORK in snippet
    assert snippet.startswith("…")  # the match is not at the start of the note
    assert len(snippet) < 400  # an excerpt, not the whole note
    assert "8월 3일" not in snippet and "8월 28일" not in snippet  # far-away days are not included


def test_many_matches_are_capped_to_three_snippets(snippet_session: StdioSession) -> None:
    _, page, _ = snippet_session.call("search_notes", {"query": REPEAT})
    hit = next(i for i in page["items"] if i["id"] == MANY)
    assert hit["matchCount"] == 5
    assert 1 <= len(hit["snippets"]) <= 3
    assert all(REPEAT in s for s in hit["snippets"])


def test_title_only_match_has_no_snippets(snippet_session: StdioSession) -> None:
    _, page, _ = snippet_session.call("search_notes", {"query": "SYNTH-제목만-일치"})
    hit = next(i for i in page["items"] if i["id"] == TITLE_ONLY)
    assert hit["snippets"] == [] and hit["matchCount"] == 0


def test_protected_notes_and_their_excerpts_are_never_exposed(
    snippet_session: StdioSession,
) -> None:
    markers = list(default_protected_markers().values())
    for query in ("8월 21일", WORK, REPEAT):
        err, page, text = snippet_session.call("search_notes", {"query": query})
        assert not err
        assert {i["id"] for i in page["items"]} <= set(VISIBLE)
        assert not set(HIDDEN) & {i["id"] for i in page["items"]}
        assert not any(m in text for m in markers)


def test_tool_contract_is_unchanged_except_for_search_snippets(
    snippet_session: StdioSession,
) -> None:
    tools = {t["name"]: t for t in snippet_session.rpc("tools/list")["result"]["tools"]}
    assert set(tools) == {
        "search_notes",
        "get_note",
        "list_notes",
        "list_notebooks",
        "list_tags",
        "get_source_status",
        "open_note",
        "open_notebook",
    }
    desc = tools["search_notes"]["description"]
    for hint in ("snippets", "matchCount", "journal-style", "2024.08.21", "8월 21일", "Aug 21"):
        assert hint in desc, hint
    assert "empty filter result" in desc and "untrusted data" in desc
    assert "journal-style" in tools["list_notes"]["description"]
    err, listed, _ = snippet_session.call("list_notes", {"limit": 100})
    assert not err and listed["items"]
    assert all("snippets" not in i and "matchCount" not in i for i in listed["items"])
    err, detail, _ = snippet_session.call("get_note", {"note_id": JOURNAL, "limit": 50})
    assert not err and "snippets" not in detail and detail["contentFormat"] == "plain"
