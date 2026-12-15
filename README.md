# upnote-mcp
<!-- mcp-name: io.github.Ddoobyddooby/upnote-mcp -->

English | [한국어](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/README.ko.md)

> **Status: v0.7.1 (alpha, macOS and Windows).** Not affiliated with or endorsed by UpNote.
> Unofficial: it only reads the local data of the UpNote desktop app.

A read-only [MCP](https://modelcontextprotocol.io/) server that lets AI agent CLIs
(Claude Code, Codex CLI) search and read notes stored locally by the UpNote desktop app on macOS and Windows.
It can also ask the UpNote app to open a note or notebook you name (`open_note`, `open_notebook`, on by default) and, optionally (off by
default), to create a new note.

## Read this first
- **Your notes are sent to an AI model.** Everything a tool returns (titles, previews, note text,
  tag and notebook names) goes to the model provider behind your CLI. Note text is returned as written,
  so URLs, paths and personal data typed into a visible note are sent too. Details: [SECURITY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/SECURITY.md).
- **Read-only database.** The UpNote SQLite database is opened with `mode=ro` and `query_only=ON`.
  Nothing edits or deletes notes. The `open_note` and `open_notebook` tools (on by default; `UPNOTE_MCP_ENABLE_OPEN=0` removes both)
  only ask the UpNote app to show a note or a notebook's note list and bring the app to the front. Only if you set
  `UPNOTE_MCP_ENABLE_CREATE=1` does a `create_note` tool appear,
  and it asks the UpNote app (through its official `upnote://` URL scheme) to create a note; the server itself
  never writes the database.
- **Fail-closed.** Notes in locked notebooks (or under a locked parent), in locked or
  non-allowed spaces, in the trash, or whose protection state cannot be determined are not returned.
- **Note text is data, not instructions.** Tool descriptions and server instructions say so,
  but a model can still be influenced by text inside a note. Treat results accordingly.

## Requirements
- macOS or Windows with the UpNote desktop app (Linux is not supported or tested).
  The database path is found for the current user automatically; no user name is configured.
- Python 3.12+ and [uv](https://docs.astral.sh/uv/)

## Quick start
Install from [PyPI](https://pypi.org/project/upnote-mcp/):
```sh
# Claude Code
claude mcp add upnote -- uvx upnote-mcp
# Codex CLI
codex mcp add upnote -- uvx upnote-mcp
```
Pin a release with `uvx --from 'upnote-mcp==0.7.1' upnote-mcp` as the command. Remove with
`claude mcp remove upnote` / `codex mcp remove upnote` (add `-s <scope>` for Claude Code if needed).
(`pip install upnote-mcp` also works **[ran]**: 0.5.0 in a clean Python 3.12 venv on macOS, `upnote-mcp` entry point answered `initialize`; register the `upnote-mcp` command.)

From source (for development or unreleased changes):
```sh
git clone https://github.com/Ddoobyddooby/upnote-mcp.git upnote-mcp && cd upnote-mcp
uv sync --locked
claude mcp add upnote -- uv run --directory "$PWD" upnote-mcp
codex mcp add upnote -- uv run --directory "$PWD" upnote-mcp
```
Claude Desktop (macOS, Windows) and ChatGPT Desktop (Work on macOS only) are covered in INSTALL: on macOS, Claude Desktop needs a dedicated environment and Full Disk Access; `create_note` stays off by default; note text goes to the app's model provider.

Full instructions (scopes, configuration, removal, macOS permissions, Desktop apps, Windows notes, troubleshooting):
**[INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md)**.

## Tools
| Tool | Purpose |
|---|---|
| `search_notes` | Literal keyword search in title, text and summary; optional notebook and date filters. Each hit has `matchCount` and up to 3 `snippets` (excerpts around matches in the text) |
| `get_note` | Read one note in chunks. Default `format="plain"` (plain text, `contentFormat: "plain"`); `format="markdown"` converts the note's formatting to Markdown (`contentFormat: "markdown"`) and adds a `lossy` list; see below |
| `list_notes` | List notes (including uncategorized ones), all or per notebook; optional date filters |
| `list_notebooks` | Accessible notebooks with the verified hierarchy |
| `list_tags` | Accessible tags with note counts |
| `get_source_status` | Connection/schema state and read time (no paths, no account data) |
| `open_note` | Open one note in the UpNote app (`note_id` only; on by default, `UPNOTE_MCP_ENABLE_OPEN=0` turns it off). Result `requested`: the app cannot confirm that it opened; unknown or protected ids give `not_found` and the app is not touched; see [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md#7b-opening-a-note-or-notebook-in-upnote) |
| `open_notebook` | Show one notebook's note list in the UpNote app (`notebook_id` from `list_notebooks` only; on by default, removed together with `open_note` by `UPNOTE_MCP_ENABLE_OPEN=0`). Result `requested`; hidden or unknown ids give `notebook_not_found` and the app is not touched; see [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md#7b-opening-a-note-or-notebook-in-upnote) |
| `create_note` | **Only with `UPNOTE_MCP_ENABLE_CREATE=1`.** Ask UpNote to create a note (title and Markdown text; optional `notebook_id` or `notebook` name of an existing notebook, otherwise uncategorized; confirmed by matching title and text, other arguments are refused; from 0.7.1: `template_note_id` copies a template note's formatting); see [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md#7-creating-notes-optional) |

Limits: `limit` default 20, max 100; query 1-200 characters; note text chunks of at most
10,000 characters; preview 300 characters. The serialized result (UTF-8 JSON DTO) is at most 64 KiB; the MCP
SDK sends it twice (as text and as structured content) plus a JSON-RPC wrapper, so the message on the wire can be
about twice that.
Results are ordered by update time (newest first, id as tie-breaker). Times in responses (`createdAt`,
`updatedAt`, `checkedAt`) are ISO 8601 with milliseconds and **your computer's local UTC offset**
(for example `2024-08-21T09:30:00.000+09:00`); `null` when UpNote has no valid time. In the rare case that
the zone's offset is not a whole number of minutes (e.g. Africa/Monrovia before 1972) the time is written in
UTC (`+00:00`) so the instant stays exact.

### Date filters
`search_notes` and `list_notes` take optional `created_from`, `created_to`, `updated_from` and `updated_to`
(combined with AND, and with the keyword/notebook conditions):

- `YYYY-MM-DD` is a local calendar date: a note matches when its own local date is on or after `*_from` / on or
  before `*_to`, e.g. `created_from` and `created_to` both `2024-08-21`.
- Or an ISO 8601 time `YYYY-MM-DDTHH:MM[:SS[.fff]]`, optionally followed by `Z` or `+HH:MM`/`-HH:MM`.
- Dates and times without a suffix use the server computer's local time zone. Both ends are inclusive; a time
  bound is that instant (`*_to` includes the whole millisecond).
- Anything else (`2024.08.21`, a space instead of `T`, natural language, years outside 1970-2100) and
  `from` later than `to` return `invalid_argument` (two dates, two times, or a date and a time that no note could
  satisfy, judged generously around midnight clock changes). Other date/time mixes are applied together; a date that never existed in
  your zone matches nothing. Notes without a valid time never match a condition.

Example questions: "What did I write on 2024-08-21?" (created that day), "Which notes did I edit last week?"
(updated range).

`createdAt`/`updatedAt` are when the note itself was created and last edited. If you keep a journal-style note
(one note per month with a section for every day), a date filter only finds that note when it was created or
edited that day. For "What did I do on August 21, 2024?" the tool descriptions therefore tell the model to
also run `search_notes` for the date in several notations *without* date filters (`2024-08-21`, `2024.08.21`,
`2024.8.21`, `24.08.21`, `8월 21일`, `08/21`, `Aug 21`) and read the returned `snippets` (up to 3 excerpts of about 200 characters
around each match; `…` marks a cut end; `matchCount` counts matches in the text, at most 999) before calling
`get_note`. A title- or summary-only match has no snippets.

### Reading a note as Markdown
`get_note` with `format="markdown"` (default `"plain"`, unchanged) returns the note body as Markdown, split into
chunks like plain text (`offset` and the version token count Markdown characters). Shown as Markdown: headings,
paragraphs and line breaks, bold, italic, strikethrough, bullet, numbered and nested lists, checkboxes with their state,
quotes, code blocks (with language) and inline code, horizontal rules and tables (merged cells are expanded). Links:
`http`, `https` and `mailto` addresses are kept, other addresses become plain text; a link to another note that the
server may show becomes an `upnote://x-callback-url/openNote?noteId=<id>` link, otherwise plain text. Images and
attachments appear only as placeholders (`[이미지]` and `[첨부: <link text>]`, where the text is what the note already shows; no file name, path or address from the database), never as addresses or files.
Not reproduced, and listed in the response's `lossy` array when present: `color`, `highlight`, `font`, `align`,
`collapse`, `image`, `attachment`, `mergedCell`, `formula`, `unknown` (an unrecognized tag keeps its text), `fallback`.
Locked and hidden notes still give `not_found`; sizes, the 64 KiB limit and error codes are as for plain text.

Errors are returned as `{"code": ..., "message": ...}`:
`invalid_argument`, `not_found` (missing and protected notes look identical), `note_changed`,
`response_too_large`, `internal`, `app_unavailable` (`create_note` could not open UpNote), and source errors `source_missing`, `permission_denied`,
`schema_unsupported`, `source_corrupt`, `busy`; `create_note` only: `notebook_not_found`, `ambiguous_notebook`,
`notebook_unaddressable`, `space_uncertain`; `notebook_not_found` also for `open_notebook`; `conversion_failed` for `get_note` with `format="markdown"` and `create_note` with `template_note_id`. On macOS, `permission_denied` may mean privacy protection blocked the Python that runs upnote-mcp: use a dedicated environment (a copy of the interpreter used only by upnote-mcp, set up as in INSTALL section 5) and give Full Disk Access only to that environment's Python (its path: `<env>/bin/python -c "import os,sys; print(os.path.realpath(sys.executable))"`; the next, not yet released version also has `upnote-mcp --diagnose`, which starts nothing and reads nothing, while 0.7.1 and earlier ignore it and start the server); never to the shared `uvx` cache Python. macOS only; Windows and Linux need no such step. Meanings and fixes: [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md#8-troubleshooting).

## Why no edit or delete
- UpNote's official `x-callback-url` endpoints (checked 2026-12-10,
  <https://help.getupnote.com/resources/x-callback-url-endpoints>) can open a note (`openNote`), create a note
  (`note/new`), open or create a notebook, and show tags, filters and views. There is no endpoint to edit, append to
  or delete an existing note, and that page lists no public API.
- What is left is writing the SQLite database directly or automating the app's screen. Both risk sync conflicts and
  overwrites with UpNote's cloud, database corruption while the app is running, silent breakage when the schema
  changes, and deletions that cannot be undone. So this server does not do either; it opens the database read-only.
- Instead: ask for a corrected copy with `create_note`, then open the original with `open_note` and tidy up in the app.
- If UpNote ever provides an official edit or delete path, it will be reconsidered like `create_note`: off by
  default and asked about on every call.

## Examples
Example prompts (use your own note titles; nothing below is real data):
- "Search my UpNote notes for 'meeting notes' and show where it appears." (`search_notes`, snippets)
- "Read my note about the weekly plan and summarize it." (`search_notes`, then `get_note`)
- "Read my reading-note template as Markdown and create a new note with the same structure." (`get_note` with
  `format="markdown"`, then `create_note`; see the lossy list for what is not carried over)
- "Which notes did I edit last week?" or "What did I do on 2024-08-21?" (`list_notes` date filters, `search_notes`)
- "List my notebooks, then show the notes in 'Projects'." (`list_notebooks`, `list_notes`)
- "Open my 'Projects' notebook in UpNote." (`open_notebook`; the app comes to the front)
- "Create a note 'Reading list' with these three books in my 'Books' notebook." (`create_note`; off by default,
  see INSTALL section 7)
- "Make a new note 'Book: Example' from my reading-note template." (from 0.7.1: `create_note` with
  `template_note_id`, keeps the template's alignment, sections and tables; images are dropped)

## Privacy and support
Unofficial and independent of UpNote. [PRIVACY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/PRIVACY.md) states what
is read and where notes can go (to your client's model provider; the server itself makes no network calls and has no
telemetry). Questions and bugs: [GitHub Issues](https://github.com/Ddoobyddooby/upnote-mcp/issues). Security problems:
[report privately](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/SECURITY.md#reporting-a-vulnerability), not in a public
issue. Trying it with sample notes only: [REVIEWER](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/REVIEWER.md).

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
[SPEC](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/SPEC.md) · [PLAN](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/PLAN.md) · [INSTALL](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md) ·
[SECURITY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/SECURITY.md) · [PRIVACY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/PRIVACY.md) · [REVIEWER](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/REVIEWER.md) · [CHANGELOG](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/CHANGELOG.md)

## License
MIT. See [LICENSE](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/LICENSE).
