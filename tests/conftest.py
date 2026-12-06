from __future__ import annotations

from pathlib import Path

import pytest

from tests.fixtures.synthetic_db import build_dates_db, build_synthetic_db, build_time_db


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def synthetic_db(tmp_path: Path) -> Path:
    """Path to a fresh synthetic UpNote-like SQLite DB (WAL mode). Never a real DB."""
    return build_synthetic_db(tmp_path / "upnote.sqlite3")


@pytest.fixture
def time_db(tmp_path: Path) -> Path:
    """Synthetic DB with createdAt/updatedAt edge cases (I-01 date filter)."""
    return build_time_db(tmp_path / "upnote-time.sqlite3")


@pytest.fixture
def dates_db(tmp_path: Path) -> Path:
    """Synthetic DB with instants around DST transitions (LocalDates filter)."""
    return build_dates_db(tmp_path / "upnote-dates.sqlite3")


@pytest.fixture(autouse=True)
def _never_touch_the_real_upnote_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Default every test to a non-existent DB path and no allowed spaces, so no test can
    open the real UpNote database by accident. Tests that need data override these."""
    monkeypatch.setenv("UPNOTE_MCP_DB_PATH", str(tmp_path / "no-such-dir" / "upnote.sqlite3"))
    monkeypatch.delenv("UPNOTE_MCP_SPACES", raising=False)
