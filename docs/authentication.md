# Authentication

There are two layers, and they compose:

1) **Templating** — the precise, fully general way to say *how* an upstream is
   authenticated. Any string under `server.*` may contain placeholders that are
   resolved for the current account.
2) **`auth` sugar** — an optional convenience block that produces the right
   header/env/args for common schemes, so you don't hand-write them.

Because templating covers everything, `auth` is never required. Use whichever is
clearer.

## Templating grammar

Applied recursively to strings inside `server` (command, args, env values, url,
headers, query). Resolved independently per account.

| Token | Meaning |
|-------|---------|
| `{account.FIELD}` / `{account.a.b}` | Value from the account object (nested supported). |
| `${ENV_VAR}` | Process environment variable. Missing → config error. |
| `${ENV_VAR:-default}` | Environment variable with a fallback. |
| `{file:/path}` | File contents, trailing whitespace trimmed. `~` is expanded. |
| `{file:/path#raw}` | File contents verbatim (no trim). |
| `{{` / `}}` | Literal `{` / `}`. |

Rules:

1) If a string is **exactly one** `{account.X}` token, the raw value keeps its
   type (number, boolean, object all survive).
2) Embedded tokens are stringified.
3) A referenced account value may itself contain `${ENV}` / `{file:...}`
   placeholders, which are then resolved — so `"apiKey": "{file:~/.x}"` works.
4) A missing account field, missing env var without a default, or unreadable file
   is a clear configuration error naming the account.

## `auth` sugar

```jsonc
"auth": { "type": "bearer", "token": "{account.token}" }
```

| `type` | Fields | Effect | Transport |
|--------|--------|--------|-----------|
| `bearer` | `token` | `Authorization: Bearer <token>` | http |
| `apiKey` | `in` (`header`\|`query`\|`cookie`), `name`, `value` | header / query / cookie entry | http |
| `basic` | `username`, `password` | `Authorization: Basic base64(user:pass)` | http |
| `header` | `headers` (object) | arbitrary request headers | http |
| `env` | `env` (object) | environment variables | stdio |
| `args` | `args` (array) | appended command-line arguments | stdio |

Values inside the `auth` block are templated per account too. Using an http-only
scheme with `stdio` (or vice versa) is a config error.

## File-based credentials

Two distinct needs, both covered:

1) The **secret is the file's contents** → `{file:/path}` (optionally `#raw`).
2) The **path itself is the credential** (e.g. a credentials directory the
   upstream reads) → pass the path as a plain account value into an env var or
   argument:

```jsonc
"server": {
  "transport": "stdio",
  "command": "workspace-mcp",
  "env": { "GOOGLE_MCP_CREDENTIALS_DIR": "{account.credentialsDir}" }
},
"accounts": {
  "me":   { "credentialsDir": "/root/.gws/me" },
  "team": { "credentialsDir": "/root/.gws/team" }
}
```

See [`examples/google-workspace-stdio-file.json`](../examples/google-workspace-stdio-file.json).

## Security notes

1) Secrets are never logged; URLs with embedded credentials are redacted.
2) Prefer `${ENV}` or `{file:...}` over inlining secrets so the config can be shared.
3) Only JSON-RPC is written to stdout; all logging goes to stderr or `logging.file`.
