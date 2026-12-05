# Install, register, configure, remove

Verification legend: **[ran]** = executed during T-05 with a synthetic database;
**[help]** = syntax checked in `--help` only, not executed; **[unverified]** = not tested.
Versions used: Claude Code 2.1.337, Codex CLI 0.174.0, uv from Homebrew.

## 1. Requirements
- macOS and the UpNote desktop app (it creates the local database). Windows/Linux: unsupported, unverified.
- Python 3.12+ (uv installs one if needed) and `uv`.

## 2. Get the code
```sh
git clone https://github.com/Ddoobyddooby/upnote-mcp.git upnote-mcp
cd upnote-mcp
uv sync --locked          # [ran]
```
The server command is `uv run --directory <path-to-repo> upnote-mcp`. **[ran]** over stdio with an MCP client
(`initialize`, `tools/list`, `get_source_status`, `list_notes`). Installing from a package index is not
available yet; `uvx --from <path>` is **[unverified]**.

## 3. Register with a CLI
Use the absolute path of the clone. Registration only stores a command line; it does not read your notes.

### Claude Code **[help]**
```sh
claude mcp add upnote -- uv run --directory /absolute/path/to/upnote-mcp upnote-mcp
claude mcp add upnote -s user -e UPNOTE_MCP_SPACES="Work" -- uv run --directory /absolute/path/to/upnote-mcp upnote-mcp
claude mcp list
claude mcp remove upnote            # add -s <scope> if the same name exists in several scopes
```
Scopes (`-s`): `local` (default; this project, private to you), `project` (shared `.mcp.json`; do not
commit personal paths), `user` (all your projects). Claude Code asks before the first tool call unless you
allow `mcp__upnote__*` in your permissions.

### Codex CLI **[help]**
```sh
codex mcp add upnote --env UPNOTE_MCP_SPACES="Work" -- uv run --directory /absolute/path/to/upnote-mcp upnote-mcp
codex mcp list
codex mcp remove upnote
```
Equivalent `~/.codex/config.toml` entry:
```toml
[mcp_servers.upnote]
command = "uv"
args = ["run", "--directory", "/absolute/path/to/upnote-mcp", "upnote-mcp"]
# env = { UPNOTE_MCP_DB_PATH = "...", UPNOTE_MCP_SPACES = "Work" }
```
Codex asks for approval of MCP tool calls. In non-interactive `codex exec` the call fails with
"approval unavailable" unless the server is pre-approved, e.g. `default_tools_approval_mode = "approve"` under
`[mcp_servers.upnote]` (this key was **[ran]** via `-c` override). Only do this if you accept the data flow in
[SECURITY.md](SECURITY.md).

### One-off connection test without touching your CLI settings **[ran]**
Claude Code: put the server in a temporary JSON file and run
```sh
claude -p "Call list_notes with limit 2" --mcp-config /tmp/upnote.json --strict-mcp-config \
  --allowedTools "mcp__upnote__list_notes"
```
with `/tmp/upnote.json` = `{"mcpServers":{"upnote":{"command":"uv","args":["run","--directory","<repo>","upnote-mcp"],
"env":{"UPNOTE_MCP_DB_PATH":"<synthetic.sqlite3>"}}}}`.
Codex: `codex exec -c 'mcp_servers.upnote.command="uv"' -c 'mcp_servers.upnote.args=[...]'
-c 'mcp_servers.upnote.env={UPNOTE_MCP_DB_PATH="..."}' -c 'mcp_servers.upnote.default_tools_approval_mode="approve"' "..."`.
Point `UPNOTE_MCP_DB_PATH` at a synthetic database: whatever a tool returns is sent to the model.

## 4. Configuration (environment variables)
| Variable | Meaning |
|---|---|
| `UPNOTE_MCP_DB_PATH` | Path to the UpNote SQLite file; `~` is expanded. Unset: `~/Library/Containers/com.getupnote.desktop/Data/Library/Application Support/UpNote/upnote.sqlite3`. A missing file is never created. |
| `UPNOTE_MCP_SPACES` | Comma-separated space names that may be exposed **in addition to the default space**, e.g. `Work,Reading list`. Exact, case-sensitive match. Unset: only the default space. |

Space rules: a named space is exposed only if it exists, is not deleted and is **not locked**. If two spaces
share the same name, that name exposes nothing. Locked, deleted, unknown or ambiguous spaces are never exposed.
Tools cannot change either setting.

## 5. macOS permissions
The database lives in UpNote's app container, which macOS protects. The process that needs access is the
terminal (or IDE) that runs the CLI, because the server is its child process.
- Do not grant Full Disk Access just to be safe. Start the CLI, call `get_source_status`, and grant access only if
  you get `permission_denied`. macOS may show a prompt about accessing data from other apps; allow it for your terminal app only if you intend to.
- Where it is granted: System Settings > Privacy & Security (Full Disk Access / Files and Folders / App data).
  To revoke: remove the terminal app there. Exact prompts and which of these panes is sufficient: **[unverified]**
  on a real UpNote container (T-05 used synthetic data only).
- Quit/reopen the terminal after changing permissions.

## 6. Remove
1. `claude mcp remove upnote` and/or `codex mcp remove upnote` (or delete the `[mcp_servers.upnote]` block).
2. Delete the cloned directory (uv's virtual environment is in `.venv` inside it).
3. Revoke any macOS permission you granted to the terminal app.
The server keeps no state and writes nothing to the UpNote database.

## 7. Troubleshooting
| Code | Meaning | What to do |
|---|---|---|
| `source_missing` | Database file not found | Start UpNote once, or set `UPNOTE_MCP_DB_PATH`. |
| `permission_denied` | macOS denied reading the file | See section 5. |
| `schema_unsupported` | Tables/columns differ from the supported UpNote structure | Likely an UpNote update; report the app version. |
| `source_corrupt` | Membership/protection data could not be parsed safely; **everything is blocked** (fail-closed) | Retry after UpNote finishes syncing; report if it persists. |
| `busy` | Database stayed locked after retries | Retry shortly. |
| `note_changed` | The note changed between chunks | Restart from `offset` 0. |
| `not_found` | Missing, deleted or protected note (indistinguishable by design) | Check the id from `list_notes`. |
Results reflect the local database at read time; cloud sync completion is not guaranteed.
If the server does not start, run `uv run --directory <repo> upnote-mcp` in a terminal: it should wait silently
for MCP messages (stdout is reserved for the protocol, logs go to stderr).
