# Contributing to mcp-multiauth

Thanks for helping! The project ships **two identical implementations**, Python
and Node, and keeps them in lockstep.

## Development setup

1) Python (≥ 3.10):

   ```sh
   cd python
   uv venv
   uv pip install -e ".[test]"
   uv run pytest
   ```

2) Node (≥ 18):

   ```sh
   cd node
   npm install
   npm test
   ```

3) The Node suite also installs the shared `@modelcontextprotocol/server-everything` fixture. The Python suite uses the same fixture from `node/node_modules`; run `npm install` in `node/` first.

## Rules for changes

1) Keep the module names and responsibilities mirrored 1:1 (`template`, `config`, `auth`, `upstream`, `pool`, `proxy`, `errors`, `log`, `cli`).
2) Keep behaviour, config keys, error messages, and test scenario IDs identical in both languages.
3) Add or update tests in **both** suites when behaviour changes, and keep the test counts in parity.
4) Update `docs/` with any user-visible change, and `CHANGELOG.md` under `Unreleased`.
5) Never log credentials. stdout must carry JSON-RPC only; logs go to stderr.
6) Do not commit secrets, `.env` files, or real account configs.

## Pull requests

1) Use a focused branch and a Conventional Commit style title (`feat:`, `fix:`, `docs:`, `chore:`).
2) Describe the change, the affected implementation(s), and the commands you ran.
3) Confirm both test suites pass and docs are updated.

By contributing you agree that your contributions are licensed under the
project's [MIT License](LICENSE).
