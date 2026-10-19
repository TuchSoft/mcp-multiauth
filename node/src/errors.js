/**
 * Typed errors for mcp-multiauth (mirrors python/src/mcp_multiauth/errors.py).
 *
 * All errors are subclasses of MultiAuthError so the proxy can turn any of them
 * into a clean JSON-RPC error without leaking stack traces or secrets.
 */

export class MultiAuthError extends Error {
  constructor(message) {
    super(message);
    this.name = this.constructor.name;
  }
}

export class ConfigError extends MultiAuthError {}

export class AuthError extends ConfigError {}

export class UnknownAccountError extends MultiAuthError {
  constructor(account, known) {
    const knownText = known.length ? known.join(", ") : "(none)";
    super(`unknown account '${account}'. Valid accounts: ${knownText}`);
    this.account = account;
    this.known = known;
  }
}

export class MissingAccountError extends MultiAuthError {
  constructor(param, tool) {
    super(`${tool}: '${param}' parameter is required and was not provided`);
    this.param = param;
    this.tool = tool;
  }
}

export class UpstreamError extends MultiAuthError {}
