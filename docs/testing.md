# Testing

Both implementations are tested with the **same scenarios**, referenced by the
same IDs. Everything runs **locally and offline**.

## Fixture

The upstream under test is the official, off-the-shelf
[`@modelcontextprotocol/server-everything`](https://www.npmjs.com/package/@modelcontextprotocol/server-everything),
declared as a devDependency of `node/`. It runs as `stdio`, `sse`, and
`streamableHttp`, and exposes a `get-env` tool returning the server process
environment — which we use to prove a call reached the intended account. No
custom fixture server is written, and no real credentials or network are used.

If the fixture is missing, the transport/pool/proxy tests skip with an
instruction to run `npm install` in `node/`.

## Running

```sh
cd python && uv venv && uv pip install -e ".[test]" && uv run pytest
cd node && npm install && npm test
```

## Scenario IDs

| ID | Asserts |
|----|---------|
| `T-01`..`T-11` | Templating: account/env/file tokens, defaults, escapes, missing-value errors, container recursion. |
| `A-01`..`A-12` | `auth` schemes → fields; transport mismatch and missing-field errors. |
| `C-01`..`C-16` | Config loading/validation, per-account resolution, precedence, pool parsing. |
| `P-01` | `account` injected into every tool (enum, required, first). |
| `P-02` | Calls route to the correct account. |
| `P-03` | Missing `account` → clean error. |
| `P-04` | Unknown `account` → clean error listing valid accounts. |
| `P-05` | `defaultAccount`: param optional; unrouted calls use the default. |
| `P-06` | Upstream result passthrough. |
| `X-01`/`X-02`/`X-03` | End-to-end routing over stdio / SSE / streamable-http. |
| `L-01` | Lazy connect + per-account reuse. |
| `L-02` | Idle eviction. |
| `L-03` | `pool.max` LRU eviction. |
| `L-04` | Reconnect after a connection is dropped. |
| `L-05` | A failing account is reported as an error. |

The two suites currently contain the same number of tests (53 each).
