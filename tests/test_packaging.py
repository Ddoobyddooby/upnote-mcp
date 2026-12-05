"""Regression for T-01 review #1: local data inside the package dir must never ship."""

from __future__ import annotations

import re
import shutil
import subprocess
import tarfile
import tomllib
import zipfile
from email.parser import Parser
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
    "backup/synthetic.md",
    "my-backup/synthetic.md",
    ".omc/state.json",
    ".DS_Store",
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

    archives: list[list[str]] = []
    for mode, extra in (("default", []), ("direct-wheel", ["--wheel"])):
        out = tmp_path / f"dist-{mode}"
        subprocess.run(
            [UV, "build", "--quiet", *extra, "--out-dir", str(out), str(proj)],
            check=True,
            capture_output=True,
        )
        for sdist in out.glob("*.tar.gz"):
            with tarfile.open(sdist) as tf:
                archives.append(tf.getnames())
        [wheel] = out.glob("*.whl")
        with zipfile.ZipFile(wheel) as zf:
            wheel_names = zf.namelist()
            archives.append(wheel_names)
            entry_points = zf.read(
                next(n for n in wheel_names if n.endswith("entry_points.txt"))
            ).decode()
        assert "upnote-mcp = upnote_mcp.server:main" in entry_points

    assert len(archives) == 3  # sdist, wheel via sdist, direct wheel
    for names in archives:
        leaked = [n for n in names for rel in FORBIDDEN if n.endswith(rel)]
        assert leaked == []
        assert any(n.endswith("upnote_mcp/server.py") for n in names)


# --- release metadata and distribution contents (D-01) ---------------------------------------

PROJECT_URL_LABELS = {"Homepage", "Repository", "Issues", "Changelog"}  # claude-2's contract
LEAK = re.compile(
    r"(^|/)(tests|\.codex-out|\.omc|\.github|\.git|docs|dist)(/|$)"
    r"|\.(sqlite3?|db|upn|upnx|bak|log)(-wal|-shm|-journal)?$|(^|/)\.env"
)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> dict[str, object]:
    """Build the real project (nothing extra copied in) and read both distributions."""
    if UV is None:
        pytest.skip("uv not installed")
    out = tmp_path_factory.mktemp("release-dist")
    subprocess.run(  # noqa: S603
        [UV, "build", "--quiet", "--out-dir", str(out), str(ROOT)],
        check=True,
        capture_output=True,
    )
    [wheel] = out.glob("*.whl")
    [sdist] = out.glob("*.tar.gz")
    with zipfile.ZipFile(wheel) as zf:
        wheel_names = zf.namelist()
        wheel_meta = zf.read(next(n for n in wheel_names if n.endswith(".dist-info/METADATA")))
        entry = zf.read(next(n for n in wheel_names if n.endswith("entry_points.txt")))
    with tarfile.open(sdist) as tf:
        sdist_names = tf.getnames()
        member = tf.extractfile(next(n for n in sdist_names if n.endswith("/PKG-INFO")))
        assert member is not None
        sdist_meta = member.read()
    return {
        "wheel_names": wheel_names,
        "sdist_names": sdist_names,
        "wheel_meta": Parser().parsestr(wheel_meta.decode()),
        "sdist_meta": Parser().parsestr(sdist_meta.decode()),
        "entry_points": entry.decode(),
        "wheel_name": wheel.name,
        "sdist_name": sdist.name,
    }


def _pyproject() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]


