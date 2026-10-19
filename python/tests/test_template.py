"""Scenario T-*: placeholder resolution."""

from __future__ import annotations

import pytest

from mcp_multiauth.errors import ConfigError
from mcp_multiauth.template import resolve


def test_t01_whole_account_token_preserves_type():
    account = {"port": 8080, "enabled": True, "name": "alpha"}
    assert resolve("{account.port}", "a", account) == 8080
    assert resolve("{account.enabled}", "a", account) is True
    assert resolve("{account.name}", "a", account) == "alpha"


def test_t02_nested_account_field():
    account = {"oauth": {"token": "secret"}}
    assert resolve("{account.oauth.token}", "a", account) == "secret"


def test_t03_embedded_account_field_is_stringified():
    account = {"host": "example.com", "port": 443}
    assert resolve("https://{account.host}:{account.port}/mcp", "a", account) == (
        "https://example.com:443/mcp"
    )


def test_t04_missing_account_field_is_config_error():
    with pytest.raises(ConfigError) as exc:
        resolve("{account.nope}", "alpha", {"id": "x"})
    assert "alpha" in str(exc.value)
    assert "nope" in str(exc.value)


def test_t05_env_var_and_default(monkeypatch):
    monkeypatch.setenv("MMA_TEST_TOKEN", "abc")
    assert resolve("${MMA_TEST_TOKEN}", "a", {}) == "abc"
    assert resolve("${MMA_MISSING:-fallback}", "a", {}) == "fallback"


def test_t06_missing_env_without_default_is_error(monkeypatch):
    monkeypatch.delenv("MMA_DEFINITELY_MISSING", raising=False)
    with pytest.raises(ConfigError):
        resolve("${MMA_DEFINITELY_MISSING}", "a", {})


def test_t07_file_token_trims_and_raw(tmp_path):
    f = tmp_path / "secret.txt"
    f.write_text("  topsecret \n")
    assert resolve(f"{{file:{f}}}", "a", {}) == "topsecret"
    assert resolve(f"{{file:{f}#raw}}", "a", {}) == "  topsecret \n"


def test_t08_file_token_inside_account_value(tmp_path):
    f = tmp_path / "key"
    f.write_text("from-file")
    account = {"apiKey": f"{{file:{f}}}"}
    assert resolve("{account.apiKey}", "a", account) == "from-file"


def test_t09_escape_braces():
    assert resolve("{{literal}}", "a", {}) == "{literal}"


def test_t10_recurses_through_containers(monkeypatch):
    monkeypatch.setenv("MMA_TEST_HOST", "h")
    value = {
        "url": "http://${MMA_TEST_HOST}/x",
        "args": ["--token", "{account.tok}"],
        "nested": [{"k": "{account.tok}"}],
    }
    out = resolve(value, "a", {"tok": "T"})
    assert out == {
        "url": "http://h/x",
        "args": ["--token", "T"],
        "nested": [{"k": "T"}],
    }


def test_t11_non_strings_pass_through():
    assert resolve(42, "a", {}) == 42
    assert resolve(None, "a", {}) is None
    assert resolve([1, 2], "a", {}) == [1, 2]
