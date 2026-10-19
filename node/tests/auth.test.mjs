// Scenario A-*: `auth` block -> transport fields (mirrors python/tests/test_auth.py).

import { test } from "node:test";
import assert from "node:assert/strict";

import { buildAuthFields } from "../src/auth.js";
import { AuthError } from "../src/errors.js";

test("A-01 bearer", () => {
  const out = buildAuthFields({ type: "bearer", token: "T" }, "streamable-http");
  assert.equal(out.headers.Authorization, "Bearer T");
});

test("A-02 api key header", () => {
  const out = buildAuthFields(
    { type: "apiKey", in: "header", name: "X-API-Key", value: "K" },
    "streamable-http",
  );
  assert.equal(out.headers["X-API-Key"], "K");
});

test("A-03 api key query", () => {
  const out = buildAuthFields(
    { type: "apiKey", in: "query", name: "key", value: "K" },
    "sse",
  );
  assert.equal(out.query.key, "K");
});

test("A-04 api key cookie", () => {
  const out = buildAuthFields(
    { type: "apiKey", in: "cookie", name: "sid", value: "K" },
    "streamable-http",
  );
  assert.equal(out.headers.Cookie, "sid=K");
});

test("A-05 basic", () => {
  const out = buildAuthFields({ type: "basic", username: "u", password: "p" }, "sse");
  assert.equal(
    out.headers.Authorization,
    "Basic " + Buffer.from("u:p").toString("base64"),
  );
});

test("A-06 custom header", () => {
  const out = buildAuthFields({ type: "header", headers: { "X-A": "1", "X-B": "2" } }, "sse");
  assert.deepEqual(out.headers, { "X-A": "1", "X-B": "2" });
});

test("A-07 env stdio", () => {
  const out = buildAuthFields({ type: "env", env: { API_KEY: "K" } }, "stdio");
  assert.deepEqual(out.env, { API_KEY: "K" });
});

test("A-08 args stdio", () => {
  const out = buildAuthFields({ type: "args", args: ["--token", "K"] }, "stdio");
  assert.deepEqual(out.args, ["--token", "K"]);
});

test("A-09 env on http is error", () => {
  assert.throws(() => buildAuthFields({ type: "env", env: { A: "1" } }, "sse"), AuthError);
});

test("A-10 header on stdio is error", () => {
  assert.throws(() => buildAuthFields({ type: "bearer", token: "T" }, "stdio"), AuthError);
});

test("A-11 unknown type is error", () => {
  assert.throws(() => buildAuthFields({ type: "nope" }, "sse"), AuthError);
});

test("A-12 missing required field is error", () => {
  assert.throws(() => buildAuthFields({ type: "bearer" }, "sse"), AuthError);
});