@pytest.mark.parametrize("meta_key", ["wheel_meta", "sdist_meta"])
def test_distribution_core_metadata(built: dict[str, object], meta_key: str) -> None:
    meta = built[meta_key]
    project = _pyproject()
    assert meta["Name"] == "upnote-mcp" == project["name"]
    assert meta["Version"] == project["version"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", meta["Version"])  # plain release version
    assert (meta["License-Expression"] or meta["License"]) == "MIT"
    assert meta["Requires-Python"] == ">=3.12"
    assert meta["Summary"]
    assert meta["Description-Content-Type"] == "text/markdown"  # README as long_description
    body = meta.get_payload()
    assert isinstance(body, str) and body.lstrip().startswith("# upnote-mcp")
    assert body.strip() == (ROOT / "README.md").read_text(encoding="utf-8").strip()


@pytest.mark.parametrize("meta_key", ["wheel_meta", "sdist_meta"])
def test_distribution_project_urls(built: dict[str, object], meta_key: str) -> None:
    declared = _pyproject().get("urls")
    if declared is None:
        pytest.skip("pyproject has no [project.urls] yet (claude-2); re-run after merging it")
    assert set(declared) == PROJECT_URL_LABELS
    found = {}
    for entry in built[meta_key].get_all("Project-URL") or []:
        label, _, url = entry.partition(", ")
        found[label] = url
    assert found == dict(declared)
    assert all(url.startswith("https://") for url in found.values())


def test_entry_point_and_license_are_shipped(built: dict[str, object]) -> None:
    assert "upnote-mcp = upnote_mcp.server:main" in built["entry_points"]
    names = built["wheel_names"]
    assert any(n.endswith(".dist-info/licenses/LICENSE") for n in names)
    assert built["wheel_name"].startswith("upnote_mcp-") and built["wheel_name"].endswith(
        "-py3-none-any.whl"
    )
    assert built["sdist_name"].startswith("upnote_mcp-")


# Exact allow-lists. The SAME patterns are embedded in .github/workflows/release.yml (the
# release gate runs them on the real dist/); test_workflow_embeds_the_same_allow_lists keeps the
# two copies from drifting apart.
WHEEL_ALLOWED = [
    r"upnote_mcp/[A-Za-z0-9_]+\.py",
    r"upnote_mcp/py\.typed",
    r"upnote_mcp-{v}\.dist-info/(METADATA|WHEEL|RECORD|entry_points\.txt|licenses/LICENSE)",
]
SDIST_ALLOWED = [
    r"PKG-INFO",
    r"pyproject\.toml(\.orig)?",
    r"LICENSE",
    r"README\.md",
    r"CHANGELOG\.md",
    r"src/upnote_mcp/[A-Za-z0-9_]+\.py",
    r"src/upnote_mcp/py\.typed",
]


def _wheel_unexpected(names: list[str], version: str) -> list[str]:
    dirs = {
        "upnote_mcp/",
        f"upnote_mcp-{version}.dist-info/",
        f"upnote_mcp-{version}.dist-info/licenses/",
    }
    allowed = [p.replace("{v}", re.escape(version)) for p in WHEEL_ALLOWED]
    return [n for n in names if n not in dirs and not any(re.fullmatch(p, n) for p in allowed)]


def _sdist_unexpected(names: list[str], version: str) -> list[str]:
    prefix = f"upnote_mcp-{version}"
    dirs = {"", "src", "src/upnote_mcp"}
    out = []
    for n in names:
        rel = n.removeprefix(prefix).removeprefix("/")
        if not n.startswith(prefix):
            out.append(n)
        elif rel in dirs:
            continue
        elif not any(re.fullmatch(p, rel) for p in SDIST_ALLOWED):
            out.append(n)
    return out


def test_distributions_match_the_exact_allow_list(built: dict[str, object]) -> None:
    ver = built["wheel_meta"]["Version"]
    assert _wheel_unexpected(built["wheel_names"], ver) == []
    assert _sdist_unexpected(built["sdist_names"], ver) == []
    for names in (built["wheel_names"], built["sdist_names"]):
        assert [n for n in names if LEAK.search(n)] == []
        assert any(n.endswith("upnote_mcp/server.py") for n in names)


def test_workflow_embeds_the_same_allow_lists() -> None:
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    for pattern in (*WHEEL_ALLOWED, *SDIST_ALLOWED):
        assert pattern in text, pattern


@pytest.mark.skipif(UV is None, reason="uv not installed")
@pytest.mark.parametrize("name", ["NOTE.md", "notes.txt", "data.json", "sub/inner.md"])
def test_stray_file_in_the_package_folder_fails_the_allow_list(tmp_path: Path, name: str) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    for f in ("pyproject.toml", "README.md", "LICENSE", "CHANGELOG.md"):
        shutil.copy(ROOT / f, proj / f)
    shutil.copytree(ROOT / "src", proj / "src", ignore=shutil.ignore_patterns("__pycache__"))
    stray = proj / "src" / "upnote_mcp" / name
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_text("synthetic internal document", encoding="utf-8")
    out = tmp_path / "dist"
    subprocess.run(  # noqa: S603
        [UV, "build", "--quiet", "--out-dir", str(out), str(proj)], check=True, capture_output=True
    )
    [wheel] = out.glob("*.whl")
    [sdist] = out.glob("*.tar.gz")
    version = _pyproject()["version"]
    leaf = name.rsplit("/", maxsplit=1)[-1]
    with zipfile.ZipFile(wheel) as zf:
        bad_wheel = _wheel_unexpected(zf.namelist(), version)
    with tarfile.open(sdist) as tf:
        bad_sdist = _sdist_unexpected(tf.getnames(), version)
    # the stray file really shipped (negative control) and the allow-list catches it
    assert any(n.endswith(leaf) for n in bad_wheel), bad_wheel
    assert any(n.endswith(leaf) for n in bad_sdist), bad_sdist


def test_repo_package_folder_has_only_python_sources() -> None:
    """The review's synthetic .md was a reviewer-side addition: our tree has none."""
    pkg = ROOT / "src" / "upnote_mcp"
    stray = [
        p.name
        for p in pkg.rglob("*")
        if p.is_file() and p.suffix not in {".py", ".pyc"} and p.name != "py.typed"
    ]
    assert stray == []
