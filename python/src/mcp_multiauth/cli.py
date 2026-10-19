"""Command line entry point: run the stdio proxy."""

from __future__ import annotations

import argparse
import os
import signal
import sys

import anyio

from .config import load
from .errors import ConfigError
from .log import configure, get_logger
from .pool import Pool
from .proxy import VERSION, Proxy

log = get_logger()

CONFIG_ENV = "MCP_MULTIAUTH_CONFIG"


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="mcp-multiauth",
        description=(
            "Unify multiple accounts of the same MCP server behind one stdio "
            "MCP server, adding an account parameter to every tool."
        ),
    )
    parser.add_argument(
        "-c",
        "--config",
        help=f"path to the JSON config file (or set {CONFIG_ENV})",
    )
    parser.add_argument("--log-level", help="override logging level (DEBUG/INFO/...)")
    parser.add_argument("--version", action="version", version=f"mcp-multiauth {VERSION}")
    return parser.parse_args(argv)


async def _watch_signals(task_group) -> None:
    with anyio.open_signal_receiver(signal.SIGTERM, signal.SIGINT) as signals:
        async for signum in signals:
            log.info("received signal %s, shutting down", signum)
            task_group.cancel_scope.cancel()
            return


async def _serve(config) -> None:
    holder: dict = {}
    pool = Pool(config, on_tools_changed=lambda: holder["proxy"].notify_tools_changed())
    proxy = Proxy(config, pool)
    holder["proxy"] = proxy

    log.info(
        "starting server=%s accounts=%s transport=%s",
        config.server_name,
        config.account_names,
        next(iter(config.accounts.values())).spec.transport,
    )
    try:
        from mcp.server.stdio import stdio_server

        async with anyio.create_task_group() as tg:
            await pool.start(tg)
            tg.start_soon(_watch_signals, tg)
            async with stdio_server() as (read, write):
                await proxy.server.run(
                    read, write, proxy.initialization_options()
                )
            tg.cancel_scope.cancel()
    finally:
        await pool.close_all()


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    path = args.config or os.environ.get(CONFIG_ENV)
    if not path:
        print(
            f"error: no config file given. Use --config PATH or set {CONFIG_ENV}.",
            file=sys.stderr,
        )
        return 2
    try:
        config = load(path)
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    configure(args.log_level or config.log_level, config.log_file)
    try:
        anyio.run(_serve, config)
    except KeyboardInterrupt:  # pragma: no cover
        pass
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
