# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/),
versioning: [SemVer](https://semver.org/).

## [Unreleased]

## [0.7.1] - 2026-12-11 (alpha, macOS and Windows)

Copy a template note with its formatting.

### Added
- `create_note(title, template_note_id=...)` creates a note with a template note's formatting. The server reads the
  template's HTML (never shown to the model), keeps an allow-list (alignment, collapsible sections, colours and
  highlight, lists with empty items, checklists, placeholders, tables with column widths) and hands it to the app;
  the template's title `h2`, images, scripts, other markup and unsafe or hidden-note links are removed. `text` cannot
  be combined with it; a missing, hidden or locked template gives `not_found` without opening the app. Relies on
  observed, undocumented UpNote behaviour (HTML accepted by `note/new`), checked on Windows and macOS. `created` also needs the new note's stored HTML to keep the template's formatting
  signature (order of elements, `shine-` classes, alignment; column widths are not compared), else `unconfirmed`.

## [0.7.0] - 2026-12-11 (alpha, macOS and Windows)

Read notes as Markdown.

### Added
- `get_note` accepts `format="markdown"` (default `"plain"`, unchanged). The note's stored HTML is converted to
  Markdown (headings, lists and checkboxes, quotes, code blocks, tables, bold/italic/strikethrough, links) and returned
  with `contentFormat: "markdown"` and a `lossy` list of formatting that is not reproduced (`color`, `highlight`,
  `font`, `align`, `collapse`, `image`, `attachment`, `mergedCell`, `formula`, `unknown`, `fallback`). Chunking, version
  token, size limit, protection and error codes are as for plain text. Links keep only `http`, `https` and `mailto`
  addresses and `openNote` links to visible notes; download URLs, local paths, other schemes and image addresses are
  never returned. Verified against a real UpNote app's HTML structure on macOS with invented notes (POC 2026-12-10);
  formulas, merged cells and Windows HTML are unverified.

