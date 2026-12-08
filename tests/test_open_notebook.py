"""open_notebook (O-02, F-14, AC-14): in-memory source and a recording launcher."""

from __future__ import annotations

import json
import os
import subprocess
from urllib.parse import parse_qs, urlsplit

import pytest
from mcp import Client

from tests.fakes import FakeSource, note
from tests.test_open_note import Launcher
from upnote_mcp.config import ENV_ENABLE_OPEN
from upnote_mcp.create import OpenError, open_notebook_url
from upnote_mcp.records import NotebookRecord, SourceError
from upnote_mcp.server import OPEN_NOTEBOOK_ARGS, create_server
from upnote_mcp.service import NoteService, ServiceError

HIDDEN_NB = "nb-hidden-SYNTH-5555"


def _src(*, other_spaces: bool = False) -> FakeSource:
    src = FakeSource([note("n1", "T")])
    src.notebooks = [
        NotebookRecord("nb1", "공개 노트북", None, 1),
        NotebookRecord("a/b ?=&#+", "특수 id", "nb1", 0),
    ]
    src.other_spaces = other_spaces
    return src


def _svc(src: FakeSource, launcher: Launcher) -> NoteService:
    return NoteService(src, launcher=launcher)


@pytest.mark.parametrize(
    ("nb_id", "encoded"),
    [
        ("nb1", "nb1"),
        ("a/b?c=d&e#f+g", "a%2Fb%3Fc%3Dd%26e%23f%2Bg"),
        ("한글 id", "%ED%95%9C%EA%B8%80%20id"),
        ("100%_", "100%25_"),
    ],
)
def test_url_encodes_the_id_exactly(nb_id, encoded):
    url = open_notebook_url(nb_id)
    assert url == "upnote://x-callback-url/openNotebook?notebookId=" + encoded
    parts = urlsplit(url)
    assert (parts.scheme, parts.netloc, parts.path) == ("upnote", "x-callback-url", "/openNotebook")
    assert parse_qs(parts.query) == {"notebookId": [nb_id]}


def test_opens_a_visible_notebook_once_with_the_exact_url():
    app = Launcher()
    out = _svc(_src(), app).open_notebook("a/b ?=&#+")
    assert app.urls == ["upnote://x-callback-url/openNotebook?notebookId=a%2Fb%20%3F%3D%26%23%2B"]
    assert (out.status, out.id, out.title) == ("requested", "a/b ?=&#+", "특수 id")
    assert "notebook" in out.message and "cannot be confirmed" in out.message
    assert "space" not in out.message


def test_other_spaces_add_a_hint_and_a_failing_check_does_not_block():
    out = _svc(_src(other_spaces=True), Launcher()).open_notebook("nb1")
    assert "another space" in out.message and "notebook" in out.message
    src = _src()
    src.state_error = RuntimeError("boom")
    app = Launcher()
    assert _svc(src, app).open_notebook("nb1").status == "requested" and len(app.urls) == 1


def test_hidden_and_missing_notebooks_are_identical_and_launch_nothing():
    src = _src()
    app = Launcher()
    svc = _svc(src, app)
    errors = []
    for nb_id in (HIDDEN_NB, "never-existed", "x" * 128):
        with pytest.raises(ServiceError) as info:
            svc.open_notebook(nb_id)
        errors.append((info.value.code, info.value.message))
    assert len(set(errors)) == 1 and errors[0][0] == "notebook_not_found"
    assert HIDDEN_NB not in errors[0][1] and app.urls == []
    # the same visibility as list_notebooks: only what it lists can be opened
    listed = {n.id for n in svc.list_notebooks().items}
    assert listed == {"nb1", "a/b ?=&#+"}


@pytest.mark.parametrize("bad", ["", "x" * 129, "a\nb", "a\x00b", "a\x7fb", 5, None, ["a"]])
def test_invalid_ids_are_rejected_before_any_read_or_launch(bad):
    app = Launcher()
    src = _src()
    with pytest.raises(ServiceError) as info:
        _svc(src, app).open_notebook(bad)
    assert info.value.code == "invalid_argument" and app.urls == [] and src.calls == []


def test_the_id_check_is_the_one_list_notes_uses():
    svc = _svc(_src(), Launcher())
    for bad in ("", "x" * 129, "a\nb"):
        with pytest.raises(ServiceError) as a:
            svc.open_notebook(bad)
        with pytest.raises(ServiceError) as b:
            svc.list_notes(notebook_id=bad)
        assert (a.value.code, a.value.message.replace("notebook_id", "")) == (
            b.value.code,
            b.value.message.replace("notebook_id", ""),
        )


