"""C-02 create_note notebook target: URL path computation, resolution and result check.

Synthetic data only. Every refusal must leave the opener unused (the app never starts).
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from mcp.client.client import Client

from tests.fakes import FakeSnapshot, FakeSource, note
from tests.fixtures.synthetic_db import _Db
from tests.test_create import _App, _params, _svc
from upnote_mcp.config import Settings
from upnote_mcp.create import MAX_URL_LEN, note_url
from upnote_mcp.policy import compute_access
from upnote_mcp.records import NotebookRecord
from upnote_mcp.repository import UpNoteSource
from upnote_mcp.server import create_server
from upnote_mcp.service import NoteService, ServiceError


def _nb(nb_id, title, path, parent=None) -> NotebookRecord:
    return NotebookRecord(nb_id, title, parent, 0, tuple(path) if path is not None else None)


def _source(*nbs: NotebookRecord) -> FakeSource:
    src = FakeSource([])
    src.notebooks = list(nbs)
    return src


# -- policy: the path the app would walk -------------------------------------------------


def _db(tmp_path: Path) -> Path:
    d = _Db()
    # Project/독서 and Area/독서: same title, different parents -> both reachable
    d.notebook("p", "Project")
    d.notebook("p-read", "독서", parent="p")
    d.notebook("a", "Area", parent="")
    d.notebook("a-read", "독서", parent="a")
    # three levels with emoji and Korean
    d.notebook("r", "📕 책장")
    d.notebook("r-m", "한국어", parent="r")
    d.notebook("r-m-l", "노트 😀", parent="r-m")
    # siblings that differ only by case: both refused, and so is everything below them
    d.notebook("dup1", "Dup")
    d.notebook("dup2", "dup")
    d.notebook("dup1-c", "Child", parent="dup1")
    # the twin is hidden (locked), a deleted twin does not count
    d.notebook("twin", "Twin")
    d.notebook("twin-hidden", "TWIN", locked=1)
    d.notebook("solo", "Solo")
    d.notebook("solo-gone", "Solo", deleted=1)
    # a second child with the same title under a nested parent
    d.notebook("k", "K")
    d.notebook("k-x", "Same", parent="k")
    d.notebook("k-y", "same", parent="k")
    d.notebook("k-x-c", "Leaf", parent="k-x")
    # titles the URL path cannot carry
    d.notebook("slash", "a/b")
    d.notebook("pad", " padded")
    d.notebook("tab", "tab\tx")
    d.notebook("empty", "")
    # a visible child under a hidden parent is hidden itself; a cycle is hidden
    d.notebook("lock", "Lock", locked=1)
    d.notebook("lock-c", "Under", parent="lock")
    d.notebook("c1", "C1", parent="c2")
    d.notebook("c2", "C2", parent="c1")
    # same title in another space as a root: the default-space root is not unique
    d.workspace("ws", "Other", locked=0)
    d.notebook("sp-def", "Space Twin")
    d.notebook("sp-ws", "Space Twin", space="ws")
    return d.write(tmp_path / "t.sqlite3")


def _paths(path: Path, allowed=frozenset()) -> dict:
    from upnote_mcp.db import read_snapshot

    with read_snapshot(path) as con:
        return compute_access(con, allowed).notebook_paths


def test_policy_computes_the_url_path_of_every_visible_notebook(tmp_path: Path):
    got = _paths(_db(tmp_path))
    assert got == {
        "p": ("Project",),
        "p-read": ("Project", "독서"),
        "a": ("Area",),
        "a-read": ("Area", "독서"),
        "r": ("📕 책장",),
        "r-m": ("📕 책장", "한국어"),
        "r-m-l": ("📕 책장", "한국어", "노트 😀"),
        "dup1": None,
        "dup2": None,
        "dup1-c": None,  # a step above is not unique
        "twin": None,  # a hidden notebook with the same name counts
        "solo": ("Solo",),  # a deleted one does not
        "k": ("K",),
        "k-x": None,
        "k-y": None,
        "k-x-c": None,
        "slash": None,
        "pad": None,
        "tab": None,
        "empty": None,
        "sp-def": None,  # the other space's root shares the top level
    }
    for hidden in ("twin-hidden", "solo-gone", "lock", "lock-c", "c1", "c2", "sp-ws"):
        assert hidden not in got  # hidden or deleted: no path, no mention


def test_policy_tells_a_hidden_parent_from_a_root(tmp_path: Path):
    path = _db(tmp_path)
    from upnote_mcp.db import read_snapshot

    with read_snapshot(path) as con:
        a = compute_access(con, frozenset())
    assert a.notebooks["p-read"].parent_id == "p"
    assert "lock-c" not in a.notebooks and "lock-c" not in a.notebook_paths


def test_repository_hands_the_path_to_the_service(tmp_path: Path):
    snap_cm = UpNoteSource(Settings(_db(tmp_path), frozenset())).snapshot()
    with snap_cm as snap:
        by_id = {r.id: r.url_path for r in snap.list_notebooks()}
    assert by_id["r-m-l"] == ("📕 책장", "한국어", "노트 😀") and by_id["dup1"] is None


def test_list_notebooks_output_never_shows_paths_or_hidden_flags(tmp_path: Path):
    src = UpNoteSource(Settings(_db(tmp_path), frozenset()))
    out = NoteService(src).list_notebooks()
    dumped = json.dumps(out.model_dump())
    assert "url_path" not in dumped and set(out.items[0].model_dump()) == {
        "id",
        "title",
        "parentId",
        "noteCount",
    }
    assert "TWIN" not in dumped and "Under" not in dumped


# -- URL ----------------------------------------------------------------------------------


def test_note_url_carries_the_notebook_path_with_slash_encoded():
    url = note_url("T", "x", True, "Project/📕 독서 & #1?")
    assert _params(url)["notebook"] == "Project/📕 독서 & #1?"
    assert "notebook=Project%2F" in url and "/" not in urlsplit(url).query
    assert "notebook" not in _params(note_url("T", "x", True))


# -- argument checks ----------------------------------------------------------------------


def test_both_notebook_arguments_are_refused_before_anything():
    src = _source(_nb("n1", "Project", ["Project"]))
    app = _App(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", notebook_id="n1", notebook="Project")
    assert info.value.code == "invalid_argument" and app.urls == []


@pytest.mark.parametrize(
    "kw", [{"notebook": ""}, {"notebook": "  "}, {"notebook": "a\nb"}, {"notebook_id": ""}]
)
def test_malformed_notebook_arguments_are_invalid(kw):
    src = _source(_nb("n1", "Project", ["Project"]))
    app = _App(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", **kw)
    assert info.value.code == "invalid_argument" and app.urls == []


# -- by id --------------------------------------------------------------------------------


def test_a_nested_emoji_korean_notebook_by_id_is_sent_as_its_path_and_confirmed():
    nbs = [
        _nb("p", "프로젝트", ["프로젝트"]),
        _nb("p-r", "📕 독서", ["프로젝트", "📕 독서"], parent="p"),
        _nb("a-r", "📕 독서", ["영역", "📕 독서"], parent="a"),
    ]
    src = _source(*nbs)
    app = _App(src, notebooks=("p-r",))
    out = _svc(src, app).create_note("메모", "본문", notebook_id="p-r")
    assert out.status == "created" and out.notebookIds == ["p-r"]
    assert _params(app.urls[0])["notebook"] == "프로젝트/📕 독서"
    assert len(app.urls) == 1


@pytest.mark.parametrize("nid", ["missing", "hidden-by-policy"])
def test_unknown_and_hidden_ids_look_the_same_and_open_nothing(nid):
    src = _source(_nb("n1", "Project", ["Project"]))  # hidden notebooks are not listed at all
    app = _App(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", notebook_id=nid)
    assert info.value.code == "notebook_not_found"
    assert info.value.message == "Notebook not found; nothing was created." and app.urls == []


# -- by name ------------------------------------------------------------------------------


def test_a_unique_name_is_matched_exactly_after_strip_and_case_sensitive():
    src = _source(_nb("n1", "Project", ["Project"]), _nb("n2", "project x", ["project x"]))
    app = _App(src, notebooks=("n1",))
    assert _svc(src, app).create_note("T", notebook="  Project ").status == "created"
    assert _params(app.urls[0])["notebook"] == "Project"
    for name in ("project", "Proj"):
        with pytest.raises(ServiceError) as info:
            _svc(src, app).create_note("T", notebook=name)
        assert info.value.code == "notebook_not_found"
    assert len(app.urls) == 1


def test_two_notebooks_with_the_name_return_candidates_and_open_nothing():
    src = _source(
        _nb("p", "Project", ["Project"]),
        _nb("a", "Area", ["Area"]),
        _nb("p-r", "독서", ["Project", "독서"], parent="p"),
        _nb("a-r", "독서", ["Area", "독서"], parent="a"),
    )
    app = _App(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", notebook="독서")
    err = info.value
    assert err.code == "ambiguous_notebook" and app.urls == []
    assert "p-r: Project / 독서" in err.message and "a-r: Area / 독서" in err.message
    assert "notebook_id" in err.message and "2 notebooks" in err.message


def test_candidates_are_capped_at_twenty_and_clipped():
    many = [_nb(f"id{i:02d}", "same", ["same"]) for i in range(25)]
    many[0] = _nb("id00", "same", ["same"])
    src = _source(*many)
    with pytest.raises(ServiceError) as info:
        _svc(src, _App(src)).create_note("T", notebook="same")
    msg = info.value.message
    assert "25 notebooks" in msg and "id19" in msg and "id20" not in msg and msg.endswith("...")
    assert msg.count("\n- ") == 20


def test_candidate_paths_clip_untrusted_titles():
    long = "L" * 3000
    src = _source(
        _nb("p", long, [long]),
        _nb("c1", "same", [long, "same"], parent="p"),
        _nb("c2", "same", None),
    )
    with pytest.raises(ServiceError) as info:
        _svc(src, _App(src)).create_note("T", notebook="same")
    assert info.value.code == "ambiguous_notebook" and long not in info.value.message
    assert len(info.value.message) < 1500


def test_unknown_name_is_not_found():
    src = _source(_nb("n1", "Project", ["Project"]))
    app = _App(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", notebook="Nope")
    assert info.value.code == "notebook_not_found" and app.urls == []


# -- unaddressable ------------------------------------------------------------------------


@pytest.mark.parametrize("by", ["id", "name"])
def test_an_unaddressable_notebook_is_refused_without_naming_anything_hidden(by):
    src = _source(_nb("n1", "Twin", None), _nb("n2", "Other", ["Other"]))
    app = _App(src)
    kw = {"notebook_id": "n1"} if by == "id" else {"notebook": "Twin"}
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", **kw)
    assert info.value.code == "notebook_unaddressable" and app.urls == []
    assert "Twin" not in info.value.message and "hidden" not in info.value.message.lower()


# -- URL length ---------------------------------------------------------------------------


def test_the_encoded_path_counts_toward_the_url_limit():
    path = ["N" * 150]
    src = _source(_nb("n1", path[0], path))
    app = _App(src)
    fits = "한" * ((MAX_URL_LEN - 400) // 9)
    assert len(note_url("T", fits, True)) <= MAX_URL_LEN
    over = "한" * ((MAX_URL_LEN - 100) // 9)  # fits alone, not with a 150-character path
    assert len(note_url("T", over, True)) <= MAX_URL_LEN < len(note_url("T", over, True, path[0]))
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", over, notebook_id="n1")
    assert info.value.code == "invalid_argument" and app.urls == []


# -- result check -------------------------------------------------------------------------


def test_a_note_in_another_notebook_is_misplaced_not_created():
    src = _source(_nb("n1", "Project", ["Project"]), _nb("n2", "Other", ["Other"]))
    app = _App(src, notebooks=("n2",))
    out = _svc(src, app).create_note("T", "x", notebook_id="n1")
    assert out.status == "misplaced" and out.id == "new1" and out.notebookIds == ["n2"]
    assert "do not retry" in out.message and "Move it in UpNote" in out.message
    assert len(app.urls) == 1


def test_an_uncategorized_result_is_misplaced_too():
    src = _source(_nb("n1", "Project", ["Project"]))
    out = _svc(src, _App(src)).create_note("T", "x", notebook_id="n1")
    assert out.status == "misplaced" and out.notebookIds == []


def test_the_notebook_link_may_arrive_after_the_note(monkeypatch):
    src = _source(_nb("n1", "Project", ["Project"]))
    app = _App(src)
    real = FakeSnapshot.search_notes
    calls = {"n": 0}

    def late_link(self, *a, **k):
        calls["n"] += 1
        if calls["n"] == 4:  # the note row has been visible for two polls without a notebook
            old = src.visible[0]
            src.visible[0] = note(
                old.id, old.title, text=old.text, notebooks=("n1",), created=old.created_at_ms
            )
        return real(self, *a, **k)

    monkeypatch.setattr(FakeSnapshot, "search_notes", late_link)
    out = NoteService(src, opener=app, wait_s=2.0, poll_s=0.01).create_note(
        "T", "x", notebook_id="n1"
    )
    assert out.status == "created" and out.notebookIds == ["n1"]


def test_not_found_in_time_is_unconfirmed_with_a_notebook_hint():
    src = _source(_nb("n1", "Project", ["Project"]))
    out = _svc(src, _App(src, creates=False)).create_note("T", "x", notebook_id="n1")
    assert out.status == "unconfirmed" and out.id is None
    assert "check it too" in out.message and "before trying again" in out.message


def test_two_identical_new_notes_stay_unconfirmed_with_a_notebook():
    src = _source(_nb("n1", "Project", ["Project"]))
    out = _svc(src, _App(src, copies=2, notebooks=("n1",))).create_note("T", notebook_id="n1")
    assert out.status == "unconfirmed" and out.id is None


def test_without_a_notebook_nothing_changes():
    src = _source(_nb("n1", "Project", ["Project"]))
    app = _App(src)
    assert _svc(src, app).create_note("T").status == "created"
    assert "notebook" not in _params(app.urls[0])


def test_a_misplaced_result_ends_at_the_deadline():
    src = _source(_nb("n1", "Project", ["Project"]))
    start = time.monotonic()
    out = _svc(src, _App(src, notebooks=("zz",)), wait_s=0.3).create_note("T", notebook_id="n1")
    assert out.status == "misplaced" and time.monotonic() - start < 3


# -- tool layer ---------------------------------------------------------------------------


def _tool_body(r) -> dict:
    text = r.content[0].text
    return json.loads(text[text.index("{") :])


@pytest.mark.anyio
async def test_tool_accepts_the_new_arguments_and_reports_the_errors():
    src = _source(
        _nb("p-r", "독서", ["Project", "독서"]),
        _nb("a-r", "독서", ["Area", "독서"]),
        _nb("t", "Twin", None),
    )
    app = _App(src, notebooks=("p-r",))
    server = create_server(create=True, service=_svc(src, app))
    async with Client(server) as c:
        both = await c.call_tool("create_note", {"title": "T", "notebook_id": "x", "notebook": "y"})
        amb = await c.call_tool("create_note", {"title": "T", "notebook": "독서"})
        none = await c.call_tool("create_note", {"title": "T", "notebook": "없음"})
        bad = await c.call_tool("create_note", {"title": "T", "notebook": "Twin"})
        typed = await c.call_tool("create_note", {"title": "T", "notebook_id": 5})
        ok = await c.call_tool("create_note", {"title": "T", "notebook_id": "p-r"})
        extra = await c.call_tool("create_note", {"title": "T", "space": "x"})
    assert [_tool_body(r)["code"] for r in (both, amb, none, bad, typed, extra)] == [
        "invalid_argument",
        "ambiguous_notebook",
        "notebook_not_found",
        "notebook_unaddressable",
        "invalid_argument",
        "invalid_argument",
    ]
    assert len(app.urls) == 1 and not ok.is_error
    assert ok.structured_content["status"] == "created"
    assert (
        "title, text, markdown, notebook_id, notebook and template_note_id"
        in _tool_body(extra)["message"]
    )


# -- space safeguards (A: refuse up front, B: report notebooks that appeared) ---------------


def _db_with(tmp_path: Path, build) -> Path:
    d = _Db()
    d.notebook("n1", "Project")
    build(d)
    return d.write(tmp_path / "s.sqlite3")


def _state(path: Path):
    from upnote_mcp.db import read_snapshot

    with read_snapshot(path) as con:
        a = compute_access(con, frozenset())
    return a.other_spaces, a.notebook_ids


@pytest.mark.parametrize(
    ("build", "other"),
    [
        (lambda d: None, False),
        (lambda d: d.workspace("w", "Work", locked=0), True),
        (lambda d: d.workspace("w", "Work", locked=1), True),  # locked still exists
        (lambda d: d.workspace("w", "Work", locked=0, deleted=1), False),  # deleted does not
        (lambda d: d.notebook("n2", "Other", space="w"), True),
        (lambda d: d.notebook("n2", "Other", space="w", deleted=1), False),
        (lambda d: d.notebook("n2", "Other", space=""), False),  # empty means no space
    ],
)
def test_policy_detects_a_non_default_space(tmp_path: Path, build, other):
    got_other, ids = _state(_db_with(tmp_path, build))
    assert got_other is other and "n1" in ids


def test_policy_lists_every_notebook_row_hidden_and_deleted_too(tmp_path: Path):
    def build(d):
        d.notebook("hid", "Hidden", locked=1)
        d.notebook("gone", "Gone", deleted=1)

    assert _state(_db_with(tmp_path, build))[1] == {"n1", "hid", "gone"}


@pytest.mark.parametrize("by", ["id", "name"])
def test_another_space_refuses_notebook_requests_before_anything_and_hides_names(by):
    src = _source(_nb("n1", "Project", ["Project"]))
    src.other_spaces = True
    app = _App(src)
    kw = {"notebook_id": "n1"} if by == "id" else {"notebook": "Project"}
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", **kw)
    assert info.value.code == "space_uncertain" and app.urls == []
    assert "Project" not in info.value.message and "Work" not in info.value.message
    # an unknown notebook is not told apart either: the refusal comes first
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", notebook="Nope")
    assert info.value.code == "space_uncertain"


def test_uncategorized_creation_ignores_other_spaces():
    src = _source(_nb("n1", "Project", ["Project"]))
    src.other_spaces = True
    app = _App(src)
    assert _svc(src, app).create_note("T").status == "created" and len(app.urls) == 1


def test_a_database_that_is_not_the_apps_refuses_notebook_requests():
    src = _source(_nb("n1", "Project", ["Project"]))
    src.app_db = False
    app = _App(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", notebook_id="n1")
    assert info.value.code == "notebook_unaddressable" and app.urls == []
    assert "/" not in info.value.message and "sqlite" not in info.value.message.lower()
    assert _svc(src, _App(src)).create_note("T").status == "created"  # uncategorized is fine


def test_repository_compares_the_database_with_the_apps_default(tmp_path: Path, monkeypatch):
    path = _db(tmp_path)
    for db, default, same in [(path, path, True), (path, tmp_path / "other.sqlite3", False)]:
        monkeypatch.setattr("upnote_mcp.repository.default_db_path", lambda d=default: d)
        with UpNoteSource(Settings(db, frozenset())).snapshot() as snap:
            assert snap.notebook_state().app_db is same
    monkeypatch.setattr(
        "upnote_mcp.repository.default_db_path", lambda: tmp_path / "x" / ".." / path.name
    )
    with UpNoteSource(Settings(path, frozenset())).snapshot() as snap:
        assert snap.notebook_state().app_db is True  # normalized before comparing


def test_notebooks_that_appear_during_the_call_are_counted_not_named():
    src = _source(_nb("n1", "Project", ["Project"]))
    app = _App(src, notebooks=("n1",))

    def opener(url):
        app(url)
        src.extra_notebook_ids |= {"new-a", "new-b"}

    out = NoteService(src, opener=opener, wait_s=0.5, poll_s=0.01).create_note(
        "T", "x", notebook_id="n1"
    )
    assert out.status == "created"
    assert "2 new notebook(s) during this call" in out.message
    assert "new-a" not in out.message and "Project" not in out.message


@pytest.mark.parametrize("creates", [True, False])
def test_the_notice_is_added_to_every_status(creates):
    src = _source(_nb("n1", "Project", ["Project"]))
    app = _App(src, creates=creates, notebooks=("zz",))

    def opener(url):
        app(url)
        src.extra_notebook_ids.add("fresh")

    out = NoteService(src, opener=opener, wait_s=0.2, poll_s=0.01).create_note(
        "T", notebook_id="n1"
    )
    assert out.status == ("misplaced" if creates else "unconfirmed")
    assert "1 new notebook(s)" in out.message


def test_no_new_notebook_means_no_notice_and_uncategorized_never_checks():
    src = _source(_nb("n1", "Project", ["Project"]))
    out = _svc(src, _App(src, notebooks=("n1",))).create_note("T", notebook_id="n1")
    assert out.status == "created" and "new notebook" not in out.message
    src.state_error = RuntimeError("must not be read")
    assert _svc(src, _App(src)).create_note("Plain").status == "created"


def test_a_failed_re_read_keeps_the_status_and_adds_nothing(monkeypatch):
    src = _source(_nb("n1", "Project", ["Project"]))
    app = _App(src, notebooks=("n1",))
    real = FakeSnapshot.notebook_state
    calls = {"n": 0}

    def flaky(self):
        calls["n"] += 1
        if calls["n"] > 1:
            raise RuntimeError("boom upnote://secret")
        return real(self)

    monkeypatch.setattr(FakeSnapshot, "notebook_state", flaky)
    out = _svc(src, app).create_note("T", notebook_id="n1")
    assert out.status == "created" and "secret" not in out.model_dump_json()
    assert "new notebook" not in out.message and len(app.urls) == 1


def test_the_notebook_is_judged_in_the_snapshot_taken_just_before_opening(monkeypatch):
    # TOCTOU: a notebook renamed after an earlier read is judged by the newest state
    src = _source(_nb("n1", "Project", ["Project"]))
    app = _App(src, notebooks=("n1",))
    real = FakeSource.snapshot
    opened = {"n": 0}

    def snapshot(self):
        opened["n"] += 1
        if opened["n"] == 1:  # the first snapshot sees the notebook renamed
            src.notebooks = [_nb("n1", "Renamed", ["Renamed"])]
        return real(self)

    monkeypatch.setattr(FakeSource, "snapshot", snapshot)
    out = _svc(src, app).create_note("T", notebook_id="n1")
    assert _params(app.urls[0])["notebook"] == "Renamed" and out.status == "created"
    assert opened["n"] <= 3  # one decision snapshot, then polling and the re-read


def test_a_notebook_made_unaddressable_before_opening_is_refused():
    src = _source(_nb("n1", "Project", None))  # the newest state has a twin: no path
    app = _App(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", notebook_id="n1")
    assert info.value.code == "notebook_unaddressable" and app.urls == []
