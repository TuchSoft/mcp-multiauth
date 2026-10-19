"""Typed errors for mcp-multiauth.

All errors raised while loading configuration or talking to upstream servers are
subclasses of :class:`MultiAuthError`, so callers (the proxy) can turn any of
them into a clean JSON-RPC error without leaking stack traces or secrets.
"""

from __future__ import annotations


class MultiAuthError(Exception):
    """Base class for every error raised by mcp-multiauth."""


class ConfigError(MultiAuthError):
    """The configuration file is missing, malformed, or references bad values."""


class AuthError(ConfigError):
    """The `auth` block is invalid or incompatible with the transport."""


class UnknownAccountError(MultiAuthError):
    """A tool call requested an account that is not defined in the config."""

    def __init__(self, account: str, known: list[str]):
        self.account = account
        self.known = known
        known_txt = ", ".join(known) if known else "(none)"
        super().__init__(f"unknown account '{account}'. Valid accounts: {known_txt}")


class MissingAccountError(MultiAuthError):
    """A tool call did not provide the (required) account parameter."""

    def __init__(self, param: str, tool: str):
        super().__init__(
            f"{tool}: '{param}' parameter is required and was not provided"
        )


class UpstreamError(MultiAuthError):
    """A connection to an upstream server could not be established or used."""
