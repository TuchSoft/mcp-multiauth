# mcp-multiauth — Documentation

`mcp-multiauth` is a small authenticated proxy that unifies multiple accounts of
the same MCP server behind one stdio MCP server, injecting a required `account`
parameter into every tool. Implemented identically in Python and Node.

Maintained by [TuchSoft](https://github.com/TuchSoft) under the MIT license.

## Docs

1) [`index.md`](index.md) — this file.
2) [`architecture.md`](architecture.md) — modules, data flow, lifecycle, and how Python maps to Node.
3) [`configuration.md`](configuration.md) — the full JSON configuration reference.
4) [`authentication.md`](authentication.md) — templating grammar and the `auth` schemes.
5) [`testing.md`](testing.md) — shared scenario IDs, fixtures, and how to run the suites.
6) [`todo.md`](todo.md) — roadmap, bugs, planned features.
