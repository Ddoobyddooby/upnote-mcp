# Install, register, configure, remove

Verification legend: **[ran]** = executed with a synthetic database (T-05 for the source-clone steps, D-03 for the
pinned PyPI start); **[help]** = syntax checked in `--help` only, not executed; **[unverified]** = not tested.
Versions used: T-05 Claude Code 2.1.337, Codex CLI 0.174.0; the command syntax below was re-read in `--help` for
0.5.0 with Claude Code 2.1.339, Codex CLI 0.174.0 and uv 0.13.7 (D-03, 2026-12-08). Everything a tool returns is sent
to the model provider behind your CLI (see [SECURITY.md](SECURITY.md)); register this server only if you accept that.

## 1. Requirements
- macOS or Windows and the UpNote desktop app (it creates the local database). Linux: unsupported, unverified.
  Windows is supported from 0.2.1 and was verified with a real UpNote database read-only on Windows 11 (W-01).
- Python 3.12+ (uv installs one if needed) and `uv`.

## 2. Install
### From PyPI
Published: [upnote-mcp on PyPI](https://pypi.org/project/upnote-mcp/) (current: 0.5.0, Python >=3.12).
```sh
uvx upnote-mcp                                    # latest release; normally started by your CLI, not by hand
uvx --from 'upnote-mcp==0.5.0' upnote-mcp         # pinned to one release (reproducible)
```
Both start a stdio server that waits silently for MCP messages. History: `uvx upnote-mcp==0.1.0` **[ran]** right after
the first publish (clean cache, synthetic database, MCP client over stdio). The pinned 0.5.0 form **[ran]** over
stdio with a synthetic database on macOS (D-03, Python 3.12: `initialize`, `tools/list`, all read tools, error
paths); the Windows run is described in [verification/D-03-windows.md](verification/D-03-windows.md).
Register it as `uvx upnote-mcp` in section 3 (instead of `uv run --directory ... upnote-mcp`).
MCP Registry name: `io.github.Ddoobyddooby/upnote-mcp` (`server.json`; published by the release workflow since 0.6.1).
`pip install upnote-mcp` is the alternative **[ran]** (0.5.0, clean Python 3.12 venv on macOS, `upnote-mcp` entry point answered `initialize`); register the installed `upnote-mcp` command.

### From source
```sh
git clone https://github.com/Ddoobyddooby/upnote-mcp.git upnote-mcp
cd upnote-mcp
uv sync --locked          # [ran]
```
The server command is `uv run --directory <path-to-repo> upnote-mcp`. **[ran]** over stdio with an MCP client
(`initialize`, `tools/list`, `get_source_status`, `list_notes`). `uvx --from <path>` is **[unverified]**.

## 3. Register with a CLI
With the PyPI package use `uvx upnote-mcp` as the command (e.g. `claude mcp add upnote -- uvx upnote-mcp`,
`codex mcp add upnote -- uvx upnote-mcp`; pin a release with `-- uvx --from 'upnote-mcp==0.5.0' upnote-mcp`;
**[help]** for the commands as written; D-03 **[ran]** a `project`-scope registration of the pinned form with a
synthetic database on macOS, listed it and called the tools through `--mcp-config <file> --strict-mcp-config`).
A `-s project` registration shows as "Pending approval" in `claude mcp list` until you approve it in an
interactive Claude Code session in that project; only then is it loaded automatically. The examples below use a source clone, so they need its absolute path.
Registration only stores a command line; it does not read your notes.

### Claude Code **[help]**
```sh
claude mcp add upnote -- uv run --directory /absolute/path/to/upnote-mcp upnote-mcp
claude mcp add upnote -s user -e UPNOTE_MCP_SPACES="Work" -- uv run --directory /absolute/path/to/upnote-mcp upnote-mcp
claude mcp list
claude mcp get upnote
claude mcp remove upnote            # add -s <scope> if the same name exists in several scopes
```
Scopes (`-s`): `local` (default; this project, private to you), `project` (shared `.mcp.json`; do not
commit personal paths), `user` (all your projects). Claude Code asks before tool calls unless you
allow `mcp__upnote__*` in your permissions (in `auto` mode a classifier decides for read tools; `create_note` is
always asked, see section 7).

### Codex CLI **[help]**
```sh
codex mcp add upnote --env UPNOTE_MCP_SPACES="Work" -- uv run --directory /absolute/path/to/upnote-mcp upnote-mcp
codex mcp list
codex mcp get upnote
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
(More on testing with sample data only: [REVIEWER.md](REVIEWER.md).)
Everything a tool returns is sent to the model, so test against a **synthetic** database, never your real one.
Create one from this repository (invented notes only) in a **fresh temporary directory**, and continue only if
that succeeds. Run all blocks in the same shell session, from the repository root:
```sh
REPO="$PWD"
DEMO="$(mktemp -d)" && uv run python -c "import sys; from pathlib import Path; from tests.fixtures.synthetic_db import build_synthetic_db; build_synthetic_db(Path(sys.argv[1]) / 'upnote.sqlite3')" "$DEMO" \
  && uv run python -c "import sqlite3, sys; con = sqlite3.connect('file:' + sys.argv[1] + '/upnote.sqlite3?mode=ro', uri=True); print('synthetic notes:', con.execute('select count(*) from notes').fetchone()[0])" "$DEMO" \
  || { echo "demo database was not created; stop here"; unset DEMO; }
```
Claude Code (temporary config file, only that server, only one tool allowed):
```sh
[ -n "$DEMO" ] && [ -s "$DEMO/upnote.sqlite3" ] && {
cat > "$DEMO/mcp.json" <<JSON
{"mcpServers":{"upnote":{"command":"uv","args":["run","--directory","$REPO","upnote-mcp"],
"env":{"UPNOTE_MCP_DB_PATH":"$DEMO/upnote.sqlite3"}}}}
JSON
claude -p "Call list_notes with limit 2 and report only whether it succeeded." \
  --mcp-config "$DEMO/mcp.json" --strict-mcp-config --allowedTools "mcp__upnote__list_notes" < /dev/null
}
```
Codex CLI (read-only sandbox; `-c` overrides apply to this run only, `~/.codex/config.toml` is untouched):
```sh
[ -n "$DEMO" ] && [ -s "$DEMO/upnote.sqlite3" ] && codex exec -C "$DEMO" --skip-git-repo-check -s read-only \
  -c 'mcp_servers.upnote.command="uv"' \
  -c "mcp_servers.upnote.args=[\"run\",\"--directory\",\"$REPO\",\"upnote-mcp\"]" \
  -c "mcp_servers.upnote.env={UPNOTE_MCP_DB_PATH=\"$DEMO/upnote.sqlite3\"}" \
  -c 'mcp_servers.upnote.default_tools_approval_mode="approve"' \
  "Call list_notes with limit 2 and report only whether it succeeded." < /dev/null
```
Clean up: `rm -rf "$DEMO"`.

`args` must be a TOML array of separate strings, as above. `default_tools_approval_mode="approve"` makes Codex run
**every** tool of this server without asking, i.e. it may read and send every visible note; use it only with a
synthetic database or when you accept that. Without it, `codex exec` reports "approval unavailable". Codex also
loads MCP servers already in your `~/.codex/config.toml` during this run. The blocks do nothing if `$DEMO` is unset
or the database file is missing, so a failed creation never falls through to another path.

### Claude Code plugin **[ran]**
`plugins/upnote-mcp` is a thin plugin that runs a pinned release, `uvx upnote-mcp==0.7.1`, with no
skills, hooks, agents or permission rules. This repository is also its marketplace, `ddooby-upnote`
(unofficial). It is served from `main` on GitHub; a local clone also works as the source:
```sh
claude plugin marketplace add Ddoobyddooby/upnote-mcp      # or the path of a local clone
claude plugin install upnote-mcp@ddooby-upnote               # --scope user (default) | project | local
claude plugin marketplace update ddooby-upnote && claude plugin update upnote-mcp@ddooby-upnote
claude plugin disable upnote-mcp@ddooby-upnote               # enable to turn it back on
claude plugin uninstall upnote-mcp@ddooby-upnote && claude plugin marketplace remove ddooby-upnote
```
**[ran]** with a local clone and with this GitHub repository (a branch before publication) as the source (add, install/update/disable/enable/uninstall/reinstall at `--scope
project`, remove; Windows, Claude Code 2.1.337). The first install downloads the server from PyPI; later starts
use the uv cache, also offline. A new server version arrives only after this repository raises the plugin version
(`plugin.json` and `.mcp.json`) and you run the `marketplace update` and `plugin update` line above. Without an SSH
key for GitHub, the shell `marketplace add` fell back to HTTPS in our check; adding
`https://github.com/Ddoobyddooby/upnote-mcp.git` avoids SSH (the in-session `/plugin` route is unchecked). For a single session
without installing: `claude --plugin-dir /absolute/path/to/upnote-mcp/plugins/upnote-mcp`. Tools
appear as `mcp__plugin_upnote-mcp_upnote__*`. A manual registration (`uvx upnote-mcp`, `uvx upnote-mcp@latest`,
`uv run ...`) has a different command line from the pinned plugin, so both servers run and every tool appears
twice: keep one (e.g. `claude mcp remove upnote -s user`). The plugin **turns on `create_note`** (it sets
`UPNOTE_MCP_ENABLE_CREATE=1`; the server alone keeps it off): it asks UpNote to create a new note and never edits or
deletes. It carries the `anthropic/requiresUserInteraction` mark, so Claude Code asks for approval on every call
(allow rules and the `acceptEdits`/`auto`/`bypassPermissions` modes do not skip it) and denies it in `claude -p` and
`dontAsk`; other clients may ignore the mark. **Updating the plugin from 0.6.1 turns it on.** On Windows (Claude Code 2.1.337) the plugin's value won over
the shell (`UPNOTE_MCP_ENABLE_CREATE=0` there did not remove the tool), while the other `UPNOTE_MCP_*` variables, e.g.
`UPNOTE_MCP_DB_PATH`, still came from the shell that started `claude`. To run without note creation, add the deny
rule `mcp__plugin_upnote-mcp_upnote__create_note` to `permissions.deny` (Claude Code docs; checked with
`--disallowedTools` on a test server only), or uninstall the plugin and register the server yourself (section 7). Details: [plugin README](../plugins/upnote-mcp/README.md).

### Desktop apps: Claude Desktop and ChatGPT Desktop
Local stdio only (macOS and Windows). Web, mobile and remote use are out of scope. **[ran]** means checked on a real
machine by the maintainers (a search from a normal Claude Desktop chat on macOS and on Windows); **[unverified]**
means not checked. The server and the tool contract are the same as for the CLIs.
**Everything a tool returns, including note text, is sent to the model provider of the app you use.** Read
[SECURITY.md](SECURITY.md) first.

Tools: the default set is 8 tools; `create_note` is **not** exposed. It is opt-in (section 7); use it only when you
explicitly ask for a note to be created. The app, not this server, decides whether it asks you first.
- **Claude Desktop only:** add `"env": { "UPNOTE_MCP_ENABLE_CREATE": "1" }` next to `command` and `args` of the
  server entry in `claude_desktop_config.json` (JSON; it does not work in a TOML file).
- **ChatGPT Work (macOS):** set `UPNOTE_MCP_ENABLE_CREATE = "1"` in the server's `env` in `~/.codex/config.toml`, as
  in the Codex CLI example of section 7. That server entry is shared with Codex CLI.
Creating a note **[ran]** from Claude Desktop on Windows and on macOS, and from ChatGPT Work on macOS: the note was
created (`created`, one note, default notebook). **None of these apps asked first**: Claude Desktop ran it without an
approval prompt even with `create_note` set to "Needs approval" in its settings, and ChatGPT Work showed no prompt
either. So do not count on an app's approval setting; turn creation on only if you accept that a request (or text in
a note the model reads) can create a note without asking you.

