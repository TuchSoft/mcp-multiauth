"""Scenario C-*: config loading, validation and per-account resolution."""

from __future__ import annotations

import pytest

from mcp_multiauth.config import from_dict
from mcp_multiauth.errors import ConfigError


def test_c01_valid_stdio_config():
    cfg = from_dict(
        {
            "server": {
                "name": "x",
                "transport": "stdio",
                "command": "node",
                "args": ["srv.js"],
                "env": {"ACCOUNT_ID": "{account.id}"},
            },
            "accounts": {"a": {"id": "A"}, "b": {"id": "B"}},
        }
    )
    assert cfg.account_names == ["a", "b"]
    assert cfg.account_param == "account"
    assert cfg.account_required is True
    assert cfg.accounts["a"].spec.env["ACCOUNT_ID"] == "A"
    assert cfg.accounts["b"].spec.env["ACCOUNT_ID"] == "B"


def test_c02_valid_http_config_with_auth():
    cfg = from_dict(
        {
            "server": {
                "name": "x",
                "transport": "streamable-http",
                "url": "{account.url}",
                "auth": {"type": "bearer", "token": "{account.token}"},
            },
            "accounts": {
                "a": {"url": "http://a/mcp", "token": "TA"},
                "b": {"url": "http://b/mcp", "token": "TB"},
            },
        }
    )
    assert cfg.accounts["a"].spec.url == "http://a/mcp"
    assert cfg.accounts["a"].spec.headers["Authorization"] == "Bearer TA"
    assert cfg.accounts["b"].spec.headers["Authorization"] == "Bearer TB"


def test_c03_default_account_makes_param_optional():
    cfg = from_dict(
        {
            "server": {"transport": "stdio", "command": "node"},
            "accounts": {"a": {}, "b": {}},
            "defaultAccount": "a",
        }
    )
    assert cfg.default_account == "a"
    assert cfg.account_required is False


def test_c04_custom_account_param():
    cfg = from_dict(
        {
            "server": {"transport": "stdio", "command": "node"},
            "accounts": {"a": {}},
            "accountParam": "instance",
        }
    )
    assert cfg.account_param == "instance"


def test_c05_missing_server_is_error():
    with pytest.raises(ConfigError):
        from_dict({"accounts": {"a": {}}})


def test_c06_bad_transport_is_error():
    with pytest.raises(ConfigError):
        from_dict({"server": {"transport": "carrier-pigeon"}, "accounts": {"a": {}}})


def test_c07_empty_accounts_is_error():
    with pytest.raises(ConfigError):
        from_dict({"server": {"transport": "stdio", "command": "node"}, "accounts": {}})


def test_c08_stdio_requires_command():
    with pytest.raises(ConfigError):
        from_dict({"server": {"transport": "stdio"}, "accounts": {"a": {}}})


def test_c09_http_requires_url():
    with pytest.raises(ConfigError):
        from_dict({"server": {"transport": "sse"}, "accounts": {"a": {}}})


def test_c10_stdio_rejects_url():
    with pytest.raises(ConfigError):
        from_dict(
            {
                "server": {"transport": "stdio", "command": "node", "url": "http://x"},
                "accounts": {"a": {}},
            }
        )


def test_c11_http_rejects_command():
    with pytest.raises(ConfigError):
        from_dict(
            {
                "server": {"transport": "sse", "url": "http://x", "command": "node"},
                "accounts": {"a": {}},
            }
        )


def test_c12_unknown_default_account_is_error():
    with pytest.raises(ConfigError):
        from_dict(
            {
                "server": {"transport": "stdio", "command": "node"},
                "accounts": {"a": {}},
                "defaultAccount": "missing",
            }
        )


def test_c13_explicit_headers_override_auth():
    cfg = from_dict(
        {
            "server": {
                "transport": "sse",
                "url": "http://x",
                "auth": {"type": "bearer", "token": "{account.token}"},
                "headers": {"Authorization": "Custom {account.token}"},
            },
            "accounts": {"a": {"token": "T"}},
        }
    )
    assert cfg.accounts["a"].spec.headers["Authorization"] == "Custom T"


def test_c14_pool_overrides():
    cfg = from_dict(
        {
            "server": {"transport": "stdio", "command": "node"},
            "accounts": {"a": {}},
            "pool": {
                "max": 3,
                "idleTtlSeconds": 7,
                "backoffBaseSeconds": 2,
                "backoffMaxSeconds": 9,
                "callTimeoutSeconds": 11,
            },
        }
    )
    assert cfg.pool.max == 3
    assert cfg.pool.idle_ttl_seconds == 7
    assert cfg.pool.backoff_base_seconds == 2
    assert cfg.pool.backoff_max_seconds == 9
    assert cfg.pool.call_timeout_seconds == 11


def test_c15_account_must_be_object():
    with pytest.raises(ConfigError):
        from_dict(
            {
                "server": {"transport": "stdio", "command": "node"},
                "accounts": {"a": "not-an-object"},
            }
        )


def test_c16_auth_args_appended_after_explicit():
    cfg = from_dict(
        {
            "server": {
                "transport": "stdio",
                "command": "node",
                "args": ["base"],
                "auth": {"type": "args", "args": ["--token", "{account.token}"]},
            },
            "accounts": {"a": {"token": "T"}},
        }
    )
    assert cfg.accounts["a"].spec.args == ["base", "--token", "T"]