### Fixed
- `create_note` with a Markdown body that holds a horizontal rule (`---`), a fenced code block with a language
  (```` ```python ````) or backslash escapes (`\[`, `\#`, ...) was created but reported `unconfirmed`. The body match
  now ignores what UpNote does not keep (rules, fence lines, escaping backslashes). Anything it cannot prove still ends
  as `unconfirmed`, never as a wrong `created` (C-03).

## [0.6.3] - 2026-12-10 (alpha, macOS and Windows)

Preparation for the claude.ai plugin directory.

### Added
- Tool titles and annotations on all tools: the six read tools are `readOnlyHint: true`; `open_note` and
  `open_notebook` are `readOnlyHint: false` (they start or bring forward the UpNote app) but not destructive and
  idempotent; `create_note` is `readOnlyHint: false`, not destructive (it only adds notes). Clients that skip approval
  for read-only tools (e.g. Codex) now ask before opening the app.
- `PRIVACY.md` (what the server reads, where data goes, what it keeps), a vulnerability reporting section in
  `docs/SECURITY.md` (GitHub private vulnerability reporting), usage examples in the README and the plugin README.
- `docs/REVIEWER.md` and a synthetic English sample database (`upnote-mcp-sample-db.sqlite3`, attached to this
  GitHub release) for trying the read tools without real notes.

### Changed
- The plugin pins `uvx upnote-mcp==0.6.3`.

## [0.6.2] - 2026-12-09 (alpha, macOS and Windows)

**Plugin users: updating turns on `create_note`.** Claude Code asks for approval on every call; to turn it off, add
the deny rule `mcp__plugin_upnote-mcp_upnote__create_note`.

### Added
- Self-hosted plugin marketplace `ddooby-upnote` (`.claude-plugin/marketplace.json`):
  `claude plugin marketplace add Ddoobyddooby/upnote-mcp`, then `claude plugin install upnote-mcp@ddooby-upnote`.

### Changed
- `create_note` carries `_meta["anthropic/requiresUserInteraction"] = true`: Claude Code asks on every call, even with
  allow rules or the `acceptEdits`/`auto`/`bypassPermissions` modes, and denies it in `claude -p` and `dontAsk`.
  Other clients may ignore the mark. The mark works in Claude Code 2.1.199 or later; older versions ignore it.
  It also applies to a manual registration with `UPNOTE_MCP_ENABLE_CREATE=1`: from 0.6.2 `create_note` is denied in
  `claude -p` and `dontAsk` there too.
- The plugin pins its server to the matching release (`uvx upnote-mcp==0.6.2` here) instead of `@latest`: it starts offline from the uv cache,
  and a new server release reaches plugin users only through a plugin update. Next to a manual `upnote`
  registration both servers now run; keep one.
- The plugin turns on `create_note` (`UPNOTE_MCP_ENABLE_CREATE=1` in its `.mcp.json`; the server's own default stays
  off). To keep the plugin without it, add the deny rule above; or register the server yourself instead.

## [0.6.1] - 2026-12-09 (alpha, macOS and Windows)

### Added
- `server.json` for the Official MCP Registry (`io.github.Ddoobyddooby/upnote-mcp`, PyPI package, stdio) and the
  `mcp-name` ownership marker in the README (the PyPI description). The release workflow gains a `registry` job
  after the PyPI publish: tag, `server.json` and `pyproject.toml` versions must match, it waits for PyPI to serve the
  version, verifies the pinned `mcp-publisher` v1.8.1 with cosign, logs in with GitHub OIDC and publishes. Manual
  runs never publish. No code change.
- Claude Code plugin (`plugins/upnote-mcp`) that runs `uvx upnote-mcp@latest`; load it with `claude --plugin-dir`.

## [0.6.0] - 2026-12-09 (alpha, macOS and Windows)

### Added
- `open_note(note_id)` opens a note in the UpNote desktop app through the official `openNote` URL (macOS `open`,
  which brings the app to the front and starts it if needed; Windows `os.startfile`). The server first checks
  read-only that the note is one it may show; unknown or protected ids give `not_found` (same as `get_note`) and the
  app is not touched. The result is `requested` (UpNote cannot confirm that it opened). On by default;
  `UPNOTE_MCP_ENABLE_OPEN=0` removes the tool. The database is never written. Verified with the real UpNote app on
  macOS (default space); Windows is unverified.
- `open_notebook(notebook_id)` shows a notebook's note list in the UpNote app through the official `openNotebook`
  URL. The id comes from `list_notebooks`; the server checks read-only that the notebook is visible, and an unknown
  or hidden notebook (locked, under a locked parent, locked or non-allowed space, deleted) gives `notebook_not_found`
  with no app launch. Result `requested`. `UPNOTE_MCP_ENABLE_OPEN=0` removes both open tools. Verified with the real
  UpNote app on macOS (default space, existing notebook); not verified with UpNote closed or on Windows.

### Known limits
- Whether UpNote really opened the note or notebook cannot be confirmed (`status: "requested"`).
- Notes and notebooks in a space other than the default one: behavior is unverified (the app may show the note only if it is
  looking at that space; the result message says so).

## [0.5.0] - 2026-12-08 (alpha, macOS and Windows)

### Added
- `create_note` accepts `notebook_id` or `notebook` (name, exact and case-sensitive; not both) to create the note
  in an existing notebook. The server sends UpNote the notebook's path from the top level and refuses, before
  anything is opened, paths that could reach another notebook or create a new one (`notebook_unaddressable`:
  empty, padded or `/`-containing titles, or a title shared with another undeleted notebook under the same parent,
  hidden ones included). Unknown or hidden ids and unmatched names are `notebook_not_found`; a name shared by several
  visible notebooks is `ambiguous_notebook` with up to 20 candidates (id and path) so the user can choose and call
  again with `notebook_id`. After creating, the new note's notebook is checked: `created`, or the new status
  `misplaced` (the note exists in another notebook; move it in UpNote, do not retry). New error codes
  `notebook_not_found`, `ambiguous_notebook`, `notebook_unaddressable`, `space_uncertain`.

### Fixed
- A Markdown body with lines that are only `<br>` (also `<br/>`, `<br />`) was created by UpNote but reported
  `unconfirmed`; such a line now counts as an empty line when the new note is matched. Conservative: nothing is
  converted when the text has a backtick or `~~~`, and a `<br>` that is not a whole line stays text (those cases may
  still end as `unconfirmed`).

### Safeguards
- Notebook requests are refused before anything is opened with `space_uncertain` when the database shows a space
  besides the default one (the app's current space is not stored anywhere), and with `notebook_unaddressable` when
  the server reads a database other than the app's own default file. Notes without a notebook are not affected.
- The notebook, its path and these checks are decided in the same read that precedes opening the app.
- If notebook rows appear during the call (UpNote created one, or another device synced), the message gets a notice
  with the count only; the status is unchanged and a failed re-read adds nothing.

### Known limits
- Detected, not prevented: a change to the notebooks between the read and UpNote handling the URL can still make
  UpNote create a notebook (see the notice above). Notebook targeting was checked on Windows only.

## [0.4.0] - 2026-12-08 (alpha, macOS and Windows)

### Added
- `search_notes` results now include `matchCount` (matches in the note text, at most 999) and `snippets` (up to
  3 excerpts around text matches, `…` marks a cut end; empty when only the title or summary matched), so
  journal-style notes that hold many dates can be searched by date text. `list_notes` and `get_note` are unchanged.
- Tool descriptions explain that `createdAt`/`updatedAt` are the note's own times and tell the model to search
  the text for a date in several notations and read the snippets before concluding nothing exists.

### Known limits
- A match inside a single character cluster longer than 600 code points (for example a letter followed by hundreds
  of combining marks) is counted but not excerpted; in rare synthetic cases with many such matches, a later normal
  match may also get no snippet. `matchCount` stays correct; use `get_note` to read the text.

## [0.3.0] - 2026-12-07 (alpha, macOS and Windows)

### Added
- `create_note` (off by default; `UPNOTE_MCP_ENABLE_CREATE=1` to enable): asks the UpNote desktop app to create a
  note through its official URL scheme (Windows `os.startfile`, macOS `open -g`). Title (one line), Markdown text
  by default. The note is created uncategorized; choosing a notebook is left to a later version (the URL scheme would
  create a notebook for an unknown title). The result is confirmed by a
  read-only re-read that matches the new note by title and body (UpNote returns no id): `created` with the new id,
  or `unconfirmed` when nothing matches, several notes match, or the text was converted in an unexpected way (no
  automatic retry). Arguments other than `title`, `text` and `markdown` are refused with `invalid_argument`. New error code
  `app_unavailable`. The server still never writes the database.

### Known limits
- The URL cannot choose a space; a note made while UpNote shows another space may be `unconfirmed`.
- Text is limited by the encoded URL length (32,000 characters). Verified on real apps on Windows 11 and macOS; on
  macOS a closed UpNote is started and the note is created.

## [0.2.1] - 2026-12-07 (alpha, macOS and Windows)

### Added
- Windows support. Without `UPNOTE_MCP_DB_PATH` the server reads `%APPDATA%\UpNote\upnote.sqlite3` of the user
  running it (falls back to `~\AppData\Roaming` when `APPDATA` is unset). CI runs on Windows too.

### Known limits on Windows
- Times outside Windows' own time conversion range (around the year 3000 and later) are treated as invalid
  (`null`, never match a filter); macOS allows up to 9999.
- `TZ` with an IANA zone name does not change the server's local time zone; the Windows setting is used.

### Fixed
- Windows: times at the very start of 1970 in zones east of UTC (e.g. UTC+09:00) were rejected as filters,
  missed by date filters, shown as `null`, and a reversed date/time pair was not rejected. Windows now uses
  the system zone through a tzinfo that also handles instants before 1970-01-01T00:00Z (those use the
  zone's offset at the epoch).

## [0.2.0] - 2026-12-06 (alpha, macOS only)

### Added
- Date filters for `search_notes` and `list_notes`: `created_from`, `created_to`, `updated_from`, `updated_to`
  (`YYYY-MM-DD` = local calendar date matched against each note's own local date, or ISO 8601 time with
  optional `Z`/`±HH:MM`; AND-combined with the other conditions; notes without a valid time never match).
  Malformed input, years outside 1970-2100, two dates with `from` after `to` and two times with start not
  before end, and a date/time mix that no instant can satisfy return `invalid_argument`; a date
  that never existed matches nothing.
- `createdAt` on every note item returned by `search_notes` and `list_notes`.

### Changed
- **Response times are no longer UTC.** `createdAt`, `updatedAt` (lists and `get_note`) and `checkedAt` are
  ISO 8601 with milliseconds and the computer's local UTC offset (for example `2024-08-21T09:30:00.000+09:00`)
  instead of a trailing `Z` (a zone offset that is not a whole number of minutes is written as `+00:00`). The
  instant is unchanged; clients that string-compare or parse a fixed `Z` suffix
  must handle offsets. `version` tokens are unchanged.

## [0.1.0] - 2026-12-06 (alpha, macOS only)
First release. Unofficial; not affiliated with UpNote.

### Added
- Six read-only MCP tools over stdio: `search_notes`, `get_note`, `list_notes`, `list_notebooks`, `list_tags`,
  `get_source_status`.
- Read-only access to the UpNote SQLite database (`mode=ro`, `query_only=ON`, fixed parameterized queries); no tool
  writes, accepts a path, or runs SQL.
- Fail-closed access policy: notes in locked notebooks (or under a locked parent), locked/deleted/non-allowed spaces,
  trashed or deleted notes, and notes whose protection state is unknown are not returned by any tool. A protected
  note id and a missing id give the same `not_found`.
- Space allow-list: `UPNOTE_MCP_SPACES` (comma-separated names, exact match) exposes unlocked non-default spaces
  in addition to the default space; `UPNOTE_MCP_DB_PATH` overrides the database path.
- Limits: `limit` default 20 / max 100, query 1-200 characters, note text in chunks of at most 10,000 characters
  (grapheme-aware; `forcedSplit` marks the rare forced cut), preview 300 characters, serialized result at most
  64 KiB. Plain text only (`contentFormat: "plain"`); HTML is never returned.
- Structured error codes: `invalid_argument`, `not_found`, `note_changed`, `response_too_large`, `internal`,
  `source_missing`, `permission_denied`, `schema_unsupported`, `source_corrupt`, `busy`.

### Known limits and unverified areas
- macOS only; Windows/Linux unsupported and untested.
- Behaviour verified against synthetic fixtures and one maintainer-observed UpNote version; other UpNote versions
  may be reported as `schema_unsupported`.
- macOS permission prompts (TCC) for the real UpNote container were not verified; see the install guide.
- Plain text (UpNote's `text`) loses formatting: checkbox state, highlights, table cell merges and whether a section
  is collapsed or expanded. Whether the body inside a collapsed section is included in `text` at all is unverified,
  so such content may be missing from `get_note` and search results.
- Tool calls are synchronous; load and cancellation behaviour were not measured.
- Results reflect the local database at read time; cloud sync completion is not guaranteed.

### Data transfer notice
Everything a tool returns, including note text as written, is sent by your AI CLI to its model provider.
See [SECURITY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/SECURITY.md).

[0.6.3]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.6.3
[0.6.2]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.6.2
[0.6.1]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.6.1
[0.6.0]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.6.0
[0.5.0]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.5.0
[0.4.0]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.4.0
[0.3.0]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.3.0
[0.2.1]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.2.1
[0.2.0]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.2.0
[0.1.0]: https://github.com/Ddoobyddooby/upnote-mcp/releases/tag/v0.1.0