#### Claude Desktop on macOS **[ran]**
Registering `uvx upnote-mcp` connects and lists the tools, but every tool returns `permission_denied`: Claude Desktop
starts the server without attaching it to the app, so macOS refuses the read of UpNote's data without any prompt
(section 5). So use a dedicated environment from the start:
1. Follow the dedicated-environment steps in section 5 (copy of the interpreter from a uv-managed Python,
   `upnote-mcp` installed into it).
2. Settings > Developer > Edit Config opens `~/Library/Application Support/Claude/claude_desktop_config.json`. Back
   it up first, and change only the `mcpServers` key; leave every other key as it is:
   ```json
   {
     "mcpServers": {
       "upnote": { "command": "/absolute/path/to/<env>/bin/upnote-mcp", "args": [] }
     }
   }
   ```
   `command` is the absolute path of `<env>/bin/upnote-mcp` (home directory spelled out, no `~`).
3. Get the real path of that environment's Python and give Full Disk Access to it (section 5): run
   `<env>/bin/python -c "import os,sys; print(os.path.realpath(sys.executable))"` in a terminal. From the next
   release (not yet released) `<env>/bin/upnote-mcp --diagnose` prints the same path and the steps; releases up
   to 0.7.1 ignore that argument and start the server, so do not use it there. Then quit and reopen Claude Desktop.
