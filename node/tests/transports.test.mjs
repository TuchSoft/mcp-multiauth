// Scenario X-*: routing over every upstream transport (mirrors python/tests/test_transports.py).

import { test } from "node:test";
import assert from "node:assert/strict";

import {
  envFromResult,
  proxyClient,
  requireEverything,
  stdioConfig,
  withHttpUpstream,
} from "./support.mjs";

function httpConfig(transport, alpha, beta) {
  return {
    server: {
      name: "everything-http",
      transport,
      url: "{account.url}",
      headers: { "X-Account": "{account.id}" },
    },
    accounts: {
      alpha: { id: "alpha", url: alpha },
      beta: { id: "beta", url: beta },
    },
    logging: { level: "ERROR" },
  };
}

test("X-01 stdio routing", async (t) => {
  if (!requireEverything(t)) return;
  const client = await proxyClient(stdioConfig(["alpha", "beta"]));
  try {
    for (const account of ["alpha", "beta"]) {
      const res = await client.callTool({ name: "get-env", arguments: { account } });
      assert.equal(envFromResult(res).ACCOUNT_ID, account);
    }
  } finally {
    await client.close();
  }
});

test("X-02 sse routing", async (t) => {
  if (!requireEverything(t)) return;
  await withHttpUpstream("sse", "alpha", async (a) => {
    await withHttpUpstream("sse", "beta", async (b) => {
      const client = await proxyClient(httpConfig("sse", a.url, b.url));
      try {
        for (const account of ["alpha", "beta"]) {
          const res = await client.callTool({ name: "get-env", arguments: { account } });
          assert.equal(envFromResult(res).ACCOUNT_ID, account);
        }
      } finally {
        await client.close();
      }
    });
  });
});

test("X-03 streamable http routing", async (t) => {
  if (!requireEverything(t)) return;
  await withHttpUpstream("streamableHttp", "alpha", async (a) => {
    await withHttpUpstream("streamableHttp", "beta", async (b) => {
      const client = await proxyClient(httpConfig("streamable-http", a.url, b.url));
      try {
        for (const account of ["alpha", "beta"]) {
          const res = await client.callTool({ name: "get-env", arguments: { account } });
          assert.equal(envFromResult(res).ACCOUNT_ID, account);
        }
      } finally {
        await client.close();
      }
    });
  });
});
