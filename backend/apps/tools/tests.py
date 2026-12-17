"""Tool tests on mocked BC data (no BC needed)."""
import datetime

import pytest
from django.core.management import call_command

from apps.approvals.models import PendingAction
from apps.audit.models import AuditLog
from apps.tools import bcdata
from apps.tools.context import UserContext
from apps.tools.registry import REGISTRY, call_tool

DATA = {
    "customerBalances": [
        {"number": "C00030", "displayName": "Twiga Distributors", "balanceLCY": 1500, "balanceDueLCY": 1000, "creditLimitLCY": 5000},
        {"number": "C00040", "displayName": "Mama Mboga Supplies", "balanceLCY": 0, "balanceDueLCY": 0, "creditLimitLCY": 0},
        {"number": "C00050", "displayName": "Nairobi Office Mart", "balanceLCY": 300, "balanceDueLCY": 0, "creditLimitLCY": 0},
        {"number": "C00060", "displayName": "Twiga Foods", "balanceLCY": 0, "balanceDueLCY": 0, "creditLimitLCY": 0},
    ],
    "openCustomerEntries": [
        {"customerNumber": "C00030", "customerName": "Twiga Distributors", "documentType": "Invoice", "documentNumber": "INV1",
         "dueDate": "2026-10-01", "remainingAmount": 1000, "daysOverdue": 70},
        {"customerNumber": "C00030", "customerName": "Twiga Distributors", "documentType": "Invoice", "documentNumber": "INV2",
         "dueDate": "2027-01-01", "remainingAmount": 500, "daysOverdue": 0},
        {"customerNumber": "C00050", "customerName": "Nairobi Office Mart", "documentType": "Invoice", "documentNumber": "INV3",
         "dueDate": "2026-11-20", "remainingAmount": 300, "daysOverdue": 15},
        {"customerNumber": "C00030", "customerName": "Twiga Distributors", "documentType": "Payment", "documentNumber": "PAY0",
         "dueDate": None, "remainingAmount": -50, "daysOverdue": 0},
    ],
    "customerPayments": [
        {"customerNumber": "C00040", "postingDate": "2026-12-02", "documentNumber": "PAY1", "amount": -700},
        {"customerNumber": "C00030", "postingDate": "2026-09-02", "documentNumber": "PAY2", "amount": -200},
    ],
    "itemStocks": [
        {"number": "KEN-I001", "description": "Maize Flour 2kg", "baseUnitOfMeasure": "PCS", "inventory": 5, "reorderPoint": 20, "belowReorderPoint": True},
        {"number": "KEN-I002", "description": "Cooking Oil 1L", "baseUnitOfMeasure": "PCS", "inventory": 90, "reorderPoint": 20, "belowReorderPoint": False},
    ],
    "employeeDirectory": [{"number": "KEN-E004", "firstName": "Daniel", "lastName": "Mwangi", "jobTitle": "Procurement Officer",
                           "email": "d@x", "phone": "", "status": "Active"}],
    "leaveBalances": [{"employeeNumber": "KEN-E004", "leaveTypeCode": "ANNUAL", "year": 2026, "entitledDays": 21, "usedDays": 1, "remainingDays": 20},
                      {"employeeNumber": "KEN-E004", "leaveTypeCode": "ANNUAL", "year": 2027, "entitledDays": 21, "usedDays": 1, "remainingDays": 20},
                      {"employeeNumber": "KEN-E005", "leaveTypeCode": "ANNUAL", "year": 2027, "entitledDays": 21, "usedDays": 0, "remainingDays": 21}],
    "leaveTypes": [{"code": "ANNUAL"}, {"code": "SICK"}],
    "leaveRequests": [{"id": "g1", "entryNumber": 1, "employeeNumber": "KEN-E004", "startDate": "2027-01-11", "endDate": "2027-01-12",
                       "leaveTypeCode": "ANNUAL", "numberOfDays": 2, "status": "Submitted"}],
}


@pytest.fixture(autouse=True)
def fake_bc(monkeypatch, db):
    calls = []

    def fetch(entity, filter_=None):
        calls.append((entity, filter_))
        rows = DATA.get(entity, [])
        if filter_ and filter_.startswith("employeeNumber eq '"):
            who = filter_.split("'")[1]
            rows = [r for r in rows if r.get("employeeNumber") == who]
        if filter_ == "status eq 'Submitted'":
            rows = [r for r in rows if r.get("status") == "Submitted"]
        return rows
    monkeypatch.setattr(bcdata, "fetch", fetch)
    monkeypatch.setattr(bcdata, "today", lambda: datetime.date(2026, 12, 9))
    call_command("seed_sauti")
    return calls


