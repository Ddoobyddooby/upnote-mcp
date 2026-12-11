"""C-01 create_note: URL building, OS openers, service flow and the opt-in Tool (no real app)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from mcp.client.client import Client

from tests.fakes import FakeSnapshot, FakeSource, note
from upnote_mcp.config import ENV_ENABLE_CREATE, load_settings
from upnote_mcp.create import (
    MAX_URL_LEN,
    OpenError,
    _opens_fence,
    body_key,
    note_url,
    open_url,
    stored_body_key,
)
from upnote_mcp.records import NotebookRecord, SourceError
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


def test_note_url_without_a_notebook_has_no_notebook_key_and_sends_markdown_false():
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


def _convert(text: str, markdown: bool) -> str:
    """What the Windows POC showed UpNote keeps of the body (simplified, independent of
    ``body_key``): markdown loses its markers, plain text joins single line breaks."""
    if markdown:
        text = re.sub(r"(?m)^(#+ |[-*+] |\d+\. )", "", text).replace("**", "").replace("`", "")
        return re.sub(r"\n\n+", "\n", text)
    return "\n".join(p.replace("\n", " ") for p in text.split("\n\n"))


class _App:
    """Fake UpNote: records URLs and, unless told otherwise, adds the note to the source."""

    def __init__(self, src: FakeSource, *, creates=True, hidden=False, copies=1, notebooks=()):
        self.src, self.creates, self.hidden, self.copies = src, creates, hidden, copies
        self.notebooks = notebooks  # where the fake app files the new note
        self.urls: list[str] = []

    def __call__(self, url: str) -> None:
        self.urls.append(url)
        if self.creates:
            p = _params(url)
            for i in range(self.copies):
                rec = note(
                    f"new{len(self.urls)}" + ("" if self.copies == 1 else f"-{i}"),
                    p["title"],
                    text=p["title"] + "\n" + _convert(p["text"], p["markdown"] == "true"),
                    created=time.time() * 1000,
                    notebooks=self.notebooks,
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
    # 101 title-only notes inside the 60 s window and before the call (more than one page):
    # the 101st by update time is touched by the app, nothing new is created.
    now = time.time() * 1000
    crowd = [
        note(f"c{i}", "Target", text="Target", created=now - 30_000, updated=now - i - 20_000)
        for i in range(100)
    ]
    old = note("old", "Target", text="Target", created=now - 30_000, updated=now - 10_000)
    src = FakeSource([*crowd, old])
    assert len(src.visible) == 101

    def bump_only(_url):  # the app creates nothing but touches the old note
        src.visible[-1] = note("old", "Target", created=now - 30_000, updated=now + 1_000)

    svc = NoteService(src, opener=bump_only, wait_s=0.1, poll_s=0.01)
    out = svc.create_note("Target")
    assert out.status == "unconfirmed" and out.id is None


def test_a_note_created_long_before_the_call_is_never_the_new_note():
    # a same-title, same-body note that appears after the call but was created 10 s earlier
    # (e.g. synced from another device) is not this request's note
    src = FakeSource([])

    def synced_in(_url):
        src.visible.append(note("synced", "T", text="T", created=time.time() * 1000 - 10_000))

    svc = NoteService(src, opener=synced_in, wait_s=0.1, poll_s=0.01)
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
async def test_tool_schema_lists_the_notebook_arguments():
    async with Client(create_server(FakeSource([]), create=True)) as c:
        tool = next(t for t in (await c.list_tools()).tools if t.name == "create_note")
        props = set(tool.input_schema["properties"])
        assert props == {"title", "text", "markdown", "notebook_id", "notebook", "template_note_id"}
        assert tool.input_schema["required"] == ["title"]
        desc = tool.description or ""
        assert "ambiguous_notebook" in desc and "notebook_id" in desc and "misplaced" in desc


# -- request/result linking by body (C-01-fix2) --------------------------------------------

MD_REQUEST = "# 제목\n- 항목 a\n- 항목 b\n\n**굵게** `code`\n\n1. one\n2. two"
MD_STORED = "제목\n항목 a\n항목 b\n굵게 code\none\ntwo"
PLAIN_REQUEST = "첫 줄 한국어\n둘째 줄 & # % + ? = / 😀\n\n끝"
PLAIN_STORED = "첫 줄 한국어 둘째 줄 & # % + ? = / 😀\n끝"


def _drop(s: str) -> str:
    return " ".join(s.split())  # the measured stored text has no markers left


def test_body_key_matches_both_poc_results():
    # POC 1 had no title argument, so the whole stored text is the converted request
    assert body_key(MD_REQUEST, True) == _drop(MD_STORED)
    assert body_key(PLAIN_REQUEST, False) == stored_body_key("첫 줄 한국어\n" + PLAIN_STORED)


@pytest.mark.parametrize(
    ("request_text", "stored_body"),
    [  # measured on the real Windows app (markdown=true), stored text = title line + body
        (
            "[링크](https://example.com) 그리고 https://example.org",
            "링크 그리고 https://example.org",
        ),
        ("| a | b |\n|---|---|\n| 1 | 2 |", "a\tb\n1\t2"),
        ("|:-|-:|\n| a | b |", "a\tb"),  # alignment markers in the separator row
    ],
)
def test_body_key_matches_link_and_table_results(request_text, stored_body):
    assert body_key(request_text, True) == stored_body_key("Title\n" + stored_body)


def test_body_key_leaves_images_and_stray_equals_unmatched():
    # not converted by the key: such a body ends in "unconfirmed" (the safe side)
    assert body_key("![alt](pic.png)", True) != stored_body_key("T\nalt")
    assert body_key("===", True) == "==="  # no text line above: could be body text


def test_body_key_edge_cases():
    assert body_key("", True) == body_key("", False) == stored_body_key("Title") == ""
    assert body_key("- [ ] todo\n  > quote\n## h\n1) x", True) == "todo quote h x"
    assert body_key("a - b # c", True) == "a - b # c"  # only leading markers go
    assert body_key("x​y", True) == "xy"  # zero-width space is dropped, not a space
    assert body_key("different", True) != body_key("another", True)
    assert body_key("**굵게** `code`", True) == "굵게 code"
    assert body_key("| a | b |", True) == "a b"


def test_words_stay_apart_but_any_whitespace_run_is_one_space():
    assert body_key("A B", False) != body_key("AB", False)
    assert body_key("A B", False) != stored_body_key("T\nAB")
    one = body_key("a b", False)
    for variant in ("a  b", "a\nb", "a b", " a\t\tb ", "a\r\n\r\nb"):
        assert body_key(variant, False) == one


def test_spacing_difference_between_same_title_notes_is_not_taken_for_the_new_one(monkeypatch):
    # round-2 reproduction: first poll sees "AB", the next one the requested "A B"
    src = FakeSource([])
    app = _App(src)
    seen: list[str] = []
    polls = {"n": 0}
    real = FakeSnapshot.search_notes

    def staged(self, *a, **k):
        polls["n"] += 1
        if polls["n"] == 2:
            src.visible.append(note("ab", "Same", text="Same\nAB", created=time.time() * 1000))
        if polls["n"] == 3:
            app(seen[0])
        return real(self, *a, **k)

    monkeypatch.setattr(FakeSnapshot, "search_notes", staged)
    svc = NoteService(src, opener=seen.append, wait_s=1.0, poll_s=0.01)
    out = svc.create_note("Same", "A B", markdown=False)
    assert (out.status, out.id) == ("created", "new1")


def test_spacing_difference_alone_stays_unconfirmed():
    src = FakeSource([])

    def squashed(_url):
        src.visible.append(note("ab", "Same", text="Same\nAB", created=time.time() * 1000))

    svc = NoteService(src, opener=squashed, wait_s=0.1, poll_s=0.01)
    assert svc.create_note("Same", "A B", markdown=False).status == "unconfirmed"


def test_a_same_title_note_with_another_body_is_not_taken_for_the_new_one(monkeypatch):
    # round-1 reproduction: the first poll sees someone else's note, the second the request's
    src = FakeSource([])
    app = _App(src)
    polls = {"n": 0}
    real = FakeSnapshot.search_notes

    def staged(self, *a, **k):
        polls["n"] += 1
        if polls["n"] == 2:  # first poll after opening: only another body with the same title
            other = note("other", "Same", text="Same\nsomething else", created=time.time() * 1000)
            src.visible.append(other)
        if polls["n"] == 3:  # later poll: the requested note shows up as well
            app(app_url[0])
        return real(self, *a, **k)

    app_url: list[str] = []
    svc = NoteService(src, opener=app_url.append, wait_s=1.0, poll_s=0.01)
    monkeypatch.setattr(FakeSnapshot, "search_notes", staged)
    out = svc.create_note("Same", "mine")
    assert (out.status, out.id) == ("created", "new1")


def test_only_other_bodies_with_the_same_title_stay_unconfirmed():
    src = FakeSource([])

    def other_only(_url):
        src.visible.append(note("o", "Same", text="Same\nnot mine", created=time.time() * 1000))

    out = NoteService(src, opener=other_only, wait_s=0.1, poll_s=0.01).create_note("Same", "mine")
    assert out.status == "unconfirmed" and out.id is None


def test_two_notes_with_the_same_title_and_body_are_unconfirmed():
    src = FakeSource([])
    out = _svc(src, _App(src, copies=2)).create_note("Twin", "same body")
    assert out.status == "unconfirmed" and "cannot be told apart" in out.message


def test_the_requested_note_is_found_with_a_converted_markdown_body():
    src = FakeSource([])
    app = _App(src)
    out = _svc(src, app).create_note("Doc", MD_REQUEST)
    assert (out.status, out.id) == ("created", "new1")
    assert MD_STORED not in out.model_dump_json()  # the body is not echoed back


def test_plain_text_and_empty_bodies_are_found():
    src = FakeSource([])
    assert _svc(src, _App(src)).create_note("P", PLAIN_REQUEST, markdown=False).status == "created"
    assert _svc(src, _App(src)).create_note("E").status == "created"


def test_a_requested_note_hidden_by_policy_is_unconfirmed_even_if_another_body_shows():
    src = FakeSource([])
    app = _App(src, hidden=True)

    def hidden_plus_other(url):
        app(url)
        src.visible.append(note("o", "H", text="H\nother", created=time.time() * 1000))

    out = NoteService(src, opener=hidden_plus_other, wait_s=0.1, poll_s=0.01).create_note("H", "x")
    assert out.status == "unconfirmed" and out.id is None


# -- unsupported arguments (C-01-fix2) -----------------------------------------------------


@pytest.mark.parametrize("extra", ["notebook_name", "space", "titel", "Title"])
@pytest.mark.anyio
async def test_create_note_rejects_unknown_arguments_before_opening_the_app(extra):
    src = FakeSource([])
    app = _App(src)
    server = create_server(create=True, service=_svc(src, app))
    async with Client(server) as c:
        r = await c.call_tool("create_note", {"title": "T", extra: "Secret value"})
    assert r.is_error and app.urls == []
    text = r.content[0].text
    body = json.loads(text[text.index("{") :])
    assert body["code"] == "invalid_argument"
    assert "Secret" not in text and extra not in body["message"]


@pytest.mark.anyio
async def test_read_tools_keep_ignoring_unknown_arguments():
    async with Client(create_server(FakeSource([]), create=True)) as c:
        r = await c.call_tool("list_notebooks", {"extra": 1})
    assert not r.is_error


# -- Q-03: a line that is only <br> in a Markdown body --------------------------------------

# UpNote keeps such a line as an empty line; rules, empty list items and bold headings leave no
# text of their own (hand-written, independent of body_key). The rule is deliberately narrow.
TEMPLATE = "<br>\n### **[ 개 요 ]**\n<br>\n<br>\n- \n* * *\n- 저자:\n<BR/>  \n끝\n<br />"
TEMPLATE_STORED = "\n[ 개 요 ]\n\n\n\n저자:\n\n끝\n"


@pytest.mark.parametrize("br", ["<br>", "<br/>", "<br />", "<BR>", "<Br\t/>", "<br>   "])
def test_a_line_that_is_only_br_becomes_an_empty_line(br):
    assert body_key(f"a\n{br}\nb", True) == "a b" == stored_body_key("T\na\n\nb")
    assert body_key(f"{br}\n{br}\na\n{br}", True) == "a"  # first, last and consecutive


@pytest.mark.parametrize(
    "request_text",
    ["a<br>b", "a <br> b", "  <br>", "\t<br>", r"a\<br>b", r"\<br>", "<br>x", "<br><br>", "- <br>"],
)
def test_any_other_br_is_left_as_text(request_text):
    assert "br" in body_key(request_text, True)


def test_body_key_keeps_br_as_text_in_plain_mode():
    assert body_key("a\n<br>\nb", False) == "a <br> b"


def test_body_key_matches_the_template_with_br_rules_and_empty_items():
    assert (
        body_key(TEMPLATE, True) == stored_body_key("T\n" + TEMPLATE_STORED) == "[ 개 요 ] 저자: 끝"
    )


def test_a_template_with_br_is_created_not_unconfirmed():
    src = FakeSource([])

    def opener(url):
        title = _params(url)["title"]
        stored = f"{title}\n{TEMPLATE_STORED}"
        src.visible.append(note("tpl", title, text=stored, created=time.time() * 1000))

    out = NoteService(src, opener=opener, wait_s=0.5, poll_s=0.01).create_note(
        "독서 노트", TEMPLATE
    )
    assert out.status == "created" and out.id == "tpl"


# -- Q-03 re-review: anything that may be code is not touched ------------------------------


@pytest.mark.parametrize(
    "request_text",
    [
        "`alpha<br>beta`",
        "`alpha\n<br>\nbeta`",  # a multi-line code span
        "``alpha<br>beta``",
        "```\nalpha\n<br>\nbeta\n```",
        "~~~\nalpha\n<br>\nbeta\n~~~",
        "````\n```\n<br>\n```\n````",  # a closing fence shorter than the opening one
        "a\n<br>\nb `c`",  # one backtick anywhere switches the conversion off
        "a\n<br>\nb ~~~",
    ],
)
def test_with_a_code_mark_nothing_is_converted(request_text):
    assert "br>" in body_key(request_text, True)


@pytest.mark.parametrize(
    "request_text", ["`alpha\n<br>beta`", "`alpha<br>beta`", "```\nalpha\n<br>\nbeta\n```"]
)
def test_a_note_with_the_spaced_text_is_not_taken_for_a_code_request(request_text):
    src = FakeSource([])

    def opener(url):
        title = _params(url)["title"]
        src.visible.append(
            note("o", title, text=f"{title}\nalpha beta", created=time.time() * 1000)
        )

    out = NoteService(src, opener=opener, wait_s=0.1, poll_s=0.01).create_note("T", request_text)
    assert out.status == "unconfirmed" and out.id is None


# -- C-03: Markdown bodies the key could not match (rules, fences, backslash escapes) ----------

# BODY_1/STORED_1: the measured pair of the first failing request (synthetic POC note, macOS
# app, 2026-12-10; the stored text is the part the app wrote at creation).
# second one (escaped title, bold escaped sub-headings, a lone "-", several rules, curly quotes) in
# invented words; its stored form follows the measured one: no rule, no escape, no trace of "-".
BODY_1 = """## 제목 2단계

