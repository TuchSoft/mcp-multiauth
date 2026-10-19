/**
 * Per-account connection pool (mirrors python/src/mcp_multiauth/pool.py).
 *
 * Lazily opens one upstream per account, reuses it, evicts idle connections,
 * caps the pool size (LRU), and reconnects with bounded exponential backoff.
 */

import { UpstreamError } from "./errors.js";
import { log } from "./log.js";
import { Upstream } from "./upstream.js";

export class Pool {
  constructor(config, onToolsChanged = null) {
    this.config = config;
    this.onToolsChanged = onToolsChanged;
    this._upstreams = new Map();
    this._inflight = new Map();
    this._failures = new Map();
    this._toolsCache = null;
    this._timer = null;
  }

  start(idleIntervalSeconds = 5.0) {
    this._timer = setInterval(
      () => void this._idleTick(),
      idleIntervalSeconds * 1000,
    );
    if (this._timer.unref) this._timer.unref();
  }

  count() {
    return this._upstreams.size;
  }

  connectedAccounts() {
    return [...this._upstreams.keys()].sort();
  }

  _notifyToolsChanged() {
    this._toolsCache = null;
    if (this.onToolsChanged) {
      try {
        this.onToolsChanged();
      } catch (err) {
        log.debug(`onToolsChanged callback failed: ${err.message}`);
      }
    }
  }

  async get(account) {
    if (!(account in this.config.accounts)) {
      throw new UpstreamError(`unknown account '${account}'`);
    }
    const existing = this._upstreams.get(account);
    if (existing && existing.alive()) {
      existing.lastUsed = Date.now();
      return existing;
    }
    if (existing) {
      this._upstreams.delete(account);
      await existing.close();
    }
    if (this._inflight.has(account)) return this._inflight.get(account);
    const promise = this._connect(account);
    this._inflight.set(account, promise);
    try {
      return await promise;
    } finally {
      this._inflight.delete(account);
    }
  }

  async _connect(account) {
    await this._enforceCap();
    await this._backoff(account);
    const spec = this.config.accounts[account].spec;
    const up = new Upstream(
      account,
      spec,
      this.config.pool.callTimeoutSeconds,
      () => this._notifyToolsChanged(),
    );
    try {
      await up.connect();
    } catch (err) {
      this._failures.set(account, (this._failures.get(account) ?? 0) + 1);
      await up.close();
      throw new UpstreamError(
        `could not connect to account '${account}' (${up.describe()}): ${err.message}`,
      );
    }
    this._failures.set(account, 0);
    up.lastUsed = Date.now();
    this._upstreams.set(account, up);
    log.info(`connected account=${account} upstream=${up.describe()}`);
    return up;
  }

  async _enforceCap() {
    const cap = this.config.pool.max;
    while (this._upstreams.size >= cap && this._upstreams.size > 0) {
      let victim = null;
      let oldest = Infinity;
      for (const [name, up] of this._upstreams) {
        if (up.lastUsed < oldest) {
          oldest = up.lastUsed;
          victim = name;
        }
      }
      log.warn(`pool at cap=${cap}, evicting LRU account=${victim}`);
      const evicted = this._upstreams.get(victim);
      this._upstreams.delete(victim);
      await evicted.close();
    }
  }

  async _backoff(account) {
    const n = this._failures.get(account) ?? 0;
    if (n <= 0) return;
    const delay = Math.min(
      this.config.pool.backoffBaseSeconds * 2 ** (n - 1),
      this.config.pool.backoffMaxSeconds,
    );
    log.warn(`backoff account=${account}: sleeping ${delay.toFixed(1)}s (failures=${n})`);
    await new Promise((resolve) => setTimeout(resolve, delay * 1000));
  }

  async _drop(account, expected = null) {
    const up = this._upstreams.get(account);
    if (!up || (expected && up !== expected)) return;
    this._upstreams.delete(account);
    await up.close();
  }

  async tools() {
    if (this._toolsCache) return this._toolsCache;
    const anchor = this.config.accountNames[0];
    const up = await this.get(anchor);
    this._toolsCache = await up.listTools();
    return this._toolsCache;
  }

  invalidateTools() {
    this._toolsCache = null;
  }

  async callTool(account, name, args) {
    let up = await this.get(account);
    try {
      return await up.callTool(name, args);
    } catch (err) {
      log.warn(
        `call '${name}' on account=${account} failed (${err.message}); reconnecting and retrying once`,
      );
      await this._drop(account, up);
      up = await this.get(account);
      return await up.callTool(name, args);
    }
  }

  async _idleTick() {
    const ttl = this.config.pool.idleTtlSeconds * 1000;
    const now = Date.now();
    for (const [name, up] of [...this._upstreams.entries()]) {
      if (now - up.lastUsed > ttl) {
        log.info(`evicting idle account=${name}`);
        this._upstreams.delete(name);
        await up.close();
      }
    }
  }

  async closeAll() {
    if (this._timer) {
      clearInterval(this._timer);
      this._timer = null;
    }
    const ups = [...this._upstreams.values()];
    this._upstreams.clear();
    await Promise.all(ups.map((up) => up.close()));
  }
}
