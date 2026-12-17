"""REST API used by the panel (and as the fallback when WebSockets are unavailable)."""
import json

from django.conf import settings

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from apps.agents import chat
from apps.approvals.models import PendingAction
from apps.approvals import service as approvals
from apps.audit.service import value_summary
from apps.core import ratelimit
from apps.core.models import Portal, UserPreference
from apps.core.tokens import TokenError, verify
from apps.llm.providers import AIServerUnavailable
from apps.scheduler.models import Notification

from .models import ChatSession
from .security import origin_allowed

CHIPS = {  # suggested requests per role, in both languages
    "FINANCE_MANAGER": [("Nionyeshe wateja ambao hawajalipa", "Show customers who have not paid"), ("Ripoti ya madeni ya wateja", "Receivables report")],
    "ACCOUNTANT": [("Ankara zilizochelewa", "Show overdue invoices"), ("Malipo ya mwezi huu", "Payments received this month")],
    "PROCUREMENT_OFFICER": [("Bidhaa zipi zimepungua stoo?", "Which items are low on stock?"), ("LPO zilizo wazi", "List open purchase orders")],
    "HR_MANAGER": [("Maombi ya likizo yanayosubiri", "Leave requests waiting for approval"), ("Orodha ya wafanyakazi", "Show the employee directory")],
    "EMPLOYEE": [("Nimebakiwa na siku ngapi za likizo?", "How many leave days do I have left?"), ("Wasifu wangu", "Show my profile")],
    "ADMIN": [("Muhtasari wa umri wa madeni", "Show the aging summary"), ("Stoo iliyopungua", "Show low stock items")],
}


def body(request):
    try:
        return json.loads(request.body or b"{}")
    except ValueError:
        return {}


def err(msg, status):
    return JsonResponse({"error": msg}, status=status)


def session_from(request):
    """Look up the session from the X-Sauti-Session header and check Origin. Returns (session, error_response)."""
    sid = request.headers.get("X-Sauti-Session", "")
    try:
        s = ChatSession.objects.filter(pk=sid).first()
    except (ValueError, Exception):  # noqa: BLE001 - malformed uuid
        s = None
    if s is None or not s.valid():
        return None, err("Invalid or expired session.", 401)
    origin = request.headers.get("Origin", "")
    if origin and not origin_allowed(s.portal, origin):
        return None, err("Origin not allowed.", 403)
    return s, None


@csrf_exempt
def create_session(request):
    if request.method != "POST":
        return err("POST only.", 405)
    b = body(request)
    try:
        portal, claims = verify(str(b.get("token", "")))
    except TokenError as exc:
        return err(str(exc), 401)
    # The page hosting the panel: from the iframe's parent (host_origin) or, for direct calls, the Origin header.
    host = str(b.get("host_origin") or request.headers.get("Origin", ""))
    if host and host not in portal.origins() and host != settings.SAUTI_PUBLIC_ORIGIN:
        return err("This page is not registered for this portal.", 403)   # unregistered page is blocked
    if b.get("host_origin") and b["host_origin"] not in portal.origins():
        return err("This page is not registered for this portal.", 403)
    s = ChatSession.objects.create(portal=portal.slug, user_ref=str(claims["sub"]), username=str(claims.get("username", "")),
                                   role=claims["role"], employee_no=str(claims.get("bc_employee_no", "")),
                                   lang=claims.get("lang") if claims.get("lang") in ("sw", "en") else "")
    pref = chat.get_preference(s.context())
    chips = CHIPS.get(s.role, [])
    return JsonResponse({"session_id": str(s.id), "portal": {"name": portal.name, "theme_colour": portal.theme_colour,
                         "enabled_agents": portal.enabled_agents}, "user": {"name": s.username, "role": s.role},
                         "reply_language": pref.reply_language, "chips": [{"sw": a, "en": b} for a, b in chips]})


@csrf_exempt
def message(request):
    """REST fallback: same pipeline as the WebSocket, returns the whole result at once."""
    s, bad = session_from(request)
    if bad:
        return bad
    text = str(body(request).get("text", "")).strip()[:1000]
    if not text:
        return err("Empty message.", 400)
    if not ratelimit.allow(f"{s.portal}:{s.user_ref}"):
        return err("Too many requests. Please wait a moment.", 429)
    try:
        return JsonResponse(serialise(chat.handle_message(s.context(), text)))
    except AIServerUnavailable:
        return err("AI server not reachable.", 503)


