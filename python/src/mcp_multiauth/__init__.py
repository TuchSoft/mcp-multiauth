"""mcp-multiauth: unify multiple accounts of one MCP server behind stdio."""

from .config import Config, load
from .errors import (
    AuthError,
    ConfigError,
    MissingAccountError,
    MultiAuthError,
    UnknownAccountError,
    UpstreamError,
)

__all__ = [
    "Config",
    "load",
    "MultiAuthError",
    "ConfigError",
    "AuthError",
    "UnknownAccountError",
    "MissingAccountError",
    "UpstreamError",
]

__version__ = "1.0.0"
