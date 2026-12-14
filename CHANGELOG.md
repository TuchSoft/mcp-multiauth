# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.2] - 2026-12-15

### Changed

1) The READMEs no longer claim that the packages are published on PyPI and npm. Both registry organizations charge a company a monthly subscription, so distribution happens from TuchSoft's own index; the install commands in the repository now match the only supported path.

## [1.0.1] - 2026-12-15

### Fixed

1) The Node CLI did nothing when run through the npm `.bin` symlink: the entry guard compared `import.meta.url` with the symlink path and never matched. It now resolves the real path.
2) `python/README.md` and `node/README.md` linked outside their package with relative paths, which render broken on a registry page.

### Changed

1) Node floor raised to 20: the MCP SDK's HTTP transports pull `@hono/node-server`, which requires Node 20.
2) Versions derive from a single place per implementation (`__version__` in Python, `VERSION` in Node), so the CLI and the MCP handshake cannot drift from the package metadata.

### Added

1) Continuous integration for both implementations: pytest on Python 3.10-3.13 with a build and `twine check`, `node --test` on Node 20, 22 and 24 with a tarball inspection.
2) 48 Python tests (101 total) covering the CLI, configuration loading, log redaction, the account parameter, upstream connection errors and the error contracts.
3) A regression test for the npm bin symlink.
4) A configuration example in the Node package README.


## [1.0.0] - 2026-10-20

### Added

1) First public release of `mcp-multiauth` by [TuchSoft](https://github.com/TuchSoft).
2) Identical Python and Node implementations of a multi-account MCP auth proxy.
3) Unified toolset with a required `account` parameter injected into every tool.
4) Upstream transports: `stdio`, `sse`, and `streamable-http`; downstream is stdio.
5) Per-account templating: `{account.*}`, `${ENV}` / `${ENV:-default}`, `{file:...}`.
6) Optional `auth` sugar: `bearer`, `apiKey`, `basic`, `header`, `env`, `args`.
7) Lazy connections, reuse, idle eviction, LRU cap, and reconnect with bounded backoff.
8) Secret-safe logging: stderr diagnostics only, with redacted URLs.
9) Offline test suites built on the official `@modelcontextprotocol/server-everything` fixture.
10) Documentation covering architecture, configuration, authentication, and testing.

[Unreleased]: https://github.com/TuchSoft/mcp-multiauth/compare/v1.0.2...HEAD
[1.0.2]: https://github.com/TuchSoft/mcp-multiauth/releases/tag/v1.0.2
[1.0.1]: https://github.com/TuchSoft/mcp-multiauth/releases/tag/v1.0.1
[1.0.0]: https://github.com/TuchSoft/mcp-multiauth/releases/tag/v1.0.0
