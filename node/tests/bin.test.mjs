// Scenario B-*: the published bin entry (mirrors how npm links node_modules/.bin).

import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, symlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

import { CLI_PATH, NODE_DIR } from "./support.mjs";

const PKG = JSON.parse(readFileSync(join(NODE_DIR, "package.json"), "utf8"));

/** npm installs `bin` as a symlink named like the package, not as the file path. */
function binSymlink() {
  const dir = mkdtempSync(join(tmpdir(), "mma-bin-"));
  const link = join(dir, "mcp-multiauth");
  symlinkSync(CLI_PATH, link);
  return link;
}

function run(script, args) {
  return execFileSync(process.execPath, [script, ...args], { encoding: "utf8" });
}

test("B-01 bin symlink prints version", () => {
  assert.equal(run(binSymlink(), ["--version"]).trim(), `mcp-multiauth ${PKG.version}`);
});

test("B-02 bin symlink prints help", () => {
  const out = run(binSymlink(), ["--help"]);
  assert.match(out, /^Usage: mcp-multiauth --config <path>/);
  assert.match(out, /--config/);
});

test("B-03 version constant matches package.json", () => {
  assert.equal(run(CLI_PATH, ["--version"]).trim(), `mcp-multiauth ${PKG.version}`);
});
