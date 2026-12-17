"""Reads and validates all BC settings from environment variables (and backend/.env)."""
import os
import sys
from dataclasses import dataclass, field
from functools import lru_cache

from .errors import BCConfigError

SUPPORTED_AUTH_MODES = ("sspi", "basic", "oauth")
DEFAULT_OAUTH_SCOPE = "https://api.businesscentral.dynamics.com/.default"


def _env(name, default=""):
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class BCSettings:
    auth_mode: str
    base_url: str
    company_id: str
    company_name: str
    timeout: float
    cache_seconds: int
    allow_insecure_http: bool
    # Secrets: repr=False keeps them out of logs and tracebacks.
    username: str = field(default="", repr=False)
    password: str = field(default="", repr=False)
    tenant_id: str = field(default="", repr=False)
    client_id: str = field(default="", repr=False)
    client_secret: str = field(default="", repr=False)
    oauth_scope: str = DEFAULT_OAUTH_SCOPE


def _require(names):
    missing = [n for n in names if not _env(n)]
    if missing:
        raise BCConfigError("Missing required setting(s): " + ", ".join(missing))


def _to_float(name, default):
    try:
        return float(_env(name, default))
    except ValueError:
        raise BCConfigError(f"{name} must be a number.")


def _to_int(name, default):
    try:
        return int(_env(name, default))
    except ValueError:
        raise BCConfigError(f"{name} must be a whole number.")


def load_settings() -> BCSettings:
    """Build and validate settings. Raises BCConfigError with a clear message."""
    mode = _env("BC_AUTH_MODE", "sspi").lower()
    if mode not in SUPPORTED_AUTH_MODES:
        raise BCConfigError(
            f"Unsupported BC_AUTH_MODE '{mode}'. Use one of: {', '.join(SUPPORTED_AUTH_MODES)}."
        )

    _require(["BC_BASE_URL"])
    base_url = _env("BC_BASE_URL").rstrip("/")
    insecure_ok = _env("BC_ALLOW_INSECURE_HTTP", "false").lower() == "true"
    if not base_url.startswith(("http://", "https://")):
        raise BCConfigError("BC_BASE_URL must start with http:// or https://")
    if mode != "sspi" and base_url.startswith("http://") and not insecure_ok:
        raise BCConfigError(
            f"BC_AUTH_MODE={mode} sends secrets, so BC_BASE_URL must use https:// "
            "(set BC_ALLOW_INSECURE_HTTP=true only for a trusted test network)."
        )

    if not (_env("BC_COMPANY_ID") or _env("BC_COMPANY_NAME")):
        raise BCConfigError("Set BC_COMPANY_ID (preferred) or BC_COMPANY_NAME.")

    if mode == "sspi":
        if sys.platform != "win32":
            raise BCConfigError("BC_AUTH_MODE=sspi only works on Windows.")
        try:
            import requests_negotiate_sspi  # noqa: F401
        except ImportError:
            raise BCConfigError("BC_AUTH_MODE=sspi needs the 'requests-negotiate-sspi' package.")
    elif mode == "basic":
        _require(["BC_USERNAME", "BC_PASSWORD"])
    elif mode == "oauth":
        _require(["BC_TENANT_ID", "BC_CLIENT_ID", "BC_CLIENT_SECRET"])

    return BCSettings(
        auth_mode=mode,
        base_url=base_url,
        company_id=_env("BC_COMPANY_ID"),
        company_name=_env("BC_COMPANY_NAME"),
        timeout=_to_float("BC_TIMEOUT", "30"),
        cache_seconds=_to_int("BC_CACHE_SECONDS", "60"),
        allow_insecure_http=insecure_ok,
        username=_env("BC_USERNAME"),
        password=_env("BC_PASSWORD"),
        tenant_id=_env("BC_TENANT_ID"),
        client_id=_env("BC_CLIENT_ID"),
        client_secret=_env("BC_CLIENT_SECRET"),
        oauth_scope=_env("BC_OAUTH_SCOPE", DEFAULT_OAUTH_SCOPE),
    )


@lru_cache(maxsize=1)
def get_bc_settings() -> BCSettings:
    return load_settings()
