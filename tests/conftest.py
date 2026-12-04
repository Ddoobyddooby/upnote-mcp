from __future__ import annotations

from pathlib import Path

import pytest

from tests.fixtures.synthetic_db import build_synthetic_db


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def synthetic_db(tmp_path: Path) -> Path:
    """Path to a fresh synthetic UpNote-like SQLite DB (WAL mode). Never a real DB."""
    return build_synthetic_db(tmp_path / "upnote.sqlite3")
