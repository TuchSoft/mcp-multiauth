"""Per-account connection pool.

Lazily starts one upstream actor per account, reuses it, evicts idle
connections, caps the pool size (LRU), and reconnects with bounded exponential
backoff. Mirrors the lifecycle of the reference n8n/brevo wrappers, made
transport-agnostic and async.
"""

from __future__ import annotations

import time
from typing import Any, Callable

import anyio

from .config import Config
from .errors import UpstreamError
from .log import get_logger
from .upstream import Upstream

log = get_logger()


class Pool:
    def __init__(
        self,
        config: Config,
        on_tools_changed: Callable[[], None] | None = None,
    ):
        self.config = config
        self.on_tools_changed = on_tools_changed
        self._upstreams: dict[str, Upstream] = {}
        self._locks: dict[str, anyio.Lock] = {}
        self._failures: dict[str, int] = {}
        self._tools_cache: list[dict] | None = None
        self._tools_lock = anyio.Lock()
        self._task_group: anyio.abc.TaskGroup | None = None

    # -- helpers ---------------------------------------------------------
    def _lock(self, account: str) -> anyio.Lock:
        lock = self._locks.get(account)
        if lock is None:
            lock = anyio.Lock()
            self._locks[account] = lock
        return lock

    def count(self) -> int:
        return len(self._upstreams)

    def connected_accounts(self) -> list[str]:
        return sorted(self._upstreams)

    def _notify_tools_changed(self) -> None:
        self._tools_cache = None
        if self.on_tools_changed:
            try:
                self.on_tools_changed()
            except Exception:  # pragma: no cover - best effort
                log.debug("on_tools_changed callback failed", exc_info=True)

    async def start(
        self, task_group: anyio.abc.TaskGroup, idle_interval: float = 5.0
    ) -> None:
        self._task_group = task_group
        task_group.start_soon(self.idler_loop, idle_interval, name="pool-idler")

    # -- connection lifecycle -------------------------------------------
    async def get(self, account: str) -> Upstream:
        if account not in self.config.accounts:
            raise UpstreamError(f"unknown account '{account}'")
        if self._task_group is None:
            raise UpstreamError("pool has not been started")
        async with self._lock(account):
            up = self._upstreams.get(account)
            if up is not None and up.alive():
                up.last_used = time.time()
                return up
            if up is not None:
                self._upstreams.pop(account, None)
                await up.close()

            await self._enforce_cap()
            await self._backoff(account)

            spec = self.config.accounts[account].spec
            up = Upstream(
                account,
                spec,
                call_timeout=self.config.pool.call_timeout_seconds,
                on_tools_changed=self._notify_tools_changed,
            )
            up.start(self._task_group)
            try:
                await up.wait_ready()
            except Exception:
                self._failures[account] = self._failures.get(account, 0) + 1
                await up.close()
                raise
            self._failures[account] = 0
            up.last_used = time.time()
            self._upstreams[account] = up
            log.info("connected account=%s upstream=%s", account, up.describe())
            return up

    async def _enforce_cap(self) -> None:
        cap = self.config.pool.max
        while len(self._upstreams) >= cap and self._upstreams:
            victim = min(
                self._upstreams,
                key=lambda name: self._upstreams[name].last_used,
            )
            log.warning("pool at cap=%d, evicting LRU account=%s", cap, victim)
            evicted = self._upstreams.pop(victim)
            await evicted.close()

    async def _backoff(self, account: str) -> None:
        n = self._failures.get(account, 0)
        if n <= 0:
            return
        delay = min(
            self.config.pool.backoff_base_seconds * (2 ** (n - 1)),
            self.config.pool.backoff_max_seconds,
        )
        log.warning("backoff account=%s: sleeping %.1fs (failures=%d)", account, delay, n)
        await anyio.sleep(delay)

    async def _drop(self, account: str, expected: Upstream | None = None) -> None:
        up = self._upstreams.get(account)
        if up is None or (expected is not None and up is not expected):
            return
        self._upstreams.pop(account, None)
        await up.close()

    # -- operations ------------------------------------------------------
    async def tools(self) -> list[dict]:
        """Return the (cached) raw tool schemas from the anchor account."""
        async with self._tools_lock:
            if self._tools_cache is not None:
                return self._tools_cache
            anchor = self.config.account_names[0]
            up = await self.get(anchor)
            self._tools_cache = await up.list_tools()
            return self._tools_cache

    def invalidate_tools(self) -> None:
        self._tools_cache = None

    async def call_tool(self, account: str, name: str, arguments: dict[str, Any]) -> dict:
        up = await self.get(account)
        try:
            return await up.call_tool(name, arguments)
        except UpstreamError:
            raise
        except Exception as exc:
            log.warning(
                "call '%s' on account=%s failed (%s); reconnecting and retrying once",
                name,
                account,
                exc,
            )
            await self._drop(account, up)
            up = await self.get(account)
            return await up.call_tool(name, arguments)

    # -- maintenance -----------------------------------------------------
    async def idler_loop(self, interval: float = 5.0) -> None:
        ttl = self.config.pool.idle_ttl_seconds
        while True:
            await anyio.sleep(interval)
            now = time.time()
            for name, up in list(self._upstreams.items()):
                if now - up.last_used > ttl:
                    log.info("evicting idle account=%s", name)
                    self._upstreams.pop(name, None)
                    await up.close()

    async def close_all(self) -> None:
        ups = list(self._upstreams.values())
        self._upstreams.clear()
        for up in ups:
            await up.close()
