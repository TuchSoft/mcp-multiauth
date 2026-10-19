/**
 * Configuration loading, validation and per-account resolution
 * (mirrors python/src/mcp_multiauth/config.py).
 */

import { readFileSync } from "node:fs";
import { homedir } from "node:os";

import { buildAuthFields } from "./auth.js";
import { ConfigError } from "./errors.js";
import { resolve } from "./template.js";

export const TRANSPORTS = ["stdio", "sse", "streamable-http"];
export const DEFAULT_ACCOUNT_PARAM = "account";

function asStrMap(value, what) {
  if (value === undefined || value === null) return {};
  if (typeof value !== "object" || Array.isArray(value)) {
    throw new ConfigError(`'${what}' must be an object of strings`);
  }
  const out = {};
  for (const [k, v] of Object.entries(value)) out[String(k)] = String(v);
  return out;
}

function asStrList(value, what) {
  if (value === undefined || value === null) return [];
  if (!Array.isArray(value)) throw new ConfigError(`'${what}' must be an array`);
  return value.map(String);
}

function validateSpec(spec) {
  if (spec.transport === "stdio") {
    if (!spec.command) throw new ConfigError("stdio transport requires a non-empty 'command'");
    if (spec.url || Object.keys(spec.headers).length || Object.keys(spec.query).length) {
      throw new ConfigError("stdio transport does not accept 'url'/'headers'/'query'");
    }
  } else {
    if (!spec.url) throw new ConfigError(`${spec.transport} transport requires a non-empty 'url'`);
    if (
      spec.command ||
      spec.args.length ||
      Object.keys(spec.env).length ||
      spec.cwd
    ) {
      throw new ConfigError(
        `${spec.transport} transport does not accept 'command'/'args'/'env'/'cwd'`,
      );
    }
  }
}

function buildSpec(transport, serverRaw, accountName, account) {
  const resolvedRaw = resolve(serverRaw, accountName, account);
  if (typeof resolvedRaw !== "object" || resolvedRaw === null) {
    throw new ConfigError("'server' must be an object");
  }
  const resolved = { ...resolvedRaw };
  const auth = resolved.auth;
  delete resolved.auth;

  let additions = { headers: {}, query: {}, env: {}, args: [] };
  if (auth !== undefined) additions = buildAuthFields(auth, transport);

  const headers = { ...additions.headers, ...asStrMap(resolved.headers, "server.headers") };
  const query = { ...additions.query, ...asStrMap(resolved.query, "server.query") };
  const env = { ...additions.env, ...asStrMap(resolved.env, "server.env") };
  const args = [...asStrList(resolved.args, "server.args"), ...additions.args];

  const spec = {
    transport,
    command: resolved.command !== undefined && resolved.command !== null ? String(resolved.command) : null,
    args,
    env,
    cwd: resolved.cwd !== undefined && resolved.cwd !== null ? String(resolved.cwd) : null,
    url: resolved.url !== undefined && resolved.url !== null ? String(resolved.url) : null,
    headers,
    query,
  };
  validateSpec(spec);
  return spec;
}

function buildPool(raw) {
  if (raw === undefined || raw === null) raw = {};
  if (typeof raw !== "object" || Array.isArray(raw)) {
    throw new ConfigError("'pool' must be an object");
  }
  const num = (key, def) => {
    if (!(key in raw)) return def;
    const n = Number(raw[key]);
    if (Number.isNaN(n)) throw new ConfigError(`invalid 'pool.${key}': not a number`);
    return n;
  };
  const pool = {
    max: num("max", 32),
    idleTtlSeconds: num("idleTtlSeconds", 120),
    backoffBaseSeconds: num("backoffBaseSeconds", 1),
    backoffMaxSeconds: num("backoffMaxSeconds", 30),
    callTimeoutSeconds: num("callTimeoutSeconds", 100),
  };
  if (!Number.isInteger(pool.max) || pool.max < 1) {
    throw new ConfigError("pool.max must be an integer >= 1");
  }
  return pool;
}

export class Config {
  constructor({ serverName, accountParam, defaultAccount, accounts, pool, logLevel, logFile }) {
    this.serverName = serverName;
    this.accountParam = accountParam;
    this.defaultAccount = defaultAccount;
    this.accounts = accounts;
    this.pool = pool;
    this.logLevel = logLevel;
    this.logFile = logFile;
  }

  get accountNames() {
    return Object.keys(this.accounts).sort();
  }

  get accountRequired() {
    return this.defaultAccount === null || this.defaultAccount === undefined;
  }
}

export function fromDict(raw) {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
    throw new ConfigError("config root must be a JSON object");
  }
  const serverRaw = raw.server;
  if (typeof serverRaw !== "object" || serverRaw === null || Array.isArray(serverRaw)) {
    throw new ConfigError("config requires a 'server' object");
  }
  const transport = serverRaw.transport;
  if (!TRANSPORTS.includes(transport)) {
    throw new ConfigError(
      `server.transport must be one of ${TRANSPORTS.join(", ")}, got '${transport}'`,
    );
  }

  const accountsRaw = raw.accounts;
  if (typeof accountsRaw !== "object" || accountsRaw === null || Array.isArray(accountsRaw) || !Object.keys(accountsRaw).length) {
    throw new ConfigError("config requires a non-empty 'accounts' object");
  }
  for (const [name, account] of Object.entries(accountsRaw)) {
    if (typeof account !== "object" || account === null || Array.isArray(account)) {
      throw new ConfigError(`account '${name}' must be an object`);
    }
  }

  const accountParam = raw.accountParam ?? DEFAULT_ACCOUNT_PARAM;
  if (typeof accountParam !== "string" || !accountParam) {
    throw new ConfigError("'accountParam' must be a non-empty string");
  }

  const defaultAccount = raw.defaultAccount ?? null;
  if (defaultAccount !== null) {
    if (typeof defaultAccount !== "string") {
      throw new ConfigError("'defaultAccount' must be a string");
    }
    if (!(defaultAccount in accountsRaw)) {
      throw new ConfigError(`'defaultAccount' '${defaultAccount}' is not one of the accounts`);
    }
  }

  const accounts = {};
  for (const name of Object.keys(accountsRaw).sort()) {
    accounts[name] = { name, spec: buildSpec(transport, serverRaw, name, accountsRaw[name]) };
  }

  const loggingRaw = raw.logging ?? {};
  if (typeof loggingRaw !== "object" || loggingRaw === null) {
    throw new ConfigError("'logging' must be an object");
  }

  const serverName = serverRaw.name || "mcp-multiauth";
  return new Config({
    serverName: String(serverName),
    accountParam,
    defaultAccount,
    accounts,
    pool: buildPool(raw.pool),
    logLevel: String(loggingRaw.level ?? "INFO"),
    logFile: loggingRaw.file ?? null,
  });
}

export function loadConfig(path) {
  const expanded = path.startsWith("~") ? homedir() + path.slice(1) : path;
  let text;
  try {
    text = readFileSync(expanded, "utf8");
  } catch (err) {
    throw new ConfigError(`cannot read config file '${path}': ${err.message}`);
  }
  let raw;
  try {
    raw = JSON.parse(text);
  } catch (err) {
    throw new ConfigError(`config file '${path}' is not valid JSON: ${err.message}`);
  }
  return fromDict(raw);
}
