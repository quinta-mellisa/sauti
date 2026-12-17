"""Usage recording and the hours-saved value summary."""
from django.db.models import Count, Sum
from django.utils import timezone

from .models import ToolValue, UsageEvent

DEFAULT_MINUTES = {
    "customers_with_unpaid_invoices": 15, "overdue_invoices": 15, "customer_balance": 5, "payments_received": 10,
    "receivables_report": 45, "aging_summary": 30, "vendor_balances": 10, "overdue_followup": 30,
    "draft_payment_reminders": 30, "item_stock": 3, "low_stock_items": 10, "vendor_details": 5,
    "open_purchase_orders": 10, "purchase_order_status": 5, "prepare_purchase_requisition": 12,
    "check_stock_and_prepare_purchase_requisition": 15, "employee_directory": 3, "my_profile": 2, "my_leave_balance": 3,
    "my_leave_requests": 3, "pending_leave_approvals": 8, "apply_for_leave": 10,
}


def seed_tool_values():
    for tool, minutes in DEFAULT_MINUTES.items():
        ToolValue.objects.get_or_create(tool=tool, defaults={"manual_minutes": minutes})


def record_usage(ctx, result: dict, seconds: float):
    """Called once per user message. A 'completed task' = a tool ran successfully and a reply was produced."""
    steps = result.get("steps") or []
    done = [s["label"] for s in steps if s.get("status") == "done"]
    pending = result.get("pending_action")
    tool = done[-1] if done else ""
    intent = result.get("intent") or {}
    completed = bool(done) and bool(result.get("reply")) and not any(s["label"] == "check numbers" for s in steps)
    minutes = 0
    if completed:
        tv = ToolValue.objects.filter(tool=tool).first()
        minutes = tv.manual_minutes if tv else 0
    UsageEvent.objects.create(portal=ctx.portal, user_ref=ctx.user_ref, role=ctx.role, agent=intent.get("module", ""),
                              intent=intent.get("intent", ""), tool=tool, language=result.get("language", ""),
                              completed=completed, minutes_saved=minutes, seconds=seconds)
    return pending


def value_summary(portal=None, since=None):
    """Tasks completed x manual minutes = estimated hours saved, per agent."""
    qs = UsageEvent.objects.filter(completed=True)
    if portal:
        qs = qs.filter(portal=portal)
    if since:
        qs = qs.filter(created_at__gte=since)
    rows = qs.values("agent").annotate(tasks=Count("id"), minutes=Sum("minutes_saved")).order_by("agent")
    per_agent = [{"agent": r["agent"], "tasks": r["tasks"], "hours_saved": round((r["minutes"] or 0) / 60, 2)} for r in rows]
    return {"per_agent": per_agent, "total_tasks": sum(r["tasks"] for r in per_agent),
            "total_hours_saved": round(sum(r["hours_saved"] for r in per_agent), 2),
            "note": "Estimate: tasks completed x manual minutes per task (editable in the admin)."}
