"""Convenience `auth` block -> concrete transport fields.

This is sugar over the templating layer: instead of hand-writing a header/env
entry, a user writes ``"auth": {"type": "bearer", "token": "{account.token}"}``.
Values arrive here already resolved for the current account.

Supported types:

- ``bearer`` : ``{"token": "..."}``                -> ``Authorization: Bearer <token>``
- ``apiKey`` : ``{"in": "header|query|cookie", "name": "...", "value": "..."}``
- ``basic``  : ``{"username": "...", "password": "..."}`` -> ``Authorization: Basic ...``
- ``header`` : ``{"headers": {...}}``              -> arbitrary headers
- ``env``    : ``{"env": {...}}``                  -> stdio only
- ``args``   : ``{"args": [...]}``                 -> stdio only
"""

from __future__ import annotations

import base64
from typing import Any

from .errors import AuthError

_STDIO = "stdio"


def _require(auth: dict, key: str, atype: str) -> Any:
    if key not in auth:
        raise AuthError(f"auth type '{atype}' requires field '{key}'")
    return auth[key]


def build_auth_fields(auth: dict, transport: str) -> dict:
    """Return ``{"headers": {}, "query": {}, "env": {}, "args": []}`` additions."""
    if not isinstance(auth, dict):
        raise AuthError("'auth' must be an object")
    atype = auth.get("type")
    if not atype:
        raise AuthError("'auth' requires a 'type'")

    headers: dict[str, str] = {}
    query: dict[str, str] = {}
    env: dict[str, str] = {}
    args: list[str] = []

    if atype == "bearer":
        headers["Authorization"] = "Bearer " + str(_require(auth, "token", atype))
    elif atype == "apiKey":
        where = auth.get("in", "header")
        name = str(_require(auth, "name", atype))
        value = str(_require(auth, "value", atype))
        if where == "header":
            headers[name] = value
        elif where == "query":
            query[name] = value
        elif where == "cookie":
            existing = headers.get("Cookie", "")
            pair = f"{name}={value}"
            headers["Cookie"] = f"{existing}; {pair}" if existing else pair
        else:
            raise AuthError(
                f"auth type 'apiKey' field 'in' must be header|query|cookie, got '{where}'"
            )
    elif atype == "basic":
        user = str(_require(auth, "username", atype))
        password = str(_require(auth, "password", atype))
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        headers["Authorization"] = "Basic " + token
    elif atype == "header":
        extra = auth.get("headers")
        if not isinstance(extra, dict) or not extra:
            raise AuthError("auth type 'header' requires a non-empty 'headers' object")
        headers.update({k: str(v) for k, v in extra.items()})
    elif atype == "env":
        extra = auth.get("env")
        if not isinstance(extra, dict) or not extra:
            raise AuthError("auth type 'env' requires a non-empty 'env' object")
        env.update({k: str(v) for k, v in extra.items()})
    elif atype == "args":
        extra = auth.get("args")
        if not isinstance(extra, list) or not extra:
            raise AuthError("auth type 'args' requires a non-empty 'args' array")
        args.extend(str(v) for v in extra)
    else:
        raise AuthError(
            "auth type must be one of bearer|apiKey|basic|header|env|args, "
            f"got '{atype}'"
        )

    if transport != _STDIO and (env or args):
        raise AuthError(
            "auth types 'env' and 'args' can only be used with the stdio transport"
        )
    if transport == _STDIO and (headers or query):
        raise AuthError(
            "auth types using headers/query can only be used with an http transport"
        )

    return {"headers": headers, "query": query, "env": env, "args": args}