@csrf_exempt
def decision(request):
    """Confirm/Cancel buttons (same code path as typed words)."""
    s, bad = session_from(request)
    if bad:
        return bad
    b = body(request)
    pa = PendingAction.objects.filter(pk=b.get("pending_id")).first()
    if pa is None:
        return err("Not found.", 404)
    out = chat.decision_reply(s.context(), pa.pk, bool(b.get("approve")), "button", "", pa.language)
    return JsonResponse(serialise(out))


@csrf_exempt
def language(request):
    """Panel toggle: Auto / Kiswahili / English; or the answer to the language question (with original_text)."""
    s, bad = session_from(request)
    if bad:
        return bad
    b = body(request)
    choice = str(b.get("choice", "")).upper()
    if choice not in ("AUTO", "SW", "EN"):
        return err("Invalid choice.", 400)
    if b.get("original_text"):
        return JsonResponse(serialise(chat.answer_language_choice(s.context(), choice, str(b["original_text"])[:1000])))
    chat.save_language(chat.get_preference(s.context()), choice)
    return JsonResponse({"reply_language": choice})


def queue(request):
    """Approval queue for this user's role (scheduled-job items) plus their own waiting chat actions."""
    s, bad = session_from(request)
    if bad:
        return bad
    approvals.expire_stale()
    items = PendingAction.objects.filter(portal=s.portal, status="PENDING", source="SCHEDULED")
    items = [i for i in items if s.role in [r.strip() for r in i.queue_roles.split(",")]]
    return JsonResponse({"items": [{"id": i.id, "tool": i.tool, "summary": i.summary, "created_at": i.created_at.isoformat()} for i in items],
                         "notifications": [{"id": n.id, "message": n.message} for n in Notification.objects.filter(portal=s.portal, role=s.role, read=False)[:20]]})


@csrf_exempt
def queue_decide(request, pa_id):
    s, bad = session_from(request)
    if bad:
        return bad
    out = approvals.decide(s.context(), pa_id, bool(body(request).get("approve")), "queue")
    return JsonResponse(out, status=200 if out.get("ok") or out.get("status") else 403)


def value(request):
    s, bad = session_from(request)
    if bad:
        return bad
    if s.role not in ("ADMIN", "FINANCE_MANAGER", "HR_MANAGER", "PROCUREMENT_OFFICER"):
        return err("Not allowed.", 403)
    return JsonResponse(value_summary(portal=s.portal))


def serialise(result: dict) -> dict:
    """Keep only what the browser needs from a handle_message result."""
    keys = ("type", "reply", "tables", "steps", "pending_action", "language", "buttons", "original_text", "action_result")
    return {k: result[k] for k in keys if k in result}


# ---- static pieces: loader.js and the built React panel ------------------------------------------------------------
def loader_js(request):
    from pathlib import Path

    from django.http import FileResponse
    r = FileResponse(open(Path(__file__).parent / "loader.js", "rb"), content_type="application/javascript")
    r["Cache-Control"] = "no-cache"
    return r


def panel(request, path=""):
    from django.views.static import serve
    return serve(request, path or "index.html", document_root=settings.WIDGET_DIST / "panel")


@csrf_exempt
def transcribe_audio(request):
    """Voice: raw audio in the request body -> transcript. The panel shows it ('Nimesikia: ...'), the user may edit it,
    and it then goes through the normal pipeline as typed text."""
    from apps.speech.client import STTUnavailable, transcribe
    s, bad = session_from(request)
    if bad:
        return bad
    audio = request.body
    if not audio or len(audio) > 8 * 1024 * 1024:
        return err("Audio missing or too large.", 400)
    if not ratelimit.allow(f"stt:{s.portal}:{s.user_ref}", limit=30):
        return err("Too many requests. Please wait a moment.", 429)
    try:
        res = transcribe(audio, request.content_type or "audio/webm")
    except STTUnavailable as exc:
        return err(str(exc), 503)
    return JsonResponse({"text": res["text"], "language": res["language"], "model": res["model"]})
