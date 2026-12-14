"""The downstream MCP server: injects the account parameter and routes calls.

The proxy advertises the upstream toolset unchanged, except that every tool
gains a required ``account`` property (an enum of configured accounts). On
``tools/call`` the account is stripped and the call is forwarded to the matching
upstream connection.
"""

from __future__ import annotations

import copy
from typing import Any

import mcp.types as types
from mcp.server.lowlevel import NotificationOptions, Server

from . import __version__
from .config import Config
from .errors import MissingAccountError, UnknownAccountError
from .log import get_logger
from .pool import Pool

log = get_logger()

VERSION = __version__


def inject_account(
    tools: list[dict],
    param: str,
    names: list[str],
    required: bool,
) -> list[dict]:
    """Return copies of *tools* with a ``param`` enum injected into inputSchema."""
    out: list[dict] = []
    for tool in tools:
        tool = copy.deepcopy(tool)
        schema = tool.get("inputSchema")
        if not isinstance(schema, dict):
            schema = {}
        properties = schema.get("properties")
        if not isinstance(properties, dict):
            properties = {}

        injected = {
            param: {
                "type": "string",
                "description": "Upstream account to route this call to",
                "enum": names,
            }
        }
        injected.update(properties)
        schema["properties"] = injected
        schema.setdefault("type", "object")

        existing = [r for r in schema.get("required", []) if r != param]
        if required:
            existing = [param] + existing
        if existing:
            schema["required"] = existing
        else:
            schema.pop("required", None)

        tool["inputSchema"] = schema
        out.append(tool)
    return out


class Proxy:
    def __init__(self, config: Config, pool: Pool):
        self.config = config
        self.pool = pool
        self._client_session: Any | None = None
        self.server = Server(
            config.server_name,
            version=VERSION,
            instructions=(
                "Multi-account proxy. Every tool takes a required "
                f"'{config.account_param}' parameter selecting which upstream "
                "account the call is routed to."
            ),
            on_list_tools=self._on_list_tools,
            on_call_tool=self._on_call_tool,
        )

    def initialization_options(self):
        return self.server.create_initialization_options(
            notification_options=NotificationOptions(tools_changed=True)
        )

    # -- notification forwarding ----------------------------------------
    def notify_tools_changed(self) -> None:
        session = self._client_session
        if session is None:
            return
        try:
            import asyncio

            asyncio.get_running_loop().create_task(session.send_tool_list_changed())
        except Exception:  # pragma: no cover - best effort
            log.debug("could not forward tools/list_changed", exc_info=True)

    # -- handlers --------------------------------------------------------
    async def _on_list_tools(self, ctx, params) -> types.ListToolsResult:
        self._client_session = getattr(ctx, "session", self._client_session)
        raw = await self.pool.tools()
        injected = inject_account(
            raw,
            self.config.account_param,
            self.config.account_names,
            required=self.config.account_required,
        )
        return types.ListToolsResult(
            tools=[types.Tool.model_validate(t) for t in injected]
        )

    async def _on_call_tool(self, ctx, params) -> types.CallToolResult:
        self._client_session = getattr(ctx, "session", self._client_session)
        name = params.name
        arguments = dict(params.arguments or {})
        account = arguments.pop(self.config.account_param, None)
        if account is None:
            if self.config.default_account is None:
                raise MissingAccountError(self.config.account_param, name)
            account = self.config.default_account
        account = str(account)
        if account not in self.config.accounts:
            raise UnknownAccountError(account, self.config.account_names)

        result = await self.pool.call_tool(account, name, arguments)
        return types.CallToolResult.model_validate(result)
