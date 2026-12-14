"""Scenario E-*: typed error hierarchy and message contracts."""

from __future__ import annotations

from mcp_multiauth.errors import (
    AuthError,
    ConfigError,
    MissingAccountError,
    MultiAuthError,
    UnknownAccountError,
    UpstreamError,
)


def test_e01_unknown_account_lists_valid_accounts():
    err = UnknownAccountError("ghost", ["alpha", "beta"])
    assert err.account == "ghost"
    assert err.known == ["alpha", "beta"]
    assert str(err) == "unknown account 'ghost'. Valid accounts: alpha, beta"


def test_e02_unknown_account_with_no_accounts():
    assert "(none)" in str(UnknownAccountError("ghost", []))


def test_e03_missing_account_names_tool_and_param():
    err = MissingAccountError("account", "echo")
    assert "echo" in str(err)
    assert "'account'" in str(err)
    assert "required" in str(err)


def test_e04_hierarchy_is_catchable_as_base():
    assert issubclass(ConfigError, MultiAuthError)
    assert issubclass(AuthError, ConfigError)
    assert issubclass(UnknownAccountError, MultiAuthError)
    assert issubclass(MissingAccountError, MultiAuthError)
    assert issubclass(UpstreamError, MultiAuthError)
