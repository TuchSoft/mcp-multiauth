// Scenario L-*: per-account pool lifecycle (mirrors python/tests/test_pool.py).

import { test } from "node:test";
import assert from "node:assert/strict";
import { setTimeout as sleep } from "node:timers/promises";

import { fromDict } from "../src/config.js";
import { Pool } from "../src/pool.js";
import { everythingBin, requireEverything } from "./support.mjs";

function config(accountIds, poolOverrides = {}) {
  return fromDict({
    server: {
      name: "everything-multi",
      transport: "stdio",
      command: process.execPath,
      args: [everythingBin()],
      env: { ACCOUNT_ID: "{account.id}" },
    },
    accounts: Object.fromEntries(accountIds.map((id) => [id, { id }])),
    pool: poolOverrides,
  });
}

async function withPool(cfg, idleInterval = 5, fn) {
  const pool = new Pool(cfg);
  pool.start(idleInterval);
  try {
    return await fn(pool);
  } finally {
    await pool.closeAll();
  }
}

test("L-01 lazy and reuse", async (t) => {
  if (!requireEverything(t)) return;
  await withPool(config(["alpha", "beta"]), 5, async (pool) => {
    assert.equal(pool.count(), 0);
    const first = await pool.get("alpha");
    assert.equal(pool.count(), 1);
    const again = await pool.get("alpha");
    assert.equal(again, first);
    assert.deepEqual(pool.connectedAccounts(), ["alpha"]);
  });
});

test("L-02 idle eviction", async (t) => {
  if (!requireEverything(t)) return;
  await withPool(config(["alpha"], { idleTtlSeconds: 0.2 }), 0.05, async (pool) => {
    await pool.get("alpha");
    assert.equal(pool.count(), 1);
    await sleep(600);
    assert.equal(pool.count(), 0);
  });
});

test("L-03 max cap LRU eviction", async (t) => {
  if (!requireEverything(t)) return;
  await withPool(config(["a", "b", "c"], { max: 2 }), 5, async (pool) => {
    await pool.get("a");
    await pool.get("b");
    assert.deepEqual(pool.connectedAccounts(), ["a", "b"]);
    await pool.get("c");
    assert.equal(pool.count(), 2);
    assert.deepEqual(pool.connectedAccounts(), ["b", "c"]);
  });
});

test("L-04 reconnect after drop", async (t) => {
  if (!requireEverything(t)) return;
  await withPool(config(["alpha"]), 5, async (pool) => {
    const first = await pool.get("alpha");
    await pool._drop("alpha", first);
    assert.equal(pool.count(), 0);
    const second = await pool.get("alpha");
    assert.notEqual(second, first);
  });
});

test("L-05 account failure is reported", async () => {
  const cfg = fromDict({
    server: {
      transport: "stdio",
      command: process.execPath,
      args: ["/nonexistent/definitely-not-here.js"],
    },
    accounts: { bad: {} },
    pool: { backoffBaseSeconds: 0 },
  });
  await withPool(cfg, 5, async (pool) => {
    await assert.rejects(pool.get("bad"));
  });
});
