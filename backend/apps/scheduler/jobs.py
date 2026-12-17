"""Daily jobs. They only PREPARE work: items go into an approval queue (PendingAction, source=SCHEDULED) for the right roles.
Nothing is created in BC until a person approves an item."""
import datetime

from django.utils import timezone

from apps.approvals.cards import render
from apps.approvals.models import PendingAction
from apps.core.models import Portal
from apps.tools import bcdata, finance, workflows
from apps.tools.context import UserContext

from .models import Notification, SeenItem

FINANCE_ROLES = "FINANCE_MANAGER,ACCOUNTANT"
PROCUREMENT_ROLES = "PROCUREMENT_OFFICER"
LEAVE_WAIT_DAYS = 2


def _system(portal):
    # Read-only data functions are called directly with a system context; no write happens here.
    return UserContext(portal=portal.slug, user_ref="system", role="SYSTEM")


def _enabled(portal, agent):
    return portal.enabled and agent in portal.enabled_agents


def overdue_reminders():
    """Newly overdue invoices -> draft reminders -> approval queue (FINANCE_MANAGER / ACCOUNTANT)."""
    made = 0
    for portal in Portal.objects.all():
        if not _enabled(portal, "FINANCE"):
            continue
        new = [e for e in finance._open_invoices() if int(e.get("daysOverdue") or 0) >= 1
               and not SeenItem.objects.filter(kind="overdue_invoice", key=e["documentNumber"]).exists()]
        if not new:
            continue
        per = {}
        for e in new:
            c = per.setdefault(e["customerNumber"], {"customer": e["customerName"].strip(), "docs": [], "total": 0.0})
            c["docs"].append(e["documentNumber"])
            c["total"] += float(e["remainingAmount"])
        cur = bcdata.currency()
        drafts = [{"customer_no": no, "customer": c["customer"],
                   "message": f"Dear {c['customer']}, our records show invoice(s) {', '.join(c['docs'])} totalling "
                              f"{c['total']:.2f} {cur} are overdue. Please arrange payment or contact us. Thank you."}
                  for no, c in per.items()]
        total = round(sum(c["total"] for c in per.values()), 2)
        display = {"count": len(drafts), "total": total, "currency": cur, "customers": [d["customer"] for d in drafts][:5]}
        PendingAction.objects.create(portal=portal.slug, user_ref="system", role="SYSTEM", tool="draft_payment_reminders",
                                     payload={"drafts": drafts}, display=display, summary=render("draft_payment_reminders", display, "en"),
                                     source="SCHEDULED", queue_roles=FINANCE_ROLES)
        for e in new:
            SeenItem.objects.get_or_create(kind="overdue_invoice", key=e["documentNumber"])
        made += 1
    return made


def low_stock_requisitions():
    """Items below reorder point -> draft requisitions -> approval queue (PROCUREMENT_OFFICER).

    Quantity = enough to get back up to TWICE the reorder point. requestedBy is filled with the approver's own
    employee number when they approve (a person, not Sauti, makes the request)."""
    made = 0
    for portal in Portal.objects.all():
        if not _enabled(portal, "PROCUREMENT"):
            continue
        queued = set(PendingAction.objects.filter(portal=portal.slug, status="PENDING", source="SCHEDULED",
                                                  tool="prepare_purchase_requisition").values_list("payload__itemNumber", flat=True))
        for item in bcdata.fetch("itemStocks"):
            if not item.get("belowReorderPoint") or item["number"] in queued:
                continue
            qty = max(float(item["reorderPoint"]) * 2 - float(item["inventory"]), 1)
            unit = float(item.get("unitCost") or 0)
            display = {"qty": qty, "item": item["description"], "item_no": item["number"], "employee": "(approver)",
                       "unit_cost": unit, "estimated_total": round(unit * qty, 2), "currency": bcdata.currency()}
            PendingAction.objects.create(
                portal=portal.slug, user_ref="system", role="SYSTEM", tool="prepare_purchase_requisition",
                payload={"requestedBy": "", "itemNumber": item["number"], "quantity": qty,
                         "reason": f"Auto-drafted: stock {item['inventory']} below reorder point {item['reorderPoint']}"},
                display=display, summary=render("prepare_purchase_requisition", display, "en"),
                source="SCHEDULED", queue_roles=PROCUREMENT_ROLES)
            made += 1
    return made


def leave_waiting_reminders():
    """Leave requests waiting more than 2 days -> reminder to the approving manager (HR_MANAGER).

    The leave API has no 'submitted on' field yet, so we use the day Sauti first saw the request (or a createdAt
    field if the AL API adds one)."""
    made = 0
    for portal in Portal.objects.all():
        if not _enabled(portal, "HR"):
            continue
        for r in bcdata.fetch("leaveRequests", "status eq 'Submitted'"):
            seen, _ = SeenItem.objects.get_or_create(kind="leave_request", key=str(r.get("entryNumber") or r["id"]))
            since = timezone.now() - seen.first_seen
            if r.get("createdAt"):
                since = timezone.now() - datetime.datetime.fromisoformat(r["createdAt"].replace("Z", "+00:00"))
            marker, new = SeenItem.objects.get_or_create(kind="leave_reminded", key=seen.key)
            if since > datetime.timedelta(days=LEAVE_WAIT_DAYS) and new:
                Notification.objects.create(
                    portal=portal.slug, role="HR_MANAGER",
                    message=f"Leave request from {r['employeeNumber']} ({r['startDate']} to {r['endDate']}) has been waiting "
                            f"more than {LEAVE_WAIT_DAYS} days for approval.")
                made += 1
            elif not new:
                pass
            else:
                marker.delete()          # not old enough yet: allow a reminder on a later day
    return made


JOBS = {"overdue_reminders": overdue_reminders, "low_stock_requisitions": low_stock_requisitions,
        "leave_waiting_reminders": leave_waiting_reminders}
