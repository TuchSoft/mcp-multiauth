# mcp-multiauth (Node)

Node implementation of [`mcp-multiauth`](../README.md): unify multiple accounts
of the same MCP server behind one stdio MCP server, adding an `account` parameter
to every tool.

## Install

```sh
npx mcp-multiauth --config ./config.json
# or
npm install -g mcp-multiauth
```

## Run

```sh
mcp-multiauth --config ./config.json
```

Configuration and authentication are documented in [`../docs/`](../docs/index.md).

## Develop / test

```sh
npm install        # also installs the @modelcontextprotocol/server-everything fixture
npm test
```

Tests run offline against the fixture; no network or real credentials are used.
