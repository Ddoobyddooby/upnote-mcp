# upnote-mcp Claude Code plugin

A thin Claude Code plugin that runs the same read-only `upnote-mcp` server published on PyPI
at a pinned version (`uvx upnote-mcp==0.6.1`). It adds no skills, hooks, agents or permission rules;
Claude Code still asks before each tool call unless you allow the tools yourself. Unofficial; not affiliated with
UpNote.

Requirements: [uv](https://docs.astral.sh/uv/) on `PATH` (for `uvx`), the UpNote desktop app on macOS or Windows.
See the main [INSTALL guide](../../docs/INSTALL.md) for permissions, configuration and troubleshooting.

## Install
The repository is also the plugin's marketplace, `ddooby-upnote` (unofficial). It is available from GitHub once the
marketplace change is merged into `main`; before that, give the path of a local clone instead of
`Ddoobyddooby/upnote-mcp`.
```sh
claude plugin marketplace add Ddoobyddooby/upnote-mcp
claude plugin install upnote-mcp@ddooby-upnote
```
Inside a Claude Code session: `/plugin install upnote-mcp --marketplace Ddoobyddooby/upnote-mcp`.
Without an SSH key for GitHub, the shell command above fell back to HTTPS by itself in our check; adding
`https://github.com/Ddoobyddooby/upnote-mcp.git` avoids SSH altogether. The `/plugin` route inside a session is
unchecked here.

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
The plugin sets no environment variables. In our Windows check (Claude Code 2.1.337) the server read
`UPNOTE_MCP_DB_PATH` from the shell that started `claude`; the `UPNOTE_MCP_*` variables are listed in the INSTALL
guide, section 4.

## Creating notes stays off
The plugin does not turn on `create_note` (default: off). If you want it, register the server yourself with
`UPNOTE_MCP_ENABLE_CREATE=1` (INSTALL guide, section 7) instead of using the plugin.

## Read-only
The server only reads the local UpNote database; it never writes to it. Everything a tool returns is sent to the
model, so limit spaces with `UPNOTE_MCP_SPACES` if needed.
