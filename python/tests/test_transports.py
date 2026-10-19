"""Scenario X-*: routing works over every upstream transport (all local)."""

from __future__ import annotations

import pytest

from tests.support import (
    env_from_result,
    everything_bin,
    http_upstream,
    proxy_session,
    require_everything,
    stdio_config,
)


def _http_config(transport_name: str, alpha, beta) -> dict:
    return {
        "server": {
            "name": "everything-http",
            "transport": transport_name,
            "url": "{account.url}",
            "headers": {"X-Account": "{account.id}"},
        },
        "accounts": {
            "alpha": {"id": "alpha", "url": alpha},
            "beta": {"id": "beta", "url": beta},
        },
        "logging": {"level": "ERROR"},
    }


async def test_x01_stdio_routing():
    require_everything()
    async with proxy_session(stdio_config(["alpha", "beta"])) as session:
        for acct in ("alpha", "beta"):
            res = await session.call_tool("get-env", {"account": acct})
            assert env_from_result(res).get("ACCOUNT_ID") == acct


async def test_x02_sse_routing():
    require_everything()
    with http_upstream("sse", "alpha") as a, http_upstream("sse", "beta") as b:
        async with proxy_session(_http_config("sse", a.url, b.url)) as session:
            for acct in ("alpha", "beta"):
                res = await session.call_tool("get-env", {"account": acct})
                assert env_from_result(res).get("ACCOUNT_ID") == acct


async def test_x03_streamable_http_routing():
    require_everything()
    with http_upstream("streamableHttp", "alpha") as a, http_upstream(
        "streamableHttp", "beta"
    ) as b:
        async with proxy_session(
            _http_config("streamable-http", a.url, b.url)
        ) as session:
            for acct in ("alpha", "beta"):
                res = await session.call_tool("get-env", {"account": acct})
                assert env_from_result(res).get("ACCOUNT_ID") == acct