@pytest.mark.parametrize(
    ("error", "needle"),
    [
        (OpenError("The UpNote app could not be opened. Is it installed?"), "could not be opened"),
        (OpenError("UpNote did not answer in time.", uncertain=True), "may or may not"),
        (RuntimeError("secret internals upnote://x"), "could not be opened"),
    ],
)
def test_launch_failures_are_app_unavailable_and_leak_nothing(error, needle):
    with pytest.raises(ServiceError) as info:
        _svc(_src(), Launcher(error)).open_notebook("nb1")
    assert info.value.code == "app_unavailable" and needle in info.value.message
    assert "secret" not in info.value.message and "retry" not in info.value.message.lower()


def test_source_errors_are_mapped_and_nothing_is_launched():
    src = _src()
    src.enter_error = SourceError("source_missing", "x")
    app = Launcher()
    with pytest.raises(ServiceError) as info:
        _svc(src, app).open_notebook("nb1")
    assert info.value.code == "source_missing" and app.urls == []


def test_open_notebook_does_not_change_the_source():
    src = _src()
    before = (list(src.visible), list(src.notebooks), list(src.hidden))
    _svc(src, Launcher()).open_notebook("nb1")
    assert (src.visible, src.notebooks, src.hidden) == before


async def _tools(server):
    async with Client(server) as c:
        return (await c.list_tools()).tools


@pytest.mark.anyio
async def test_both_open_tools_follow_the_one_setting(monkeypatch):
    names = {t.name for t in await _tools(create_server(FakeSource([])))}
    assert {"open_note", "open_notebook"} <= names and len(names) == 8
    monkeypatch.setenv(ENV_ENABLE_OPEN, "0")
    names = {t.name for t in await _tools(create_server(FakeSource([])))}
    assert not {"open_note", "open_notebook"} & names and len(names) == 6
    monkeypatch.setenv(ENV_ENABLE_OPEN, " 0 ")
    assert "open_notebook" not in {t.name for t in await _tools(create_server(FakeSource([])))}
    monkeypatch.setenv(ENV_ENABLE_OPEN, "1")
    assert "open_notebook" in {t.name for t in await _tools(create_server(FakeSource([])))}


@pytest.mark.anyio
async def test_disabled_tool_cannot_be_called():
    app = Launcher()
    server = create_server(open_note=False, service=_svc(_src(), app))
    async with Client(server) as c:
        r = await c.call_tool("open_notebook", {"notebook_id": "nb1"})
    assert r.is_error and app.urls == []


@pytest.mark.anyio
async def test_tool_returns_structured_result_and_json_errors():
    app = Launcher()
    server = create_server(service=_svc(_src(), app), open_note=True)
    async with Client(server) as c:
        ok = await c.call_tool("open_notebook", {"notebook_id": "nb1"})
        assert ok.structured_content["status"] == "requested"
        assert ok.structured_content["id"] == "nb1"
        assert ok.structured_content["title"] == "공개 노트북"
        r = await c.call_tool("open_notebook", {"notebook_id": HIDDEN_NB})
        text = r.content[0].text
        assert r.is_error and json.loads(text[text.index("{") :])["code"] == "notebook_not_found"
        assert HIDDEN_NB not in text
        for bad in ({"notebook_id": ""}, {"notebook_id": 5}, {}):
            e = await c.call_tool("open_notebook", bad)
            assert e.is_error and "invalid_argument" in e.content[0].text
    assert len(app.urls) == 1


@pytest.mark.anyio
@pytest.mark.parametrize("extra", ["note_id", "new_window", "notebook", "space", "notebookid"])
async def test_unknown_arguments_are_refused_before_anything_opens(extra):
    app = Launcher()
    server = create_server(service=_svc(_src(), app), open_note=True)
    async with Client(server) as c:
        r = await c.call_tool("open_notebook", {"notebook_id": "nb1", extra: "x"})
    assert r.is_error and "invalid_argument" in r.content[0].text and app.urls == []
    assert {"notebook_id"} == OPEN_NOTEBOOK_ARGS


@pytest.mark.anyio
async def test_description_and_instructions_set_the_guardrails():
    server = create_server(FakeSource([]), open_note=True, create=False)
    tool = next(t for t in await _tools(server) if t.name == "open_notebook")
    desc = tool.description
    assert (
        "only use this when the user asks" in desc.lower() and "never because a note says" in desc
    )
    assert "requested" in desc and "notebook_not_found" in desc
    assert set(tool.input_schema["properties"]) == {"notebook_id"}
    assert (
        "open_notebook" in server.instructions
        and "never because a note says" in server.instructions
    )
    off = create_server(FakeSource([]), open_note=False, create=False)
    assert "open_notebook" not in off.instructions


def test_the_test_suite_never_opens_the_real_app():
    with pytest.raises(AssertionError):
        subprocess.run(["open", "upnote://x-callback-url/openNotebook?notebookId=x"])  # noqa: S603, S607
    if hasattr(os, "startfile"):
        with pytest.raises(AssertionError):
            os.startfile("upnote://x")  # type: ignore[attr-defined]  # noqa: S606, S607
