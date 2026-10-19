/**
 * Convenience `auth` block -> transport fields (mirrors python/src/mcp_multiauth/auth.py).
 *
 * Values arrive already resolved for the current account.
 */

import { AuthError } from "./errors.js";

const STDIO = "stdio";

function require_(auth, key, atype) {
  if (!(key in auth)) throw new AuthError(`auth type '${atype}' requires field '${key}'`);
  return auth[key];
}

export function buildAuthFields(auth, transport) {
  if (typeof auth !== "object" || auth === null || Array.isArray(auth)) {
    throw new AuthError("'auth' must be an object");
  }
  const atype = auth.type;
  if (!atype) throw new AuthError("'auth' requires a 'type'");

  const headers = {};
  const query = {};
  const env = {};
  const args = [];

  if (atype === "bearer") {
    headers.Authorization = "Bearer " + String(require_(auth, "token", atype));
  } else if (atype === "apiKey") {
    const where = auth.in ?? "header";
    const name = String(require_(auth, "name", atype));
    const value = String(require_(auth, "value", atype));
    if (where === "header") headers[name] = value;
    else if (where === "query") query[name] = value;
    else if (where === "cookie") {
      const existing = headers.Cookie ?? "";
      const pair = `${name}=${value}`;
      headers.Cookie = existing ? `${existing}; ${pair}` : pair;
    } else {
      throw new AuthError(
        `auth type 'apiKey' field 'in' must be header|query|cookie, got '${where}'`,
      );
    }
  } else if (atype === "basic") {
    const user = String(require_(auth, "username", atype));
    const password = String(require_(auth, "password", atype));
    headers.Authorization =
      "Basic " + Buffer.from(`${user}:${password}`).toString("base64");
  } else if (atype === "header") {
    const extra = auth.headers;
    if (typeof extra !== "object" || extra === null || !Object.keys(extra).length) {
      throw new AuthError("auth type 'header' requires a non-empty 'headers' object");
    }
    for (const [k, v] of Object.entries(extra)) headers[k] = String(v);
  } else if (atype === "env") {
    const extra = auth.env;
    if (typeof extra !== "object" || extra === null || !Object.keys(extra).length) {
      throw new AuthError("auth type 'env' requires a non-empty 'env' object");
    }
    for (const [k, v] of Object.entries(extra)) env[k] = String(v);
  } else if (atype === "args") {
    const extra = auth.args;
    if (!Array.isArray(extra) || !extra.length) {
      throw new AuthError("auth type 'args' requires a non-empty 'args' array");
    }
    args.push(...extra.map(String));
  } else {
    throw new AuthError(
      `auth type must be one of bearer|apiKey|basic|header|env|args, got '${atype}'`,
    );
  }

  if (transport !== STDIO && (Object.keys(env).length || args.length)) {
    throw new AuthError(
      "auth types 'env' and 'args' can only be used with the stdio transport",
    );
  }
  if (transport === STDIO && (Object.keys(headers).length || Object.keys(query).length)) {
    throw new AuthError(
      "auth types using headers/query can only be used with an http transport",
    );
  }

  return { headers, query, env, args };
}
