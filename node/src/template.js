/**
 * Per-account placeholder resolution (mirrors python/src/mcp_multiauth/template.py).
 *
 * Grammar:
 *   {account.FIELD[.SUB...]}  account value (type-preserving when alone in a string)
 *   ${ENV_VAR} / ${ENV_VAR:-default}   environment variable
 *   {file:/path} / {file:/path#raw}    file contents (trimmed / verbatim)
 *   {{ and }}  literal braces
 */

import { readFileSync } from "node:fs";
import { homedir } from "node:os";

import { ConfigError } from "./errors.js";

const LBRACE = "\u0000<<LBRACE>>\u0000";
const RBRACE = "\u0000<<RBRACE>>\u0000";

const ENV_RE = /\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}/g;
const FILE_RE = /\{file:([^}#]+?)(#raw)?\}/g;
const ACCOUNT_RE = /\{account\.([A-Za-z0-9_.\-]+)\}/g;

function protect(text) {
  return text.split("{{").join(LBRACE).split("}}").join(RBRACE);
}

function restore(text) {
  return text.split(LBRACE).join("{").split(RBRACE).join("}");
}

function stringify(value) {
  if (typeof value === "string") return value;
  if (value === null || value === undefined) return "";
  if (typeof value === "object") return JSON.stringify(value);
  if (typeof value === "boolean") return value ? "true" : "false";
  return String(value);
}

function lookup(accountName, account, path) {
  let cur = account;
  for (const part of path.split(".")) {
    if (typeof cur !== "object" || cur === null || !(part in cur)) {
      throw new ConfigError(`account '${accountName}' is missing field '${path}'`);
    }
    cur = cur[part];
  }
  return cur;
}

function readFile(path, raw) {
  const expanded = path.startsWith("~") ? homedir() + path.slice(1) : path;
  let text;
  try {
    text = readFileSync(expanded, "utf8");
  } catch (err) {
    throw new ConfigError(`cannot read file '${path}': ${err.message}`);
  }
  return raw ? text : text.trim();
}

function resolveEnvAndFile(text, accountName) {
  let out = text.replace(ENV_RE, (_m, name, def) => {
    if (name in process.env) return process.env[name];
    if (def !== undefined) return def;
    throw new ConfigError(
      `account '${accountName}': environment variable '${name}' is not set (and no default was provided)`,
    );
  });
  out = out.replace(FILE_RE, (_m, path, raw) => readFile(path, Boolean(raw)));
  return out;
}

function resolveAccountValue(value, accountName, account) {
  if (typeof value === "string") {
    return restore(resolveEnvAndFile(protect(value), accountName));
  }
  if (Array.isArray(value)) {
    return value.map((v) => resolveAccountValue(v, accountName, account));
  }
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([k, v]) => [
        k,
        resolveAccountValue(v, accountName, account),
      ]),
    );
  }
  return value;
}

function resolveString(text, accountName, account) {
  const protectedText = protect(text);
  const identical = /^\{account\.([A-Za-z0-9_.\-]+)\}$/.exec(protectedText.trim());
  if (identical) {
    const raw = lookup(accountName, account, identical[1]);
    return resolveAccountValue(raw, accountName, account);
  }
  let out = protectedText.replace(ACCOUNT_RE, (_m, path) => {
    const raw = lookup(accountName, account, path);
    return stringify(resolveAccountValue(raw, accountName, account));
  });
  out = resolveEnvAndFile(out, accountName);
  return restore(out);
}

export function resolve(value, accountName, account) {
  if (typeof value === "string") return resolveString(value, accountName, account);
  if (Array.isArray(value)) {
    return value.map((v) => resolve(v, accountName, account));
  }
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([k, v]) => [k, resolve(v, accountName, account)]),
    );
  }
  return value;
}
