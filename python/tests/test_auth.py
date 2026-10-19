"""Scenario A-*: `auth` convenience block -> transport fields."""

from __future__ import annotations

import base64

import pytest

from mcp_multiauth.auth import build_auth_fields
from mcp_multiauth.errors import AuthError


def test_a01_bearer():
    out = build_auth_fields({"type": "bearer", "token": "T"}, "streamable-http")
    assert out["headers"]["Authorization"] == "Bearer T"


def test_a02_api_key_header():
    out = build_auth_fields(
        {"type": "apiKey", "in": "header", "name": "X-API-Key", "value": "K"},
        "streamable-http",
    )
    assert out["headers"]["X-API-Key"] == "K"


def test_a03_api_key_query():
    out = build_auth_fields(
        {"type": "apiKey", "in": "query", "name": "key", "value": "K"},
        "sse",
    )
    assert out["query"]["key"] == "K"


def test_a04_api_key_cookie():
    out = build_auth_fields(
        {"type": "apiKey", "in": "cookie", "name": "sid", "value": "K"},
        "streamable-http",
    )
    assert out["headers"]["Cookie"] == "sid=K"


def test_a05_basic():
    out = build_auth_fields(
        {"type": "basic", "username": "u", "password": "p"}, "sse"
    )
    expected = "Basic " + base64.b64encode(b"u:p").decode()
    assert out["headers"]["Authorization"] == expected


def test_a06_custom_header():
    out = build_auth_fields(
        {"type": "header", "headers": {"X-A": "1", "X-B": "2"}}, "sse"
    )
    assert out["headers"] == {"X-A": "1", "X-B": "2"}


def test_a07_env_stdio():
    out = build_auth_fields(
        {"type": "env", "env": {"API_KEY": "K"}}, "stdio"
    )
    assert out["env"] == {"API_KEY": "K"}


def test_a08_args_stdio():
    out = build_auth_fields(
        {"type": "args", "args": ["--token", "K"]}, "stdio"
    )
    assert out["args"] == ["--token", "K"]


def test_a09_env_on_http_is_error():
    with pytest.raises(AuthError):
        build_auth_fields({"type": "env", "env": {"A": "1"}}, "sse")


def test_a10_header_on_stdio_is_error():
    with pytest.raises(AuthError):
        build_auth_fields({"type": "bearer", "token": "T"}, "stdio")


def test_a11_unknown_type_is_error():
    with pytest.raises(AuthError):
        build_auth_fields({"type": "nope"}, "sse")


def test_a12_missing_required_field_is_error():
    with pytest.raises(AuthError):
        build_auth_fields({"type": "bearer"}, "sse")
