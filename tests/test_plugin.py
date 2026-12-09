"""Claude Code plugin layer (D-05): a thin manifest that only launches the PyPI server."""

import json
import re
import tomllib
from pathlib import Path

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
    }
    assert set(manifest) <= allowed
    for folder in ("skills", "hooks", "agents", "commands", "settings.json"):
        assert not (PLUGIN / folder).exists(), folder


def test_mcp_config_runs_only_the_latest_pypi_server() -> None:
    assert _json(".mcp.json") == {
        "mcpServers": {"upnote": {"command": "uvx", "args": ["upnote-mcp@latest"]}}
    }
    # .mcp.json belongs at the plugin root, not inside .claude-plugin/
    assert sorted(p.name for p in (PLUGIN / ".claude-plugin").iterdir()) == ["plugin.json"]
