"""Deciding on PendingActions. The ONLY code that creates things in BC, and only after a human said yes."""
from django.utils import timezone

from apps.audit.models import AuditLog

from .models import PendingAction, ReminderDraft

EXECUTORS = {}


def executor(tool_name):
    def wrap(fn):
        EXECUTORS[tool_name] = fn
        return fn
    return wrap


@executor("prepare_purchase_requisition")
def _create_requisition(pa):
    from bc import get_client
    c = get_client()
    return c.post(c.company_path("purchaseRequisitions"), {**pa.payload, "requestedBy": pa.payload.get("requestedBy") or pa.decided_by_employee})   # AL API: created as a Submitted request


EXECUTORS["check_stock_and_prepare_purchase_requisition"] = _create_requisition


@executor("apply_for_leave")
def _create_leave(pa):
    from bc import get_client
    c = get_client()
    return c.post(c.company_path("leaveRequests"), pa.payload)          # AL API: leave request awaiting manager approval


@executor("draft_payment_reminders")
def _store_reminders(pa):
    n = 0
    for d in pa.payload["drafts"]:
        ReminderDraft.objects.create(portal=pa.portal, customer_no=d["customer_no"], customer_name=d["customer"],
                                     message=d["message"], created_by=pa.user_ref, pending_action=pa)
        n += 1
    return {"drafts_saved": n, "sent": False}


def _log(ctx_user, pa, outcome, detail=""):
    AuditLog.objects.create(portal=pa.portal, user_ref=ctx_user, role=pa.role, tool=pa.tool,
                            arguments={"pending_action": pa.pk}, outcome=outcome, detail=detail[:300])


def expire_stale() -> int:
    stale = [pa for pa in PendingAction.objects.filter(status="PENDING", expires_at__isnull=False) if pa.is_expired()]
    for pa in stale:
        pa.status, pa.decided_at, pa.decision_via = "EXPIRED", timezone.now(), "timeout"
        pa.save()
        _log(pa.user_ref, pa, "expired", "not confirmed within 5 minutes")
    return len(stale)


def can_decide(ctx, pa) -> bool:
    """Chat actions: only the person who asked. Queue items: any user whose role is in queue_roles."""
    if pa.portal != ctx.portal:
        return False
    if pa.source == "CHAT":
        return pa.user_ref == ctx.user_ref
    return ctx.role in [r.strip() for r in pa.queue_roles.split(",")]


def decide(ctx, pa_id: int, approve: bool, via: str = "button", text: str = "") -> dict:
    """Confirm or cancel. Identity comes from ctx (the verified token). Both decisions are logged."""
    try:
        pa = PendingAction.objects.get(pk=pa_id)
    except PendingAction.DoesNotExist:
        return {"ok": False, "error": "not_found"}
    if not can_decide(ctx, pa):
        AuditLog.objects.create(portal=ctx.portal, user_ref=ctx.user_ref, role=ctx.role, tool=pa.tool,
                                arguments={"pending_action": pa.pk}, outcome="denied", detail="not allowed to decide")
        return {"ok": False, "error": "not_permitted"}
    if pa.is_expired():
        expire_stale()
    pa.refresh_from_db()
    if pa.status != "PENDING":
        return {"ok": False, "error": "already_" + pa.status.lower(), "status": pa.status}
    pa.decided_at, pa.decided_by, pa.decision_via = timezone.now(), ctx.user_ref, via
    pa.decided_by_employee = ctx.employee_no    # transient: used for queued requisitions (a person makes the request)
    if not approve:
        pa.status = "CANCELLED"
        pa.save()
        _log(ctx.user_ref, pa, "cancelled", f"via {via}: {text[:80]}")
        return {"ok": True, "status": "CANCELLED", "summary": pa.summary}
    try:
        pa.result = EXECUTORS[pa.tool](pa) or {}
        pa.status = "CONFIRMED"
    except Exception as exc:  # noqa: BLE001 - BC validation text is useful to the user and logged
        pa.status, pa.result = "FAILED", {"error": str(exc)[:300]}
    pa.save()
    _log(ctx.user_ref, pa, "approved" if pa.status == "CONFIRMED" else "error", f"via {via}: {pa.result}")
    return {"ok": pa.status == "CONFIRMED", "status": pa.status, "summary": pa.summary, "result": pa.result}


def pending_for(ctx):
    """The user's latest live chat action, if any."""
    expire_stale()
    return PendingAction.objects.filter(portal=ctx.portal, user_ref=ctx.user_ref, source="CHAT", status="PENDING").order_by("-id").first()
