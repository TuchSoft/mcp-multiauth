# Security Policy

## Supported versions

Security fixes are applied to the latest release on `main`. Version `1.x` is
supported until a `2.0` release is announced.

## Reporting a vulnerability

Please **do not** open a public issue for security problems.

1) Use GitHub's private [Security Advisories](https://github.com/TuchSoft/mcp-multiauth/security/advisories/new) for this repository.
2) Include the affected implementation (`python` or `node`), version, config shape (redact secrets), and reproduction steps.
3) If you cannot use advisories, contact the maintainers through the [TuchSoft GitHub organization](https://github.com/TuchSoft).

We aim to acknowledge reports within 72 hours and to publish a fix and advisory
once a remediation is available.

## Credential handling

`mcp-multiauth` is an authentication proxy, so treat its configuration as
sensitive:

1) Prefer `${ENV_VAR}` or `{file:/path}` references over inline secrets.
2) Keep config files that contain credentials out of version control.
3) Never paste real tokens into issues, pull requests, or logs. Diagnostics are
   written to stderr and URLs are redacted, but upstream tool output is passed
   through verbatim.
4) Run the proxy with the least-privileged credentials that each account needs.