def ctx(role, emp="KEN-E004"):
    return UserContext(portal="greencom-business-portal", user_ref="u1", role=role, employee_no=emp)


def test_unpaid_customers_sums_in_python():
    r = call_tool(ctx("FINANCE_MANAGER"), "customers_with_unpaid_invoices")
    assert r["ok"] and r["total_owed"] == 1800.0   # 1000 + 500 + 300; the Payment row is ignored
    assert r["rows"][0]["customer"] == "Twiga Distributors" and r["rows"][0]["amount_owed"] == 1500.0


def test_overdue_with_min_days():
    r = call_tool(ctx("ACCOUNTANT"), "overdue_invoices", {"days": 30})
    assert [x["document_no"] for x in r["rows"]] == ["INV1"]


def test_customer_balance_fuzzy_and_ambiguous():
    ok = call_tool(ctx("ACCOUNTANT"), "customer_balance", {"customer": "mama mboga"})
    assert ok["customer_no"] == "C00040"
    amb = call_tool(ctx("ACCOUNTANT"), "customer_balance", {"customer": "Twiga"})
    assert amb["needs_clarification"] and len(amb["options"]) == 2


def test_payments_default_this_month():
    r = call_tool(ctx("ACCOUNTANT"), "payments_received")
    assert r["total_received"] == 700.0 and len(r["rows"]) == 1


def test_receivables_and_aging():
    rep = call_tool(ctx("FINANCE_MANAGER"), "receivables_report")
    by = {x["customer_no"]: x for x in rep["rows"]}
    assert by["C00040"]["status"] == "Paid up" and by["C00030"]["still_owed"] == 1500.0
    ag = {x["bucket"]: x["amount"] for x in call_tool(ctx("FINANCE_MANAGER"), "aging_summary")["rows"]}
    assert ag["Not yet due"] == 500 and ag["1-30 days"] == 300 and ag["61-90 days"] == 1000


def test_currency_always_included_and_configurable(settings):
    settings.BC_LOCAL_CURRENCY = "KES"
    assert call_tool(ctx("FINANCE_MANAGER"), "aging_summary")["currency"] == "KES"


def test_permissions_enforced_and_audited():
    denied = call_tool(ctx("HR_MANAGER"), "customers_with_unpaid_invoices")
    assert denied["error"] == "not_permitted"
    assert AuditLog.objects.filter(tool="customers_with_unpaid_invoices", outcome="denied").count() == 1
    assert call_tool(ctx("EMPLOYEE"), "employee_directory")["error"] == "not_permitted"   # specific DENY beats wildcard
    assert call_tool(ctx("EMPLOYEE"), "my_profile")["ok"]


def test_unknown_role_has_no_access():
    assert call_tool(ctx("JANITOR"), "item_stock")["error"] == "not_permitted"


def test_own_records_use_token_employee_not_model_args():
    # The model tries to ask for someone else's balance by passing employee_no: it is dropped.
    r = call_tool(ctx("EMPLOYEE", "KEN-E004"), "my_leave_balance", {"employee_no": "KEN-E005", "employeeNumber": "KEN-E005"})
    assert r["rows"][0]["remaining"] == 20.0


def test_write_tool_creates_pending_action_not_bc_write():
    r = call_tool(ctx("PROCUREMENT_OFFICER"), "prepare_purchase_requisition", {"item": "KEN-I001", "quantity": 50, "requestedBy": "KEN-E001"})
    assert r["status"] == "pending_approval"
    pa = PendingAction.objects.get(pk=r["pending_action_id"])
    assert pa.payload["requestedBy"] == "KEN-E004" and pa.status == "PENDING"   # from token, model's value ignored


def test_leave_request_checks_balance_and_dates():
    ok = call_tool(ctx("EMPLOYEE"), "apply_for_leave", {"leave_type": "ANNUAL", "date_from": "2027-01-11", "date_to": "2027-01-15"})
    assert ok["status"] == "pending_approval" and "5 working days" in ok["summary"]
    too_long = call_tool(ctx("EMPLOYEE"), "apply_for_leave", {"leave_type": "ANNUAL", "date_from": "2027-02-01", "date_to": "2027-03-31"})
    assert too_long["error"] == "bad_request" and "Not enough leave" in too_long["detail"]
    past = call_tool(ctx("EMPLOYEE"), "apply_for_leave", {"leave_type": "ANNUAL", "date_from": "2026-01-05", "date_to": "2026-01-06"})
    assert "past" in past["detail"]


def test_every_tool_has_description_and_valid_agent():
    assert len(REGISTRY) >= 19
    assert all(t.description and t.agent in ("FINANCE", "PROCUREMENT", "HR") for t in REGISTRY.values())
