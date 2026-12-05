# upnote-mcp

> **Status: pre-alpha (v0.1, not published).** Not affiliated with or endorsed by UpNote.
> Unofficial: it only reads the local data of the UpNote desktop app.

A read-only [MCP](https://modelcontextprotocol.io/) server that lets AI agent CLIs
(Claude Code, Codex CLI) search and read notes stored locally by the UpNote desktop app on macOS.

## Read this first
- **Your notes are sent to an AI model.** Everything a tool returns (titles, previews, note text,
  tag and notebook names) goes to the model provider behind your CLI. Note text is returned as written,
  so URLs, paths and personal data typed into a visible note are sent too. Details: [docs/SECURITY.md](docs/SECURITY.md).
- **Read-only.** The UpNote SQLite database is opened with `mode=ro` and `query_only=ON`.
  There is no tool that creates, edits or deletes anything.
- **Fail-closed.** Notes in locked notebooks (or under a locked parent), in locked or
  non-allowed spaces, in the trash, or whose protection state cannot be determined are not returned.
- **Note text is data, not instructions.** Tool descriptions and server instructions say so,
  but a model can still be influenced by text inside a note. Treat results accordingly.

## Requirements
- macOS with the UpNote desktop app (other platforms are not supported or tested)
- Python 3.12+ and [uv](https://docs.astral.sh/uv/)

## Quick start
```sh
git clone https://github.com/Ddoobyddooby/upnote-mcp.git upnote-mcp && cd upnote-mcp
uv sync --locked
# Claude Code (project-local, only this directory tree):
claude mcp add upnote -- uv run --directory "$PWD" upnote-mcp
# Codex CLI:
codex mcp add upnote -- uv run --directory "$PWD" upnote-mcp
```
Full instructions (scopes, configuration, removal, macOS permissions, troubleshooting):
**[docs/INSTALL.md](docs/INSTALL.md)**.

## Tools
| Tool | Purpose |
|---|---|
| `search_notes` | Literal keyword search in title, text and summary; optional notebook filter |
| `get_note` | Read one note as plain text in chunks (`contentFormat: "plain"`) |
| `list_notes` | List notes (including uncategorized ones), all or per notebook |
| `list_notebooks` | Accessible notebooks with the verified hierarchy |
| `list_tags` | Accessible tags with note counts |
| `get_source_status` | Connection/schema state and read time (no paths, no account data) |

Limits: `limit` default 20, max 100; query 1-200 characters; note text chunks of at most
10,000 characters; preview 300 characters. The serialized result (UTF-8 JSON DTO) is at most 64 KiB; the MCP
SDK sends it twice (as text and as structured content) plus a JSON-RPC wrapper, so the message on the wire can be
about twice that.
Results are ordered by update time (newest first, id as tie-breaker). Times are ISO 8601 UTC.

Errors are returned as `{"code": ..., "message": ...}`:
`invalid_argument`, `not_found` (missing and protected notes look identical), `note_changed`,
`response_too_large`, `internal`, and source errors `source_missing`, `permission_denied`,
`schema_unsupported`, `source_corrupt`, `busy`.

## Development
```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv build
```
Tests use synthetic fixtures only (`tests/fixtures/`) and never open the real UpNote database.
Never commit real notes, databases, backups or logs.

## Documents
[SPEC](SPEC.md) · [PLAN](docs/PLAN.md) · [TASKS](docs/TASKS.md) · [WORKFLOW](docs/WORKFLOW.md) ·
[INSTALL](docs/INSTALL.md) · [SECURITY](docs/SECURITY.md)

## License
MIT. See [LICENSE](LICENSE).
