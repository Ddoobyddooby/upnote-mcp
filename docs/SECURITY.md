# Security and data flow

## What leaves your machine
`upnote-mcp` runs locally and makes no network calls. But your **AI CLI sends every tool result to its
model provider** (Anthropic for Claude Code, OpenAI for Codex CLI, or whatever you configured). That includes
note titles, previews, text, tag and notebook names, and counts returned by any tool. Only register this server if
you accept that for the notes it can expose. Check your provider's data-retention terms.

## What is never returned
- Notes in locked notebooks, or under a locked parent notebook; notes in locked, deleted or non-allowed spaces.
- Deleted and trashed notes; tags/notebooks reachable only through protected notes.
- Anything whose protection state cannot be determined (fail-closed). Corrupt membership data blocks the
  whole source with a sanitized error rather than guessing.
- HTML source, attachment files and download URLs, file paths, account identifiers.
A protected note id and a missing id give the same `not_found` response.

## Read-only
The database is opened with `mode=ro` and `PRAGMA query_only=ON`, with fixed parameterized queries.
No tool writes, and no tool accepts a path or SQL. SQLite may manage its own `-wal`/`-shm` files while reading; the
server never creates, copies or deletes them and never uses `immutable=1`. UpNote's data is not modified by this server.

## Prompt injection
Note text is untrusted. The server tells the model so, but cannot prevent a model from following instructions
hidden in a note. Keep tool approvals on for other tools (shell, file edits) when notes come from untrusted sources
(for example web clippings).

## Logs
stdout carries only the MCP protocol. stderr logs contain no note content, ids or paths. Errors are fixed,
sanitized messages.

## Not verified
Real-database behaviour of macOS permission prompts; Windows/Linux; behaviour with space or lock semantics beyond
what the maintainers observed in their own UpNote version. See docs/PLAN.md for the access contract.
