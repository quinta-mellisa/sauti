import datetime

import pytest
from django.utils import timezone

from apps.approvals import service
from apps.approvals.models import PendingAction, ReminderDraft
from apps.scheduler import jobs
from apps.scheduler.models import Notification, SeenItem
from apps.tools.context import UserContext
from apps.tools.tests import ctx, fake_bc  # noqa: F401


def test_overdue_job_fills_finance_queue_once():
    assert jobs.overdue_reminders() == 1
    pa = PendingAction.objects.get(tool="draft_payment_reminders")
    assert pa.source == "SCHEDULED" and pa.queue_roles == "FINANCE_MANAGER,ACCOUNTANT" and pa.expires_at is None
    assert {d["customer"] for d in pa.payload["drafts"]} == {"Twiga Distributors", "Nairobi Office Mart"}
    assert jobs.overdue_reminders() == 0            # same invoices are not queued twice


def test_only_the_right_roles_can_decide_queue_items(monkeypatch):
    jobs.overdue_reminders()
    pa = PendingAction.objects.get(tool="draft_payment_reminders")
    assert service.decide(ctx("HR_MANAGER"), pa.pk, True, "queue")["error"] == "not_permitted"
    assert service.decide(ctx("ACCOUNTANT"), pa.pk, True, "queue")["status"] == "CONFIRMED"
    assert ReminderDraft.objects.count() == 2


def test_low_stock_job_fills_procurement_queue_and_requester_is_the_approver(monkeypatch):
    assert jobs.low_stock_requisitions() == 1
    assert jobs.low_stock_requisitions() == 0       # already waiting in the queue
    pa = PendingAction.objects.get(tool="prepare_purchase_requisition")
    assert pa.queue_roles == "PROCUREMENT_OFFICER" and pa.payload["quantity"] == 35.0   # 2 x 20 - 5
    posts = []

    class C:
        def company_path(self, p):
            return p

        def post(self, path, payload):
            posts.append(payload)
            return {}
    monkeypatch.setattr("bc.get_client", lambda: C())
    assert service.decide(ctx("ACCOUNTANT"), pa.pk, True, "queue")["error"] == "not_permitted"
    service.decide(ctx("PROCUREMENT_OFFICER", "E0040"), pa.pk, True, "queue")
    assert posts[0]["requestedBy"] == "E0040"


def test_leave_reminder_after_two_days_only():
    assert jobs.leave_waiting_reminders() == 0                         # first seen today
    SeenItem.objects.filter(kind="leave_request").update(first_seen=timezone.now() - datetime.timedelta(days=3))
    assert jobs.leave_waiting_reminders() == 1
    n = Notification.objects.get()
    assert n.role == "HR_MANAGER" and "KEN-E004" in n.message
    assert jobs.leave_waiting_reminders() == 0                         # reminded once


def test_disabled_agent_gets_no_jobs():
    from apps.core.models import Portal
    Portal.objects.update(enabled_agents=["HR"])
    assert jobs.overdue_reminders() == 0 and jobs.low_stock_requisitions() == 0
