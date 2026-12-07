"""C-01 create_note: URL building, OS openers, service flow and the opt-in Tool (no real app)."""

from __future__ import annotations

import json
import os
import subprocess
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from mcp.client.client import Client

from tests.fakes import FakeSnapshot, FakeSource, note
from upnote_mcp.config import ENV_ENABLE_CREATE, load_settings
from upnote_mcp.create import MAX_URL_LEN, OpenError, note_url, open_url
from upnote_mcp.records import SourceError
from upnote_mcp.server import create_server
from upnote_mcp.service import NoteService, ServiceError

TRICKY = "한국어 & # % + ? = / 😀\n둘째 줄\n\n끝"


def _params(url: str) -> dict[str, str]:
    parts = urlsplit(url)
    assert (parts.scheme, parts.netloc, parts.path) == ("upnote", "x-callback-url", "/note/new")
    return {k: v[0] for k, v in parse_qs(parts.query, keep_blank_values=True).items()}


# -- URL ----------------------------------------------------------------------------------


def test_note_url_round_trips_every_character():
    url = note_url(TRICKY.split("\n")[0], TRICKY, markdown=True)
    assert _params(url) == {
        "title": "한국어 & # % + ? = / 😀",
        "text": TRICKY,
        "markdown": "true",
    }
    assert " " not in url and "\n" not in url and "+" not in url.split("?", 1)[1]


def test_note_url_never_has_a_notebook_and_sends_markdown_false():
    p = _params(note_url("T", "", markdown=False))
    assert p == {"title": "T", "text": "", "markdown": "false"}  # no "notebook" key


# -- opener -------------------------------------------------------------------------------


def test_open_url_uses_startfile_on_windows(monkeypatch):
    seen = []
    monkeypatch.setattr(os, "startfile", seen.append, raising=False)
    open_url("upnote://x", platform="win32")
    assert seen == ["upnote://x"]


def test_open_url_uses_open_in_the_background_on_macos(monkeypatch):
    seen = []
    monkeypatch.setattr(subprocess, "run", lambda args, **k: seen.append((args, k)))
    open_url("upnote://x", platform="darwin")
    assert seen[0][0] == ["open", "-g", "upnote://x"] and seen[0][1]["check"] is True


@pytest.mark.parametrize("exc", [OSError("no handler upnote://secret"), ValueError("too long")])
def test_open_url_failures_become_open_error_without_the_url(monkeypatch, exc):
    def boom(_url):
        raise exc

    monkeypatch.setattr(os, "startfile", boom, raising=False)
    with pytest.raises(OpenError) as info:
        open_url("upnote://secret", platform="win32")
    assert "secret" not in str(info.value)


def test_open_url_timeout_is_uncertain_other_failures_are_definite(monkeypatch):
    def slow(args, **_k):
        raise subprocess.TimeoutExpired(args, 10)

    monkeypatch.setattr(subprocess, "run", slow)
    with pytest.raises(OpenError) as info:
        open_url("upnote://secret", platform="darwin")
    assert info.value.uncertain and "secret" not in str(info.value)
    with pytest.raises(OpenError) as info:
        open_url("upnote://x", platform="linux")
    assert not info.value.uncertain


def test_open_url_macos_failure_and_other_platforms(monkeypatch):
    def fail(args, **_k):
        raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(OpenError):
        open_url("upnote://x", platform="darwin")
    with pytest.raises(OpenError, match="Windows and macOS"):
        open_url("upnote://x", platform="linux")


def test_the_test_suite_never_opens_the_real_app():
    with pytest.raises(AssertionError):
        os.startfile("upnote://x")  # type: ignore[attr-defined]  # noqa: S606, S607
    with pytest.raises(AssertionError):
        subprocess.run(["open", "-g", "upnote://x"])  # noqa: S603, S607


# -- service ------------------------------------------------------------------------------


class _App:
    """Fake UpNote: records URLs and, unless told otherwise, adds the note to the source."""

    def __init__(self, src: FakeSource, *, creates=True, hidden=False, copies=1):
        self.src, self.creates, self.hidden, self.copies = src, creates, hidden, copies
        self.urls: list[str] = []

    def __call__(self, url: str) -> None:
        self.urls.append(url)
        if self.creates:
            p = _params(url)
            for i in range(self.copies):
                rec = note(
                    f"new{len(self.urls)}" + ("" if self.copies == 1 else f"-{i}"),
                    p["title"],
                    text=p["title"] + "\n" + p["text"],
                    created=time.time() * 1000,
                )
                (self.src.hidden if self.hidden else self.src.visible).append(rec)


