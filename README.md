# mcp-multiauth

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](python/)
[![Node 20+](https://img.shields.io/badge/node-20%2B-339933.svg)](node/)
[![MCP stdio](https://img.shields.io/badge/MCP-stdio-6E56CF.svg)](https://modelcontextprotocol.io)
[![GitHub stars](https://img.shields.io/github/stars/TuchSoft/mcp-multiauth?style=social)](https://github.com/TuchSoft/mcp-multiauth)

**Unify multiple accounts of the same MCP server behind a single stdio MCP server.**

Maintained by [TuchSoft](https://github.com/TuchSoft).

Many MCP servers are single-tenant: one process speaks to one account, because
credentials are baked into the process (an env var, a header, a token). If you
have two n8n instances, three Brevo accounts, or a work and a personal Google
Workspace, you cannot reach them through one MCP server.

`mcp-multiauth` is a tiny **authenticated proxy** that fixes this. It connects to
N accounts of the same upstream server and exposes **one unified toolset**, with
a required `account` parameter injected into every tool. Calls are routed to the
right account and authenticated internally.

```
MCP host (stdio) ──► mcp-multiauth ──► account A upstream  (stdio | SSE | streamable HTTP)
   one server,            (router)   ──► account B upstream
   one toolset,                      ──► account C upstream
   + `account` param
```

It assumes the accounts expose the **same tools** — the only thing that differs
is how you authenticate. It does not re-implement any upstream tool logic; the
real server stays the source of truth.

## Features

1) One toolset, N accounts — no tool duplication, so host tool-routing/embeddings keep working.
2) All upstream transports: `stdio`, `sse`, `streamable-http` (downstream is always stdio).
3) Precise authentication: per-account templating over env vars, headers, query params, cookies, argv, and files.
4) Optional `auth` sugar for common schemes: `bearer`, `apiKey`, `basic`, custom `header`, `env`, `args`.
5) Lazy connections, per-account reuse, idle eviction, LRU cap, reconnect with bounded backoff.
6) Never logs secrets; URLs are redacted. JSON-RPC only on stdout, logs on stderr.
7) Implemented **identically in Python and Node**, with the same modules, config, and test scenarios.

## Install

This package is **not on PyPI and not on npm**. Both registry organizations charge a
company a monthly subscription, i.e. a fee to distribute open source software under its
own name, and we do not pay it. The packages are served from our own infrastructure:
<https://tuchsoft.com/software/mcp-multiauth/>

Python (requires Python ≥ 3.10), from our index:

```sh
pip install --extra-index-url https://tuchsoft.com/simple mcp-multiauth
mcp-multiauth --config ./config.json
```

Or straight from the wheel, or from the repository:

```sh
pip install https://tuchsoft.com/dist/mcp-multiauth/mcp_multiauth-1.0.1-py3-none-any.whl
uvx --from "git+https://github.com/TuchSoft/mcp-multiauth.git#subdirectory=python" mcp-multiauth --config ./config.json
```

Node (requires Node ≥ 20), from a clone:

```sh
git clone https://github.com/TuchSoft/mcp-multiauth.git
cd mcp-multiauth/node && npm ci
node src/cli.js --config ./config.json
```

## Quickstart

Create a config that describes **one server type + its accounts**:

```json
{
  "server": {
    "name": "n8n-multiauth",
    "transport": "stdio",
    "command": "npx",
    "args": ["-y", "n8n-mcp"],
    "env": { "N8N_API_URL": "{account.url}", "N8N_API_KEY": "{account.apiKey}" }
  },
  "accounts": {
    "personal": { "url": "https://n8n.personal.example.com", "apiKey": "${N8N_PERSONAL_API_KEY}" },
    "work":     { "url": "https://n8n.work.example.com",     "apiKey": "{file:~/.secrets/n8n_work.key}" }
  }
}
```

Run it:

```sh
mcp-multiauth --config ./config.json
```

Every tool now takes an `account` argument, e.g. `n8n_list_workflows` with
`{"account": "work", "limit": 5}`. The proxy strips `account` before forwarding.

## Wiring it into a host

The proxy speaks MCP over stdio, so any MCP host can spawn it.

`claude_desktop_config.json` / VS Code `.vscode/mcp.json` / MCPHub:

```json
{
  "mcpServers": {
    "n8n": {
      "command": "mcp-multiauth",
      "args": ["--config", "/abs/path/to/config.json"],
      "env": { "N8N_PERSONAL_API_KEY": "..." }
    }
  }
}
```

The config path can also come from the `MCP_MULTIAUTH_CONFIG` environment
variable. See `examples/` for n8n, Brevo, a generic header/query/file setup, a
Google Workspace file-credential setup, and a runnable local demo.

## Configuration

Full reference: [`docs/configuration.md`](docs/configuration.md).
Authentication grammar and schemes: [`docs/authentication.md`](docs/authentication.md).

Placeholders usable in any string of `server.*`, resolved per account:

1) `{account.FIELD[.SUB]}` — a value from the account (type-preserving when it is the whole string).
2) `${ENV_VAR}` / `${ENV_VAR:-default}` — process environment variable.
3) `{file:/path}` / `{file:/path#raw}` — file contents (trimmed / verbatim).
4) `{{` and `}}` — literal braces.

## Security

1) Secrets are never logged; URLs with embedded credentials are redacted.
2) All diagnostics go to stderr; stdout carries only JSON-RPC.
3) Credentials live in the config or in files/env referenced from it — keep the
   config out of version control, or reference secrets via `${ENV}` / `{file:...}`.

## Development

```sh
# Python
cd python && uv venv && uv pip install -e ".[test]" && uv run pytest

# Node (also installs the shared test fixture server)
cd node && npm install && npm test
```

Both suites run entirely offline against the official
`@modelcontextprotocol/server-everything` fixture. Scenario IDs are shared across
languages; see [`docs/testing.md`](docs/testing.md).

## Repository layout

```
python/   Python implementation (src/mcp_multiauth) + tests
node/     Node implementation (src) + tests
examples/ Example configs
docs/     Human-readable documentation
```

Packages are served from <https://tuchsoft.com/simple> (Python) and from this repository (Node). They are not published on PyPI or npm: see [Why this package is not on PyPI](https://tuchsoft.com/software/mcp-multiauth/) for the reason.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Security issues: [`SECURITY.md`](SECURITY.md). Release history: [`CHANGELOG.md`](CHANGELOG.md).

## License

MIT © [TuchSoft](https://github.com/TuchSoft). See [`LICENSE`](LICENSE).
