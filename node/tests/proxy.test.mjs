// Scenario P-*: end-to-end proxy over stdio (mirrors python/tests/test_proxy.py).

import { test } from "node:test";
import assert from "node:assert/strict";

import { envFromResult, proxyClient, requireEverything, stdioConfig } from "./support.mjs";

async function toolsByName(client) {
  const result = await client.listTools();
  return Object.fromEntries(result.tools.map((t) => [t.name, t]));
}

test("P-01 account injected on every tool", async (t) => {
  if (!requireEverything(t)) return;
  const client = await proxyClient(stdioConfig(["alpha", "beta"]));
  try {
    const tools = await toolsByName(client);
    assert.ok(Object.keys(tools).length, "expected tools from fixture");
    for (const tool of Object.values(tools)) {
      const schema = tool.inputSchema;
      assert.ok(schema.properties.account, `${tool.name} missing account`);
      assert.deepEqual(schema.properties.account.enum, ["alpha", "beta"]);
      assert.ok(schema.required.includes("account"));
      assert.equal(Object.keys(schema.properties)[0], "account");
      assert.equal(schema.required[0], "account");
    }
  } finally {
    await client.close();
  }
});

test("P-02 routes to correct account", async (t) => {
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

test("P-03 missing account is error", async (t) => {
  if (!requireEverything(t)) return;
  const client = await proxyClient(stdioConfig(["alpha"]));
  try {
    await assert.rejects(
      client.callTool({ name: "echo", arguments: { message: "hi" } }),
      (err) => {
        assert.match(err.message, /account/);
        assert.match(err.message, /required/);
        return true;
      },
    );
  } finally {
    await client.close();
  }
});

test("P-04 unknown account is error", async (t) => {
  if (!requireEverything(t)) return;
  const client = await proxyClient(stdioConfig(["alpha", "beta"]));
  try {
    await assert.rejects(
      client.callTool({ name: "echo", arguments: { account: "ghost", message: "hi" } }),
      (err) => {
        assert.match(err.message, /ghost/);
        assert.match(err.message, /alpha/);
        assert.match(err.message, /beta/);
        return true;
      },
    );
  } finally {
    await client.close();
  }
});

test("P-05 default account routing and optional param", async (t) => {
  if (!requireEverything(t)) return;
  const config = stdioConfig(["alpha", "beta"], { defaultAccount: "alpha" });
  const client = await proxyClient(config);
  try {
    const tools = await toolsByName(client);
    assert.ok(!(tools["get-env"].inputSchema.required ?? []).includes("account"));
    const res = await client.callTool({ name: "get-env", arguments: {} });
    assert.equal(envFromResult(res).ACCOUNT_ID, "alpha");
  } finally {
    await client.close();
  }
});

test("P-06 result passthrough", async (t) => {
  if (!requireEverything(t)) return;
  const client = await proxyClient(stdioConfig(["alpha"]));
  try {
    const res = await client.callTool({
      name: "echo",
      arguments: { account: "alpha", message: "hello-world" },
    });
    assert.equal(res.content[0].text, "Echo: hello-world");
  } finally {
    await client.close();
  }
});