def _svc(src: FakeSource, app: _App, wait_s: float = 0.2) -> NoteService:
    return NoteService(src, opener=app, wait_s=wait_s, poll_s=0.01)


def _code(info: pytest.ExceptionInfo) -> str:
    return info.value.code


def test_creates_and_returns_the_new_note_id():
    src = FakeSource([note("old", "Other")])
    app = _App(src)
    out = _svc(src, app).create_note("  회의록 ", "- a\n- b")
    assert out.status == "created" and out.id == "new1"
    assert out.title == "회의록" and out.notebookIds == []
    assert _params(app.urls[0]) == {
        "title": "회의록",
        "text": "- a\n- b",
        "markdown": "true",
    }
    assert "a\n- b" not in out.model_dump_json()  # the body is not echoed back


def test_an_existing_note_with_the_same_title_is_not_taken_for_the_new_one():
    src = FakeSource([note("dup", "Same", created=time.time() * 1000 - 1000)])
    out = _svc(src, _App(src, creates=False)).create_note("Same")
    assert out.status == "unconfirmed" and out.id is None
    assert "before trying again" in out.message


def test_a_note_created_but_not_readable_stays_unconfirmed():
    src = FakeSource([])
    out = _svc(src, _App(src, hidden=True)).create_note("Hidden space")
    assert out.status == "unconfirmed" and out.id is None


class _BusySource(FakeSource):
    busy = 0

    def snapshot(self):
        if self.busy:
            self.busy -= 1
            raise SourceError("busy", "busy")
        return super().snapshot()


def test_found_after_busy_polls_while_the_app_writes():
    src = _BusySource([])
    app = _App(src)

    def opener(url):
        app(url)
        src.busy = 2

    svc = NoteService(src, opener=opener, wait_s=1.0, poll_s=0.01)
    assert svc.create_note("Later").status == "created"


