import datetime

import pytest
from django.utils import timezone

from apps.agents.chat import handle_message
from apps.approvals import service
from apps.approvals.models import PendingAction, ReminderDraft
from apps.approvals.words import classify
from apps.audit.models import AuditLog
from apps.tools.registry import call_tool
from apps.tools.tests import ctx, fake_bc  # noqa: F401


@pytest.mark.parametrize("text,expected", [
    ("yes", "yes"), ("Confirm", "yes"), ("approve it", "yes"), ("go ahead", "yes"), ("ndio", "yes"), ("ndiyo", "yes"),
    ("sawa", "yes"), ("endelea", "yes"), ("fanya", "yes"),
    ("no", "no"), ("cancel", "no"), ("stop", "no"), ("hapana", "no"), ("acha", "no"), ("sitaki", "no"), ("wacha", "no"),
    ("ndio hapana", "no"), ("yes but cancel", "no"), ("sawa, acha", "no"),   # "no" always wins
    ("maybe", "unclear"), ("show me stock", "unclear"), ("", "unclear"), ("nope", "unclear"), ("nothing", "unclear"),
])
def test_approval_words(text, expected):
    assert classify(text) == expected


@pytest.fixture
def bc_posts(monkeypatch):
    posts = []

    class FakeClient:
        def company_path(self, p):
            return p

        def post(self, path, payload):
            posts.append((path, payload))
            return {"id": "abc"}
    monkeypatch.setattr("bc.get_client", lambda: FakeClient())
    return posts


def prepare(role="PROCUREMENT_OFFICER"):
    return call_tool(ctx(role), "prepare_purchase_requisition", {"item": "KEN-I001", "quantity": 30})


def test_no_write_without_approval(bc_posts):
    r = prepare()
    assert r["status"] == "pending_approval" and bc_posts == []
    assert PendingAction.objects.get(pk=r["pending_action_id"]).status == "PENDING"


def test_confirm_posts_once_and_logs(bc_posts):
    pid = prepare()["pending_action_id"]
    out = service.decide(ctx("PROCUREMENT_OFFICER"), pid, True, "button")
    assert out["status"] == "CONFIRMED" and bc_posts[0][0] == "purchaseRequisitions" and bc_posts[0][1]["requestedBy"] == "KEN-E004"
    assert service.decide(ctx("PROCUREMENT_OFFICER"), pid, True)["error"] == "already_confirmed"   # no double posting
    assert len(bc_posts) == 1 and AuditLog.objects.filter(outcome="approved").count() == 1


def test_cancel_logs_and_never_posts(bc_posts):
    pid = prepare()["pending_action_id"]
    assert service.decide(ctx("PROCUREMENT_OFFICER"), pid, False, "typed", "hapana")["status"] == "CANCELLED"
    assert bc_posts == [] and AuditLog.objects.filter(outcome="cancelled").count() == 1


def test_expires_after_five_minutes(bc_posts):
    pid = prepare()["pending_action_id"]
    PendingAction.objects.filter(pk=pid).update(expires_at=timezone.now() - datetime.timedelta(seconds=1))
    out = service.decide(ctx("PROCUREMENT_OFFICER"), pid, True)
    assert out["ok"] is False and bc_posts == []
    assert PendingAction.objects.get(pk=pid).status == "EXPIRED" and AuditLog.objects.filter(outcome="expired").exists()


def test_other_users_cannot_decide(bc_posts):
    pid = prepare()["pending_action_id"]
    other = ctx("PROCUREMENT_OFFICER")
    other = type(other)(portal=other.portal, user_ref="someone-else", role=other.role, employee_no="E0099")
    assert service.decide(other, pid, True)["error"] == "not_permitted" and bc_posts == []


def test_bc_failure_is_reported_not_hidden(monkeypatch):
    class Boom:
        def company_path(self, p):
            return p

        def post(self, *a):
            raise RuntimeError("Not enough leave: 5 day(s) requested but only 3 remaining.")
    monkeypatch.setattr("bc.get_client", lambda: Boom())
    pid = call_tool(ctx("EMPLOYEE"), "apply_for_leave", {"leave_type": "ANNUAL", "date_from": "2027-01-11", "date_to": "2027-01-15"})["pending_action_id"]
    out = service.decide(ctx("EMPLOYEE"), pid, True)
    assert out["status"] == "FAILED" and "Not enough leave" in out["result"]["error"]


def test_reminder_drafts_saved_in_sauti_only(bc_posts):
    r = call_tool(ctx("ACCOUNTANT"), "draft_payment_reminders", {"days": 1})
    assert r["status"] == "pending_approval" and ReminderDraft.objects.count() == 0
    out = service.decide(ctx("ACCOUNTANT"), r["pending_action_id"], True)
    assert out["result"] == {"drafts_saved": 2, "sent": False} and ReminderDraft.objects.count() == 2 and bc_posts == []


class NoAI:
    def chat(self, *a, **k):
        raise AssertionError("approval answers must be matched in code, not by the model")


def test_chat_typed_answers_in_both_languages(bc_posts):
    c = ctx("PROCUREMENT_OFFICER")
    pid = prepare()["pending_action_id"]
    PendingAction.objects.filter(pk=pid).update(language="sw", summary="Ombi la ununuzi: ...")
    again = handle_message(c, "labda", NoAI())
    assert again["reply"].startswith("Tafadhali jibu") and bc_posts == []                 # unclear -> ask again, in Swahili
    done = handle_message(c, "ndio", NoAI())
    assert done["reply"].startswith("Imekamilika") and len(bc_posts) == 1


def test_chat_no_wins(bc_posts):
    c = ctx("PROCUREMENT_OFFICER")
    prepare()
    out = handle_message(c, "sawa hapana", NoAI())
    assert out["reply"].startswith("Nimeghairi") is False and "Cancelled" in out["reply"] and bc_posts == []


def test_cards_in_both_languages_with_amounts_and_currency(settings):
    from apps.approvals.cards import render
    pid = prepare()["pending_action_id"]
    d = PendingAction.objects.get(pk=pid).display
    en, sw = render("prepare_purchase_requisition", d, "en"), render("prepare_purchase_requisition", d, "sw")
    assert "KEN-I001" in en and "KEN-I001" in sw and "Ombi la ununuzi" in sw and d["currency"] in en
