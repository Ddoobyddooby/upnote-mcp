"""The harness itself must see everything a server prints, also after the last response."""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path

import pytest

from tests.integration.conftest import StdioSession


def _fake_server(tmp_path: Path, *, late_stdout: str, late_stderr: str = "") -> list[str]:
    script = tmp_path / "fake_server.py"
    script.write_text(
        textwrap.dedent(
            f"""
            import sys
            for _ in sys.stdin:  # runs until the harness closes stdin (EOF)
                pass
            sys.stdout.write({late_stdout!r})
            sys.stdout.flush()
            sys.stderr.write({late_stderr!r})
            """
        )
    )
    return [sys.executable, str(script)]


def test_output_after_eof_is_captured_in_wire_and_stderr(tmp_path: Path) -> None:
    cmd = _fake_server(
        tmp_path,
        late_stdout='{"jsonrpc": "2.0", "id": 99, "result": "LATE-OUT"}\n',
        late_stderr="LATE-ERR",
    )
    s = StdioSession({}, cmd, handshake=False)
    stderr = s.close()
    assert "LATE-OUT" in s.wire  # stdout printed after EOF is not lost
    assert "LATE-ERR" in stderr
    s.assert_wire_is_json_rpc()  # well-formed late line passes


def test_non_json_output_after_eof_fails_the_wire_check(tmp_path: Path) -> None:
    cmd = _fake_server(tmp_path, late_stdout="SYNMARK-LEAK not json\n")
    s = StdioSession({}, cmd, handshake=False)
    s.close()
    assert "SYNMARK-LEAK" in s.wire
    with pytest.raises(ValueError):  # json.JSONDecodeError
        s.assert_wire_is_json_rpc()


def test_non_rpc_json_after_eof_fails_the_wire_check(tmp_path: Path) -> None:
    cmd = _fake_server(tmp_path, late_stdout='{"leak": "SYNMARK-X"}\n')
    s = StdioSession({}, cmd, handshake=False)
    s.close()
    with pytest.raises(AssertionError):
        s.assert_wire_is_json_rpc()
