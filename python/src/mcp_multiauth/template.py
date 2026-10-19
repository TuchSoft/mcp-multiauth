"""Per-account placeholder resolution ("the precise auth layer").

Every string in the upstream `server` definition may contain placeholders that
are resolved for each account right before the connection is opened. This is
what lets one config describe N differently-authenticated connections to the
same server type.

Grammar (applied recursively to strings inside dicts/lists):

1. ``{account.FIELD[.SUB...]}``  -> a value from the account object. Nested
   fields are supported (``{account.oauth.token}``). If the *whole* string is a
   single account reference, the raw value is returned with its original type
   (number/bool/object preserved); otherwise it is stringified. The referenced
   value may itself contain ``${ENV}`` / ``{file:...}`` placeholders, which are
   resolved too (so ``"apiKey": "{file:~/.secrets/x}"`` works).
2. ``${ENV_VAR}`` / ``${ENV_VAR:-default}`` -> process environment variable.
   Missing without a default is a config error.
3. ``{file:/path}`` -> file contents with trailing whitespace trimmed;
   ``{file:/path#raw}`` keeps the file verbatim. ``~`` is expanded.
4. ``{{`` and ``}}`` are literal braces.
5. Non-string scalars (numbers, booleans, null) are returned unchanged.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from .errors import ConfigError

_LBRACE = "\x00<<LBRACE>>\x00"
_RBRACE = "\x00<<RBRACE>>\x00"

_ENV_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")
_FILE_RE = re.compile(r"\{file:([^}#]+?)(#raw)?\}")
_ACCOUNT_RE = re.compile(r"\{account\.([A-Za-z0-9_.\-]+)\}")


def _protect(text: str) -> str:
    return text.replace("{{", _LBRACE).replace("}}", _RBRACE)


def _restore(text: str) -> str:
    return text.replace(_LBRACE, "{").replace(_RBRACE, "}")


def _stringify(value: Any) -> str:
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return json.dumps(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _lookup(account_name: str, account: dict, path: str) -> Any:
    cur: Any = account
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            raise ConfigError(
                f"account '{account_name}' is missing field '{path}'"
            )
        cur = cur[part]
    return cur


def _read_file(path: str, raw: bool) -> str:
    expanded = os.path.expanduser(path)
    try:
        text = Path(expanded).read_text()
    except OSError as exc:
        raise ConfigError(f"cannot read file '{path}': {exc}") from exc
    return text if raw else text.strip()


def _resolve_env_and_file(text: str, account_name: str, account: dict) -> str:
    def env_repl(match: re.Match) -> str:
        name, default = match.group(1), match.group(2)
        if name in os.environ:
            return os.environ[name]
        if default is not None:
            return default
        raise ConfigError(
            f"account '{account_name}': environment variable '{name}' is not set "
            f"(and no default was provided)"
        )

    def file_repl(match: re.Match) -> str:
        return _read_file(match.group(1), bool(match.group(2)))

    return _FILE_RE.sub(file_repl, _ENV_RE.sub(env_repl, text))


def _resolve_account_value(value: Any, account_name: str, account: dict) -> Any:
    """Resolve env/file placeholders inside an account field's own value.

    Account references (``{account.*}``) are intentionally *not* expanded here
    to avoid self-referential recursion.
    """
    if isinstance(value, str):
        return _restore(_resolve_env_and_file(_protect(value), account_name, account))
    if isinstance(value, list):
        return [_resolve_account_value(v, account_name, account) for v in value]
    if isinstance(value, dict):
        return {
            k: _resolve_account_value(v, account_name, account)
            for k, v in value.items()
        }
    return value


def _resolve_string(text: str, account_name: str, account: dict) -> Any:
    protected = _protect(text)
    single = _ACCOUNT_RE.fullmatch(protected.strip())
    if single:
        raw = _lookup(account_name, account, single.group(1))
        return _resolve_account_value(raw, account_name, account)

    def account_repl(match: re.Match) -> str:
        raw = _lookup(account_name, account, match.group(1))
        resolved = _resolve_account_value(raw, account_name, account)
        return _stringify(resolved)

    protected = _ACCOUNT_RE.sub(account_repl, protected)
    protected = _resolve_env_and_file(protected, account_name, account)
    return _restore(protected)


def resolve(value: Any, account_name: str, account: dict) -> Any:
    """Recursively resolve placeholders in *value* for the given account."""
    if isinstance(value, str):
        return _resolve_string(value, account_name, account)
    if isinstance(value, list):
        return [resolve(v, account_name, account) for v in value]
    if isinstance(value, dict):
        return {k: resolve(v, account_name, account) for k, v in value.items()}
    return value
