# upnote-mcp

> **Status: pre-alpha (v0.1 in development).** No tools are exposed yet. Not affiliated with or endorsed by UpNote.

A read-only [MCP](https://modelcontextprotocol.io/) server that lets AI agent CLIs
(Claude Code, Codex CLI) search and read notes stored locally by the UpNote desktop app on macOS.

## Principles
- **Read-only.** The UpNote SQLite database is opened with `mode=ro` and `query_only`. No writes, ever.
- **Fail-closed.** Notes in locked notebooks/spaces, or whose protection state cannot be determined, are not exposed.
- **Your notes may be sent to an AI model.** Anything a tool returns is passed to the model your CLI uses.
  Note contents are treated as untrusted data, not instructions.

## Requirements
- macOS, UpNote desktop app
- Python 3.12+ and [uv](https://docs.astral.sh/uv/)

## Development
```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv build
```
Tests use synthetic fixtures only (`tests/fixtures/`). Never commit real notes, databases, backups or logs.

Installation and CLI registration instructions will be added and verified in T-05.

## Documents
[SPEC](SPEC.md) · [PLAN](docs/PLAN.md) · [TASKS](docs/TASKS.md) · [WORKFLOW](docs/WORKFLOW.md)

## License
MIT. See [LICENSE](LICENSE).
