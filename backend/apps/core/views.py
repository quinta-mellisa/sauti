from django.http import JsonResponse

from . import health as h


def health(request):
    parts = {"database": h.check_db(), "business_central": h.check_bc(), "ai_server": h.check_ai()}
    ok = all(p["ok"] for p in parts.values())
    return JsonResponse({"ok": ok, **parts}, status=200 if ok else 503)
