"""Regression for T-01 review #1: local data inside the package dir must never ship."""

from __future__ import annotations

import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
UV = shutil.which("uv")

# Synthetic, empty stand-ins for data that could accidentally land in the package dir.
FORBIDDEN = [
    "synthetic.sqlite3",
    "synthetic.sqlite3-wal",
    "synthetic.sqlite3-shm",
    "synthetic.sqlite3.bak",
    "synthetic.db",
    "synthetic.db.bak",
    "synthetic.upn",
    "synthetic.upnx",
    "synthetic.upn.zip",
    "synthetic.bak",
    "synthetic.log",
    ".env",
    ".envrc",
    "backups/synthetic.md",
]


@pytest.mark.skipif(UV is None, reason="uv not installed")
def test_build_excludes_local_data(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    for name in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copy(ROOT / name, proj / name)
    shutil.copytree(ROOT / "src", proj / "src", ignore=shutil.ignore_patterns("__pycache__"))
    pkg = proj / "src" / "upnote_mcp"
    for rel in FORBIDDEN:
        (pkg / rel).parent.mkdir(parents=True, exist_ok=True)
        (pkg / rel).write_bytes(b"")

    out = tmp_path / "dist"
    subprocess.run(
        [UV, "build", "--quiet", "--out-dir", str(out), str(proj)],
        check=True,
        capture_output=True,
    )

    [sdist] = out.glob("*.tar.gz")
    [wheel] = out.glob("*.whl")
    with tarfile.open(sdist) as tf:
        sdist_names = tf.getnames()
    with zipfile.ZipFile(wheel) as zf:
        wheel_names = zf.namelist()
        entry_points = zf.read(
            next(n for n in wheel_names if n.endswith("entry_points.txt"))
        ).decode()

    for names in (sdist_names, wheel_names):
        leaked = [n for n in names for rel in FORBIDDEN if n.endswith(rel)]
        assert leaked == []
        assert any(n.endswith("upnote_mcp/server.py") for n in names)
    assert "upnote-mcp = upnote_mcp.server:main" in entry_points
