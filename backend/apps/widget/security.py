"""Origin checks: CORS for the REST API, frame-ancestors for the panel iframe, Origin for WebSockets."""
from django.conf import settings
from django.http import HttpResponse

from apps.core.models import Portal


def all_origins() -> set:
    out = {settings.SAUTI_PUBLIC_ORIGIN}
    for p in Portal.objects.filter(enabled=True):
        out.update(p.origins())
    return out


def origin_allowed(portal_slug: str, origin: str) -> bool:
    p = Portal.objects.filter(slug=portal_slug, enabled=True).first()
    return bool(p and origin and (origin in p.origins() or origin == settings.SAUTI_PUBLIC_ORIGIN))


class SecurityMiddleware:
    """CORS for /api/ (only registered portal origins) and CSP frame-ancestors for the widget."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin", "")
        known = origin in all_origins() if origin else False
        if request.method == "OPTIONS" and request.path.startswith("/api/"):
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        if request.path.startswith("/api/") and known:
            response["Access-Control-Allow-Origin"] = origin
            response["Vary"] = "Origin"
            response["Access-Control-Allow-Headers"] = "Content-Type, X-Sauti-Session"
            response["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        if request.path.startswith("/widget/"):
            slug = request.GET.get("portal", "")
            p = Portal.objects.filter(slug=slug, enabled=True).first()
            ancestors = " ".join(p.origins()) if p else "'none'"
            response["Content-Security-Policy"] = f"frame-ancestors {ancestors}"
        return response
