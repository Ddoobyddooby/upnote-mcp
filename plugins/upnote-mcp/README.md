# upnote-mcp Claude Code plugin

A thin Claude Code plugin that runs the `upnote-mcp` server published on PyPI at a pinned version
(`uvx upnote-mcp==0.7.0`), **with note creation (`create_note`) turned on**. The server never writes the UpNote
database; new notes are created by the UpNote app. The plugin adds no skills, hooks, agents or permission rules;
Claude Code asks before each tool call unless you allow the tools yourself (in `auto` mode a classifier decides for the
read tools), and always for `create_note`.
Unofficial; not affiliated with UpNote.

Requirements: [uv](https://docs.astral.sh/uv/) on `PATH` (for `uvx`), the UpNote desktop app on macOS or Windows.
See the main [INSTALL guide](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/INSTALL.md) for permissions, configuration and troubleshooting.

## Examples
Example prompts (use your own note titles; nothing below is real data):
- "Search my UpNote notes for 'meeting notes' and show where it appears." (`search_notes`, snippets)
- "Read my note about the weekly plan and summarize it." (`search_notes`, then `get_note`)
- "Which notes did I edit last week?" or "What did I do on 2024-08-21?" (`list_notes` date filters, `search_notes`)
- "List my notebooks, then show the notes in 'Projects'." (`list_notebooks`, `list_notes`)
- "Open my 'Projects' notebook in UpNote." (`open_notebook`; the app comes to the front)
- "Create a note 'Reading list' with these three books in my 'Books' notebook." (`create_note`; on with this plugin, and Claude Code asks for approval each time)
- "Make a new note 'Book: Example' from my reading-note template." (unreleased: `create_note` with
  `template_note_id`; keeps alignment, sections and tables, drops images; see INSTALL section 7)

## Privacy and support
Unofficial. What is read and where notes can go: [PRIVACY](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/PRIVACY.md) (the server makes no network calls;
tool results go to your Claude model provider). Questions and bugs: [GitHub Issues](https://github.com/Ddoobyddooby/upnote-mcp/issues).
Security problems: [report privately](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/SECURITY.md#reporting-a-vulnerability). Testing with sample notes only:
[REVIEWER](https://github.com/Ddoobyddooby/upnote-mcp/blob/main/docs/REVIEWER.md).

## Install
The repository is also the plugin's marketplace, `ddooby-upnote` (unofficial), served from `main` on GitHub. The
path of a local clone also works instead of `Ddoobyddooby/upnote-mcp`.
```sh
claude plugin marketplace add Ddoobyddooby/upnote-mcp
claude plugin install upnote-mcp@ddooby-upnote
```
Inside a Claude Code session: `/plugin install upnote-mcp --marketplace Ddoobyddooby/upnote-mcp`.
Without an SSH key for GitHub, the shell command above fell back to HTTPS by itself in our check; adding
`https://github.com/Ddoobyddooby/upnote-mcp.git` avoids SSH altogether. The `/plugin` route inside a session is
unchecked here.

**Updating from 0.6.1 turns on `create_note`.** Claude Code then asks for approval on every call; to turn it off,
add the deny rule below ("Creating notes is on").

The first install downloads the server from PyPI; after that the pinned version starts from the uv cache, also
offline. A new server version arrives only when this repository raises the plugin version (`plugin.json` and
`.mcp.json`) and you run `claude plugin marketplace update ddooby-upnote`, then
`claude plugin update upnote-mcp@ddooby-upnote`. Remove with `claude plugin uninstall upnote-mcp@ddooby-upnote`
and `claude plugin marketplace remove ddooby-upnote`. To try it for one session without installing:
`claude --plugin-dir /absolute/path/to/upnote-mcp/plugins/upnote-mcp`.
The tools appear as `mcp__plugin_upnote-mcp_upnote__*`.

## If you already registered `upnote` yourself
A manual registration (`uvx upnote-mcp`, `uvx upnote-mcp@latest`, `uv run --directory ...`) has a different
command line from the plugin's pinned one, so **both servers run** and every tool shows up twice
(`mcp__upnote__*` and `mcp__plugin_upnote-mcp_upnote__*`). Keep one of them; to use only the plugin, remove the
manual entry:
```sh
claude mcp remove upnote -s user    # or the scope you used: local / project
```

## Configuration
The plugin sets one environment variable, `UPNOTE_MCP_ENABLE_CREATE=1`. In our Windows check (Claude Code 2.1.337)
the server still read the other `UPNOTE_MCP_*` variables, e.g. `UPNOTE_MCP_DB_PATH`, from the shell that started
`claude`; they are listed in the INSTALL guide, section 4.

## Creating notes is on
The plugin turns on `create_note` (the server alone keeps it off). It asks the UpNote app to create a new note; it
never edits or deletes notes. `create_note` carries the `anthropic/requiresUserInteraction` mark, so Claude Code asks for your approval on
**every** call: allow rules and the `acceptEdits`, `auto` and `bypassPermissions` modes do not skip it, and there is
no "don't ask again". This needs Claude Code 2.1.199 or later; older versions ignore the mark. Read the title and text shown in the prompt before you answer: the default choice is Yes, so a single Enter approves. In `claude -p` and the `dontAsk` mode the call is denied. Other clients (e.g. Codex CLI) may
ignore the mark and follow their own approval settings.

The plugin's `UPNOTE_MCP_ENABLE_CREATE=1` wins over the shell (a shell `UPNOTE_MCP_ENABLE_CREATE=0` did not remove
the tool in our check). To turn note creation off and keep the plugin, add a deny rule for
`mcp__plugin_upnote-mcp_upnote__create_note` to `permissions.deny` in your settings; the tool then disappears from
Claude's tool list (from the Claude Code permissions docs; we checked the same rule on a test server with
`--disallowedTools`, not on this plugin). Or uninstall the plugin and register the server yourself without
`UPNOTE_MCP_ENABLE_CREATE` (INSTALL guide, sections 3 and 7).

## The database is never written
The server only reads the local UpNote database and never writes to it; `create_note` asks the UpNote app to create
the note. Everything a tool returns is sent to the
model, so limit spaces with `UPNOTE_MCP_SPACES` if needed.
