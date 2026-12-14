"""Transport-agnostic upstream client, run as a long-lived actor task.

Each :class:`Upstream` owns exactly one connection to one account's real MCP
server (stdio, SSE or streamable HTTP). The connection is opened inside a
dedicated task (the "actor") because anyio cancel scopes must be entered and
exited by the same task: opening a transport directly inside an MCP request
handler would make the SDK's per-request cancel scope exit while the
transport's task groups are still alive.

Requests are funneled to the actor over a memory object stream and answered on
a per-request response stream.
"""

from __future__ import annotations

import os
from contextlib import AsyncExitStack, suppress
from typing import Any, Callable

import anyio
import mcp.types as types
from mcp import ClientSession, StdioServerParameters
from mcp.client.session import IncomingMessage
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client

from . import __version__
from .config import ServerSpec
from .errors import UpstreamError
from .log import get_logger, redact_url

log = get_logger()

ToolsChangedFn = Callable[[], None]


def _final_url(url: str, query: dict[str, str]) -> str:
    if not query:
        return url
    from urllib.parse import urlencode, urlsplit, urlunsplit

    parts = urlsplit(url)
    existing = parts.query
    extra = urlencode(query)
    merged = f"{existing}&{extra}" if existing else extra
    return urlunsplit((parts.scheme, parts.netloc, parts.path, merged, parts.fragment))


class Upstream:
    """A single connection to one account's MCP server, owned by an actor task."""

    def __init__(
        self,
        account_name: str,
        spec: ServerSpec,
        call_timeout: float = 100.0,
        on_tools_changed: ToolsChangedFn | None = None,
    ):
        self.account_name = account_name
        self.spec = spec
        self.call_timeout = call_timeout
        self.on_tools_changed = on_tools_changed
        self.last_used = 0.0
        self._cmd_tx, self._cmd_rx = anyio.create_memory_object_stream(32)
        self._started = anyio.Event()
        self._connect_error: BaseException | None = None
        self._session: ClientSession | None = None
        self._closed = False

    # -- lifecycle -------------------------------------------------------
    def start(self, task_group: anyio.abc.TaskGroup) -> None:
        task_group.start_soon(self._run, name=f"upstream:{self.account_name}")

    async def wait_ready(self) -> None:
        await self._started.wait()
        if self._connect_error is not None:
            raise UpstreamError(
                f"could not connect to account '{self.account_name}' "
                f"({self.describe()}): {self._connect_error}"
            ) from self._connect_error

    async def _run(self) -> None:
        try:
            async with AsyncExitStack() as stack:
                read, write = await self._open_transport(stack)
                session = await stack.enter_async_context(
                    ClientSession(
                        read,
                        write,
                        read_timeout_seconds=self.call_timeout,
                        client_info=types.Implementation(
                            name="mcp-multiauth", version=__version__
                        ),
                        message_handler=self._on_message,
                    )
                )
                await session.initialize()
                self._session = session
                self._connect_error = None
                self._started.set()
                async with self._cmd_rx:
                    async for op, payload, resp_tx in self._cmd_rx:
                        await self._handle(op, payload, resp_tx, session)
        except BaseException as exc:  # noqa: BLE001 - reported to caller
            self._connect_error = exc
            self._started.set()
        finally:
            self._closed = True
            self._session = None
            with suppress(Exception):
                await self._cmd_tx.aclose()

    async def _handle(self, op, payload, resp_tx, session) -> None:
        try:
            if op == "list_tools":
                result = await self._do_list_tools(session)
            else:
                result = await self._do_call_tool(session, payload[0], payload[1])
            await resp_tx.send(("ok", result))
        except BaseException as exc:  # noqa: BLE001 - relayed to caller
            with suppress(Exception):
                await resp_tx.send(("err", exc))
        finally:
            with suppress(Exception):
                await resp_tx.aclose()

    async def _open_transport(self, stack: AsyncExitStack):
        spec = self.spec
        if spec.transport == "stdio":
            env = dict(os.environ)
            env.update(spec.env)
            params = StdioServerParameters(
                command=spec.command or "",
                args=spec.args,
                env=env,
                cwd=spec.cwd,
            )
            return await stack.enter_async_context(stdio_client(params))
        if spec.transport == "sse":
            url = _final_url(spec.url or "", spec.query)
            return await stack.enter_async_context(
                sse_client(url, headers=spec.headers or None)
            )
        if spec.transport == "streamable-http":
            from mcp.client.streamable_http import streamable_http_client
            from mcp.shared._httpx_utils import create_mcp_http_client

            url = _final_url(spec.url or "", spec.query)
            http_client = create_mcp_http_client(headers=spec.headers or None)
            return await stack.enter_async_context(
                streamable_http_client(url, http_client=http_client)
            )
        raise UpstreamError(f"unsupported transport '{spec.transport}'")

    async def _on_message(self, message: IncomingMessage) -> None:
        root = getattr(message, "root", message)
        if "ToolListChanged" in type(root).__name__ and self.on_tools_changed:
            self.on_tools_changed()

    def alive(self) -> bool:
        return not self._closed and self._session is not None

    async def close(self) -> None:
        with suppress(Exception):
            await self._cmd_tx.aclose()

    # -- operations ------------------------------------------------------
    async def _request(self, op: str, payload: Any) -> Any:
        if self._closed:
            raise UpstreamError(
                f"upstream for account '{self.account_name}' is closed"
            )
        resp_tx, resp_rx = anyio.create_memory_object_stream(1)
        try:
            await self._cmd_tx.send((op, payload, resp_tx))
        except (anyio.ClosedResourceError, anyio.BrokenResourceError) as exc:
            with suppress(Exception):
                await resp_rx.aclose()
                await resp_tx.aclose()
            raise UpstreamError(
                f"upstream for account '{self.account_name}' is closed"
            ) from exc
        try:
            with anyio.fail_after(self.call_timeout + 5.0):
                kind, value = await resp_rx.receive()
        except TimeoutError as exc:
            raise UpstreamError(
                f"upstream for account '{self.account_name}' timed out on '{op}'"
            ) from exc
        finally:
            with suppress(Exception):
                await resp_rx.aclose()
                await resp_tx.aclose()
        if kind == "err":
            raise value
        return value

    async def _do_list_tools(self, session: ClientSession) -> list[dict]:
        tools: list[types.Tool] = []
        cursor: str | None = None
        while True:
            params = types.PaginatedRequestParams(cursor=cursor) if cursor else None
            result = await session.list_tools(params=params)
            tools.extend(result.tools)
            cursor = getattr(result, "nextCursor", None)
            if not cursor:
                break
        return [t.model_dump(by_alias=True, exclude_none=True) for t in tools]

    async def _do_call_tool(
        self, session: ClientSession, name: str, arguments: dict[str, Any]
    ) -> dict:
        with anyio.fail_after(self.call_timeout):
            result = await session.call_tool(name, arguments)
        return result.model_dump(by_alias=True, exclude_none=True)

    async def list_tools(self) -> list[dict]:
        result = await self._request("list_tools", None)
        self.last_used = __import__("time").time()
        return result

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict:
        result = await self._request("call_tool", (name, arguments))
        self.last_used = __import__("time").time()
        return result

    def describe(self) -> str:
        if self.spec.transport == "stdio":
            return f"stdio:{self.spec.command} {' '.join(self.spec.args)}".strip()
        return f"{self.spec.transport}:{redact_url(self.spec.url or '')}"