@pytest.mark.parametrize(
    "kw",
    [
        {"title": ""},
        {"title": "   "},
        {"title": "two\nlines"},
        {"title": "tab\there"},
        {"title": "x" * 201},
        {"title": 5},
        {"title": "T", "text": None},
        {"title": "T", "markdown": "yes"},
        {"title": "one\u2028two"},  # line separator (Zl)
        {"title": "one\u2029two"},  # paragraph separator (Zp)
        {"title": "T", "text": "가" * (MAX_URL_LEN // 9)},
    ],
)
def test_invalid_input_never_opens_the_app(kw):
    src = FakeSource([])
    app = _App(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note(**kw)
    assert _code(info) == "invalid_argument" and app.urls == []


def test_long_ascii_text_within_the_url_limit_is_sent():
    src = FakeSource([])
    app = _App(src)
    out = _svc(src, app).create_note("Long", "a" * 30_000)
    assert out.status == "created" and len(app.urls[0]) <= MAX_URL_LEN


def test_source_error_before_opening_opens_nothing():
    src = FakeSource([])
    src.enter_error = SourceError("source_missing", "x")
    app = _App(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T")
    assert _code(info) == "source_missing" and app.urls == []


def test_open_failure_is_app_unavailable():
    def fail(_url):
        raise OpenError("The UpNote app could not be opened. Is it installed?")

    svc = NoteService(FakeSource([]), opener=fail, wait_s=0.05, poll_s=0.01)
    with pytest.raises(ServiceError) as info:
        svc.create_note("T")
    assert _code(info) == "app_unavailable"


# -- config / tool ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "on"), [("1", True), (" 1 ", True), ("0", False), ("true", False), ("", False)]
)
def test_create_is_enabled_only_by_exactly_1(raw, on):
    assert load_settings({ENV_ENABLE_CREATE: raw}).create_enabled is on
    assert load_settings({}).create_enabled is False


async def _tools(server) -> set[str]:
    async with Client(server) as c:
        return {t.name for t in (await c.list_tools()).tools}


@pytest.mark.anyio
async def test_tool_is_hidden_by_default_and_follows_the_setting(monkeypatch):
    assert "create_note" not in await _tools(create_server(FakeSource([])))
    monkeypatch.setenv(ENV_ENABLE_CREATE, "1")
    assert "create_note" in await _tools(create_server(FakeSource([])))


@pytest.mark.anyio
async def test_disabled_tool_cannot_be_called():
    async with Client(create_server(FakeSource([]), create=False)) as c:
        r = await c.call_tool("create_note", {"title": "T"})
    assert r.is_error


@pytest.mark.anyio
async def test_tool_creates_and_reports_errors_as_json():
    src = FakeSource([])
    app = _App(src)
    server = create_server(create=True, service=_svc(src, app))
    async with Client(server) as c:
        r = await c.call_tool("create_note", {"title": "From tool", "text": "# H"})
        assert r.structured_content["status"] == "created"
        assert r.structured_content["id"] == "new1"
        bad = await c.call_tool("create_note", {"title": "   "})
        assert bad.is_error
        text = bad.content[0].text
        assert json.loads(text[text.index("{") :])["code"] == "invalid_argument"
        wrong_type = await c.call_tool("create_note", {"title": "T", "markdown": "true"})
        assert wrong_type.is_error
    assert len(app.urls) == 1


def test_server_instructions_mention_create_only_when_enabled():
    off = create_server(FakeSource([]), create=False)
    on = create_server(FakeSource([]), create=True)
    assert "Read-only" in off.instructions and "create_note" not in off.instructions
    assert "create_note" in on.instructions and "explicitly asks" in on.instructions


@pytest.mark.parametrize("field", ["title", "text"])
def test_lone_surrogate_is_invalid_argument_and_opens_nothing(field):
    src = FakeSource([])
    app = _App(src)
    args = {"title": "T", "text": ""}
    args[field] = "a\ud800"
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note(**args)
    assert _code(info) == "invalid_argument" and app.urls == []


# -- review fixes (C-01-fix1) ---------------------------------------------------------------


def test_existing_same_title_note_beyond_the_first_page_is_not_the_new_note():
    # 101 notes match the title; the one created in the last minute is the 101st by update time.
    now = time.time() * 1000
    crowd = [note(f"c{i}", "Target", created=now - 3_600_000, updated=now - i) for i in range(100)]
    old = note("old", "Target", created=now - 30_000, updated=now - 10_000)
    src = FakeSource([*crowd, old])

    def bump_only(_url):  # the app creates nothing but touches the old note
        src.visible[-1] = note("old", "Target", created=now - 30_000, updated=now + 1_000)

    svc = NoteService(src, opener=bump_only, wait_s=0.1, poll_s=0.01)
    out = svc.create_note("Target")
    assert out.status == "unconfirmed" and out.id is None


def test_a_note_created_long_before_the_call_is_never_the_new_note():
    # not in the "before" set (outside the 60 s window) but also not created by this call
    src = FakeSource([])
    svc = NoteService(src, opener=lambda _u: None, wait_s=0.1, poll_s=0.01)
    src.visible.append(note("ancient", "T", created=time.time() * 1000 - 10_000))
    assert svc.create_note("T").status == "unconfirmed"


def test_two_new_notes_with_the_same_title_are_unconfirmed():
    src = FakeSource([])
    out = _svc(src, _App(src, copies=2)).create_note("Twin")
    assert out.status == "unconfirmed" and out.id is None
    assert "cannot be told apart" in out.message and "duplicate" in out.message


def test_timeout_while_opening_is_unconfirmed_not_an_error():
    def timed_out(_url):
        raise OpenError("UpNote did not answer in time.", uncertain=True)

    svc = NoteService(FakeSource([]), opener=timed_out, wait_s=0.05, poll_s=0.01)
    out = svc.create_note("T")
    assert out.status == "unconfirmed" and "not known whether" in out.message


def test_a_slow_open_that_did_create_the_note_is_still_confirmed():
    src = FakeSource([])
    app = _App(src)

    def late(url):
        app(url)
        raise OpenError("UpNote did not answer in time.", uncertain=True)

    assert NoteService(src, opener=late, wait_s=0.2, poll_s=0.01).create_note("T").status == (
        "created"
    )


def test_unexpected_error_while_polling_is_unconfirmed_not_internal(monkeypatch):
    src = FakeSource([])
    app = _App(src)
    calls = {"n": 0}
    real = FakeSnapshot.search_notes

    def flaky(self, *a, **k):
        calls["n"] += 1
        if calls["n"] > 1:  # the first call is the pre-open collection
            raise RuntimeError("boom upnote://secret")
        return real(self, *a, **k)

    monkeypatch.setattr(FakeSnapshot, "search_notes", flaky)
    out = _svc(src, app).create_note("T")
    assert out.status == "unconfirmed" and "secret" not in out.model_dump_json()


@pytest.mark.anyio
async def test_tool_schema_has_no_notebook_argument():
    async with Client(create_server(FakeSource([]), create=True)) as c:
        tool = next(t for t in (await c.list_tools()).tools if t.name == "create_note")
        assert set(tool.input_schema["properties"]) == {"title", "text", "markdown"}
        assert "notebook" not in (tool.description or "").lower().replace("no notebook", "")
