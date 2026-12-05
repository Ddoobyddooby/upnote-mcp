"""Real stdio subprocess harness for the synthetic end-to-end tests (never a real DB)."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from tests.fixtures.synthetic_db import build_synthetic_db

TIMEOUT_S = 30


class StdioSession:
    """Minimal JSON-RPC client over a ``python -m upnote_mcp.server`` subprocess.

    Keeps every raw stdout line and the complete stderr so tests can assert on the whole wire.
    """

    def __init__(self, env: dict[str, str]) -> None:
        self.proc = subprocess.Popen(  # noqa: S603
            [sys.executable, "-m", "upnote_mcp.server"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
        )
        self.stdout_lines: list[str] = []
        self.stderr = ""
        self._out: queue.Queue[str | None] = queue.Queue()
        self._next_id = 0
        threading.Thread(target=self._pump_out, daemon=True).start()
        self._err_thread = threading.Thread(target=self._pump_err, daemon=True)
        self._err_thread.start()
        self.rpc(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "synthetic-e2e", "version": "0"},
            },
        )
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _pump_out(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            self._out.put(line)
        self._out.put(None)

    def _pump_err(self) -> None:
        assert self.proc.stderr is not None
        self.stderr = self.proc.stderr.read()

    def _send(self, message: dict[str, Any]) -> None:
        assert self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
        self.proc.stdin.flush()

    def rpc(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._next_id += 1
        self._send(
            {"jsonrpc": "2.0", "id": self._next_id, "method": method, "params": params or {}}
        )
        while True:
            line = self._out.get(timeout=TIMEOUT_S)
            assert line is not None, "server closed stdout"
            self.stdout_lines.append(line)
            msg = json.loads(line)  # stdout must carry JSON-RPC only
            if msg.get("id") == self._next_id:
                return msg

    def call(self, name: str, arguments: dict[str, Any] | None = None) -> tuple[bool, Any, str]:
        """Return (is_error, parsed JSON payload, raw text) of one tools/call."""
        reply = self.rpc("tools/call", {"name": name, "arguments": arguments or {}})
        result = reply["result"]
        text = result["content"][0]["text"]
        is_error = bool(result.get("isError"))
        body = text[text.index("{") :] if is_error else text  # "Error executing tool x: {json}"
        return is_error, json.loads(body), text

    def close(self) -> str:
        if self.proc.stdin:
            self.proc.stdin.close()
        try:
            self.proc.wait(timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        self._err_thread.join(timeout=TIMEOUT_S)
        return self.stderr

    @property
    def wire(self) -> str:
        return "".join(self.stdout_lines)


def _env(db: Path, spaces: str | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("UPNOTE_MCP_")}
    env["UPNOTE_MCP_DB_PATH"] = str(db)
    if spaces is not None:
        env["UPNOTE_MCP_SPACES"] = spaces
    return env


@pytest.fixture
def e2e_db(tmp_path: Path) -> Path:
    return build_synthetic_db(tmp_path / "e2e.sqlite3")


@pytest.fixture
def session(e2e_db: Path) -> Iterator[StdioSession]:
    s = StdioSession(_env(e2e_db, None))
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def open_space_session(e2e_db: Path) -> Iterator[StdioSession]:
    s = StdioSession(_env(e2e_db, "열린 스페이스"))
    try:
        yield s
    finally:
        s.close()
