"""DC-05: the permission_denied hint and ``upnote-mcp --diagnose``."""

from __future__ import annotations

import errno
import json
import os
import subprocess
import sys

import pytest
from mcp.client.client import Client

from tests.fakes import FakeSource, note
from upnote_mcp import db, server
from upnote_mcp.server import create_server
from upnote_mcp.service import _SOURCE_MESSAGES, NoteService, ServiceError

USER = "alice-private"
PATH = f"/Users/{USER}/Library/Group Containers/x/UpNote.sqlite3"


def _eperm() -> db.SourceError:
    return db._from_os_error(PermissionError(errno.EPERM, "Operation not permitted", PATH))


def _src() -> FakeSource:
    src = FakeSource([note("n1", "Public", text="Public\nhello")])
    src.enter_error = _eperm()
    return src


def _clean(text: str) -> None:
    for bad in (USER, "/Users", "Library", "Operation not permitted", "errno", "EPERM", PATH):
        assert bad not in text
    assert "/" not in text and "\\" not in text


def test_message_has_the_hint_and_the_diagnose_command_without_any_path():
    msg = _SOURCE_MESSAGES["permission_denied"]
    assert "Full Disk Access" in msg and "TCC" in msg and "upnote-mcp --diagnose" in msg
    _clean(msg)
    assert msg.startswith("Permission to read the UpNote data source was denied.")


@pytest.mark.parametrize("call", ["list_notes", "list_notebooks", "list_tags", "get_source_status"])
def test_every_service_call_carries_the_hint_for_an_eperm(call):
    with pytest.raises(ServiceError) as err:
        getattr(NoteService(_src()), call)()
    assert err.value.code == "permission_denied"
    assert "upnote-mcp --diagnose" in err.value.message
    _clean(err.value.message)


def test_search_and_get_carry_the_hint_too():
    svc = NoteService(_src())
    for call in (lambda: svc.search_notes("x"), lambda: svc.get_note("n1")):
        with pytest.raises(ServiceError) as err:
            call()
        assert "upnote-mcp --diagnose" in err.value.message
        _clean(err.value.message)


ARGS = {
    "search_notes": {"query": "x"},
    "get_note": {"note_id": "n1"},
    "open_note": {"note_id": "n1"},
    "open_notebook": {"notebook_id": "nb1"},
    "create_note": {"title": "Synthetic title", "text": "synthetic body"},
}


@pytest.mark.anyio
async def test_every_listed_mcp_tool_reports_the_hint_without_leaks_and_never_calls_the_app():
    app_calls: list[str] = []
    service = NoteService(_src(), opener=app_calls.append, launcher=app_calls.append)
    async with Client(create_server(service=service, create=True, open_note=True)) as c:
        names = sorted(t.name for t in (await c.list_tools()).tools)
        assert {"create_note", "open_note", "open_notebook", "get_source_status"} <= set(names)
        assert len(names) == 9, names  # the 8 default tools plus the opted-in create_note
        for name in names:
            result = await c.call_tool(name, ARGS.get(name, {}))
            assert result.is_error, name
            text = result.content[0].text
            payload = json.loads(text[text.index("{") :])
            assert set(payload) == {"code", "message"}, name
            assert payload["code"] == "permission_denied", name
            assert "upnote-mcp --diagnose" in payload["message"], name
            _clean(payload["message"])
            for bad in (USER, "Library", "Operation not permitted", PATH):
                assert bad not in text, name
    assert app_calls == []  # the UpNote app was never asked to open or create anything


def test_error_code_and_schema_are_unchanged():
    assert set(_SOURCE_MESSAGES) == {
        "source_missing", "permission_denied", "schema_unsupported", "source_corrupt", "busy",
    }  # fmt: skip
    for code, msg in _SOURCE_MESSAGES.items():
        if code != "permission_denied":
            assert "--diagnose" not in msg


# ------------------------------------------------------------------ --diagnose


PLAIN = {"framework": "", "link_count": lambda p: 1}  # a uv-managed style independent copy
UVPY = "/Users/dev-user/.local/share/uv/python/cpython-3.12.4"
VENV = "/Users/dev-user/.local/share/upnote-mcp-env"
OWN = VENV + "/bin/python"


