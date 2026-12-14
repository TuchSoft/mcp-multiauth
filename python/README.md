# mcp-multiauth (Python)

Python implementation of [`mcp-multiauth`](https://github.com/TuchSoft/mcp-multiauth#readme): unify multiple accounts
of the same MCP server behind one stdio MCP server, adding an `account` parameter
to every tool.

## Install

Not on PyPI: a company would have to pay for an organization page, i.e. pay to distribute
open source under its own name. The package is served from our own index.

```sh
pip install --extra-index-url https://tuchsoft.com/simple mcp-multiauth
# or straight from the wheel
pip install https://tuchsoft.com/dist/mcp-multiauth/mcp_multiauth-1.0.1-py3-none-any.whl
# or from the repository
uvx --from "git+https://github.com/TuchSoft/mcp-multiauth.git#subdirectory=python" mcp-multiauth --config ./config.json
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
