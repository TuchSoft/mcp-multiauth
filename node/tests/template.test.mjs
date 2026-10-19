// Scenario T-*: placeholder resolution (mirrors python/tests/test_template.py).

import { test } from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { resolve } from "../src/template.js";
import { ConfigError } from "../src/errors.js";

test("T-01 whole account token preserves type", () => {
  const account = { port: 8080, enabled: true, name: "alpha" };
  assert.equal(resolve("{account.port}", "a", account), 8080);
  assert.equal(resolve("{account.enabled}", "a", account), true);
  assert.equal(resolve("{account.name}", "a", account), "alpha");
});

test("T-02 nested account field", () => {
  assert.equal(resolve("{account.oauth.token}", "a", { oauth: { token: "s" } }), "s");
});

test("T-03 embedded account field is stringified", () => {
  const account = { host: "example.com", port: 443 };
  assert.equal(
    resolve("https://{account.host}:{account.port}/mcp", "a", account),
    "https://example.com:443/mcp",
  );
});

test("T-04 missing account field is config error", () => {
  assert.throws(() => resolve("{account.nope}", "alpha", { id: "x" }), (err) => {
    assert.ok(err instanceof ConfigError);
    assert.match(err.message, /alpha/);
    assert.match(err.message, /nope/);
    return true;
  });
});

test("T-05 env var and default", () => {
  process.env.MMA_TEST_TOKEN = "abc";
  assert.equal(resolve("${MMA_TEST_TOKEN}", "a", {}), "abc");
  assert.equal(resolve("${MMA_MISSING:-fallback}", "a", {}), "fallback");
  delete process.env.MMA_TEST_TOKEN;
});

test("T-06 missing env without default is error", () => {
  delete process.env.MMA_DEFINITELY_MISSING;
  assert.throws(() => resolve("${MMA_DEFINITELY_MISSING}", "a", {}), ConfigError);
});

test("T-07 file token trims and raw", () => {
  const dir = mkdtempSync(join(tmpdir(), "mma-t-"));
  const f = join(dir, "secret.txt");
  writeFileSync(f, "  topsecret \n");
  assert.equal(resolve(`{file:${f}}`, "a", {}), "topsecret");
  assert.equal(resolve(`{file:${f}#raw}`, "a", {}), "  topsecret \n");
});

test("T-08 file token inside account value", () => {
  const dir = mkdtempSync(join(tmpdir(), "mma-t-"));
  const f = join(dir, "key");
  writeFileSync(f, "from-file");
  assert.equal(resolve("{account.apiKey}", "a", { apiKey: `{file:${f}}` }), "from-file");
});

test("T-09 escape braces", () => {
  assert.equal(resolve("{{literal}}", "a", {}), "{literal}");
});

test("T-10 recurses through containers", () => {
  process.env.MMA_TEST_HOST = "h";
  const out = resolve(
    { url: "http://${MMA_TEST_HOST}/x", args: ["--token", "{account.tok}"], nested: [{ k: "{account.tok}" }] },
    "a",
    { tok: "T" },
  );
  assert.deepEqual(out, {
    url: "http://h/x",
    args: ["--token", "T"],
    nested: [{ k: "T" }],
  });
  delete process.env.MMA_TEST_HOST;
});

test("T-11 non-strings pass through", () => {
  assert.equal(resolve(42, "a", {}), 42);
  assert.equal(resolve(null, "a", {}), null);
  assert.deepEqual(resolve([1, 2], "a", {}), [1, 2]);
});