def test_diagnose_text_has_the_real_interpreter_path_and_the_steps_on_macos():
    exe = os.path.realpath(sys.executable)
    text = server.diagnose_text("darwin", exe, VENV, "/base")  # explicit: same on every OS
    # not a dedicated copy here (the test's own interpreter): no permission steps
    assert exe in text and "Command+Shift+G" not in text


def test_diagnose_text_default_follows_the_running_platform(monkeypatch):
    for platform in ("darwin", "linux", "win32"):
        monkeypatch.setattr(sys, "platform", platform)
        text = server.diagnose_text()
        assert os.path.realpath(sys.executable) in text
        assert ("macOS only" in text) == (platform != "darwin")


def test_diagnose_prints_and_returns_without_a_server_or_database(monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError("must not be called")

    monkeypatch.setattr(server, "create_server", boom)
    monkeypatch.setattr(server, "load_settings", boom)
    monkeypatch.setattr(db, "read_snapshot", boom)
    monkeypatch.setattr(sys, "argv", ["upnote-mcp", "--diagnose"])
    server.main()
    out = capsys.readouterr()
    assert os.path.realpath(sys.executable) in out.out and out.err == ""


def test_other_arguments_still_start_the_server(monkeypatch):
    started = []

    class Fake:
        def run(self, transport):
            started.append(transport)

    monkeypatch.setattr(server, "create_server", lambda: Fake())
    for argv in (["upnote-mcp"], ["upnote-mcp", "--other"], ["upnote-mcp", "diagnose"]):
        monkeypatch.setattr(sys, "argv", argv)
        server.main()
    assert started == ["stdio"] * 3


def test_diagnose_as_a_real_process_exits_zero_and_touches_no_database(tmp_path):
    missing = tmp_path / "no-such.sqlite3"
    env = {**os.environ, "UPNOTE_MCP_DB_PATH": str(missing), "HOME": str(tmp_path)}
    run = subprocess.run(  # noqa: S603
        [sys.executable, "-c", "from upnote_mcp.server import main; main()", "--diagnose"],
        capture_output=True, text=True, env=env, timeout=60, check=False,
    )  # fmt: skip
    assert run.returncode == 0 and run.stderr == ""
    assert os.path.realpath(sys.executable) in run.stdout
    assert not missing.exists() and list(tmp_path.iterdir()) == []


# ------------------------------------------------------------------ platform branch, shared python

SHARED = [
    "/Users/dev-user/.cache/uv/archive-v0/AbC123/bin/python",
    "/Users/dev-user/Library/Caches/uv/archive-v0/x/bin/python3.12",
    "/Users/dev-user/.local/share/uv/python/cpython-3.12.4-macos-aarch64-none/bin/python3.12",
    "C:\\Users\\dev-user\\AppData\\Local\\uv\\archive-v0\\abc\\Scripts\\python.exe",
    "C:\\Users\\dev-user\\AppData\\Roaming\\uv\\python\\cpython-3.12.4\\python.exe",
    "/opt/UV/Python/cpython-3.12/bin/python",
]
DEDICATED = [
    "/Users/dev-user/.local/share/upnote-mcp-env/bin/python",
    "/Users/dev-user/envs/upnote/bin/python3.12",
    "C:\\Users\\dev-user\\envs\\upnote-mcp\\Scripts\\python.exe",
    "/opt/homebrew/bin/python3.12",
    "/Users/dev-user/uvx-tools/python/bin/python",  # 'uvx-tools' is not 'uv'
    "/Users/dev-user/uv-notes/python/x",
    "/archive-v01/bin/python",
    "",
]


@pytest.mark.parametrize("path", SHARED)
def test_shared_uv_pythons_are_detected(path):
    assert server.is_shared_uv_python(path) is True


@pytest.mark.parametrize("path", DEDICATED)
def test_dedicated_or_other_pythons_are_not_flagged(path):
    assert server.is_shared_uv_python(path) is False


STEPS = ("Command+Shift+G", "Privacy & Security", "give its Python Full Disk Access")


def test_a_dedicated_copy_gets_the_conditional_permission_steps():
    text = server.diagnose_text("darwin", OWN, VENV, "/base", **PLAIN)
    assert OWN in text and all(part in text for part in STEPS)
    assert "Only if this is the dedicated environment you made" in text
    assert text.index("Only if this is the dedicated") < text.index("Command+Shift+G")
    assert "Do NOT" not in text


@pytest.mark.parametrize(
    ("exe", "prefix", "base"),
    [
        (SHARED[2], "/Users/dev-user/.cache/uv/archive-v0/AbC123", "/base"),  # uvx cache venv
        (SHARED[2], UVPY, UVPY),  # the uv-managed python itself
        ("/opt/homebrew/bin/python3.12", "/opt/homebrew", "/opt/homebrew"),
        ("/usr/bin/python3", "/usr", "/usr"),
        ("/custom/uvroot/python/cpython-3.12/bin/python", VENV, "/base"),  # link outside the venv
        (OWN, VENV, VENV),  # not a venv at all
    ],
)  # fmt: skip
def test_shared_linked_or_non_venv_pythons_get_no_permission_steps(exe, prefix, base):
    text = server.diagnose_text("darwin", exe, prefix, base)
    assert exe in text and "Do NOT give this Python Full Disk Access" in text
    for absent in STEPS + ("Click +", "paste the path above", "Turn the switch on"):
        assert absent not in text
    assert "Create a dedicated environment" in text and "--diagnose` again" in text


def test_the_uv_wording_is_chosen_but_never_decides_the_steps():
    shared = server.diagnose_text(
        "darwin", SHARED[0], "/Users/dev-user/.cache/uv/archive-v0/x", "/b"
    )
    other = server.diagnose_text("darwin", "/usr/bin/python3", "/usr", "/usr")
    assert "uv cache or a uv-managed Python" in shared and "uv cache" not in other
    assert "Command+Shift+G" not in shared + other


@pytest.mark.parametrize(
    ("exe", "prefix", "base", "expected"),
    [
        (OWN, VENV, "/base", True),
        (VENV + "/bin/python3.12", VENV, "/base", True),
        (OWN, VENV, VENV, False),  # prefix == base_prefix: not in a venv
        (SHARED[2], VENV, "/base", False),  # the executable resolved to a shared python
        (SHARED[2], "/Users/dev-user/.cache/uv/archive-v0/AbC123", "/b", False),  # resolved link
        ("/custom/uvroot/python/cpython-3.12/bin/python", VENV, "/base", False),
        (VENV, VENV, "/base", False),  # the env directory itself is not an interpreter
        (VENV + "-other/bin/python", VENV, "/base", False),  # same prefix text, other directory
        ("C:\\Users\\dev-user\\envs\\upnote-mcp\\Scripts\\python.exe",
         "C:\\Users\\dev-user\\envs\\upnote-mcp", "C:\\Python312", True),
        ("c:\\users\\dev-user\\envs\\upnote-mcp\\scripts\\python.exe",
         "C:\\Users\\dev-user\\envs\\upnote-mcp", "C:\\Python312", True),
        ("C:\\Users\\dev-user\\AppData\\Roaming\\uv\\python\\cpython-3.12\\python.exe",
         "C:\\Users\\dev-user\\envs\\upnote-mcp", "C:\\Python312", False),
        ("C:\\Python312\\python.exe", "C:\\Python312", "C:\\Python312", False),
        ("", "", "/b", False),
    ],
)  # fmt: skip
def test_is_dedicated_copy(exe, prefix, base, expected):
    got = server.is_dedicated_copy(exe, prefix, base, realpath=lambda p: p, **PLAIN)
    assert got is expected


def test_a_symlink_to_a_python_outside_the_environment_is_not_a_copy(tmp_path):
    outside = tmp_path / "uvroot" / "python" / "bin"
    outside.mkdir(parents=True)
    (outside / "python").write_bytes(b"")
    venv = tmp_path / "env"
    (venv / "bin").mkdir(parents=True)
    try:
        (venv / "bin" / "python").symlink_to(outside / "python")
    except OSError:  # Windows without Developer Mode or admin rights (WinError 1314)
        pytest.skip("cannot create symlinks here")
    (venv / "bin" / "copy").write_bytes(b"")
    link, copy = str(venv / "bin" / "python"), str(venv / "bin" / "copy")
    assert server.is_dedicated_copy(link, str(venv), "/base", framework="") is False
    assert server.is_dedicated_copy(copy, str(venv), "/base", framework="") is True


@pytest.mark.parametrize("platform", ["win32", "linux", "freebsd"])
@pytest.mark.parametrize("exe", [SHARED[0], DEDICATED[0], SHARED[3]])
def test_other_platforms_get_a_one_line_note_and_no_tcc_text(platform, exe):
    text = server.diagnose_text(platform, exe)
    assert exe in text and "macOS only" in text
    for absent in ("TCC", "Command+Shift+G", "WARNING", "Privacy & Security"):
        assert absent not in text
    assert len([ln for ln in text.splitlines() if ln.strip()]) == 3  # title, path, one note


def test_default_arguments_use_the_running_platform_and_interpreter():
    text = server.diagnose_text()
    assert os.path.realpath(sys.executable) in text
    assert ("macOS only" in text) == (sys.platform != "darwin")


# ------------------------------------------------------------------ framework builds, hard links


def test_a_framework_build_is_never_a_dedicated_copy():
    for fw in ("Python", "Python3", "x"):
        got = server.is_dedicated_copy(OWN, VENV, "/base", realpath=lambda p: p, framework=fw,
                                       link_count=lambda p: 1)  # fmt: skip
        assert got is False
        text = server.diagnose_text(
            "darwin", OWN, VENV, "/base", framework=fw, link_count=lambda p: 1
        )
        assert "Do NOT give this Python Full Disk Access" in text
        assert "Command+Shift+G" not in text and "framework build" in text


@pytest.mark.parametrize("links", [2, 3, 100])
def test_a_hard_linked_executable_is_never_a_dedicated_copy(links):
    got = server.is_dedicated_copy(OWN, VENV, "/base", realpath=lambda p: p, framework="",
                                   link_count=lambda p: links)  # fmt: skip
    assert got is False
    text = server.diagnose_text(
        "darwin", OWN, VENV, "/base", framework="", link_count=lambda p: links
    )
    assert "Command+Shift+G" not in text and "Do NOT" in text


def test_a_failing_stat_is_not_dedicated():
    def boom(path):
        raise OSError("stat failed")

    assert server.is_dedicated_copy(OWN, VENV, "/base", realpath=lambda p: p, framework="",
                                    link_count=boom) is False  # fmt: skip
    # a path that does not exist: the default stat fails too
    assert server.is_dedicated_copy(OWN, VENV, "/base", realpath=lambda p: p, framework="") is False


def test_an_independent_copy_keeps_the_conditional_steps():
    text = server.diagnose_text("darwin", OWN, VENV, "/base", framework="", link_count=lambda p: 1)
    assert "Command+Shift+G" in text and "Only if this is the dedicated environment" in text
    assert "framework build" not in text


def test_the_default_framework_value_comes_from_sysconfig(monkeypatch):
    real = server.sysconfig.get_config_var
    monkeypatch.setattr(server.sysconfig, "get_config_var",
                        lambda n: "Python" if n == "PYTHONFRAMEWORK" else real(n))  # fmt: skip
    assert server.is_dedicated_copy(OWN, VENV, "/base", realpath=lambda p: p,
                                    link_count=lambda p: 1) is False  # fmt: skip
    monkeypatch.setattr(server.sysconfig, "get_config_var",
                        lambda n: "" if n == "PYTHONFRAMEWORK" else real(n))  # fmt: skip
    assert server.is_dedicated_copy(OWN, VENV, "/base", realpath=lambda p: p,
                                    link_count=lambda p: 1) is True  # fmt: skip


def test_a_real_hard_link_inside_the_venv_is_refused_and_a_real_copy_is_not(tmp_path):
    outside = tmp_path / "other" / "python"
    outside.parent.mkdir()
    outside.write_bytes(b"x")
    venv = tmp_path / "env"
    (venv / "bin").mkdir(parents=True)
    (venv / "bin" / "copy").write_bytes(b"x")
    try:
        os.link(outside, venv / "bin" / "linked")
    except OSError:  # no hard links here: inject the count instead of skipping
        linked_count = lambda p: 2  # noqa: E731
    else:
        linked_count = server._link_count
    kw = {"framework": ""}
    assert server.is_dedicated_copy(str(venv / "bin" / "linked"), str(venv), "/b", **kw,
                                    link_count=linked_count) is False  # fmt: skip
    assert server.is_dedicated_copy(str(venv / "bin" / "copy"), str(venv), "/b", **kw) is True
