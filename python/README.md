# mcp-multiauth (Python)

Python implementation of [`mcp-multiauth`](https://github.com/TuchSoft/mcp-multiauth#readme): unify multiple accounts
of the same MCP server behind one stdio MCP server, adding an `account` parameter
to every tool.

## Install

```sh
uvx mcp-multiauth --config ./config.json
# or
pipx install mcp-multiauth
```

## Run

```sh
mcp-multiauth --config ./config.json
```

Configuration and authentication are documented in the [docs](https://github.com/TuchSoft/mcp-multiauth/blob/main/docs/index.md).

## Develop / test

```sh
uv venv
uv pip install -e ".[test]"
uv run pytest
```

Tests run offline against the fixture in `../node/node_modules` (run `npm install`
in `../node` first), or set `MCP_MULTIAUTH_EVERYTHING` to its `dist/index.js`.
