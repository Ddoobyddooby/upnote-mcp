# Trying upnote-mcp without your real notes

For reviewers and anyone who wants to test with sample data only. Everything a tool returns is sent to the model
provider behind your client, so do not point the server at a database that holds real or private notes.

## What the server needs
The server reads the local database file that the **UpNote desktop app** writes (macOS or Windows). There is no demo
mode, no test account and no hosted service, and the server cannot read UpNote's cloud. Sample data comes in two ways:

### 1. Sample database file (read tools; recommended)
From release **0.6.3** the GitHub Release carries a synthetic sample database as an attached asset,
`upnote-mcp-sample-db.sqlite3` (releases page: <https://github.com/Ddoobyddooby/upnote-mcp/releases>). It is invented
data generated from the repository's test fixtures, not a real account. It is not available for releases before
0.6.3 and is not part of the PyPI package.
1. Download the asset to a folder of your choice (not into UpNote's data folder).
2. Point the server at it with the absolute path, for example (Claude Code):
   `claude mcp add upnote -e UPNOTE_MCP_DB_PATH=/path/to/upnote-mcp-sample-db.sqlite3 -- uvx upnote-mcp`
   or set `UPNOTE_MCP_DB_PATH` for the Codex entry (INSTALL, section 3), or, with the plugin, start `claude` from a
   shell where `UPNOTE_MCP_DB_PATH` is set (the plugin server reads it from that shell; see the plugin README). The file is opened read-only and is never created or modified.
3. Run the read-only walkthrough below (steps 1-5). **Only the read tools work with this file.** `open_note`,
   `open_notebook` and `create_note` hand a link to the UpNote desktop app, which does not know this file's notes,
   so they need method 2.

### 2. Sample notes in the UpNote desktop app (for `open_*` and `create_note`)
1. Install the UpNote desktop app and sign in with an account you use only for testing.
2. Create a few invented notes: one in a notebook, one without, one containing a date such as `2024-08-21`, and one in
   a notebook you lock (locked notebooks must not appear in results).
3. Let the app save. The server finds the database automatically (INSTALL, sections 4 and 5; on macOS the terminal
   may need permission to read the app's data). Register the server (INSTALL, section 3, or the plugin).

With a clone of the repository, developers can also generate a synthetic file themselves; see INSTALL section 3
("One-off connection test"). Never point `UPNOTE_MCP_DB_PATH` at a database with real notes you do not want a model to see.

## A short walkthrough
Use these in order; each names the tools the model should call.
1. "Show the connection status of my UpNote server." → `get_source_status` (connected, schema ok, count only).
2. "List my notebooks and tags." → `list_notebooks`, `list_tags` (locked notebooks absent).
3. "Search my notes for `2024-08-21`." → `search_notes` (snippets around the match).
4. "Read the note about <one of your sample titles>." → `search_notes` then `get_note`.
5. "Which notes did I create on 2024-08-21?" → `list_notes` with `created_from`/`created_to`.
6. "Open that notebook in UpNote." → `open_notebook` (method 2 only; the app comes to the front; `requested` only).
7. Optional, method 2 only and only where `create_note` is enabled (the Claude Code plugin turns it on; otherwise
   `UPNOTE_MCP_ENABLE_CREATE=1`): "Create a note titled 'Sample' with the text 'hello' in my '<notebook>' notebook."
   Claude Code asks for approval on every `create_note` call (2.1.199 or later). The note is created by the app;
   delete it in UpNote afterwards. Without a notebook it is created uncategorized.

## Not available
No hosted service, no demo account, no mock server. Behavior with several UpNote spaces and on Windows is described in
[INSTALL](INSTALL.md) and [SECURITY](SECURITY.md) with what was and was not verified. Issues:
<https://github.com/Ddoobyddooby/upnote-mcp/issues>.
