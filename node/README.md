# mcp-multiauth (Node)

Node implementation of [`mcp-multiauth`](https://github.com/TuchSoft/mcp-multiauth#readme): unify multiple accounts
of the same MCP server behind one stdio MCP server, adding an `account` parameter
to every tool.

## Install

Not on npm. Clone the repository and run it from `node/`:

```sh
git clone https://github.com/TuchSoft/mcp-multiauth.git
cd mcp-multiauth/node
npm ci
node src/cli.js --config ./config.json
```

## Config

One upstream server, one entry per account. `{account.*}` is filled from the
account the call is routed to, `${ENV}` comes from the environment, and
`{file:...}` reads a secret from disk.

```json
{
  "server": {
    "name": "n8n-multiauth",
    "transport": "stdio",
    "command": "npx",
    "args": ["-y", "n8n-mcp"],
    "env": {
      "N8N_API_URL": "{account.url}",
      "N8N_API_KEY": "{account.apiKey}"
    }
  },
  "accounts": {
    "personal": {
      "url": "https://n8n.personal.example.com",
      "apiKey": "${N8N_PERSONAL_API_KEY}"
    },
    "work": {
      "url": "https://n8n.work.example.com",
      "apiKey": "{file:~/.secrets/n8n_work.key}"
    }
  },
  "accountParam": "account"
}
```

Every tool then carries a required `account` parameter, set to `personal` or
`work` in this example.

## Run

```sh
mcp-multiauth --config ./config.json
```

Configuration and authentication are documented in
[`docs/`](https://github.com/TuchSoft/mcp-multiauth/blob/main/docs/index.md).

## Develop / test

```sh
npm install        # also installs the @modelcontextprotocol/server-everything fixture
npm test
```

Tests run offline against the fixture; no network or real credentials are used.
