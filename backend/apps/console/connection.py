"""The Business Central connection chosen in the console.

It is saved to backend/bc_connection.local.json (git-ignored, because it can hold a password) and laid over the
BC_* values from .env, both at startup and immediately after saving."""
import json
import os
from pathlib import Path

FILE = Path(__file__).resolve().parent.parent.parent / "bc_connection.local.json"
KEYS = ("BC_AUTH_MODE", "BC_BASE_URL", "BC_STANDARD_API_URL", "BC_COMPANY_NAME", "BC_COMPANY_ID", "BC_LOCAL_CURRENCY",
        "BC_USERNAME", "BC_PASSWORD", "BC_TENANT_ID", "BC_CLIENT_ID", "BC_CLIENT_SECRET", "BC_ALLOW_INSECURE_HTTP")
SECRET_KEYS = ("BC_PASSWORD", "BC_CLIENT_SECRET")


def load_into_env() -> None:
    """Called from settings.py. A missing file means: use .env as it is."""
    if FILE.exists():
        saved = json.loads(FILE.read_text(encoding="utf-8"))
        os.environ.update({k: str(v) for k, v in saved.items() if k in KEYS})


def current() -> dict:
    return {k: os.environ.get(k, "") for k in KEYS}


def _bc_settings(values: dict):
    from bc.config import DEFAULT_OAUTH_SCOPE, BCSettings

    return BCSettings(
        auth_mode=values["BC_AUTH_MODE"], base_url=values["BC_BASE_URL"].rstrip("/"), company_id="",
        company_name=values["BC_COMPANY_NAME"], timeout=15, cache_seconds=0,
        allow_insecure_http=values.get("BC_ALLOW_INSECURE_HTTP") == "true",
        username=values.get("BC_USERNAME", ""), password=values.get("BC_PASSWORD", ""),
        tenant_id=values.get("BC_TENANT_ID", ""), client_id=values.get("BC_CLIENT_ID", ""),
        client_secret=values.get("BC_CLIENT_SECRET", ""), oauth_scope=DEFAULT_OAUTH_SCOPE)


def test(values: dict) -> None:
    """Try one small read with these values. Raises with BC's reason if it does not work."""
    from bc import BCClient

    client = BCClient(_bc_settings(values))
    client.get_json(client.company_path("employeeDirectory"), {"$top": 1})


def save(values: dict) -> None:
    """Write the file and switch the running server to the new connection."""
    from django.conf import settings

    import bc.client
    from bc.config import get_bc_settings

    clean = {k: values.get(k, "") for k in KEYS}
    FILE.write_text(json.dumps(clean, indent=2), encoding="utf-8")
    os.environ.update(clean)
    settings.BC_STANDARD_API_URL = clean["BC_STANDARD_API_URL"]
    settings.BC_LOCAL_CURRENCY = clean["BC_LOCAL_CURRENCY"]
    get_bc_settings.cache_clear()
    bc.client._client = None      # next call builds a client with the new settings