4. Check: ask a normal chat to search your notes. The app's settings list the `upnote` tools (8 by default; on
   Windows we found them under Settings > Plugins > upnote). Log: `~/Library/Logs/Claude/mcp-server-upnote.log`.
5. Upgrade with `uv pip install --python <env>/bin/python upnote-mcp==NEW`. The permission stayed after an upgrade
   in our check.

#### Claude Desktop on Windows **[ran]**
No privacy permission step is needed. The configuration file is `%APPDATA%\Claude\claude_desktop_config.json`
(the Microsoft Store install uses the same path; we saw no path virtualization). Back it up and change only `mcpServers`:
```json
{
  "mcpServers": {
    "upnote": { "command": "C:\\path\\from\\where-uvx\\uvx.exe", "args": ["upnote-mcp==X.Y.Z"] }
  }
}
```
- `command` is the **absolute** path that `where uvx` prints: a GUI app may not find `uvx` on its PATH.
- Pin the version in `args` (`upnote-mcp==X.Y.Z`; check the current one on PyPI).
- On a certificate error from `uvx`, add `"env": { "UV_SYSTEM_CERTS": "1" }`.
- Log: `%LOCALAPPDATA%\Claude\Logs\mcp-server-upnote.log`. It does not record individual tool calls.
- Quit and reopen Claude Desktop after editing the file.

