"""The reviewer sample DB against docs/REVIEWER.md, over a real stdio server (D-07 R1-1).

Builds the invented English database, never a real one. The walkthrough steps 1-5 are asserted
in several time zones because a date filter uses the machine's local calendar.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.fixtures.sample_db import (
    DEMO_DATE,
    LOCKED_NOTEBOOK,
    LOCKED_WORD,
    OPEN_NOTEBOOKS,
    SYNC_TITLE,
    TAGS,
    build_sample_db,
)
from tests.integration.conftest import StdioSession, _env

ZONES = ["UTC", "America/Los_Angeles", "Asia/Seoul", "Pacific/Honolulu"]


@pytest.fixture(scope="module")
def sample_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return build_sample_db(tmp_path_factory.mktemp("sample") / "upnote-mcp-sample-db.sqlite3")


@pytest.fixture(params=ZONES)
def session(request: pytest.FixtureRequest, sample_db: Path) -> Iterator[StdioSession]:
    s = StdioSession({**_env(sample_db, None), "TZ": request.param})
    try:
        yield s
    finally:
        s.close()


def test_step1_status_is_connected_and_counts_only_visible(session: StdioSession):
    err, body, _ = session.call("get_source_status")
    assert not err
    assert body["connected"] is True and body["schemaOk"] is True
    assert body["visibleNotebookCount"] == len(OPEN_NOTEBOOKS)
    assert body["visibleNoteCount"] == 12  # 14 notes, 2 of them in the locked notebook


def test_step2_notebooks_and_tags_without_the_locked_notebook(session: StdioSession):
    _, nbs, text = session.call("list_notebooks")
    assert {i["title"] for i in nbs["items"]} == set(OPEN_NOTEBOOKS.values())
    assert LOCKED_NOTEBOOK[1] not in text and LOCKED_NOTEBOOK[0] not in text
    _, tags, _ = session.call("list_tags")
    assert {i["title"] for i in tags["items"]} == set(TAGS)


def test_step3_search_for_the_demo_date_finds_notes_with_snippets(session: StdioSession):
    err, body, text = session.call("search_notes", {"query": DEMO_DATE})
    assert not err
    assert {i["id"] for i in body["items"]} == {"sample-note-01", "sample-note-02"}
    assert all(i["matchCount"] >= 1 and DEMO_DATE in "".join(i["snippets"]) for i in body["items"])
    assert LOCKED_WORD not in text  # the locked notebook also holds this date


def test_locked_notebook_content_is_never_returned(session: StdioSession):
    _, found, _ = session.call("search_notes", {"query": LOCKED_WORD})
    assert found["items"] == [] and found["total"] == 0
    for note_id in ("sample-note-13", "sample-note-14"):
        err, body, _ = session.call("get_note", {"note_id": note_id})
        assert err and body["code"] == "not_found"


def test_step4_search_then_read_the_note(session: StdioSession):
    _, found, _ = session.call("search_notes", {"query": "team sync"})
    assert [i["title"] for i in found["items"]] == [SYNC_TITLE]
    err, note, _ = session.call("get_note", {"note_id": found["items"][0]["id"]})
    assert not err and DEMO_DATE in note["content"] and note["title"] == SYNC_TITLE


def test_step5_notes_created_on_the_demo_date(session: StdioSession):
    err, body, _ = session.call("list_notes", {"created_from": DEMO_DATE, "created_to": DEMO_DATE})
    assert not err
    assert [i["id"] for i in body["items"]] == ["sample-note-01"]
    assert body["total"] == 1  # note-02 only mentions the date; note-13/14 are hidden


def test_same_code_writes_the_same_bytes(tmp_path: Path):
    paths = [build_sample_db(tmp_path / f"{n}.sqlite3") for n in "ab"]
    digests = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    assert digests[0] == digests[1]


def test_cli_refuses_to_overwrite_and_creates_a_new_file(tmp_path: Path):
    out = tmp_path / "cli.sqlite3"
    cmd = [sys.executable, "-m", "tests.fixtures.sample_db", str(out)]
    assert subprocess.run(cmd, capture_output=True).returncode == 0  # noqa: S603
    before = out.read_bytes()
    again = subprocess.run(cmd, capture_output=True)  # noqa: S603
    assert again.returncode != 0 and out.read_bytes() == before
