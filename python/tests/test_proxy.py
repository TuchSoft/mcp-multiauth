"""Scenario P-*: end-to-end proxy behaviour over stdio (fixture upstream)."""

from __future__ import annotations

import pytest

from tests.support import (
    env_from_result,
    proxy_session,
    require_everything,
    stdio_config,
)


async def _tools(session):
    result = await session.list_tools()
    return {t.name: t for t in result.tools}


async def test_p01_account_injected_on_every_tool():
    require_everything()
    async with proxy_session(stdio_config(["alpha", "beta"])) as session:
        tools = await _tools(session)
    assert tools, "expected tools from fixture"
    for tool in tools.values():
        schema = tool.input_schema
        assert "account" in schema["properties"]
        assert schema["properties"]["account"]["enum"] == ["alpha", "beta"]
        assert "account" in schema["required"]
        assert list(schema["properties"])[0] == "account"
        assert schema["required"][0] == "account"


async def test_p02_routes_to_correct_account():
    require_everything()
    async with proxy_session(stdio_config(["alpha", "beta"])) as session:
        for acct in ("alpha", "beta"):
            res = await session.call_tool("get-env", {"account": acct})
            assert env_from_result(res).get("ACCOUNT_ID") == acct


async def test_p03_missing_account_is_error():
    require_everything()
    async with proxy_session(stdio_config(["alpha"])) as session:
        with pytest.raises(Exception) as exc:
            await session.call_tool("echo", {"message": "hi"})
    message = str(exc.value)
    assert "account" in message and "required" in message


async def test_p04_unknown_account_is_error():
    require_everything()
    async with proxy_session(stdio_config(["alpha", "beta"])) as session:
        with pytest.raises(Exception) as exc:
            await session.call_tool("echo", {"account": "ghost", "message": "hi"})
    message = str(exc.value)
    assert "ghost" in message
    assert "alpha" in message and "beta" in message


async def test_p05_default_account_routing_and_optional_param():
    require_everything()
    cfg = stdio_config(["alpha", "beta"], defaultAccount="alpha")
    async with proxy_session(cfg) as session:
        tools = await _tools(session)
        res = await session.call_tool("get-env", {})
    assert "account" not in tools["get-env"].input_schema.get("required", [])
    assert env_from_result(res).get("ACCOUNT_ID") == "alpha"


async def test_p06_result_passthrough():
    require_everything()
    async with proxy_session(stdio_config(["alpha"])) as session:
        res = await session.call_tool(
            "echo", {"account": "alpha", "message": "hello-world"}
        )
    assert res.content[0].text == "Echo: hello-world"
