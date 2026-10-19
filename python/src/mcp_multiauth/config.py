"""Configuration loading, validation and per-account resolution.

A config file describes exactly one upstream server *type* plus N accounts,
each differing only in credentials. See ``docs/configuration.md`` for the full
reference.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .auth import build_auth_fields
from .errors import ConfigError
from .template import resolve

TRANSPORTS = ("stdio", "sse", "streamable-http")

DEFAULT_ACCOUNT_PARAM = "account"


@dataclass
class PoolConfig:
    max: int = 32
    idle_ttl_seconds: float = 120.0
    backoff_base_seconds: float = 1.0
    backoff_max_seconds: float = 30.0
    call_timeout_seconds: float = 100.0


@dataclass
class ServerSpec:
    transport: str = "stdio"
    command: str | None = None
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    cwd: str | None = None
    url: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    query: dict[str, str] = field(default_factory=dict)


@dataclass
class AccountConfig:
    name: str
    spec: ServerSpec


@dataclass
class Config:
    server_name: str
    account_param: str
    default_account: str | None
    accounts: dict[str, AccountConfig]
    pool: PoolConfig
    log_level: str = "INFO"
    log_file: str | None = None

    @property
    def account_names(self) -> list[str]:
        return sorted(self.accounts)

    @property
    def account_required(self) -> bool:
        return self.default_account is None


def _as_str_map(value: Any, what: str) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise ConfigError(f"'{what}' must be an object of strings")
    return {str(k): str(v) for k, v in value.items()}


def _as_str_list(value: Any, what: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ConfigError(f"'{what}' must be an array")
    return [str(v) for v in value]


def _build_spec(transport: str, server_raw: dict, account_name: str, account: dict) -> ServerSpec:
    resolved = resolve(server_raw, account_name, account)
    if not isinstance(resolved, dict):
        raise ConfigError("'server' must be an object")
    resolved = dict(resolved)
    auth = resolved.pop("auth", None)

    additions = {"headers": {}, "query": {}, "env": {}, "args": []}
    if auth is not None:
        additions = build_auth_fields(auth, transport)

    headers = {**additions["headers"], **_as_str_map(resolved.get("headers"), "server.headers")}
    query = {**additions["query"], **_as_str_map(resolved.get("query"), "server.query")}
    env = {**additions["env"], **_as_str_map(resolved.get("env"), "server.env")}
    args = _as_str_list(resolved.get("args"), "server.args") + list(additions["args"])

    command = resolved.get("command")
    cwd = resolved.get("cwd")
    url = resolved.get("url")

    spec = ServerSpec(
        transport=transport,
        command=str(command) if command is not None else None,
        args=args,
        env=env,
        cwd=str(cwd) if cwd is not None else None,
        url=str(url) if url is not None else None,
        headers=headers,
        query=query,
    )
    _validate_spec(spec)
    return spec


def _validate_spec(spec: ServerSpec) -> None:
    if spec.transport == "stdio":
        if not spec.command:
            raise ConfigError("stdio transport requires a non-empty 'command'")
        if spec.url or spec.headers or spec.query:
            raise ConfigError(
                "stdio transport does not accept 'url'/'headers'/'query'"
            )
    else:
        if not spec.url:
            raise ConfigError(
                f"{spec.transport} transport requires a non-empty 'url'"
            )
        if spec.command or spec.args or spec.env or spec.cwd:
            raise ConfigError(
                f"{spec.transport} transport does not accept "
                "'command'/'args'/'env'/'cwd'"
            )


def _build_pool(raw: dict) -> PoolConfig:
    if not isinstance(raw, dict):
        raise ConfigError("'pool' must be an object")
    pool = PoolConfig()
    try:
        if "max" in raw:
            pool.max = int(raw["max"])
        if "idleTtlSeconds" in raw:
            pool.idle_ttl_seconds = float(raw["idleTtlSeconds"])
        if "backoffBaseSeconds" in raw:
            pool.backoff_base_seconds = float(raw["backoffBaseSeconds"])
        if "backoffMaxSeconds" in raw:
            pool.backoff_max_seconds = float(raw["backoffMaxSeconds"])
        if "callTimeoutSeconds" in raw:
            pool.call_timeout_seconds = float(raw["callTimeoutSeconds"])
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"invalid 'pool' value: {exc}") from exc
    if pool.max < 1:
        raise ConfigError("pool.max must be >= 1")
    return pool


def from_dict(raw: dict) -> Config:
    if not isinstance(raw, dict):
        raise ConfigError("config root must be a JSON object")

    server_raw = raw.get("server")
    if not isinstance(server_raw, dict):
        raise ConfigError("config requires a 'server' object")

    transport = server_raw.get("transport")
    if transport not in TRANSPORTS:
        raise ConfigError(
            f"server.transport must be one of {', '.join(TRANSPORTS)}, got '{transport}'"
        )

    accounts_raw = raw.get("accounts")
    if not isinstance(accounts_raw, dict) or not accounts_raw:
        raise ConfigError("config requires a non-empty 'accounts' object")
    for name, account in accounts_raw.items():
        if not isinstance(account, dict):
            raise ConfigError(f"account '{name}' must be an object")

    account_param = raw.get("accountParam", DEFAULT_ACCOUNT_PARAM)
    if not isinstance(account_param, str) or not account_param:
        raise ConfigError("'accountParam' must be a non-empty string")

    default_account = raw.get("defaultAccount")
    if default_account is not None:
        if not isinstance(default_account, str):
            raise ConfigError("'defaultAccount' must be a string")
        if default_account not in accounts_raw:
            raise ConfigError(
                f"'defaultAccount' '{default_account}' is not one of the accounts"
            )

    accounts: dict[str, AccountConfig] = {}
    for name in sorted(accounts_raw):
        spec = _build_spec(transport, server_raw, name, accounts_raw[name])
        accounts[name] = AccountConfig(name=name, spec=spec)

    logging_raw = raw.get("logging") or {}
    if not isinstance(logging_raw, dict):
        raise ConfigError("'logging' must be an object")

    server_name = raw.get("server", {}).get("name") or "mcp-multiauth"
    return Config(
        server_name=str(server_name),
        account_param=account_param,
        default_account=default_account,
        accounts=accounts,
        pool=_build_pool(raw.get("pool") or {}),
        log_level=str(logging_raw.get("level", "INFO")),
        log_file=logging_raw.get("file") or None,
    )


def load(path: str) -> Config:
    try:
        text = Path(path).expanduser().read_text()
    except OSError as exc:
        raise ConfigError(f"cannot read config file '{path}': {exc}") from exc
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"config file '{path}' is not valid JSON: {exc}") from exc
    return from_dict(raw)
