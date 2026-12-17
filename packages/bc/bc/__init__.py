"""Shared Business Central connector (used by the portal and by Sauti)."""
from .client import BCClient, get_client
from .errors import BCError
from .odata import eq, quote

__all__ = ["BCClient", "get_client", "BCError", "eq", "quote"]
