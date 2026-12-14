"""Shared test helpers.

The upstream fixture is the official, off-the-shelf
``@modelcontextprotocol/server-everything`` (installed as a devDependency of
``node/``). It runs fully offline and exposes a ``get-env`` tool returning the
server process environment, which we use to prove that a call was routed to the
intended account. Tests never touch the network.
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PY_SRC = REPO_ROOT / "python" / "src"

_DEFAULT_EVERYTHING = (
    REPO_ROOT
    / "node"
    / "node_modules"
    / "@modelcontextprotocol"
    / "server-everything"
    / "dist"
    / "index.js"
)


def everything_bin() -> str:
    return os.environ.get("MCP_MULTIAUTH_EVERYTHING", str(_DEFAULT_EVERYTHING))


def require_everything() -> None:
    if not Path(everything_bin()).exists():
        pytest.skip(
            "fixture @modelcontextprotocol/server-everything not installed; "
            "run `npm install` in the node/ directory"
        )


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_port(port: int, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError(f"server on port {port} did not start")


class HttpUpstream:
    """A local `server-everything` instance over sse or streamableHttp."""

    def __init__(self, transport: str, account_id: str):
        assert transport in ("sse", "streamableHttp")
        self.transport = transport
        self.account_id = account_id
        self.port = free_port()
        self.proc: subprocess.Popen | None = None

    def start(self) -> "HttpUpstream":
        env = {**os.environ, "PORT": str(self.port), "ACCOUNT_ID": self.account_id}
        self.proc = subprocess.Popen(
            ["node", everything_bin(), self.transport],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        _wait_port(self.port)
        return self

    @property
    def url(self) -> str:
        suffix = "/sse" if self.transport == "sse" else "/mcp"
        return f"http://127.0.0.1:{self.port}{suffix}"

    def stop(self) -> None:
        if self.proc is None:
            return
        with contextlib.suppress(Exception):
            os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
        with contextlib.suppress(Exception):
            self.proc.wait(timeout=5)


@contextlib.contextmanager
def http_upstream(transport: str, account_id: str):
    server = HttpUpstream(transport, account_id).start()
    try:
        yield server
    finally:
        server.stop()


def stdio_config(account_ids: list[str], **overrides) -> dict:
    cfg = {
        "server": {
            "name": "everything-multi",
            "transport": "stdio",
            "command": "node",
            "args": [everything_bin()],
            "env": {"ACCOUNT_ID": "{account.id}"},
        },
        "accounts": {aid: {"id": aid} for aid in account_ids},
        "logging": {"level": "ERROR"},
    }
    cfg.update(overrides)
    return cfg


@contextlib.asynccontextmanager
async def proxy_session(config: dict, env: dict | None = None):
    """Spawn the proxy as a stdio subprocess and yield a connected ClientSession."""
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    fd, path = tempfile.mkstemp(suffix=".json", prefix="mma-")
    os.close(fd)
    with open(path, "w") as fh:
        json.dump(config, fh)
    process_env = {**os.environ, **(env or {})}
    # Only force the source tree when that is what the test process imported;
    # with an installed wheel the subprocess must import the wheel.
    import mcp_multiauth

    if PY_SRC in Path(mcp_multiauth.__file__).resolve().parents:
        process_env["PYTHONPATH"] = str(PY_SRC)
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_multiauth", "--config", path],
        env=process_env,
    )
    try:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    finally:
        with contextlib.suppress(OSError):
            os.unlink(path)


def env_from_result(result) -> dict:
    """Extract the JSON dict returned by the `get-env` tool."""
    return json.loads(result.content[0].text)
