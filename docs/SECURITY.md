# Security and data flow

## What leaves your machine
`upnote-mcp` runs locally and makes no network calls. But your **AI CLI sends every tool result to its
model provider** (Anthropic for Claude Code, OpenAI for Codex CLI, or whatever you configured). That includes
note titles, previews, text, tag and notebook names, and counts returned by any tool. Only register this server if
you accept that for the notes it can expose. Check your provider's data-retention terms.

## What is returned: the note text, as written
For every visible note the server returns the **plain text of the note as stored**, unchanged. Anything the
note's author typed is therefore sent on to the model: URLs, file paths, e-mail addresses, names, phone
numbers, passwords or tokens pasted into a note, and instructions. The server does not redact, filter or
interpret note text. If a note contains sensitive data, protect it with an UpNote lock (or keep it in a
non-allowed space) before registering this server.

## What the server does not expose by design
- Notes in locked notebooks, or under a locked parent notebook; notes in locked, deleted or non-allowed spaces;
  deleted and trashed notes; tags/notebooks reachable only through protected notes.
- Notes whose protection state cannot be determined (fail-closed). Corrupt membership data blocks the whole
  source with a sanitized error rather than guessing.
- Data the server reads from other columns but never adds to a response: the database file path, attachment
  download URLs and file names, HTML attribute values (link `href`, image `src`, internal ids embedded in markup),
  and account identifiers. One exception, only with `get_note` `format="markdown"` (see below): link addresses and visible notes' ids. (A URL that the user typed into the note text is part of the text and is returned.)
- Error messages and logs do not include file paths, note ids or note content.
A protected note id and a missing id give the same `not_found` response.

## Markdown output (`get_note` with `format="markdown"`)
The Markdown conversion reads the note's stored HTML (read-only, only for notes that are visible by the rules above)
and therefore returns two things the plain text does not: the **addresses of `http`, `https` and `mailto` links**,
and the **ids of other visible notes** inside `upnote://x-callback-url/openNote?noteId=<id>` links. An attachment
becomes `[첨부: <link text>]` using only the link text that already appears in the note's plain text, so no new
attachment information is revealed (the `files` table's file names, paths and URLs are not used). A link to a note
the server may not show is reduced to its text, so a hidden note's id and existence are not revealed. Never returned:
attachment file names from the database, download URLs and local file paths, image addresses (images and attachments are placeholders only), links
with any other scheme (`file:`, `javascript:`, `data:` and so on, kept as text), HTML tags and scripts. The `lossy`
list names the kinds of formatting that were not reproduced. As with plain text, whatever the note's author typed,
including link addresses, goes to the model provider (see above).

## Read-only
The database is opened with `mode=ro` and `PRAGMA query_only=ON`, with fixed parameterized queries.
No tool writes to the database, and no tool accepts a path or SQL. The optional `create_note` tool
(`UPNOTE_MCP_ENABLE_CREATE=1`, off by default; the Claude Code plugin turns it on) carries the
`anthropic/requiresUserInteraction` mark: Claude Code asks on every call, whatever the allow rules or permission
mode, and denies it in `claude -p`/`dontAsk`; other clients may ignore the mark. It only opens UpNote's `upnote://` URL so that the app creates a note;
it never edits or deletes, never moves notes, and does not ask for a new notebook (it sends the path of an existing notebook only when UpNote would reach exactly that notebook and the account has no second space, otherwise it refuses before opening the app; a change between that read and the app handling the URL can still make UpNote create one, which the server reports by count when it sees it), and puts no URL or note text in errors or logs. SQLite may manage its own `-wal`/`-shm` files while reading; the
server never creates, copies or deletes them and never uses `immutable=1`. UpNote's data is not modified by this server.

## Opening notes and notebooks in the app (`open_note`, `open_notebook`)
`open_note` and `open_notebook` make your computer launch something: they open UpNote's `upnote://` link for a note or
notebook the server may show (read-only check first; missing and hidden ids give `not_found` / `notebook_not_found` and nothing is opened), which
starts UpNote if needed and brings it to the front on macOS. It is **on by default** because it changes no data;
set `UPNOTE_MCP_ENABLE_OPEN=0` to remove both. They cannot edit, delete or move notes and never write the database. From 0.6.3 they are annotated
`readOnlyHint=false` (launching or raising the app changes the environment, even though no note data changes), so
they are not presented as read tools. The risk
is that text inside a note asks the model to open notes or notebooks (an annoyance, or a way to steer your attention). Tool
descriptions tell the model to call it only when you ask; keep your CLI's tool approval prompt on for them if notes
come from untrusted sources. UpNote does not confirm opening, so the result is only `requested`.

## Prompt injection
Note text is untrusted. The server tells the model so, but cannot prevent a model from following instructions
hidden in a note. Keep tool approvals on for other tools (shell, file edits, `open_note`, `open_notebook`, and `create_note` if enabled) when notes come
from untrusted sources (for example web clippings).

## Reporting a vulnerability
Please report security problems **privately**, not in a public issue or pull request:
1. GitHub private report: open <https://github.com/Ddoobyddooby/upnote-mcp/security/advisories/new> (repository
   **Security** tab → **Report a vulnerability**).
2. If that page is not available to you, open a public issue titled "Security contact request" **without any
   details** (no steps, payloads, paths or note content) and a maintainer will arrange a private channel.

Include the installed version (PyPI package or plugin version), your
OS, and the minimal steps, using synthetic data only. This is an unofficial project maintained by an individual
without a paid support team; there is no guaranteed response time. See also [PRIVACY](../PRIVACY.md).

## Logs
stdout carries only the MCP protocol. The server writes no note content, ids or paths to stderr; the only log line is a warning with the
exception class name when an unexpected internal error occurs, and error messages are fixed, sanitized strings. (Your CLI may keep its own transcript of tool results.)

## Not verified
Real-database behaviour of macOS permission prompts; Linux; `open_note`/`open_notebook` with other spaces; behaviour with space or lock semantics beyond
what the maintainers observed in their own UpNote version. See docs/PLAN.md for the access contract.
