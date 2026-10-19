# Configuration reference

A config is a single JSON file. One config describes **one upstream server type
plus N accounts** (one process per server type). It is passed with
`--config <path>` or the `MCP_MULTIAUTH_CONFIG` environment variable.

Placeholders (see [`authentication.md`](authentication.md)) are allowed in every
string under `server` and are resolved **per account** before a connection opens.

## Top level

| Key | Type | Required | Default | Meaning |
|-----|------|----------|---------|---------|
| `server` | object | yes | — | The upstream server definition (see below). |
| `accounts` | object | yes | — | Non-empty map of `account-name -> account object`. |
| `accountParam` | string | no | `"account"` | Name of the injected tool parameter. |
| `defaultAccount` | string | no | none | If set, the injected parameter becomes optional and calls without it route here. Must be a defined account. |
| `pool` | object | no | see below | Connection pool tuning. |
| `logging` | object | no | see below | Logging configuration. |

## `server`

| Key | Type | Applies to | Meaning |
|-----|------|-----------|---------|
| `name` | string | all | Advertised server name (default `mcp-multiauth`). |
| `transport` | string | all | One of `stdio`, `sse`, `streamable-http`. |
| `command` | string | `stdio` | Executable to launch. |
| `args` | string[] | `stdio` | Arguments. |
| `env` | object | `stdio` | Extra environment for the child (merged over the host env). |
| `cwd` | string | `stdio` | Working directory for the child. |
| `url` | string | `sse`, `streamable-http` | Endpoint URL. |
| `headers` | object | `sse`, `streamable-http` | Request headers. |
| `query` | object | `sse`, `streamable-http` | Query-string parameters appended to `url`. |
| `auth` | object | all | Optional convenience auth block (see [`authentication.md`](authentication.md)). |

Validation is strict: `stdio` requires `command` and rejects `url`/`headers`/`query`;
`sse`/`streamable-http` require `url` and reject `command`/`args`/`env`/`cwd`.

Precedence when both `auth` and explicit fields are present: explicit `headers`,
`query`, and `env` override the `auth` block; explicit `args` come first and the
`auth` block's `args` are appended.

## `pool`

| Key | Type | Default | Meaning |
|-----|------|---------|---------|
| `max` | integer ≥ 1 | `32` | Max concurrent upstream connections (LRU eviction at the cap). |
| `idleTtlSeconds` | number | `120` | Evict a connection after this much inactivity. |
| `backoffBaseSeconds` | number | `1.0` | Base for exponential reconnect backoff. |
| `backoffMaxSeconds` | number | `30.0` | Cap for the backoff delay. |
| `callTimeoutSeconds` | number | `100` | Per-call timeout to an upstream. |

## `logging`

| Key | Type | Default | Meaning |
|-----|------|---------|---------|
| `level` | string | `INFO` | `DEBUG`/`INFO`/`WARNING`/`ERROR`. |
| `file` | string \| null | null | Log to this file (rotating) instead of stderr. |

Logs always go to stderr or `logging.file`; stdout is reserved for JSON-RPC.

## Examples

1) n8n (stdio + env auth per account): [`examples/n8n-stdio-env.json`](../examples/n8n-stdio-env.json)
2) Brevo (streamable-http + bearer): [`examples/brevo-http-bearer.json`](../examples/brevo-http-bearer.json)
3) Generic header/query/file: [`examples/generic-header-query-file.json`](../examples/generic-header-query-file.json)
4) Google Workspace (stdio + file credentials dir): [`examples/google-workspace-stdio-file.json`](../examples/google-workspace-stdio-file.json)
5) Runnable local demo (fixture server): [`examples/local-everything.json`](../examples/local-everything.json)

## Minimal HTTP example

```json
{
  "server": {
    "name": "service-multiauth",
    "transport": "streamable-http",
    "url": "{account.url}",
    "auth": { "type": "bearer", "token": "{account.token}" }
  },
  "accounts": {
    "a": { "url": "https://a.example.com/mcp", "token": "${A_TOKEN}" },
    "b": { "url": "https://b.example.com/mcp", "token": "{file:~/.secrets/b.token}" }
  },
  "defaultAccount": "a"
}
```
