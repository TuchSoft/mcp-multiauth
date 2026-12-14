/**
 * Transport-agnostic upstream client (mirrors python/src/mcp_multiauth/upstream.py).
 *
 * One Upstream = one connection to one account's real MCP server, over stdio,
 * SSE, or streamable HTTP.
 */

import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import { SSEClientTransport } from "@modelcontextprotocol/sdk/client/sse.js";
import { StreamableHTTPClientTransport } from "@modelcontextprotocol/sdk/client/streamableHttp.js";
import { ToolListChangedNotificationSchema } from "@modelcontextprotocol/sdk/types.js";

import { UpstreamError } from "./errors.js";
import { log, redactUrl } from "./log.js";

const VERSION = "1.0.2";

function finalUrl(url, query) {
  if (!query || !Object.keys(query).length) return url;
  const u = new URL(url);
  for (const [k, v] of Object.entries(query)) u.searchParams.set(k, v);
  return u.toString();
}

export class Upstream {
  constructor(accountName, spec, callTimeout = 100, onToolsChanged = null) {
    this.accountName = accountName;
    this.spec = spec;
    this.callTimeout = callTimeout;
    this.onToolsChanged = onToolsChanged;
    this.client = null;
    this.closed = true;
    this.lastUsed = 0;
  }

  async connect() {
    const transport = this._makeTransport();
    const client = new Client(
      { name: "mcp-multiauth", version: VERSION },
      { capabilities: {} },
    );
    client.setNotificationHandler(ToolListChangedNotificationSchema, () => {
      if (this.onToolsChanged) this.onToolsChanged();
    });
    await client.connect(transport);
    this.client = client;
    this.closed = false;
  }

  _makeTransport() {
    const spec = this.spec;
    if (spec.transport === "stdio") {
      return new StdioClientTransport({
        command: spec.command,
        args: spec.args,
        env: { ...process.env, ...spec.env },
        cwd: spec.cwd ?? undefined,
      });
    }
    const headers = Object.keys(spec.headers).length ? spec.headers : undefined;
    const url = finalUrl(spec.url, spec.query);
    if (spec.transport === "sse") {
      return new SSEClientTransport(new URL(url), {
        requestInit: headers ? { headers } : undefined,
      });
    }
    if (spec.transport === "streamable-http") {
      return new StreamableHTTPClientTransport(new URL(url), {
        requestInit: headers ? { headers } : undefined,
      });
    }
    throw new UpstreamError(`unsupported transport '${spec.transport}'`);
  }

  alive() {
    return !this.closed && this.client !== null;
  }

  async close() {
    this.closed = true;
    const client = this.client;
    this.client = null;
    if (client) {
      try {
        await client.close();
      } catch (err) {
        log.debug(`error closing upstream ${this.accountName}: ${err.message}`);
      }
    }
  }

  async listTools() {
    const session = this._requireClient();
    const tools = [];
    let cursor;
    do {
      const res = await session.listTools(cursor ? { cursor } : undefined, {
        timeout: this.callTimeout * 1000,
      });
      tools.push(...(res.tools ?? []));
      cursor = res.nextCursor;
    } while (cursor);
    return tools;
  }

  async callTool(name, args) {
    const session = this._requireClient();
    return await session.callTool({ name, arguments: args }, undefined, {
      timeout: this.callTimeout * 1000,
    });
  }

  _requireClient() {
    if (this.client === null) {
      throw new UpstreamError(`upstream for account '${this.accountName}' is not connected`);
    }
    return this.client;
  }

  describe() {
    if (this.spec.transport === "stdio") {
      return `stdio:${this.spec.command} ${this.spec.args.join(" ")}`.trim();
    }
    return `${this.spec.transport}:${redactUrl(this.spec.url ?? "")}`;
  }
}