### 제목 3단계

#### 제목 4단계

문단 하나. **굵게**, *기울임*, ~~취소선~~, `인라인 코드`, 특수문자 * _ [ ] # > | 그리고 이모지 📕.

- 목록 1
- 목록 2
  - 중첩 목록
1. 번호 1
2. 번호 2

> 인용 블록

```python
print("hello")
```

---

| 열1 | 열2 |
|---|---|
| 가 | 나 |

[외부 링크](https://example.com)"""
STORED_1 = (
    "제목 2단계\n제목 3단계\n제목 4단계\n"
    "문단 하나. 굵게, 기울임, 취소선, 인라인 코드, 특수문자 * _ [ ] # > | 그리고 이모지 📕.\n"
    "목록 1\n목록 2\n중첩 목록\n번호 1\n번호 2\n인용 블록\n"
    'print("hello")\n열1\t열2\n가\t나\n외부 링크'
)
BODY_2 = (
    "## \\[ 도서 제목 \\]\n\n도서 이미지\n\n이 책을 고른 이유와 첫인상\n\n---\n\n"
    '### **\\[ 개 요 \\]**\n\n“핵심 주제”\n\n“핵심 메시지"\n\n-\n\n---\n\n'
    "### **\\[ 목 차 \\]**\n\n---\n\n### **\\[ 요 약 \\]**\n\n### **장 제목**\n\n"
    "『』, 저자, 책 이름, p.쪽\n\n---\n\n### \\[ 감 상 \\]\n\n---"
)
STORED_2 = (
    "[ 도서 제목 ]\n도서 이미지\n이 책을 고른 이유와 첫인상\n[ 개 요 ]\n“핵심 주제”\n"
    '“핵심 메시지"\n[ 목 차 ]\n[ 요 약 ]\n장 제목\n『』, 저자, 책 이름, p.쪽\n[ 감 상 ]\n'
)


@pytest.mark.parametrize(("request_text", "stored"), [(BODY_1, STORED_1), (BODY_2, STORED_2)])
def test_body_key_matches_the_c03_bodies(request_text, stored):
    assert body_key(request_text, True) == stored_body_key("제목\n" + stored)


@pytest.mark.parametrize(
    ("request_text", "stored_body"),
    [
        (r"## \[ 책 제목 \]", "[ 책 제목 ]"),
        (r"\* \_ \[ \] \# \> \| \\ \`", "* _ [ ] # > | \\ `"),
        ("a\n---\nb", "a\nb"),  # rule
        ("a\n***\n* * *\n___\n- - -\nb", "a\nb"),
        ("Title\n===\nSub\n---\nbody", "Title\nSub\nbody"),  # setext underlines
        ("```python\nprint(1)\n```", "print(1)"),
        ("~~~js\nlet a;\n~~~", "let a;"),
        ("````\n```\ninner\n```\n````", "```\ninner\n```"),  # longer fence closes only on >=
        ("```\nunterminated", "unterminated"),
        ("```\n---\n- x\n# not heading\n```", "---\n- x\n# not heading"),  # code stays as is
        ("~~~\nx\n```\ny", "x\n```\ny"),  # another fence character does not close: code
        ("```\nx\n``\ny\n```", "x\n``\ny"),  # a shorter run does not close: code
    ],
)
def test_body_key_matches_what_the_app_keeps(request_text, stored_body):
    assert body_key(request_text, True) == stored_body_key("T\n" + stored_body)


@pytest.mark.parametrize(
    ("request_text", "stored_body"),
    [
        ("```\nfoo\n```", "foo bar"),
        ("a\n---\nb", "a\nc"),
        ("```python\nx\n```", "python x"),  # the language word is not body text
        ("```\n- x\n```", "x"),  # a code line keeps its marker; a list item does not
        ("===", ""),  # no text line above: not an underline
        ("![alt](pic.png)", "alt"),
        (r"\a", "a"),  # a backslash before a letter is kept
    ],
)
def test_body_key_still_refuses_what_it_cannot_prove(request_text, stored_body):
    assert body_key(request_text, True) != stored_body_key("T\n" + stored_body)


def test_plain_mode_is_not_touched_by_the_markdown_rules():
    assert body_key("a\n---\nb", False) == "a --- b"
    assert body_key(r"\[x\]", False) == r"\[x\]"
    assert body_key("```py\nx\n```", False) == "py x"


def _app_storing(src, stored_for):
    def opener(url):
        p = _params(url)
        src.visible.append(
            note(
                f"n{len(src.visible)}",
                p["title"],
                text=f"{p['title']}\n{stored_for}",
                created=time.time() * 1000,
            )
        )

    return opener


@pytest.mark.parametrize(("request_text", "stored"), [(BODY_1, STORED_1), (BODY_2, STORED_2)])
def test_c03_bodies_are_reported_created(request_text, stored):
    src = FakeSource([])
    out = NoteService(src, opener=_app_storing(src, stored), wait_s=0.5, poll_s=0.01).create_note(
        "제목", request_text
    )
    assert out.status == "created" and out.id


def test_a_different_note_with_the_same_title_is_still_not_taken_for_ours():
    # same title, same words except one: ours is not found, never a wrong "created"
    src = FakeSource([])
    other = STORED_1.replace("하나", "둘")
    out = NoteService(src, opener=_app_storing(src, other), wait_s=0.3, poll_s=0.01).create_note(
        "제목", BODY_1
    )
    assert out.status == "unconfirmed" and out.id is None


def test_two_requests_with_the_same_title_do_not_confirm_each_other():
    src = FakeSource([])
    svc = NoteService(src, opener=_app_storing(src, STORED_2), wait_s=0.3, poll_s=0.01)
    assert svc.create_note("제목", BODY_2).status == "created"
    # the app now stores the OTHER body; the first note (before the call) must not count
    svc = NoteService(src, opener=_app_storing(src, STORED_1), wait_s=0.3, poll_s=0.01)
    assert svc.create_note("제목", BODY_2).status == "unconfirmed"


# -- C-03 review (claude-main for codex-main): same-title notes with another body ----------------
# Each pair: a request, and the body of ANOTHER note that the fake app adds under the same title.
# The old key turned both into the same words, so the other note was reported as "created".
_OTHER_BODY_CASES = [
    ("```\nA\x0c```\n\\# x\n```", "A\n# x"),  # odd separators are no line end: no closing fence
    ("```\nA\x85```\n\\# x\n```", "A\n# x"),
    ("```\nA\u2028```\n\\# x\n```", "A\n# x"),
    ("a\x0b---", "a"),  # no setext underline: the line goes on
    (">     \\# literal", ">     # literal"),  # indented code after a quote mark
    ("-     \\# literal", "-     # literal"),  # after a list mark
    ("1.     \\# literal", "1.     # literal"),
    (" \t\\# literal", " \t# literal"),  # spaces then a tab: still column four
    ("  \t\\# literal", "  \t# literal"),
    ("   \t\\# literal", "   \t# literal"),
    ("> a\n>\n>     \\* item", "> a\n>\n>     * item"),
    ("    \\# literal", "    # literal"),  # indented code block: the backslash is code
    ("text\n\n\t\\# literal", "text\n\n\t# literal"),  # tab-indented code block
    ("- item\n\n    \\# literal", "- item\n\n    # literal"),  # indent inside a list
    pytest.param("\\# literal", "literal", id="escaped-heading-mark"),
    pytest.param("`\\# literal`", "# literal", id="backslash-inside-code-span"),
    pytest.param("```kept```\n\nrest", "rest", id="one-line-triple-backtick-is-inline-code"),
    pytest.param("# Heading\n===\nrest", "Heading\nrest", id="equals-line-under-atx-heading"),
    pytest.param("```txt\n[a](http://x.invalid)\n```", "a", id="link-syntax-inside-a-fence"),
    pytest.param(
        "`alpha\n\\# literal\nomega`", "alpha # literal omega", id="span-over-lines-escape"
    ),
    pytest.param("`alpha\n---\nomega`", "alpha omega", id="span-over-lines-rule"),
    pytest.param("[alpha\n---\nomega](http://x.invalid)", "alpha omega", id="link-over-lines-rule"),
]


@pytest.mark.parametrize(("request_text", "other_body"), _OTHER_BODY_CASES)
def test_another_note_with_the_same_title_is_never_created(request_text, other_body):
    src = FakeSource([])
    svc = NoteService(src, opener=_app_storing(src, other_body), wait_s=0.3, poll_s=0.01)
    out = svc.create_note("제목", request_text)
    assert out.status == "unconfirmed" and out.id is None


@pytest.mark.parametrize(
    ("request_text", "stored_body"),
    [
        ("\\# literal", "# literal"),  # an escaped mark is text
        ("`\\# literal`", "\\# literal"),  # a code span is kept as written
        ("```kept```\n\nrest", "kept\n\nrest"),
        ("# Heading\n===\nrest", "Heading\n===\nrest"),  # not an underline: the text stays
        ("```txt\n[a](http://x.invalid)\n```", "[a](http://x.invalid)"),
        ("Title\n===\n[l](u) `c` \\* x", "Title\nl c * x"),  # real setext and inline rules
        ("- item\n===\nrest", "item\n===\nrest"),  # in a list the line is not trusted
        ("`open\nstill code\\#`", "open\nstill code\\#"),  # a span the line cannot close
    ],
)
def test_body_key_keeps_what_it_cannot_prove_to_be_markup(request_text, stored_body):
    assert body_key(request_text, True) == stored_body_key("T\n" + stored_body)


def test_body_key_keeps_a_body_with_an_indented_line_outside_fences():
    assert body_key("    \\# literal", True) == stored_body_key("T\n    \\# literal")
    assert body_key("a\n\n\t\\* x", True) == stored_body_key("T\na\n\n\t\\* x")
    # indented lines inside a fence, and two-space nesting, do not trigger it
    assert body_key("```\n    code\n```\n\\# t", True) == stored_body_key("T\n    code\n# t")
    assert body_key("> a\n>\n>     \\* x", True) == stored_body_key("T\n> a\n>\n>     \\* x")
    assert body_key("- a\n  - b", True) == stored_body_key("T\na\nb")


def test_body_key_fence_opening_follows_commonmark():
    assert _opens_fence("```python") == "```" and _opens_fence("~~~ a`b") == "~~~"
    assert _opens_fence("```kept```") == "" and _opens_fence("``` a`b") == ""
    assert _opens_fence("    ```") == ""  # four spaces: indented code, not a fence


@pytest.mark.parametrize(
    "request_text",
    [
        "`alpha\n\\# literal\nomega`",
        "`alpha\n---\nomega`",
        "[alpha\n---\nomega](http://x.invalid)",
        "``a\n`b\n===\nc``",
    ],
)
def test_body_key_keeps_a_body_whose_inline_construct_crosses_lines(request_text):
    key = body_key(request_text, True)
    assert any(mark in key for mark in ("\\#", "---", "==="))  # the lines survive as written
    assert body_key(request_text, True) != stored_body_key("T\nalpha omega")


def test_closed_inline_constructs_and_lone_brackets_are_still_normalized():
    assert body_key("a [ ] b `c` [t](u)\n---\nd", True) == stored_body_key("T\na [ ] b c t\nd")


# -- H-01: create_note(template_note_id=...) ------------------------------------------------

TPL_HTML = (
    '<h2>[ 독서노트 ]</h2><div style="text-align: center;" class="shine-x other">요약</div>'
    '<div><script>alert(1)</script><img src="https://e.com/i.png">'
    '<a href="javascript:alert(1)" onclick="x">링크</a></div>'
    "<ul><li>저자:</li><li></li></ul>"
)
TPL_TEXT = "[ 독서노트 ]\n요약\n링크\n저자:\n"
TPL_CLEAN = (
    '<div style="text-align: center;" class="shine-x">요약</div>'
    "<div>링크</div><ul><li>저자:</li><li></li></ul>"
)


def _tpl_src(**more) -> FakeSource:
    src = FakeSource([note("tpl", "[ 독서노트 ]", text=TPL_TEXT), *more.get("notes", [])])
    src.html["tpl"] = more.get("html", TPL_HTML)
    return src


def _wrapped(title: str, sent: str) -> str | None:
    """What the app stores (POC): its own title ``<h2>``, then the body inside one ``<div>``."""
    return f"<h2>{title}</h2><div>{sent}</div>"


def _tpl_app(
    src: FakeSource,
    stored: str = "\n요약\n\n링크\n\n\n저자:\n\n",
    notebooks=(),
    html=_wrapped,
):
    """Fake app for a template request: stores the plain text with other blank lines (POC)
    and ``html(title, sent body)`` as the note's HTML (``None``: no HTML)."""
    urls: list[str] = []

    def opener(url):
        urls.append(url)
        p = _params(url)
        nid = f"n{len(urls)}"
        src.visible.append(
            note(
                nid,
                p["title"],
                text=f"{p['title']}\n{stored}",
                created=time.time() * 1000,
                notebooks=notebooks,
            )
        )
        src.html[nid] = html(p["title"], p["text"])

    opener.urls = urls  # type: ignore[attr-defined]
    return opener


def test_template_sends_the_cleaned_html_as_plain_and_is_created():
    src = _tpl_src()
    app = _tpl_app(src)
    out = NoteService(src, opener=app, wait_s=0.5, poll_s=0.01).create_note(
        "새 독서노트", template_note_id="tpl", markdown=True
    )
    assert out.status == "created" and out.id == "n1"
    p = _params(app.urls[0])
    assert p == {"title": "새 독서노트", "text": TPL_CLEAN, "markdown": "false"}
    dumped = out.model_dump_json()
    assert "<div" not in dumped and "요약" not in dumped  # no HTML or body goes back


def test_template_with_text_is_refused_before_reading_or_opening():
    src = _tpl_src()
    app = _tpl_app(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", "body", template_note_id="tpl")  # type: ignore[arg-type]
    assert _code(info) == "invalid_argument" and app.urls == []
    assert ("html", "tpl") not in src.calls


@pytest.mark.parametrize("bad", ["", "a\x00b", "x" * 200, 5])
def test_template_id_shape_is_invalid_argument(bad):
    src = _tpl_src()
    app = _tpl_app(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", template_note_id=bad)  # type: ignore[arg-type]
    assert _code(info) == "invalid_argument" and app.urls == []


def test_hidden_or_missing_template_is_not_found_without_opening():
    src = _tpl_src()
    src.hidden.append(note("locked", "L"))
    src.html["locked"] = "<div>secret</div>"
    for tid in ("locked", "missing"):
        app = _tpl_app(src)
        with pytest.raises(ServiceError) as info:
            _svc(src, app).create_note("T", template_note_id=tid)
        assert _code(info) == "not_found" and app.urls == []
        assert "secret" not in info.value.message


@pytest.mark.parametrize("html", [None, "", "  \n "])
def test_template_without_html_is_invalid_argument(html):
    src = _tpl_src(html=html)
    app = _tpl_app(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", template_note_id="tpl")
    assert _code(info) == "invalid_argument" and app.urls == []
    assert info.value.message == "template has no formatted body."


@pytest.mark.parametrize(
    "html", ["<h2>제목만</h2>", "  <h2>안 닫힌 제목<div>본문</div><ul><li>a</li></ul>"]
)
def test_template_empty_after_cleaning_is_invalid_argument_without_opening(html):
    src = _tpl_src(html=html)
    app = _tpl_app(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", template_note_id="tpl")
    assert _code(info) == "invalid_argument" and app.urls == []
    assert info.value.message == "template has no formatted body."


def test_template_that_cannot_be_cleaned_is_a_fixed_error_without_opening():
    src = _tpl_src(html="<div>" * 2000 + "secret")
    app = _tpl_app(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", template_note_id="tpl")
    assert _code(info) == "conversion_failed" and app.urls == []
    assert "secret" not in info.value.message


def test_template_too_long_for_the_url_is_refused():
    src = _tpl_src(html="<div>" + "가" * (MAX_URL_LEN // 9) + "</div>")
    app = _tpl_app(src)
    with pytest.raises(ServiceError) as info:
        _svc(src, app).create_note("T", template_note_id="tpl")
    assert _code(info) == "invalid_argument" and app.urls == []


def test_template_body_with_other_words_stays_unconfirmed():
    src = _tpl_src()
    app = _tpl_app(src, stored="\n요약\n다른 글\n")
    out = NoteService(src, opener=app, wait_s=0.1, poll_s=0.01).create_note(
        "새 노트", template_note_id="tpl"
    )
    assert out.status == "unconfirmed" and out.id is None


def test_template_into_a_notebook_and_misplaced():
    src = _tpl_src()
    src.notebooks = [NotebookRecord("nb1", "Notebook", None, 0, ("Notebook",))]
    app = _tpl_app(src, notebooks=("nb1",))
    out = NoteService(src, opener=app, wait_s=0.5, poll_s=0.01).create_note(
        "A", template_note_id="tpl", notebook_id="nb1"
    )
    assert out.status == "created" and _params(app.urls[0])["notebook"] == "Notebook"
    app2 = _tpl_app(src, notebooks=("other",))
    out2 = NoteService(src, opener=app2, wait_s=0.1, poll_s=0.01).create_note(
        "B", template_note_id="tpl", notebook_id="nb1"
    )
    assert out2.status == "misplaced"


def test_template_link_to_a_visible_note_is_kept_hidden_one_is_text():
    html = (
        '<div><a href="upnote://x-callback-url/openNote?noteId=tpl" data-note-id="tpl">보임</a>'
        '<a href="upnote://x-callback-url/openNote?noteId=locked" data-note-id="locked">숨김</a>'
        "</div>"
    )
    src = _tpl_src(html=html)
    src.hidden.append(note("locked", "L"))
    app = _tpl_app(src)
    NoteService(src, opener=app, wait_s=0.05, poll_s=0.01).create_note("T", template_note_id="tpl")
    sent = _params(app.urls[0])["text"]
    assert 'data-note-id="tpl"' in sent and "locked" not in sent and "숨김" in sent


@pytest.mark.anyio
async def test_tool_passes_template_note_id():
    src = _tpl_src()
    app = _tpl_app(src)
    server = create_server(
        create=True, service=NoteService(src, opener=app, wait_s=0.5, poll_s=0.01)
    )
    async with Client(server) as c:
        r = await c.call_tool("create_note", {"title": "T", "template_note_id": "tpl"})
    assert not r.is_error and len(app.urls) == 1
    assert _params(app.urls[0])["markdown"] == "false"


# -- H-01 review finding 1: created needs the formatting, not only the words -------------------

FMT_HTML = (
    '<h2>양식</h2><div style="text-align: right;">머리</div>'
    '<div class="shine-collapsible-section"><div class="shine-section-content-inner">'
    "<div>접힌 글</div></div></div>"
    "<table><tbody><tr><td>칸</td></tr></tbody></table>"
)
FMT_TEXT = "양식\n머리\n접힌 글\n칸\n"


def _fmt_src() -> FakeSource:
    src = FakeSource([note("fmt", "양식", text=FMT_TEXT)])
    src.html["fmt"] = FMT_HTML
    return src


def _fmt_create(src: FakeSource, app, wait_s: float = 0.3):
    return NoteService(src, opener=app, wait_s=wait_s, poll_s=0.01).create_note(
        "새 양식", template_note_id="fmt"
    )


def test_app_variants_of_the_template_are_still_created():
    def variant(title, sent):  # macOS POC: lone div in a section stripped, colgroup added
        body = sent.replace("<div>접힌 글</div>", "접힌 글").replace(
            "<table>", '<table><colgroup><col style="width: 200px;"></colgroup>'
        )
        return f"<h2>{title}</h2><div>{body}</div>"

    src = _fmt_src()
    out = _fmt_create(src, _tpl_app(src, stored="\n머리\n\n접힌 글\n칸\n", html=variant))
    assert out.status == "created" and out.id == "n1"


def test_same_words_without_the_formatting_stay_unconfirmed():
    src = _fmt_src()
    plain = lambda title, _sent: f"<h2>{title}</h2><div>머리</div><div>접힌 글</div><div>칸</div>"  # noqa: E731
    out = _fmt_create(src, _tpl_app(src, stored="\n머리\n접힌 글\n칸\n", html=plain), 0.1)
    assert out.status == "unconfirmed" and out.id is None


def test_a_copy_without_stored_html_stays_unconfirmed():
    src = _fmt_src()
    out = _fmt_create(src, _tpl_app(src, stored="\n머리\n접힌 글\n칸\n", html=lambda *_: None), 0.1)
    assert out.status == "unconfirmed" and out.id is None


def test_an_unformatted_same_title_same_words_note_made_meanwhile_is_not_taken():
    src = _fmt_src()

    def other(url):  # our note never comes; someone else writes the same title and words
        p = _params(url)
        src.visible.append(
            note(
                "other",
                p["title"],
                text=f"{p['title']}\n머리\n접힌 글\n칸",
                created=time.time() * 1000,
            )
        )
        src.html["other"] = f"<h2>{p['title']}</h2><div>머리 접힌 글 칸</div>"

    out = _fmt_create(src, other, 0.1)
    assert out.status == "unconfirmed" and out.id is None


def test_format_signature_ignores_what_the_app_adds_and_counts_the_rest():
    from upnote_mcp.template import format_signature

    a = format_signature('<div class="shine-x" style="text-align: center;"><b>x</b><br></div>')
    b = format_signature(
        '<div><div class="shine-x" style="text-align: center;"><b>x</b></div></div>'
        '<colgroup><col style="width: 9px;"></colgroup>'
    )
    assert a == b
    assert a != format_signature("<div><b>x</b></div>")
    assert a != format_signature('<div class="shine-x" style="text-align: right;"><b>x</b></div>')


# -- H-01 re-review 1: the signature follows document order and where attributes sit ---------

ORD_HTML = (
    '<h2>순서</h2><div style="text-align: left;">가</div><div style="text-align: right;">나</div>'
    '<div class="shine-text-red">다</div><div><b>라</b></div><ul><li>마</li></ul>'
)
ORD_TEXT = "순서\n가\n나\n다\n라\n마\n"
ORD_SENT = (
    '<div style="text-align: left;">가</div><div style="text-align: right;">나</div>'
    '<div class="shine-text-red">다</div><div><b>라</b></div><ul><li>마</li></ul>'
)


def _ord_create(stored_html: str, wait_s: float = 0.1):
    src = FakeSource([note("ord", "순서", text=ORD_TEXT)])
    src.html["ord"] = ORD_HTML
    app = _tpl_app(
        src, stored="\n가\n나\n다\n라\n마\n", html=lambda t, _s: f"<h2>{t}</h2>{stored_html}"
    )
    out = NoteService(src, opener=app, wait_s=wait_s, poll_s=0.01).create_note(
        "새 순서", template_note_id="ord"
    )
    return out, _params(app.urls[0])["text"]


def test_order_template_copied_faithfully_is_created():
    out, sent = _ord_create(f"<div>{ORD_SENT}</div>", 0.5)
    assert sent == ORD_SENT and out.status == "created"


@pytest.mark.parametrize(
    "stored",
    [
        # alignments swapped between the two paragraphs
        ORD_SENT.replace("left", "TMP").replace("right", "left").replace("TMP", "right"),
        # the class moved to another element
        ORD_SENT.replace(
            '<div class="shine-text-red">다</div><div><b>라</b></div>',
            '<div>다</div><div class="shine-text-red"><b>라</b></div>',
        ),
        # elements in another order (bold paragraph before the list moved after it)
        ORD_SENT.replace(
            "<div><b>라</b></div><ul><li>마</li></ul>", "<ul><li>마</li></ul><div><b>라</b></div>"
        ),
    ],
)
def test_swapped_or_moved_formatting_stays_unconfirmed(stored):
    out, _ = _ord_create(f"<div>{stored}</div>")
    assert out.status == "unconfirmed" and out.id is None
