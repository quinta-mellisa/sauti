"""Health checks for the three things Sauti depends on. Each returns {ok, detail} and never raises."""
import httpx
from django.conf import settings
from django.db import connection


def check_db():
    try:
        connection.ensure_connection()
        return {"ok": True}
    except Exception as exc:  # noqa: BLE001 - report any failure
        return {"ok": False, "detail": exc.__class__.__name__}


def check_bc():
    try:
        from bc import get_client

        client = get_client()
        client.get_json(client.company_path("employeeDirectory"), {"$top": 1})
        return {"ok": True}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "detail": f"{exc.__class__.__name__}: {exc}"[:200]}


def check_ai():
    try:
        r = httpx.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=4)
        r.raise_for_status()
        models = [m["name"] for m in r.json().get("models", [])]
        return {"ok": True, "models": models}
    except Exception:  # noqa: BLE001
        return {"ok": False, "detail": "AI server not reachable (VM stopped or Tailscale down?)"}
