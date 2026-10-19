# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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

[Unreleased]: https://github.com/TuchSoft/mcp-multiauth/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/TuchSoft/mcp-multiauth/releases/tag/v1.0.0