#### ChatGPT Desktop
No plugin is provided: a plugin's MCP server was not used for Work tool calls in our check.
- **Normal Chat (macOS and Windows): tools are not exposed** (known upstream issue, openai/codex#38162). Not supported.
- **Work on macOS: works** through the same `~/.codex/config.toml` `[mcp_servers]` entry that Codex CLI uses
  (see "Codex CLI" above; for a macOS permission error use the dedicated environment of section 5 as `command`).
  Search, read (`get_note`), notebook list and open in the app ran as tool calls. Which server answered was judged
  from the running processes; there is no per-call log.
- **Work on Windows: not supported.** The local MCP server did not connect.
- Two different things live in the shared `~/.codex/config.toml`: the server entries (`[mcp_servers.*]`) and the
  plugin on/off state. The Work calls we saw were served by a server entry. A plugin installed for Codex CLI also
  shows up in the ChatGPT app, and turning it off there turns it off in Codex CLI too.
- Whether `create_note` is exposed in ChatGPT follows the `env` of the server entry you registered: without
  `UPNOTE_MCP_ENABLE_CREATE` it stays off. That a plugin which sets `UPNOTE_MCP_ENABLE_CREATE=1` (this
  repository's Claude Code plugin does) could expose the create tool in ChatGPT through the plugin is
  **[unverified]**; check your entries before use. Creating a note from ChatGPT Work through the server entry
  **[ran]** (see above: no approval prompt).

## 4. Configuration (environment variables)
| Variable | Meaning |
|---|---|
| `UPNOTE_MCP_DB_PATH` | Path to the UpNote SQLite file; `~` is expanded. Unset: macOS `~/Library/Containers/com.getupnote.desktop/Data/Library/Application Support/UpNote/upnote.sqlite3`; Windows `%APPDATA%\UpNote\upnote.sqlite3` (`~\AppData\Roaming\...` if `APPDATA` is unset). Always the user running the server; no user name is fixed. A missing file is never created. |
| `UPNOTE_MCP_SPACES` | Comma-separated space names that may be exposed **in addition to the default space**, e.g. `Work,Reading list`. Exact, case-sensitive match. Unset: only the default space. |
| `UPNOTE_MCP_ENABLE_OPEN` | `0` removes the `open_note` and `open_notebook` tools (section 7b). Anything else or unset: both are available. |
| `UPNOTE_MCP_ENABLE_CREATE` | `1` (surrounding whitespace is ignored) adds the `create_note` tool (section 7). Anything else or unset: read-only, no such tool. |

Space rules: a named space is exposed only if it exists, is not deleted and is **not locked**. If two spaces
share the same name, that name exposes nothing. Locked, deleted, unknown or ambiguous spaces are never exposed.
Tools cannot change any setting.

## 5. macOS permissions (Windows notes at the end)
The database lives in UpNote's app container, which macOS protects. The process that needs access is the
terminal (or IDE) that runs the CLI, because the server is its child process.
- Do not grant Full Disk Access just to be safe. Start the CLI, call `get_source_status`, and grant access only if
  you get `permission_denied`. macOS may show a prompt about accessing data from other apps; allow it for your terminal app only if you intend to.
- Where it is granted: System Settings > Privacy & Security (Full Disk Access / Files and Folders / App data).
  The error message for `permission_denied` points here.
- **A client app starts the server (for example a desktop app) on macOS: use a dedicated environment.** Without an
  app of its own, the Python process may be denied without any prompt. Do not grant Full Disk Access to the `uvx`
  cache or to the `uv tool install` environment: both run the shared uv-managed Python, so the permission would
  reach every uv tool that uses it, and it breaks when the Python patch version changes. Instead make a copy of the
  interpreter that only upnote-mcp uses (example paths; adjust the version):
  ```
  "$(uv python find --managed-python 3.12)" -m venv --copies --without-pip ~/.local/share/upnote-mcp-env
  uv pip install --python ~/.local/share/upnote-mcp-env/bin/python upnote-mcp==X.Y.Z
  ~/.local/share/upnote-mcp-env/bin/python -c "import os,sys; print(os.path.realpath(sys.executable))"   # the path to authorize
  ```
  `--managed-python` makes uv pick one of its own managed Pythons. From the next release (not yet released; the
  version is filled in at release time) you can run `<env>/bin/upnote-mcp --diagnose` instead of the `python -c`
  line; it prints the same path and the steps. **Releases up to 0.7.1 do not have `--diagnose`: the argument is
  ignored and the server starts.** Do not run it there.
  Put the absolute path of `<env>/bin/upnote-mcp` (home directory spelled out) in the client's `command`. Grant Full
  Disk Access (+, then Command+Shift+G) only to the Python path printed above for that environment, then
  restart the client app. Upgrade with `uv pip install --python <env>/bin/python upnote-mcp==NEW`; while the Python
  file is unchanged the permission stays. Start from a uv-managed Python because a copy of a system, Homebrew or
  python.org framework Python may hand over to another executable, and then the permission lands on that one.
  `--diagnose` (next release) starts no server and opens no database; it shows the permission steps only when
  the interpreter is a copy inside its own virtual environment, and otherwise tells you to make a dedicated
  environment first. Windows and Linux do not need this.
  To revoke: remove the terminal app there. Exact prompts and which of these panes is sufficient: **[unverified]**
  on a real UpNote container (T-05 used synthetic data only).
- Quit/reopen the terminal after changing permissions.

### Windows
- No permission prompt: `%APPDATA%\UpNote` belongs to your Windows user, so the server (running as you) can read
  it. Run the CLI as the same user that uses UpNote, not as another account or an elevated admin of another user.
- Register with PowerShell the same way: `claude mcp add upnote -s user -- uvx upnote-mcp`. With a custom
  location add `-e UPNOTE_MCP_DB_PATH="D:\path\upnote.sqlite3"`.
- The local time zone is the Windows setting; `TZ` with a zone name such as `Asia/Seoul` is ignored.
- Times outside Windows' own time conversion range (around the year 3000 and later) are shown as `null`
  (fail-closed); real notes never have them.
- Behind a TLS-inspecting proxy `uv`/`uvx` may fail with `invalid peer certificate: UnknownIssuer`; set
  `UV_SYSTEM_CERTS=1` so uv uses the Windows certificate store.

## 6. Remove
1. `claude mcp remove upnote` (add `-s local|project|user` if you registered in several scopes; a `project`
   registration lives in the project's `.mcp.json`) and/or `codex mcp remove upnote` (or delete the
   `[mcp_servers.upnote]` block). Check with `claude mcp list` / `codex mcp list`.
2. Source install: delete the cloned directory (uv's virtual environment is in `.venv` inside it). PyPI via
   `uvx`: nothing else to delete; `uv cache clean upnote-mcp` drops the cached copy **[help]**.
3. Revoke any macOS permission you granted to the terminal app.
The server keeps no state and writes nothing to the UpNote database. Notes made with `create_note` are ordinary
UpNote notes: delete them in the app if you no longer want them.

## 7. Creating notes (optional)
Off by default for the server (the Claude Code plugin turns it on, section 3). Turn it on only if you want the AI
CLI to be able to add notes:
```sh
claude mcp add upnote -s user -e UPNOTE_MCP_ENABLE_CREATE=1 -- uvx upnote-mcp
```
(Codex CLI: `codex mcp add upnote --env UPNOTE_MCP_ENABLE_CREATE=1 -- uvx upnote-mcp` **[help]**, or add
`UPNOTE_MCP_ENABLE_CREATE = "1"` to the server's `env` in `~/.codex/config.toml`. To turn it off again, remove and
re-add the registration without that variable.) Keep the CLI's
tool approval prompt on for `create_note`: a note you read could contain text that asks the model to create notes.
From 0.6.2 `create_note` carries the `anthropic/requiresUserInteraction` mark, so Claude Code (2.1.199 or later) asks on
every call even with allow rules, and denies it in `claude -p` and `dontAsk` mode, also for this manual registration.

How it works: the server opens `upnote://x-callback-url/note/new?...` with the operating system's handler for
UpNote, so the UpNote desktop app must be installed (Windows: `os.startfile`; macOS: `open -g`, without bringing
UpNote to the front). The URL is the same on both; only the command that opens it differs. UpNote does not report
back, so the server then re-reads the database (read-only) for up to 10 seconds:
- `status: "created"` with the new note `id` when exactly one new note with the same title and the same text shows
  up among the readable notes. UpNote returns no id, so the server matches by title and body (ignoring Markdown
  markers and whitespace; links and tables are matched too); notes with the same title but another body are not
  taken for yours; words and their spacing must match, while link targets are not compared (the server does not read
  the note's HTML), so a same-title note whose link text is the same and only the link URL differs, created within
  a few seconds, can be reported as `created`. Other conversions (for example images) may not match and then end as `unconfirmed`.
- `status: "unconfirmed"` when it does not (UpNote closed or slow, the note went to another space since the
  URL cannot choose a space, UpNote converted the text in an unexpected way so it no longer matches, or two
  identical new notes appeared). **Check UpNote before asking again**, or you may get a duplicate. Nothing is retried.
- `status: "misplaced"` (only when a notebook was requested) when exactly one new note was found but it is not in the
  requested notebook. It carries the note `id` and its actual `notebookIds`. It is not an error: the note exists,
  so **move it in UpNote and do not retry**.

Rules, checked before UpNote is opened (`invalid_argument`, nothing created):
- `title`: one line, 1-200 characters. `text`: Markdown by default (`#` headings, lists, `**bold**`, `` `code` ``);
  with `markdown: false` single line breaks collapse into spaces.
- Only `title`, `text`, `markdown`, `notebook_id` and `notebook` are accepted. Any other argument (for example
  `space`) is refused with `invalid_argument` and nothing is created, instead of being silently ignored.
- Notebook (optional, at most one of the two; both together are `invalid_argument`). Without either the note is
  created uncategorized. `notebook_id` is an id from `list_notebooks`. `notebook` is a name, matched exactly
  (case-sensitive, surrounding spaces ignored) against the notebooks the server may show:
  - no match, or an id that does not exist or is hidden: `notebook_not_found` (the two are not told apart);
  - several notebooks with that name (for example `독서` under both `Project` and `Area`): `ambiguous_notebook`
    lists up to 20 candidates (`id` and path). Nothing is created; let the user choose, then call again with `notebook_id`;
  - Notes are never moved and no notebook is asked for by name or id alone, but UpNote's URL takes a *path* from the
    top level (`Project/독서`) and creates every step it cannot find, so the server checks first and refuses
    (`notebook_unaddressable`, nothing created) when the path could reach another notebook or create a new one:
    its path steps are empty, padded with spaces, contain `/` or control characters, or share their title (ignoring
    case) with another undeleted notebook under the same parent (hidden notebooks and other spaces included).
    It is also refused when the server reads a database other than the UpNote app's own default file
    (`UPNOTE_MCP_DB_PATH` set to another file). The message does not reveal hidden notebooks. Create the note without
    a notebook and move it in UpNote instead.
  - `space_uncertain` (nothing created): the database shows a space besides the default one (any undeleted space, or a
    notebook that belongs to one). The app's current space is not stored anywhere, so the path could be resolved in
    the wrong space. Notes without a notebook are not affected. The notebook, its path and this check are all decided
    in the same read just before the app is opened.
  - After creating, the server checks the new note's notebook: `created` when it is in the requested one,
    `misplaced` when it is somewhere else.
  - Remaining risk, detected but not prevented: if the notebooks change between that read and the app handling the
    URL (another device syncing, a rename), UpNote may create a notebook. The server re-reads after the result and, when
    notebook rows appeared during the call, adds "UpNote created N new notebook(s) during this call ..." to the
    message (no names); the status is unchanged. Delete such notebooks in UpNote if unwanted. If that re-read fails,
    nothing is added.
- Length: the encoded URL may be at most 32,000 characters (a Windows limit): about 30,000 ASCII characters or
  3,500 Korean characters of text.

Editing, deleting, moving notes and creating notebooks are not supported. Verified with a real UpNote app on
Windows 11 and on macOS (C-01, user-run on macOS: Markdown, tables, refused notebook request); notebook targeting (C-02) was checked on Windows 11 and on macOS (by notebook id, into a nested notebook whose name also exists under another parent). On macOS a running UpNote
stays in the background; if UpNote is not running, it starts and the note is created.

Body matching treats a line that is only `<br>` (also `<br/>`, `<br />`, any case, no leading space) in Markdown text as an empty line, as UpNote stores it. Only that: if the text has a backtick or `~~~` anywhere nothing is converted, and a `<br>` in the middle of a line, indented or escaped stays text. Whatever this misses ends as `unconfirmed`, never as a wrong `created`.

### Copying a template note (`template_note_id`, from 0.7.1)
`create_note(title, template_note_id=...)` creates a note with the formatting of an existing note, for templates
such as a reading-note form. Give the template's id (from `search_notes` or `list_notes`) and a new `title`; the
note goes to the same places as before (`notebook_id`/`notebook`, or uncategorized) and is confirmed the same way.
- The server reads the template's stored HTML itself and never shows it to the model, and the model cannot send
  HTML. It keeps an allow-list and passes the result to UpNote: headings (`h3`-`h5`, and `h2` after the first
  block), alignment, collapsible sections, text colour and highlight (UpNote's `shine-` classes), lists including
  empty items, checklists, placeholders, tables with column widths, code blocks, quotes and rules.
- Removed: the template's first `h2` (its title; the new `title` replaces it), images, hidden elements,
  `script`/`style` and any other markup. Links keep their address only for `http`, `https`, `mailto` and notes the
  server may show; other links (attachments, `javascript:`, `data:`, `file:`, hidden or locked notes) keep only
  their text.
- `text` cannot be combined with `template_note_id` (`invalid_argument`); filling the template with content is not
  supported. `markdown` is ignored. A missing, hidden or locked template gives `not_found` and the app is not
  touched; a template without a formatted body gives `invalid_argument`, and one that cannot be cleaned (too large or
  too deeply nested) gives `conversion_failed`; in both cases nothing is created. The 32,000-character URL limit above
  applies to the cleaned HTML, which reaches it sooner than plain text (`invalid_argument`).
- `created` compares the template's plain text after its title line with the new note's, ignoring how many empty
  lines there are (UpNote stores them differently), and checks that the new note's stored HTML keeps the formatting
  (the same tags, `shine-` classes and alignments in the same order after cleaning; the title, wrapper `<div>`,
  column widths and line breaks the app adds do not count, so a lost column width is not detected). A note with the same words but without the formatting, or without stored HTML,
  is not taken as the result. Anything else ends as `unconfirmed`.
- Limit: UpNote does not document that its `note/new` link accepts HTML. This was observed with the UpNote app on
  Windows and macOS (2026-12-11): the HTML was stored as sent, inside one `<div>` under the new title. An app update
  could change that; the result would then most likely be plain text or `unconfirmed`.

## 7b. Opening a note or notebook in UpNote
`open_note(note_id)` shows one note and `open_notebook(notebook_id)` shows one notebook's note list in the UpNote
desktop app. **Both are on by default**; turn them off together if you do not want an AI CLI to be able to bring
UpNote to the front:
```sh
claude mcp add upnote -s user -e UPNOTE_MCP_ENABLE_OPEN=0 -- uvx upnote-mcp
codex mcp add upnote --env UPNOTE_MCP_ENABLE_OPEN=0 -- uvx upnote-mcp
```
(Codex: or `env = { UPNOTE_MCP_ENABLE_OPEN = "0" }` in the server's `~/.codex/config.toml` entry. Syntax **[help]**.)
With `UPNOTE_MCP_ENABLE_OPEN=0` neither tool is listed. This setting is independent of `UPNOTE_MCP_ENABLE_CREATE`.

How it works: the server first checks, read-only, that the note exists and is one it may show (same rule as
`get_note`). Only then it opens UpNote's official `upnote://x-callback-url/openNote?noteId=<id>` with the operating
system's handler (Windows: `os.startfile`; macOS: `open`, which **brings the app to the front** and starts it if it
is not running). Ask for it in plain words, e.g. "open that note in UpNote". The tool is meant to be called only
when you ask; note text must not trigger it.
- `status: "requested"` with the note `id` and `title`: the URL was handed to the system. UpNote reports nothing
  back, so whether the app really opened the note cannot be confirmed.
- A missing id, or a locked, protected, trashed, deleted or non-allowed-space note: `not_found` (identical to
  `get_note`), and the app is **not** touched. (The app itself would only come to the front for an unknown id.)
- `app_unavailable`: the system could not open the URL (UpNote not installed, or the launch failed). `invalid_argument`:
  only `note_id` (1-128 characters, as for `get_note`) is accepted; any other argument is refused.
- Limit (unverified): for a note in a space other than the default one the app may show the note only if it is
  looking at that space; the result message says so. Behavior with other spaces was not tested.
- Nothing is written to the database. Verification: macOS with the real UpNote app **[ran]** (maintainer proof of
  concept, 2026-12-08, default space only: existing id opens the note, an unknown id only brings the app forward, app
  not running starts it and opens the note); Windows 11 with the real UpNote app **[ran]** (2026-12-09, default space:
  existing id opens the note and brings the app to the front; an unknown id gives `not_found` and the app is not touched).

`open_notebook(notebook_id)`: the id is one from `list_notebooks`. The server checks read-only that the notebook is
one it may show (same visibility as `list_notebooks`), then opens `upnote://x-callback-url/openNotebook?notebookId=<id>`
the same way as `open_note`, so the app shows that notebook's notes. Ask for it in plain words, e.g. "show my Project
notebook in UpNote"; it is meant to be called only when you ask.
- `status: "requested"` with the notebook `id` and `title`; whether the app really showed it cannot be confirmed.
- An unknown notebook, or one that is locked, under a locked parent, in a locked or non-allowed space, or deleted:
  `notebook_not_found` (always the same answer, so existence and locking are not revealed), and the app is **not**
  touched. `invalid_argument`: only `notebook_id` is accepted. `app_unavailable`: the system could not open the URL.
- It opens an existing notebook only; it cannot create, rename or select notebooks by name, and nothing is written
  to the database. Notebooks in a space other than the default one: unverified (as for notes).
- Verification: macOS with the real UpNote app **[ran]** (maintainer proof of concept, 2026-12-08, default space,
  existing notebook id shows its note list; with UpNote not running the app starts and shows it, checked by the user).
  Windows 11 with the real UpNote app **[ran]** (2026-12-09, default space: running and not running, the app shows
  the notebook's note list; an unknown id gives `notebook_not_found` and the app is not touched).

## 8. Troubleshooting
| Code | Meaning | What to do |
|---|---|---|
| `source_missing` | Database file not found | Start UpNote once, or set `UPNOTE_MCP_DB_PATH`. |
| `permission_denied` | The OS denied reading the file | macOS: see section 5; if a client app starts the server, use the dedicated environment there and give Full Disk Access only to its Python (path from `<env>/bin/python -c "import os,sys; print(os.path.realpath(sys.executable))"`, or `upnote-mcp --diagnose` from the next release). Windows: run as the user who owns the UpNote data. |
| Desktop app: tools fail with `permission_denied` (macOS) | The app starts the server without an app of its own, so macOS denies the read silently | Dedicated environment and Full Disk Access for its Python (section 5). |
| Desktop app: server does not start, `uvx` not found | A GUI app has no shell PATH | Use the absolute path of `uvx` (Windows: `where uvx`) or of `<env>/bin/upnote-mcp` in `command`. |
| Desktop app: certificate error while fetching the package | The system certificate store is not used | Add `"env": { "UV_SYSTEM_CERTS": "1" }`. |
| ChatGPT shows no upnote tools | Normal Chat does not expose local tools; Windows Work is unsupported | Use Work on macOS with the `config.toml` entry; check the OS and mode. |
| `schema_unsupported` | Tables/columns differ from the supported UpNote structure | Likely an UpNote update; report the app version. |
| `source_corrupt` | Membership/protection data could not be parsed safely; **everything is blocked** (fail-closed) | Retry after UpNote finishes syncing; report if it persists. |
| `busy` | Database stayed locked after retries | Retry shortly. |
| `note_changed` | The note changed between chunks | Restart from `offset` 0. |
| `not_found` | Missing, deleted or protected note (indistinguishable by design; also for `open_note`, which then does not touch the app) | Check the id from `list_notes`. |
| `invalid_argument` | A parameter is out of range or malformed, e.g. a date | Dates: `YYYY-MM-DD` or ISO 8601 `YYYY-MM-DDTHH:MM[:SS[.fff]]` with optional `Z`/`±HH:MM`. |
| `response_too_large` | The result would exceed the 64 KiB limit | Lower `limit` or read the note in smaller chunks. |
| `internal` | Unexpected server error (details are not exposed) | Retry; if it persists, report the steps without note content. |
| `app_unavailable` | `create_note` or `open_note` could not open the UpNote app | Install or start UpNote, then ask again (`create_note`: check UpNote first, see section 7 about duplicates). |
| `conversion_failed` | `get_note` with `format="markdown"`: the note could not be converted (too large or too deeply nested); `create_note` with `template_note_id`: the template could not be cleaned (same reasons), nothing was created. Nothing about the content is reported | `get_note`: read it with `format="plain"`. `create_note`: use a smaller or simpler template. |
| `notebook_not_found` | `create_note` or `open_notebook`: no readable notebook with that name or id (`open_notebook` then does not touch the app) | Use an id from `list_notebooks`. |
| `ambiguous_notebook` | `create_note`: several notebooks share that name | Choose one from the candidates and call again with `notebook_id`. |
| `notebook_unaddressable` | `create_note`: the notebook cannot be reached safely by path | Create without a notebook and move the note in UpNote (section 7). |
| `space_uncertain` | `create_note` with a notebook while another space exists | Create without a notebook and move the note in UpNote (section 7). |
Results reflect the local database at read time; cloud sync completion is not guaranteed.
`uvx` not found (`command not found` / `is not recognized`): install [uv](https://docs.astral.sh/uv/), open a new
terminal, and check `uvx --version`. If the CLI still cannot start the server, register the absolute path of `uvx`
(macOS/Linux `which uvx`; Windows PowerShell `(Get-Command uvx).Source`) instead of the bare name.
If the server does not start, run `uv run --directory <repo> upnote-mcp` in a terminal: it should wait silently
for MCP messages (stdout is reserved for the protocol, logs go to stderr).

## 9. Date filters and time zone
`search_notes` and `list_notes` accept `created_from`, `created_to`, `updated_from`, `updated_to`
(all optional, AND-combined). Try in Claude Code or Codex CLI:

- "List my notes created on 2024-08-21." (the model sets `created_from` and `created_to` to that date)
- "What notes did I edit between 2024-08-01 and 2024-08-07?"
- "What did I do on 2024-08-21?" (the model may use a created/updated filter and, separately, a text search for the date without date filters)

Rules: `YYYY-MM-DD` is a local calendar date (a note matches when its own local date is on or after `*_from`,
on or before `*_to`); an ISO 8601 time may end with `Z` or `±HH:MM`. Without a suffix the **server computer's
local time zone** is used (the system setting, or on macOS the `TZ` environment variable of the server process). Both
ends are inclusive. Response times (`createdAt`, `updatedAt`, `checkedAt`) carry the same local UTC offset, so
the model can read them as your local time; if a zone's offset is not a whole number of minutes (e.g.
Africa/Monrovia before 1972) the time is written in UTC instead, which can show a different calendar date
than the filter used.

- Date bounds follow the calendar, so days of 23, 23.5, 24.5 or 25 hours and clock changes at midnight work.
  A date that never existed in your zone (Apia, 2011-12-30) matches nothing and is not an error.
- The daylight-saving rule below applies **only to a local time without an offset**: a time that does not exist
  is read with the offset before the jump, and one that occurs twice means its first occurrence (add `±HH:MM`
  to pick the other).
- `invalid_argument` for a reversed pair: two dates with `from` after `to`; two times with start not before end;
  a date `from` with a time `to` that is earlier than every possible local midnight of that date; a time `from`
  later than every possible end of a date `to` (judged generously around midnight clock changes, so a range that
  some note could satisfy is never rejected). Other date/time mixes are simply applied together (AND) and may return nothing.

### Journal-style notes ("What did I do on 2024-08-21?")
The date filters compare when a note was created or last edited. If you write one note per month and add a
section for each day, that note is only found by date when it was created or edited that day. Ask in natural
language, for example "2024년 8월 21일에 뭐 했지?" or "What did I do on August 21, 2024?": the tool descriptions
tell the model to search the note text for the date in several notations, without date filters, (`2024-08-21`, `2024.08.21`,
`2024.8.21`, `24.08.21`, `8월 21일`, `08/21`, `Aug 21`), read the `snippets` returned by `search_notes` (up to 3
short excerpts around each match, `…` marks a cut end) and open the note with `get_note` only when needed. An
empty date-filter result alone is not an answer. Titles and summaries are searched too, but only matches in the
note text produce snippets and count in `matchCount`.
