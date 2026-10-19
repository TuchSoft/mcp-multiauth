"""Scenario L-*: per-account pool lifecycle."""

from __future__ import annotations

import contextlib

import anyio
import pytest

from mcp_multiauth.config import from_dict
from mcp_multiauth.pool import Pool
from tests.support import everything_bin, require_everything


def _config(account_ids, **pool_overrides):
    return from_dict(
        {
            "server": {
                "name": "everything-multi",
                "transport": "stdio",
                "command": "node",
                "args": [everything_bin()],
                "env": {"ACCOUNT_ID": "{account.id}"},
            },
            "accounts": {aid: {"id": aid} for aid in account_ids},
            "pool": pool_overrides,
        }
    )


@contextlib.asynccontextmanager
async def _pool(config, idle_interval: float = 5.0):
    async with anyio.create_task_group() as tg:
        pool = Pool(config)
        await pool.start(tg, idle_interval)
        try:
            yield pool
        finally:
            await pool.close_all()
            tg.cancel_scope.cancel()


async def test_l01_lazy_and_reuse():
    require_everything()
    async with _pool(_config(["alpha", "beta"])) as pool:
        assert pool.count() == 0
        first = await pool.get("alpha")
        assert pool.count() == 1
        again = await pool.get("alpha")
        assert again is first
        assert pool.connected_accounts() == ["alpha"]


async def test_l02_idle_eviction():
    require_everything()
    async with _pool(_config(["alpha"], idleTtlSeconds=0.2), idle_interval=0.05) as pool:
        await pool.get("alpha")
        assert pool.count() == 1
        await anyio.sleep(0.6)
        assert pool.count() == 0


async def test_l03_max_cap_lru_eviction():
    require_everything()
    async with _pool(_config(["a", "b", "c"], max=2)) as pool:
        await pool.get("a")
        await pool.get("b")
        assert pool.connected_accounts() == ["a", "b"]
        await pool.get("c")
        assert pool.count() == 2
        assert pool.connected_accounts() == ["b", "c"]


async def test_l04_reconnect_after_drop():
    require_everything()
    async with _pool(_config(["alpha"])) as pool:
        first = await pool.get("alpha")
        await pool._drop("alpha", first)
        assert pool.count() == 0
        second = await pool.get("alpha")
        assert second is not first


async def test_l05_account_failure_is_reported():
    require_everything()
    cfg = from_dict(
        {
            "server": {
                "transport": "stdio",
                "command": "node",
                "args": ["/nonexistent/definitely-not-here.js"],
            },
            "accounts": {"bad": {}},
            "pool": {"backoffBaseSeconds": 0},
        }
    )
    async with _pool(cfg) as pool:
        with pytest.raises(Exception):
            await pool.get("bad")
