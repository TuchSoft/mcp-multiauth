/**
 * Logging helpers (mirrors python/src/mcp_multiauth/log.py).
 *
 * stdout is the MCP JSON-RPC channel, so every log line goes to stderr. URLs are
 * redacted and repeated identical records are throttled. Secrets are never logged.
 */

import { appendFileSync } from "node:fs";

const LEVELS = { DEBUG: 10, INFO: 20, WARNING: 30, WARN: 30, ERROR: 40 };

let currentLevel = LEVELS.INFO;
let logFile = null;
const seen = new Map();

export function configure(level = "INFO", file = null) {
  currentLevel = LEVELS[String(level).toUpperCase()] ?? LEVELS.INFO;
  logFile = file ?? null;
}

function throttled(key, windowMs = 5000) {
  const now = Date.now();
  const last = seen.get(key) ?? 0;
  if (now - last >= windowMs) {
    seen.set(key, now);
    return false;
  }
  return true;
}

function emit(level, args) {
  if ((LEVELS[level] ?? 0) < currentLevel) return;
  const message = args
    .map((a) => (typeof a === "string" ? a : safeStringify(a)))
    .join(" ");
  if (throttled(`${level}:${message}`)) return;
  const line = `${new Date().toISOString()} ${level} mcp-multiauth: ${message}`;
  if (logFile) {
    try {
      appendFileSync(logFile, line + "\n");
      return;
    } catch {
      /* fall through to stderr */
    }
  }
  console.error(line);
}

function safeStringify(value) {
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

export const log = {
  debug: (...a) => emit("DEBUG", a),
  info: (...a) => emit("INFO", a),
  warn: (...a) => emit("WARNING", a),
  error: (...a) => emit("ERROR", a),
};

export function redactUrl(url) {
  try {
    const u = new URL(url);
    if (u.username || u.password) {
      return `${u.protocol}//***@${u.host}${u.pathname}${u.search}${u.hash}`;
    }
  } catch {
    /* not a URL */
  }
  return url;
}
