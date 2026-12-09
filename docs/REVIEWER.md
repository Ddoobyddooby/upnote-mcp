# Trying upnote-mcp without your real notes

For reviewers and anyone who wants to test with sample data only. Everything a tool returns is sent to the model
provider behind your client, so do not point the server at a database that holds real or private notes.

## What the server needs
The server reads the local database file that the **UpNote desktop app** writes (macOS or Windows). There is no demo
mode, no test account and no sample data inside the package; the server cannot read UpNote's cloud. Two ways to get
sample data:

### A. Sample notes in the UpNote desktop app (simplest)
1. Install the UpNote desktop app and sign in with an account you use only for testing (or any account whose notes
   you are happy to expose to a model).
2. Create a few invented notes: at least one in a notebook, one without a notebook, one with a date such as
   `2024-08-21` in its text, and (to see protection) one in a notebook you lock. Locked notebooks must not appear.
3. Let the app finish saving. The server finds the database automatically (path in [INSTALL](INSTALL.md), section 4);
   on macOS the terminal that runs the client may need permission to read the app's data (INSTALL, section 5).
4. Register the server (INSTALL, section 3, or the Claude Code plugin) and run the examples below.

### B. Another database file through `UPNOTE_MCP_DB_PATH`
Set `UPNOTE_MCP_DB_PATH` to the absolute path of a UpNote-format SQLite file that you may use (a copy of a test
account's database, for instance; a copy contains the same data as the original). The file is opened read-only and is
never created. Without a clone of this repository there is no builder for such a file. With a clone, developers can
generate an invented database from the test fixtures, which are **not** part of the PyPI package; INSTALL section 3
("One-off connection test") has the exact commands and the Claude Code and Codex CLI invocations that use it.

## A short walkthrough
Use these in order; each names the tools the model should call.
1. "Show the connection status of my UpNote server." → `get_source_status` (connected, schema ok, count only).
2. "List my notebooks and tags." → `list_notebooks`, `list_tags` (locked notebooks absent).
3. "Search my notes for `2024-08-21`." → `search_notes` (snippets around the match).
4. "Read the note about <one of your sample titles>." → `search_notes` then `get_note`.
5. "Which notes did I create on 2024-08-21?" → `list_notes` with `created_from`/`created_to`.
6. "Open that notebook in UpNote." → `open_notebook` (the app comes to the front; `requested` only).
7. Optional, only where `create_note` is enabled (the Claude Code plugin turns it on; otherwise
   `UPNOTE_MCP_ENABLE_CREATE=1`): "Create a note titled 'Sample' with the text 'hello' in my '<notebook>' notebook."
   Claude Code asks for approval on every `create_note` call (2.1.199 or later). The note is created by the app;
   delete it in UpNote afterwards. Without a notebook it is created uncategorized.

## Not available
No hosted service, no demo account, no mock server. Behavior with several UpNote spaces and on Windows is described in
[INSTALL](INSTALL.md) and [SECURITY](SECURITY.md) with what was and was not verified. Issues:
<https://github.com/Ddoobyddooby/upnote-mcp/issues>.
