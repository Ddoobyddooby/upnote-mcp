# Privacy

`upnote-mcp` is an unofficial, local MCP server for the UpNote desktop app. This page states what it does with
data. It is written against the source in this repository; the technical detail is in
[docs/SECURITY.md](docs/SECURITY.md).

## What the server reads
- It reads the local UpNote database on your computer (`upnote.sqlite3`, or the file named by `UPNOTE_MCP_DB_PATH`),
  **read-only** (`mode=ro`, `query_only=ON`). The server never writes to the database. `create_note` (optional) asks
  the UpNote app to create a new note; nothing edits or deletes existing notes.
- It does not return notes in locked notebooks (or under a locked parent), in locked or non-allowed spaces, in the
  trash, or whose protection state cannot be determined.

## Where your notes can go
- The server itself makes **no network calls** and has no telemetry or analytics. It keeps no database, cache or
  file of its own, and writes no note content, ids or paths to its logs (stderr carries only fixed, sanitized messages; an unexpected
  internal error logs one warning line with the exception class name only).
- What a tool returns (titles, previews, note text, notebook and tag names) is handed to the MCP client that started
  the server (for example Claude Code, Codex CLI) and from there goes to **that client's model provider**. Note text
  is returned as written, including URLs, e-mail addresses or secrets typed into a note. Only use the server if you
  accept that, and read your provider's data-handling terms. The client may also keep its own transcript.
- `create_note`, `open_note` and `open_notebook` only pass a `upnote://` link to the operating system, so the UpNote
  app creates or shows something. For `create_note` that link contains the title and text of the new note, so they
  pass through your operating system to the UpNote app; once created, the note is handled by UpNote's own sync and
  can reach UpNote's service like any other note you make in the app. `create_note` is off by default (the Claude Code plugin turns it on);
  `open_note`/`open_notebook` can be removed with `UPNOTE_MCP_ENABLE_OPEN=0`. Nothing is sent to us.

## Installation
Installing with `uvx` (or `pip`) downloads the package and its dependencies from the Python Package Index (PyPI) and
runs it locally. The Claude Code plugin pins the matching release. That download is made by `uv`/`pip`, not by the server.

## Children
The server is a developer tool for adults and is not directed at children under 18.

## Contact
Questions: [GitHub Issues](https://github.com/Ddoobyddooby/upnote-mcp/issues). Security problems: see
[Reporting a vulnerability](docs/SECURITY.md#reporting-a-vulnerability); do not post details in a public issue.
Please do not send note content or personal data in any report.
