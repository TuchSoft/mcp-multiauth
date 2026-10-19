/**
 * The downstream MCP server: injects the account parameter and routes calls
 * (mirrors python/src/mcp_multiauth/proxy.py).
 */

import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";

import { MissingAccountError, UnknownAccountError } from "./errors.js";

export const VERSION = "1.0.0";

export function injectAccount(tools, param, names, required) {
  return tools.map((tool) => {
    const copy = JSON.parse(JSON.stringify(tool));
    let schema =
      copy.inputSchema && typeof copy.inputSchema === "object" ? copy.inputSchema : {};
    const properties =
      schema.properties && typeof schema.properties === "object" ? schema.properties : {};
    schema.properties = {
      [param]: {
        type: "string",
        description: "Upstream account to route this call to",
        enum: names,
      },
      ...properties,
    };
    if (!schema.type) schema.type = "object";
    let req = (Array.isArray(schema.required) ? schema.required : []).filter(
      (r) => r !== param,
    );
    if (required) req = [param, ...req];
    if (req.length) schema.required = req;
    else delete schema.required;
    copy.inputSchema = schema;
    return copy;
  });
}

export function buildServer(config, pool) {
  const server = new Server(
    { name: config.serverName, version: VERSION },
    {
      capabilities: { tools: { listChanged: true } },
      instructions:
        "Multi-account proxy. Every tool takes a required " +
        `'${config.accountParam}' parameter selecting which upstream account the call is routed to.`,
    },
  );

  server.setRequestHandler(ListToolsRequestSchema, async () => ({
    tools: injectAccount(
      await pool.tools(),
      config.accountParam,
      config.accountNames,
      config.accountRequired,
    ),
  }));

  server.setRequestHandler(CallToolRequestSchema, async (request) => {
    const name = request.params.name;
    const args = { ...(request.params.arguments ?? {}) };
    let account = args[config.accountParam];
    delete args[config.accountParam];
    if (account === undefined) {
      if (config.defaultAccount === null) {
        throw new MissingAccountError(config.accountParam, name);
      }
      account = config.defaultAccount;
    }
    account = String(account);
    if (!(account in config.accounts)) {
      throw new UnknownAccountError(account, config.accountNames);
    }
    return await pool.callTool(account, name, args);
  });

  return server;
}
