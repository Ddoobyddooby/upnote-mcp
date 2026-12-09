# upnote-mcp Claude Code plugin

A thin Claude Code plugin that runs the same read-only `upnote-mcp` server published on PyPI
(`uvx upnote-mcp@latest`, i.e. always the newest release). It adds no skills, hooks, agents or permission rules;
Claude Code still asks before each tool call unless you allow the tools yourself. Unofficial; not affiliated with
UpNote.

Requirements: [uv](https://docs.astral.sh/uv/) on `PATH` (for `uvx`), the UpNote desktop app on macOS or Windows.
See the main [INSTALL guide](../../docs/INSTALL.md) for permissions, configuration and troubleshooting.

## Install
For now, load it from a clone of this repository for one session:
```sh
claude --plugin-dir /absolute/path/to/upnote-mcp/plugins/upnote-mcp
```
The tools appear as `mcp__plugin_upnote-mcp_upnote__*`. A plugin marketplace for this repository is planned (D-06);
until then there is no `claude plugin install` route.

## If you already registered `upnote` yourself
Claude Code treats servers with the same command and arguments as duplicates and keeps the higher-priority one
(local > project > user > plugin). With a manual `uvx upnote-mcp@latest` registration you keep only your own server
(`mcp__upnote__*`). With any other command line (e.g. `uv run --directory ...` or a pinned version) **both servers
run** and every tool shows up twice. Keep one of them; to use only the plugin, remove the manual entry:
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
