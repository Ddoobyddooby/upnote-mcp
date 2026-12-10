"""Claude Code plugin (D-05) and its self-hosted marketplace (D-06): thin manifests only."""

import json
import re
import tomllib
from pathlib import Path

import pytest
from mcp.client.client import Client

from tests.fakes import FakeSource
from upnote_mcp.server import create_server

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "upnote-mcp"


def _json(rel: str) -> dict:
    return json.loads((PLUGIN / rel).read_text(encoding="utf-8"))


def test_manifest_name_and_version_match_the_package() -> None:
    manifest = _json(".claude-plugin/plugin.json")
    name = manifest["name"]
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name)
    assert not name.startswith(("claude-", "anthropic-"))
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert manifest["version"] == pyproject["project"]["version"]
    assert "email" not in manifest["author"]


def test_manifest_has_no_extra_components_or_permissions() -> None:
    manifest = _json(".claude-plugin/plugin.json")
    allowed = {
        "name",
        "version",
        "description",
        "author",
        "homepage",
        "repository",
        "license",
        "keywords",
        "network",
    }
    assert set(manifest) <= allowed
    # only uvx's package download; the server itself makes no network calls (PRIVACY.md)
    assert manifest["network"] == {"hosts": ["pypi.org", "files.pythonhosted.org"]}
    for folder in ("skills", "hooks", "agents", "commands", "settings.json"):
        assert not (PLUGIN / folder).exists(), folder


def test_mcp_config_runs_the_pinned_pypi_server() -> None:
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "version"
    ]
    assert _json(".claude-plugin/plugin.json")["version"] == version
    # pinned, not @latest: works offline from the uv cache and a new release needs a plugin update
    assert _json(".mcp.json") == {
        "mcpServers": {
            "upnote": {
                "command": "uvx",
                "args": [f"upnote-mcp=={version}"],
                # only create_note is switched on (user decision D-09); nothing else is overridden
                "env": {"UPNOTE_MCP_ENABLE_CREATE": "1"},
            }
        }
    }
    # .mcp.json belongs at the plugin root, not inside .claude-plugin/
    assert sorted(p.name for p in (PLUGIN / ".claude-plugin").iterdir()) == [
        "icon.png",
        "plugin.json",
    ]


def test_icon_meets_the_directory_limits() -> None:
    data = (PLUGIN / ".claude-plugin" / "icon.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR"
    width, height = int.from_bytes(data[16:20]), int.from_bytes(data[20:24])
    # directory: square PNG, 512-2048 px a side, under 2 MB
    assert width == height and 512 <= width <= 2048
    assert len(data) < 2 * 1024 * 1024


def test_marketplace_lists_the_plugin_by_relative_path() -> None:
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    name = market["name"]
    # documented format; no claude/anthropic words, so it cannot pass for an official marketplace
    assert re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) and ".." not in name
    assert not re.search(r"claude|anthropic|official", name, re.IGNORECASE)
    assert market["owner"] == {"name": "Ddooby"}
    (entry,) = market["plugins"]
    assert set(entry) <= {"name", "source", "description"}
    assert entry["name"] == _json(".claude-plugin/plugin.json")["name"]
    assert entry["source"] == "./plugins/upnote-mcp"
    assert (ROOT / entry["source"]).resolve() == PLUGIN
    # plugin.json is the only version source (an entry version would be overridden by it)
    assert "version" not in entry


@pytest.mark.anyio
async def test_plugin_env_exposes_create_note(monkeypatch) -> None:
    for key, value in _json(".mcp.json")["mcpServers"]["upnote"]["env"].items():
        monkeypatch.setenv(key, value)
    async with Client(create_server(FakeSource([]))) as c:
        names = {t.name for t in (await c.list_tools()).tools}
    assert "create_note" in names
