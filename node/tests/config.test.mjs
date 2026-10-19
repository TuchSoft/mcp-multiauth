// Scenario C-*: config loading/validation (mirrors python/tests/test_config.py).

import { test } from "node:test";
import assert from "node:assert/strict";

import { fromDict } from "../src/config.js";
import { ConfigError } from "../src/errors.js";

test("C-01 valid stdio config", () => {
  const cfg = fromDict({
    server: {
      name: "x",
      transport: "stdio",
      command: "node",
      args: ["srv.js"],
      env: { ACCOUNT_ID: "{account.id}" },
    },
    accounts: { a: { id: "A" }, b: { id: "B" } },
  });
  assert.deepEqual(cfg.accountNames, ["a", "b"]);
  assert.equal(cfg.accountParam, "account");
  assert.equal(cfg.accountRequired, true);
  assert.equal(cfg.accounts.a.spec.env.ACCOUNT_ID, "A");
  assert.equal(cfg.accounts.b.spec.env.ACCOUNT_ID, "B");
});

test("C-02 valid http config with auth", () => {
  const cfg = fromDict({
    server: {
      name: "x",
      transport: "streamable-http",
      url: "{account.url}",
      auth: { type: "bearer", token: "{account.token}" },
    },
    accounts: {
      a: { url: "http://a/mcp", token: "TA" },
      b: { url: "http://b/mcp", token: "TB" },
    },
  });
  assert.equal(cfg.accounts.a.spec.url, "http://a/mcp");
  assert.equal(cfg.accounts.a.spec.headers.Authorization, "Bearer TA");
  assert.equal(cfg.accounts.b.spec.headers.Authorization, "Bearer TB");
});

test("C-03 default account makes param optional", () => {
  const cfg = fromDict({
    server: { transport: "stdio", command: "node" },
    accounts: { a: {}, b: {} },
    defaultAccount: "a",
  });
  assert.equal(cfg.defaultAccount, "a");
  assert.equal(cfg.accountRequired, false);
});

test("C-04 custom account param", () => {
  const cfg = fromDict({
    server: { transport: "stdio", command: "node" },
    accounts: { a: {} },
    accountParam: "instance",
  });
  assert.equal(cfg.accountParam, "instance");
});

test("C-05 missing server is error", () => {
  assert.throws(() => fromDict({ accounts: { a: {} } }), ConfigError);
});

test("C-06 bad transport is error", () => {
  assert.throws(
    () => fromDict({ server: { transport: "carrier-pigeon" }, accounts: { a: {} } }),
    ConfigError,
  );
});

test("C-07 empty accounts is error", () => {
  assert.throws(
    () => fromDict({ server: { transport: "stdio", command: "node" }, accounts: {} }),
    ConfigError,
  );
});

test("C-08 stdio requires command", () => {
  assert.throws(() => fromDict({ server: { transport: "stdio" }, accounts: { a: {} } }), ConfigError);
});

test("C-09 http requires url", () => {
  assert.throws(() => fromDict({ server: { transport: "sse" }, accounts: { a: {} } }), ConfigError);
});

test("C-10 stdio rejects url", () => {
  assert.throws(
    () =>
      fromDict({
        server: { transport: "stdio", command: "node", url: "http://x" },
        accounts: { a: {} },
      }),
    ConfigError,
  );
});

test("C-11 http rejects command", () => {
  assert.throws(
    () =>
      fromDict({
        server: { transport: "sse", url: "http://x", command: "node" },
        accounts: { a: {} },
      }),
    ConfigError,
  );
});

test("C-12 unknown default account is error", () => {
  assert.throws(
    () =>
      fromDict({
        server: { transport: "stdio", command: "node" },
        accounts: { a: {} },
        defaultAccount: "missing",
      }),
    ConfigError,
  );
});

test("C-13 explicit headers override auth", () => {
  const cfg = fromDict({
    server: {
      transport: "sse",
      url: "http://x",
      auth: { type: "bearer", token: "{account.token}" },
      headers: { Authorization: "Custom {account.token}" },
    },
    accounts: { a: { token: "T" } },
  });
  assert.equal(cfg.accounts.a.spec.headers.Authorization, "Custom T");
});

test("C-14 pool overrides", () => {
  const cfg = fromDict({
    server: { transport: "stdio", command: "node" },
    accounts: { a: {} },
    pool: {
      max: 3,
      idleTtlSeconds: 7,
      backoffBaseSeconds: 2,
      backoffMaxSeconds: 9,
      callTimeoutSeconds: 11,
    },
  });
  assert.equal(cfg.pool.max, 3);
  assert.equal(cfg.pool.idleTtlSeconds, 7);
  assert.equal(cfg.pool.backoffBaseSeconds, 2);
  assert.equal(cfg.pool.backoffMaxSeconds, 9);
  assert.equal(cfg.pool.callTimeoutSeconds, 11);
});

test("C-15 account must be object", () => {
  assert.throws(
    () => fromDict({ server: { transport: "stdio", command: "node" }, accounts: { a: "x" } }),
    ConfigError,
  );
});

test("C-16 auth args appended after explicit", () => {
  const cfg = fromDict({
    server: {
      transport: "stdio",
      command: "node",
      args: ["base"],
      auth: { type: "args", args: ["--token", "{account.token}"] },
    },
    accounts: { a: { token: "T" } },
  });
  assert.deepEqual(cfg.accounts.a.spec.args, ["base", "--token", "T"]);
});
