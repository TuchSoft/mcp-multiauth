"""Logging helpers.

stdout is the MCP JSON-RPC channel, so every log line MUST go to stderr (or an
optional file). URLs are redacted and repeated identical records are throttled.
Secrets (tokens, env values, file contents) are never logged.
"""

from __future__ import annotations

import logging
import logging.handlers
import time
from urllib.parse import urlsplit, urlunsplit

LOGGER_NAME = "mcp-multiauth"


class _Throttle(logging.Filter):
    """Allow at most one identical record per window to bound log growth."""

    def __init__(self, window: float = 5.0):
        super().__init__()
        self.window = window
        self._seen: dict[tuple, list] = {}

    def filter(self, record: logging.LogRecord) -> bool:
        key = (record.levelno, record.getMessage())
        now = time.time()
        entry = self._seen.get(key)
        if entry is None or now - entry[0] >= self.window:
            self._seen[key] = [now, 1]
            return True
        entry[1] += 1
        return entry[1] <= 1


def redact_url(url: str) -> str:
    """Strip embedded credentials from a URL before logging."""
    try:
        parts = urlsplit(url)
        if parts.username or parts.password:
            host = parts.hostname or ""
            if parts.port:
                host += ":" + str(parts.port)
            netloc = ("***@" + host) if parts.username else host
            return urlunsplit(
                (parts.scheme, netloc, parts.path, parts.query, parts.fragment)
            )
    except Exception:
        pass
    return url


def configure(level: str = "INFO", file: str | None = None) -> logging.Logger:
    """Install a stderr (or rotating-file) handler on the package logger."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.handlers.clear()
    logger.propagate = False
    if file:
        handler: logging.Handler = logging.handlers.RotatingFileHandler(
            file, maxBytes=1_000_000, backupCount=3
        )
    else:
        import sys

        handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    handler.addFilter(_Throttle())
    logger.addHandler(handler)
    return logger


def get_logger() -> logging.Logger:
    return logging.getLogger(LOGGER_NAME)
