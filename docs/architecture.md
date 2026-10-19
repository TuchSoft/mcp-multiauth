# Architecture

## Data flow

```
MCP host ──stdio──► proxy ──┬─ upstream client (account A) ──► real MCP server A
                            ├─ upstream client (account B) ──► real MCP server B
                            └─ upstream client (account C) ──► real MCP server C
```

1) On `tools/list`, the proxy connects to an **anchor account** (the first sorted
   account), lists its tools once, caches the schemas, and injects a required
   `account` property (an enum of configured accounts) into every tool.
2) On `tools/call`, it removes `account`, validates it, and forwards the call to
   the matching account's connection. Results (including `isError`) pass through
   verbatim. Upstream `notifications/tools/list_changed` invalidates the cache
   and is forwarded to the host.
3) Only the `tools` capability is advertised (plus `tools.listChanged`).

Accounts are assumed to expose identical tools; the anchor is canonical.

## Modules (identical in both languages)

| Module | Responsibility |
|--------|----------------|
| `template` | Placeholder resolution (`{account.*}`, `${ENV}`, `{file:...}`, escapes). |
| `config` | Load/validate the JSON, resolve a `ServerSpec` per account, apply `auth`. |
| `auth` | The `auth` convenience schemes → concrete headers/query/env/args. |
| `upstream` | One connection to one account over stdio / SSE / streamable-http. |
| `pool` | Lazy connect, reuse, idle eviction, LRU cap, reconnect, shutdown. |
| `proxy` | The downstream MCP server: schema injection + routing. |
| `errors` | Typed errors turned into clean JSON-RPC errors. |
| `log` | stderr/file logging, URL redaction, throttling. |
| `cli` | Argument parsing, config load, stdio server startup, signals. |

Python lives in `python/src/mcp_multiauth/*.py`; Node in `node/src/*.js`.

## Lifecycle

1) **Lazy**: zero upstream connections at rest; the first call opens one.
2) **Reuse**: subsequent calls reuse the same connection per account.
3) **Idle eviction**: connections idle longer than `pool.idleTtlSeconds` are closed.
4) **Cap**: at `pool.max`, the least-recently-used connection is evicted.
5) **Reconnect**: a dead connection is dropped and reopened with bounded
   exponential backoff; a failed call is retried once on a fresh connection.
6) **Shutdown**: `SIGTERM`/`SIGINT` and stdin EOF close every connection.

## Implementation notes

1) **Python** runs each upstream inside a dedicated **actor task** that owns the
   connection's async-context-manager lifetime. This is required because anyio
   cancel scopes must be entered and exited by the same task: opening a transport
   directly in an MCP request handler would make the SDK's per-request scope exit
   while the transport's task groups are still alive. Requests reach the actor
   over a memory object stream.
2) **Node** has no such constraint; connections are opened lazily and guarded by
   an in-flight promise map to avoid duplicate concurrent connects.
3) Configuration, templating, auth schemes, the injected parameter name, error
   messages, and the test scenario IDs are intentionally identical across
   languages; only the surrounding idioms differ.
