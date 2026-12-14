"""Scenario U-*: upstream URL building, redaction and connect-failure paths."""

from __future__ import annotations

import anyio
import pytest

from mcp_multiauth.config import ServerSpec
from mcp_multiauth.errors import UpstreamError
from mcp_multiauth.upstream import Upstream, _final_url


def test_u01_final_url_without_query_is_unchanged():
    url = "https://example.com/mcp"
    assert _final_url(url, {}) == url


def test_u02_final_url_merges_existing_query():
    assert _final_url("https://h/mcp?x=1", {"key": "K"}) == "https://h/mcp?x=1&key=K"


def test_u03_final_url_appends_query():
    assert _final_url("http://127.0.0.1:9/mcp", {"key": "a b"}) == (
        "http://127.0.0.1:9/mcp?key=a+b"
    )


def test_u04_describe_stdio():
    spec = ServerSpec(transport="stdio", command="node", args=["server.js"])
    assert Upstream("alpha", spec).describe() == "stdio:node server.js"


def test_u05_describe_redacts_http_credentials():
    spec = ServerSpec(transport="sse", url="https://user:secret@example.com/sse")
    described = Upstream("alpha", spec).describe()
    assert described == "sse:https://***@example.com/sse"
    assert "secret" not in described


async def test_u06_connect_failure_is_reported_as_upstream_error():
    spec = ServerSpec(transport="stdio", command="/nonexistent/mma-no-such-binary")
    upstream = Upstream("bad", spec, call_timeout=5)
    async with anyio.create_task_group() as tg:
        upstream.start(tg)
        with pytest.raises(UpstreamError) as exc:
            await upstream.wait_ready()
        tg.cancel_scope.cancel()
    message = str(exc.value)
    assert "bad" in message
    assert "could not connect" in message


async def test_u07_unknown_transport_is_reported():
    spec = ServerSpec(transport="carrier-pigeon")
    upstream = Upstream("weird", spec, call_timeout=1)
    async with anyio.create_task_group() as tg:
        upstream.start(tg)
        with pytest.raises(UpstreamError) as exc:
            await upstream.wait_ready()
        tg.cancel_scope.cancel()
    assert "unsupported transport" in str(exc.value)
