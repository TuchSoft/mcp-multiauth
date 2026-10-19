/**
 * Shared test helpers (mirrors python/tests/support.py).
 *
 * The upstream fixture is the official @modelcontextprotocol/server-everything,
 * run fully offline. Its `get-env` tool returns the server process environment,
 * which proves which account a call was routed to. Tests never touch the network.
 */

import { spawn } from "node:child_process";
import { createConnection, createServer } from "node:net";
import { existsSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";

const HERE = dirname(fileURLToPath(import.meta.url));
export const REPO_ROOT = join(HERE, "..", "..");
export const NODE_DIR = join(HERE, "..");
export const CLI_PATH = join(NODE_DIR, "src", "cli.js");

const DEFAULT_EVERYTHING = join(
  REPO_ROOT,
  "node",
  "node_modules",
  "@modelcontextprotocol",
  "server-everything",
  "dist",
  "index.js",
);

export function everythingBin() {
  return process.env.MCP_MULTIAUTH_EVERYTHING || DEFAULT_EVERYTHING;
}

export function requireEverything(t) {
  if (!existsSync(everythingBin())) {
    t.skip(
      "fixture @modelcontextprotocol/server-everything not installed; run `npm install` in node/",
    );
    return false;
  }
  return true;
}

export function freePort() {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.unref();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

function waitPort(port, timeoutMs = 20000) {
  const deadline = Date.now() + timeoutMs;
  return new Promise((resolve, reject) => {
    const probe = () => {
      const conn = createConnection({ port, host: "127.0.0.1" });
      conn.once("connect", () => {
        conn.destroy();
        resolve();
      });
      conn.once("error", () => {
        conn.destroy();
        if (Date.now() > deadline) reject(new Error(`server on port ${port} did not start`));
        else setTimeout(probe, 50);
      });
    };
    probe();
  });
}

/** A local `server-everything` instance over sse or streamableHttp. */
export class HttpUpstream {
  constructor(transport, accountId) {
    this.transport = transport; // "sse" | "streamableHttp"
    this.accountId = accountId;
    this.port = null;
    this.proc = null;
  }

  async start() {
    this.port = await freePort();
    this.proc = spawn(process.execPath, [everythingBin(), this.transport], {
      env: { ...process.env, PORT: String(this.port), ACCOUNT_ID: this.accountId },
      stdio: "ignore",
    });
    await waitPort(this.port);
    return this;
  }

  get url() {
    const suffix = this.transport === "sse" ? "/sse" : "/mcp";
    return `http://127.0.0.1:${this.port}${suffix}`;
  }

  async stop() {
    if (!this.proc) return;
    this.proc.kill("SIGTERM");
    await new Promise((resolve) => {
      this.proc.once("exit", resolve);
      setTimeout(resolve, 3000);
    });
  }
}

export async function withHttpUpstream(transport, accountId, fn) {
  const server = await new HttpUpstream(transport, accountId).start();
  try {
    return await fn(server);
  } finally {
    await server.stop();
  }
}

export function stdioConfig(accountIds, overrides = {}) {
  return {
    server: {
      name: "everything-multi",
      transport: "stdio",
      command: process.execPath,
      args: [everythingBin()],
      env: { ACCOUNT_ID: "{account.id}" },
    },
    accounts: Object.fromEntries(accountIds.map((id) => [id, { id }])),
    logging: { level: "ERROR" },
    ...overrides,
  };
}

/** Spawn the proxy as a stdio subprocess and return a connected Client. */
export async function proxyClient(config) {
  const dir = mkdtempSync(join(tmpdir(), "mma-"));
  const path = join(dir, "config.json");
  writeFileSync(path, JSON.stringify(config));

  const transport = new StdioClientTransport({
    command: process.execPath,
    args: [CLI_PATH, "--config", path],
    env: { ...process.env },
    stderr: "ignore",
  });
  const client = new Client(
    { name: "mma-test-client", version: "1.0.0" },
    { capabilities: {} },
  );
  await client.connect(transport);
  return client;
}

export function envFromResult(result) {
  return JSON.parse(result.content[0].text);
}
