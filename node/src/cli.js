#!/usr/bin/env node
/**
 * Command line entry point: run the stdio proxy
 * (mirrors python/src/mcp_multiauth/cli.py).
 */

import { realpathSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";

import { loadConfig } from "./config.js";
import { configure, log } from "./log.js";
import { Pool } from "./pool.js";
import { buildServer, VERSION } from "./proxy.js";

export const CONFIG_ENV = "MCP_MULTIAUTH_CONFIG";

function parseArgs(argv) {
  const args = { config: null, logLevel: null, version: false, help: false };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "-c" || arg === "--config") args.config = argv[++i] ?? null;
    else if (arg === "--log-level") args.logLevel = argv[++i] ?? null;
    else if (arg === "--version" || arg === "-v") args.version = true;
    else if (arg === "--help" || arg === "-h") args.help = true;
    else if (arg.startsWith("--config=")) args.config = arg.slice("--config=".length);
    else if (arg.startsWith("--log-level=")) args.logLevel = arg.slice("--log-level=".length);
  }
  return args;
}

const HELP = `Usage: mcp-multiauth --config <path> [--log-level LEVEL]

Unify multiple accounts of the same MCP server behind one stdio MCP server,
adding an account parameter to every tool.

Options:
  -c, --config <path>   path to the JSON config file (or set ${CONFIG_ENV})
      --log-level <lvl> override logging level (DEBUG/INFO/WARNING/ERROR)
  -v, --version         print version
  -h, --help            print this help
`;

export async function main(argv = process.argv.slice(2)) {
  const args = parseArgs(argv);
  if (args.help) {
    process.stdout.write(HELP);
    return 0;
  }
  if (args.version) {
    process.stdout.write(`mcp-multiauth ${VERSION}\n`);
    return 0;
  }

  const path = args.config || process.env[CONFIG_ENV];
  if (!path) {
    console.error(
      `error: no config file given. Use --config PATH or set ${CONFIG_ENV}.`,
    );
    return 2;
  }

  let config;
  try {
    config = loadConfig(path);
  } catch (err) {
    console.error(`error: ${err.message}`);
    return 2;
  }

  configure(args.logLevel || config.logLevel, config.logFile);

  let server;
  const pool = new Pool(config, () => {
    try {
      server?.sendToolListChanged();
    } catch {
      /* best effort */
    }
  });
  server = buildServer(config, pool);
  pool.start();

  const transport = new StdioServerTransport();
  let shuttingDown = false;
  const shutdown = async (code = 0) => {
    if (shuttingDown) return;
    shuttingDown = true;
    await pool.closeAll();
    process.exit(code);
  };
  process.on("SIGTERM", () => void shutdown(0));
  process.on("SIGINT", () => void shutdown(0));
  server.onclose = () => void shutdown(0);

  await server.connect(transport);
  log.info(
    `started server=${config.serverName} accounts=[${config.accountNames.join(", ")}]`,
  );
  return 0;
}

/**
 * True when this file was executed directly. npm installs the package bin as a
 * symlink (node_modules/.bin/mcp-multiauth), so process.argv[1] can be a
 * different path than import.meta.url: compare the resolved real paths.
 */
function isEntryPoint() {
  if (!process.argv[1]) return false;
  try {
    return import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href;
  } catch {
    return false;
  }
}

if (isEntryPoint()) {
  main()
    .then((code) => {
      if (code) process.exit(code);
    })
    .catch((err) => {
      console.error(err);
      process.exit(1);
    });
}
