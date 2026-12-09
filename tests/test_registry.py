"""D-04: server.json, the README ownership marker and the release workflow's Registry job."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json"
NAME = "io.github.Ddoobyddooby/upnote-mcp"


def _server() -> dict:
    return json.loads((ROOT / "server.json").read_text(encoding="utf-8"))


def _version() -> str:
    with (ROOT / "pyproject.toml").open("rb") as f:
        return tomllib.load(f)["project"]["version"]


def _registry_job() -> str:
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    start = text.index("\n  registry:\n")
    nxt = re.search(r"\n  [A-Za-z_-]+:\n", text[start + 1 :])
    return text[start : start + 1 + nxt.start()] if nxt else text[start:]


def test_server_json_fields() -> None:
    s = _server()
    assert s["$schema"] == SCHEMA
    assert s["name"] == NAME
    assert 0 < len(s["description"]) <= 100
    repo = {"url": "https://github.com/Ddoobyddooby/upnote-mcp", "source": "github"}
    assert s["repository"] == repo
    assert s["version"] == _version()
    [pkg] = s["packages"]
    assert pkg == {
        "registryType": "pypi",
        "identifier": "upnote-mcp",
        "version": _version(),
        "transport": {"type": "stdio"},
    }


def test_readme_marker_matches_server_name() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    names = re.findall(r"<!--\s*mcp-name:\s*(\S+?)(?=\s|-->)", readme)
    assert names == [_server()["name"]]


def test_registry_job_is_gated_pinned_and_verified() -> None:
    job = _registry_job()
    assert "needs: publish" in job
    assert "if: github.event_name == 'push' && github.ref_type == 'tag'" in job
    assert "id-token: write" in job
    assert "contents: read" in job
    assert "MCP_PUBLISHER_VERSION: v1.8.1" in job
    assert "releases/latest" not in job
    assert "cosign verify-blob" in job
    assert "sigstore/cosign-installer@6f9f17788090df1f26f669e9d70d6ae9567deba6" in job
    assert (
        '--certificate-identity "https://github.com/modelcontextprotocol/registry/.github/'
        'workflows/release.yml@refs/tags/${MCP_PUBLISHER_VERSION}"' in job
    )
    assert '--certificate-oidc-issuer "https://token.actions.githubusercontent.com"' in job
    assert "persist-credentials: false" in job
    assert job.index("cosign verify-blob") < job.index("./mcp-publisher login github-oidc")
    assert job.index("./mcp-publisher login github-oidc") < job.index("./mcp-publisher publish")
    assert "server.json" in job and "pyproject.toml" in job  # version cross-check
    assert "https://pypi.org/pypi/upnote-mcp/" in job
    # every third-party action is pinned to a full commit SHA
    for ref in re.findall(r"uses:\s*(\S+)", job):
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", ref), ref
